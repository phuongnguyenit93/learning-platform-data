# Aligning Security, Privacy, and Applicable Obligations

A service may run stably from a technical standpoint yet still not be production-ready if the team does not know which security, privacy, contractual, and regulatory requirements apply to it. These requirements can stem from laws where the organization operates, industry sectors, data categories processed, customer commitments, vendor terms, certification standards, or internal policies. They typically govern how data is collected and used, where it is stored, who may access it, retention periods, safeguards, incident handling, and evidence required during audits.

Requirements assessment is the process of identifying obligation sources, evaluating applicability scope, translating each requirement into concrete controls, assigning accountable owners, and collecting evidence demonstrating controls operate in practice. The goal is not generating a lengthy list of standards, but answering: which requirements actually apply to this service, why they apply, who is accountable, which controls satisfy them, and what evidence proves it.

In the `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS` module, this assessment is part of pre-production service evaluation. `SERVICE_NAME` defines the operational readiness scope spanning ownership, SLIs/SLOs, capacity, alerting, runbooks, and incident response; `SERVICE_NAME_DESCRIBE` emphasizes evidence-based Operational Readiness Review decisions. Consequently, engineering, Security, Privacy, Legal/Compliance, Operations, and business owners must collaborate to turn obligations into verifiable requirements across design, deployment, and operations.

## Distinguishing Requirement Sources and Obligation Types

Not every document bearing the word "standard," "policy," or "compliance" carries the same nature. A statutory obligation, contractual clause, voluntary standard, and internal policy may mandate similar safeguards while differing in legal basis, scope, and consequences. Explicitly record sources to avoid falsely claiming that a single certification automatically satisfies every law or contract.

| Source | Examples | Verification Questions |
|---|---|---|
| Laws and regulations | Statutes, decrees, circulars, sector rules where the organization or users fall in scope | Which entities, activities, data, subjects, and territories are in scope? Which version is in force? |
| Customer contracts | Data Processing Agreements, security schedules, SLAs, audit or incident notification clauses | Which services, customers, data types, and committed timelines are specified? |
| Vendor contracts | Cloud, SaaS, processors/subprocessors, support or storage services | What data may the vendor process, where, for how long, and which obligations must it support? |
| Standards or frameworks | ISO/IEC 27001, ISO/IEC 27701, SOC 2, NIST, PCI DSS, or industry frameworks | Which organizational commitments, certifications, audit scopes, or customer demands trigger this framework? |
| Internal policies | Security policies, privacy policies, retention policies, access control standards | Which policies apply to the service, environment, data, and operations team? |
| Risk decisions | Approved risk acceptances, exceptions, control waivers | Who holds authority to accept, under what limits, expiration, and compensating controls? |

Framework examples in the table help identify candidate sources to review. Never assume every service falls under PCI DSS, SOC 2, ISO certification, or any particular law. Applicability depends on the organization's role, actual operations, data, customers, geography, contracts, and authorized scoping decisions.

### Laws, Contracts, and Standards Do Not Substitute for One Another

An organization may hold certification under a standard while remaining bound by distinct statutory obligations or contractual clauses. Conversely, a contract may require audit reports or shorter notification deadlines than internal policy. Keep separate sources and rationales in the requirements register.

When requirements conflict or diverge, do not pick the easiest clause to satisfy. Record the conflict, identify the authoritative interpreter, and establish order of precedence. Legal/Compliance or Privacy owners must confirm conclusions regarding laws and contracts; engineers provide technical facts and demonstrate feasibility.

## Defining Applicability Scope

Before diving into individual clauses, define the service boundary. If scope is unclear, the team may overlook a data-processing system or misapply requirements from another product.

### Identifying Organizational Entities and Roles

Specify the operating legal entity, business unit, contracting entity, the party determining processing purposes, and the party executing processing under the business model. An organization may act as a data controller in one activity and as a processor following customer instructions in another. Roles must be determined per specific activity, not solely by company or service name.

For each service, identify:

- Legal entity or unit owning the service and signing contracts.
- Markets, countries/regions served, and target user groups.
- Customer types: consumers, enterprises, public sector, or regulated industries.
- Organization's role in each data activity.
- Related legal entities, parent/subsidiaries, or support units affecting data and access.
- Vendors, subprocessors, and data recipients.

Never infer legal scope solely from cloud region placement. Storage location is one factor, yet place of incorporation, operations, user residency, service type, and processing role can also matter.

### Identifying Data and Processing Purposes

Inventory data by purpose, not merely by database table. A system may process account details, identifiers, contact info, transactions, payments, location, telemetry, user content, support logs, and partner-supplied data. Each category has distinct sensitivity and requirements.

For each data category, record:

- Data subjects and collection sources.
- Business purpose and processing basis established by authorized roles.
- Data fields, sensitivity level, and direct/indirect identifiability.
- Source systems, storage locations, replicas, caches, logs, backups, and derived data.
- People or workloads with access.
- Recipients, processors/subprocessors, and data transfer flows.
- Retention period, deletion method, archival, and hold handling.
- Processes for fulfilling data subject requests where applicable.

Data classification must be granular enough to drive controls. For example, operational logs may lack user content yet still contain IPs, user IDs, emails, or tokens. Pseudonymized data can still be re-linked using auxiliary info; never assume it has become anonymous data.

### Defining Architecture and System Boundaries

Diagram data flows and service boundaries from collection through deletion. Include frontend/mobile clients, API gateways, services, databases, object storage, queues, analytics, observability, backups, support tools, identity providers, and external vendors. Capture administrative and support access flows, since staff or vendors may view production data through secondary tools.

Applicability boundaries must encompass:

- Production and environments containing production data or copies.
- Cloud accounts/projects/subscriptions, regions, clusters, namespaces, and network zones.
- Databases, object stores, caches, message brokers, search indexes, and data warehouses.
- CI/CD, secrets managers, logging/monitoring, and backup platforms.
- Support, ticketing, CRM, analytics, and administrative tooling.
- Processors/subprocessors and partner integrations.
- Staff, on-call engineers, contractors, and workload identities with access.

An architecture diagram need not capture every implementation detail, but must show where data flows, where controls enforce rules, and who owns each boundary. If a flow is unclear, record it as a gap to verify rather than omitting it from scope.

## Process for Determining Applicable Requirements

Assessments can follow the sequence below. Legal/Compliance and Privacy owners decide obligation interpretations; service owners and engineers determine system implementation.

```mermaid
flowchart TD
    A[Lock service, legal entity, and boundaries] --> B[Inventory data, purposes, and flows]
    B --> C[Gather laws, contracts, standards, and policies]
    C --> D[Evaluate applicability conditions per requirement]
    D --> E{Applicable?}
    E -- Yes --> F[Translate into control objective and owner]
    E -- No --> G[Record non-applicability rationale and confirmer]
    E -- Unclear --> H[Escalate to Legal/Privacy/Compliance]
    H --> D
    F --> I[Map controls, evidence, and tests]
    G --> J[Review requirements register]
    I --> J
    J --> K[ORR checks gaps, exceptions, and readiness]
```

### Step 1: Gather Authoritative Sources

Collect current documents from organizationally recognized sources: official legal texts, signed contracts, data processing addenda, approved internal policies, certification scopes, and audit requirements. Record version, effective date, document owner, storage location, and confirmer.

Never rely on a blog post, outdated checklist, or contextless search result to conclude legal obligations. Reference materials can raise questions, yet applicability decisions must rest on authoritative sources and accountable interpreters.

### Step 2: Break Requirements into Assessable Units

A single long clause can contain multiple requirements. Split it into smaller obligations, each with a subject, action, object, condition, timeline, and evidence. For instance, a requirement to "protect data and notify incidents per contract" can break down into access control, encryption, logging, detection, escalation, impact assessment, and notification workflow.

Do not paste an entire chapter of a standard into a single checkbox. Define the target outcome and verification method in the context of the service.

### Step 3: Evaluate Applicability Conditions

For each obligation, document:

- Does it apply directly to the legal entity or service?
- Are there triggering conditions, such as data category, processing role, customer type, industry, or territory?
- Are exceptions or applicability thresholds stated in the source?
- Does the service fall inside a certification/audit or contractual scope?
- Do third parties or dependent systems introduce additional obligations?
- Who holds authority to confirm the conclusion?

Outcomes should be `APPLICABLE`, `NOT_APPLICABLE`, or `NEEDS_REVIEW`. Never mark `NOT_APPLICABLE` merely because data is missing or implementation is unknown. Every non-applicability conclusion needs a rationale and confirmer.

### Step 4: Translate Requirements into Control Objectives

Legal or contractual requirements typically describe desired outcomes rather than mandating exact technologies. For example, an access restriction requirement may be met with SSO, RBAC, JIT, approvals, and auditing; control selection depends on architecture and risk.

Write measurable control objectives: "Only approved identities can access sensitive production data; permissions are time-bound; actions are logged and reviewed." Then map them to policies, configurations, procedures, tests, and evidence.

### Step 5: Assign Owners and Evidence

Each requirement needs an accountable owner, implementer, reviewer, and evidence source. Evidence must prove controls operate in the relevant environment and scope, not merely that documentation was written.

### Step 6: Assess Gaps, Exceptions, and Risks

If a control is missing or evidence is insufficient, log the gap, impact, priority, interim measures, owner, and deadline. If an exception is needed, identify approval authority, scope, expiration, re-evaluation triggers, and residual risk. Never allow indefinite exceptions or use one blanket approval for unrelated requirements.

## Requirements Register

The requirements register is the central record managing obligations applicable to the service. It tracks sources, scopes, interpretations, control mappings, owners, evidence, statuses, and changes. The register should maintain version history and link to source documents with appropriate access controls.

### Recommended Fields

| Field | Contents |
|---|---|
| Requirement ID | Stable identifier for the obligation |
| Source type | Law/regulation, contract, standard, internal policy, or risk decision |
| Source reference | Document name, clause/section, version, and source location |
| Effective/review date | Effective date, review date, and next reassessment date |
| Applicability | Applicable, not applicable, or needs review |
| Applicability rationale | Conditions, facts, and basis for the conclusion |
| Scope | Legal entity, service, data, region, environment, and involved parties |
| Obligation | Requirement decomposed into a verifiable unit |
| Control objective | Target control outcome |
| Control implementation | Policy, technical control, process, or contractual mechanism |
| Owner/approver | Accountable owner and interpretation confirmer |
| Evidence | Logs, reports, configs, tests, contracts, approvals, or records |
| Test method | How control operation is verified |
| Status | Planned, implemented, tested, gap, exception, or retired |
| Risk/exception | Residual risk, compensating controls, approver, and expiry |

Do not copy full copyrighted texts or sensitive contract clauses into a broadly accessible register. Store controlled references to authoritative sources, permitted excerpts per policy, and maintain proper permissions.

### Sample Requirement Entry

```yaml
requirement:
  id: PRIV-ACCESS-004
  source:
    type: contract
    reference: "customer-dpa / security-schedule / section-reference"
    version: "signed-version"
    owner: "legal-compliance"
  applicability:
    status: applicable
    scope:
      service: "orders-api"
      environment: production
      data_categories:
        - customer-account-data
        - transaction-data
    rationale: "Service processes the in-scope customer data under the agreed role"
    approved_by: "privacy-owner"
  obligation: "Restrict production access to authorized personnel and retain reviewable access records"
  control:
    objective: "Least-privilege access with traceable approval and privileged activity"
    implementation:
      - "SSO and MFA"
      - "JIT access with expiry"
      - "Privileged audit events"
  owner: "service-owner"
  evidence:
    - "access-review-record"
    - "jit-grant-and-revoke-sample"
    - "privileged-audit-sample"
  test: "Verify access grant, scope, expiry and audit correlation"
  status: tested
  next_review: "YYYY-MM-DD"
```

This illustrates structure only, and does not assert any specific contract clause exists or applies universally. Replace placeholders with signed sources, confirmed clauses, and real evidence. Never mark `applicable` without confirmation of scope by an authorized person.

## Mapping Requirements to Technical and Operational Controls

One requirement often relies on multiple coordinated controls. Conversely, one control can support multiple obligations. Maintain bidirectional traceability so you know which requirements are impacted when a control changes, and which mechanisms satisfy each requirement.

| Requirement Domain | Control Objective | Implementation Examples | Usable Evidence |
|---|---|---|---|
| Governance/ownership | Clear accountability and decision authority | Service owner, data owner, security owner, RACI | Service catalog, RACI, approval records |
| Data inventory/purpose | Know which data is processed and why | Data inventory, data flow, purpose register | Data map, schema catalog, review records |
| Access control | Only authorized people/workloads access | SSO, MFA, RBAC/ABAC, JIT, workload identity | IAM policies, access reviews, grant/revoke logs |
| Data protection | Protect data in transit, at rest, and in use | Encryption, key management, masking, secret management | Configs, key policies, tests, audit records |
| Secure development | Reduce security flaws before release | Threat modeling, code review, SAST/DAST, dependency scans | Pipeline results, reviews, remediation records |
| Vulnerability management | Detect, prioritize, and remediate flaws | Scanning, patch workflows, exception expiry | Scan reports, tickets, patch evidence |
| Logging/monitoring | Detect relevant activity and incidents | Security events, audit logs, alerts, correlation | Alert tests, sample events, dashboards |
| Incident response | Respond, preserve evidence, and notify per process | Incident plan, escalation, breach assessment workflow | Exercise records, timelines, post-incident actions |
| Data retention/deletion | Retain and delete data per policy | Retention jobs, deletion workflows, backup lifecycle | Policies, deletion reports, restore tests |
| Resilience/continuity | Maintain or recover service | Backups, DR, capacity, failover, runbooks | Restore exercises, RTO/RPO reports |
| Supplier management | Control risks of data processors | Due diligence, contract clauses, subprocessor inventory | Vendor assessments, DPAs, review records |
| Privacy rights/process | Handle data subject requests where applicable | Intake, identity verification, search/export/delete workflows | Request register, completion evidence |
| Cross-border/data location | Know and govern where data transfers/resides | Region constraints, transfer assessments, vendor configs | Data flows, region configs, approvals |
| Change/release | Avoid breaking controls during deployment | Change review, compatibility, rollback, approvals | Release records, tests, change tickets |

These are reference control domains. Do not apply every row mechanically; select according to confirmed obligations. A service processing no personal data may not need certain privacy workflows, yet must still substantiate that via inventory and scoping decisions. A service handling payment data may need to evaluate sector rules or payment standards if the organization truly falls in scope.

### Bidirectional Control Mapping

For instance, access control may support a contractual access restriction, an internal least-privilege policy, and a framework control objective. Yet evidence must demonstrate the control satisfies each specific condition. A screenshot of an IAM role does not prove access reviews happen, JIT auto-expires, or all entry paths are protected.

Maintain the mapping:

`Source requirement → obligation → control objective → implementation → test → evidence → owner`

And the reverse mapping:

`Control → requirements supported → scope/limitations → evidence freshness`

When a control changes or is disabled, the register reveals which obligations need re-evaluation. When a requirement source changes, mapping reveals which controls, tests, and runbooks need updating.

## Security and Privacy Domains to Evaluate

Not every domain applies to every service. Use the list below as a question set to determine scope and gaps.

### Governance and Accountability

Identify owners for service, data, security, privacy, vendors, and incidents. RACI must state who decides, executes, is consulted, and is informed. Authority to approve exceptions, retention changes, data access, incident notifications, and risk acceptance must be clear.

### Data Minimization and Purpose Limitation

Collect and use data for defined purposes; avoid collecting unneeded fields or repurposing data without evaluation. Inspect telemetry, debug logs, analytics, and test data, as they can inadvertently expand processing scope.

### Data Subject Rights and Data Requests

If the service processes personal data subject to corresponding obligations, define workflows to intake, verify, route, and fulfill requests such as access, correction, deletion, restriction, or other applicable rights per authoritative sources. Never assume request types or deadlines are identical across jurisdictions. Technical workflows must locate data across primary systems, replicas, and processors, know when retention overrides apply, and designate who resolves conflicts.

### Retention, Archival, and Deletion

Policies must define trigger start times, durations, purposes, exceptions, legal holds, and deletion methods. Cover databases, replicas, caches, logs, exports, analytics, backups, and vendors. Deletion evidence must suffice for verification without re-storing the deleted payload.

### Encryption and Key Management

Identify which data requires encryption in transit/at rest, who can use keys, how keys rotate/revoke, how keys are backed up, and how key compromises are handled. Encryption does not replace access control or data minimization. Verify key management under both normal operations and recovery scenarios.

### Secure Development and Vulnerability Management

Define requirements for code review, threat modeling, dependencies, container/image scanning, patching, penetration testing, and severity-based vulnerability handling. Specify scope, cadence, remediation thresholds, and exception handling. Never treat a single clean scan as comprehensive proof of security.

### Logging, Monitoring, and Auditing

Define which events to log, retention, access rights, integrity, alerting, and retrievability. Protect audit logs from alteration/deletion by the very actors being monitored, while limiting personal data and secrets in logs.

### Incident Response and Breach Notification

Procedures must define detection, classification, investigation, evidence preservation, containment, recovery, impact assessment, and notifying relevant parties when applicable obligations require it. Notification deadlines vary by law, contract, incident type, and organizational role. Never hard-code a universal hour threshold into runbooks without Legal/Privacy owner confirmation. Runbooks should specify who evaluates when the clock starts, who approves content, and which notification channels are permitted.

### Business Continuity and Disaster Recovery

Reconcile obligations for availability, resilience, backups, restores, RTO/RPO, testing, and disruption notices where applicable. Evidence must reflect real restore results and data recovery capability, not merely backup job status.

### Suppliers and Subprocessors

Inventory vendors able to access or process data, processing locations, purposes, support access, subprocessors, and termination terms. Identify contractual requirements for security assessments, DPAs, audits, incident notices, data-request support, or deletion. A vendor certification does not automatically prove the service's specific configuration is secure.

### Cross-Border Transfers and Data Residency

If data crosses borders or is accessed from another country, identify requirement sources, data types, recipients, purposes, transfer mechanisms, and applicable conditions. Distinguish storage location from remote access or support locations. Document evidence of regions, replication, support access, and vendor processing locations. Never conclude that picking a single cloud region satisfies all data transfer obligations.

## Privacy Assessment Across the Service Lifecycle

Privacy must be considered from design through operations, not merely on consent screens. For each processing purpose, teams must identify minimal data, appropriate notices, access permissions, retention, sharing flows, and fulfillment workflows.

### Privacy by Design and by Default

Default designs should minimize collected data, restrict access, and limit sharing. Options may include:

- Using internal identifiers instead of direct identifiers when unnecessary.
- Masking or redacting data in logs, traces, and support views.
- Enabling only necessary telemetry; configuring appropriate sampling and retention.
- Separating identifying data from analytics data where feasible.
- Restricting exports, downloads, and data sharing.
- Using aggregated or synthetic data for testing where appropriate.
- Designing data deletion/correction features with propagation to downstream systems.
- Restricting access by purpose and role rather than letting all engineers view payloads by default.

### Privacy Impact Assessments

A Privacy Impact Assessment (PIA) or Data Protection Impact Assessment (DPIA) may be required when processing poses high risk or specific regulatory sources mandate it. Exact naming, mandatory triggers, and contents depend on jurisdiction and policy. Privacy/Legal owners decide when one is required; engineering provides data flows, architecture, threats/risks, volumes, retention, access paths, and mitigations.

Assessments may examine:

- Processing purpose and necessity.
- Data categories and affected subject groups.
- Scale, frequency, sensitivity, and data-linking potential.
- Recipients, processors/subprocessors, and data transfers.
- Risks of unauthorized access, leakage, discrimination, or impact on individual rights.
- Mitigating controls, residual risk, and owners.
- Handling of data subject requests and data incidents.

Never consider a filled-out DPIA form sufficient without review, approval, and tracked actions for residual risks.

### Consent, Notices, and Purpose Changes

If processing relies on consent or notice requirements, define how status, content version, timestamp, scope, and withdrawal/adjustment are recorded per applicable obligations. Never assume consent is the sole or appropriate basis for all processing. Any change in processing purpose must be reassessed by Privacy/Legal owners prior to launch.

## Controlling Third Parties and Data Processing Agreements

Vendors can expand the processing and access boundary of a service. Inventory vendors by impact level rather than merely by procurement lists.

For each vendor, record:

- Service provided and components used.
- Categories of data accessible/processed.
- Processing role and purpose.
- Regions, storage locations, and remote support locations.
- Subprocessors and data transfer flows.
- Authentication, authorization, and logging mechanisms.
- Security, privacy, retention, deletion, and incident notification clauses.
- Audit rights, certification reports, and report scope limits.
- Exit plans, export, return/deletion, and termination timelines.
- Internal owner and reassessment date.

### Evaluating Vendor Evidence

Vendor evidence may include security questionnaires, audit reports, certifications, penetration test summaries, vulnerability processes, incident processes, data location statements, and DPAs. Check scope, coverage period, covered services, subservice organizations, exceptions, and qualifications. A report covering one region or product does not automatically cover your active configuration.

If a vendor fails to meet requirements, record the gap and decision: reconfigure, amend terms, apply compensating controls, restrict shared data, or choose another provider. Never transfer risk to a vendor without an accountable owner and assessment.

## Assessing Incident and Notification Obligations

A service must know which incidents can trigger notification obligations. Not every outage is a data breach; nor do all security incidents share the same notification recipients or deadlines. Classification must rest on facts and obligation sources.

### Defining Triggers and Clocks

The register should state which events trigger the workflow: loss of data confidentiality, integrity, or availability; unauthorized access; lost devices; processor incidents; SLA service disruptions; or sector-specific events. For each trigger, define:

- Legal/contractual/policy source and clause reference.
- Event definition and applicability criteria.
- When the deadline clock starts under approved interpretation.
- Accountable roles to assess, confirm, and approve.
- Parties to notify: authorities, customers, partners, data subjects, or internal stakeholders.
- Permitted notification channels and templates.
- Initial content, follow-up updates, and retained records.
- Handling incomplete facts or overlapping jurisdictions/contracts.

Never leave on-call engineers to interpret legal deadlines during an incident. Runbooks must mandate early escalation to Legal/Privacy/Compliance to determine clocks and obligations, while engineering preserves evidence, scopes impact, and supplies timelines.

### Drills and Evidence

Tabletop exercises should simulate incidents potentially involving data or contractual obligations. Measure time to detect, escalate, scope, locate relevant vendors, and brief authorized decision-makers. Never dispatch real external notifications during drills without approval; use controlled templates and test channels.

## Evidence: Proving Controls Operate

Evidence must answer which requirement is satisfied, where, when, by whom, and how. A policy PDF proves the organization defined a rule; it does not prove production configurations enforce that rule.

| Evidence Type | Examples | What to Verify |
|---|---|---|
| Governance | RACI, service owner, policy approvals, risk acceptances | Current, tied to the right service and authorized people |
| Scope/data | Data inventory, data flows, system boundaries, vendor lists | Covers copies, support flows, and relevant environments |
| Configuration | IAM, encryption, retention, network, logging configs | Pulled from live environments, versioned/timestamped, no exposed secrets |
| Operational records | Access reviews, change tickets, incident records, deletion logs | Includes actor, timestamp, scope, outcome, and approval |
| Test results | Restore exercises, access tests, vulnerability tests, alert tests | Includes scope, methodology, results, findings, and reviewers |
| Suppliers | DPAs, security reports, subprocessor lists, audit evidence | Matches vendor/product/region and coverage period |
| Monitoring | Dashboards, alert deliveries, audit ingest, SLO reports | Data is fresh, rules active, and owners assigned |
| Exceptions | Waivers, compensating controls, expiries, residual risk | Approved under proper authority with review dates |

### Evidence Quality

Good evidence must be:

- **Relevant:** directly tied to the requirement and scope.
- **Current:** reflects state within the required attestation period.
- **Authentic:** carries source, timestamp, owner, and verifiability.
- **Complete enough:** covers needed components, regions, roles, and data flows.
- **Traceable:** links to requirement ID, control ID, change, or test.
- **Protected:** appropriately access-controlled, avoiding unnecessary exposure of secrets or sensitive data.
- **Repeatable:** reproducible via documented queries or procedures.

Isolated screenshots are typically weaker than metadata-rich exports or source-system logs. If using screenshots, document source, timestamp, capturer, filters, and scope. Never alter content in misleading ways; if sensitive data must be redacted, retain originals in protected storage per policy and note the redaction method.

### Evidence Freshness and Retention

Previously valid evidence can grow stale after changes to policies, code, roles, regions, or vendors. Every piece of evidence needs a timestamp, version, and review trigger. Evidence retention must follow policy and applicable obligations; never retain indefinitely by default "for audit."

## Managing Gaps, Exceptions, and Risk Acceptance

Not every requirement can finish by the exact same date. However, gaps must remain visible and governed under proper authority.

### Classifying Gaps

Classify as:

- **Not implemented:** required control does not exist yet.
- **Partially implemented:** control covers only part of the scope.
- **Implemented, not tested:** configuration or process exists without operational evidence.
- **Evidence gap:** control may operate yet lacks reliable evidence.
- **Ownership gap:** lacks an accountable owner or approver.
- **Third-party gap:** vendor/processor fails to meet requirements or supply sufficient information.
- **Interpretation gap:** applicability or clause interpretation remains unresolved.
- **Exception:** approved temporary acceptance of deviation with specific scope and duration.

### Contents of a Risk/Exception Record

A record should contain related requirements/controls, gap description, affected scope, impact, likelihood, compensating controls, residual risk, approver, owner, expiration, review date, and closure criteria. Never use a single risk acceptance to waive an entire domain of controls.

Risk acceptance must be approved by an authorized person per policy and cannot override mandatory statutory obligations unless permitted by the authoritative source. When in doubt, Legal/Compliance must confirm before acceptance. Engineers cannot unilaterally waive obligations because implementation is hard.

### Gap Closure Criteria

A gap closes only once the control is implemented, appropriate tests pass, evidence is stored, the owner confirms, and the register is updated. Moving a ticket to Done or editing a doc is insufficient if the control does not actually operate.

## Obligation Changes and Lifecycle Management

Requirements assessment is not a one-time exercise to shelve. Obligations shift when entering new markets, signing new contracts, processing new data types, changing vendors, or evolving architecture.

Triggers requiring re-review:

- Service expands to new countries/regions or customer segments.
- Changes in legal entity, processing role, or data usage purpose.
- Collecting new fields, scaling volume, or handling more sensitive data.
- Adding analytics, AI/ML, telemetry, or new profiling features.
- Changing regions, cloud providers, subprocessors, or support locations.
- Changing retention, backup, deletion, encryption, or access models.
- Signing/renewing contracts, SLAs, DPAs, or security schedules.
- Changes in laws, regulations, standards, certifications, or internal policies.
- Incidents, audit findings, or complaints revealing prior gaps.
- Release/architecture changes affecting controls or evidence.

Assign owners to track change sources and review schedules. Upon change, identify affected requirements, update applicability, control mappings, tests, runbooks, and evidence. Preserve history to see which decisions applied at any point in time.

## Example: Assessing an Order Processing Service

Suppose a service processes orders for enterprise customers. It stores account and contact details, logs transactions, emits events to fulfillment, stores invoices in object storage, ships logs to an observability platform, and uses a support vendor. This example illustrates methodology; it does not assert any specific law, standard, or clause applies automatically.

### Defining Scope

The team identifies the providing legal entity, contracting customers, data processing roles per flow, served markets, and regions. Data owners inventory account data, transaction data, invoice objects, events, logs, and support records. Architects diagram flows from API to database, queues, fulfillment, storage, analytics, and vendor support.

### Gathering and Assessing Sources

Legal/Compliance gathers customer contracts, DPAs/security schedules, internal policies, and candidate statutory sources based on markets, data types, and organizational roles. Security owners identify in-scope company/customer frameworks or certifications. Each clause decomposes into obligations marked applicable, not applicable, or needs review with rationale.

### Control Mapping

An access-restriction requirement maps to SSO/MFA, production roles, JIT, audit logs, and access reviews. A data-protection requirement maps to encryption, key management, masking, and secret controls. A retention/deletion requirement maps to dataset policies, deletion jobs, backup lifecycles, and deletion verification. An incident requirement maps to alerts, escalation, evidence preservation, and notification assessment workflows.

### Verification and ORR

The team compiles IAM policies, access reviews, encryption configs, key policies, data flows, vendor assessments, retention tests, restore reports, incident tabletops, and dashboards. ORR uncovers that support logs may contain emails and unredacted request fields. That becomes a gap with an owner, deadline, and validation test. The team also spots a customer contract with a bespoke notification clause; Legal confirms deadline calculation and updates the incident runbook.

The ORR outcome is not just a "compliant" label. It is the list of applicable requirements, verified controls, open gaps, approved exceptions, and deployment decision under authority.

## Sample Requirements Register and Control Mapping

The YAML below illustrates managing multiple sources. It is not a standard schema for any specific tool; organizations can map it into GRC, ticketing, or compliance repositories.

```yaml
service: orders-api
assessment:
  id: REQ-ASSESS-001
  owner: service-owner
  reviewed_at: "YYYY-MM-DD"
  scope:
    legal_entity: "approved-entity-reference"
    markets:
      - "confirmed-market"
    environments:
      - production
    data_categories:
      - customer-account-data
      - transaction-data
      - operational-logs
requirements:
  - id: REQ-001
    source_type: contract
    source_reference: "signed-contract/section-reference"
    source_version: "approved-version"
    applicability: applicable
    rationale: "Confirmed by authorized legal/privacy owner"
    obligation: "Restrict access to in-scope production data"
    control_objective: "Only authorized identities can access the defined data scope"
    controls:
      - IAM-PROD-01
      - AUDIT-PRIV-02
    owner: security-owner
    evidence:
      - "access-review-record"
      - "privileged-audit-sample"
    test: "Verify role scope, JIT expiry and audit correlation"
    status: tested
    next_review: "YYYY-MM-DD"
  - id: REQ-002
    source_type: internal-policy
    source_reference: "data-retention-policy/section-reference"
    applicability: needs-review
    rationale: "Dataset retention trigger requires owner confirmation"
    obligation: "Retain and delete data according to the approved schedule"
    control_objective: "Lifecycle jobs apply the approved retention rule to all in-scope copies"
    controls:
      - DATA-LIFECYCLE-03
    owner: data-owner
    status: gap
    next_review: "YYYY-MM-DD"
exceptions: []
```

IDs, source names, and statuses in this example are placeholders. Mark `applicable` only with rationale and confirmation. If a requirement is unclear, use `needs-review`; never turn it into `not-applicable` merely to clean up a report.

## Integration into Operational Readiness Review

ORR must confirm that security, privacy, and applicable obligations have been identified and translated into operational controls. Assessors should check:

1. Are legal entities, processing roles, markets, customers, and service boundaries defined?
2. Do data inventories and data flows cover databases, logs, backups, support tools, analytics, and vendors?
3. Do laws, contracts, standards, and policies carry versions/owners and applicability bases?
4. Does every requirement have an applicability status and authorized confirmer?
5. Are obligations translated into control objectives, implementations, owners, and tests?
6. Does bidirectional mapping link requirements to controls and controls back to requirements?
7. Have privacy, retention, deletion, cross-border transfers, and supplier processing been evaluated where applicable?
8. Do incident/breach workflows specify triggers, clocks, approvers, and escalations per obligation source?
9. Is evidence relevant, current, authentic, complete, traceable, and protected?
10. Do gaps/exceptions include risks, compensating controls, approvers, owners, expirations, and exit criteria?
11. Are review triggers defined for changes in markets, data, vendors, contracts, architecture, or regulations?
12. Have findings affecting Go/No-Go been resolved or accepted under proper authority?

Evidence may include requirements registers, data inventories, data flows, applicability decisions, control mappings, policies, DPA/contract references, vendor assessments, privacy impact assessments where required, access reviews, retention/deletion tests, incident exercises, audit samples, and exception registers. Evidence must tie to the exact service, legal entity, environment, version, and timestamp.

Never conclude a service is "fully compliant with all regulations" solely because a certification or filled checklist exists. ORR should issue a scoped conclusion: which requirements were evaluated, which controls were verified, which gaps remain, and who holds authority to accept residual risk.

## Requirements Alignment Checklist

- [ ] Legal entities, organizational roles, markets, and customer groups are defined.
- [ ] Service boundaries cover production, environments holding live data, support tools, and vendors.
- [ ] Data inventory classifies data, purposes, sources, storage locations, copies, and recipients.
- [ ] Data flows illustrate data movement and administrative access paths.
- [ ] Laws, contracts, standards, and policies are gathered from authoritative sources.
- [ ] Each obligation is decomposed clearly with source references/versions.
- [ ] Applicability is marked applicable/not-applicable/needs-review with rationale and approver.
- [ ] Requirements map to control objectives, implementations, owners, and tests.
- [ ] Bidirectional mapping identifies impact when requirements or controls change.
- [ ] Privacy by design, purpose, minimization, retention, and data subject workflows are addressed where applicable.
- [ ] Vendors, subprocessors, data locations, and cross-border access are evaluated.
- [ ] Incident/breach notification workflows define triggers, clock owners, approvers, and channels.
- [ ] Evidence is relevant, current, authentic, complete, traceable, and protected.
- [ ] Gaps/exceptions carry risks, compensating controls, approvers, owners, expiries, and exit criteria.
- [ ] Review triggers and schedules cover changes to data, markets, contracts, vendors, architecture, or obligations.
- [ ] ORR documents conclusion scope, limitations, findings, and Go/No-Go decision-makers.

Items marked not applicable require justification and confirmation. Passing items require evidence from live systems or authoritative records. `needs-review` items or gaps cannot pass merely because no incident or audit has occurred yet.

## Common Mistakes

- **Picking one standard checklist and applying it to every service:** misses contractual obligations or misapplies scope. Identify legal entities, data, roles, and markets first.
- **Treating certification as blanket compliance:** certification scope may exclude your service, region, or vendor. Check statements of applicability, scope, and coverage periods.
- **Conflating laws, contracts, and policies:** authoritative bases, scopes, and consequences differ. Record each source separately and resolve conflicts via appropriate owners.
- **Marking not applicable out of ignorance:** turns missing data into false conclusions. Use `needs-review` and escalate.
- **Inventorying only primary databases:** overlooks logs, backups, exports, support tools, caches, and vendors. Use end-to-end data flows.
- **Treating pseudonymization as anonymization:** auxiliary information can re-link records. Assess re-identification risk.
- **Hard-coding universal incident notification deadlines:** obligations differ by law, contract, role, and incident type. Legal/Privacy owners must confirm triggers and clocks.
- **Assuming cloud region selection solves all data requirements:** overlooks replication, support access, subprocessors, and processing locations. Inspect actual data flows.
- **Treating policies as operating controls:** documents do not prove production configurations and workflows. Collect evidence and test.
- **Saving sourceless screenshots:** hard to verify timestamps and scope. Record metadata, source, and extraction methods.
- **Exceptions without expirations:** temporary risks become permanent. Mandate approvers, owners, expiration dates, and exit criteria.
- **Failing to update the register after changes:** requirements and controls gradually drift from architecture. Enforce review triggers and version history.
- **Declaring "compliant" without scope:** misleads management and customers. Report exact assessed requirements, limitations, and gaps.

Aligning security, privacy, and applicable obligations ensures teams understand a service's responsibilities prior to production operation. When every obligation has a source, scope, confirmer, controls, tests, and evidence, gaps are governed under authority, and changes trigger re-review, ORR can base deployment decisions on actual state rather than generic compliance claims.
