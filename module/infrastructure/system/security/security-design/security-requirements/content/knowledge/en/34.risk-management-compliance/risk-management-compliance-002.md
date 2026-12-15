# Prepare

Prepare is the preparation step so the organization and development team share a common understanding of the system to protect, the risks to manage, decision-making responsibilities, and inputs for specifying security requirements. Without clarity on where data goes, who is accountable, or what level of harm is acceptable, teams easily pick controls out of habit and write unverifiable requirements.

Within the **Risk management and compliance** chapter, this lesson uses the Prepare step of the **NIST Risk Management Framework (RMF)** as a reference framework. NIST describes this step's purpose as preparing organizational levels to manage security and privacy risks. Key outputs include roles, risk management strategy, risk tolerance, identification of common controls, and continuous monitoring direction. [Source: NIST — RMF Prepare Step](https://csrc.nist.gov/projects/risk-management/about-rmf/prepare-step).

The practical section focuses on security requirements design: turning business context, data, and threat models into requirements with owners, architectural enforcement points, and test criteria. Forms, thresholds, and scenarios below are examples built for this lesson, not mandatory NIST templates.

## 1. Learning objectives

After this lesson, learners can:

- Explain what foundation Prepare establishes for risk management and compliance.
- Define system scope, stakeholders, assets, and data life cycles.
- Distinguish risk-derived requirements from obligations originating from identified compliance sources.
- Clarify decision authority, risk acceptance authority, and evidence-provision responsibilities.
- Translate preparation outputs into requirements for authentication, authorization, data, logging, and recovery.
- Allocate requirements to the system, platform, or shared providers.
- Determine when records are ready for subsequent activities and when they must be updated.

The desired output of Prepare is a usable set of decisions and inputs, not merely a document with every box filled in.

## 2. Position of Prepare in RMF and the development life cycle

### 2.1. Reference framework

In NIST SP 800-37 Revision 2, Prepare tasks are divided into organization-level and system-level groups. The table below summarizes task names for lookup guidance:

| Group | ID | Short summary |
|---|---|---|
| Organization | P-1 | Risk management roles |
| Organization | P-2 | Risk management strategy |
| Organization | P-3 | Organization-wide risk |
| Organization | P-4 | Organizational baselines/profiles |
| Organization | P-5 | Common controls |
| Organization | P-6 | Impact-level prioritization |
| Organization | P-7 | Continuous monitoring strategy |
| System | P-8 | Mission/business |
| System | P-9 | Stakeholders |
| System | P-10 | Assets |
| System | P-11 | Authorization boundary |
| System | P-12 | Information types |
| System | P-13 | Information life cycle |
| System | P-14 | System risk |
| System | P-15 | Requirements definition |
| System | P-16 | Enterprise architecture |
| System | P-17 | Requirements allocation |
| System | P-18 | System registration |

P-4 and P-6 are marked optional in the reference document. Implementation must consider context and applicable scope. [Source: NIST SP 800-37 Rev. 2, Section 3.1](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-37r2.pdf).

### 2.2. Practical workflow

In a software project, work can be organized as follows:

```mermaid
flowchart LR
    B["Business context"] --> S["Scope and responsibilities"]
    S --> D["Assets and data flows"]
    D --> R["Risks and applicable obligations"]
    R --> Q["Security requirements"]
    Q --> A["Allocation to architecture"]
    A --> V["Verification criteria"]
    V --> H["Inputs for next steps"]
    H --> C["Changes or new findings"]
    C --> S
```

This diagram shows how learning and requirement implementation activities are organized; it does not replace the full RMF sequence or tasks.

Prepare must be revisited when significant changes occur: adding data types, connecting providers, entering new markets, changing authentication architecture, adding admin features, or discovering a new attack path. Preparing upfront reduces late design rework; updating when the system changes keeps records aligned with reality.

### 2.3. Preparing inputs and confirming results are two separate things

Prepare may establish that the system must revoke data-download permissions within an agreed deadline. Proving the system fulfills that requirement needs testing or assessment evidence at the appropriate stage.

Similarly, recording "use centralized identity service" is only an architectural and dependency decision. Concluding that login is secure still requires verifying configuration, how the application validates identity, session handling, and bypass paths.

Prepare records should therefore clearly distinguish:

- Known and substantiated.
- Decided but not yet implemented.
- Remaining assumptions needing verification.
- Open questions needing answers from authorized roles.
- Risks requiring treatment before an agreed milestone.

## 3. Establishing context and decision authority

### 3.1. Start from business objectives

Before asking "which encryption algorithm should we use," understand:

- Which processes does the system support?
- Who depends on the system's outputs?
- What are the consequences of an incorrect decision or modified data?
- How long can the service be down before causing significant impact?
- Which data must remain accurate, confidential, or available on time?
- Could data processing harm individuals even without a data breach?
- Which other organizations and services does the system connect to?

For example, an enterprise invoicing portal can cause harm through invoice disclosure, misdirected recipients, duplicate documents, or unavailability during reconciliation periods. Focusing solely on login passwords misses many data and operational risks.

### 3.2. Clarifying tolerance direction and decision thresholds

Risk tolerance terms need consistent organizational definitions. As used in this lesson:

- **Risk tolerance direction:** describes types and levels of risk the organization is willing to consider to achieve objectives.
- **Operational thresholds:** concrete limits used to categorize, treat, or escalate decisions.
- **Residual risk acceptance:** decision on a specific risk after knowing scope, measures, and unaddressed parts.

Example direction: the service may tolerate a minor delay in data export features, but will not accept an uncontrolled cross-tenant read path.

To be actionable, direction must become concrete rules, such as:

> If a tenant A user is found able to read tenant B content, the affected feature must be blocked or fixed before release. Release owners must not rely on "hard-to-guess URLs" to treat the risk as resolved.

This is an illustrative project rule, not a universal threshold for all organizations. Recovery deadlines and thresholds must be finalized by business owners based on impact and service-delivery capability.

### 3.3. Assigning roles

| Role in the example | Primary responsibility | Decision or output to provide |
|---|---|---|
| Business owner | Explains value, impact levels, and priorities | Critical processes, acceptable disruption limits |
| System owner | Accountable for scope and actual system state | Component inventory, dependencies, treatment plans |
| Risk decision authority | Decides within delegated authority | Accept, require mitigation, or escalate |
| Security architects and engineers | Translate risks into requirements and enforcement points | Threat model, specification, requirement allocation |
| Data owner and privacy lead | Clarify data types, purposes, life cycle | Rules for collection, access, retention, disposal |
| Compliance lead | Identify obligation sources and applicability | Substantiated obligation registry and scope |
| Operations/platform team | Provide shared capabilities and operations | Service limits, monitoring, recovery, configuration evidence |
| Verification team | Define how requirements are assessed | Test criteria and evidence plan |
| Provider representative | Clarify committed service parts | Service scope, responsibilities, and available evidence |

This is an illustrative assignment, not a mandatory standard title chart. One person may hold multiple roles depending on the organization, yet decision authority and final accountability must remain clear.

An implementer of a control can propose accepting a limitation of that control. That proposal does not become a decision until reviewed and recorded by the authorized official.

## 4. Defining system scope

### 4.1. Questions that must be answered

A usable scope description must show:

- Components belonging to the managed system.
- Environments in scope: development, testing, production, standby.
- Datasets and associated storage locations.
- Inbound and outbound interfaces.
- Shared services or external providers.
- Responsibilities belonging to the system versus external parties.
- How dependencies are handled when degraded, failing, or changing policies.

"Runs on the cloud" is not a scope description. It is still necessary to know which accounts, configurations, admin permissions, and data fall under the team's responsibility.

### 4.2. Authorization boundary and trust boundary

The **operational authorization boundary** defines the system scope brought into a risk management decision or operational approval. How it is drawn depends on governance models and service relationships.

A **trust boundary** marks where data or operations cross between zones with different trust assumptions, such as browser to API or application to external provider.

The two boundaries can differ. A system within a single management scope still has multiple internal trust boundaries. A service outside the management scope can still create severe risk for the system.

Do not exclude a dependency from risk analysis merely because it sits outside the authorization boundary.

### 4.3. Multi-tenant invoice portal example

Suppose the invoice portal has these components:

```mermaid
flowchart TB
    U["Users"] --> UI["UI"]
    UI --> API
    subgraph SYS["Invoice system scope in the example"]
        API["Invoice API"] --> DB["Database"]
        API --> Q["Queue"]
        Q --> W["Invoice export worker"]
        W --> DB
        W --> O["Invoice file store"]
    end
    IDP["Shared identity service"] --> API
    API --> AUD["Centralized audit store"]
    W --> KEY["Key management service"]
    W --> MAIL["Notification provider"]
```

The diagram is simplified for the example. In real deployments, actual data flows and administrative connections must be added, including audit flows from workers, key distribution, backups, caches, and support tools.

From the diagram, identify questions such as:

- Who configures the application's client in the identity service?
- Who manages worker permissions to the file store?
- Who owns the encryption key policy?
- Does the notification email attach the invoice or only notify of new data?
- What data appears in queues and error logs?
- During recovery, is tenant metadata restored consistently with files?

A diagram is useful when it exposes missing questions and responsibilities.

## 5. Inventorying assets and information life cycles

### 5.1. Distinguishing assets from information types

Assets can be data, software, service accounts, keys, infrastructure, interfaces, or a business capability needing protection.

Information types describe processed content, such as customer contact info, invoice content, authorization history, or audit events. One information type can appear across multiple assets.

For instance, invoice data may reside in the database, export files, backups, retry queues, and support tools. Inventorying only the database creates an artificially narrow view of scope.

### 5.2. Illustrative information inventory

| Information type | Purpose | Locations to examine | Impacts to analyze | Open questions to settle |
|---|---|---|---|---|
| Customer contact info | Send business notifications | Database, notification provider | Identity disclosure, misuse | Which fields genuinely need to leave the system? |
| Invoice content | Create, query, reconcile | Database, files, backups | Data disclosure, value tampering | Who may view and who may edit in each state? |
| Tenant metadata | Data isolation | Database, jobs, files, cache | Wrong tenant assignment causing cross-access | Where is consistency checked? |
| Auth/session data | Identify principals | Identity service, API, client | Account takeover | Which data may be stored and for how long? |
| Audit | Trace critical actions | Audit store, investigation exports | Trail loss or data leak via logs | Who may read, edit, export, destroy? |
| Keys and service secrets | Protect access and encryption | Secret store, key service | Key loss, key leak, service outage | Who has access to use, rotate, and revoke? |

Impact assessment in Prepare can start from qualitative descriptions and assumptions. Formal categorization decisions must follow the organization's adopted methodology and authority, rather than being inferred automatically from a "sensitive" label.

### 5.3. Tracking the full life cycle

For each information type, trace through:

```text
Collection or creation
→ Validation and processing
→ Storage
→ Access and sharing
→ Copying, exporting, and backup
→ Retention
→ Disposal or termination of accessibility
```

At each stage, record the handler, purpose, storage location, retention period, access permissions, and copy-creation capability.

For example, deleting an invoice from the production database does not tell whether export files, backups, email attachments, and logs still retain the data. Data disposal requirements must describe scope and handling of copies according to settled obligations and design.

Privacy risks can also stem from over-collection or using information outside intended purposes, even when every accessing account is legitimate. Hence, the inventory should not just have an "encrypted or not" column.

## 6. Initial risk identification

### 6.1. Write scenarios instead of naming weaknesses only

An entry saying "authorization bug" is too brief to guide requirements. Describe instead:

> Under what conditions can which actor or event affect which asset, via which path, and with what consequence?

For example:

> A valid user of tenant A alters the invoice ID in the file download API. If the API checks login only and does not match the invoice's tenant, the user can read tenant B's invoice, exposing customer and transaction information.

From this scenario, the asset, attack condition, enforcement point, and verification criteria are clear. You do not need completed source code to write initial scenarios.

Risks can also come from unintentional events: misconfiguration, key service outage, sync failure, incomplete data recovery, or staff sending notifications to the wrong recipient.

### 6.2. Initial risk register

| ID | Scenario | Primary impact | Current basis/confidence | Treatment direction to clarify |
|---|---|---|---|---|
| R-01 | File download API lacks tenant check | Cross-tenant invoice disclosure | Flow diagram exists; no implementation evidence | Check tenant at read point and test cross-access |
| R-02 | Revoked permission still allows queued jobs to run | Data exported beyond current permissions | Design uses permission cache; latency unsettled | Set revocation bound and check inside worker |
| R-03 | Error logs record tokens and full invoice content | Data disclosure via support systems | Logging request body proposed; unimplemented | Define audit schema and prohibited fields |
| R-04 | Notification provider receives full invoice despite only needing new-data alert | Excessive data processing | Notification purpose clear; payload undesigned | Limit transmitted content and provider permissions |
| R-05 | Database restored without files or with mismatched tenant metadata | Data loss, disruption, wrong access | No consistent recovery design yet | Set recovery scope and criteria |
| R-06 | Key service fails and app skips encryption to keep running | Data stored under unpermitted configuration | Fallback proposed; undecided | Specify behavior when encryption cannot be applied |

Each risk also needs an owner, status, update timestamp, and treatment milestone. The rows above show initial understanding, not a conclusion that the system currently has those vulnerabilities.

### 6.3. Assessing with appropriate certainty

Qualitative levels can be used for prioritization, provided the rationale is recorded:

- Likelihood is evaluated from access paths, actor capability, exposure, and prerequisites.
- Impact relies on data scope, business consequences, and recoverability.
- Confidence shows whether the conclusion rests on evidence or assumptions.

If using ordinal scores, agree on the meaning of each level. Do not interpret multiplying two ordinal scores as a precise loss probability.

Also distinguish:

- Risk prior to measures under consideration.
- Risk in the current deployment state.
- Projected residual risk after implementing measures.
- Residual risk assessed based on evidence.

A measure sitting in the backlog does not reduce current risk simply because an assignee was named.

## 7. Preparing compliance obligation sources

### 7.1. Identifying sources and applicability

A requirement can come from several sources:

- Legal obligations determined applicable to the specific activity.
- Contracts and customer commitments.
- Issued internal policies.
- Partner or provider conditions.
- Frameworks or baselines the organization chooses to adopt.
- Risk-reduction goals chosen by the organization.

Sources differ in authority and scope. An Internet checklist or technical blog post does not automatically become an obligation binding the product.

In Prepare, build a source registry with these fields:

| Field | Content to record |
|---|---|
| Source ID | Stable identifier for traceability |
| Name and version | Identifies the exact effective document |
| Relevant clause or section | Points to concrete basis |
| Applicability conditions | Service type, data, actors, location, contract, or organizational scope |
| Confirming role | Person responsible for interpretation and applicability scope |
| Interpreted obligation | What the system or process must satisfy |
| Related requirements | Requirement IDs implementing the obligation |
| Review date and trigger | When applicability must be re-checked |
| Expected evidence | Configuration, tests, records, or procedures to supply |

Long source texts do not need to be copied verbatim into technical specs. Keep precise enough references so accountable reviewers can verify the interpretation.

### 7.2. Example interpreting a source into requirements

Suppose illustrative contract `CON-01` requires administrative privileges to be protected by step-up authentication, and internal policy `POL-LOG-02` prohibits logging authentication secrets.

From there, the team must determine:

- Which actions count as administrative?
- Which authentication event is strong enough per policy?
- On which side is authentication evidence verified?
- Are there service accounts or support mechanisms needing separate specification?
- Which logs fall under the prohibition?
- Do error paths, tracing, and support systems create copies of secrets?
- Which tests and reviews prove the requirements are met?

These source codes are fictitious examples for the lesson. They do not represent clauses of any specific statute or standard.

### 7.3. Handling conflicts and exceptions

Conflicts can arise between business goals, data rules, and technical capabilities, such as requiring operational data deletion within a deadline while backups follow a different retention schedule.

Document clearly:

1. Which source imposes each obligation.
2. Scope of each type of data copy.
3. Authorized role confirming the resolution approach.
4. Corresponding technical and procedural measures.
5. How it is verified.
6. Open issues and resolution milestones.

An internal risk acceptance decision does not invalidate an applicable obligation. Exceptions may only be used within limits allowed by the obligation source and governance authority.

If applicability or handling remains undetermined, keep status as "needs clarification" instead of marking "compliant."

## 8. From risks and obligations to security requirements

### 8.1. Usable requirement template

A requirement should state:

> When [condition], [component or process] must [behavior] for [target], within [limits]; outcome is verified by [observable criteria].

Accompanying management fields:

```text
Requirement ID / revision
Business, risk, or obligation source
Scope and assumptions
Requirement statement
Acceptance criteria
Owner
Intended enforcement points
Verification method
Dependencies and open questions
```

"Have good authentication" is unclear. "Protected invoice APIs must reject missing, expired, or invalid sessions and return no invoice content" creates an observable obligation.

If a requirement has too many independent outcomes, split it into sub-requirements or sub-obligations for accurate allocation and verification.

### 8.2. Initial requirement set for the example

Time thresholds in the table are example design assumptions requiring confirmation by accountable roles before becoming official requirements.

| ID | Requirement and primary acceptance criteria | Primary source |
|---|---|---|
| REQ-AUTHN-01 | Protected APIs must validate sessions per agreed identity contract; missing, expired, or invalid sessions are rejected with 401 without creating jobs or returning invoice content. | Data protection goal; threat model |
| REQ-AUTHN-02 | Before changing admin permissions, the service must verify a policy-accepted step-up auth event valid within a 5-minute window; this must not trust client-supplied fields alone. | CON-01 |
| REQ-AUTHZ-01 | APIs and workers may process only invoices belonging to tenants the subject is authorized for; client-declared tenant must not be the sole basis; returned data must fit allowed scope. | R-01 |
| REQ-AUTHZ-02 | Within 60 seconds after the authoritative source confirms revocation effective, new invoice access decisions at API and worker must enforce that revocation. In-flight decisions need separate spec. | R-02; business-set threshold |
| REQ-DATA-01 | New invoice files must apply approved encryption and key config; if unable to apply, the operation must not succeed or store under a weaker configuration. | R-06; data policy |
| REQ-DATA-02 | Notifications sent via provider contain only fields approved for notification; do not send full invoices when business flow only requires a new-data alert. | R-04 |
| REQ-AUDIT-01 | Each admin permission change must generate an event with verified actor, target, action, outcome, timestamp, and correlation ID; no tokens or invoice content. Audit read/write/destroy permissions specified separately. | POL-LOG-02; R-03 |
| REQ-REC-01 | Within agreed recovery scope, RPO <= 15 minutes and RTO <= 60 minutes; invoice data, files, and tenant metadata must be consistent, and access controls active before confirming readiness. | R-05; business continuity goal |

This is an illustrative requirement set showing how Prepare outputs can be used. It does not cover all session, data, audit, retention, incident response, or operational needs of a product.

### 8.3. Keeping unresolved questions open

For instance, the organization has not finalized retention durations for each invoice and audit type. Record:

```text
OPEN-RET-01
Description: Retention/disposal schedule per data type and copy not yet defined.
Owner: Data owner coordinating with compliance lead.
Impact: Cannot finalize data disposal requirements and related backup schedules.
Decision milestone: Before storage design approval.
Status: OPEN
```

Do not pick an arbitrary number of days and write it as an official requirement. Also do not treat opening a ticket as resolving the question.

## 9. Allocating requirements to architecture and shared services

### 9.1. Requirements must have enforcement points

A requirement can be implemented in several places:

- Application logic.
- Platform configuration.
- Shared services.
- Operational procedures.
- Provider commitments.
- Combinations of the above.

Requirement allocation must state who owns which part, accompanying assumptions, and what evidence confirms that part works.

| Requirement | Application/system | Platform or shared service | Expected evidence |
|---|---|---|---|
| AUTHN-01 | Check session per contract and protect all in-scope APIs | Provide identity, session config, and verification mechanism | Valid/invalid session tests; client config review |
| AUTHN-02 | Check freshness and event type before admin actions | Provide reliable step-up auth signal | Tests for missing, expired, forged signals; policy review |
| AUTHZ-01 | Enforce tenant and permissions at API, worker, queries | Provide permission data or policy service if any | Cross-tenant tests, output tests, enforcement-point review |
| AUTHZ-02 | Avoid over-caching and check at specified time | Publish current permission state with version/timestamp info | Time-controlled revocation tests |
| DATA-01 | Enforce proper encryption and handle key errors per spec | Provide keys, store config, and usage permissions | Effective config inspection; real object test; key error test |
| DATA-02 | Send payload using allowed field list only | Provider processes within defined scope | Payload test; integration config and commitment check |
| AUDIT-01 | Emit events with schema and strip prohibited data | Receive, store, and protect audit store per agreed duties | Event tests and store permission review |
| REC-01 | Verify consistency and permissions post-recovery | Provide backup, infrastructure, and recovery tools | Timed drill, data reconciliation, and access tests |

Short IDs in the table correspond to `REQ-` prefixed Requirement IDs in Section 8.

### 9.2. Conditional control inheritance

A system may rely on shared capabilities such as an identity service, audit store, or key management. To use provider evidence, understand:

- Which capability is provided and what scope is covered?
- Which environments or configurations qualify?
- What must the consumer configure?
- Which behaviors remain the application's responsibility?
- What is the current evidence?
- Who notifies when configuration or assurance levels change?
- How does the system behave when the service is unavailable?

For instance, an identity service supporting MFA does not mean all application admin operations require MFA. The application must still check the right signal at the right time and protect relevant admin paths.

A provider certificate or report must be checked against the exact service, scope, and period assessed. A provider's name on a document does not suffice to conclude the customer's whole system meets all obligations.

### 9.3. Tracking allocation gaps

If permission revocation requires enforcement within 60 seconds while the policy service only guarantees 5-minute sync, log a design gap. The team may need to change mechanisms, limit features, or escalate to an authorized official.

Do not offload hard parts to "platform" and skip checking real capability. Allocation is valid only when the receiving party confirms responsibility and execution limits.

## 10. Preparing verification criteria and evidence

### 10.1. Define proof methods alongside requirements

Prepare need not build a complete test suite, yet each critical requirement should have an intended verification method. This catches vague or unobservable requirements early.

| Obligation | Intended verification method | Inputs to prepare |
|---|---|---|
| Block cross-tenant reads | Integration tests on API and worker | Two tenants, distinct roles, synthetic data with marker IDs |
| Enforce revocation within 60 seconds | Order- and time-controlled tests | Revocation timestamp from authority, cache/policy version, mechanism to hold worker |
| Keep tokens out of audit | Event inspection and serialization path review | Test tokens, event schema, error logging paths |
| Files properly encrypted | Config inspection and real store test in test environment | Approved keys and config, object metadata access |
| Recover data and meet time target | Recovery drill | Test data, incident scenario, measurement points, readiness criteria |

For denied tests, verify both output and side effects. For example, an API returning 403 while still enqueuing a job fails the "no job created" requirement.

Also include positive controls for allowed paths. A broken service failing all requests could pass denial tests without proving authorization works.

### 10.2. Distinguishing evidence types

| Record type | What does it prove? |
|---|---|
| Requirements sign-off minutes | Accountable parties agreed on what must be satisfied |
| Architecture diagram and allocation table | Where requirements are intended to be enforced |
| Versioned configuration | A specific configuration state was declared or deployed, depending on evidence type |
| Test results | Behavior observed on the recorded build, data, and environment |
| Drill results | Recovery procedures and capability in the executed scenario |
| Risk decision | Authorized role decided how to handle risk within recorded scope |

Do not use design minutes in place of execution results. Do not reuse execution results from another version without assessing change impact.

### 10.3. Preparing safe observability

The team may need correlation IDs, policy version metadata, job states, decision logs, and recovery reconciliation data. These observation points should be designed intentionally.

Evidence need not contain real secrets. Use synthetic data, correlation IDs, and sanitized excerpts. Access permissions and retention for evidence must also be managed.

Without a way to identify which policy version a worker used, proving the 60-second limit becomes difficult. Prepare can generate additional observability requirements before tests are written.

## 11. Preparing monitoring and re-evaluation triggers

### 11.1. Choosing risk-linked signals

Monitoring should answer actionable questions:

| Risk/obligation | Signals to consider | Action when anomalous |
|---|---|---|
| Cross-tenant access | Denial decisions with controlled tenant context; tenant mismatch detections | Investigate; block faulty path if violation confirmed |
| Slow permission revocation | Policy publish/load latency; cache version | Alert and apply agreed degraded behavior |
| Incomplete audit | Event backlog, forwarding errors, reconciliation checks | Fix pipeline per audit assurance requirements |
| Misconfigured encryption | Drift checks and object metadata | Prevent non-compliant operations and handle affected data |
| Unmet backup/recovery | Backup failures, copy freshness, drill results | Remediate capability and re-assess risk level |

Counting denial events alone does not prove there is no unauthorized access. A bypassed authorization path may produce zero denial events. Thus, monitoring must pair with testing and configuration checks.

### 11.2. Assigning recipients and cadence

Each signal group needs:

- Responsible person or team receiving alerts.
- Alert firing conditions and safeguards against missing critical events.
- Response deadlines aligned with impact level.
- Investigation and escalation procedures.
- Protection of data inside signals.
- Schedule for reviewing thresholds, measurements, and alert effectiveness.

Do not collect every request body just because "it might be needed for investigation." Monitoring data must fit purpose and agreed data-protection requirements.

### 11.3. Triggers to return to Prepare

Preparation records must be reviewed when:

- Adding information types or processing purposes.
- Adding tenants with markedly different operational traits.
- Adding access paths like direct downloads, partner APIs, or support actions.
- Changing identity service, providers, deployment regions, or backup mechanisms.
- Changing obligation sources or contract scope.
- Changing disruption or data-loss requirements.
- Incidents, contradictory test results, or evidence of wrong assumptions occur.

The goal is updating affected sections. You do not need to rewrite every document by default for a minor change, but you need a sound basis to determine impact scope.

## 12. Output package and readiness criteria

### 12.1. Lean but usable Prepare package

| Output | Minimum useful content |
|---|---|
| System profile | System ID, owner, business goals, status, and where records are managed |
| Role and decision table | Who supplies info, who implements, who holds decision authority |
| Scope description | Components, environments, data, interfaces, and dependencies |
| Asset/information inventory | Critical assets, info types, locations, owners, and life cycles |
| Initial threat model/risk register | Scenarios, impacts, rationale, owners, and intended treatment |
| Obligation source registry | Sources, versions, applicability, confirming roles |
| Initial requirement set | IDs, sources, scope, criteria, status, and open questions |
| Allocation table | Enforcement points, responsibilities, dependencies, shared parts |
| Verification plan | Methods, conditions, evidence, and executors |
| Monitoring direction | Key signals, owners, and re-assessment triggers |

Outputs can be managed in tools or repositories the organization already uses. System registration should link to a stable identifier and owner so teams find the right records during changes or incidents.

### 12.2. Readiness criteria to proceed

Teams can set these readiness criteria:

1. Scope and primary data flows confirmed by accountable roles.
2. Critical assets, information types, and dependencies identified.
3. Risk decision roles and system owner clearly assigned.
4. Significant risks have owners and treatment directions.
5. Key obligation sources have applicability determined or clear blockers recorded.
6. Key requirements have acceptance criteria and intended verification methods.
7. Allocations to platform or providers have confirmed responsibilities and limits.
8. Open questions have owners, decision milestones, and impact assessments.
9. Records have IDs, versions, and update mechanisms.

Proceeding criteria should tie to work milestones. For example, unsettled retention schedules may block storage design approval, while an unsettled UI detail unrelated to data may be resolved later.

"Ready for further design" is not a conclusion that the system passed verification or is authorized to operate. Reports must state the exact type of decision being made.

## 13. Prepare record template

The template below can be scaled down by size, provided scope, rationale, and accountability remain intact:

```text
PREPARE RECORD

System ID:
System name:
Record revision:
System owner:
Business owner:
Risk decision authority:
Date / next review:

1. Business context
- Mission or business process:
- Users and affected parties:
- Critical outcomes:
- Disruption and data-loss assumptions:

2. Scope
- Components and environments:
- Data stores and interfaces:
- External/shared services:
- Approval boundary:
- Trust boundaries:
- Responsibility assumptions:

3. Information and assets
- Information types:
- Purposes:
- Owners:
- Locations and copies:
- Retention/disposal questions:

4. Risk and obligations
- Risk register reference:
- Applicable source register:
- Risk thresholds and escalation:
- Evidence confidence:
- Unresolved applicability questions:

5. Requirements
- Requirement IDs/revisions:
- Source links:
- Acceptance criteria:
- Architecture allocation:
- Shared-control conditions:
- Verification approach:

6. Operation and governance
- Monitoring strategy:
- Change/review triggers:
- System registration reference:
- Open decisions and blockers:
- Owners and due dates:

7. Handoff
- Receiving team:
- Versioned inputs:
- Decisions confirmed:
- Assumptions to validate:
- Work not yet implemented or verified:
```

The template should not become a place to copy every document verbatim. Use versioned references to keep a single source of truth for each decision type.

## 14. Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Starting with a tool list | Controls detached from real risks | Lock business goals, assets, and scenarios first |
| Treating deployment diagrams as full scope | Misses people, data, processes, and providers | Add information flows and responsibilities |
| Letting security decide all risks | People who understand business impact are excluded | Set authority and duties by decision type |
| Using the same requirement for every system | Unfitting thresholds and implementations | Record source, scope, parameters, and assumptions |
| Picking retention or RTO/RPO arbitrarily | Unfounded specs hard to meet | Finalize with data/business owners and accountable roles |
| Calling every recommendation a compliance obligation | Skewed priorities and unclear commitments | Separate mandatory sources, policies, and risk-reduction choices |
| Assuming providers handle all security | Misses application config and integration | Build responsibility tables and shared-capability conditions |
| Marking planned controls as implemented | Current risk reported lower than reality | Separate plans, implementation, and evidence |
| Closing questions when a ticket is opened | Masks missing inputs | Close only when a recorded decision or result exists |
| Failing to update when adding data flows | Requirements and scope go stale | Set impact-assessment triggers |
| Trying to finish docs before talking to stakeholders | Wrong assumptions persist too long | Use records as collaboration tools to lock decisions incrementally |

## 15. Handoff to design and verification

A useful handoff clearly separates what is locked, what remains open, and what the receiving team must do next. Example for the invoice portal:

```text
Confirmed:
- Scope covers API, worker, invoice data, and file store.
- Access must check tenant and subject permissions.
- Permission revocation applies to new decisions within 60 seconds max.
- Recovery includes consistency across database, metadata, and files.

Needs detailed design/implementation:
- Permission cache loading and expiration mechanism.
- Tenant checks across actual processing paths.
- Key configuration and behavior when keys are unavailable.
- Audit schema and audit store protection permissions.

Open:
- Retention schedule per data type and copy.
- Specific commitments of the notification service.
- Handling in-flight operations at the time of permission revocation.

Not yet concluded:
- Requirements are implemented correctly.
- Thresholds are met in testing or drills.
- System is authorized to operate.
```

Open items must enter appropriate plans and never vanish across team or phase handoffs. Detailed design must preserve links from risks and obligations to Requirement IDs; verification plans continue linking Requirement IDs to tests, evidence, and results.

Prepare grounds security decisions: which system is in scope, what data needs protection, who is accountable, which risk drives which requirement, and how it will be verified. Once these inputs are clear, the team has a solid foundation to select, implement, assess, and maintain controls throughout the development life cycle.
