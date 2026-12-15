# Binding purpose to access permissions

> **Chapter:** Purpose Limitation  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the personal data lifecycle via purpose specification, data minimization, transparency, data subject rights, sharing/retention/deletion controls, and privacy impact assessment.

## Learning objectives

After this lesson, learners can:

1. Explain why **being permitted to access a system** does not automatically mean **being permitted to use personal data for any purpose**.
2. Construct relationships among **processing purpose, legal basis, data category, data subject, action, role, scope, recipient, and duration**.
3. Translate purpose limitation requirements into **enforceable and testable access rules**, combining RBAC, ABAC, and purpose-bound conditions when needed.
4. Design controls for APIs, UIs, analytical queries, background jobs, message queues, caches, exports, and third parties.
5. Detect out-of-purpose data reuse, even when the actor holds valid technical permissions.
6. Test preference changes, data edits/deletions, purpose termination, and justified access exceptions.

## 1. An account has permission to view data—but to view for what purpose?

Suppose an online learning platform stores learners' **emails, lesson progress, login history, and exam results**. Three needs exist:

- **Support** needs to verify emails to handle missed-notification tickets.
- **Content** needs to know which lessons have low completion rates.
- **Marketing** wants to send information about other products.

If all three departments hold read access to the same learner table, the risk is not only someone hijacking an account. Authorized users can use data **differently from the purpose for which it was collected and governed**.

For instance, a support agent allowed to view an email to resolve an open ticket does not automatically have permission to download all email addresses to build a marketing list. Similarly, an analyst needing per-lesson completion rates does not necessarily need to see individual emails or detailed login histories.

**Design challenge:** how does a system ask not just "who is accessing?" but also enforce "accessing **which data, to perform which activity, for which specified and permitted purpose, under what circumstances, until when**?".

## 2. Understanding purpose limitation properly

**Purpose limitation** is the principle of specifying and governing personal data usage for concrete, explicit, and legitimate purposes; further processing for other purposes must be evaluated under applicable rules and context.

A purpose is the **substantive reason** for processing information, tied to a defined feature or activity. Examples:

| Description | Assessment | Clearer phrasing |
| --- | --- | --- |
| "Enhance experience" | Too broad to test a concrete processing activity | "Save progress so learners resume from the previous lesson" |
| "Serve business" | Can encompass countless unrelated activities | "Send study schedule notices for enrolled courses" |
| "Analyze data" | Fails to say what is analyzed and why | "Calculate completion rate per lesson to adjust course content" |
| "Ensure security" | Needs clarifying activity and info types | "Analyze anomalous login signals to protect accounts" |

Purposes must be concrete enough for users to understand and engineering teams to identify **which data is genuinely necessary**.

### 2.1. Purpose limitation vs. neighboring concepts

| Concept | Guiding question |
| --- | --- |
| **Purpose limitation** | Why is data being processed; may it be used for this purpose? |
| **Data minimization** | To meet that purpose, which fields and granularity are needed? |
| **Valid legal basis** | Which legal condition permits the processing activity in the applicable context? |
| **Access control** | Who or which system may perform which action on which data, under what conditions? |
| **Storage limitation** | Until when does data remain needed or hold a valid retention basis? |
| **Transparency and individual rights** | What are data subjects informed of and which rights can they exercise? |

Requirements complement one another. Access control is **one technical means** to enforce purpose limitation, yet cannot replace specifying purpose and legal basis.

### 2.2. Purpose is not synonymous with role

A **role** answers what job function a person or service holds, such as support agent, instructor, or notification service.

A **purpose** answers what data is used for, such as fixing notification bugs, supporting learners, protecting accounts, or measuring content effectiveness.

One role may execute multiple purposes, and one purpose may require multiple roles collaborating. Thus, a rule like "role = support can read all profiles" is usually too broad.

A sound policy may require concurrently:

- The accessor holds the appropriate role or specialist permission.
- The activity sits within an **approved workflow for a specific purpose**.
- Access targets only the relevant learner, group, or request.
- Only data fields needed for the action are read or edited.
- Supplemental conditions are satisfied, such as an active support ticket, time bounds, user preferences, or consent where those are applicable conditions.

## 3. Model binding purpose to access permissions

A data-processing request can be framed via this question chain:

**Who → Whose data → What action → For what purpose → Within what scope → Under what basis/conditions → Stored/shared where?**

| Component | Example in learning platform | Governance effect |
| --- | --- | --- |
| **Actor (subject/actor)** | Support staff, lesson-recommendation service | Identifies identity, role, service account, and accountability |
| **Data subject** | Learner with a support ticket | Identifies who may be affected |
| **Resource** | Account profile, progress, login logs | Bounds accessible dataset |
| **Action** | Read email, update contact address, export stats | Distinguishes read, update, export, transfer, and delete |
| **Purpose** | Handle missed-email request | Defines permitted business reason |
| **Basis / processing condition** | Per organization's determined basis for the activity | Prevents default data use once conditions lapse |
| **Context** | Open ticket, assigned support team | Narrows permissions by task, relationship, and timing |
| **Destination** | Support UI or email delivery service | Identifies where data is further shared |
| **Lifecycle** | Keep only needed data, logs, and evidence within defined period | Curbs out-of-purpose use over time |

### 3.1. Multidimensional access control model

A helpful mental formula:

> **Allow** when identity and permissions are valid **and** the action aligns with a specified purpose **and** resource, scope, data fields, context, and related conditions are all satisfied.

If any condition is missing, the system must **deny or route to an appropriate review process** rather than granting full data by default.

This formula does not replace legal assessment. It describes how to turn a defined policy into an enforceable technical decision.

### 3.2. Purpose × access permissions mapping table

| Purpose (illustrative ID) | Needed resource/fields | Action | Actor | Conditions or boundaries |
| --- | --- | --- | --- | --- |
| **ACCOUNT_SERVICE** — operate accounts | Account ID, email, needed auth info | Create, read, update within account scope | Learner, account service | Matching account; authN/authZ; per account security workflow |
| **COURSE_PROGRESS** — record progress | Lesson ID, completion state tied to account | Read/write progress | Learner, progress service | Only account's own data or assigned task scope |
| **SUPPORT_REQUEST** — handle specific request | Email, delivery status, ticket-related info | Bounded read/adjust | Assigned agent | Genuine active ticket; minimal fields; audit log |
| **CONTENT_METRICS** — improve lessons | Aggregate views/completions per lesson | Read reports | Content team | No personal identities needed; check small-group re-identification risk |
| **SECURITY_MONITORING** — detect anomalies | Needed auth events, operational signals | Scoped analysis | Authorized security services/staff | Clear security purpose; bounded data, viewers, and separate duration |
| **OPTIONAL_MARKETING** — optional marketing info | Contact channel and valid choice state | Send communications | Authorized marketing service | Valid legal basis and active choice; restricted recipients |

**Important note:** This table is a design exercise and **does not grant legal basis** for the purposes. Organizations must determine processing conditions, transparency, rights, and exceptions per activity under applicable law. A row labeled "OPTIONAL_MARKETING" does not mean messages can be sent to all learners.

## 4. From business requirements to enforceable policies

One viable approach links **governed purposes** to **verifiable business flows**, forcing all data access through enforcement points.

### 4.1. Define an owned purpose catalog

Each purpose should be described with:

1. Name and **stable purpose ID** for governance.
2. Description of the actual activity and value to users/organization.
3. Needed data categories; which parts are mandatory or optional.
4. Legal basis and dependent conditions under applicable rules.
5. Data subjects and recipient groups.
6. Roles, services, and actions used.
7. Transparency, choice, and rights-fulfillment mechanisms.
8. Retention limits/criteria and termination handling.
9. Business owner, technical owner, and review contact.

Do not create hundreds of purposes just to match every tiny endpoint. A purpose should map to a **meaningful processing need**, while access rules can subdivide by endpoint, field, and operation.

### 4.2. Applying least privilege by purpose

For example, a screen handling a missed-email ticket may display only:

- Account email and verification status when needed.
- Recent notification delivery outcomes tied to the issue.
- Business details needed to troubleshoot the error.

This screen should not automatically display full exam scores, search histories, access locations, or dropout prediction scores.

Restrictions must run at both **API and query layers**, because hiding columns in the UI alone fails to protect data if the API still returns entire records.

### 4.3. Controlling actions matters as much as controlling reads

Not all permissions carry the same impact:

| Action | Example | Controls to consider |
| --- | --- | --- |
| **Read single record** | View email to reply to ticket | Matching ticket, proper scope, hide unneeded fields |
| **Bulk search** | Search many learners with filters | Restrict scope and purpose; prevent arbitrary scanning queries |
| **Export data** | Download CSV of all learners | Dedicated export permission, log purpose, filter columns, control destinations |
| **Modify** | Update email upon request | Verify, permit editing exact field, sync systems |
| **Share** | Send email to notification partner | Limit fields, purpose, recipient responsibilities |
| **Infer** | Compute dropout likelihood score | Assess purpose, data quality, consequences for individuals |
| **Delete/restrict** | Process deletion request | Verify right, conditions, exceptions, update related systems |

Someone permitted to **read** is not automatically permitted to **export, copy, join with other sources, or share**.

## 5. Combining RBAC, ABAC, and purpose-based controls

### 5.1. Role-Based Access Control (RBAC)

RBAC decides permissions based on roles: SUPPORT_AGENT, CONTENT_ANALYST, ACCOUNT_SERVICE. It is a solid foundation for separation of duties.

**Limitation:** if role SUPPORT_AGENT has read permission on the entire user table, that role cannot distinguish viewing one profile to resolve a ticket from reading unrelated profiles in bulk.

### 5.2. Attribute-Based Access Control (ABAC)

ABAC evaluates attributes of the actor, resource, action, and context. Example:

- Actor belongs to the assigned support group.
- Ticket is open and matches the right account.
- Resource contains fields needed for that incident type.
- Action is viewing delivery status, not exporting full history.
- Temporary grant expiration has not passed.

ABAC binds scope and context, yet attributes must originate from **trusted sources**.

### 5.3. Purpose-Based Access Control (PBAC) and purpose binding

In a purpose-based access control approach, policies additionally evaluate the **accepted purpose** of the processing activity.

An implementation may employ:

- Purpose catalog and purpose–data–action matrix.
- Binding API routes/workflows to purposes in server-managed configuration.
- Policies denying actions outside the purpose.
- Choice status, consent withdrawal, or required processing conditions where applicable.
- Limits on returned fields and data recipients.
- Audit logs recording decision outcomes while avoiding copying unnecessary personal data.

PBAC has no single uniform implementation for every system. Practical approaches usually **combine RBAC + contextual conditions + purpose**, rather than merely swapping RBAC for a new label.

### 5.4. Do not trust client-declared purposes

An easily abused design lets users or clients pass arbitrary headers:

~~~~http
GET /api/learners/export
X-Purpose: support
~~~~

If the server merely checks for "support" in a client-controlled header, any authenticated user can self-label a purpose to bypass limits. **Purpose must bind to trusted workflows and policies**, such as configured routes, permissions on a specific ticket, identified calling services, approval conditions, and data scope.

A request saying "I need data for support" is not proof of a valid support request.

## 6. Policy enforcement architecture

Responsibilities can split into three parts:

- **Policy Administration:** where governance defines purposes, data, roles, conditions, and policy versions.
- **Policy Decision Point (PDP):** where requests are evaluated against active policies.
- **Policy Enforcement Point (PEP):** where actions are allowed or blocked, enforcing record/field limits before returning or sending data.

~~~~mermaid
flowchart TD
    A[Support agent] --> B[App / API: PEP]
    B --> C[Verify identity and session]
    C --> D[PDP: role + purpose + context]
    P[Purpose catalog and policies] --> D
    T[Ticket / assigned scope] --> D
    L[Choice status or applicable conditions] --> D
    D -->|Deny| X[Return no data]
    D -->|Allow with limits| E[Query scoped by record and fields]
    E --> F[(Data source)]
    F --> G[Minimal response]
    G --> A
    D -. Record minimal decision .-> H[(Audit log)]
~~~~

In practice, policies can be enforced at APIs, services, databases, data warehouses, and gateways. Crucially, **there must be no second bypass path**, such as via database admin accounts, BI queries, export tools, or background jobs.

### 6.1. Illustrative policy configuration example

~~~~json
{
  "policy_id": "support-notification-lookup-v1",
  "purpose_id": "SUPPORT_REQUEST",
  "allowed_roles": ["SUPPORT_AGENT"],
  "resource": "learner.notification_delivery",
  "actions": ["read"],
  "allowed_fields": [
    "learner_ref",
    "contact_email",
    "delivery_status",
    "last_attempt_at"
  ],
  "conditions": {
    "requires_assigned_active_ticket": true,
    "ticket_account_must_match_resource": true,
    "bulk_export": false
  },
  "default": "deny"
}
~~~~

This is an **illustrative model**, not a production-ready config for a specific product nor certification that the purpose holds legal basis. User/ticket/resource checks must use trusted server-side data. Never let clients self-assert values like **assigned_active_ticket = true** to gain access.

### 6.2. Purpose-based permission check pseudocode

~~~~python
def read_notification_status(actor, ticket_id, learner_ref):
    # Functions are illustrative only.
    assert_authenticated(actor)

    ticket = ticket_repository.get(ticket_id)
    if ticket is None:
        raise AccessDenied()

    # Fetch context from trusted systems,
    # never accept arbitrary "purpose" or "assigned" from client.
    context = {
        "actor_role": actor.role,
        "actor_id": actor.id,
        "purpose": "SUPPORT_REQUEST",
        "ticket_is_active": ticket.is_active,
        "ticket_assignee": ticket.assignee_id,
        "ticket_learner": ticket.learner_ref,
        "resource_learner": learner_ref,
        "action": "read",
        "resource": "learner.notification_delivery",
    }

    decision = policy_engine.evaluate(context)
    if not decision.allowed:
        audit_access(actor, "SUPPORT_REQUEST", "denied", ticket_id)
        raise AccessDenied()

    # Query only fields permitted by policy.
    result = notification_store.get_fields(
        learner_ref,
        fields=decision.allowed_fields,
    )
    audit_access(actor, "SUPPORT_REQUEST", "allowed", ticket_id)
    return result
~~~~

**Do not use this pseudocode as production code:** it lacks real-system security handling, exceptions, preference states, and audit strategy. Its point is binding controls at the **data access point**, relying on server-verified tickets and policies.

## 7. Reprocessing data for new purposes

New purposes may reasonably emerge during product growth. For example, progress data initially used to **remember the current lesson** might later be desired to **predict dropout risk** and **send ads for supplemental products**.

These activities differ in input data, recipients, consequences, and expectations. "Data is already in the system" is insufficient reason to proceed.

### 7.1. Pre-expansion assessment

Questions to answer:

1. What is the new purpose; is it concrete and legitimate?
2. Is further processing permitted under applicable rules and legal basis? Are new notices or choices needed?
3. How does the new purpose relate to the original purpose and reasonable expectations of data subjects?
4. Which data types are used, how sensitive, and can granularity be lowered or aggregated?
5. Do recipients, vendors, processing countries/regions, or inference models change?
6. Do new outcomes affect individuals' rights, opportunities, safety, or autonomy?
7. Where must access policies, retention limits, rights fulfillment, and impact assessment records be updated?

One cannot conclude every new purpose mandates consent, nor that merely updating terms suffices. **Legal basis, further-processing conditions, and concrete duties depend on applicable law and context.**

### 7.2. Purpose-change workflow

~~~~mermaid
flowchart TD
    A[Proposed new purpose] --> B[Describe data, impact, recipients]
    B --> C[Evaluate legal basis and processing conditions]
    C --> D{Appropriate and permitted?}
    D -->|No| X[Do not grant new access flow]
    D -->|Yes, with conditions| E[Notice / choice / PIA if needed]
    E --> F[Update purpose catalog and policies]
    F --> G[Minimize data and configure permissions]
    G --> H[Test prior to release]
    H --> I[Monitor usage and review]
~~~~

An approval decision must tie to concrete evidence and accountable owners, not merely adding a **purpose_id** value in source code.

## 8. Purpose-based access across system layers

Privacy does not stop at web UIs or primary endpoints. Data is routinely copied across components, each carrying **further-use purpose risks**.

### 8.1. UI and APIs

- Design task-scoped screens: support staff see only data relevant to the request.
- APIs must enforce **record, field, action, and scope** limits, even if clients send arbitrary search parameters.
- Check permissions per request against trusted context data, not relying on hidden menus or buttons.
- Separate endpoints, permissions, and approvals for bulk data exports.
- Prevent API errors, URLs, or debug messages from leaking denied data fields.

### 8.2. Databases and analytics warehouses

- Grant service accounts only needed permissions; avoid one account querying every table in every scenario.
- Use views, column-level permissions, row filtering, or controlled query layers where supported by technology.
- Separate operational datasets by purpose; content teams can receive aggregate stats rather than individual emails.
- Check reports and drill-down features that could re-identify individuals when groups are very small.
- Govern notebooks, BI tools, query consoles, exports, and query histories as real access paths.

**Illustrative SQL example minimizing data for content teams:**

~~~~sql
SELECT
    lesson_id,
    COUNT(*) AS completed_events
FROM lesson_completion_events
WHERE event_day >= DATE '2026-11-01'
GROUP BY lesson_id;
~~~~

The query selects no email or personal ID in output, yet that **does not automatically anonymize the source dataset**. Access to raw tables, filters, aggregation levels, and re-identification risks must still be controlled; input data still requires governance by purpose and legal basis.

### 8.3. Message queues, event streams, and background jobs

When producers emit full user profiles into an event, every subscribing consumer can receive fields unneeded for its purpose.

Good design should:

- Define message schemas per consumer need and processing purpose.
- Minimize data before publishing; do not wait for consumers to drop irrelevant fields.
- Restrict subscribe, replay, export, and payload-viewing rights on brokers.
- Bind service-account permissions to **specific activities**, including schedulers/batch jobs lacking direct user interaction.
- Inspect retries, dead-letter queues, logs, and observability tools to prevent copies from out-of-purpose use.
- Re-assess when adding subscribers, changing event schemas, or allowing events in new models.

Example: a reminder consumer may only need **account ID, delivery channel, and needed schedule info**, not exam scores or search history.

### 8.4. Caches and intermediate layers

Caches can serve stale results after users alter sharing settings, withdraw choices, or when admins lose access rights.

Ask:

1. Do cache keys isolate users, tenants, permission scopes, and contexts when data is unshared?
2. Do cached values contain personal fields exceeding the reader's purpose?
3. When purpose or permissions change, is cache invalidation properly triggered?
4. Are TTLs proportionate to sensitivity and freshness requirements?
5. Do replicas, snapshots, browser/CDN caches, or debug tools retain copies?

**TTLs do not replace purpose and permission controls.** Waiting for cache expiry may fail to meet cease-use or deletion requirements when conditions apply.

### 8.5. Third parties and data exports

When sharing with email providers, analytics tools, or processors:

- Specify which fields they receive and for which purpose.
- Restrict further use, onward sharing, or combining with other sources within governable bounds.
- Assess subprocessors, processing locations, security controls, and retention under applicable rules.
- Define responsibilities for handling rights requests and incidents.
- Design halting supply, return/deletion per applicable scope and duties when collaboration ends.

An employee exporting a CSV to an external tool can create a **new processing path** absent from internal permission matrices. Export rights and destinations therefore require proportionate monitoring.

## 9. When permissions and conditions change in the data lifecycle

Access rights are not immutable. Users alter preferences, staff change roles, services shut down, purposes terminate, vendor contracts change, or data requires deletion/restriction.

### 9.1. Consent withdrawal when processing relies on consent

Suppose optional marketing relies on valid consent. When a user withdraws:

1. Record the new choice state and effective timestamp per workflow.
2. Block subsequent marketing sends within the withdrawn scope.
3. Sync conditions to notification services and relevant vendors.
4. Check queued messages, retries, schedulers, and caches so stale conditions are not used.
5. Handle data copies and required retained records per applicable conditions/exceptions.
6. Provide appropriate feedback to the user.

**Do not infer** that withdrawing marketing consent removes every basis for processing email for account operations. Govern each purpose and legal basis independently.

### 9.2. Role changes or employment termination

When an employee leaves support, ticket-viewing permissions must be updated promptly. If access rights are cached or bound to long-lived sessions, systems need effective revocation mechanisms.

Previously granted rights are no reason to retain access once duties end. Service accounts and integration permissions also need review when features or purposes retire.

### 9.3. Data subject rights

Depending on applicable rules, individuals may request notice, access, rectification, deletion, restriction or objection to processing, consent withdrawal, and other rights.

When designing, link requests to:

- **Relevant purposes:** which activity does the user want stopped?
- **Relevant data:** primary records, copies, events, caches, and inferred data.
- **Conditions and exceptions:** must any data be retained under a valid obligation?
- **Enforcement points:** what must change in permission policies, collection flows, background jobs, and third parties?
- **Evidence:** can evaluation and execution within appropriate scope be proven?

Do not promise every deletion request results in absolute immediate destruction, nor treat holding a record for a valid obligation as license to freely reuse it for other purposes.

## 10. Purpose auditing: recording just-enough evidence

A system may need to know **who accessed a resource, via which action, through which workflow, and the allow/deny decision** to detect abuse or answer complaints. However, audit logs can also be personal data.

Minimal audit event structure example:

~~~~json
{
  "event_type": "access_decision",
  "actor_ref": "staff-27",
  "resource_type": "notification_delivery",
  "resource_ref": "learner-ref-42",
  "action": "read",
  "purpose_id": "SUPPORT_REQUEST",
  "workflow_ref": "ticket-314",
  "policy_version": "v3",
  "decision": "allow",
  "occurred_at": "2026-11-30T09:00:00+07:00"
}
~~~~

This is a design pattern, not a claim that audit data is anonymous: reference IDs can link to individuals. Limit recording emails, ticket contents, or full profiles in logs unless needed; define who can read them, why retention is needed, retention period, and anomaly detection.

Useful checks:

- A role accessing records outside assigned tickets.
- Sudden spikes in read volume or inappropriate export attempts.
- A service account calling APIs beyond its registered purpose.
- An analytics group reading identifiable tables instead of granted aggregates.
- Decisions continuing data usage after a user changed choices.

Do not cite "audit needs" to log sensitive full payloads indefinitely by default.

## 11. Controlled exceptions: emergency support and privileged access

Operational situations arise demanding permissions beyond normal scope, such as system recovery, incident investigation, or urgent request handling. Yet **"break-glass" access must never become a default bypass around purpose limitation**.

A privileged access procedure should consider:

1. Defining permitted situations, rationale, and scope.
2. Verifying identity, accountability, and appropriate approvers.
3. Granting time-bounded, minimal permissions per task.
4. Recording decisions and access to the extent necessary.
5. Reviewing post-use and revoking rights immediately upon resolution.
6. Assessing impacts and legal obligations if sensitive data or vulnerable people are involved.

Not every emergency represents the same legal basis; basis and exceptions must be determined in concrete context.

## 12. End-to-end case study: designing permissions for an online learning platform

### 12.1. Context

An organization operates a system with these tables:

| Table / dataset | Main content |
| --- | --- |
| **learner_accounts** | ID, email, display name, contact preferences |
| **learning_progress** | Learner ID, viewed lessons, completed lessons, active duration |
| **delivery_events** | Email delivery status, error codes, timestamps |
| **assessment_results** | Exam results and feedback |
| **event_stream** | Activity events used to sync services |

There are four groups: customer support, instructors, content team, and marketing team. Initially, a shared backend account received **SELECT on all tables** for rapid development.

**Risk:** every group can read data far beyond its purpose. Content could see emails, support could view all exam scores, and marketing could combine detailed study schedules with contact details.

### 12.2. Redesigning by purpose

**Step 1 — Identify distinct needs:**

- Support: resolve specific learner requests.
- Instructors: guide assigned classes per applicable academic policies.
- Content team: analyze lesson effectiveness with metrics at necessary granularity.
- Marketing team: process info only for marketing activities with suitable basis and conditions.

**Step 2 — Build permission matrix:**

| Actor / workflow | Resources used | Permitted actions | Limiting conditions |
| --- | --- | --- | --- |
| Support / email ticket | Delivery status, related email | View and assist troubleshooting | Valid ticket, assignment, learner scope |
| Teacher / class guidance | Progress of assigned class | View info needed for teaching | Assigned class only; restrict unneeded list downloads |
| Content analyst / lesson metrics | Per-lesson reports | View aggregate completion rates | No default identifiable data; small-group filter controls |
| Marketing / optional outreach | Eligible contact channels | Send info within permitted purpose | Legal basis, active choice, and exclusion lists |
| Security / incident review | Incident-related logs | Analyze within security scope | Restricted rights, access reason, and audit period |

**Step 3 — Enforce in the system:**

- Support service requires a ticket and assignee before viewing matching records.
- Reporting service creates field-reduced tables/views and restricts access to identifiable sources.
- Marketing service receives purpose-eligible recipients, refreshes status before sending, avoiding sends after choice changes.
- Instructor service queries by assigned class; server-side assignment checks required.
- Jobs, consumers, and exports use dedicated service accounts, policies, and approval flows.

### 12.3. Scenarios to test

**Scenario A — Support reads outside tickets:** support staff accesses a learner's email without an assigned ticket. Expected outcome: **deny**, despite holding support role.

**Scenario B — Content team wants CSV with emails:** permission to view lesson reports does not permit exporting learner lists. Outcome: **deny or require new purpose and permission review process**.

**Scenario C — User changes marketing preference:** message already sits in queue unsent. Outcome: consumer checks active valid status or equivalent trusted mechanism prior to sending; does not blindly rely on stale choice data.

**Scenario D — Instructor changes classes:** access to old class data is revoked; cached results or sessions must reflect the change.

**Scenario E — User submits valid deletion request:** system identifies scope, exceptions, data in databases, queues, caches, reports, and recipients; access policies block further use outside permitted cases.

### 12.4. Acceptance criteria

1. Every endpoint, job, and export flow touching personal data has a recorded purpose and owner.
2. Purpose–data–action matrix is reflected in live running policies, not just docs.
3. Support cannot view records outside valid tickets; instructors cannot view unassigned classes.
4. Content reports return no identifying fields without a permitted need.
5. Permissions cannot be bypassed by forging **X-Purpose** headers or submitting another learner ID.
6. Choice changes, permission revocations, and purpose termination propagate to relevant jobs, caches, and recipients.
7. Audit logs provide needed evidence without arbitrarily duplicating data content.
8. Denied cases and privileged access have appropriate review workflows.

## 13. Testing policies: from requirements to evidence

Tests confirming merely "role SUPPORT can call API" are insufficient. Test **same user with different purposes, different resources, different states, and different actions**.

### 13.1. Test scenario matrix

| Input / action | Expected outcome | Verification objective |
| --- | --- | --- |
| Support reads delivery status for assigned ticket | Allow exact needed fields | Valid support flow |
| Support reads another learner by changing ID | Deny | Record-level control, prevent IDOR |
| Support sends header purpose = CONTENT_METRICS to export data | Deny | Do not trust client-declared purpose |
| Content analyst calls source API to download emails | Deny | Data minimization and path separation |
| Teacher accesses class after assignment ends | Deny | Permission revocation and context |
| Marketing sends after choice withdrawn, when condition applies | Do not send within withdrawn scope | Purpose state over time |
| Consumer replays old event after deletion request handled | Do not recreate processing outside remaining permitted scope | Lifecycle and rights |
| Cache returns User A's data to User B | Must not happen | Context-scoped data isolation |
| Export aggregate table with single-person group filter | Restricted/assessed per policy | Re-identification risk |
| Just-expired emergency permission still calls API | Deny | Time limits and revocation |

### 13.2. Questions to verify beyond HTTP responses

- Do database queries actually filter rows and columns or merely hide data in UI?
- Does a service account or internal token bypass PDP/PEP?
- Are queued events delivered to consumers lacking matching purposes?
- Do caches or precomputed results reuse permissions of previous visitors?
- Do pending jobs, exports, backups, or DLQs continue usage after a purpose ends?
- Do logs record decision outcomes and applied policies while avoiding sprawling PII storage?
- Do external processors receive appropriate cease-use/deletion signals?

Test using mock or authorized data in appropriate environments, avoiding accidentally creating extra copies of real personal info in tickets, logs, or test reports.

## 14. Privacy impact assessment when granting new purposes or permissions

When adding access flows—especially for sensitive data, large-scale data, individual inference, or multiple recipients—run a privacy impact assessment (PIA/DPIA where appropriate).

| Aspect | Questions |
| --- | --- |
| **Purpose** | Specific reason, is it permitted? Is it reusing old data? |
| **Data** | Which field groups, sensitivity level, and identity linkability? |
| **Data subjects** | Who is affected? Are there groups unable to refuse or vulnerable to impact? |
| **Accessors/recipients** | Who can read, edit, infer, export, share? Are there subprocessors? |
| **Context** | Do users understand, anticipate, or have suitable choices/rights? |
| **Consequences** | Impact if data is wrong, purpose abused, or inferred output adverse? |
| **Safeguards** | Data reduction, field/row filtering, approvals, audits, retention/deletion, rights support |
| **Residual risks** | What can still happen post-controls, who monitors, and when to re-review? |

A new permission set granted in IAM does not prove processing is appropriate. Assessment must examine **impact on people and actual purposes**.

## 15. Common misunderstandings

**"Staff is logged in with a role, so they can access data for any job."**  
Role is only one condition. The activity must also belong to a permitted purpose and required task scope, resource, and action.

**"If data is encrypted, anyone allowed to decrypt can use it."**  
Encryption protects confidentiality; it does not determine which purpose is valid or who may use data for what.

**"Adding a purpose header gives purpose-based control."**  
If clients pick purposes and servers do not check trusted workflows, permissions, and context, that label can be spoofed or abused.

**"Hiding columns on the UI restricts access."**  
APIs, databases, exports, or background jobs can still return hidden data. Permissions must be enforced where data is read and used.

**"With consent, data can be used for any other purpose too."**  
When processing relies on consent, it must match related conditions and purposes. Other processing activities may need separate evaluation.

**"Content team only views dashboards, so zero risk."**  
Overly granular filters can identify an individual; also check raw datasets and who can access them.

**"When permissions are revoked, existing tokens and cached data are automatically safe."**  
Permissions may persist via sessions, caches, and jobs. Update and verification mechanisms must match the architecture.

**"Access policies only need to apply to end users."**  
Service accounts, consumers, scheduled jobs, BI tools, and vendors all can process personal data and require purpose-scoped governance.

## 16. Practice exercise

A personal health management app has these services:

1. **Profile:** users enter name, email, and some health information.
2. **Scheduling:** reception staff check appointments and contact info.
3. **Reporting:** analytics team reviews monthly appointment counts.
4. **Marketing:** a service wants to send offers based on booking history and health info.
5. **Security:** system logs anomalous login events.
6. **Partner:** notification provider receives email and reminder timestamp.

Currently every service shares one database account with read access across the whole user table, and an API accepts an arbitrary **X-Purpose** header.

### Tasks

1. Specify at least four concrete purposes; identify data groups genuinely needed for each.
2. Propose a **role/service × purpose × data × action × condition** matrix, especially for reception, analytics, and marketing.
3. Explain why a shared database account and self-declared purpose header fail to ensure purpose limitation.
4. Propose how to separate permissions for aggregate reporting, profile reading, and data export.
5. A user changes preferences for marketing. Which processing flows must the system update?
6. Propose five test cases proving access does not exceed purpose.
7. Note additional risks because health data can be sensitive and the system shares info with third parties.

<details>
<summary>Reference hints</summary>

- Purposes can include account operations, appointment management, appointment statistics, schedule notifications, account security, and optional marketing. Each purpose needs separate assessment of basis, conditions, and processing scope.
- Reception may need name/contact channel and task-scoped appointments, not full health history. Analytics can usually use aggregate reports. Marketing based on health data requires strict evaluation of necessity, legal basis, transparency, choice, and risk.
- Shared database accounts and self-declared headers do not prove permitted workflows. Separate service accounts, verify roles and context with server data, filter rows/columns, and restrict destinations.
- When choices change, address delivery systems, queued messages, caches, recipients, and exported data under applicable conditions.
- Tests can include reception reading profiles outside assigned schedules, analysts exporting identifiable info, service accounts bypassing APIs, sending marketing post-withdrawal, and partners receiving excess health data fields.

</details>

## 17. Design and review checklist

Before granting read, edit, export, or share permissions on personal data:

- [ ] **Purpose is concretely specified**, with an accountable owner and evaluated legal basis/conditions.
- [ ] Purpose links to **data categories, needed fields, actions, and recipients**.
- [ ] **Roles** and **purposes** are distinguished and trusted context checked.
- [ ] Permissions are enforced **at API/service/data-store layers**, not just UI.
- [ ] **Record, field, and scope** filtering exists per workflow.
- [ ] **Export, share, and inference** permissions are reviewed separately from read permissions.
- [ ] Service accounts, jobs, consumers, caches, and analytics tools are covered by policies.
- [ ] New purposes or further data use are **re-evaluated** before opening permissions.
- [ ] State controls exist for **choices, withdrawals, edits/deletions, and ended duties** when appropriate.
- [ ] Separate access/retention policies cover **logs, backups, derived data, and recipient copies**.
- [ ] Privileged access has justification, scope, time limits, and post-use review.
- [ ] Permissions are tested across **different purposes, users, resources, and actions**.
- [ ] Minimal audit logs, abuse detection, and handling workflows exist.
- [ ] Risks to individuals and PIA/DPIA needs are examined in context.

## 18. Terms and key takeaways

| Term | Meaning in this lesson |
| --- | --- |
| **Purpose limitation** | Specifying and limiting processing activities to concrete, explicit, and permitted purposes |
| **Purpose binding** | Binding governed purposes to data, actions, and access conditions |
| **RBAC** | Role-based access control |
| **ABAC** | Making decisions based on attributes of actor, data, action, and context |
| **PBAC** | Access control approach considering processing purpose |
| **PEP / PDP** | Policy Enforcement Point / Policy Decision Point |
| **Least privilege** | Granting only minimum permissions needed for an appropriate task |
| **Data minimization** | Processing only types and amounts of data necessary and proportionate to purpose |
| **Purpose change / secondary use** | Proposing change or further use of data for another purpose, needing separate review |
| **Audit trail** | Evidence of operations or permission decisions, governed as potentially personal data |
| **Privacy by Design** | Embedding purpose limits, permissions, sharing, retention, and rights into initial design |

**Remember:** Asking "**who has permission to read this table?**" is only step one. To protect privacy, follow up with "**what purpose is that person or service executing, which data may they use, to what extent, and under what conditions?**". When a purpose changes or terminates, related policies, data flows, permissions, and copies must be reviewed accordingly.

### Guiding references

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — enterprise-wide privacy risk governance methodology.
- [NIST SP 800-162: Guide to Attribute Based Access Control (ABAC)](https://csrc.nist.gov/pubs/sp/800/162/upd2/final) — reference model for attribute-based access control; verify applicable version when implementing.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — practical authorization checks in apps and APIs.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — example legal framework defining purpose specification and processing limits; applicability depends on jurisdiction.

> **Application note:** This article provides system-design methods and risk identification, and does not presume a legal basis or statutory exception is satisfied. In real deployment, cross-check laws, contracts, internal policies, and obligations on notices, subject rights, sharing, retention, deletion, and impact assessments matching the concrete activity.
