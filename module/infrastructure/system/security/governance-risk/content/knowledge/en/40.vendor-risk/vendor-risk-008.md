# Vendor exit plan

A vendor exit plan is a controlled plan to transition services, data, processes, and responsibilities away from a vendor when an organization decides to terminate, replace, or must stop using a service. The plan defines trigger conditions, authorized decision-makers, operational continuity options, asset and data transfer methods, access revocation, subcontractor handling, and verification that obligations are complete.

Within the **SECURITY_GOVERNANCE_RISK** module, a vendor exit plan is part of third-party risk governance and resilience. A contract containing a termination clause is insufficient to ensure the organization can leave a vendor safely. The organization also needs to know whether data can be exported, whether a replacement system is ready, whether integrations can be migrated, whether operations can continue during transition, and whether proof of data deletion is verifiable.

A strong plan must be built before a crisis occurs, tailored to service criticality, updated when architecture or contracts change, and tested at an appropriate level. During an emergency exit, the organization may have to act under tight timelines, incomplete data, or an uncooperative vendor; such scenarios must be anticipated in the plan.

## 1. Why Do We Need a Vendor Exit Plan?

An organization may need to leave a vendor for many reasons: contract expiration, strategic shifts, service consolidation, poor performance, cost increases, information security incidents, legal changes, vendor insolvency, or failure to meet business requirements.

Without preparation, leaving a vendor can cause:

- Disruption to critical services and business processes.
- Data loss, missing metadata, or inability to reconstruct data structures.
- Data exposure during export, transfer, or handover.
- Vendor access privileges remaining active after contract end.
- Unrevoked service accounts, API keys, certificates, or encryption keys.
- Data lingering in replicas, logs, caches, or subcontractor systems.
- Failure to meet data retention, return, or deletion deadlines.
- Loss of operational knowledge, configurations, documentation, or processing history.
- Inability to transition to a replacement vendor within required timeframes.
- Unresolved costs, disputes, or contractual obligations.

An exit plan helps organizations prepare alternatives, assign responsibilities, control transition risks, and prove the relationship ended properly.

## 2. Distinguishing Exit Plans from Contract Termination and Business Continuity

These concepts are related but not identical.

| Concept | Focus | Key question |
|---|---|---|
| Contract termination | Ending contractual rights and obligations | When and under what conditions does the contract end? |
| Vendor exit plan | Transitioning services, data, access, and duties away from the vendor | How do we leave the vendor safely and under control? |
| Business continuity plan | Sustaining operations during disruption | How does the business continue during and after an incident? |
| Disaster recovery plan | Restoring systems and data after an incident | How is technology recovered within RTO/RPO? |
| Transition plan | Moving from current state to target model | What are the handover and parallel-run steps? |
| Data portability | Ability to export and move data to another environment | Can data be migrated completely and used? |

Contract termination is a legal or commercial event. An exit plan encompasses the technical, business, information security, and governance work needed to end a service. Business continuity may be activated concurrently to sustain operations during exit.

## 3. Scope of an Exit Plan

Scope must reflect the actual service and all assets, data, access privileges, or processes dependent on the vendor.

It may include:

- Services, products, modules, and environments in use.
- Contracting legal entity and affiliated units.
- Input data, generated data, derived data, and metadata.
- User accounts, service accounts, APIs, tokens, and certificates.
- Integrations, data flows, network links, and dependent systems.
- Configurations, business rules, workflows, and custom code.
- Logs, reports, tickets, audit records, and transaction history.
- Backups, archives, caches, and copies at subcontractors.
- Equipment, physical assets, keys, badges, and issued documents.
- Personnel, knowledge, runbooks, and support contacts.
- Contracts, licenses, SLAs, DPAs, and surviving commitments.
- Post-termination retention, return, deletion, and support duties.

Do not limit an exit plan to primary UI data. Data replicas, logs, metadata, analytics data, attachments, and integration credentials may also need migration or handling.

## 4. Identifying Services and Criticality

Exit plan granularity must match service criticality and risk. A low-criticality support service may need a simple plan; a vendor operating payments, identity, customer data hosting, or a SOC needs a deeper plan.

Determine:

- Which business processes depend on the service?
- Does the service support essential operations?
- How many users, customers, and transactions are affected?
- What data is processed and how sensitive is it?
- What are the RTO, RPO, and maximum tolerable outage?
- Are alternatives or manual workarounds available?
- What is the degree of integration and customization?
- Are there subcontractors or shared dependencies?
- Are there specific legal, contractual, or retention obligations?

Link the exit plan to the BIA, service catalog, vendor register, risk register, and system architecture. Any change increasing criticality or dependency should trigger a plan review.

## 5. Types of Exit Triggers

Exits may be planned ahead or executed as emergencies.

| Trigger type | Example | Characteristics |
|---|---|---|
| Expiration or non-renewal | Contract reaches end date and organization picks another vendor | Time available to prepare if schedules are tracked |
| Strategic shift | Platform consolidation or insourcing | Requires transition planning and resource allocation |
| Performance failure | Chronic SLA breaches or quality decline | May require remediation attempts prior to termination |
| Security risk | Severe incident or controls no longer adequate | May require isolation, privilege restriction, and rapid exit |
| Compliance/legal | Vendor fails obligations or applicable rules change | Requires legal and compliance coordination |
| Financial risk | Vendor insolvency or operational cessation | May lack time and vendor support |
| Ownership change | M&A or change of control | Requires reassessing risk and contract terms |
| Vendor-initiated termination | Vendor sunsets product or declines renewal | Organization must protect transition rights |
| Widespread outage | Prolonged service unavailability | May trigger emergency exit |

Plans should specify which triggers require assessment, which require exit preparation, and which authorize emergency exit under delegated authority.

## 6. Distinguishing Planned Exit and Emergency Exit

**Planned exit** is leaving a vendor with preparation time, typically tied to contract expiration, strategic migration, or selecting a new vendor. It enables phased execution, parallel testing, and cost optimization.

**Emergency exit** occurs when the organization must rapidly leave or isolate a vendor due to a security incident, severe outage, loss of viability, or untenable obligations. Time constraints can complicate data migration, verification, and handover.

| Aspect | Planned exit | Emergency exit |
|---|---|---|
| Timeline | Can follow a scheduled roadmap | Urgent, potentially compressed |
| Data | Can inventory and test-export beforehand | May need to prioritize critical data |
| Replacement service | Can deploy and run in parallel | May require interim workarounds |
| Vendor | Usually available to coordinate | May be uncooperative or unavailable |
| Access | Revoked per transition schedule | May require immediate isolation or revocation |
| Risk | Primarily migration errors and leftovers | May include compromise, data loss, and disputes |
| Decision | Per project governance | Per emergency procedures and authority |

Both types require evidence preservation, data protection, and decision documentation. Emergency exit does not mean bypassing legal or contractual obligations; invoke appropriate emergency mechanisms and document rationale for any exceptions.

## 7. Determining the Exit Strategy

Not every exit requires moving the entire service to another vendor. Organizations can choose from several strategies depending on dependency and internal capability.

Common options:

- **Replace:** substitute the vendor with another provider offering equivalent functionality.
- **Repatriate:** bring the service back to internal infrastructure or teams.
- **Replatform:** move workloads to another platform while preserving most functionality.
- **Refactor:** modify applications or processes to reduce proprietary dependencies.
- **Consolidate:** merge multiple services or vendors into another model.
- **Retire:** decommission the service if no longer needed.
- **Temporary fallback:** use an interim solution while building the target solution.

Evaluate feasibility, cost, time, skills, transition risks, business impact, and data obligations. Selected options need documented rationale, approver, and success criteria.

## 8. Establishing Triggers, Criteria, and Decision Authority

Plans must define who holds authority to initiate an exit, escalate to emergency exit, or suspend operations.

Elements to define:

- Trigger conditions and required evidence.
- SLA thresholds or incident severity levels.
- Risk exceeding appetite.
- Legal or contractual events.
- Approval authority level.
- Personnel authorized to trigger emergency plans.
- Leadership and stakeholder notification mechanisms.
- Recording of rationale, timestamps, and decisions.
- Halt or rollback conditions during transition.

A decision matrix can be built:

| Condition | Suggested action | Authority |
|---|---|---|
| Contract nearing expiration, risk within limits | Initiate planned exit | Vendor owner and business owner |
| Prolonged SLA breach | Trigger remediation and evaluate exit | Service owner, procurement, risk |
| Severe incident affecting data | Isolate, respond to incident, and assess emergency exit | Incident commander and delegated authority |
| Vendor loses operational viability | Activate BCP and alternative options | Leadership per continuity plan |
| Mandatory obligations unmet | Restrict or terminate per legal counsel | Authorized executive and legal/compliance |

Matrices must align with internal policies. Never impose generic authorities or thresholds across all organizations.

## 9. Mapping Dependencies Before Transition

Service migration can fail if the organization does not know which systems rely on the vendor.

Map:

- Applications and business processes using the service.
- APIs, webhooks, network links, and authentication mechanisms.
- Inbound and outbound data flows.
- Service accounts, keys, tokens, and certificates.
- Automated jobs, schedules, and integrations.
- Reports, dashboards, and alerting rules.
- Subcontractors and foundational services.
- Support staff and processes.
- Backup, recovery, and archival systems.
- Related contracts or licenses.

Diagrams must capture direct and indirect dependencies. Verify with system owners, as architecture docs may omit integrations added during operations.

An overlooked dependency can leave the new application running while a background job, report, or data flow keeps calling the old service.

## 10. Inventorying Data for Migration

Data is one of the hardest aspects of vendor exit. Inventory data by purpose, source, format, owner, and protection requirements.

The inventory may cover:

- Core business data.
- Master and reference data.
- Transaction history and customer records.
- Attachments, images, and documents.
- Metadata, tags, classifications, and relationships.
- Configurations, workflows, and business rules.
- Logs, audit trails, and access history.
- Reports, dashboards, and analytics data.
- Backup and archival data.
- Derived data, caches, and temporary copies.
- Keys, certificates, or details needed to decrypt data, following approved key management processes.

Not all data must move to the new system. Some must be retained for archival obligations; some must be deleted; some must reside in an independent records repository. Decisions must rest on purpose, obligations, retention policies, and data subject rights where applicable.

## 11. Evaluating Data Portability and Export Formats

Data portability is the ability to extract data in a format usable in the target system or appropriate archive.

Verify:

- Are export formats documented?
- Can all data and metadata be exported?
- Are relationships among records preserved?
- Are there volume, rate, or export-count limits?
- Are bulk export APIs or tools available?
- Is data encrypted or bound to proprietary formats?
- Can completeness and integrity be verified post-export?
- Is vendor support or special permissions required?
- Are export and support fees specified in the contract?

A CSV file is not necessarily a complete export if data includes relationships, attachments, history, permissions, and workflows. Clearly define what must transfer and how it is verified.

Test-export sample data before signing or during operations, especially for critical services. Do not wait until termination day to discover data cannot be fully exported.

## 12. Protecting Data During Transfer

Data transfer can introduce risks of leakage, alteration, loss, or unauthorized access.

Safeguards to consider:

- Approve data scope and recipients.
- Encrypt in transit and at rest.
- Use approved transfer channels.
- Authenticate recipients and enforce access controls.
- Restrict access duration and scope.
- Log export, transfer, download, and import activities.
- Compute hashes or use suitable integrity checks.
- Protect keys and secrets used for decryption.
- Never send production data over unauthorized test channels.
- Delete staging copies after verification per policy.

If data contains personal or sensitive details, assess legal basis, purpose, destination, and applicable requirements. Do not migrate all data to a new system if only a subset is needed for ongoing operations.

## 13. Verifying Data Completeness and Integrity

After export and import, verify data is complete, consistent, and usable.

Checks may include:

- Reconciling record counts by category.
- Comparing control totals or aggregate values.
- Sampling records and data relationships.
- Verifying attachments and metadata.
- Checking character encoding, time zones, and date-time formats.
- Comparing file hashes or checksums.
- Checking consistency between source and target.
- Verifying access permissions and classifications post-import.
- Reconciling open transactions and processing states.
- Confirming business users can work with the data.

Do not treat upload success alone as verification. Data can transfer in exact counts while losing relationships, permissions, history, or business meaning.

Acceptance records must document scope, methodology, counts, discrepancies, verifiers, and handling of unmigrated data.

## 14. Transitioning Services and Sustaining Operations

Exit plans must describe how to maintain service throughout transition. For critical processes, running the old vendor and new solution in parallel may be required for a period.

Typical activities include:

- Defining the target system and readiness criteria.
- Preparing infrastructure, accounts, and access privileges.
- Configuring integrations and data flows.
- Migrating data in batches or at a cutover freeze point.
- Testing functionality, security, and performance.
- Running in parallel where needed.
- Defining the official switchover moment.
- Monitoring errors and metrics post-transition.
- Having a rollback plan if criteria fail.
- Shutting down old links and services after verification.

Define RTO/RPO and outage tolerance per service. If recovery times cannot be met, explicitly present the impact and obtain authorized decisions prior to execution.

## 15. Cutover and Rollback Plans

Cutover is the moment operations switch from the old vendor to the new solution. Rollback is reverting to the prior state or activating an alternate option if cutover fails.

A cutover plan should document:

- Start time and entry conditions.
- Commander and participating teams.
- Pre-migration data state.
- Write-freeze or data-sync cutoff times.
- Sequence for switching DNS, APIs, links, and permissions.
- Post-cutover functional checks.
- Go/no-go criteria.
- Communication channels and escalation paths.
- Rollback options and decision cutoff time.
- Exit criteria for the transition window.

Rollback is not always straightforward. If the new system has already ingested new transactions or data, reverting to the old system can cause lost or duplicate records. Define reverse-sync methods, handling of in-flight transactions, and points of no return.

## 16. Identity Management and Access Revocation

Upon termination, revoke all access for the vendor and related parties. Coordinate this with cutover to avoid revoking too early (causing disruption) or leaving access active after it is no longer needed.

Checklist to verify:

- Vendor employee accounts.
- Admin and emergency accounts.
- Service and integration accounts.
- API keys, tokens, certificates, and SSH keys.
- VPNs, bastion hosts, and private network connections.
- Access to cloud consoles, tenants, and repositories.
- Remote support and physical access privileges.
- Shared accounts or embedded application credentials.
- Privileges of subcontractors and support teams.

After revocation, inspect logs and permission lists to confirm no valid access remains. For secrets potentially known by the vendor, rotate related keys, passwords, tokens, and certificates.

## 17. Handling Assets, Configurations, and Operational Knowledge

Services often include non-data assets requiring handover or recovery.

These may include:

- Hardware, servers, network gear, and storage media.
- Accounts, licenses, certificates, and keys.
- Source code, scripts, configurations, and templates.
- Architecture documentation, runbooks, and operational guides.
- Integration diagrams and dependency lists.
- Known error lists and backlogs.
- Change history and design decisions.
- Contact lists, on-call schedules, and escalation procedures.
- Intellectual property or documentation created under contract.

Clarify ownership and usage rights for each asset. Not all vendor code or tools transfer; rely on contracts and licenses.

Knowledge transfer should include handover sessions, documentation, walkthroughs, and confirmation that the receiving team can operate independently. Receiving files alone does not prove knowledge was adequately transferred.

## 18. Managing Subcontractors and the Supply Chain During Exit

Direct vendors may engage subcontractors for hosting, support, data processing, or infrastructure. Exit must encompass these parties too.

Determine:

- Which subcontractors hold data or access privileges?
- Do they hold separate data copies or logs?
- How does the direct vendor confirm access revocation?
- At which tiers is data deleted?
- Do any sub-vendors need to maintain temporary support post-termination?
- Are there separate accounts, certificates, or links with subcontractors?
- Can proof of deletion and access revocation be provided?

Do not accept verbal assurance from the direct vendor alone if contracts or risk levels require stronger proof. Require the vendor to confirm coordination and gather appropriate evidence from subcontractors.

## 19. Returning and Deleting Data

Ending a service usually requires returning, retaining, or deleting data per applicable duties. Not all data is deleted immediately; some records may require retention by law, contract, or legal hold.

Determine for each data type:

- Must it be returned to the organization?
- Must it move to a new system or archive?
- Are there post-termination retention duties?
- Must it be deleted from primary systems, replicas, caches, and test environments?
- Do subcontractors hold copies?
- Is the deletion method suited to the media and architecture?
- In what form is proof of deletion provided?
- Who verifies and approves retention exceptions?

Logical deletion, crypto-erasure, or media destruction may be needed depending on storage and requirements. Never claim data is physically destroyed if the actual method is logical deletion or waiting for backup expiration cycles.

## 20. Deletion and Retention Confirmation Evidence

Deletion evidence must describe scope and method, not merely a generic confirmation email.

Records should include:

- In-scope data categories and systems.
- Completion date and time zone.
- Deletion or destruction method.
- Handled environments, replicas, and subcontractors.
- Retained exceptions and legal basis.
- Executor and verifier identities.
- Technical evidence or certificate of destruction where available.
- Handling procedure for backups not immediately deletable.
- Expected completion date for remaining retained items.

If data must remain retained under an obligation, define purpose, access controls, duration, and subsequent deletion criteria. Never retain data indefinitely simply because an offboarding workflow is missing.

## 21. Preserving Evidence and Audit Records

During exit, organizations may need to preserve evidence of control operation, transactions, incidents, approvals, and obligation fulfillment.

Identify:

- Logs and audit trails to retain.
- Tickets, approvals, and change histories.
- Service and SLA reports.
- Incident and investigation evidence.
- Access review records.
- Data handling and deletion records.
- Migration test and acceptance reports.
- Handover minutes and asset confirmations.
- Communications and decisions tied to disputes.

Evidence needs provenance, timestamps, access controls, and retention periods. When exporting logs from a vendor, preserve metadata and verify integrity. Check for legal holds or investigation needs prior to deleting data.

## 22. Contractual Clauses Supporting Exit

Exit plans require contractual backing. Negotiating data export rights only after a dispute begins severely limits transition options.

Clauses to consider:

- Notice periods and termination rights.
- Termination for breach, incidents, or service changes.
- Transition assistance and post-termination support window.
- Data export formats, scope, and deadlines.
- Fees for export, storage, and transition support.
- Data access rights during transition.
- Post-termination confidentiality and data handling duties.
- Return of assets, documents, and credentials.
- Data deletion and subcontractor confirmations.
- Rights to inspect or receive evidence.
- Handling of data subject to mandatory retention.
- Liability for in-flight transactions and disputes.
- Conditions for transferring licenses or usage rights.
- Assistance if the vendor ceases operations.

Clauses must be reviewed by legal, procurement, information security, and business owners. Distinguish contractual rights from technical feasibility; a right to export data does not guarantee data is reusable.

## 23. Exit Project Organization and Responsibility Matrix

An exit often involves multiple teams. Establish a lead, workplan, milestones, and issue-resolution mechanisms.

| Role | Responsibility |
|---|---|
| Executive sponsor | Approve decisions and resources |
| Business owner | Define business requirements and service continuity criteria |
| Vendor owner | Coordinate vendor and contractual commitments |
| Procurement | Manage notices, contracts, and commercial terms |
| Legal/compliance | Review obligations, disputes, and retention |
| Information security | Manage security risks, access, and evidence |
| Privacy/data protection | Oversee transfer, return, and deletion of personal data |
| IT/architecture | Design migration, integrations, and technical steps |
| Operations/service owner | Sustain service, cutover, and support |
| Business continuity | Interim workarounds, RTO/RPO, and exercises |
| Data owner | Confirm data scope, quality, and permissions |
| Internal audit/risk | Independent review or risk tracking per role |

RACI can clarify who is Responsible, Accountable, Consulted, and Informed for each activity. Every critical activity needs one clearly Accountable role so teams do not assume another group will execute it.

## 24. Establishing Timelines, Checkpoints, and Success Criteria

Timelines must reflect contract notice periods, technical complexity, and criticality.

Reference phases:

1. Kickoff and decision approval.
2. Inventory scope and dependencies.
3. Confirm replacement vendor or internal option.
4. Prepare data, infrastructure, and access.
5. Test export/import and transition.
6. Parallel run and business acceptance.
7. Cutover and enhanced monitoring.
8. Revoke old access and connections.
9. Return assets, delete data, and verify.
10. Close contract, archive evidence, and capture lessons learned.

Success criteria must be measurable, for example:

- Target service meets functional and security requirements.
- In-scope data migrated and reconciled.
- No critical transactions or jobs left behind.
- RTO/RPO and outage limits met or formally approved.
- Old access privileges revoked.
- Data returned, retained, or deleted as required.
- Assets and documentation handed over.
- Contractual obligations closed or transferred to accountable contacts.

Never close the project simply because the contract end date arrived. Verify completion criteria and resolve outstanding items.

## 25. Testing and Exercising the Exit Plan

An untested plan can hide false assumptions about data, permissions, timelines, or vendor support.

Testing formats:

- Tabletop exercise simulating vendor cessation.
- Test-exporting data and verifying import into the target system.
- Piloting transition for a subset of users or workloads.
- Testing restoration from independent backups.
- Auditing privilege lists and revocation workflows.
- Communication drills when a vendor is unresponsive.
- Verifying data deletion and confirmation processes.
- Testing operations while the old service is isolated.

Define objectives, scope, participants, safety guardrails, expected results, and stop criteria. Never execute destructive or disruptive tests in production without approval and safeguards.

Exercises must generate remediation actions, owners, and deadlines. Update plans after every test or actual incident.

## 26. Managing Risks During the Transition Phase

The transition phase carries elevated risk because two environments operate concurrently, data is replicated, and permissions expand for deployment teams.

Potential risks:

- Data drift between old and new systems.
- Duplicate or dropped transactions.
- Temporary privileges left unrevoked.
- Misconfigured data transfer channels.
- Data copies persisting outside scope.
- Old vendor continuing access post-cutover.
- Operations unclear on which system is the system of record.
- Emergency rollback failing during transition errors.

Management controls:

- Designate the system of record at each stage.
- Restrict temporary access and enforce expiration dates.
- Log transition activities.
- Reconcile data before and after each batch.
- Establish cutover windows and go/no-go criteria.
- Maintain on-call staffing and escalation paths.
- Apply enhanced post-transition monitoring.
- Revoke unneeded access and connections.

Assess residual risk during transition separately from steady-state risk in the target environment.

## 27. Handling an Uncooperative Vendor

During an emergency exit or dispute, a vendor may withhold data, delay handover, or restrict access. Plans must specify fallback options grounded in contractual rights and technical capabilities.

Preparatory measures:

- Maintain data or configuration backups per policy.
- Independently archive critical logs and evidence.
- Periodically test data export capability.
- Keep copies of operational docs and integration diagrams.
- Identify lawful emergency access rights.
- Embed transition assistance in contracts.
- Identify legal contacts and dispute workflows.
- Prepare replacement vendors or fallback options.
- Identify priority data to preserve first.

Never access vendor systems without authorization or extract data beyond permitted rights. When access is disputed, partner with legal and pursue appropriate contractual and legal remedies.

## 28. Closing the Relationship and Confirming Completion

Once services transition, confirm all exit duties are fulfilled or assigned to accountable owners.

Closure checklist may include:

- Old service decommissioned or restricted per plan.
- Vendor users and accounts revoked.
- Related API keys, tokens, certificates, and keys handled.
- Network links, VPNs, and integrations closed.
- Data returned, retained, or deleted.
- Subcontractors confirmed data handling and access revocation.
- Equipment, badges, and assets returned.
- Licenses and usage rights terminated or transferred.
- Required logs, evidence, and records preserved.
- Invoices, termination fees, and commercial duties reconciled.
- Open findings and actions assigned owners.
- Risk register, vendor register, and CMDB updated.

Relationship closure requires independent sign-off commensurate with criticality. For remaining exceptions, document scope, rationale, deadlines, and approval authority.

## 29. Managing Data Subject to Ongoing Retention

Some data cannot be deleted immediately at service end due to legal, tax, contractual, investigative, or legal hold duties. Retention must remain controlled.

Document:

- Data category and legal basis for retention.
- Owner and authorized viewers.
- Retention purpose and duration.
- Storage location and custodian.
- Protective controls and logging.
- Conditions to lift legal holds.
- Review date and deletion trigger time.
- Proof of deletion once obligations expire.

Never leave retained data in active service accounts or under broad access by the former vendor. Move data into an environment with proper ownership and controls.

## 30. Exit Evidence and Records

Exit records must let reviewers understand why the exit decision was made, what work occurred, and how obligations were resolved.

Evidence may include:

| Category | Examples |
|---|---|
| Decision | Approval minutes, triggers, risk assessment |
| Scope | Service, data, asset, and dependency inventories |
| Contract | Termination notice, support terms, reconciliations |
| Data transfer | Export/import reports, checksums, reconciliations |
| Service transition | Test results, cutover, rollback, and acceptance |
| Access | Account lists, revocation logs, secret rotation confirmations |
| Assets | Handover records for equipment, docs, and licenses |
| Data deletion | Deletion certificates or confirmations, retention exceptions |
| Subcontractors | Confirmations of data handling and access revocation |
| Closure | Checklists, closure minutes, remaining actions |

Each evidence item needs an Evidence ID, source, timestamp, collector, scope, storage location, and access controls. Protect evidence from tampering and retain per applicable schedules.

## 31. Exit Readiness Metrics

Readiness can be tracked before an exit trigger ever occurs.

| Metric | Meaning |
|---|---|
| Exit plan coverage | % of critical vendors with approved exit plans |
| Exit plan review currency | % of plans reviewed on schedule |
| Data export test success | % of test exports meeting requirements |
| Data portability coverage | % of critical data with export formats and migration plans |
| Tested exit time | Exit duration verified through testing |
| Alternative readiness | Readiness level of replacement options |
| Access revocation completion | % of old privileges revoked and verified |
| Data deletion evidence coverage | % of data scope with disposition evidence |
| Open exit dependencies | Number of dependencies lacking mitigation plans |
| Exit action overdue | Number of overdue exit actions |

Each metric needs a definition, data source, owner, frequency, threshold, and breach action. Never judge readiness solely by document existence; factor in actual test outcomes.

## 32. Workflow for Managing a Vendor Exit Plan

A workflow can be implemented in the following steps:

1. Identify the vendor, service, and criticality.
2. Define triggers, objectives, and decision authority.
3. Map data, assets, privileges, and dependencies.
4. Choose exit strategy and replacement option.
5. Identify contractual, legal, privacy, and retention requirements.
6. Plan data, service, and knowledge migration.
7. Design cutover, rollback, and business continuity options.
8. Test data export, recovery, and transition capabilities.
9. Execute transition, monitor, and accept.
10. Revoke access, connections, and assets.
11. Return, retain, or delete data and gather evidence.
12. Close contract, update records, and capture lessons learned.

~~~mermaid
flowchart TD
    A[Exit trigger] --> B[Approve and define scope]
    B --> C[Map services, data, and dependencies]
    C --> D[Select strategy and replacement]
    D --> E[Prepare data, systems, and contracts]
    E --> F[Test and exercise]
    F --> G{Meet go/no-go criteria?}
    G -->|No| H[Remediate or trigger fallback]
    H --> F
    G -->|Yes| I[Cutover and sustain service]
    I --> J[Reconcile data and accept]
    J --> K[Revoke old access and links]
    K --> L[Return, retain, or delete data]
    L --> M[Close contract and archive evidence]
~~~

The workflow needs clear checkpoints. Do not advance to the next step if data is unreconciled, target systems fail readiness criteria, or old access privileges lack controls.

## 33. Practical Example: Exiting a SaaS CRM Vendor

An organization decides to migrate its CRM to another platform as the current contract expires. The CRM holds customer data, interaction history, attachments, workflows, and sales integrations.

**Scope:** inventory customer records, transaction history, files, metadata, permissions, APIs, workflows, reports, logs, and subcontractors.

**Preparation:** select the new CRM, export formats, field mappings, permissions, and parallel-run window. Test-export a sample dataset and verify record relationships, attachments, time zones, and permissions.

**Transition:** freeze sync cutoff, perform final export, import to the new system, reconcile counts and control totals, and test workflows and integrations. Business users validate critical functions.

**Cutover:** switch users and integrations to the new system. Monitor login errors, transactions, reports, and syncs. Keep rollback ready during the approved window.

**Closure:** revoke vendor accounts, API keys, and connections; request data return or deletion; verify copies at subcontractors; archive evidence and close the contract.

If part of the data must be retained for compliance, move that subset into an archive with restricted access and clear retention dates.

## 34. Practical Example: Emergency Exit from an Outsourced SOC After a Severe Incident

An organization must leave an outsourced SOC vendor after discovering the vendor's access was compromised. The SOC holds access to SIEM, EDR, ticketing, and response tools.

**Emergency priorities:**

1. Activate incident commander and emergency decision mechanisms.
2. Isolate or restrict vendor access per approved plan.
3. Preserve logs, tickets, access sessions, and forensic evidence.
4. Rotate potentially exposed credentials, tokens, certificates, and keys.
5. Shift monitoring to internal teams or a backup provider.
6. Verify log sources and alerts remain operational.
7. Revoke access for former vendor staff and subcontractors.
8. Evaluate forensic data, copies, and records requiring retention.
9. Execute appropriate notification, cooperation, and termination clauses.
10. Review residual risk and test operations of the replacement SOC.

Never delete logs or accounts before preserving evidence and securing monitoring continuity. Action sequencing must be coordinated by the incident commander and authorized roles.

## 35. Common Pitfalls

- Recording only contract expiration dates without a transition plan.
- Waiting until an incident occurs to test data export capability.
- Failing to map APIs, service accounts, and integrations.
- Migrating only core data while omitting metadata, logs, and attachments.
- Treating upload success as proof of data completeness.
- Failing to define RTO/RPO and go/no-go criteria.
- Lacking rollback plans or handling for in-flight transactions.
- Revoking access too early (causing outages) or too late (leaving residual access).
- Forgetting service accounts, API keys, certificates, and subcontractor access.
- Accepting generic deletion confirmations without scope and exceptions.
- Deleting data while legal holds or retention duties apply.
- Failing to test exit plans and fallback options.
- Lacking an accountable owner for remaining items.
- Closing contracts before verifying assets, data, and access disposition.

## 36. Vendor Exit Plan Self-Review Checklist

| Question | Required evidence or action |
|---|---|
| Are service and criticality defined? | Vendor register, BIA, and Service ID |
| Are triggers and decision authorities clear? | Trigger, approval, and escalation matrix |
| Are direct/indirect dependencies mapped? | Architecture, API, data, and subcontractor maps |
| Is there an exit strategy and replacement option? | Exit strategy, replacement vendor, or internal option |
| Is data to migrate, retain, or delete inventoried? | Data inventory and retention requirements |
| Have data export and import been tested? | Portability test and reconciliation results |
| Are cutover and rollback plans in place? | Runbook, go/no-go, and rollback conditions |
| Are RTO/RPO and outage tolerance defined? | BIA, SLA, and acceptance criteria |
| Is there a plan to revoke access and secrets? | Access inventory, rotation, and revocation checklist |
| Are subcontractors included in scope? | Subcontractor register and disposition confirmations |
| Is there proof of data return and deletion? | Certificates, logs, exceptions, and legal holds |
| Have assets and knowledge been handed over? | Handover minutes, docs, and training records |
| Does the contract support exit? | Notice, portability, and transition assistance clauses |
| Has the exit plan been tested? | Tabletop, migration test, or failover exercise |
| Are closure records and owners assigned? | Closure checklist, residual risk, and sign-off |

## 37. Learning Outcomes Self-Check

After completing this lesson, learners should be able to:

1. Explain the role of a vendor exit plan in third-party risk management.
2. Distinguish an exit plan from contract termination, business continuity, and disaster recovery.
3. Define exit scope, triggers, and decision-making authority.
4. Distinguish planned exit from emergency exit.
5. Map services, data, assets, privileges, and dependencies.
6. Evaluate data portability, completeness, and integrity during migration.
7. Design cutover, rollback, and operational continuity plans.
8. Revoke access privileges, service accounts, and credentials.
9. Manage subcontractors and data return, retention, and deletion.
10. Build relationship closure evidence and track residual risk.
11. Test exit readiness and refine plans from results.

A vendor exit plan helps organizations maintain control when a vendor relationship changes or ends. When triggers, authority, data, dependencies, transitions, access revocation, and post-termination duties are clearly prepared, organizations reduce disruption, protect assets, and demonstrate responsible vendor exit.
