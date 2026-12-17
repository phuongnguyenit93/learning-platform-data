# Evidence Source

An evidence source is a system, process, person, device, or third party that creates, stores, or provides information used to demonstrate how a control activity was designed, implemented, and operated. Evidence sources may be IAM platforms, change management systems, cloud logs, remediation tickets, approval records, physical access cameras, vendor reports, or confirmations from responsible personnel.

In information security risk governance, evidence helps the organization verify whether a control truly operates, covers the proper scope, and achieves expected outcomes. A record stating only "MFA enabled" or "permissions reviewed" is insufficient to prove effectiveness. Assessors need to know where the information originated, whether the source is reliable, which timeframe and subjects the data covers, who collected it, whether it was altered or contains omissions, and which evidence supports the conclusion.

For SECURITY_GOVERNANCE_RISK, evidence sources must be linked to the control objective, risk scenario, control owner, assets, execution period, and governance decisions. Systematic source management reduces reliance on screenshots or manual confirmations, supports residual risk assessment, provides accountability to leadership, and furnishes traceable records for audits or investigations.

## 1. What is an Evidence Source?

An evidence source is the place where information that can be used to verify a control assertion originates or is stored. A source can directly generate evidence, supply input data, or confirm that an activity occurred.

For example, for a control requiring approval before production configuration changes:

- The change management system is the source recording requests, requesters, approvers, and timestamps.
- The deployment pipeline is the source recording artifacts, runs, results, and release timestamps.
- The identity management system can verify whether the approver held proper permissions.
- Cloud or target system logs can confirm that the actual configuration changed.
- Change procedures and standards supply criteria for assessing compliance.

No single source necessarily proves the entire control. Assessors may need to combine multiple sources to confirm the request was approved, the executor held proper authority, the change was deployed, and no out-of-band deployment path bypassed the process.

### 1.1. Distinguishing Source, Evidence Artifact, and Evidence Repository

Three concepts are often conflated:

| Concept | Meaning | Examples |
|---|---|---|
| Evidence source | System, process, person, or party creating/providing information | IAM, HRIS, ticketing, SIEM, vendors, control personnel |
| Evidence artifact | Specific record, document, log, report, or data collected | Privileged account report at cutoff date, approved ticket, login log |
| Evidence repository | Controlled storage location for artifacts and metadata | GRC platform, permission-controlled document store, log archival system |

For example, the IAM system is the source; the account list and provisioning history report is the artifact; the GRC evidence store is the repository. Placing a file into a repository does not automatically make it trustworthy. Its provenance and collection method must be known.

### 1.2. Evidence Does Not Equal Documentation

Evidence can be structured data, system events, query results, configurations, transaction records, direct observations, or confirmations. A document describing a procedure proves the organization defined a method, yet does not necessarily prove the procedure was executed. Conversely, a log shows an event occurred, yet may not explain the objective, authority, or rationale behind that event.

## 2. Why Identify Evidence Sources?

Without knowing which source is authoritative for each type of information, units may use different data to prove the same control. This leads to inconsistent reporting, difficult verification, and poor reproducibility.

Managing evidence sources helps:

- Identify which source holds authority for each data field or event.
- Prove controls were executed at the right time, within the right scope, and by the right personnel.
- Verify population completeness before sampling.
- Detect broken sources, misconfigurations, missing logs, or tampering risks.
- Reduce manual collection and redundant gathering of the same data.
- Establish linkages among risk registers, control registers, incidents, audit findings, and decisions.
- Support rapid retrieval during audits, investigations, or risk reassessments.
- Ensure sensitive evidence is protected and shared only with those who have a need.

### 2.1. Wrong Sources Can Lead to Wrong Conclusions

Suppose a control requires revoking accounts upon employee termination. The assessment team pulls only the active account list from IAM without reconciling against the HR source. The IAM list may be complete from the system's perspective, yet it does not show which accounts belong to departed staff. If the HR source is not updated or integration fails, testing based solely on IAM can miss the very issue it seeks to detect.

Therefore, the authoritative source for HR events and the source recording account status must be identified, and both sources must be reconciled.

## 3. Categories of Evidence Sources

Evidence sources can be categorized by how information is generated, ownership, and level of independence. Categorization helps select suitable collection methods and reliability evaluations.

### 3.1. System and Technology Sources

These are platforms that automatically generate or store data during operations.

| Source Group | Data Provided | Typically Related Controls |
|---|---|---|
| IAM / Directory / SSO | Accounts, permission groups, authentication, permission changes, login sessions | Identity management, MFA, least privilege, offboarding |
| HRIS / HR systems | Hiring, transfers, terminations, personnel status | Joiner-mover-leaver, access revocation |
| ITSM / ticketing | Requests, approvals, assignments, deadlines, handling results | Change management, incident, access request |
| CI/CD and source control | Commits, pull requests, approvals, builds, deployments, artifacts | Secure SDLC, code review, release management |
| Cloud control plane | Resource configurations, policies, permissions, administrative activities | Cloud security, configuration management, privileged access |
| SIEM / logging platform | Events, alerts, queries, handling status | Monitoring, detection, response |
| Endpoint / EDR / MDM | Device status, encryption, agents, policies, and endpoint events | Endpoint protection, device compliance |
| Backup / recovery platform | Job results, replicas, restore history, errors, and alerts | Backup, recovery, resilience |
| Database / application audit | Data access, record changes, transactions, and application actions | Data access, segregation, transaction control |
| DLP / email security | Rules, sharing events, alerts, and blocking actions | Data protection, email security |

### 3.2. Process and Documentation Sources

- Approved policies, standards, and procedures.
- Meeting minutes, decisions, and approval records.
- Verification checklists, review forms, and self-assessment results.
- Training records, participation confirmations, and post-training assessments.
- Change management, procurement, contract, and acceptance records.
- Response plans, drill results, and remediation minutes.

This group typically provides evidence of intent, authority, criteria, and human-driven activities. Version, approver, effective date, and applicability scope must be verified.

### 3.3. Human Sources

People can provide confirmations, explanations, or direct observations. Examples include interviewing control owners, obtaining data owner confirmations, observing staff executing a procedure, or walking through a transaction.

Human-sourced information is valuable for understanding context and actual practices, yet one must account for misremembering, differing interpretations, or unsubstantiated assertions. For critical conclusions, corroborate with system records, documents, or independent observation.

### 3.4. Physical and Environmental Sources

- Physical access control systems and badge logs.
- Cameras, sensors, or physical alarm systems.
- Equipment handoff logs and asset inventory records.
- Inspection logs for server rooms, racks, or restricted areas.
- Maintenance records for power, HVAC, and fire suppression.

Physical sources may contain sensitive data such as personal images, schedules, and locations. Collection scope, access permissions, and retention periods must be restricted.

### 3.5. Third-Party Sources

Third-party sources may include assurance reports, certifications, test results, SLA reports, incident records, control attestations, or vendor-exported data.

When using them, determine:

- The issuing entity and scope of its responsibilities.
- Reporting period and covered systems/services.
- Criteria, methodology, and assessment limitations.
- Exceptions, findings, carve-outs, or subservice organizations.
- Alignment with the organization's controls.
- Supplemental evidence that the customer still must collect independently.

A vendor certification or report should not be treated as automatic evidence for every configuration, every region, or every customer responsibility. One must read the scope and identify the portion operated by the organization itself.

## 4. Distinguishing Primary, Secondary, and Independent Sources

A primary source typically records an event or activity directly. A secondary source may aggregate, interpret, or copy information from other sources. Independence is another evaluation dimension: whether the evidence creator is independent of the inspected activity.

| Type | Characteristics | Examples | Notes |
|---|---|---|---|
| Primary source | Directly records an event or state | Raw IAM logs, original tickets, cloud audit logs | Must verify source configuration, admin permissions, and integrity |
| Secondary source | Aggregated or interpreted from one or more sources | Dashboards, summary reports, spreadsheets compiled by operations | Must trace back to input sources and transformation rules |
| Independent source | Created by a party or function not directly performing the control | Independent test reports, appropriate assurance confirmations | Must verify scope, independence, and assessment period |
| Self-reported source | Performer or owner self-reports results | Self-assessment checklists, confirmation emails | Should corroborate with supporting evidence for material risks |

A report may be a secondary source yet still useful if the aggregation method is clear, input data is reliable, and it is traceable. Conversely, a raw log is not automatically trustworthy if highly privileged users can modify or delete logs without leaving a trace.

## 5. Criteria for Evaluating Evidence Source Reliability

Evidence sources must be evaluated according to intended use. There is no fixed ranking applicable to all cases. The following criteria help determine whether a source is reliable enough to support conclusions.

| Criterion | Verification Question | Warning Signs |
|---|---|---|
| Authority | Is the source designated by the organization as authoritative for this data? | Data taken from personal copies or unofficial systems |
| Authenticity | Can the originating source and data creator/system be identified? | Unclear who created the file or file lacks source metadata |
| Integrity | Is the data protected from unauthorized modification or deletion? | Control operators can modify logs without an audit trail |
| Completeness | Does the source cover all subjects and timeframes under inspection? | Missing service accounts, cloud regions, or non-working days |
| Accuracy | Do data fields reflect reality? | Wrong time zones, stale status, or incorrect ID mapping |
| Relevance | Does the data prove the right control objective? | Policy document describing intent rather than proving execution |
| Timeliness | Does the data belong to the right period and update fast enough? | Outdated reports or pre-change snapshots |
| Traceability | Can it be traced back to origin, query, collector, and transformations? | Only screenshots or summary tables without generation details |
| Reproducibility | Can others re-run the query or reproduce results? | Missing saved filters, queries, parameters, or versions |
| Independence | Is the evidence creator independent of the assessed activity? | Owner self-confirms without cross-verification |

### 5.1. Reliability Depends on Usage

A source may be suitable for operational monitoring yet insufficient for assurance conclusions. For instance, a continuously updated dashboard may help the SOC prioritize alerts, yet if it filters out certain event types and retains no raw data, it may be insufficient to verify the full population during an audit period.

### 5.2. Evaluating Sources Prior to Collection

Before relying on a source, ask who owns it, who administers it, who can alter data, how logging is configured, how time is synchronized, retention periods, and export methods. If a source has weaknesses, supplement with an independent source or document limitations in the conclusion.

## 6. Linking Evidence Sources to Control Objectives

Evidence sources should be selected based on the control objective and actual activities, rather than starting by gathering every available report.

### 6.1. Building an Evidence Mapping

A mapping table may include:

| Field | Content |
|---|---|
| Control ID | Control identifier |
| Control objective | Target control outcome |
| Control activity | Activity performed |
| Evidence requirement | Assertion to be demonstrated |
| Evidence source | System, process, person, or third party |
| Evidence artifact | Record or file to collect |
| Scope / population | Subjects and timeframe |
| Frequency | Frequency of evidence generation or collection |
| Owner / operator | Responsible party and collector |
| Validation method | Method to verify source and data |
| Repository / retention | Storage location and retention period |
| Linked risk / asset | Associated Risk ID, Asset ID, or service |

### 6.2. Mapping Example for MFA Control

**Control objective:** Accounts accessing the production environment remotely must use multi-factor authentication.

| Assertion to Prove | Source | Artifact | Verification Method |
|---|---|---|---|
| In-scope account population is complete | IAM and application inventory | Account, application, and account type lists | Reconcile against system inventory, service accounts, and vendor accounts |
| MFA policy is configured | IAM / IdP | Policy export, scope, and enforcement conditions | Inspect configuration and excluded groups |
| MFA is enforced | Authentication logs | Login events, auth method, outcome | Sample by account, application, and time |
| Exceptions are approved | GRC / exception register | Exception record, expiration, and compensating control | Check approver and expiration date |
| Deviations are handled | ITSM / IAM | Remediation, revocation, or policy adjustment tickets | Inspect detection time, handler, and outcome |

An MFA configuration screenshot proves only a state at capture time. To prove the control operated across the entire period, combine configuration, population, authentication logs, exceptions, and deviation handling evidence.

## 7. Process for Identifying and Collecting Evidence Sources

A consistent process reduces scope omissions, wrong versions, or untraceable origins.

```mermaid
flowchart TD
    A[Define control objective and assertion] --> B[Determine data required to prove]
    B --> C[Select appropriate evidence source]
    C --> D[Assess source authority and reliability]
    D --> E[Define population, period, and collection method]
    E --> F[Collect artifact and metadata]
    F --> G[Verify completeness, authenticity, and integrity]
    G --> H{Is evidence sufficiently reliable?}
    H -->|Yes| I[Store in repository and link control/risk]
    H -->|No| J[Supplement source or document limitations]
    J --> C
    I --> K[Evaluate, conclude, and store history]
```

### 7.1. Step 1 – Define Assertion to Prove

Explicitly state what needs verification, such as "all production changes have pre-deployment approval" or "all privileged accounts were reviewed during the period." Assertions must have specific scope and timeframe.

### 7.2. Step 2 – Determine Required Data

List fields or events to inspect: ID, performer, approver, timestamp, status, asset, result, and exceptions. If the full population must be inspected, verify whether the source supplies a complete list.

### 7.3. Step 3 – Select Authoritative Source

Prioritize system or process sources designated by the organization as authoritative for the data needed. When multiple sources exist, document which is the primary source and which is for reconciliation. Do not default to assuming a newer system or more convenient dashboard is the authoritative source.

### 7.4. Step 4 – Assess Reliability and Limitations

Check admin permissions, configuration, logging, time synchronization, retention, editability, scope, and export method. Record weaknesses or unverifiable data.

### 7.5. Step 5 – Define Population and Period

Population is the entire set of in-scope subjects eligible for inspection, e.g., all privileged accounts, all production changes, or all backup runs in the period. Define filter criteria, cutoff date, and exclusions.

### 7.6. Step 6 – Collect Artifact and Metadata

Collect data via approved methods. Save queries, filters, parameters, export time, performer, source version, and record counts. For automated data, retain metadata allowing reproducibility.

### 7.7. Step 7 – Verify and Reconcile

Check completeness, authenticity, integrity, and relevance. Reconcile against independent sources, sample transactions, re-run queries, or verify directly on the originating system.

### 7.8. Step 8 – Store and Link

Store artifacts in a repository with permissions, retention, and audit trail. Link to Control ID, Risk ID, Asset ID, testing period, and assessment result.

### 7.9. Step 9 – Evaluate Limitations and Conclude

If a source is incomplete or unreliable, do not interpret results as if the entire population were tested. Clearly state limitations, impact on conclusions, required supplemental evidence, and responsible remediation owner.

## 8. Managing Metadata and Provenance

Metadata helps others understand how evidence was produced and whether it can be reproduced. An evidence artifact should include the following details:

| Metadata | Content |
|---|---|
| Evidence ID | Unique identifier |
| Source ID / source name | ID and name of evidence source |
| Source owner | Owning unit or individual |
| System / environment | Associated system, tenant, region, or environment |
| Control ID / Risk ID | Supported control and risk |
| Collection purpose | Inspection assertion or objective |
| Population / scope | Subjects, filter criteria, and period |
| Query / export method | Query, API, report, or collection method |
| Collected by / at | Collector and timestamp |
| Source timestamp | Event timestamp at source |
| Time zone / clock context | Time zone and time synchronization context |
| Record count / size | Number of records or artifact size |
| Format / version | Data format and version |
| Integrity reference | Hash or integrity verification mechanism if appropriate |
| Validation result | Verification and reconciliation results |
| Repository location | Controlled storage location |
| Retention / disposal date | Retention period and disposal schedule per policy |

### 8.1. Saving Queries and Filter Criteria

If a report is generated from a query, save the query text or filter description, time range, data source, exclusion conditions, and version. Saving only the output file without creation details makes it difficult for others to verify whether any records were omitted.

### 8.2. Time Synchronization

When reconciling multiple sources, timestamps may differ due to time zones, latency, or unsynchronized system clocks. Clarify which timestamp represents event occurrence, system receipt, or log write time. For critical incidents or transactions, time discrepancies can affect conclusions regarding event ordering.

### 8.3. Hashes and Integrity Verification

Hashes can help detect post-collection file modifications if the original hash is stored in a trustworthy location. However, a hash does not prove the initial content is accurate, complete, or generated from a valid source. It only supports checking content consistency against the time of hash generation.

## 9. Preserving Evidence and Chain of Custody

For evidence potentially serving incident investigations, disputes, or critical decisions, manage intake, handoff, access, and retention. Chain of custody records who controlled the evidence, at what time, what actions were taken, and how the evidence was protected.

Information to record:

- Evidence ID and content description.
- Originating source, device, or system.
- Collector, timestamp, method, and tools used.
- Hash value or integrity check marker if appropriate.
- Recipients and every handoff.
- All accesses, copies, analyses, or transformations.
- Storage location, access permissions, and preservation conditions.
- Reason, authority, and disposal time upon expiration.

### 9.1. Originals and Working Copies

When raw data must be preserved intact, keep the initial collection in read-only mode or via an appropriate mechanism; perform analysis on working copies. Log every transformation such as decompression, format conversion, filtering, or redaction. Do not modify originals for reporting convenience.

### 9.2. Not All Evidence Requires Forensic Procedures

Preservation rigor must be commensurate with purpose and risk. Monthly access review reports may require metadata, access permissions, and change history. Data tied to severe incidents or disputes may require stricter preservation, dedicated handlers, and legal guidance. The organization should define criteria triggering chain of custody procedures.

## 10. Protecting Evidence Sources and Repositories

Evidence sources and repositories can contain highly sensitive information: accounts, configurations, weaknesses, customer data, access logs, or HR records. Unauthorized access or modification can cause damage and undermine the ability to prove controls.

Measures to consider:

- Classify sources and artifacts by sensitivity level.
- Grant permissions by role and need-to-know principle.
- Segregate source administration from evidence collection or assessment permissions where appropriate.
- Log access, exports, edits, deletions, and sharing.
- Protect data in transit, at rest, and in backups.
- Restrict downloads and uncontrolled copying.
- Use repositories with audit trails and integrity protections.
- Set retention and disposal per purpose, obligations, and policies.
- Audit access rights of vendors or data processors.
- Maintain contingency plans if sources or repositories are disrupted, lose data, or are compromised.

Do not collect more data than necessary. If evidence contains personal data or trade secrets, consider masking unnecessary fields and limiting report recipients.

## 11. Limitations and Risks of Each Source Type

Each source type has distinct strengths and limitations. Understanding limitations prevents over-broad conclusions.

| Source | Strengths | Limitations / Risks | Supplemental Checks |
|---|---|---|---|
| System log | Records events chronologically and can be automated | May miss logs, have wrong time, or be filtered/altered | Check config, admin permissions, retention, and time sync source |
| Dashboard | Fast aggregation, supports trend tracking | May hide records, use cache, or have faulty aggregation logic | Trace back query, filters, and raw data |
| Screenshot | Easy observation of point-in-time state | Hard to prove source, population, and continuity; editable | Reconcile with originating system, metadata, and exported reports |
| Email approval | Shows discussion or decision | Hard to check permissions, context, version, and post-approval edits | Link ticket, approver identity, and exact approved content |
| Spreadsheet | Flexible, easy to aggregate and analyze | Easy to edit, duplicate, break formulas, or lose history | Protect file, inspect formulas, input sources, and audit trail |
| Interview / attestation | Explains processes and context | Relies on memory, perception, and independence | Reconcile against actual records and observation |
| Vendor report | May provide independent service assurance | Has scope, period, exception, and customer responsibility limits | Read scope, carve-outs, complementary user controls, and gaps |
| Physical access record | Records entry/exit events | May miss tailgating, shared badges, or unmonitored zones | Reconcile HR list, cameras, and visitor procedures |

### 11.1. Screenshots Are Not Strong Default Evidence

Screenshots can help illustrate a configuration or result at a point in time. However, screenshots usually do not show which environment the data came from, who took them, what filters existed, how many items were skipped, and whether the state held across the entire period. When possible, use exports with metadata, raw logs, or reproducible queries, using screenshots as supporting evidence.

### 11.2. Self-Attestation Requires Risk-Based Verification

Owners can confirm a control was executed, yet a single attestation may be insufficient for critical controls. Supplement with system records, sample checks, independent confirmation, or walkthroughs depending on risk level and assessment goals.

## 12. Evidence Source Examples by Control

| Control | Primary Source | Typical Artifact | Reconciliation Source |
|---|---|---|---|
| Joiner-mover-leaver | HRIS and IAM | HR events, account lists, revocation logs | ITSM tickets, manager confirmation, app lists |
| Privileged access review | PAM / IAM | Account lists, permissions, approvals, review results | CMDB, HRIS, revocation tickets |
| Change management | ITSM and CI/CD | Change requests, approvals, build/deploy logs | Cloud audit logs, source control, testing |
| Vulnerability remediation | Scanner and ITSM | Scan results, tickets, patching and rescan evidence | Asset inventory, threat advisory, change records |
| Backup and restore | Backup platform | Job status, replicas, restore tests, errors | Inventory, monitoring, DR exercise reports |
| Data loss prevention | DLP / email security | Policies, alerts, block actions, exceptions | Email gateway, case management, data classification |
| Security awareness | LMS / HRIS | Learner lists, assessment scores, completion dates | Employee lists, onboarding records |
| Physical access | Access control system | Badge logs, zone permissions, visitor lists | HRIS, visitor logs, cameras per policy |
| Third-party assurance | Vendor / procurement | Assurance reports, certifications, SLA reports | Contracts, due diligence, service inventory |

Primary and reconciliation sources must be identified according to the organization's actual architecture and responsibilities. Do not assume all organizations use the same systems or authoritative sources.

## 13. Roles and Responsibilities in Evidence Source Management

| Role | Responsibility |
|---|---|
| Control owner | Define required evidence to prove controls and sustain evidence-generating activities |
| Source owner | Ensure data sources operate, are properly configured, and are protected |
| Evidence collector | Collect within proper scope, save metadata, and follow procedures |
| Evidence custodian | Manage storage, access permissions, retention, and artifact integrity |
| Risk owner | Use results to assess risks and confirm whether limitations affect decisions |
| GRC / Risk management | Maintain evidence mapping, standards, collection schedules, and gap reporting |
| Information Security / IT | Protect technical sources, logging, admin permissions, and data integrations |
| Legal / Privacy / Compliance | Advise on obligations, collection limits, retention, sharing, and data usage |
| Internal Audit / Assurance | Independently assess suitability and reliability of evidence within assigned scope |

### 13.1. Reference RACI Matrix

| Activity | Control owner | Source owner | Collector / custodian | GRC | Legal / Privacy | Assurance |
|---|---|---|---|---|---|---|
| Define evidence requirement | A/R | C | C | R/C | C | I |
| Register authoritative source | C | A/R | C | R | I | I |
| Configure and protect source | C | A/R | I | C | C | I |
| Collect artifact | A | C | R | C | I | I |
| Verify metadata and integrity | C | C | A/R | C | I | I |
| Storage and retention | I | C | A/R | C | C | I |
| Assess reliability | C | C | R | A/R per methodology | C | C |
| Independent review | I | I | C | C | I | A/R |

R is Responsible, A is Accountable, C is Consulted, and I is Informed. The matrix must be tailored to the organizational model; every activity must have a single clear Accountable role.

## 14. Managing the Evidence Source Catalog

The organization can maintain a source register to track which sources are in use, who the owners are, and which controls they support.

Reference fields:

| Field | Content |
|---|---|
| Source ID | Unique identifier |
| Source name / type | Source name and category |
| Source owner | Owning unit or role |
| System / location | System, tenant, region, or location |
| Data domain | Provided data domain |
| Linked controls | Supported Control IDs |
| Linked risks / assets | Associated Risk IDs and Asset IDs |
| Authoritative fields | Data fields for which the source is designated authoritative |
| Collection method | API, report, query, export, observation, or attestation |
| Update / generation frequency | Frequency of data creation or updates |
| Retention | Retention duration at source |
| Access model | Roles permitted to view, export, or administer |
| Integrity safeguards | Audit trail, immutable storage, hash, or other mechanisms |
| Known limitations | Blind spots, missing data, period limits, or dependencies |
| Review date | Most recent source assessment date |
| Status | Active, degraded, retired, or defined status |

### 14.1. Reviewing the Source Catalog

Review when systems change, vendors transition, logging configs change, or admin permissions, retention, or export methods change. If a source is retired, identify a replacement source, transition period, and how historical evidence remains traceable.

### 14.2. Degraded or Disrupted Sources

If a source fails to log, loses data, or cannot export during the period, document the gap and assess its impact on the control conclusion. An alternative source or compensating procedure may be used, provided it can be proven to support the same assertion. Do not silently switch sources without updating mappings and reassessing.

## 15. Automating Evidence Collection

Automation can reduce manual effort, increase consistency, and support frequent collection. However, automated integrations can also introduce failure points or generate bad data at scale.

### 15.1. Automation Steps

1. Define clearly structured controls and evidence requirements.
2. Identify authorized APIs or export mechanisms from the source.
3. Authenticate the identity and permissions of the collector.
4. Set collection schedules or triggers.
5. Save queries, filters, timestamps, and metadata.
6. Verify record counts, schemas, integrity, and connection errors.
7. Link artifacts to Control ID, period, and population.
8. Send alerts when data is missing, malformed, or overdue.
9. Track integration versions and test after changes.

### 15.2. Controls Over the Evidence Pipeline

The collection pipeline is itself a system requiring governance. Enforce service account permissions, secret protection, logging, change control, data minimization, error testing, and clear ownership. If a pipeline pulls from the wrong tenant or wrong timeframe, outputs may appear complete while failing to prove the right control.

### 15.3. Verifying Data After Automation

Do not treat a successful API response as proof of complete data. Check pagination, rate limits, partial errors, default filters, schema changes, delayed data, and deleted records. Reconcile counts against source reports or run sample checks directly on the originating system.

## 16. Practical Example: Collecting CRM Access Review Evidence

An enterprise uses a CRM to store customer data. The control requires owners to review access permissions on schedule, confirm continuing suitability, and open revocation tickets for unnecessary permissions.

### 16.1. Defining the Assertion to Prove

"During the assessment period, all user and privileged accounts within the production CRM scope were reviewed by authorized owners; inappropriate permissions were addressed within the prescribed deadline."

### 16.2. Identifying Sources

| Source | Role | Artifact |
|---|---|---|
| IAM / CRM | Source of account and permission lists | Export of accounts, roles, permissions, and status |
| HRIS | Source of personnel status | List of employees, departments, roles, and employment status |
| Vendor management | Source of vendor status | List of contracts and third-party accounts |
| GRC / workflow | Source of review approvals | Review records, owner confirmations, and timestamps |
| ITSM | Source of deviation handling | Permission revocation or adjustment tickets |

### 16.3. Collection and Reconciliation

The collector extracts the population from CRM/IAM at the cutoff date and reconciles it against HRIS and the vendor list to detect accounts lacking an active relationship. Review records show owners inspected the list and decided to keep, modify, or revoke permissions. Tickets prove deviations were addressed.

The assessment team checks pre- and post-review account counts, privileged accounts, service accounts, exceptions, and handling times. If an account group is absent from the IAM report, identify another source or record an incomplete population.

### 16.4. Qualified Conclusion

If the IAM report covers employees yet excludes vendor accounts, the conclusion can apply only to the verified scope. One must not claim the entire CRM was reviewed. Supplement with the vendor management source, verify third-party accounts, and update the evidence mapping.

## 17. Common Mistakes

- **Confusing repository with source:** a stored file does not prove reliable provenance.
- **Using screenshots as sole evidence:** fails to prove population, period, or continuity.
- **Using dashboards without tracing back:** overlooks filters, aggregation logic, and excluded data.
- **Trusting logs blindly:** fails to check config, edit permissions, retention, and time synchronization.
- **Not designating an authoritative source:** units use different data for the same control.
- **Not saving queries and metadata:** cannot reproduce how the artifact was created.
- **Not reconciling population:** report looks complete yet misses accounts, regions, or vendors.
- **Using confirmations in place of evidence:** owner confirms completion without supporting records.
- **Assuming vendor reports cover all responsibilities:** overlooks scope, exceptions, and customer-controlled portions.
- **Not protecting evidence:** sensitive data is shared or modified without authorization.
- **Not documenting limitations:** conclusions exceed the scope that the source can prove.
- **Not reviewing sources after changes:** broken integrations or logging config changes leave outdated mappings.

## 18. Evidence Source Quality Self-Check

When selecting or using an evidence source, ask:

- Is the source directly relevant to the control objective and assertion to prove?
- Is the source designated authoritative for the required data?
- Who owns, who administers, and who can alter the data?
- Does the source cover the full population, systems, tenants, regions, and period?
- Are timestamps, time zones, and data latency clearly understood?
- Are queries, filters, export methods, and metadata saved?
- Can authenticity, integrity, and reproducibility be verified?
- Is there a reconciliation source or independent check when needed?
- Is the artifact linked to Control ID, Risk ID, Asset ID, and assessment period?
- Are access permissions, retention, and disposal appropriate?
- Is there a chain of custody when purpose or risk level requires it?
- Are source limitations recorded and reflected in conclusions?

## 19. Applied Exercise

An organization needs to prove that the production configuration change control was executed properly. The operations team supplies a spreadsheet listing 25 changes in the month along with several ticket screenshots. The CI/CD system holds deployment logs, ITSM holds change requests and approvals, and the cloud platform stores audit logs. The spreadsheet was compiled by the operations team itself and has no direct links to source data.

Perform the following:

1. Define the assertion to prove and the population to inspect.
2. Classify source, artifact, and repository in the scenario.
3. Assess the limitations of the spreadsheet and screenshots.
4. Select primary and reconciliation sources for requests, approvals, deployments, and configuration state.
5. Determine metadata to save so the list of 25 changes can be reproduced.
6. Propose how to reconcile ITSM, CI/CD, and cloud audit logs to detect changes lacking tickets.
7. State how to protect evidence and assign collector permissions.
8. Draft an appropriate conclusion if several changes lack logs or cannot be traced back to sources.

A sound approach checks the provenance of the population, independently reconciles process steps, and explicitly states data limitations. Do not conclude the entire control is effective based solely on an operations-compiled spreadsheet.

Evidence sources are the foundation for proving whether control activities actually occurred and achieved objectives. When the organization designates authoritative sources, evaluates reliability, collects within proper scope, saves metadata, preserves integrity, and links artifacts to controls and risks, governance conclusions become well-founded and traceable. Evidence sources must be managed as part of the control framework, because an unreliable or incomplete source can skew risk assessments even if collection procedures were formally followed.
