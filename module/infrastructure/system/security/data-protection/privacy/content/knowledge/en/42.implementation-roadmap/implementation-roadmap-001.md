# From Inventory to Technical Controls

## 1. From a Data List to Practical Safeguards

An organization has a list of systems containing personal data: Account Service, CRM, learning platform, analytics, email provider, data warehouse, and backups. The list records system names, data categories, and owners. However, when asked "where does a user's email travel from and to?", "who can download ticket contents?", or "when a user requests deletion, how are copies in analytics and vendors handled?", the team still cannot answer.

**Inventory** tells you what assets and data the organization has. **Data mapping** shows how data moves, is generated, and is used. **Risk assessment** identifies which activities may cause impact to individuals. **Technical controls** are concrete measures in architecture, code, configuration, and operations designed to reduce those risks. A good implementation roadmap connects these four parts through owners and evidence.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, the **Summary and Implementation Roadmap** chapter translates privacy protection principles into executable work across the personal data lifecycle: purpose specification, collection minimization, transparency, Privacy by Design, controlled sharing, retention/deletion, exercising individual rights, and privacy impact assessment.

### Learning Outcomes

After this lesson, you will be able to:

- Build an inventory and data map reliable enough for decision-making.
- Link data and processing flows with purposes, bases, data subjects, recipients, and retention.
- Turn inventory findings into risk scenarios and remediation priorities.
- Design technical controls with enforcement locations, owners, tests, and evidence.
- Build a phased roadmap with dependencies, release criteria, and measurement metrics.
- Verify post-deployment control effectiveness and update when data/systems change.

## 2. End-to-End Workflow

~~~mermaid
flowchart TD
    A[Business context and purposes] --> B[System/data inventory]
    B --> C[Data flow mapping and lineage]
    C --> D[Purpose, owner, recipient, retention]
    D --> E[Privacy risk assessment / DPIA screening]
    E --> F[Control objectives and design]
    F --> G[Implementation: code, config, process]
    G --> H[Testing and evidence]
    H --> I[Release decision and operational handover]
    I --> J[Monitoring, review, improvement]
    J -->|Changes or new findings| B
~~~

This is an iterative loop, not a one-off project. Adding an SDK, opening a new API, changing purposes, migrating clouds, integrating AI, or expanding user groups can all require updating the inventory and risk assessment.

| Deliverable | What does it answer? | Example |
| --- | --- | --- |
| Inventory | What assets, data, and components exist? | Database, API, bucket, queue, SDK, model artifact |
| Data map | Where does data go and how is it transformed? | Form → API → DB → analytics → vendor |
| Processing register | Why and under what conditions is data processed? | Purpose, data category, subject, recipient, retention |
| Risk register | What harm could happen to individuals? | Profile exposure, unexpected tracking, over-retention |
| Control design | What control outcomes must be achieved, and where? | Field authorization, event minimization, deletion orchestration |
| Implementation evidence | Have controls been implemented and tested? | Code/config version, test report, audit result |
| Operational ownership | Who operates and handles exceptions? | Service owner, privacy owner, runbook, escalation |

An inventory spreadsheet does not replace a data map; a control checklist does not prove controls are effective. Deliverables need to be linked by version-controlled IDs or reference paths.

## 3. Step 1 — Define Scope, Purposes, and Owners

Before inventorying, choose a scope clear enough to complete and verify. Scope may be a product, a data flow, a feature, a shared platform, or a major change.

Record at minimum:

- Product/service and user groups;
- Intended business outcome;
- Participating organizations, internal units, and vendors;
- In-scope systems and environments;
- Personal data likely to be collected, generated, or inferred;
- Inbound/outbound flows, reports, exports, backups, and secondary processing;
- Exclusions and rationale, along with where related records are kept if applicable.

Do not scope solely by a service diagram. For example, "Customer API" may also include mobile SDKs, CRM, email delivery systems, support tools, and partner exports.

| Role | Responsibility in the roadmap |
| --- | --- |
| Business/Product Owner | Confirm purposes, necessity, user groups, and product decisions |
| Data Owner | Confirm data categories, usage permissions, retention, and inventory quality |
| System/Service Owner | Identify technical components, flows, access permissions, and operations |
| Privacy/DPO or privacy lead | Guide impact assessments, individual rights, transparency, and risk governance |
| Security/Platform | Design and test protective controls, logging, identity, encryption, incident response |
| Data/ML Owner | Track datasets, features, models, lineage, and analytical copies |
| Vendor/Procurement Owner | Manage recipients, contracts, sub-processors, and data deletion |
| QA/Control Tester | Verify controls against criteria and store evidence |
| Risk/Executive Approver | Decide on residual risk and resources within authority |

One person may wear multiple hats in a small organization, but who bears ultimate accountability and who holds approval or escalation authority must be clearly defined.

## 4. Step 2 — Build System Inventory and Data Inventory

### 4.1. Inventory Systems First, Then Drill into Data

Start from multiple sources:

- Application catalogs, repositories, and service catalogs;
- Cloud accounts, storage buckets, databases, queues, API gateways, and networks;
- CMDB, architecture diagrams, deployment manifests, and IaC;
- Lists of SDKs, integrations, webhooks, scheduled jobs;
- Data warehouses, BI, experiment trackers, and model registries;
- Backups, archives, disaster recovery, and test environments;
- Contracts, vendor registers, support processes, and operational tickets.

Do not ask only the engineering team. Personal data often shows up in tools the product team does not own, such as analytics, APM, CRM, support platforms, or email delivery services.

### 4.2. Inventory Metadata Fields

| Field | Content to record |
| --- | --- |
| Asset ID | Unique identifier for the system, store, or component |
| Asset name/type | Name and asset type: API, DB, file store, queue, SDK, report |
| Environment | Development, test, staging, production, analytics, backup |
| Business purpose | Business activity using the asset |
| Data categories | Personal data categories and derived data |
| Data subjects | Users, children, parents, employees, customers, or other groups |
| Source/owner | Originating source and Data Owner |
| System owner | Technically accountable team |
| Location | Storage and processing region/territory where known |
| Recipients | Services, recipients, vendors, and sub-processors |
| Access model | Roles, service accounts, object/field-level permissions |
| Retention/deletion | Retention period, trigger, exceptions, and deletion path |
| Evidence/version | Verification source, review date, and document version |

**Do not put real personal data values into the inventory.** Usually only field types and storage locations are needed. Copying an email address or ID number into an inventory spreadsheet can create a new sensitive store and broaden who has access.

### 4.3. Compact Inventory Example

| Asset ID | Component | Data | Purpose | Owner | Recipients |
| --- | --- | --- | --- | --- | --- |
| AST-01 | Account API | Login identifier, credential verifier | Account creation and authentication | Identity Owner | Account DB, security audit |
| AST-02 | Customer DB | Profile, account status | Service delivery | Customer Data Owner | API, backup |
| AST-03 | Analytics SDK | Necessary events and device metadata | Feature quality measurement | Product Analytics Owner | Analytics vendor |
| AST-04 | Support Platform | Support request content | Issue resolution | Support Owner | Support vendor |
| AST-05 | APM/Log | Technical events, traces, and errors | Operations/security | Platform Owner | Observability provider |

This is a hypothetical example. In practice, each asset must be cross-checked against configurations, traffic, and contracts rather than relying solely on names in documentation.

## 5. Step 3 — Map Data Flows and Lineage

Inventory tells you which components exist. Data flow tells you **how a piece or category of data moves through those components**.

### 5.1. How to Map

1. Pick a specific processing activity, such as account creation or submitting a deletion request.
2. Identify the data source and the purpose at the source.
3. Map systems that receive, transform, store, query, export, or delete.
4. Label data fields along each edge, not just "PII."
5. Mark trust boundaries, processing regions, vendors, and environments.
6. Record access controls, safeguards, retention, and copies.
7. Identify secondary flows: retries, dead-letter queues, caches, logs, backups, reports, and exports.
8. Confirm the diagram with each component's owner.

~~~mermaid
flowchart LR
    U[User] --> WEB[Web / Mobile]
    WEB --> API[API Gateway]
    API --> S[Business Service]
    S --> DB[(Operational DB)]
    S --> Q[Event Queue]
    Q --> A[Analytics]
    S --> V[External Vendor]
    S --> LOG[Logs / APM]
    DB --> BI[Warehouse / BI]
    DB --> B[Backup]
    A --> AV[Analytics Provider]
    V --> VP[Provider Systems]
~~~

On an actual diagram, label field names or field groups on each arrow, such as `accountRef`, `eventCode`, `contactEmail`, `messageBody`. Labeling an arrow "customer data" is usually too generic to determine which fields can be dropped or where restrictions are needed.

### 5.2. Build Data Lineage

Lineage answers what source data is copied, transformed, or inferred into:

| Source data | Transformation | Derived data | Where used |
| --- | --- | --- | --- |
| Login dates | Weekly count | Login frequency | Analytics |
| Course history | Progress calculation | Completion score | Learning dashboard |
| Ticket content | Category extraction | Support topic label | Operations report |
| Transactions | Monthly aggregation | Spending band | Fraud/risk analytics |

Derived data can still relate to an individual or allow inferences about them. Do not exclude it from the inventory simply because it no longer holds raw source values.

### 5.3. Check Overlooked Copies

- Caches and CDNs;
- Queue retries/dead-letter queues;
- Search indexes and vector databases;
- CSV/PDF exports and temporary files;
- APM, crash reports, debug logs;
- Notebooks, local workspaces, and experiment trackers;
- Backups, snapshots, and disaster recovery;
- Vendors and sub-contractors.

If a data path cannot be confirmed, record status **unknown**, an owner, and an investigation deadline. Do not assume "not shown on the diagram" means "does not exist."

## 6. Step 4 — Link Purposes, Subjects, and Processing Conditions

A technical inventory does not by itself answer whether the organization is permitted to process data in that manner. It must be combined with a processing register to link specific purposes, bases or processing conditions identified under applicable regulations, relevant individual groups, necessary data categories, decision-makers, processors, recipients, notices, choices, retention, deletion, and supported rights.

### Purpose-to-Data Mapping Example

| Purpose ID | Purpose | Data needed | Individuals | Component | Recipients | Retention |
| --- | --- | --- | --- | --- | --- | --- |
| P-01 | Login | Login identifier, credential verifier | Users | Identity service | DB, security tooling | Per account policy |
| P-02 | Course delivery | Account reference, progress | Learners | Learning service | Backup, necessary reports | Per service lifecycle |
| P-03 | Send notifications | Contact endpoint, notification type | Users | Notification service | Email provider | Per purpose and contract |
| P-04 | Measure feature quality | Event code, necessary timestamp | Users | Analytics pipeline | Analytics vendor | Per analytics policy |

Examples do not determine legal bases. Each purpose must be assessed by jurisdiction, party roles, data types, and actual activities. One field may serve multiple purposes, but each purpose and its distinct conditions must be recorded explicitly rather than lumped together.

### Data Minimization Check

For each field:

1. Is it genuinely needed to achieve the purpose?
2. Can a reference code or aggregated data be used instead?
3. Can it be asked later, when the feature actually needs it?
4. Can precision, duration, or granularity be reduced?
5. Can it be processed only at the source without sending it to another service?
6. Can it be omitted from logs, exports, or reports?

If the answer to "why is this needed?" is unclear, create an action for the Product/Data Owner to decide before deploying or expanding processing.

## 7. Step 5 — Assess Risks and Prioritize

Privacy risk should describe potential impacts **on individuals**, not solely on technical assets or potential fines.

A good scenario includes: **cause/condition → processing event → data/individuals involved → potential harm → existing measures → uncontrolled gaps**.

Example: an analytics SDK is configured to send email and screen content alongside events. Vendor staff have broader workspace access than needed. If data is viewed or reused outside its purpose, users may lose control over their contact details and private content.

| Illustrative priority | Indicator | Handling approach |
| --- | --- | --- |
| Critical | Ongoing exposure of sensitive/large-scale data or severe impact | Immediate containment, escalate, urgent decision |
| High | Misconfigured access path or missing critical control | Prioritize in nearest release cycle, apply interim measures |
| Medium | Control exists but lacks coverage, evidence, or review | Schedule and track deadline |
| Low | Limited risk, appropriate controls and evidence in place | Maintain periodic checks |

This is an illustrative scale only; apply the organization's approved scales and thresholds. Do not use a simple numeric score to downplay severe impacts on children or cases where data is hard to retract.

### Link to DPIA/PIA

Inventory and mapping are key inputs to a DPIA/PIA: describing the activity, purposes, flows, data categories, recipients, and context. Risk assessment results indicate which controls must be implemented, who is accountable, and what conditions must be met before release. When data, technology, purposes, scale, or recipients change significantly, DPIA screening and existing records must be revisited per applicable regulations/policies.

## 8. Step 6 — Convert Risks into Control Objectives

Do not start by picking tools. Start with the **control outcome to be achieved**.

| Risk | Control objective | Possible technical controls |
| --- | --- | --- |
| API returns another tenant's data | Caller can read only authorized objects and fields | Tenant isolation, object/field authorization, DTO allowlist |
| SDK sends excessive fields | Only approved events and fields leave the application | Event schema, egress filter, consent/purpose gate where applicable |
| Logs capture ticket content | Logs do not contain unnecessary raw personal payloads | Structured logging allowlist, redaction, marker scan |
| Public exports | Exported files are private by default and downloadable only by authorized users | Private storage, short-lived access, policy-as-code |
| Expired data remains in cache/index | Expired copies are handled across all relevant stores | TTL, deletion workflow, downstream reconciliation |
| Vendor retains data past retention | Recipients comply with retention and deletion requests per agreement | Vendor API/process, contractual controls, deletion evidence |

### Choosing the Right Enforcement Layer

| Layer | Control examples | When useful |
| --- | --- | --- |
| Product/UX | Minimal forms, separate choices, contextual notices | Prevents unexpected collection and use |
| API/application | Authorization, DTO allowlist, purpose gate | Controls requests/responses and actions |
| Database/storage | RBAC, row/column policies, encryption, private buckets | Protects stored data and exports |
| Pipeline/analytics | Schema contracts, field filtering, retention | Prevents excess data from spreading to secondary stores |
| Identity/keys | Least privilege, short-lived credentials, key rotation | Limits access and blast radius if secrets leak |
| Observability | Log allowlists, masking, restricted traces | Avoids turning logs into a second data store |
| Vendor | Data contracts, access boundaries, retention/deletion | Manages risk at recipients |
| Governance/operations | Approvals, runbooks, reviews, escalation | Sustains controls as systems evolve |

A control may require multiple layers. For example, keeping email out of analytics should be enforced right at the event producer and re-checked at egress/schema validation; relying solely on a vendor's promise to drop the field fails to address over-transmission at the source.

## 9. Step 7 — Design Testable Technical Controls

### 9.1. Response Minimization and API Authorization

Java/Spring example:

~~~java
public record CustomerSummary(
    String accountRef,
    String displayName,
    String accountStatus
) {}

@Service
public class CustomerQueryService {
    private final CustomerRepository repository;
    private final CustomerPolicy policy;

    public CustomerQueryService(
        CustomerRepository repository,
        CustomerPolicy policy
    ) {
        this.repository = repository;
        this.policy = policy;
    }

    public CustomerSummary getSummary(
        CallerContext caller,
        String accountRef
    ) {
        Customer customer = repository
            .findByTenantAndId(caller.tenantId(), accountRef)
            .orElseThrow(NotFoundException::new);

        if (!policy.canReadSummary(caller, customer)) {
            throw new NotFoundException();
        }

        return new CustomerSummary(
            customer.getId(),
            customer.getDisplayName(),
            customer.getAccountStatus()
        );
    }
}
~~~

This snippet illustrates the idea of **server-side checking and returning a DTO containing only necessary fields**. Repositories, principals, and policies must be properly implemented. In a real system, use projections to avoid loading sensitive columns unnecessarily; also test exports, search, nested objects, and other endpoints. Do not trust the UI merely hiding fields.

### 9.2. Event Schema Allowlist

Example minimal analytics event:

~~~json
{
  "eventName": "course.started",
  "accountRef": "synthetic-account-42",
  "courseCategory": "language",
  "occurredAt": "2026-11-30T03:00:00Z"
}
~~~

Do not send emails, names, learner content, tokens, or directly accessible internal IDs unless needed. Reference codes can still link to an individual; linkability and retention must be controlled.

Schemas require a list of approved events/fields, purposes and owners, validation at producer/consumer or egress, versioning, a review process when adding fields, tests rejecting events outside the allowlist, and tracking across SDKs, server-side events, and retry queues.

### 9.3. Secure Logging

An audit event may only need:

~~~json
{
  "eventType": "customer.record.view",
  "actorRef": "staff-182",
  "resourceRef": "synthetic-account-42",
  "outcome": "allowed",
  "purposeCode": "CUSTOMER_SUPPORT",
  "occurredAt": "2026-11-30T03:00:00Z"
}
~~~

Do not log passwords, access tokens, ID documents, ticket contents, or full requests/responses merely for debugging convenience. Use synthetic fixtures with markers to test application logs, reverse proxies, APM, crash reporting, and dead-letter queues; store filtered scan results.

### 9.4. Private-by-Default Storage

For exports or documents containing personal data:

- Private by default;
- Grant access by identity and scope;
- Short-lived access links when truly needed;
- Separate permissions for create, read, share, and delete;
- Policy-as-code blocking unapproved public configurations;
- Runtime configuration and drift scanning;
- Test anonymous, cross-tenant, expired, and cache/CDN access.

### 9.5. Retention and Deletion Orchestration

~~~mermaid
flowchart TD
    A[Approved deletion request / retention trigger] --> B[Resolve data lineage]
    B --> C[Check valid hold or exception]
    C --> D[Delete or restrict primary DB]
    D --> E[Cache / search / queue / export]
    E --> F[Vendor and downstream systems]
    F --> G[Backup lifecycle and post-restore handling]
    G --> H[Reconcile outcomes]
    H --> I[Record minimal evidence and respond]
    H -->|Failure| J[Retry / escalation / risk review]
    J --> H
~~~

Not every backup platform supports immediate single-record deletion. Policies must describe backup lifecycles, access restrictions, retention limits, and how to ensure deleted data is not served again after a restore. Retention exceptions must have a basis, scope, and approver.

## 10. Step 8 — Sequence Implementation by Risk and Dependencies

A roadmap should not be ordered solely by ease of implementation. Consider impact on individuals if unaddressed, exploitability or exposure level, number of affected systems and flows, dependencies between controls, ability to reduce risk quickly with interim measures, effort/resources, and legal/contractual conditions.

A foundational control such as identity, data contracts, or standardized logging can pave the way for many other controls. However, if a data path is publicly exposed, contain it immediately instead of waiting to complete an organization-wide inventory program.

| Priority | Work examples | Rationale |
| --- | --- | --- |
| P0 — Contain now | Disable public links, revoke tokens, stop SDK sending improper data | Stop ongoing harm |
| P1 — Foundation | Owners, inventory, data map, purposes, vendor flows | Create a source of truth for control design |
| P1 — High-risk controls | API authorization, private storage, log redaction, consent/purpose gate | Reduce common exposure and misuse paths |
| P2 — Lifecycle | Retention, deletion orchestration, DSR workflow, backup restore | Protect the entire lifecycle |
| P2 — Evidence/automation | CI tests, policy-as-code, monitoring, and control reports | Detect regressions and prove effectiveness |
| P3 — Optimization | Coverage, broader automation, advanced metrics | Sustain and improve at scale |

This is a reference ordering. Actual priorities must be based on the organization's risk assessment and obligations, not a fixed ranking table.

## 11. Phased Implementation Roadmap

### Phase 0 — Kickoff and Hotspot Remediation

**Goal:** align on scope and stop obvious ongoing exposures.

Activities: designate sponsor, Product Owner, Data Owner, and privacy/security leads; select priority products/flows; identify public paths, overly broad permissions, exposed secrets, or logs leaking data; apply controlled containment when needed; document assumptions and unknowns.

Outputs: project charter, owner map, hotspot list, urgent remediation decisions, and inventory scope.

### Phase 1 — Inventory and Mapping

**Goal:** understand data, purposes, systems, recipients, and copies.

Activities: gather system inventory from repositories, cloud, and vendors; build data inventory and processing register; map flows, lineage, and trust boundaries; confirm owners, purposes, data subjects, recipients, and retention; log unverified items with owners and investigation deadlines.

Outputs: confirmed inventory, data-flow map, processing register, vendor register, and coverage report.

### Phase 2 — Risk Assessment and Control Design

**Goal:** translate findings into testable engineering criteria.

Activities: DPIA/PIA screening and risk assessment; describe scenarios, individual impacts, and existing controls; select control objectives; define enforcement points, owners, dependencies, and acceptance criteria; approve designs and expected residual risks.

Outputs: risk register, control matrix, target architecture, backlog, and decision log.

### Phase 3 — Build and Deploy

**Goal:** embed controls into applications, platforms, and processes.

Activities: API/field authorization, schema allowlists, and minimization; log/telemetry redaction and private storage; consent/purpose state and DSR workflows; retention/deletion jobs and downstream reconciliation; vendor configuration, contracts, and egress controls; runbooks, training, operational permissions, and exception handling.

Outputs: deployed code/config, runbooks, policies, tests, and evidence.

### Phase 4 — Verification and Release

**Goal:** prove controls work on the release candidate build.

Activities: positive/negative tests; check APIs, UI, storage, logs, queues, vendors, and backups in scope; test retention, individual rights, and restore; review residual risks, exceptions, and open actions; approve release conditions and operational handover.

Outputs: test/evidence report, sign-off, release decision, and tracking list.

### Phase 5 — Monitoring and Improvement

**Goal:** maintain controls as products and ecosystems evolve.

Activities: monitor access, exports, public configurations, logs, and vendor flows; measure KPIs for inventory coverage, control tests, deletion, and DSRs; conduct periodic reviews and change-triggered reviews; run RCA/CAPA after findings or incidents; update Profile/roadmap, budget, and owners.

Outputs: monitoring report, audits, CAPA, revised inventory, and next-cycle roadmap.

## 12. Control Matrix — Connecting Risks to Engineering

| Risk ID | Control objective | Control | Location | Owner | Test/evidence |
| --- | --- | --- | --- | --- | --- |
| R-01: API returns unauthorized data | Actor reads only permitted objects/fields | Tenant + object + field authorization | Service/DB | API Owner | Negative integration tests |
| R-02: Analytics receives extra fields | Only allowlisted events are sent | Schema validation and egress filter | Client/server event producer | Analytics Owner | Payload scan |
| R-03: Logs contain payloads | Do not store unnecessary raw PII | Structured logging/redaction | App/APM/proxy | Platform Owner | Synthetic marker scan |
| R-04: Public exports | No anonymous access | Private storage and policy enforcement | Object storage/API | Storage Owner | Anonymous/cross-tenant tests |
| R-05: Improper data retention | Expired data is no longer served | Retention + deletion orchestration | DB/cache/index/vendor | Data Owner | Delete/restore reconciliation |
| R-06: DSRs missed | Requests handled per process and deadline | Case workflow/deadline/escalation | Privacy Operations | Privacy Ops Owner | Scenario tests and case audit |
| R-07: Vendor retains data out of scope | Data processed only under approved conditions | Contract, access, retention, deletion | Vendor boundary | Vendor Owner | Review and deletion evidence |

Every control should have a Control ID and version, linked risks/requirements, expected outcome, owner and system boundary, implementation config/code, test procedure and acceptance criteria, evidence location/classification, frequency/monitoring, and failure handling.

## 13. Evidence and Acceptance Criteria

A control should only be marked implemented when evidence matches the claim.

| Claim | Weak evidence | Stronger evidence |
| --- | --- | --- |
| API protects data by tenant | "Added security annotation" | Tests with cross-tenant principals and fixture objects; no data returned |
| Analytics does not collect email | "Disabled field in dashboard" | Payload captures from client/server and egress schema tests |
| Logs are masked | Screenshot of filter config | Synthetic marker scan across app logs, APM, and error tracker |
| Export files are private | "Bucket created as private" | Runtime checks, anonymous URLs, expiry, CDN, and cross-tenant access |
| Data deletion succeeded | Ticket marked Done | Reconciliation across in-scope DB/cache/index/queue/vendor, plus restore test |
| Vendor complies with deletion | Generic promise email | Verifiable evidence covering scope, timelines, and contractual duties |

### Sample Acceptance Criteria for an API

1. Authorized users see the exact defined field set.
2. Cross-tenant users cannot read objects.
3. Same-tenant users lacking permissions cannot read restricted fields.
4. Adding a field to an entity does not automatically expose it in responses.
5. Export/search/nested endpoints enforce the same policy.
6. Logs contain no raw responses or unnecessary sensitive data.
7. Tests run against the recorded build and policy version.

### Evidence Metadata

~~~yaml
evidenceId: "PRIV-EVD-API-014"
controlId: "CTRL-API-01"
riskId: "R-01"
testId: "CROSS-TENANT-NEGATIVE"
applicationVersion: "release-2.4.0"
policyVersion: "authorization-v5"
environment: "staging-synthetic"
executedAt: "2026-11-30T03:00:00Z"
expected: "No customer fields returned"
observed: "Request denied; empty response body"
status: "PASS"
reviewerRole: "privacy-control-reviewer"
limitations:
  - "Production monitoring verified separately"
~~~

Values are illustrative only. Evidence should not contain real personal information, tokens, or raw payloads. Use synthetic fixtures and store artifacts in a location with appropriate access control, retention, and integrity.

## 14. Managing Dependencies, Changes, and Exceptions

### 14.1. Dependencies Between Controls

- Retention cannot be controlled until you know where data and copies reside.
- End-to-end deletion cannot be executed without lineage and downstream system owners.
- Analytics minimization cannot be measured without event schemas and purposes.
- API authorization cannot be accepted without a role/object/field matrix.
- Vendor obligations cannot be defined without knowing what data is actually sent and who receives it.

The roadmap must state dependencies clearly and avoid marking a control complete just because one piece is deployed.

### 14.2. Update Triggers

Trigger inventory/risk/control updates when adding fields or user groups; changing processing purposes; adding APIs, SDKs, events, models, analytics, or vendors; changing processing regions; extending retention; experiencing incidents, complaints, or new findings; or facing changes in law, contracts, and internal policies.

Embed privacy reviews into change management and design reviews. Do not wait for an annual audit to discover an SDK deployed months earlier.

### 14.3. Exception Management

When a control cannot yet be implemented:

1. Record the control/risk ID and affected scope.
2. Describe the reason, duration, and alternatives.
3. Assess residual risk to individuals.
4. Assign an owner, approver, and expiration milestone.
5. Establish interim measures and enhanced monitoring if appropriate.
6. Re-review before expiration.

Exceptions must not auto-renew. If risk is severe or regulations do not allow processing to continue under those conditions, defer/disable the related activity and escalate to the proper authority.

## 15. KPIs for Tracking the Roadmap and Effectiveness

| Category | Suggested KPI | Caution |
| --- | --- | --- |
| Inventory | % of assets/flows with owner, purpose, and verification date | A stale file does not count as verified inventory |
| Mapping | % of flows with source, destination, fields, and retention | Distinguish `confirmed` from `unknown` |
| Vendor | % of recipients with current reviews | Do not count signed contracts alone |
| Risk | % of high-priority actions completed and verified | Do not use closed tickets in place of evidence |
| Technical controls | % of controls passing in the latest test run | State scope, version, and skipped tests |
| Deletion | % of deletion cases reconciled across all in-scope stores | Do not claim all backups are deleted without verification |
| DSR | % of requests completed on time per approved definition | Include open overdue requests in the appropriate cohort |
| Exceptions | Number of overdue or ownerless exceptions | Do not let temporary exceptions become permanent |
| Training | Pass rate on role-based scenario assessments | Completion rate does not measure ability to apply |
| Incidents | Time to containment, repeat defect count, and CAPA effectiveness | Do not use low incident counts as sole proof |

Each KPI needs a numerator, denominator, cohort, period, owner, data source, and exception rule. Dashboards should show minimal metadata only; avoid exposing names or contents of privacy requests to people who do not need to know.

## 16. Example 90-Day Roadmap

The table below is an illustrative schedule for a medium-sized product; it is not a universal timeline commitment or requirement.

| Timeframe | Focus | Activities | Deliverables |
| --- | --- | --- | --- |
| Weeks 1–2 | Scope and hotspots | Select systems, owners; check public exposure, broad permissions, and logs | Charter, owner map, urgent actions |
| Weeks 3–4 | Inventory and mapping | Collect assets, data categories, purposes, flows, and vendors | Inventory, DFD, processing register |
| Weeks 5–6 | Risk and design | DPIA screening, risk register, control objectives | Risk/control matrix, design decisions |
| Weeks 7–9 | Foundational controls | API authorization, event allowlists, log redaction, private storage | Code/config and automated tests |
| Weeks 10–11 | Lifecycle | DSR workflow, retention/deletion, and vendor reconciliation | Runbooks, deletion evidence |
| Weeks 12–13 | Verification and operations | Testing, reviewers, release decisions, dashboards, and handover | Evidence pack, KPI baseline, next roadmap |

If an urgent risk is discovered in any week, address it immediately under incident/response procedures; do not wait for the scheduled week in the table.

### Sample Action Plan

| Action ID | Control/Risk | Task | Owner | Dependency | Due date | Acceptance criteria | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ACT-01 | INV-01 | Confirm Account/Support inventory | Data Owner | System list | [Date] | Owners and fields confirmed | Planned |
| ACT-02 | R-01/CTRL-01 | Add tenant/object authorization | API Owner | Role matrix | [Date] | Negative tests pass | Planned |
| ACT-03 | R-02/CTRL-02 | Egress schema allowlist | Analytics Owner | Purpose map | [Date] | Out-of-schema events blocked | Planned |
| ACT-04 | R-03/CTRL-03 | Redact logs | Platform Owner | Log sink inventory | [Date] | Markers do not appear in sinks | Planned |
| ACT-05 | R-05/CTRL-05 | Deletion reconciliation | Data Owner | Data lineage | [Date] | DB/cache/index/vendor reconciled | Planned |

Dates and statuses must be replaced with project commitments. Never leave an action without an owner or measurable acceptance criteria.

## 17. Practical Case: Turning Inventory into Controls for a Learning Platform

**Context:** An online learning platform processes learner accounts, learning progress, support tickets, and analytics. The system uses Java/Spring Boot, PostgreSQL, Redis, queues, an email provider, and an analytics SDK. Some users are children.

### 17.1. Inventory Findings

- `contactEmail` resides in Account DB and the email provider;
- `messageBody` resides in Support DB but also enters APM via request logging;
- `courseProgress` is emitted to the event queue and warehouse;
- Redis cache retains profile data longer than the account lifecycle;
- The analytics SDK receives extra identifiers due to default configuration;
- The support vendor has permission to download all tickets instead of assigned tickets.

### 17.2. Risk Analysis

| Finding | Potential impact on individuals | Priority |
| --- | --- | --- |
| Ticket content enters APM | Observability staff/vendors access private content unnecessarily | High |
| Analytics events include identifiers and detailed progress | Linking learning history outside intended purposes | High |
| Cache not cleared alongside account | Data remains accessible after a deletion request | High |
| Support vendor has overly broad access | Unauthorized people can read ticket content | High |

### 17.3. Controls and Execution Order

1. **Contain logs:** stop logging request bodies, restrict APM access, check existing copies, and determine handling requirements.
2. **Event allowlist:** emit only required events and properties; evaluate identifiers/consent per purpose and applicable regulations.
3. **Cache lifecycle:** add TTLs, invalidation, and tested deletion reconciliation.
4. **Vendor access:** shift from bulk download rights to per-ticket/assignment authorization; review sub-processors and retention.
5. **Evidence:** run log marker tests, payload contract checks, cache purge, cross-tenant/assignment tests, and vendor reviews.
6. **Governance:** update inventory, DPIA if needed, policies, owners, runbooks, and KPIs.

### 17.4. Closure Criteria

Do not close an action just because code was merged. Verify controls on the deployed build and configuration, obtain test results, clearly document any portions unverifiable at vendors/backups, and assign someone accountable for residual risk. If data leaked previously, technical remediation does not replace incident evaluation and individual notification/assistance obligations.

### Self-Assessment Questions

1. Why is a system inventory list alone insufficient to write a deletion workflow?
2. If the data map misses a queue's dead-letter queue, what risks could be overlooked?
3. When is a control needed at the producer, and when is an additional check needed at egress?
4. Why does a "logs must not contain PII" policy need an owner, tests, and evidence?
5. If a vendor has not confirmed deletion, can the action be closed? What limitations must be recorded?
6. Can an untested high-risk control be considered complete because the code was merged?

## 18. Checklist: From Inventory to Controls

| Item | Acceptance criterion |
| --- | --- |
| Scope | Product, purposes, user groups, and out-of-scope parts defined |
| Owner | Data owner, system owner, privacy/security, and approvers identified |
| Inventory | Assets, data categories, subjects, purposes, locations, and versions recorded |
| Mapping | Sources/destinations/fields, transformations, trust boundaries, vendors, and copies mapped |
| Processing | Purposes, assessed bases, recipients, retention, and rights linked |
| Risk | Scenarios describing harm to individuals, priority, and owners documented |
| Control objective | Every priority risk has a measurable control outcome |
| Design | Enforcement points, dependencies, exceptions, and acceptance criteria defined |
| Implementation | Code/config/processes have versions, owners, and change records |
| Testing | Positive/negative tests, scope, fixtures, and builds recorded |
| Evidence | Metadata, artifacts, reviewers, secure access, and retention established |
| Release | Release decision, residual risks, and open conditions recorded |
| Operation | Runbooks, alerts, monitoring, and escalation in place |
| Lifecycle | Retention, DSRs, deletion, vendors, and backups covered |
| Improvement | KPIs, review triggers, RCA/CAPA, and next-cycle roadmap established |

## 19. Key Takeaways

- **Inventory is the starting point, not the finish line.** Connect assets with data, purposes, individuals involved, flows, recipients, and retention.
- **Data mapping uncovers copies and blind spots.** Do not overlook logs, queues, caches, exports, backups, feature stores, and vendors.
- **Risks must describe impact on individuals.** Only from there can appropriate control objectives and priorities be set.
- **Technical controls must have enforcement points and test criteria.** Policies must turn into code, configurations, processes, owners, and evidence.
- **Roadmaps must carry dependencies and decisions.** A control without tests or evidence should not be declared complete.
- **Sustain through monitoring and change triggers.** Whenever data, purposes, systems, vendors, or regulations change, inventory and controls must be re-reviewed.
