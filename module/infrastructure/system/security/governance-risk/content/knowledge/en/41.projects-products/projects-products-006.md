# Legacy system risk: identification, assessment, and governance in projects and products

A legacy system is an older system still used by an organization to operate processes, store data, or deliver part of a service. A system may be considered legacy due to end-of-support technology, rigid architecture, reliance on outdated hardware or software, missing documentation, difficulty recruiting suitable skills, or inability to meet current demands. Age alone is only one signal; a long-running system that remains supported, well-controlled, and fit for purpose does not automatically carry high risk.

In information security risk governance, legacy systems commonly create a gap between current requirements and the system's technical and operational capabilities. This gap can heighten risks of intrusion, data loss, disruption, transaction errors, or failing organizational obligations. Risks can also emerge during projects to replace, upgrade, or integrate legacy systems with modern products.

Governing legacy risk must therefore happen continuously: during asset inventorying, architecture reviews, project planning, product development, operations, data migration, and system retirement. The objective is to understand which goals the system supports, what the organization still depends on, which scenarios could materialize, and who holds accountability for deciding treatment.

## 1. Identifying a legacy system

Do not classify a system as legacy merely because it has run for many years. Evaluate technical, operational, and business characteristics together.

| Signal | Common manifestations | Why it matters |
|---|---|---|
| End of support | Operating system, database, device, or software no longer receives vendor security patches. | New vulnerabilities may lack official fixes; the organization must rely on compensating measures or replacement. |
| Outdated technology | Legacy protocols, weak algorithms, unmaintained libraries, or hard-to-process data formats. | Compatibility and protection levels may fall short of current requirements. |
| Rigid architecture | Monolithic applications, tight coupling, unclear interfaces, or manual deployments. | A small change can cause unexpected side effects and prolong remediation times. |
| Missing documentation | Lack of data-flow diagrams, recovery guides, or complete integration descriptions. | Operations teams struggle to understand the system and may overlook vital dependencies. |
| Skill scarcity | Only a handful of staff understand source code, configs, or incident procedures. | Attrition or unavailability of key personnel can halt support. |
| Vendor dependency | Hardware, software, or services receive only limited support; contracts hard to renew. | The organization may fail to obtain patches, spare parts, or timely assistance. |
| Inadequate controls | Lacks strong authentication, logging, granular authorization, encryption, or monitoring. | Incident detection and prevention capabilities may fall below requirements. |
| Inability to meet new needs | Fails to support current scale, integrations, reporting, or privacy demands. | The system can block product goals and force manual workarounds. |

A legacy system can span multiple components: applications, servers, databases, network gear, industrial equipment, embedded firmware, scripts, spreadsheets, file-exchange interfaces, and manual workflows. Inventorying only servers while omitting supporting artifacts leads to underestimating risk scope.

## 2. Understanding context and dependency levels

Before assessing risk, determine which goals the legacy system serves and what happens if it stops operating. An old system might be negligible if already superseded; conversely, a small app handling payment confirmations or controlling essential equipment can carry high criticality.

Discovery should clarify:

- **Business owner:** the unit accountable for the processes and outcomes supported by the system.
- **Technical owner:** the team responsible for configuration, operations, maintenance, and recovery.
- **Assets and data:** stored data types, sensitivity, integrity demands, and availability windows.
- **Dependent processes:** activities that halt or revert to manual workarounds if the system drops.
- **Integrations:** systems sending data to or receiving data from legacy via batch jobs, APIs, queues, or file exchanges.
- **Suppliers:** parties supplying licenses, support, spare parts, hosting, or maintenance.
- **Recovery targets:** Recovery Time Objective (RTO), Recovery Point Objective (RPO), and tolerable disruption.
- **Relevant obligations:** contractual, audit, retention, data protection, or regulatory requirements.

Data-flow and dependency diagrams must reflect actual paths—including service accounts, admin connections, scheduled jobs, data copies, and third parties. Interviewing operators is essential because some dependencies live solely in local scripts or manual workflows absent from architecture docs.

## 3. Writing legacy risk scenarios

Labels like "old system," "expired server," or "technical debt" are not clear risk scenarios. Describe the cause, potential event, and consequence to objectives.

Use this structure:

> Due to **[condition or cause related to the legacy system]**, **[risk event]** may occur to **[system, data, or process]**, leading to **[consequence for operations, customers, or organizational obligations]** within **[assessment period]**.

Example:

> Due to the server running an end-of-support operating system unable to receive new security patches, an attacker could exploit a vulnerability on a service reachable from the corporate network to compromise the server, exposing order data and disrupting transaction processing.

This scenario can be refined with follow-up questions: is the server externally reachable; which ports/services are open; what data sits on it; is network segmentation enforced; how are admin accounts protected; are logs monitored; have backups been test-restored?

One system can hold multiple distinct scenarios. For instance, vulnerability exploitation, hardware failure, data corruption during migration, and loss of operational knowledge differ in causes, consequences, and treatments. Never lump them into one vague risk that blurs ownership and remedies.

## 4. Common risk categories

### 4.1. Vulnerabilities and lack of security support

Once a vendor stops supporting a product, the system may stop receiving patches for new flaws. Outdated components may also be incompatible with modern security tooling. Exposure climbs when systems have broad connectivity, process sensitive data, or hold privileged accounts.

Assessments must identify exact components and versions, support status, exposure levels, known flaws, feasibility of mitigations, and expected remaining operational lifespan. Avoid looking solely at a vulnerability's "critical" label while ignoring reachability and deployment context.

### 4.2. Authentication and access management

Legacy systems may rely on shared accounts, static passwords, outdated authentication schemes, or stale permissions never reviewed. Some applications cannot support multi-factor authentication or integrate with modern identity providers.

Risks include dormant accounts staying active, departed staff retaining access, over-privileged service accounts, or inability to trace who executed an action. Organizations must inventory accounts, owners, purposes, permissions, authentication methods, and revocation workflows.

### 4.3. Loss of data integrity and quality

Outdated data formats, undocumented business rules, or unvalidated integration interfaces can produce corrupted, missing, or duplicate records. One bad record can cascade across multiple systems via automated syncs.

These risks are particularly acute in data migration projects. Establish authoritative data sources, transformation rules, exception handling, count and value reconciliations, and sign-off authorities.

### 4.4. Availability and recovery capability

Aging hardware can be hard to replace; spares may be unavailable; backup software might drop platform support; recovery steps might depend on a single specialist. A system can hum along smoothly yet remain unrecoverable after a major outage.

Assess hardware health, spare parts, redundancy configs, power/network dependencies, mean time to repair, backups, restore capability, and manual fallback procedures. A backup is valuable only if it restores within required time and data-loss limits.

### 4.5. Encryption, protocols, and integrations

Legacy systems may use deprecated protocols, weak cryptographic algorithms, expired certificates, or hard-to-rotate key schemes. Integrations over flat files, shared folders, or unmonitored links heighten tampering or leakage risks.

Teams must map connections, exchanged data, authentication methods, encryption in transit and at rest, integration endpoint privileges, integrity checks, and failure handling.

### 4.6. Supplier and supply chain dependencies

An application might run solely on hardware or licenses from a defunct or discontinued vendor. Support could rely on special contracts, external contractors, or scarce parts. If a vendor alters products or ceases service, the organization may lack transition runway.

Assess contract status, support expiration, substitutability, access to source code or docs, data portability, subcontractors, and single-vendor lock-in.

### 4.7. Knowledge loss and key-person dependency

Long-lived systems often leave only a few individuals understanding how they run. Business rules may reside only in personal memory, local scripts, or stale docs. If those people leave or become unavailable, the organization risks losing incident handling or change capability.

Suitable measures include interviews, documenting workflows, version-controlling code and configs, knowledge transfer, cross-training backups, and testing task execution without relying on one person.

### 4.8. Transition and modernization risks

Replacing legacy reduces long-term risks while introducing transition risks: data loss, downtime, mapping errors, broken integrations, misprovisioned access, or unready users. Running two systems in parallel can cause data divergence and expand the attack surface.

Modernization decisions therefore require migration, testing, reconciliation, recovery, communication, training, access management, and decommissioning criteria.

## 5. Assessing risk levels

Legacy risk assessments must evaluate both likelihood and consequences for each scenario. Qualitative scales or quantitative data can be used depending on criticality and available metrics.

### Assessing likelihood

Factors increasing likelihood include:

- End-of-support components or unpatchable flaws.
- Network exposure or numerous integration paths.
- Legacy accounts, broad privileges, or weak authentication.
- Insufficient monitoring, segmentation, and detection controls.
- Prior similar incidents or anomalous indicators.
- Upcoming changes increasing load, users, or exposure.

Likelihood-reducing factors should be credited only with evidence. For instance, network segmentation reduces reachability, but actual firewall rules, exceptions, and management paths must be verified.

### Assessing impact

Consequences must be evaluated across multiple dimensions:

| Impact dimension | Questions |
|---|---|
| Confidentiality | Which data could be accessed or disclosed? Is customer or personal data involved? |
| Integrity | Which transactions, configs, records, or decisions could be altered? |
| Availability | Which processes halt? How long does recovery take? |
| Financial | What are recovery, downtime, replacement, or contractual costs? |
| Customer and reputation | Are customers impacted, losing trust, or forced to alter service usage? |
| Legal and compliance | Are notification, retention, data protection, or audit obligations affected? |
| Safety and operations | Does the system control physical processes or essential operations? |

Never judge impact solely by hardware replacement cost. A low-cost server can still support an essential workflow or hold vital data.

### Inherent, current, and target residual risk

- **Inherent risk:** baseline risk before accounting for existing controls.
- **Current risk:** risk today after factoring in operating controls with verified effectiveness.
- **Target residual risk:** expected remaining risk once planned treatments finish.

Never record target risk as achieved when a project has only secured budget or started work. Current risk updates only upon evidence of configuration, scope, operation, and test outcomes.

### Illustrative scoring matrix

Organizations may score likelihood and impact on a 1–5 scale and multiply them to aid prioritization:

\[
\text{Risk score} = \text{Likelihood} \times \text{Impact}
\]

For example, likelihood 4 and impact 5 yield a score of 20. Thresholds for low, medium, high, or critical must be defined by the organization. Multiplication is a sorting convention, not exact probability or monetary loss. Preserve component scores, scenarios, rationale, and special override rules. A system controlling essential operations may warrant senior escalation even if its composite score appears moderate.

## 6. Gathering evidence on legacy systems

Reliable assessments combine documentation, technical telemetry, and operational insight. Sources include:

| Source | Information to verify |
|---|---|
| Asset inventory | Owner, version, location, environment, criticality, and support status. |
| Config and vulnerability scans | Outdated components, open services, weak configs, and known flaws. |
| Network and data-flow diagrams | Connections, zones, interfaces, file-exchange points, and data recipients. |
| Identity management | User accounts, service accounts, privileged rights, and authentication schemes. |
| Logs and alerts | Access events, changes, errors, anomalies, and log retention duration. |
| Incident records | Past incidents, resolution times, root causes, and open actions. |
| Contracts and vendor info | Support, licenses, spare parts, expirations, and alternatives. |
| Backup and restore results | Data scope, actual recovery time, recovery points, and drill outcomes. |
| Operator interviews | Manual tasks, undocumented dependencies, and tribal knowledge. |
| Project records | Upgrade plans, exception decisions, budgets, and retirement milestones. |

If active scanning risks disrupting an old system, choose minimally invasive collection methods, coordinate with the system owner, and note evidence limitations. Never run tests likely to destabilize production without authorization.

## 7. Selecting treatment options

Not every legacy system needs immediate replacement. Decisions must balance risk, criticality, cost, technical feasibility, timing, and business dependencies.

| Option | When potentially suitable | Governance considerations |
|---|---|---|
| Retain with controls | System remains needed, risk within thresholds, and reliable compensating controls exist. | Acceptance expiration, monitoring, exceptions, contingency plans, and review triggers. |
| Remediate in place | Components can upgrade, configs harden, or controls add without full replacement. | Compatibility, testing, change windows, and rollback capability. |
| Isolate or restrict | Cannot patch immediately, but access paths and blast radius can be shrunk. | Network segmentation, access limits, monitoring, admin paths, and exception checks. |
| Upgrade or replatform | Can move to supported versions or platforms while keeping most functionality. | Compatibility, integration testing, data integrity, and vendor support. |
| Refactor or replace | Old architecture blocks controls, scalability, or product goals. | Project scope, target architecture, data migration, training, and budget. |
| Retire | Process replaced or system no longer delivers required value. | Residual dependencies, compliant archival, access revocation, and secure data deletion. |

### Retain with controls

If continued operation is necessary, the decision must state rationale, approver, scope, duration, and compensating controls. For instance, an unsupported OS can sit in an isolated network zone, reachable only via managed jump hosts, with restricted privileged accounts, traffic monitoring, and heightened review cadence. These measures reduce attack vectors without turning the platform into a supported system.

### Phased modernization

Replacing components incrementally lowers risk and avoids massive big-bang cutovers. However, parallel-run periods require tight governance over access rights, data synchronization, operational ownership, and clear cutover milestones. If two systems write data simultaneously, define which source is authoritative at each stage.

### System retirement

Retiring an application goes beyond powering off a server. Confirm no active users, scheduled jobs, APIs, service accounts, certificates, keys, data copies, or downstream links remain. Data must be archived, migrated, or deleted per purpose, contracts, and applicable requirements. Revoke licenses, access rights, DNS records, routing, and vendor accounts where appropriate; retain completion evidence.

## 8. Integrating legacy risk into project governance

Legacy upgrade or replacement projects frequently face schedule and budget pressure. Reviewing risks only right before launch can reveal too late that data fails to migrate, the new system lacks an essential feature, or safe rollback is impossible.

Embed risk governance into project decision gates:

| Phase | Risk activities | Criteria to advance |
|---|---|---|
| Initiation | Define objectives, scope, owners, dependencies, and related systems. | Asset inventory, business goals, and accountable owners established. |
| Discovery and design | Assess current state, risk scenarios, security, privacy, and recovery needs. | Target architecture and risk treatment plans approved. |
| Build and test | Test security, integrations, performance, data, authorization, and recovery. | Material defects resolved or covered by valid exception decisions. |
| Cutover rehearsal | Trial data migration, reconciliation, traffic shift, rollback, and parallel run. | Evidence of passing cutover criteria and viable rollback plan. |
| Go-live | Verify permissions, monitoring, support, backups, response plans, and residual risk acceptance. | Authorized leadership approves based on evidence. |
| Stabilization and handover | Track incidents, clear backlogs, train operators, and confirm proper legacy shutdown. | Operational owner accepts handover and dependencies are resolved. |

### Security requirements in project design

The target architecture must specify authentication, authorization, encryption, logging, key management, segmentation, backup, recovery, vulnerability management, and monitoring requirements. Requirements must tie to risk scenarios and testable verification. For example, if admin account compromise is a risk, specify account hardening, session limits, activity logging, and privilege revocation.

### Data migration controls

Migration plans must detail sources, targets, field mappings, transformation rules, bad-data handling, encryption in transit, temporary privileges, and approvers. After every dry run or production migration, reconcile record counts, total values, referential integrity, and critical fields.

Never wipe legacy data sources right after the first migration completes. Define target data validation criteria, observation windows, rollback readiness, and retention/deletion decisions for source data. Restrict access to migration staging copies too.

### Rollback plans and continuity

Rollback plans must specify trigger conditions, decision-makers, reverse-sync data scope, handling of transactions created during cutover, and the cutoff window for safe rollback. If the new system has already processed transactions the legacy system cannot ingest back, rollback may not work as assumed.

Rehearsals must simulate key failure modes: integration errors, data mismatches, performance drops, and lost connectivity. Document drill outcomes alongside defects, owners, and fix deadlines.

## 9. Governing legacy within the product lifecycle

Not every legacy system belongs to a standalone replacement project. Some serve as foundational components of live customer-facing products. Product teams must factor legacy risk into development, operational, and support roadmaps.

Useful practices include:

- Maintain a component and version inventory covering libraries, OSes, data platforms, and external services.
- Track end-of-support dates and plan upgrades before dependencies turn critical.
- Place technical debt and security risks into the product backlog with owners, priorities, and definitions of done.
- Design security, privacy, and resilience requirements into new features from inception.
- Maintain regression testing so altering one component does not break legacy functions.
- Establish version deprecation policies, customer communications, and sensible migration paths.
- Monitor defects, incidents, performance, recovery times, and security exceptions in production.

Decisions to retain an aging component require periodic re-evaluation. As users, data, or connections grow, risk levels can rise even when software stays unchanged. Similarly, a patch or isolation control may lower risk and buy migration runway, but requires explicit expiration dates and review conditions.

## 10. Example: governing risk of a legacy ERP system

An enterprise runs an ERP system deployed over ten years ago managing orders, inventory, and receivables. Its host OS is end-of-support. Custom scripts generate several reports, and only two operations staff understand the workflows. The ERP exchanges data with a new sales portal via shared file folders and processes critical financial transactions.

### Context and scenarios

The project team notes: the ERP remains the system of record for receivables; customer and transaction data sit in its database; the server cannot take new security patches; admin permissions have not been reviewed recently; recovery procedures have not been thoroughly rehearsed.

Recorded scenarios include:

| ID | Risk scenario | Potential impact |
|---|---|---|
| L-01 | Due to the unsupported platform and services exposed on a broad network zone, attackers could exploit flaws to compromise the ERP server. | Customer data exposure, transaction tampering, or order processing outage. |
| L-02 | Due to unreviewed and shared admin accounts, unauthorized personnel may retain access or perform untraceable actions. | Altered receivables data, hindered investigations, and lack of accountability. |
| L-03 | Due to file-folder exchanges lacking full reconciliation, transaction files may be altered, duplicated, or dropped. | Mismatched inventory, orders, or financial figures. |
| L-04 | Due to operational knowledge concentrated in two staff, their unavailability could stall incident handling and recovery. | Prolonged downtime and heightened risk of operator mistakes. |
| L-05 | Due to untested recovery against current software and data versions, the firm may fail to restore ERP within target timeframes. | Extended halt to order processing and receivables reconciliation. |

### Assessment and decision

The team uses an internal 1–5 matrix. For L-01, they provisionally rate likelihood 4 and impact 5 given the unsupported platform, network reachability, and vital data. A score of 20 maps to high priority under illustrative thresholds. Scores carry documented assumptions and update once network configs and actual flaws are inspected.

The enterprise cannot replace the ERP overnight due to ongoing financial reconciliations and replacement testing. Executive management approves a two-phase plan:

1. **Interim risk reduction:** segment the ERP network zone, allow connections solely from approved integration points, enforce managed jump hosts for admin work, audit accounts, prune unneeded access, heighten monitoring, verify backups, and run recovery drills.
2. **Controlled replacement:** map data, confirm authoritative sources, run multiple test migrations, reconcile transactions, test permissions and integrations, rehearse rollbacks, train users, and set criteria to shut down legacy ERP.

Interim controls lower exploitability and limit blast radius, yet cannot eliminate the unsupported-platform risk. Accepting residual risk requires explicit approver, expiration, KRIs, contingencies, and criteria to halt or accelerate migration.

### Evidence prior to decommissioning

Before powering off the ERP, the team confirms receivables and inventory reconcile; archival reports are exported; integrated systems point to the new source; user access is removed; service accounts, keys, and certs are revoked; data is archived or wiped per policy; contracts and licenses are settled; and approval records plus test outcomes are archived.

## 11. Roles and responsibilities

Legacy risks often cut across departments. Assign a single risk owner and clarify who supplies evidence, implements controls, and approves decisions.

| Role | Responsibilities |
|---|---|
| Risk owner | Track scenarios, propose treatments, and report residual risk levels. |
| Business owner | Define impact, tolerable disruption, and functional needs. |
| System owner | Maintain inventory, configs, operations, access, and recovery plans. |
| Architects and project teams | Design migration, testing, integration, and rollback approaches. |
| Information security | Evaluate threats, flaws, controls, monitoring, and security evidence. |
| Data management | Define authoritative sources, data quality, retention, and reconciliation. |
| Procurement and vendor management | Track contracts, support, licenses, and third-party dependencies. |
| Leadership or risk committee | Approve exceptions, budgets, and risk acceptance exceeding team authority. |

One individual may wear multiple hats in smaller organizations, yet approval authority and execution duties must stay distinct. Business outcome owners must participate in deciding tolerable downtime or data discrepancies.

## 12. Metrics for tracking legacy risk

Key Risk Indicators (KRIs) detect shifts in exposure. Indicators require definitions, data sources, update frequencies, owners, alert thresholds, and breach actions.

| KRI | Tracking method | Breach action |
|---|---|---|
| % of legacy assets inventoried | Legacy assets with documented owner, version, and dependencies / total discovered assets. | Complete inventorying and verify unowned assets. |
| Exposed end-of-support components | Count of unsupported OSes, apps, libraries, or devices with network links or vital data. | Audit reachability, apply compensating controls, and update replacement roadmap. |
| Overdue critical vulnerabilities | Open flaws past approved remediation deadlines. | Re-assess exposure, restrict access, or seek time-bound exception approval. |
| Unreviewed privileged accounts | Accounts lacking owners or unverified access needs. | Revoke, lock, or re-certify before deadline. |
| Recovery drill pass rate | % of exercises meeting target RTO/RPO and data scope. | Build remediation plans and re-run drills. |
| Unresolved dependencies | Count of interfaces, jobs, or vendors lacking plans for legacy shutdown. | Add to migration plan and assign owners. |
| Exception handling progress | Count of expired or unapproved exceptions. | Escalate to authorized tier and re-evaluate continued operation. |

Avoid reporting merely the raw count of legacy systems. An isolated unsupported box holding zero vital data with a ready fallback differs starkly from a broadly connected system processing core transactions. Read KRIs alongside context, scenarios, and control effectiveness.

## 13. Managing exceptions and risk acceptance

Valid reasons may justify running a legacy system for a limited window: replacement unready, data migration blocked, specialized gear lacking substitutes, or immediate shutdown causing severe disruption. In such cases, govern exceptions under tight control.

An exception record should document:

- Affected system, assets, and risk scenarios.
- Rationale for continued operation and protected business goals.
- Current risk level, evidence, and assessment limits.
- Compensating controls, operators, and effectiveness checks.
- Risk owner and authorized approver.
- Start date, expiration date, and re-evaluation conditions.
- Remediation or replacement plan, budget, and milestones.
- KRIs, alert thresholds, and actions if conditions deteriorate.

Accepting risk does not offload accountability onto engineering teams. Authorized decision-makers must grasp potential consequences, exposure duration, and viable options. Expired exceptions require re-assessment; never auto-renew solely because a replacement project slipped.

## 14. Common pitfalls

**Equating age with risk.** An old system can be tightly controlled; a brand-new system can ship misconfigured. Base evaluations on scenarios, dependencies, and evidence.

**Inventorying only servers.** Scripts, service accounts, appliances, interfaces, data copies, and manual processes create major risks. Map every dependency.

**Assuming unpatchable means unmitigable.** Restrict reachability, segment networks, monitor traffic, prune privileges, and prepare recovery. Verify and time-bound compensating controls.

**Replacing systems without migration governance.** Projects can trigger data corruption, broken integrations, or fresh outages. Run test migrations, reconcile, rehearse, and prepare rollbacks.

**Focusing only on go-live day.** Old systems often keep active accounts, links, data, and jobs long after cutover. Enforce shutdown criteria and decommissioning evidence.

**Relying on a single key person.** Undocumented tribal knowledge heightens operational fragility. Document, cross-train, and test backups.

**Treating replacement plans as active controls.** Risk drops only after controls deploy and pass checks. Until then, govern present exposure with active safeguards.

**Renewing exceptions indefinitely.** Every exception requires an owner, expiration, re-review trigger, and concrete resolution plan.

## 15. Legacy system risk governance checklist

### Identification and discovery

- [ ] Systems, versions, components, owners, and vendors are inventoried.
- [ ] Support status and end-of-support dates are verified.
- [ ] Dependent data, processes, and services are identified.
- [ ] Network diagrams, data flows, interfaces, and service accounts are reviewed.
- [ ] Operational docs, recovery steps, and staff knowledge are checked.

### Assessment and decision

- [ ] Risk scenarios describe cause, event, and consequence.
- [ ] Likelihood and impact cite evidence, assumptions, and review periods.
- [ ] Existing controls are verified by evidence.
- [ ] Risk levels are compared against appetite and tolerance.
- [ ] Retain, remediate, isolate, upgrade, replace, or retire options are evaluated.
- [ ] Risk owner and acceptance authority are assigned.

### Projects and transition

- [ ] Security and privacy requirements are embedded in design.
- [ ] Data migration, reconciliation, and testing plans are approved.
- [ ] Integrations, permissions, and parallel operations are controlled.
- [ ] Rollback and continuity plans are rehearsed.
- [ ] Go-live criteria and residual risk acceptance conditions are clear.
- [ ] Training, handover, and post-launch support are prepared.

### Decommissioning and monitoring

- [ ] Legacy accounts, keys, certs, links, and jobs are processed.
- [ ] Data is archived, migrated, or wiped per requirements.
- [ ] Decommissioning evidence and owner confirmations are archived.
- [ ] KRIs, alert thresholds, and trackers are established.
- [ ] Exceptions carry expirations and undergo periodic reviews.

## 16. Connecting legacy governance to long-term goals

Legacy system risks typically reflect years of accumulated choices around architecture, investment, procurement, change control, and maintenance priorities. Solving these risks therefore goes beyond patching one flaw or swapping one box. Organizations must see which goals each system supports, which risks are accepted, and what ongoing maintenance truly costs.

A well-governed legacy portfolio shows which systems need immediate isolation, which merit upgrades, which require replacement projects, and which should shut down. Decisions rest on risk scenarios, technical evidence, business impact, migration plans, and accountable owners.

When legacy risk is woven into project and product governance, organizations prevent cutover surprises, protect vital data and services, direct resources to top priorities, and substantiate decisions before leadership, customers, and auditors.
