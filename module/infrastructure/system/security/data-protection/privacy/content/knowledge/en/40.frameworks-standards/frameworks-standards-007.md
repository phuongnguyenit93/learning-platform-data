# Linking Frameworks to Technical Controls

## 1. From Privacy Commitments to System Behavior

An organization proclaims adherence to data minimization, purpose limitation, security, and time-bounded retention. Yet its APIs still return complete user profiles, logs record raw requests, backups lack clear expiry, and service accounts hold read access across every tenant. In that state, the organization has policies on paper while systems fail to uphold its commitments.

**Linking frameworks to technical controls** is the process of translating framework goals, principles, and requirements into concrete governance measures, processes, and technical configurations; then binding each measure to an accountable owner, evidence, and verification method.

Examples:

- Data minimization becomes response DTOs containing only necessary fields.
- Least privilege becomes IAM permissions scoped by service, tenant, action, and resource.
- Retention limitation becomes TTLs, lifecycle policies, and deletion workflows with evidence.
- Transparency becomes data inventories, purpose-accurate notices, and mechanisms executing user choices.
- Accountability becomes control owners, recorded decisions, test results, and audit trails.

In the SECURITY_DATA_PROTECTION_PRIVACY module, this topic connects frameworks and standards to the entire personal data lifecycle: purpose specification, collection minimization, transparent notice, Privacy by Design, sharing governance, retention, data deletion, subject rights, and privacy impact assessments.

**A control has value only when it addresses an identified requirement or risk, is deployed across the right scope, and can be proven to work.** Writing a standard's name into documentation does not create evidence that systems satisfy that standard.

### Learning Objectives

After this lesson, learners can:

1. Distinguish framework, standard, requirement, control, implementation, and evidence.
2. Build mappings from principles/regulations to risks, controls, and technical components.
3. Translate privacy objectives into testable requirements for APIs, databases, cloud, mobile, logging, and pipelines.
4. Identify control owners, shared responsibility, applicability scope, and exceptions.
5. Design evidence so audits can trace backward from requirements to configurations and verification results.
6. Manage gaps, residual risks, and control changes throughout the system lifecycle.

## 2. Distinguishing Framework, Standard, Requirement, and Control

These concepts relate to one another yet are not interchangeable.

| Concept | Question | Example |
| --- | --- | --- |
| Framework | How should the organization govern and structure activities? | Privacy risk governance framework |
| Standard | Which requirements/criteria are defined for assessment? | Information security management system standard |
| Principle | What foundational principle must be respected? | Data minimization, purpose limitation |
| Requirement | What specific condition must the organization satisfy? | Only authorized individuals may access records |
| Control | What measure prevents, detects, or remediates risk? | Owner- and tenant-scoped authorization |
| Implementation | Which system/process implements the control? | Policies at API and database layers |
| Evidence | What proof shows the control exists and works? | Policy configs, test reports, audit logs |
| Assessment | How is the control verified and how are gaps found? | Cross-tenant access testing |
| Assurance | How is justified confidence established? | Independent evaluation within defined scope |

For example, “protect personal data” is a broad goal. “Process delivery addresses solely to fulfill assigned orders” is a purpose and scope requirement. “API checks server-side assignment relationship before returning the address” is a control. “Test suite confirming Courier A cannot access Courier B's orders” is verification evidence.

One requirement may demand multiple controls. Limiting access may require authentication, authorization, tenant isolation, field restrictions, encryption, auditing, privilege revocation, and regression testing. Conversely, one control can support multiple frameworks. When mapping, state the supporting relationship clearly; do not duplicate configurations merely because a control appears in multiple documents.

## 3. Common Frameworks and Standards

Organizations can combine multiple frameworks depending on sector, scale, and obligations. They differ in aims and structures.

| Framework/Standard | Overview Scope | Use in Designing Privacy Controls |
| --- | --- | --- |
| ISO/IEC 27001 | Information Security Management System (ISMS) | Govern risks, roles, policies, operations, and improvement |
| ISO/IEC 27002 | Guidance on information security controls | Reference measures for access, assets, operations, vendors, and logging |
| ISO/IEC 27701 | Privacy Information Management System (PIMS) | Organize accountability and personal data controls per applicable scope |
| ISO/IEC 29100 | Privacy framework and principles | Translate privacy principles into design requirements |
| ISO/IEC 29134 | Guidelines for privacy impact assessment | Support PIA execution methodology |
| NIST Privacy Framework | Privacy risk governance framework | Identify and manage risks arising from data processing |
| NIST Cybersecurity Framework (CSF) | Cybersecurity risk governance framework | Connect govern, identify, protect, detect, respond, and recover |
| NIST SP 800-53 | Catalog of security and privacy controls | Select, tailor, and assess controls by system context |
| Data protection laws | Legal obligations applicable to specific activities | Determine purposes, rights, notices, transfers, and retention |

This table is high-level guidance and does not replace reading official editions and applicability scope. When building compliance records, specify exact **version, scope, source, and assessment date**.

### Do Not Confuse Frameworks with Law

A framework may be a voluntary tool, contractual requirement, certification standard, or governance methodology. Legal obligations stem from enforceable statutes and regulated activities. An organization applying a framework well does not automatically satisfy every law in every country.

ISO certificates or assessment reports do not replace determining lawful bases, notices, subject rights, data transfer conditions, or other legal obligations. Conversely, meeting one statutory requirement does not automatically prove a governance system is complete under a given standard.

## 4. Traceability Chain from Objectives to Evidence

An effective practice is maintaining a traceability chain:

~~~mermaid
flowchart TD
    A[Framework / standard / applicable law] --> B[Principles and requirements]
    B --> C[Processing activities and risk scenarios]
    C --> D[Control objective]
    D --> E[Specific control]
    E --> F[Technical components and implementing processes]
    F --> G[Configuration and operational evidence]
    G --> H[Testing / assessment]
    H --> I[Results, gaps, and residual risk]
    I --> J[Owner, remediation, and review]
    J --> E
~~~

This chain helps assessors answer: Why does the control exist? Which requirement or risk does it address? Which component enforces it? Who is accountable? What evidence reflects current state? Which test proves the control works? If a test fails, who fixes it? When systems or purposes change, which mappings must be reviewed?

### Traceability Example for One Requirement

| Link | Example Content |
| --- | --- |
| Principle | Data minimization |
| Requirement | Disclose only fields necessary for delivery fulfillment |
| Risk scenario | Courier views extra email, financial data, or unrelated customer history |
| Control objective | Restrict data returned to couriers strictly to assigned active orders |
| Control | Assignment check + tenant check + DTO allowlist |
| Implementation | API checks courier/tenant/order; response serializer returns only needed fields |
| Evidence | Policy configs, API schemas, test outputs, and audit metadata |
| Test | Courier A reads assigned order; accessing Order B is denied; response contains no out-of-allowlist fields |
| Owner | API service owner |
| Review trigger | Changing assignment model, adding fields, changing endpoints or SDKs |

A control may pass on the primary API yet fail in exports, GraphQL, caches, or reports. Implementation scope must span the entire actual surface capable of returning data.

## 5. Starting with Principles and Data Processing Requirements

Before picking technologies, describe the processing activity with these questions:

1. What is the specific purpose?
2. Which subject groups are affected?
3. Which data types and fields are collected or generated?
4. Through which systems, teams, partners, and locations does data travel?
5. Who decides purposes and who processes on behalf?
6. What notices and choices/rights do users have?
7. How long is data kept and how is it deleted?
8. What risks can impact individuals?
9. Which legal, contractual, and framework requirements apply?
10. Which controls are needed, and what evidence can prove them?

### Do Not Start from a Technology Checklist

A list saying “AES-256, TLS, MFA, SIEM” without stating what data, who accesses it, and for what purpose is rarely enough to evaluate privacy. Technology is how a control is implemented; it must flow from requirements and risks.

For instance, the goal “do not share addresses with analytics” may require stripping address fields from schemas, blocking requests at client and backend, allowlisting events, checking payloads reaching vendors, checking logs/traces and queues, and re-testing periodically when SDKs upgrade. Merely encrypting payloads fails the goal if the vendor can still decrypt the address.

## 6. Mapping Privacy Principles to Technical Controls

The table below is a starting point; specific controls must be tailored to data types, systems, risks, and applicable laws.

| Principle/Objective | Control Objective | Technical or Procedural Control | Evidence |
| --- | --- | --- | --- |
| Purpose limitation | Process only for approved purposes | Purpose registry, API scopes, event destination checks | Approved purposes, schemas, network tests |
| Data minimization | Collect and return only needed fields | DTO allowlists, schema validation, aggregation | API contracts, response diffs, payload tests |
| Transparency | Individuals receive clear, appropriate info | Privacy notice versioning, consent/preference state where applicable | Notice copies, version history, tests |
| Lawfulness | Appropriate processing basis exists | Processing activity register, approval gates, legal review | Processing records and decisions |
| Accuracy | Data is accurate and appropriately updated | Validation, source of truth, correction workflows | Update tests, edit audits |
| Storage limitation | Retain data per period/criteria | TTL, lifecycle policies, deletion jobs | Retention configs, deletion tests |
| Confidentiality | Only authorized parties can read | IAM, RBAC/ABAC, tenant isolation, encryption | Policies, IAM reviews, access tests |
| Integrity | Prevent unauthorized or erroneous alteration | Write authorization, transaction controls, integrity checks | Update tests, audit logs |
| Availability/resilience | Needed data can be recovered | Backup/restore, DR, access recovery | Restore tests, recovery records |
| Data subject rights | Handle requests per applicable rights | Request workflows, lineage maps, delete propagation | Case logs, completion evidence |
| Sharing governance | Recipients receive only right data and purpose | Vendor allowlists, API scopes, DPAs, subprocessor reviews | Contracts, vendor inventories, payload tests |
| Accountability | Decisions and controls are traceable | Control owners, risk registers, evidence collection | RACI, control registers, audit reports |

### One Objective May Require Multiple Layers

For data minimization, examine client, API, database, event streams, logs, exports, and vendors. A failure in one layer should not expose all data externally. Defense in depth reduces impact while avoiding unnecessary copies or processing points.

## 7. Translating Goals into Measurable Control Objectives

Good control objectives state **the outcome to achieve**, independent enough from a specific product/vendor to remain assessable when architecture evolves.

Weak descriptions:
- “Use secure APIs.”
- “Encrypt data.”
- “Have authorization.”
- “Comply with privacy.”

Better descriptions:
- “Every order-read request must verify identity, tenant, and server-side ownership/assignment before returning data.”
- “Analytics APIs emit only approved event schemas and never pass direct identifiers or out-of-purpose fields.”
- “Data past its retention period is no longer accessible through operational systems; backups are managed per policy and do not resurrect deleted data.”
- “Verified deletion requests trace across in-scope stores, indices, providers, and copies.”

### Supporting Assessment Metrics

Track percentage of endpoints with owner/tenant/field tests, count of ownerless privileged accounts, percentage of datasets with retention rules, percentage of deletion requests with evidence, number of vendors with current subprocessor inventories, or time to remediate control failures.

Metrics must evaluate effectiveness rather than incentivize raw counts. “100% tests passing” means nothing if tests omit data paths or use flawed expected results.

## 8. Mapping to API and Microservices Architecture

APIs are critical boundaries among processing purposes, access rights, and disclosed data volume.

### Example Requirement and Implementation

Requirement: couriers may view only information needed for actively assigned orders.

Control:
1. Authenticate courier identity.
2. Derive tenant and user ID from verified identity.
3. Look up active assignment server-side.
4. Verify order belongs to the right tenant.
5. Verify delivery action is permitted.
6. Return allowlisted DTO.
7. Audit minimal metadata for sensitive field access.

~~~text
read_delivery_contact(identity, order_id):
    assert identity.is_authenticated
    assignment = assignment_store.active_for(
        courier_id=identity.user_id,
        order_id=order_id
    )
    assert assignment.exists
    order = order_store.load(
        order_id=order_id,
        tenant_id=identity.tenant_id
    )
    assert policy.allows(
        subject=identity,
        action="delivery.read_contact",
        resource=order,
        context=assignment
    )
    response = DeliveryContactDTO(
        recipient_name=order.recipient_name,
        address=order.delivery_address,
        contact_hint=order.contact_hint
    )
    audit_minimal(identity, order_id, "delivery.read_contact")
    return response
~~~

This is pseudocode. Actual conditions and fields must be approved by product/data owners; never treat client-supplied IDs or roles in request bodies as proof of authorization.

### Across Multiple Microservices

| Component | Control Objective | Control Example |
| --- | --- | --- |
| API Gateway | Authenticate and enforce ingress policies | Token validation, route scopes, rate limits |
| Order service | No cross-owner/tenant access | Object-level authorization |
| Customer service | No returning fields beyond purpose | Field-level DTOs |
| Analytics service | No receiving unnecessary raw records | Event allowlists, aggregated data |
| Message broker | Only valid consumers receive events | Topic ACLs, service identities |
| Search service | Results honor source permissions | Tenant-aware queries, document ACLs |
| Export service | Create files strictly within approved scope | Job authorization, expiry, audits |
| Cache | Never serve stale responses to wrong users | Scoped cache keys, TTL, invalidation |

Do not map a requirement solely to the gateway if data has direct internal service paths, queues, caches, or exports. Draw the data flow and identify real enforcement points.

## 9. Mapping to IAM, Databases, and Cloud Storage

### IAM and Service Accounts

Least privilege translates into:
- Dedicated service accounts per workload/purpose.
- Permission scopes restricted to needed buckets, tables, topics, or APIs.
- Temporary/JIT access for sensitive operations.
- MFA and approvals for privileged users where appropriate.
- Revoking access when personnel, vendors, or workloads conclude.
- Periodic access reviews and alerts on long-lived ownerless privileges.

Evidence includes policy exports, principal/role lists, access review results, provisioning/revocation logs, and negative authorization tests.

### Databases

Controls may include:
- Application accounts never using owner/superuser privileges.
- Row-level security or equivalent mechanisms isolating tenants.
- Views/projections containing only needed fields.
- Segregated schemas/roles for sensitive data access.
- Migrations not silently opening new permissions.
- Testing RLS under actual roles and connection pooling contexts.

Evidence includes schema/policy versions, DB grants, cross-tenant tests, query reviews, and session pooling checks.

### Object Storage

Controls may include private buckets by default, blocking public access, time-limited and object-scoped signed URLs, never relying on guessable paths for authorization, lifecycle/retention rules, and checking access logs/replication/backups.

Evidence includes bucket policies, access configurations, signed URL tests, lifecycle rules, and restore/delete tests.

## 10. Mapping Retention and Deletion Requirements

“Having a retention policy” is insufficient if systems fail to enforce time limits.

| Requirement | Technical Control | Evidence |
| --- | --- | --- |
| Define retention by purpose | Data retention registry | Owner, purpose, duration/criteria |
| Auto-clean expired data | TTL, lifecycle jobs, scheduled deletion | Configs and job results |
| Block access after expiry | Expiry-checking access policies | Negative tests, audits |
| Delete across secondary systems | Deletion orchestration, propagation map | Case IDs, downstream acknowledgments |
| Manage backups | Backup retention, access controls, restore rules | Backup policies and restore tests |
| Prevent old data resurrection | Tombstones, deletion ledgers, or resync guards | Restore and sync tests |
| Retain valid exceptions | Scoped, owned legal holds | Hold records, review dates, access audits |

### Sample Deletion Workflow

~~~mermaid
sequenceDiagram
    actor P as Data Subject
    participant R as Rights Request Service
    participant M as Data Map / Lineage
    participant D as Primary DB
    participant S as Search / Cache / Export
    participant V as Vendor
    participant E as Evidence Store
    P->>R: Deletion request
    R->>R: Verify and determine obligations/scope
    R->>M: Locate related systems and recipients
    M-->>R: Data locations and dependencies
    R->>D: Delete/restrict per decision
    R->>S: Propagate to index/cache/export
    R->>V: Send contractual request
    V-->>R: Status and evidence
    R->>E: Log decision, exceptions, and results
    R-->>P: Respond within applicable scope
~~~

This diagram illustrates logical flow. Immutable backups or copies governed independently by recipients may carry separate exceptions/timelines under law and contracts. Never log “fully deleted” if only the primary DB record was removed.

## 11. Mapping Purpose, Transparency, and Subject Choices

Purpose is part of data architecture, not just text on a privacy notice page.

An app may have three purposes: core service delivery, usage analytics, and marketing/advertising. Do not lump all events into one pipeline with a single generic consent flag. Identify distinct purposes and appropriate processing bases for each activity, along with statutory activation conditions.

| Component | Control Objective | Evidence |
| --- | --- | --- |
| Privacy notice | Accurately describes data, purposes, and recipients | Notice copies, reviews, effective dates |
| Preference/consent service | Stores choices by purpose and timestamp | Schemas, audits, choice-change tests |
| Client SDK | Fires tracking only when permitted | Network tests before/after choice |
| Backend event gateway | Checks purpose and allowlists | Policy configs, rejected-event logs |
| Vendor integration | Blocks sending to out-of-scope recipients | Vendor registry, DPAs, payload tests |
| Rights workflow | Enables exercising applicable rights | Test cases, case logs, downstream confirmations |

When users change choices, systems may need to update the preference source of truth, halt new client/backend events, cancel unsent jobs/queues where appropriate, sync choices to vendors, and handle previously collected data per bases/obligations. Toggling a UI switch while SDKs continue emitting data fails the control objective. Tests must observe network traffic and receiving endpoints, not just button states.

## 12. Mapping Logging, Monitoring, and Auditing

Logging aids anomaly detection and incident investigation, yet logs can create new personal data copies.

### Control Objectives

- Record sufficient metadata to trace critical actions.
- Do not log tokens, passwords, secret contents, or unnecessary PII.
- Restrict who can view, search, export, and alter logs.
- Enforce purposeful, time-bounded retention.
- Detect anomalous access behavior.
- Preserve integrity and proper time synchronization.

| Risk | Control | Evidence/Test |
| --- | --- | --- |
| Request bodies containing PII enter logs | Redaction/allowlists at logger or gateway | Synthetic marker tests across all sinks |
| Unauthorized staff read customer logs | RBAC/ABAC, field masking, JIT | Role negative tests |
| Logs altered/deleted to hide activity | Append-only storage or integrity controls | Audit configs and integrity tests |
| Logs kept too long | TTL/lifecycle | Retention configs and expiry tests |
| Traces sent to unapproved vendors | Export allowlists and vendor policies | Network/config reviews |
| Audit logs build overly broad staff profiles | Field minimization, access limits, retention | Purpose reviews and access audits |

Log controls must inspect APM, crash reporting, mobile analytics, message brokers, support tooling, and exports—not merely application log files.

## 13. Mapping Vendors and Data Sharing

Frameworks may require third-party or supply-chain governance. To operationalize technically:
1. Vendors must have a registry entry and owner.
2. Each integration specifies purpose, data, roles, processing locations, and recipients.
3. API keys/service accounts hold minimal scopes.
4. Schemas/payloads contain only approved fields.
5. Subprocessors and their changes are tracked.
6. Retention, deletion, and incident workflows are verifiable.
7. Upon offboarding, disable flows and revoke access.

~~~mermaid
flowchart TD
    A[Data owner approves purpose] --> B[Vendor registry and DPA]
    B --> C[Integration allowlist]
    C --> D[Field filtering and authorization]
    D --> E[Vendor endpoint]
    E --> F[Vendor/subprocessor controls]
    F --> G[Monitoring and evidence]
    G --> H[Review, revoke, or offboard]
    H --> I[Revoke credentials and verify deletion]
~~~

Evidence is not just a signed DPA. Collect real payload tests, endpoint inventories, token scopes, sharing logs, and deletion/revocation confirmations where appropriate.

## 14. Mapping PIA/DPIA and Risk Management

PIAs/DPIAs examine impacts on individual rights and interests. The control register should link directly to the processing activity's risk register.

| Assessment Area | Question | Control/Evidence |
| --- | --- | --- |
| Purpose | Is the purpose clear and necessary? | Purpose registry, approvals |
| Minimization | Is collection/disclosure excessive? | Data inventory, schemas, payload tests |
| Recipients | Who receives and uses the data? | Data flows, vendor register, contracts |
| Access | Who can read/edit/export? | IAM, authorization tests |
| Retention | How long and why? | Retention schedule, TTL, deletion evidence |
| Subject rights | Can rights be exercised? | Request workflows, propagation tests |
| Human risks | Is there tracking, inference, or harm? | Risk scenarios, safeguards, impact evaluation |
| Residual risk | What remains after controls? | Residual risk, approver, conditions |

A DPIA may determine an employee location system should collect location only during work shifts. Resulting controls might include shift state, permission gates, stopping location capture at shift end, checking data stops transmitting, and post-task retention.

PIA/DPIA and control mapping do not replace each other:
- DPIA identifies impacts/risks and decisions.
- Control mapping turns decisions into actionable controls.
- Assessments/tests prove controls work.
- Monitoring detects when controls cease fitting.

## 15. Designing a Quality Mapping Matrix

A useful matrix holds enough detail for other teams to implement, test, and audit.

| Field | Description |
| --- | --- |
| Framework/source | Name, version, article/control group, or principle |
| Requirement ID | Unique organization-managed identifier |
| Requirement statement | Accurately interpreted requirement text |
| Processing activity | Processing activity, data categories, and purpose |
| Risk ID | Risk scenario for individuals or organization |
| Control objective | Desired control outcome |
| Control ID/name | Internal control identifier and name |
| Implementation locations | API, database, SDK, cloud, process, or vendor |
| Control owner | Accountable individual/group |
| Evidence | Configs, logs, contracts, tests, approvals |
| Test method | How design and operating effectiveness are tested |
| Frequency/trigger | Review cadence or event triggers |
| Status | Planned, implemented, verified, ineffective, not applicable |
| Gap/risk | Remaining issues and impact level |
| Remediation | Action, owner, and due date |
| Approval | Authorized decision-maker for residual risk |

### Condensed Mapping Template

| Requirement | Risk | Control | Implementation | Test/Evidence | Owner |
| --- | --- | --- | --- | --- | --- |
| Only assigned couriers read order address | Cross-order reads exposing customer location | Assignment + tenant + field allowlist check | Delivery API and Order DB | Courier A/B tests, response schema diff | Delivery API owner |
| Do not send emails to analytics | Vendor receives unneeded identifiers | Event schema allowlist + PII filter | Mobile SDK + gateway | Network capture with marker email | Analytics platform owner |
| Delete per approved retention | Stale data stays accessible | TTL + deletion propagation | DB, search, object store, vendor | Expiry tests, delete request traces | Data lifecycle owner |
| Train AI only on reviewed datasets | Unvetted sources enter training | Rights gate and dataset manifest | ML platform | Training gate negative tests | ML data owner |

Matrices should support many-to-many links: one requirement can have multiple controls, and one control can support multiple requirements. Avoid copying standard text verbatim across rows without stating how it applies to systems.

## 16. Tailoring: Selecting Controls by Risk and Scope

Not every catalog control needs uniform application across every system. Selection depends on:
- Data types and sensitivity.
- Subject groups and potential impacts.
- Purpose, scale, and processing duration.
- Architecture and trust boundaries.
- Legal, contractual, and sector obligations.
- Residual risk tolerance and implementation feasibility.

### Control Statuses

| Status | Meaning |
| --- | --- |
| Planned | Decided upon but not yet implemented |
| Implemented | Deployed as described |
| Verified | Passing inspection evidence within stated scope and timeframe |
| Partially effective | Only partially satisfied or gaps/exceptions remain |
| Ineffective | Control fails to meet objective |
| Not applicable | Does not apply, with rationale and approver |
| Compensating control | Alternative measure achieving equivalent objective, with analysis |

Do not mark verified simply because a config file exists. Configs may be unapplied, overridden, inactive in production, or bypassable via secondary paths. Appropriate testing/assessment is required.

### Not Applicable Does Not Erase a Gap

A non-applicable control requires architectural/scoping rationale, evidence, an approver, and a re-assessment trigger if architecture changes. If a control reflects a mandatory legal obligation, it cannot be dismissed simply by marking N/A in an internal matrix.

## 17. Shared Responsibility: Who Executes Which Part?

In cloud, SaaS, and multi-team systems, one control may split responsibility between vendor and organization.

| Control | Cloud Provider | Using Organization |
| --- | --- | --- |
| Data center protection | Operates physical layer per service scope | Selects appropriate services and reviews evidence |
| Workload IAM | Provides IAM mechanisms | Grants roles, scopes, and reviews permissions |
| Storage encryption | Provides encryption options | Enables/configures, manages keys, and verifies |
| App data authorization | Provides platform | Designs owner/tenant/field authorization |
| Retention and deletion | Provides service lifecycle capabilities | Configures, sets durations, and tests |
| Logging/auditing | Supplies log sources | Enables sources, routes, restricts access and retention |
| Incident response | Investigates vendor-side service components | Investigates workload, notifies, and coordinates per obligations |

Do not write “cloud provider handles security” as a completed line item. Every service carries a specific shared responsibility boundary, and customer configurations often determine whether data becomes public or overly accessible.

### RACI Matrix

A mapping can assign:
- **Responsible:** party executing the control.
- **Accountable:** single owner ultimately answerable for outcome.
- **Consulted:** groups consulted, e.g., Privacy, Legal, Security.
- **Informed:** parties kept updated.

Avoid assigning vague multiple Accountable owners to one control or leaving nobody accountable.

## 18. Evidence: Designing Evidence from the Start

Audits become painful when teams start hunting for evidence on assessment day. Define evidence sources, owners, formats, collection timing, and protection alongside control design.

| Evidence Type | Examples | What to Inspect |
| --- | --- | --- |
| Policy/design | Policies, diagrams, threat models, data flows | Is version current and does it reflect reality? |
| Configuration | IAM policies, bucket rules, TTL, API schemas | Is it enabled in the right environment? |
| Operation records | Access reviews, deletion jobs, incident logs | Are they complete, timely, and owned? |
| Test results | Unit/integration/security/privacy tests | Are tests independent, properly fixtured, and covering failures? |
| Contracts | DPAs, subprocessor lists, retention terms | Does scope match exact services/data/versions? |
| Approvals | DPIAs, exceptions, risk acceptances | Are authority, rationale, and expiry present? |
| Monitoring | Alerts, metrics, dashboards, issue tracking | Are control failures actually remediated? |
| Independent assurance | Assessment/certification reports | What are scope, assessment period, and exceptions? |

### Metadata for an Evidence Item

Each evidence item can carry Evidence ID, Control ID, system/environment and version, collector and timestamp, collection source/method, hash where appropriate, data classification and access permissions, retention, and evidence limitations.

Audit evidence may contain PII, IPs, user IDs, or sensitive configs. Restrict viewers and avoid placing live customer payloads into broad evidence repositories.

### Example: Proving No Email Leaks via Analytics

1. Requirement: analytics never receives direct emails.
2. Control: event schema allowlist and redaction.
3. Implementation: mobile event builder and backend event gateway.
4. Test: inject synthetic marker emails and trigger events along every emission path.
5. Evidence: sanitized network captures, test reports, schema diffs, and configs.
6. Monitoring: alerts when schemas contain out-of-allowlist fields or payload violations.
7. Owner: Analytics platform team.

Screenshots of allowlist configs are insufficient if a third-party SDK auto-captures metadata or a backend job bypasses the gateway.

## 19. Testing Control Effectiveness

Assessment has two angles:

- **Design effectiveness:** is the control designed adequately to address the requirement/risk?
- **Operating effectiveness:** is the control actually operating as designed in practice?

| Test | Design Criterion | Operating Evidence |
| --- | --- | --- |
| User A reads User A's data | Allow only permitted fields | API responses and audits |
| User A reads User B's data | Deny | Negative test, zero side effects |
| Support role reads sensitive field | Deny or mask per policy | Schema/response tests |
| Expired permission | Deny within defined bounds | Expiry/revocation tests |
| Download another tenant's file | Deny | Storage/signature tests |
| Access via cache | No cross-scope data leakage | Cache isolation tests |

### Decouple Expected Results from Implementation

Tests should not call the very policy engine under test to compute expected results. If the policy is wrong, tests will repeat the same bug and still pass. Expected results should originate from approved requirements, independent policy specs, or test cases reviewed by control owners.

### Continuous Control Monitoring

For fast-changing controls, automate checks for IAM drift/public permissions, new dataset schemas or out-of-allowlist sensitive fields, jobs reading unapproved datasets, missing/altered TTLs, over-scoped service accounts, overdue privilege reviews, vendor/subprocessor changes, and deletion queue backlogs.

Monitoring does not replace periodic assessments; alerts matter only when owners and remediation workflows act on them.

## 20. Managing Gaps, Exceptions, and Residual Risk

A gap is the discrepancy between a requirement/control objective and actual state. Describe gaps in terms of risk and impact, not simply “not done”.

| ID | Requirement | Status | Risk | Action | Owner |
| --- | --- | --- | --- | --- | --- |
| G-01 | Responses return only needed fields | Legacy API still returns email | Recipients may use out-of-scope data | DTO allowlist and regression tests | API owner |
| G-02 | Time-bounded retention | Export bucket lacks lifecycle | Exports persist too long | Configure TTL and test | Data platform |
| G-03 | Least-scoped vendor permissions | Token reads all tenants | Bulk exposure risk | Rotate key, narrow scope, audit | Vendor owner |
| G-04 | Deletion propagates to indices | Search index lacks record lineage | Deleted data remains searchable | Build deletion propagation | Search owner |

### Prioritization

Assess data sensitivity and volume, exploitability, impact on individual rights/interests, detectability and revocability, legal/contractual obligations, and exposure duration/scope.

### Exceptions and Risk Acceptance

If an exception is needed, document which control is excepted, why compliance is not currently possible, affected data/individuals, compensating controls, authorized approver, expiration date/trigger, and closure conditions.

**Internal exceptions cannot legalize activities violating mandatory laws.** Where law permits no exception, change design/operations or do not deploy.

Residual risk may be rated lower only after corresponding safeguards are deployed and verified with appropriate evidence. An item sitting in a backlog does not lower current risk.

## 21. Managing Mappings Across Architecture and System Lifecycle Changes

Mappings are not write-once documents. Changing data fields, purposes, vendors, models, APIs, or storage can introduce control gaps.

### Review Triggers

- Adding data categories or sensitive fields.
- Changing purposes or processing bases.
- Adding SDKs, vendors, subprocessors, APIs, or cloud regions.
- Changing databases, event buses, search engines, or caches.
- Adding export, AI, profiling, or automated decision features.
- Altering retention, backup, deletion, or data subject rights workflows.
- Incidents, complaints, failed tests, or audit findings.
- Updates to framework/standard editions or applicable laws.
- Microservices refactoring or system migrations.

### Version Control

Version-control requirement/control catalogs, policies and configs, data flows and inventories, dataset/API/event schemas, test suites and expected results, evidence/audit outcomes, risk registers/exceptions, and privacy notices and choices where applicable.

When mappings change, identify which controls are impacted and which evidence is stale. For instance, adding an email field to a DTO can invalidate response schema tests, DPIA assumptions, vendor payload reviews, and privacy notice mappings.

## 22. Case Study: Linking Frameworks to Controls for a Delivery App

### Context

An app serves customers, couriers, support teams, and an analytics provider. Data includes names, addresses, contacts, order status, courier location, and usage events.

The organization wants to prove systems enforce: using data solely for specified purposes; minimizing fields and authorized viewers; preventing cross-customer/tenant reads; retaining data per limits; fulfilling deletion requests; sharing with vendors strictly within approved scope.

### Condensed Mapping Table

| Goal | Risk | Control | Component | Test |
| --- | --- | --- | --- | --- |
| Couriers view only active deliveries | Exposing others' addresses | Assignment + tenant authorization | Delivery API | Swap order ID and courier identity |
| Analytics receives no contact info | Vendor gets unneeded PII | Event allowlist | Mobile SDK + gateway | Network payload test |
| Location captured only during shifts | Off-shift tracking | Purpose/shift state gate | Mobile location service | End shift, inspect network/storage |
| Expired data is deleted | Excess persistence | TTL + deletion propagation | DB/search/storage | Expiry and delete tests |
| Support views only assigned tickets | Overly broad access | Ticket relationship policy | Support service | Assigned/unassigned ticket tests |
| Vendors receive only approved data | Secondary sharing | DPA + token scope + field filter | Integration service | Credential and payload tests |

### Implementation Workflow

1. Identify processing activities and data maps.
2. Attach principles/framework requirements to each activity.
3. Document risk scenarios per data path.
4. Select control objectives and owners.
5. Translate into API policies, schemas, IAM, TTL, logging, and vendor terms.
6. Build positive/negative tests with synthetic fixtures.
7. Store evidence under access controls.
8. Assess gaps and residual risk; approve only when criteria are met.
9. Monitor changes and re-assess upon triggers.

One control can be backed by multiple layers; avoid collapsing everything under a generic “privacy compliant” label. Assessors must trace each outcome back to requirements and evidence.

## 23. Anti-Patterns When Mapping Frameworks

| Anti-Pattern | Why Ineffective | How to Improve |
| --- | --- | --- |
| Copying entire control catalogs into checklists | Detached from real activities/risks | Tailor by scope, purpose, and system |
| Checking one control for every requirement | Fails to prove the control fits each objective | Record rationale and support scope |
| Policies only, no configs/tests | Does not prove production operation | Collect operational evidence |
| Skipping reviews due to certifications | Certification scope may miss services/flows | Check scope and customer responsibilities |
| Attaching controls only at the gateway | Misses DBs, queues, exports, and storage | Map end-to-end across data flows |
| Marking verified from one screenshot | Screenshots go stale or show wrong env | Version, timestamp, tests, and owners |
| Passing based only on happy paths | Ignores deny, expiry, and role changes | Negative, boundary, regression tests |
| Rating risk low because no incident occurred | Absence of incidents is not absence of risk | Weigh likelihood and consequences |
| Unjustified N/A entries | Hides gaps | Document rationale, scope, approver, and triggers |
| Uncontrolled PII inside evidence | Audits create new sensitive data stores | Minimize, mask, restrict, and set retention |
| Separate duplicate controls per framework | Adds burden and contradictions | Use shared control catalog with cross-references |
| Not updating when vendors/schemas change | Mapping diverges from reality | Change triggers and versioned mappings |

## 24. Checklist for Building a Framework-to-Control Matrix

### Scope and Requirements

- [ ] Identified framework/standard/law, edition, and applicability scope.
- [ ] Identified processing activities, purposes, data types, and subjects.
- [ ] Interpreted requirements accurately rather than guessing from control titles.
- [ ] Linked requirements to specific risks to individuals.
- [ ] Defined applicability levels and tailoring/N/A rationales.

### Control Design

- [ ] Clear, assessable control objectives exist.
- [ ] Controls have owners/accountability and implementation locations.
- [ ] Preventive, detective, or corrective controls identified where appropriate.
- [ ] Mappings cover APIs, databases, storage, queues, logs, vendors, backups, and exports if relevant.
- [ ] Shared responsibility and subprocessors examined.
- [ ] Linked to subject rights, retention, and deletion workflows.

### Evidence and Testing

- [ ] Evidence sources, owners, versions, timestamps, and access controls defined.
- [ ] Tests cover both design effectiveness and operating effectiveness.
- [ ] Tests include allow/deny, boundary, expiry, revocation, and change cases.
- [ ] Expected results are independent of implementation.
- [ ] Evidence is minimized and stored under appropriate retention.
- [ ] Monitoring has thresholds, owners, and alert handling workflows.

### Governance and Improvement

- [ ] Gap/risk register includes actions, owners, and deadlines.
- [ ] Residual risk changes only after safeguards are verified.
- [ ] Exceptions have authority, scope, and expiry dates.
- [ ] Review triggers exist when data flows, purposes, vendors, APIs, or frameworks change.
- [ ] Mappings are version-controlled and traceable to controls/evidence.
- [ ] Certificates or self-assessments are not substituted for real system evidence.

### Self-Assessment Questions

1. How do framework, standard, requirement, control, and evidence differ?
2. Why does an ISO certificate not automatically prove all personal data processing is appropriate?
3. When applying data minimization to an API, what must be tested beyond UI rendering?
4. Why can mapping privacy principles only to an API gateway miss risks across microservices?
5. What distinguishes controls in planned, implemented, and verified states?
6. Can one control support multiple requirements? What must be recorded to avoid overclaiming?
7. Why does audit evidence itself require minimization, access control, and retention?
8. When adding a vendor or new event schema field, which mappings and evidence need review?
9. When is N/A valid, and why can N/A not eliminate a legal obligation?
10. Does a gap with an open remediation ticket that has not yet been deployed lower residual risk?

## 25. Conclusion

**Linking frameworks to technical controls** embeds requirements and principles into system design, configuration, operation, and testing. The traceability chain must run from applicable frameworks or obligations through requirements, processing activities, risk scenarios, control objectives, implementations, owners, evidence, and test results.

An effective approach starts with actual data and purposes, then selects fitting controls across APIs, IAM, databases, storage, logging, retention, deletion, vendors, and pipelines. Controls need clear scope, verification, accountable owners, and re-review as systems evolve. **Frameworks provide governance structure; technical controls enforce objectives; evidence and testing demonstrate whether they work.** Connecting these three elements with Privacy by Design, collection minimization, transparency, subject rights, and impact assessments turns privacy commitments into observable, auditable system behavior.
