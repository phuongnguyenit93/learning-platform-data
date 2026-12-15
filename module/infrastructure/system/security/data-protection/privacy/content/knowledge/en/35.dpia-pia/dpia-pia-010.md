# DPIA Dossier Template for Java Projects

## 1. What Questions Does a DPIA Answer in a Java Project?

A Java/Spring Boot development team wants to add a customer support feature. The service accepts name, contact email, inquiry content, and may forward tickets to an external vendor. Each component runs smoothly, yet that does not prove data processing is appropriate: which fields are genuinely needed, who can view them, where does data travel, how long is it kept, does the vendor process strictly within purpose, and what happens if ticket contents leak?

**DPIA (Data Protection Impact Assessment)** is the process of assessing the impact of personal data processing on individuals' rights and interests, identifying risks, selecting mitigation measures, and recording decisions. **PIA (Privacy Impact Assessment)** is a broader term used in many frameworks; naming, scope, and filing duties can differ by law or organization.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, the **DPIA and PIA** chapter ties directly to the entire personal data lifecycle: **purpose specification → collection minimization → transparent notice → sharing and access control → retention and deletion → fulfilling data subject rights → reviewing upon change**. DPIA supports Privacy by Design, helping teams embed data protection decisions into architecture and delivery plans.

This lesson provides a **practical dossier template for Java projects**, ready to copy and adapt, alongside an illustrative Spring Boot example. It is a technical/training template; it **does not automatically replace forms, review workflows, or filing duties under any specific law**. Legal and data protection leads must determine applicable forms, mandatory conditions, deadlines, and authority for the organization.

### Learning Outcomes

After this lesson, you will be able to:

- Identify when a Java project should be screened for a DPIA and how to document the rationale.
- Map data flows through Controller, Service, Database, queues, logs, caches, backups, and vendors.
- Complete a DPIA template with purposes, data, roles, retention, access rights, transfers, and individual rights.
- Assess risks to people, plan treatment, and record residual risk.
- Link DPIA conclusions to code changes, configs, tests, and acceptance evidence.
- Organize review, approval, and DPIA updates when systems change.

## 2. When Is Screening or a DPIA Needed?

Using Java or Spring Boot **does not by itself create a DPIA obligation**. What matters is the nature, scope, purpose, and risks of the data processing activity.

Indicators warranting screening include:

| Indicator | Question to Ask |
| --- | --- |
| Processing sensitive data or children's data | What are the consequences if exposed or misused? |
| Large-scale behavioral collection/monitoring | Can individuals be tracked or private info inferred? |
| Combining multiple data sources | Does linkage create new info or unexpected re-identification? |
| Profiling, scoring, or automated decisions | Can outputs significantly affect individuals, and do they have explanation/review mechanisms? |
| New technologies or unverified processing methods | What new data types or risks emerge? |
| Sharing with many entities, vendors, or cross-border transfers | Are processing roles, own purposes, usage limits, and deletability clear? |
| Long-term data storage or secondary uses | Does it exceed original duration and purpose? |
| Major changes to APIs, storage, or access permissions | Can a new user group view or export data? |

**Screening workflow:** describe processing activity → review legal and policy requirements → spot risk indicators → decide if formal DPIA, equivalent assessment, or justification why not yet needed is required → save decision with approver and review milestone.

Do not assume a project is low risk merely because current user volume is small. Extremely sensitive data or severe impacts on a small group may still need deep assessment. Conversely, not every app holding a contact email always needs the same heavyweight workflow.

## 3. Defining Assessment Boundaries and Accountable Owners

Before filling out the dossier, align on the **unit of assessment**: a feature, a processing flow, a product, or a change to an existing system. Setting boundaries too narrow easily misses downstream systems; setting them too broad makes concrete actions and owners hard to assign.

For a Java project, list:

- Java services and related APIs, with processing purposes at each service.
- Databases, search indexes, caches, object storage, event buses, and analytics systems.
- Web/mobile UIs, support tools, admin consoles, and exports.
- Vendors, external integrations, subprocessors, data recipients.
- Hosting locations, storage regions, data transfer points, and backups.
- Data the system **receives, generates, infers, alters, shares, and deletes**.

Sample responsibility assignment:

| Role | Tasks to Execute |
| --- | --- |
| Product Owner / Business Owner | Describe purpose, necessity, benefits, data scope, use cases |
| Tech Lead / Java Architect | Map data flows, describe architecture and technical controls |
| Data Owner | Confirm data sources, field types, access rights, retention, and recipients |
| Security Engineer | Analyze risk scenarios, access controls, encryption, monitoring, and test evidence |
| Privacy/DPO or equivalent lead | Assess risks to individuals, transparency, data rights, and dossier quality |
| Legal / Compliance | Determine applicable obligations, processing basis, special rules, and consultation terms |
| Vendor/Procurement Owner | Assess contracts, processors, subprocessors, and deletion commitments |
| Approving authority | Decide launch clearance, added controls, residual risk acceptance/escalation per workflow |

One person may wear multiple hats depending on org size, yet independent review duties for high-risk changes must never be left blank.

## 4. Structure of a Usable DPIA Dossier

A practical dossier should cover:

1. **Governance info and assessment status:** dossier ID, project, version, owner, scope, timestamp.
2. **Purpose, necessity, basis:** each purpose tied to data groups and operations.
3. **Flow diagrams and data inventory:** from source to storage, recipients, and copies.
4. **Data subjects, scale, and sensitivity:** users, children, employees, customers, vulnerable subjects if any.
5. **Proportionality and less intrusive options:** is data truly needed? Can status/aggregated values suffice?
6. **Transparency and individual rights:** notices, choices, access/rectification/deletion requests, and exceptions.
7. **Risks and measures:** scenarios, harms, likelihood, controls, owners, residual risk levels.
8. **Implementation evidence and action plan:** requirement links, code changes, tests, contracts, procedures.
9. **Decisions, approvals, and review schedule:** pre-release conditions, open items, re-assessment milestones.

Sections may add fields when laws, company policies, or service types demand. An architecture diagram or test table alone **is not a complete DPIA** if it lacks individual impact assessment and governance decisions.

## 5. Fill-In-the-Blank DPIA Dossier Template

Copy the template below into a dedicated dossier for **each defined processing scope**. Bracketed items are placeholders to replace with verified data; never leave placeholders in an approved dossier.

### Section A — General Information

| Field | Information to Complete |
| --- | --- |
| DPIA ID / version | [DPIA-ID] / [v1.0] |
| Project / system name | [Java system / feature name] |
| Short description | [Problem solved and users] |
| In scope | [Processes / modules / APIs / recipients covered] |
| Out of scope | [Parts covered by other dossiers; cross-reference clearly] |
| Entity deciding purposes | [Organization name and role in actual operations] |
| Processors / recipients | [Names, roles, corresponding contracts / addenda] |
| Business owner | [Internal role or accountable person] |
| Technical owner | [Role and engineering team] |
| Data protection contact | [Role / team] |
| Status | [Draft / In review / Approved with actions / Approved / Reassessment required] |
| Created date, updated date | [YYYY-MM-DD] |
| Target release milestone | [YYYY-MM-DD] |
| Related records / decisions | [Risk register, policy, architecture, contracts, review outcomes] |

### Section B — Purposes and Processing Basis

| Purpose ID | Specific Purpose | Required Dataset | Subject Group | Applicable Basis / Duty | Lower-Data Option Available? |
| --- | --- | --- | --- | --- | --- |
| P-01 | [E.g.: create and handle support tickets] | [Display name, email, inquiry text] | [Users] | [Confirm with legal] | [Use ID instead of email internally] |
| P-02 | [E.g.: detect unauthorized access] | [ActorRef, action, outcome, timestamp] | [Users/staff] | [Confirm with legal] | [Do not log request body] |

Each row must answer **why this field is needed, in this operation**. Avoid vague phrases like "improve experience," "for future use," or "for AI" without specifying processing mechanics and concrete benefit.

### Section C — Data Field Inventory

| Data | Source | Identifiability / Sensitivity | Collected or Generated? | Who Needs Visibility? | Retention / Start Point | Special Restrictions |
| --- | --- | --- | --- | --- | --- | --- |
| [E.g.: contactEmail] | [User] | [Directly identifiable] | [Collected] | [Authorized support staff only] | [Per approved policy] | [Mask in list views] |
| [E.g.: caseId] | [Application] | [Linkable to individual] | [Generated] | [For ticket processing] | [Per ticket lifecycle] | [Do not use guessable public IDs] |
| [E.g.: messageBody] | [User] | [May contain unintended sensitive data] | [Collected] | [Assigned handler only] | [Bounded with deletion rules] | [Do not log or send to analytics] |

For undetermined cells, write **TBD + owner + target date**. Never write "no risk" in place of uninventoried data. Account for **derived data** like risk scores, segments, verification states, and action histories, as they too can link to individuals.

### Section D — Processing Flows, Storage, and Sharing

Document at least these flows: user → API → service → database; service → queue/consumer; service → third party; application → logs/APM; database → backup; database → export; user → rights-execution workflow; data → end of retention period.

| Flow | Sender → Recipient | Data Fields | Purpose | Location / Access Rights | Safeguards | Deletion Rules |
| --- | --- | --- | --- | --- | --- | --- |
| F-01 | [Client → API] | [Minimal fields] | [P-01] | [Deployment region] | [TLS, authentication, validation] | [Do not store at gateway if unneeded] |
| F-02 | [API → DB] | [Field list] | [P-01] | [Region/cluster] | [Encryption, RBAC] | [Retention job] |
| F-03 | [Service → Vendor] | [Permitted fields] | [Purpose] | [Location/recipient] | [Contract, scope, encryption] | [Vendor deletion procedure] |
| F-04 | [Service → Log/APM] | [Event code/restricted IDs] | [P-02] | [Log platform] | [Redaction, access bounds] | [Log TTL] |

Do not describe primary storage alone; many privacy incidents originate in **logs, exports, analytics tools, caches, and backups**, where policies are often applied inconsistently.

### Section E — Privacy and Proportionality

Provide answers with evidence:

1. Which **data categories, purposes, recipients, and durations** are users notified of? [URL or doc]
2. Which fields can be dropped, masked, or replaced with reference codes / statuses? [Analysis]
3. Are children's data, particularly sensitive data, or vulnerable groups involved? [Yes/No/Unclear + rationale]
4. Are new purposes evaluated separately from original collection purposes? [Mechanism]
5. How do users exercise rights of access, rectification, erasure, consent withdrawal, or other rights under applicable law? [Contact/flow]
6. When data must be kept due to valid obligations, how is processing restricted, access limited, and explained? [Workflow]
7. Does the vendor use data for its own purposes or transfer it to others? [Contract/assessment]
8. Is there a less intrusive processing option that still meets the purpose? [Why chosen/rejected]

### Section F — Risk Table and Mitigation Plan

| Risk ID | Scenario and Data | Potential Harm to Individuals | Likelihood | Consequence | Safeguards | Owner | Residual Risk | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R-01 | [E.g.: API leaks ticket content to another tenant] | [Disclosure of private info] | [1–5] | [1–5] | [Tenant isolation, field policy, tests] | [Role] | [Per assessment] | [Test link] |
| R-02 | [E.g.: request body logged] | [Sensitive content exposed in log systems] | [1–5] | [1–5] | [Redaction/allowlist] | [Role] | [Per assessment] | [Log audit] |

Each risk must clearly describe **cause → event → human harm → safeguard → acceptance criteria**. Never just write "data leak: high," as that cannot guide architectural changes.

### Section G — Decisions and Monitoring

| Item | Entry |
| --- | --- |
| Significant residual risks | [List of Risk IDs and rationale] |
| Actions required prior to release | [Action ID / owner / deadline] |
| Post-release monitoring actions | [Action ID / owner / effectiveness check] |
| Consultation or escalation needed? | [Basis, authority tier, decision] |
| Independent reviewer | [Role / date / conclusion] |
| Approver | [Role / date / conditions] |
| Status conclusion | [Blocked / Conditionally cleared / Meets requirements] |
| Next review date | [Date or event trigger] |

This is a **fillable dossier template**, not a default approval signature. If severe risks lack controls, do not flip status to Approved simply to hit deadlines.

## 6. Completed Example: Student Support Java Application

Consider a **hypothetical system** called **EduCare Support**, built with Java 21, Spring Boot, PostgreSQL, Redis, and an event queue. Users create support tickets; assigned support staff view and reply; the system sends email notifications. Some user-entered contents may contain private information.

**Purpose P-01:** intake and resolve inquiries. **Purpose P-02:** monitor unauthorized access. Suppose an external email vendor needs recipient email and minimal notification content. Numbers, roles, and decisions in the example are strictly for learning, not representing a real organization's policies.

### 6.1. Data Flow Diagram

~~~mermaid
flowchart LR
    U[Student / parent] -->|TLS| API[Spring Boot REST API]
    API --> AUTH[AuthN + AuthZ per ticket/tenant]
    AUTH --> S[Ticket Service]
    S --> DB[(PostgreSQL: ticket)]
    S --> Q[Queue: minimal event]
    Q --> N[Notification Service]
    N --> V[Email vendor]
    API -.-> LOG[Security audit: event code]
    S -.-> CACHE[(Redis: short-lived cache)]
    DB --> BACKUP[Bounded backup]
    DB --> DELETE[Retention / deletion job]
    DELETE --> BACKUP
~~~

**Reading the diagram:** the DB → backup path creates a copy with its own lifecycle; queue → email vendor is sharing with a recipient. Arrows do not guarantee legality; each flow requires policy, authorization, retention limits, and practical verification duties.

### 6.2. Example Data Inventory

| Field | Purpose | Visible To | Risk-Reduction Design |
| --- | --- | --- | --- |
| `ticketId` | Lookup and link ticket | Sender, authorized handlers | Hard-to-guess ID; always verify record permissions |
| `requesterRef` | Link ticket to account | Backend, restricted handlers | Do not send to vendor if unneeded |
| `contactEmail` | Send replies/notifications | Notification service and relevant handlers | Exclude from analytics; mask in list displays |
| `subject` | Display ticket title | Sender and handlers | Cap length, advise against entering sensitive data |
| `messageBody` | Handle inquiry content | Sender and assigned handlers | Do not log request/response bodies; avoid putting full text in email |
| `status` | Track ticket state | Relevant authorized users | Do not use for sensitive automated conclusions |
| `action/outcome/timestamp` | Account for actions | Authorized investigation team | Minimal log fields, separate retention |

For example, retention policies must state concrete decisions, such as: **delete tickets after an approved duration from ticket closure**, unless valid obligations or scoped legal holds remain. Never pick 30, 90, or 365 days as a "legally compliant" milestone applicable across all projects. Caches, audit logs, backups, and vendors need separate durations.

## 7. Analyzing Necessity and Alternatives

A useful DPIA does not just list current controls; it asks **is there a less intrusive way?**

| Decision | Initial Option | Data-Minimized Option | Rationale |
| --- | --- | --- | --- |
| Create ticket | Force full name, phone, national ID, and email | Require only needed contact channel and inquiry content | Avoid collecting fields not serving support |
| Product stats | Store every action tied to account | Count total tickets by category and day | Answers statistical needs without building personal behavior logs |
| Search | Index all body text with metadata | Index only needed fields and scope search by permissions | Shrinks a sensitive copy prone to out-of-scope queries |
| Send email | Send entire `messageBody` | Send only "new reply available" alert and login link | Limits content exposure in inboxes and email vendors |
| Error logs | Log all request bodies | Log event codes, correlation IDs, error codes | Prevents creating a second store of private contents |
| CSV export | Export full tickets and emails | Export aggregated reports by permission | Cuts sharing risks and extra copies |

If the lower-data option fails the goal, the dossier must record **why**, plus compensating measures. Never check "data minimization = yes" while APIs still return full ORM objects.

## 8. Assessing Risks to Individuals

Privacy risk is the chance a processing activity harms **people whose data is processed**, not just risks of app hacks or fines. Harms include exposure of private life, loss of data control, harassment, scams, discrimination, erroneous decisions affecting entitlements, or inability to exercise valid rights.

### 8.1. Simple Scoring Approach for Discussion

An organization may pick a 1–5 scale:

| Score | Likelihood | Consequence to Individuals |
| --- | --- | --- |
| 1 | Rare, multiple effective controls | Minor inconvenience, short-term impact |
| 2 | Unlikely yet feasible | Limited impact, easy recovery |
| 3 | Possible under realistic conditions | Exposure or significant loss of control |
| 4 | Considerable likelihood or weak signals | Severe harm, hard to remediate |
| 5 | Very likely or ample evidence exists | Very severe / lasting harm to individuals |

For example, compute **discussion score = likelihood × consequence**, then prioritize per organizationally approved thresholds. This **is not a legal methodology or mandatory objective formula**. Never use simple multiplication to downplay very severe harm just because probability seems small. Weigh vulnerable groups, irreversibility, and input data reliability.

### 8.2. Illustrative Risk Register

| Risk ID | Scenario | Impact on Individuals | Pre-Control (L × C) | Controls and Needed Evidence | Post-Control (Estimated) |
| --- | --- | --- | --- | --- | --- |
| R-01 | IDOR: tamper `ticketId` to view another's ticket | Exposure of personal contents | 4 × 4 = 16 | Tenant/owner/assignment check in service, negative tests | 2 × 4 = 8 |
| R-02 | APM/logs capture full `messageBody` | Content exposed to ops team and vendor | 4 × 4 = 16 | Disable body logging, redaction, practical audit | 2 × 4 = 8 |
| R-03 | Email sends full ticket content | Exposure via inbox, lock screen, vendor | 4 × 3 = 12 | Minimal notification + login link only | 2 × 3 = 6 |
| R-04 | DB deletes ticket yet backups restore expired copies | Continued storage beyond purpose | 3 × 3 = 9 | Backup TTL, post-restore handling, reconciliation | 2 × 3 = 6 |
| R-05 | Vendor uses data for own purposes | Unexpected tracking and sharing | 3 × 4 = 12 | Contracts, purpose caps, verify sent data | 2 × 4 = 8 |

**These scores are purely hypothetical.** Scenario R-01 needs real tests across actors, tenants, and tickets; R-02 needs config and log output checks; R-05 needs vendor and shared-data evaluation. Never write "post-control risk = low" before safeguards are deployed and verified effective.

### 8.3. From Risk Register to Action

| Action ID | From Risk | Action | Owner | Acceptance Evidence |
| --- | --- | --- | --- | --- |
| A-01 | R-01 | Add per-tenant, ticket-owner, and assignee checks | Java Tech Lead | API authorization integration tests |
| A-02 | R-02 | Turn off request/response body logging and filter telemetry | Platform/Security | Sample test logs free of content |
| A-03 | R-03 | Design minimal email template | Product/Notification owner | Email tests and copy review |
| A-04 | R-04 | Configure retention job and post-restore workflow | DBA/Platform | Job reports, verify expired records post-restore |
| A-05 | R-05 | Review contracts, subprocessors, and vendor configs | Privacy/Vendor owner | Vendor review decision, confirmed data flow |

One action can lower both probability and harm scale. Describe **evidence** rather than relying solely on a ticket moving to Done.

## 9. Connecting DPIA to Java/Spring Boot Architecture

### 9.1. Data Boundaries Inside the Application

Typically, the path is:

~~~text
HTTP request -> Controller -> Input DTO -> Validation
             -> Application Service -> Authorization
             -> Repository -> Database
             -> Output DTO -> HTTP response

                      -> Domain event -> Queue -> Other service
                      -> Audit event (fields allowlist)
~~~

Each boundary needs an answer:

- **Controller:** which fields accepted, are sizes capped and unexpected fields filtered?
- **Service:** does the caller hold permissions on **the record and data fields**?
- **Repository:** do queries scope tenant/owner and select only needed columns?
- **Response mapper:** does it return an allowlisted DTO, avoiding serializing whole entities?
- **Event publisher:** which fields emitted, which consumers authorized?
- **Logging:** are bodies, `Authorization` headers, ID numbers, or emails accidentally logged?
- **Retention:** on DB delete, how are indexes/caches/backups/consumers handled?

### 9.2. Java Example: Minimal DTO and Server-Side Authorization

~~~java
// Conceptual example with Java record and Spring service.
// TicketRepository, Policy, and exception interfaces
// are implemented to match the real system.

public record TicketSummary(
    String ticketId,
    String subject,
    String status
) {}

public record CallerContext(
    String actorId,
    String tenantId
) {}

@Service
public class TicketQueryService {
    private final TicketRepository repo;
    private final TicketAccessPolicy policy;

    public TicketQueryService(
        TicketRepository repo,
        TicketAccessPolicy policy
    ) {
        this.repo = repo;
        this.policy = policy;
    }

    public TicketSummary getSummary(CallerContext caller, String ticketId) {
        // Tenant comes from trusted principal, never from request body.
        Ticket ticket = repo.findByTenantAndId(
            caller.tenantId(), ticketId
        ).orElseThrow(NotFoundException::new);

        if (!policy.canReadTicket(caller, ticket)) {
            // API contract may use 404 to curb record-existence probing.
            throw new NotFoundException();
        }

        // Do not return requesterEmail, messageBody, or internal notes.
        return new TicketSummary(
            ticket.getId(),
            ticket.getSubject(),
            ticket.getStatus()
        );
    }
}
~~~

The code illustrates **object-level authorization and response minimization**, yet is insufficient to declare a DPIA satisfied. The system also needs field-level permissions if tiers differ, protection on other queries/exports, transport security, retention, auditing, tests, and recipient assessments.

If an endpoint only needs subject/status, optimize queries so the repository returns an exact projection instead of loading `messageBody` into memory. **Never fetch whole entities just for coding convenience** when architecture allows narrowing at the source.

### 9.3. Java Example: Write API Accepting Only Permitted Fields

~~~java
// Request for a specific action, instead of binding directly to JPA Entity.
public record UpdateTicketStatusRequest(
    @NotBlank String status
) {}

@RestController
@RequestMapping("/api/tickets")
public class TicketController {
    private final TicketCommandService commands;

    public TicketController(TicketCommandService commands) {
        this.commands = commands;
    }

    @PatchMapping("/{id}/status")
    public ResponseEntity<Void> changeStatus(
        @PathVariable String id,
        @Valid @RequestBody UpdateTicketStatusRequest request,
        Authentication authentication
    ) {
        // Extract actor/tenant from verified security principal.
        CallerContext caller = trustedCallerResolver.from(authentication);
        commands.changeStatus(caller, id, request.status());
        return ResponseEntity.noContent().build();
    }
}
~~~

This is a **code skeleton**: dependencies such as `trustedCallerResolver` and `TicketCommandService` must be properly declared/configured. In production, configure JSON deserialization to reject disallowed properties (or validate exact keys) so it never silently accepts a request adding **tenantId, role, or ownerId**. Services must verify policy, valid state transitions, and commit consistency; Bean Validation does not replace authorization.

**Avoid mass assignment:** never call `entityManager.merge(requestBody)` or `ObjectMapper` mapping free-form requests into entities with sensitive fields. Write rights must follow **specific actions** and per-action field allowlists.

## 10. How Are Privacy Controls Documented in the Dossier?

Link every measure to **risk, config/implementation snippet, and evidence**.

| Measure | Applied in Java Project | Suitable Evidence |
| --- | --- | --- |
| Data minimization | Request/response DTOs, repository projections, event field lists | API contracts, schema reviews, response tests |
| Purpose/record/field permissions | Spring Security + service policy, tenant and assignment checks | Authorization matrix, integration tests, deny audits |
| Encryption in transit and at rest | TLS, volume/DB/object encryption, key management | System configs, key-permission audit reports |
| Log leakage reduction | No body/token logging; allowlisted audit events; APM filters | Reviewed log samples, configs, tests |
| Secrets management | Secret manager and least privilege, key rotation | Rotation workflows, IAM policies, repo secret scans |
| Environment isolation | Synthetic/transformed data in dev/test, data-path controls | Test data policy, environment configs |
| Retention/deletion | Scheduled jobs, cache TTLs, backup lifecycle, and vendor purges | Job outputs, reconciliation logs, restore drills |
| Data subject rights | Endpoints/workflows to access, fix, delete, and confirm outcomes per law | Process tickets, tests, response templates |
| Third-party management | Appropriate DPA/terms, subprocessor lists, purpose limits | Vendor assessments, contracts, sharing records |
| Detection and response | Unauthorized access alerts, data incident runbooks | Drill outcomes, audit logs, handling records |

**Control soundness requires verification.** Writing "TLS enabled" in a DPIA does not say whether caches, vendors, or exports leak. Writing "encrypted" does not replace field-reading permissions once decrypted.

### 10.1. Preventing Logs from Becoming a Second Datastore

Audit events should look like:

~~~json
{
  "eventType": "ticket.view",
  "actorRef": "support-182",
  "ticketRef": "ticket-42",
  "purposeCode": "SUPPORT_CASE",
  "outcome": "allowed",
  "occurredAt": "2026-11-30T03:00:00Z"
}
~~~

Do not log emails, ticket bodies, passwords, access tokens, or full requests/responses "for easier debugging." Reference IDs in the example can still link to people; enforce matching authorization, retention limits, and sharing controls.

### 10.2. Retention Is Both a Business and Technical Decision

For a support ticket, define:

1. **Retention trigger:** from ticket closure, account deletion, case resolution, or another milestone?
2. **Retention period:** per approved obligations and purposes, not picked randomly.
3. **Deletion path:** database → search index → cache → export → queue/consumer → backup → vendor.
4. **Exceptions:** disputes or justified legal holds, narrow scope, approvers, review schedule.
5. **Evidence:** job completion, record counts, processed stores, and remaining risks; avoid retaining deleted payloads.

In Java, scheduled jobs assist execution yet do not prove all copies vanished. Establish consistent strategies for job failures, retries, backup restores, and policy changes.

~~~java
// Illustrative skeleton: deletion schedule must use trusted policy and cutoff.
@Component
public class TicketRetentionJob {
    private final RetentionService retention;

    public TicketRetentionJob(RetentionService retention) {
        this.retention = retention;
    }

    @Scheduled(cron = "0 0 3 * * *", zone = "UTC")
    public void run() {
        // Service buckets objects, checks legal holds,
        // processes in batches, and reconciles related stores.
        retention.purgeExpiredTickets();
    }
}
~~~

Do not treat a scheduler as enough: check service-account permissions, idempotency, error logging, backup schedules, vendor windows, and reconcile every store holding data.

## 11. Transparency, Choice, and Data Subject Rights

In the DPIA dossier, do not merely write "privacy policy exists"; reconcile policy text against **actual app behavior**.

### Transparency Check

- Does the service clearly state what data is collected, for which purposes, and who receives it?
- Is each secondary purpose—like analytics, profiling, or advertising—clearly identified with corresponding basis/choices?
- Does the policy reflect **inferred or generated** data, not just fields users explicitly type?
- Are retention principles and how individuals exercise rights under applicable rules explained?
- If children's data or persons needing special protection exist, are language and workflows appropriate?

### Request Handling Matrix

| Request Type | What the Java System Must Do | Risks to Assess |
| --- | --- | --- |
| Access | Locate relevant data within valid scope, properly verify requester | Could expose another person's data inside the same ticket |
| Rectification | Verify and update source; propagate edits to consumers if needed | Consistency and off-purpose edit histories |
| Erasure | Locate records/copies; check valid retention duties; execute and reconcile | Incomplete deletion at backups/vendors or erasing legally retained records |
| Consent withdrawal | Halt consent-based activities within appropriate scope | SDKs/server-to-server still emitting events |
| Restriction or objection | Verify basis and apply appropriate processing state | A service failing to receive restriction signals |
| Explanation/automated decisions where applicable | Provide suitable info and review mechanisms | Unable to trace inputs/model versions |

There is no universal rule that every deletion request must immediately wipe every trace regardless of retention duties. Workflows must follow relevant law, document exception rationales, and restrict further use where retention is required.

## 12. Third-Party, Transfer, and Backup Assessment

A Spring Boot service may see only an email-sending API, yet actual data flows involve vendor infrastructure, logs, copies, and subprocessors. The dossier must clarify:

- Who determines purposes/means; who processes on instructions; any external independent purposes.
- List of fields actually received, including request metadata and email contents.
- Processing/storage locations, jurisdictions crossed, transfer obligations applicable.
- Contracts, usage rights, subprocessor controls, breach notices, deletion capability, and deletion evidence.
- Vendor retention, vendor backups, analytics tables, and derived data.
- Support workflows when users request access, fixes, deletion, or upon contract termination.

Vendor API docs do not prove every field they receive. Inspect live requests in test environments, SDK configs, proxies, logs, background events, and server-to-server syncs.

**Backups** are also a DPIA branch: old data can return after production deletion. Docs must state how retention and deletion states reapply post-restore, copy durations, access rights, and verifiability.

## 13. Technical Evidence and Git/CI Integration

A DPIA dossier carries value when every major measure points to **inspectable evidence**, not mere promises to implement.

| Evidence Type | Example | Notes |
| --- | --- | --- |
| Architecture docs | Flow diagrams, data maps, and trust boundaries | Match version with release |
| Contracts | OpenAPI, JSON schemas, DTOs, event schemas | Proves which fields may emit |
| Access permissions | Policy matrix, integration tests across roles/tenants | Include denial cases |
| Configs | TLS, encryption, caches, retention, secrets | Never share secret values in dossiers |
| Logs/telemetry | Audited sample logs | Ensure no unneeded real data |
| End-of-lifecycle tests | Deletion job results, post-restore tests | Test copies, not just primary DB |
| Vendors | Vendor assessments and access-controlled contracts | Record owner, review date, and scope |
| Incidents/drills | Runbooks, tabletop minutes, drill outcomes | Separate test data from sensitive evidence |
| Approvals | Decisions and acceptance conditions | Clear who owns open items |

Never copy real personal info into pull request comments or public DPIA files. Links to evidence need access controls, versioning, and storage lifecycle management.

### 13.1. Minimum Test Suite for Java Projects

1. **Unauthorized actor:** call ticket API as another user → receive no data.
2. **Cross-tenant ID:** swap `ticketId` of another tenant → blocked on server.
3. **Field projection:** add a new sensitive field to entity → old responses do not auto-expose it.
4. **Mass assignment:** send `ownerId`, `tenantId`, `role` in body outside contract → rejected, no state change.
5. **Search/export:** try filtering, counting, and exporting out-of-scope tickets → controlled.
6. **Logs:** send synthetic content with sensitive markers → absent from logs, APM, and crash reports.
7. **Retention:** create expired test data → deletion job runs per policy with evidence.
8. **Restore:** restore test backup → expired or validly deleted data is not reintroduced to service.
9. **Vendor payload:** simulate sending email → only fields needed for notification transfer.
10. **Privacy requests:** valid access/fix/delete requests → auth check, copy handling, and response workflows work.

Never rely on HTTP 200 API tests alone to prove field-level authorization. Maintain at least **positive tests** and **negative tests** with synthetic data and distinct identities.

### 13.2. Illustrative Integration Test Code

~~~java
// Java/Spring MVC test skeleton illustrating concept:
// unauthorized actors must receive no data.

@Test
void anotherTenantCannotReadTicket() throws Exception {
    mockMvc.perform(
        get("/api/tickets/ticket-of-other-tenant")
            .with(user("member-of-tenant-A"))
    )
    .andExpect(status().isNotFound())
    .andExpect(content().string(""));
}

@Test
void authorizedSummaryDoesNotLeakSensitiveFields() throws Exception {
    mockMvc.perform(
        get("/api/tickets/allowed-ticket")
            .with(user("authorized-member"))
    )
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.subject").exists())
    .andExpect(jsonPath("$.messageBody").doesNotExist())
    .andExpect(jsonPath("$.requesterEmail").doesNotExist());
}
~~~

This is an **illustrative test snippet**; real projects need Spring Security test setup, MockMvc, trusted principal/tenant setup, fixtures, and policy mocks or real data integration. Tests must verify server-side assignment and tenant checks, not merely username strings in test requests. Expecting 403 or 404 must align with API contracts and object-existence probing defenses.

## 14. Managing Uneliminable Risks

Not every DPIA concludes zero risk. For instance, residual risk may persist that users type sensitive data into free-form fields, or data delivered to recipient inboxes cannot be fully recalled.

In the dossier, distinguish:

- **Inherent risk:** assuming no controls applied yet.
- **Planned measures:** scheduled in plan yet unimplemented.
- **Implemented measures:** evidenced in relevant environments.
- **Residual risk:** risk level after genuinely effective controls, plus remaining uncertainty.
- **Governance decision:** approve launch, conditional launch, postpone, redesign, or escalate/consult per applicable rules.

Never assume "Encryption + RBAC" automatically reduces all risks to low. For example, RBAC does not stop authorized users from bulk-exporting excessive data; encryption cannot erase copies mis-sent to recipients.

When applicable law requires consulting supervisory authorities or prohibits continuing under unmitigated high risk, complete proper procedures before deployment. This lesson does not define specific statutory thresholds.

## 15. DPIA Approval and Review Workflow

~~~mermaid
flowchart TD
    A[Propose Java feature] --> B[Screen DPIA need]
    B --> C{Deep assessment needed?}
    C -->|No| D[Record decision + review triggers]
    C -->|Yes| E[Map data and purposes]
    E --> F[Assess necessity, proportionality, and risks]
    F --> G[Select measures, owners, evidence]
    G --> H[Implement and test in project]
    H --> I{Residual risk suitable and approved?}
    I -->|No| J[Redesign / escalate / consult]
    J --> F
    I -->|Yes| K[Approve per authority]
    K --> L[Release + monitor]
    L --> M[Purpose / data / recipient / tech changed?]
    M -->|Yes| E
    M -->|No| N[Periodic review]
    N --> M
~~~

**Re-review triggers** include:

- Adding new data categories or fields like birth date, IDs, location, health info.
- Shifting from aggregates to individual user tracking or profiling.
- Using AI to classify, score, or make high-impact decisions.
- Opening APIs to new roles, tenants, vendors, or countries.
- Adding SDKs, analytics, monitoring, or vendors capable of receiving data.
- Extending retention periods or altering processing purposes.
- Sharp growth in affected people or expanding to children.
- Data incidents, new test findings, or audit results.
- Changes in applicable legal obligations or internal policies.

Dossiers need **versions, change dates, owners, and decisions**. A DPIA signed last year does not automatically certify a feature added this week.

## 16. Common Mistakes When Doing DPIA for Java

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Describing only database schemas | Misses purposes, data flows, and copies | Add DFD across APIs, queues, logs, caches, backups, vendors |
| Copying a template and filling "compliant" everywhere | Lacks evidence for decision-making | Tie risks to controls, tests, and owners |
| Assessing only hacker vulnerabilities | Misses over-monitoring, off-purpose sharing, adverse decisions | Analyze human harms in each scenario |
| Labeling everything "legitimate interests" or "consent" arbitrarily | Bases and duties improperly established | Legal confirms per purpose and applicable rules |
| Assessing only production databases | Misses copies and secondary environments | Inventory logs, APM, tests, exports, caches, backups |
| Setting retention=forever "for audits" | Retention risk beyond purpose | Approve durations by data category and deletion mechanics |
| Treating hashing as full anonymization | Data remains re-linkable | Analyze re-identification potential and protect pseudonyms |
| Writing "vendor certified" as enough | Unclear fields actually received and own purposes | Assess contracts, flows, and real deletion capability |
| Signing off before testing controls | Residual risk rated too optimistically | Conditional approval and acceptance evidence |
| Not updating when code changes | Dossier describes outdated architecture | Embed DPIA review triggers in change management |

## 17. Pre-Release Checklist

| Item | Passing Criteria |
| --- | --- |
| Scope | Features, systems, and data paths defined, including cross-referenced out-of-scope parts |
| Screening | DPIA or no-DPIA decision reasoned, approved, and review-milestoned |
| Purposes | Every field group has specific purpose, basis, and owner |
| Minimization | Lower-data options analyzed with rationale for chosen design |
| DFD | Accurately reflects Controller/Service/DB/cache/log/queue/backup/vendor |
| Subject groups | Children's data or special-protection groups identified if relevant |
| Authorization | Tenant, object, field, and action permissions; negative tests run |
| Security | TLS, encryption, key/secret management, log allowlists, environment isolation |
| Retention | Triggers, durations, exceptions, deletion jobs, and post-restore mechanics exist |
| Sharing | Vendor roles, contract terms, processing locations, and deletion verified |
| Transparency | Notices, choices, and data subject rights flows reflect live operations |
| Risks | Risk register describes harms, controls, owners, and residual risks |
| Evidence | PRs, configs, and test results linked to DPIA actions |
| Approval | Authorized party reviews residual risk and clear conditional decisions |
| Monitoring | Owners, metrics, alerts, and re-assessment triggers in place |

## 18. Key Takeaways

- **A DPIA template for Java is a decision record on data processing activities**, not merely a list of annotations, configs, or security standards.
- **Start from purposes and human harm.** Only then choose data fields, architecture, safeguards, and verification methods.
- **Data travels farther than entities and databases.** REST/GraphQL, queues, logs, caches, backups, exports, and vendors must all be described.
- **Minimization must leave technical traces:** DTO allowlists, per-tenant/record/field permissions, retention bounds, and testing secondary data paths.
- **Risk registers need before/after risk, safeguards, owners, and evidence.** Never mark a risk resolved before verifying controls.
- **DPIA is a living Privacy by Design document:** review whenever data, purposes, technology, recipients, or obligations change; align transparency, sharing, retention/deletion, and data subject rights.
