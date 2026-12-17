# Vendor relationship termination

A vendor relationship may end when a contract expires, a service transitions to another partner, the organization insources operations, business needs change, or the vendor fails to meet requirements. For technology and information security services, relationship termination often triggers multiple simultaneous changes: access rights must be revoked, data must be returned or disposed of, keys and credentials must be rotated, services must be handed over, and evidence must be preserved.

Merely halting payments or terminating the contract without controlling technical and operational steps can leave former vendors with active system access, data lingering outside permitted boundaries, or the organization unable to recover and investigate incidents. Therefore, relationship termination must be managed as a structured risk process with a plan, accountable owners, completion criteria, and evidence.

**Third-party relationship termination** is the controlled process of concluding a relationship with a vendor or third party, including stopping services as agreed, transitioning operations, handling data and assets, revoking access rights, settling surviving obligations, and confirming post-termination risks are managed. This process applies to contract expiration, mutual termination, termination for breach, vendor replacement, mergers, vendor insolvency, or emergency termination.

In the SECURITY_GOVERNANCE_RISK module, this activity links vendor governance with asset identification, impact assessment, risk treatment, control tracking, and evidence retention. The organization must ensure ending the relationship creates neither security gaps, outages exceeding tolerance, nor loss of accountability evidence.

## 1. Why must relationship termination be managed?

Throughout service delivery, a vendor may hold system access, process data, retain copies, manage keys, operate equipment, or engage staff and subcontractors. Those privileges and dependencies do not disappear automatically when a contract ends.

Common risks include:

- Vendor employee accounts remaining active after the end date.
- Shared API keys, digital certificates, tokens, or credentials remaining unrotated.
- Customer data persisting in primary systems, backups, test environments, or vendor devices.
- The organization failing to receive data, configurations, documents, or assets needed to sustain operations.
- Services being disconnected before replacement options are ready.
- Logs and records needed for investigation, audits, or disputes being deleted or inaccessible.
- Subcontractors retaining access even though the prime contract ended.
- The vendor failing to fulfill handover, transition support, or data deletion duties.
- The organization losing access to essential licenses, encryption keys, domains, or platform accounts.
- Post-termination costs, liabilities, confidentiality, and incident handling duties left unresolved.

Managing relationship termination helps the organization:

1. Maintain continuity of services and critical operations.
2. Prevent unauthorized access after the relationship ends.
3. Recover or transfer data, assets, and control authority.
4. Preserve evidence and satisfy appropriate retention obligations.
5. Confirm that the vendor and subcontractors have fulfilled responsibilities.
6. Reduce dependencies and risks when shifting to a new model.
7. Close contracts, privileges, exceptions, and residual risks with documented rationale.

Termination must be planned right from vendor selection and contracting. If clauses on data portability, transition assistance, data deletion, and inspection rights are not agreed upfront, the organization may struggle when exiting the vendor.

## 2. Distinguishing types of relationship termination

Not all terminations are alike. Reasons and conditions affect preparation lead time, access rights, coordination level, and continuity plans.

| Type | Characteristics | Example |
|---|---|---|
| Contract expiration | Contract ends on agreed date without renewal | Storage service term expires |
| Mutual termination | Both parties agree on end date and closure plan | Migrating service to another vendor |
| Termination for convenience/contract right | One party exercises termination rights per signed clauses | SLA or security breach per contract conditions |
| Termination for material breach | Requires risk mitigation and potentially rapid access cutoff | Vendor misuses data |
| Emergency termination | Immediate threat to data, systems, or operations | Vendor account compromised |
| Transition or replacement | Service continues while shifting to another partner or model | Moving from managed service to internal team |
| Vendor cessation or insolvency | Vendor loses ability to deliver the service | Vendor becomes insolvent or ceases operations |
| Relationship restructuring | Services, legal entities, contracts, or responsibilities transfer | Merger, assignment, or change in servicing entity |

In planned terminations, parties coordinate handover on schedule. In emergency terminations, the organization may need to isolate access and protect assets immediately before completing contractual and handover steps. Processes must define branching paths, avoiding applying routine transition schedules when compromise indicators exist.

## 3. Preparing for termination from the beginning

An exit strategy should be examined during due diligence and contracting, especially for critical services, sensitive data processing, or high-dependency relationships.

Items to agree upon or clarify:

- Termination rights, conditions, and notice periods.
- Right to retrieve data in usable formats.
- Transition assistance responsibilities and associated fees.
- Service continuation duration during transition.
- Confidentiality obligations surviving termination.
- Methods to return, delete, or destroy data and copies.
- Retention periods for records, logs, or data requiring preservation.
- Mechanisms to revoke accounts, keys, certificates, and access rights.
- Rights to inspect or request completion evidence.
- Responsibilities regarding subcontractors and onward processors.
- Procedures for handling incidents still open at termination.
- Ownership and handover of configurations, documents, source code, or assets per contract.
- Dispute resolution mechanisms and surviving obligations.

Do not assume a vague clause such as "vendor shall provide reasonable transition assistance" suffices. Clarify support scope, duration, deliverables, formats, responsibilities, fees, and completion verification.

For critical vendors, test exit feasibility at the design stage: can data be exported, can parallel operations run, who holds keys and configurations, does the service rely on proprietary licenses or technology, and does the organization have fallback options?

## 4. When should the termination process be triggered?

The process must activate when a decision or event signals the relationship may end. Common triggers:

- Contract is nearing expiration and the organization decides not to renew.
- The organization selects another vendor or brings operations in-house.
- The service no longer meets business needs.
- Contract, SLA, or security breaches occur.
- The vendor fails to remediate critical findings.
- Strategy shifts, mergers, or restructuring occur.
- The vendor loses financial or operational viability.
- A security incident erodes trust or creates ongoing usage hazards.
- Competent authorities or governance decisions mandate halting an activity.
- Data or operations transfer to another legal entity scope.

Upon receiving signals, distinguish an approved termination decision from items under review. Do not unilaterally notify or halt services before confirming authority, unless emergency response procedures permit immediate protective action.

An initiation record should specify rationale, proposer, decision-maker, linked contracts, affected services and assets, target date, urgency, and dependencies to resolve.

## 5. Pre-termination impact assessment

Before deciding timing and termination mechanics, the organization must understand which activities the service supports and the consequences of stopping or transitioning.

Impact assessments should examine:

| Dimension | Question to answer |
|---|---|
| Business operations | Which processes depend on the service? |
| Availability | What is the maximum tolerable outage? |
| Data | Which data types are processed, stored, or copied? |
| Security | Which access rights and secrets must be revoked or rotated? |
| Integrity | Can data, configurations, and transactions migrate accurately? |
| Legal / contractual | Which obligations survive past the end date? |
| Subcontractors | Are other parties involved in delivering or processing data? |
| Technical | Are there dependencies on proprietary APIs, keys, certs, domains, licenses, or formats? |
| Personnel | Does only the vendor hold certain knowledge or tasks? |
| Financial | Are there termination fees, switching costs, or remaining payments? |
| Evidence | Which records must be retained for audits, investigations, or disputes? |

Assessment outcomes must identify transition-phase risks, post-termination risks, mitigating controls, and the authorized party accepting residual risk.

For critical services, consult the Business Impact Analysis (BIA), business continuity plans, and disaster recovery plans. Do not halt a service merely because the contract date elapsed if the replacement is unready and continuity can be lawfully extended during transition. Conversely, never prolong vendor access once security conditions are no longer met.

## 6. Planning termination and transition

Termination plans must translate decisions into tasks with owners, deadlines, dependencies, and completion criteria. Complex services warrant a dedicated transition plan.

A minimum plan includes:

1. Termination goal and rationale.
2. Scope of contracts, services, legal entities, and subcontractors.
3. Notice date, transition date, and termination date.
4. Replacement service or post-termination operating model.
5. Data, configuration, and documentation migration plan.
6. Access and secret revocation plan.
7. Data return, retention, and deletion plan.
8. Log and evidence preservation plan.
9. Equipment, asset, and license handling plan.
10. Responsibilities of both parties and coordination mechanisms.
11. Risks, interim measures, and fallback plans.
12. Acceptance criteria and relationship closure gates.
13. Mechanisms for handling issues, disputes, or schedule delays.

### Illustrative schedule for planned termination

| Milestone | Key tasks | Required outputs |
|---|---|---|
| T-90 to T-60 | Decide direction, review contract, assess impact and dependencies | Scope, exit strategy, and owners |
| T-60 to T-30 | Plan transition, prepare target environment, test data export | Approved plan and migration test |
| T-30 to T-7 | Migrate data, configs, docs; run parallel if needed | Reconciliation results and operational readiness |
| T-7 to T0 | Cut over service, verify operations, narrow access rights | Transition sign-off and revocation schedule |
| T0 | Stop service per decision, revoke access, confirm status | Termination record and access evidence |
| T+1 to T+30 | Verify deletion/return, handle surviving duties, close file | Certificates, minutes, and open-issue list |

Milestones are illustrative only. Actual timelines depend on complexity, obligations, contract terms, and criticality. Emergency terminations use an expedited workflow prioritizing asset protection and essential service continuity.

## 7. Roles and responsibilities

Vendor relationship termination spans multiple units. Designate an overall coordinator and distinct owners per workstream.

| Role | Responsibility |
|---|---|
| Vendor relationship owner | Initiate workflow, coordinate both parties, and track contractual obligations |
| Service / business owner | Confirm need, replacement option, operational criteria, and sign-off |
| Risk owner | Assess impact and residual risk, propose treatment per authority |
| Asset / data owner | Confirm data scope, classification, ownership, and return/deletion requirements |
| Information security | Identify privileges to revoke, secrets to rotate, and post-transition security controls |
| IT / operations | Hand over systems, configurations, integrations, accounts, and equipment |
| Legal | Review termination rights, surviving duties, disputes, and related clauses |
| Procurement / contract management | Handle notices, acceptance, fees, assets, and commercial duties |
| GRC / compliance | Track obligations, exceptions, evidence, and reporting |
| HR | Handle vendor staff or internal staff transitioning within scope |
| Vendor | Execute transition, return/delete data, revoke access, and provide evidence |
| Subcontractors | Complete relevant duties via the prime vendor or applicable agreements |
| Authorized leadership | Approve termination, resources, critical risks, and exception decisions |

### Illustrative RACI

| Activity | Vendor owner | Business owner | Security / IT | Legal / Procurement | GRC | Vendor |
|---|---|---|---|---|---|---|
| Initiate and coordinate | A/R | C | C | C | I | I |
| Impact assessment | C | A/R | R | C | C | C |
| Clause review | C | I | C | A/R | C | C |
| Data and service transition | C | A | R | C | I | R |
| Access and secret revocation | C | I | A/R | I | C | R |
| Data return / deletion | A | C | R | C | C | R |
| Evidence verification | C | C | R | C | A/R or assigned assurance role | C |
| Close contract and files | A/R | C | C | R | C | C |

Adjust the RACI to actual delegation of authority. Each task needs clear single-point accountability. Direct execution by the vendor does not remove the organization's oversight duty over its assets and obligations.

## 8. Managing data at termination

Data is often the most sensitive asset in a vendor relationship. The organization must know what data was shared, where it resides, who can access it, and how it is handled when the service ends.

### 8.1. Inventorying data

Inventories must cover:

- Primary data within the service.
- Copies, backups, and archives.
- Data in test or development environments.
- Logs, access records, and monitoring data.
- Export files, reports, and support attachments.
- Data processed by subcontractors.
- Credentials, keys, or secrets bound to data.
- Vendor-generated data that the organization must receive per contract.

Classify by owner, sensitivity, purpose, location, retention period, and processing basis. Do not rely solely on primary database lists because data often spans auxiliary systems.

### 8.2. Selecting data disposition options

Depending on obligations and agreements, data may be:

- **Returned:** transferred to the organization or successor vendor.
- **Exported and converted:** transformed into formats importable into the new system.
- **Deleted:** purged from environments per agreed procedures.
- **Destroyed:** physically or logically sanitized on media/archives using suitable methods.
- **Restricted retention:** retained partially under valid legal basis and duration.
- **Preserved:** placed on hold for investigations, disputes, or other duties by authorized decision.

One dataset may require multiple dispositions. For example, operational data migrates to a new system, certain records are retained under statutory duties, and temporary copies lacking legal basis are deleted.

### 8.3. Confirming return and deletion

Agree on:

- Scope of data and copies to handle.
- Format, encryption, and transfer method.
- Recipient and completeness verification method.
- Deadlines for return or deletion.
- Handling of backups and copies not immediately deletable by architecture.
- Deletion mechanisms once backup cycles expire.
- Completion evidence and certificates.
- Inspection or clarification rights.

Do not accept a generic statement that "all data has been deleted" when contracts or risk warrant greater detail. Evidence should specify scope, systems, execution date, method, exceptions, and certifying party.

## 9. Handling data requiring retention or preservation

Contract termination does not automatically void all retention obligations. Certain records may require preservation under contracts, regulations, audit requirements, investigations, or disputes. Verify basis, scope, and retention periods prior to deciding.

The process should:

1. Identify record types and owners.
2. Verify retention basis and period.
3. Separate data requiring retention from unneeded data.
4. Restrict access rights and permitted purposes.
5. Designate post-service accountability.
6. Ensure data remains retrievable when needed.
7. Set a review date or trigger condition.
8. Delete or dispose once the retention basis expires.

If evidence preservation (legal hold or internal investigation) applies, coordinate with legal, audit, or authorized incident response teams. Never arbitrarily delete data tied to incidents or disputes. Conversely, do not retain all data indefinitely merely because disposition is unclear.

For immutable backups or cyclical archives, apply mechanisms to restrict access, prevent restoration into live environments unless required, and purge on verified cycles. Handling must align with architecture, agreements, and applicable obligations.

## 10. Revoking access rights, accounts, and secrets

Access revocation is a core component of offboarding. Identify every path by which the vendor can reach assets, not just ordinary user accounts.

Checklist to review:

| Privilege or secret type | Example | Action |
|---|---|---|
| User accounts | Vendor staff accounts | Disable or revoke per schedule and conditions |
| Privileged accounts | Admin, root, or domain admin accounts | Revoke, inspect active sessions, and verify residual rights |
| Service accounts | Accounts running integrations or automated jobs | Map dependencies, reassign owner, or disable |
| API keys / tokens | API access keys, integration tokens | Revoke or rotate |
| Digital certificates | TLS, client certificates, signing certificates | Revoke, replace, or update trust stores |
| Encryption keys | Keys managed or accessible by vendor | Transfer control or rotate per plan |
| VPN and network links | VPN, allowlists, peering, or private links | Remove or restrict per target architecture |
| Remote support tools | Remote support, bastion, RMM | Revoke sessions, accounts, agents, and privileges |
| Platform accounts | Cloud console, SaaS admin, management portals | Remove access, transfer ownership, and check audit logs |
| Authentication devices | Hardware tokens, MFA devices | Recover or unbind devices |

Coordinate with service owners to avoid disabling accounts needed for handover or parallel runs. If transition access is needed, restrict scope, duration, source IPs, monitoring, and approver. At termination, perform independent verification that access is revoked.

### Secret rotation

If the vendor knew or managed shared secrets, revoking their user accounts alone may be insufficient. Evaluate rotating API keys, shared passwords, encryption keys, certificates, device passwords, CI/CD tokens, and integration credentials. Test rotations to prevent outages or losing the ability to decrypt necessary data.

## 11. Service handover and business continuity

For critical services, termination must align with transition planning so the organization continues delivering services within tolerable disruption limits.

Typical tasks include:

- Identifying dependent services and processes.
- Preparing the new vendor or internal capability.
- Migrating data and verifying completeness and integrity.
- Transferring configurations, documentation, runbooks, and architecture diagrams.
- Transferring ownership of domains, accounts, licenses, and certificates.
- Establishing connectivity and monitoring in the new environment.
- Testing functionality, security, performance, and recovery capability.
- Running in parallel if appropriate.
- Defining cutover and rollback criteria.
- Obtaining acceptance from the business owner.

### Transition controls

Before formal cutover, confirm:

1. Data is migrated and reconciled.
2. New accounts and permissions are properly scoped.
3. Monitoring and alerting are active.
4. Backups and recovery meet targets.
5. Integrations and data flows are tested.
6. Operators are trained and documented.
7. Rollback or fallback plans are viable.
8. Business owner accepts the results.

Do not shut down the old service merely because the new service is installed. Confirm the new service operates stably and handover duties are complete.

## 12. Transferring knowledge, documentation, and assets

Vendors may hold critical operational knowledge. Failure to transfer it leaves the organization dependent on former staff even after the contract ends.

Documentation to review:

- Architecture and data flow diagrams.
- Configurations, parameters, and baselines.
- Runbooks, playbooks, and incident handling procedures.
- Lists of accounts, roles, and service accounts.
- Catalogs of integrations, APIs, and dependencies.
- Backup, recovery, and testing plans.
- Maintenance, patching, and change histories.
- Records of bugs, incidents, open issues, and exceptions.
- License, contract, and support documentation.
- Operating guides, training materials, and emergency contacts.

Physical assets or storage media may include servers, network devices, authentication tokens, laptops, access badges, storage drives, and hardcopy documents. Inventory them, confirm ownership, condition, recipient, and return/destruction evidence.

For digital assets, clarify ownership of tenants, subscriptions, repositories, pipelines, admin accounts, domains, certificates, and licenses. Never leave critical platform accounts registered under a vendor employee's personal email without a valid ownership transfer mechanism.

## 13. Managing subcontractors and the supply chain

Prime vendors may engage subcontractors for hosting, support, monitoring, or data processing. Terminating the prime contract must address these dependencies as well.

Determine:

- List of participating subcontractors.
- Data and systems each party accessed.
- Direct or indirect access privileges.
- Deletion, return, and confidentiality obligations.
- Accounts, keys, and links requiring revocation.
- Evidence from subcontractors and how the prime vendor verifies it.
- Which services must transition or terminate separately.
- Surviving obligations after the prime vendor exits.

Do not accept assurances from the prime vendor without knowing how it revoked subcontractor access and handled their data. Evidence depth must match the sub-party's data, access, and criticality.

If the vendor cannot provide a complete list or evidence, document the limitation, assess risk, and escalate. Contract clauses should hold the vendor accountable for managing subcontractors and supplying closure details.

## 14. Incident handling and emergency termination

When terminating due to an incident or suspected compromise, priorities are protecting assets, cutting off access, and preserving investigative capability. Do not mechanically follow routine transition procedures if continued access poses danger.

Actions to consider per response procedures:

1. Verify the event and authorized decision-maker.
2. Isolate or restrict risky connections.
3. Revoke suspected or unnecessary access rights.
4. Rotate potentially compromised secrets.
5. Preserve relevant logs, records, and evidence.
6. Sustain services via fallback options where possible.
7. Coordinate legal, information security, service owners, and leadership.
8. Assess notification obligations to customers, partners, or authorities.
9. Record decisions, timestamps, and actions.
10. Verify post-isolation state and continue risk monitoring.

If an account or support channel must stay open during investigation, approve separately, time-bound it, and monitor closely. Never allow a former vendor continued access merely because billing or administrative paperwork is unfinished.

Relationship termination does not replace incident response. Both activities must coordinate under an incident commander and authorities defined by internal plans.

## 15. Surviving obligations after termination

Some obligations do not end with the contract. Review clauses and requirement sources to determine what remains effective.

Examples:

- Confidentiality and prohibition on unauthorized data use.
- Returning, deleting, or preserving data.
- Transition assistance and fixing residual defects.
- Supplying records, logs, or evidence upon valid request.
- Cooperating in investigations of incidents occurring during the service term.
- Protecting confidential information and intellectual property.
- Resolving claims, disputes, warranties, or indemnification per agreement.
- Retaining financial, transaction, or service records as required.
- Supporting audits or verification under surviving clauses.

Maintain a register of post-termination obligations, accountable owners, deadlines, and evidence. If the vendor must still support certain activities post-termination, govern access and support channels separately with strict limits and oversight.

## 16. Completion verification and closure criteria

Do not close a file solely because the expiration date passed or termination notice was sent. Establish explicit criteria per workstream.

| Workstream | Verification criteria | Evidence |
|---|---|---|
| Contract | Termination rights, notices, and commercial duties resolved | Notices, minutes, and contract confirmations |
| Service | Service stopped or transitioned per plan | Acceptance sign-offs, operational outputs |
| Data | Data returned, deleted, or retained under valid basis | Export reports, deletion certificates, retention lists |
| Access | Accounts, sessions, tokens, keys, and connections handled | Revocation reports, reconciliation lists, and logs |
| Assets | Organization-owned devices, media, and accounts recovered/transferred | Handover minutes, asset inventory |
| Subcontractors | Access and data at sub-parties addressed | Lists and appropriate confirmations |
| Evidence | Required records preserved and retrievable | Record catalog, storage location, and access controls |
| Surviving duties | Accountable owner, deadlines, and tracking mechanism assigned | Post-termination obligation register |
| Risk | Residual risk assessed and treated per authority | Risk register, decisions, and actions |
| Finance | Fees, assets, invoices, and balances reconciled | Reconciliation minutes and approvals |

### Closure conditions

A relationship can be considered closed when:

- Service has ceased or transitioned and been accepted.
- Data has been handled per decision and obligations.
- Access rights, secrets, and connections are revoked or rotated.
- Needed assets and documents are handed over.
- Required evidence and records are preserved.
- Post-termination obligations have assigned owners.
- Open issues and residual risks are logged, escalated, or accepted under proper authority.
- Appropriate owner confirms completion.

If an item cannot yet be completed, do not mask it by marking the whole relationship closed. Use a status such as "service closed, post-termination obligations open" and continue tracking remaining items.

## 17. Termination evidence and records

Records must enable another reviewer to reconstruct the process and verify steps were executed.

Evidence checklist may include:

- Termination decision and rationale.
- Contracts, addenda, notices, and amendments.
- Impact assessment and exit plan.
- Handover plan and acceptance results.
- Data inventory, export reports, and reconciliations.
- Deletion certificates or data disposition records.
- Lists of accounts, keys, tokens, certificates, and revocation outputs.
- Access logs before and after the termination date.
- Handover records for equipment, documents, and licenses.
- Subcontractor confirmations.
- List of surviving obligations and owners.
- Records of incidents, findings, exceptions, and related decisions.
- Residual risk assessment and approval.
- Commercial reconciliation records.
- Lessons learned and vendor profile updates.

Evidence must capture source, date, creator/confirmer, scope, and storage location. Protect records appropriately because they may contain details on architecture, weaknesses, customer data, and access privileges.

Do not retain every piece of data the vendor ever generated without purpose. Classify and retain records per retention policy, obligations, and verified preservation holds.

## 18. Tracking termination risks and metrics

Metrics help manage progress and pinpoint bottlenecks. Reference metrics:

| Metric | Meaning |
|---|---|
| On-time termination task completion rate | Measures plan execution progress |
| On-time vendor account revocation rate | Tracks post-termination access risk |
| Data with confirmed disposition status | Measures return/deletion/retention completion |
| Unrotated/unrevoked secrets or certificates | Tracks lingering technical access |
| Subcontractors lacking confirmation | Tracks supply chain gaps |
| Open transition issues | Tracks operational readiness |
| Post-termination obligations lacking owners | Detects accountability gaps |
| Transition-phase incidents or deviations | Tracks emerging risks |
| Files with complete acceptance evidence | Measures record quality |
| Time from decision to relationship closure | Tracks process efficiency |

Do not rely solely on overall completion percentages. One unrevoked admin account or one unhandled sensitive dataset can outweigh dozens of completed administrative tasks.

Reporting must highlight high-risk items, overdue tasks, unresolved dependencies, and decisions needing leadership intervention.

## 19. Practical example: terminating a managed cloud infrastructure service

An enterprise uses an external vendor to manage cloud infrastructure. The vendor holds administrative access to several accounts, supporting deployments, monitoring, and backups. The enterprise decides to transition operations to an internal team and a new vendor.

### 19.1. Scoping

Assets and dependencies to review:

- Cloud tenants or accounts.
- Servers, virtual networks, databases, and storage.
- Administrative and service accounts.
- API keys, tokens, certificates, and encryption keys.
- Deployment pipelines and configuration repositories.
- Monitoring, logging, and alerting systems.
- Backups, snapshots, and customer data.
- Architecture diagrams, runbooks, and operational schedules.
- Subcontractors with access or data processing roles.

### 19.2. Transition plan

| Phase | Tasks | Illustrative owner |
|---|---|---|
| Preparation | Review contract, inventory assets and dependencies | Vendor owner, Legal, IT |
| Design | Build target architecture, permissions, and data migration plan | Service owner, Security |
| Testing | Migrate sample data, test functionality and recovery | IT, new vendor |
| Cutover | Final data sync, shift traffic, confirm service health | Business owner, IT |
| Offboarding | Revoke accounts, rotate secrets, remove old links | Security, Cloud operations |
| Post-termination | Verify data deletion, collect docs, close obligations | Vendor owner, GRC, Legal |

### 19.3. Critical control checkpoints

**Admin privileges:** the organization must create and test the new team's admin access before revoking the outgoing vendor's access if continuity is required. Post-cutover, all legacy accounts must be reconciled and revoked.

**Keys and secrets:** identify which secrets the vendor knew or could access. Rotate on schedule, test integrations, and store evidence.

**Data and copies:** reconcile migrated data, identify lingering snapshots and backups, mandate handling per valid basis, and obtain confirmation.

**Logs:** preserve logs needed for audits or investigations before stopping old access and services.

**Recovery:** test recovery in the new environment before relying solely on the new vendor.

### 19.4. Emergent situation

During offboarding, the organization discovers a service account created by the outgoing vendor is still used by a pipeline. Disabling it immediately without replacement could break deployments. Leaving it indefinitely leaves unmonitored access risk.

The service owner must map the dependency, create a new organization-controlled service identity, update configurations, test, and then disable the old account. During transition, the old privilege must be restricted, monitored, and given an expiration date. Evidence includes account lists, configuration changes, test results, and deactivation logs.

The example shows offboarding requires understanding dependencies before revoking access. The goal is ending vendor privileges while maintaining continuity and traceability.

## 20. Common mistakes

**Relying solely on contract expiration dates.** Plans are needed for transition, data, access, assets, and post-termination duties.

**No exit strategy from the start.** Data migration, assistance, and deletion terms must be evaluated during vendor selection.

**Revoking access too early without assessing dependencies.** Can disrupt services or block handover; schedule and control interim access instead.

**Revoking user accounts while forgetting technical secrets.** API keys, tokens, service accounts, and certificates may remain active.

**Handling data only in primary systems.** Backups, snapshots, test environments, logs, and subcontractors also require attention.

**Demanding full deletion without checking retention duties.** Verify legal basis, segregate data, and preserve required records.

**Trusting generic confirmations.** Evidence must specify scope, systems, method, date, and exceptions.

**Skipping replacement service testing.** Installation does not equal readiness; test functionality, security, and recovery.

**Ignoring subcontractors.** Prime contract closure does not prove sub-party access and data were handled.

**Closing files while post-termination duties remain.** Assign owners and continue tracking surviving obligations.

**Failing to preserve logs and evidence.** Halting services or wiping data before archiving records can destroy investigation and accountability capability.

## 21. Case study exercise

An organization engages an external vendor to operate a customer support platform. The vendor accesses customer records, application logs, a ticketing system, and several administrative accounts. The organization decides to transition to a new vendor when the current contract expires in 45 days.

Initial review uncovers:

- No complete inventory of vendor staff accounts exists.
- Several API tokens are shared between old and new environments.
- Ticket data may contain personal data and attachments.
- The vendor uses a subcontractor for after-hours support.
- Backup handling post-termination is undefined.

### Tasks

1. Identify assets, data, access rights, and dependencies for offboarding scope.
2. Build a 45-day plan with handover, testing, revocation, and verification milestones.
3. Assign roles across vendor owner, business owner, Security/IT, Legal, GRC, and vendor.
4. Determine how to handle ticket data, attachments, logs, and backups.
5. Propose how to rotate shared API tokens without service disruption.
6. Specify evidence to collect from the prime vendor and subcontractor.
7. State criteria to confirm the relationship is closed and surviving obligations are managed.

### Analysis guide

First, inventory user accounts, privileged accounts, service accounts, API tokens, connections, systems, and data. Reconcile against IAM, the ticketing platform, logs, and vendor-supplied lists. Verify the subcontractor list to identify who accessed data or systems.

The 45-day plan should prioritize mapping data and dependencies upfront; preparing the target system and testing data migration; then cutting over service, rotating tokens, and revoking access on schedule. If running in parallel, restrict and monitor outgoing vendor access under an approved window.

Ticket data must be classified by purpose, retention duties, and contract requirements. The organization may migrate part to the new vendor, retain specific records under verified basis, and delete unneeded portions. Backups need a dedicated plan for duration, access controls, and disposition evidence.

Evidence includes account lists and revocation outputs, token rotation logs, data reconciliation reports, deletion certificates or retention catalogs, subcontractor confirmations, new service acceptance minutes, and surviving obligation files. The relationship should close only when criteria are verified or remaining items have assigned owners, deadlines, and appropriate decisions.

## 22. Knowledge self-check

**Question 1.** Why must vendor relationship termination be managed as a risk process?

- A. Because halting payments automatically removes all access rights.
- B. Because data, access rights, dependencies, assets, and obligations can persist after the contract end date.
- C. Because vendors must always keep data indefinitely.
- D. Because only procurement holds responsibility.

Answer: **B**. Termination must address services, data, privileges, assets, evidence, and surviving obligations.

**Question 2.** Why inventory accounts and secrets prior to offboarding?

Suggested answer: To map all access paths and avoid overlooking service accounts, API tokens, certificates, keys, and connections the vendor could still use.

**Question 3.** Should all data be deleted immediately upon contract expiration?

Answer: **Do not decide mechanically**. Verify return/deletion terms, retention obligations, preservation holds, and data scope; then segregate and handle per valid basis.

**Question 4.** When may vendor access be retained during transition?

Suggested answer: When an approved need exists, with clear scope and duration, least privilege, suitable monitoring, an accountable owner, and a specific revocation date. For compromise risks, prioritize isolation and emergency response procedures.

**Question 5.** Why review subcontractors when terminating a prime contract?

Suggested answer: Because subcontractors may still hold data, accounts, or connections. The organization must verify disposition across the entire relevant supply chain.

**Question 6.** What evidence helps confirm data has been handled?

Suggested answer: Data inventories, export and reconciliation reports, deletion certificates, processing logs, system scope, execution date, confirming party, and documented exceptions.

**Question 7.** When can a termination record be closed?

Suggested answer: When the service has stopped or transitioned and been accepted; data, access, secrets, assets, and evidence are handled; surviving obligations have owners; and risks are assessed and decided under proper authority.

---

Vendor relationship termination is a critical phase in third-party governance. When an organization prepares an exit strategy early, assesses impact, executes controlled transition, handles data and access rights, preserves evidence, and monitors surviving obligations, it can reduce dependency risk, sustain operations, and demonstrate clear accountability after the service ends.
