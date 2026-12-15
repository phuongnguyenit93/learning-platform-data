# Control Layers from Policy to Source Code

In digital systems, privacy protection cannot rely solely on promises in a policy or an "Agree" button on the UI. Those commitments must translate into product requirements, architectural decisions, data processing rules, source code behavior, and operational verification evidence. This lesson presents how to connect control layers to protect personal data across its entire lifecycle: defining purposes, limiting collection, providing transparent notices, using and sharing within scope, time-bound retention, fulfilling data subject rights, and deleting data when appropriate.

**Context:** This lesson belongs to the **Privacy Orientation** chapter of module **SECURITY_DATA_PROTECTION_PRIVACY**. The focus is practicing *Privacy by Design* and turning principles into verifiable mechanisms inside products and systems.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish privacy commitments, technical controls, and compliance evidence.
2. Describe the control layers connecting policy to UI, data flows, source code, testing, and operations.
3. Translate a requirement such as "use email only for customer support" into concrete collection, access, sharing, retention, and deletion rules.
4. Identify common breakdown points as data passes through APIs, databases, logs, analytics systems, and third parties.
5. Use a traceability matrix to evaluate whether a privacy commitment is genuinely enforced and monitored.

## 2. Why Multiple Control Layers Are Essential

Suppose a product states: "We only use phone numbers to send delivery notifications." If the API still accepts and stores every field from requests, the analytics service automatically captures the phone number too, logs dump full request payloads, and data has no deletion limit, then a literally accurate notice still fails to protect users.

Similarly, encrypting a database lowers breach risk yet does not answer: **Should this data be collected? Who may use it? For what purpose? How are users informed? When must it be deleted?**

- **Privacy** focuses on the appropriateness and valid grounding of data processing: purpose, scope, transparency, data subject control, and accountability.
- **Information security** protects the confidentiality, integrity, and availability of data via access control, encryption, monitoring, backups, and other measures.
- Both disciplines complement each other. A system can be well secured yet still violate privacy if it over-collects or uses data outside defined purposes.

A strong control typically has three components:

| Component | Question to answer | Example |
| --- | --- | --- |
| Rule | What is permitted, restricted, or mandatory? | "Phone numbers are used only for delivery." |
| Enforcement | How do systems and people prevent invalid behavior? | Analytics services cannot receive phone numbers; APIs expose only minimal data. |
| Evidence | What verifies enforcement and exceptions? | Data contracts, automated tests, sanitized access logs, periodic review records. |

Overall flow:

```mermaid
flowchart TD
    A["Policy and accountability"] --> B["Product requirements and notices"]
    B --> C["Architecture and data-flow design"]
    C --> D["Data schemas and access controls"]
    D --> E["Source code and deployment config"]
    E --> F["Testing, reviews, and release gates"]
    F --> G["Monitoring, retention, deletion, and request handling"]
    G -. "Feedback, incidents, purpose changes" .-> A
```

A failure in one layer can cascade across multiple others. Therefore, every critical requirement needs a corresponding **owner**, **enforcement point**, and **verification method**.

## 3. Map of Privacy Control Layers

| Layer | Central question | Control examples | Expected evidence |
| --- | --- | --- | --- |
| 1. Policy and governance | Why does the organization process data? Who is accountable? | Data processing policies, role assignments, exception management | Approved policies, records of processing activities, risk treatment decisions |
| 2. Product and experience | Are users clearly informed and given appropriate choices? | Contextual notices, privacy settings, restrictive defaults | Product specs, UI designs, acceptance criteria |
| 3. Architecture and integrations | Where does data go, through which systems and organizations? | Data-flow diagrams, trust boundaries, third-party controls | Data-flow diagrams, service and recipient registers |
| 4. Data and access rights | Which fields are collected, used, shared, and retained? | Classification, allowlists, role/purpose permissions, retention limits | Data catalogs, schemas, permission matrices, retention rules |
| 5. Source code and config | Are rules enforced at runtime? | AuthN/AuthZ, field filtering, log scrubbing, deletion queues | Source code, configurations, unit and integration tests |
| 6. QA and release | Do changes exceed approved processing scope? | Design reviews, data contract checks, regression testing | CI results, review notes, release approvals |
| 7. Operations and monitoring | Does privacy remain protected post-deployment? | Anomaly access alerts, request handling, deletion audits, vendor reviews | Appropriate audit trails, deletion reports, metrics, incident records |

These layers are not necessarily seven separate org teams. They describe **seven places where a privacy requirement can be enforced or fail**.

## 4. Policy Layer: From Principles to Actionable Rules

### 4.1. Define Purpose Before Defining Data

Each processing activity should have a minimal specification:

- **Purpose:** what outcome is needed for users or legitimate organizational operations?
- **Data categories:** which fields are genuinely required to achieve that purpose?
- **Processing basis:** valid grounds under context and applicable rules; never assume every activity relies on consent.
- **Data subjects and sources:** whose data is it, and where is it obtained?
- **Recipients:** which internal teams, external services, or partners need access?
- **Retention period and trigger:** how long kept, why, and when reviewed or deleted?
- **User rights and requests:** how requests are received, verified, and processed appropriately.
- **Owner and evidence:** who approves scope, and who verifies execution?

Example specification for a support feature:

| Attribute | Illustrative rule |
| --- | --- |
| Purpose | Reply to resolve customer support inquiries |
| Necessary data | Email and inquiry content; system-generated ticket ID |
| Unneeded for this purpose | Date of birth, continuous location, phone contact list |
| Accessors | Authorized support team; processor acting on behalf if assessed and properly governed |
| Out-of-purpose sharing | Do not automatically add email to marketing systems |
| Retention | Duration per approved policy; afterward delete or anonymize appropriately |
| Owner | Product owner and relevant data governance unit |

**Note:** Specific durations, processing bases, and record retention cases depend on applicable regulations and business obligations. Do not treat illustrative durations in learning materials as mandatory rules.

### 4.2. Turn Principles into Testable Requirements

A statement like "we respect privacy" is too broad to test. Translate it into criteria such as:

1. The form asks only for email and support message; fields outside the allowlist are not written to the support store.
2. The form notice states clearly that data serves support requests, links to full info, and indicates contact channels.
3. Users with marketing roles cannot query support data merely because they hold internal accounts.
4. Data is not forwarded to analytics platforms without reviewing purpose, basis, and safeguards.
5. Mechanisms exist to enforce retention rules, fulfill valid requests, and produce verification evidence.

This is the bridge from **policy** to **specifications and tests**.

### 4.3. Accountability and Exceptions

A practical role-assignment model:

| Role | Typical responsibility |
| --- | --- |
| Product owner | Articulate purpose and data needs; ensure transparent UX |
| Data / business owner | Define who needs access, retention limits, and accuracy of processing rules |
| Architects and engineers | Design data boundaries; enforce controls in APIs, jobs, and integrations |
| Information security | Assess security controls, monitoring, and incident response |
| Legal / privacy lead | Advise on basis, obligations, data subject requests, and contextual impact assessments |
| QA / operations | Verify real flows, monitor deletion, access, and exception handling |

Exceptions such as "temporarily keep data longer to resolve a dispute" require **justification, scope, approver, review date, and access restriction mechanisms**. Never let exceptions turn into indefinite retention.

## 5. Product Layer: Privacy by Design and Privacy by Default

*Privacy by Design* requires asking privacy questions as soon as a feature is conceived. *Privacy by Default* ensures default configurations process only data needed for the immediate purpose, rather than expecting users to hunt through settings to curb collection.

Design choices to evaluate:

| Scenario | Preferred design | Review warning sign |
| --- | --- | --- |
| Account registration | Ask only for fields needed to create and run accounts | Asking for birth date, home address, or contacts without justification |
| Enabling location features | Request permission when the user triggers the feature; explain accuracy and duration | Capturing continuous precise GPS as soon as the app opens |
| Marketing notifications | Separate marketing choice from mandatory flow; record choice when needed | Bundling marketing consent into the single Continue button |
| Profile visibility | Restrict viewers and public fields by default | Making entire profiles public upon creation |
| Data export | Explain scope and verify requester | Returning another user's data due to overly broad joins |

A transparent notice typically helps users understand **who** processes, **what data**, **why**, **with whom it is shared**, **how long or by what criteria it is retained**, **rights and contact methods**, tailored to specific legal duties. Short contextual notices at collection points can link to full content. Good UI cannot compensate for improper backend processing, yet gives users timely information.

To minimize collection, ask sequentially: Can the goal be met **without personal data**? Can aggregated data work? Can processing stay on-device? Can collection wait until the user actively requests the feature? Can an approximate region replace exact coordinates?

## 6. Architecture Layer: Tracing Data End-to-End

Privacy architecture begins with a **data-flow diagram** (DFD) showing data sources, processing points, storage, sharing destinations, and system boundaries. Looking only at the primary database is insufficient: data can also appear in CDNs, caches, logs, backups, queues, data lakes, customer support tools, or service providers.

Example support request flow:

```mermaid
flowchart LR
    U["User"] -->|"Email + message"| W["Web form"]
    W --> API["Support API"]
    API --> V["Input validation / allowlist"]
    V --> DB[("Support ticket store")]
    V --> Q["Notification queue"]
    Q --> M["Email delivery service"]
    DB --> A["Authorized support agent"]
    DB --> R["Retention and deletion job"]
    API -. "Ticket ID / status only" .-> L["Logs and monitoring"]
```

When reviewing the diagram, answer:

1. On each edge, **which data fields** are transmitted and **which purpose** authorizes that transfer?
2. Which organization or vendor owns each node, in which environment/processing region does it reside, and who is accountable?
3. Where are trust boundaries (browser → API, internal service → third party, production → analytics)?
4. Is personal data duplicated through events, logs, backups, or debugging tools?
5. If a user submits a valid rights request or a record expires, which locations must be updated?

### 6.1. Integration and Sharing Controls

Data sharing must align with approved purpose and scope. Before enabling an integration, verify:

- Which fields does the recipient need, and can identifiers or aggregated stats replace raw fields?
- Does the recipient act on instruction or use data for its own purposes? What are corresponding responsibilities and agreements?
- Where is data stored, to whom is it forwarded, and for how long is it kept?
- Are API keys, permissions, network limits, logging, audits, and incident controls in place?
- How will corrections, deletions, consent revocations, or preference updates propagate to the recipient?

**Transport security** is necessary, yet insufficient to legitimize improper sharing.

### 6.2. Data Catalog and Classification

Each field can carry metadata: name, meaning, sensitivity level, owner, usage purpose, source, recipients, retention limit, access rights, and deletion procedure. Classification helps pick proportionate controls; for example, email is personal data even when routinely used in business, whereas precise location or health info may entail higher risk.

## 7. Data Layer: Collection, Access, Retention, and Deletion

### 7.1. Pass Only Minimal Data Across Each Boundary

**Data minimization** does not apply solely to forms. An API might accept three needed fields, yet query the entire user record and forward everything to another job. Limit data **collected**, **read from storage**, **transmitted**, **displayed**, **logged**, and **retained**.

Prioritize these techniques:

- **Field allowlists:** accept and map only explicitly defined fields; never write raw input objects straight into the database.
- **Query/response projections:** select exact columns and rows; avoid returning full objects containing out-of-purpose data.
- **Data domain separation:** avoid a monolithic "user profile" store freely queried by every service.
- **Pseudonymization:** replace direct identifiers with tokens/codes when appropriate; data can still be personal data if re-linkable.
- **Anonymization:** reduce identifiability appropriately for the goal and re-identification risk; never call data anonymous simply because names were removed.

### 7.2. Access Control by Role, Resource, and Purpose

Having system access does not grant staff access to all data. Authorization should simultaneously check:

- **Who:** identity and role of the requesting user/service.
- **What:** target record, data fields, and intended action.
- **Why:** permitted business workflow and purpose; whether extra confirmation is needed.
- **Under what conditions:** session context, environment, special support situations, and time limits.

For example, support reads tickets assigned to them; analytics receives daily ticket counts; marketing does not automatically use emails from tickets. Privileged access must be controlled, logged, and reviewed.

### 7.3. Retention and Deletion as a Data Journey

A "delete upon expiration" policy must have an executable mechanism:

1. Assign data category, retention start point, and approved retention rule.
2. Identify copies in primary stores, search indexes, caches, queues, exports, analytics tools, and partners.
3. Design expiration jobs, event-driven deletion, or de-identification mechanisms suited to each location.
4. Log outcomes and handle failures safely for retries (*idempotent*).
5. Define backup handling, rules for restoring deleted data, and valid legal holds.
6. Audit overdue records and failed deletion jobs periodically.

Immediate physical deletion is not always feasible across every copy, yet design must clearly state how usage is restricted, timing, and removal method; exceptions require valid grounds. Deleting one row in the primary database does not resolve all copies.

### 7.4. Data Subject Rights

Depending on context and applicable regulations, rights may involve information, access, rectification, erasure, objection/restriction of certain processing, or other requests. Systems should have intake channels and a workflow:

```mermaid
flowchart LR
    A["Receive request"] --> B["Verify identity / authority"]
    B --> C["Identify relevant data and obligations"]
    C --> D{"Grounds to fulfill?"}
    D -->|Yes| E["Execute across relevant systems / recipients"]
    D -->|No or limited| F["Assess, explain, and respond"]
    E --> G["Verify outcome, log, and respond"]
    F --> G
```

Do not build a blind "delete all" API ignoring retention obligations, data integrity, or requester verification. Equally, do not use vague technical excuses to stall indefinitely. Processing timelines and conditions must follow applicable practical requirements.

## 8. Source Code Layer: Turning Requirements into Technical Guardrails

Source code is where rules execute on every request and event. The TypeScript example below illustrates an API accepting only fields needed for customer support and excluding personal contents from logs.

```ts
type SupportTicket = {
  id: string;
  email: string;
  message: string;
  purpose: "customer_support";
  createdAt: Date;
};

function parseSupportInput(body: unknown): {
  email: string;
  message: string;
} {
  if (typeof body !== "object" || body === null) {
    throw new Error("Invalid request");
  }

  const value = body as Record<string, unknown>;
  if (
    typeof value.email !== "string" ||
    typeof value.message !== "string" ||
    !value.email.trim() ||
    !value.message.trim()
  ) {
    throw new Error("Invalid request");
  }

  // Explicit mapping: do not copy the entire request body into storage.
  return {
    email: value.email.trim(),
    message: value.message.trim(),
  };
}

async function createSupportTicket(body: unknown): Promise<string> {
  const input = parseSupportInput(body);
  const ticket: SupportTicket = {
    id: crypto.randomUUID(),
    email: input.email,
    message: input.message,
    purpose: "customer_support",
    createdAt: new Date(),
  };

  await supportRepository.insert(ticket);
  // Keep logs operational; do not log email, message, or raw body.
  logger.info("support_ticket_created", { ticketId: ticket.id });
  return ticket.id;
}
```

This is **illustrative collection-minimization code**, not a complete production API. Real systems still require business authN/authZ, abuse protection, payload size limits, email validation, storage protection, retention rules, error handling, and log protection across framework/gateway layers. The example's value lies in ensuring out-of-purpose fields cannot flow straight from requests into datastores via object copying.

Additional enforcement points:

| Code point | Required guardrail | Mistake to avoid |
| --- | --- | --- |
| API request | Structural validation, allowlist, size limits | Writing `request.body` straight to the database |
| Database query | Scope by user/permission and select needed columns | `SELECT *` and returning full results |
| API response | DTO containing only data caller may view | Returning internal fields or other users' identifiers |
| Event/message | Purpose-specific schema avoiding excess data | Publishing full user objects onto event buses |
| Log/tracing | Minimal event logging, mask or strip personal data | Logging payloads, tokens, emails, ticket contents |
| Analytics | Aggregate/de-identify when sufficient for goals | Sending full emails or phone numbers by default |
| Retention job | Accurate cutoff calculation, idempotent deletion, failure tracking | Deleting only primary table while skipping indexes/caches |

**Crucial distinction:** removing or hiding a field in the UI does not ensure data was not sent to the backend; hiding a button in UI does not replace server-side authorization checks. Mandatory controls must live at trusted data boundaries.

### 8.1. Tying Policy to Data Contracts

Each API/event can explicitly declare: purpose, minimal field schema, authorized callers, destinations, retention period, and data classification. When a pull request adds `birthDate` to the `SupportTicketCreated` event, that change must trigger the questions: does support require birth date, who approved it, and who will receive the new field? Thus code review focuses on **data-flow changes**, not just syntax correctness.

### 8.2. Backend Authorization Controls

Authorization logic example:

```ts
function canReadTicket(actor: Actor, ticket: SupportTicket): boolean {
  return actor.active
    && actor.role === "support_agent"
    && actor.assignedTicketIds.includes(ticket.id);
}

async function getTicket(actor: Actor, ticketId: string) {
  const ticket = await supportRepository.findById(ticketId);
  if (!ticket || !canReadTicket(actor, ticket)) {
    throw new NotFoundOrForbiddenError();
  }
  return { id: ticket.id, email: ticket.email, message: ticket.message };
}
```

This example assumes `Actor`, repository, and exception types are already defined in the application. In practice, favor centralized authorization mechanisms and scoped queries at the data layer, especially for paginated lists or large record volumes. The aim is enforcing permissions on **every requested resource**, even when users alter URLs or IDs directly.

## 9. Testing and Release Layer: Verifying Commitments Hold

Privacy testing must cover both "allowed" and "disallowed" scenarios, for example:

| Requirement | Useful test | Expected outcome |
| --- | --- | --- |
| Minimal collection | Send JSON with extra `phoneNumber` outside schema | Extra field is stripped or request rejected; absent from storage |
| Resource-level authorization | Agent A requests ticket assigned only to Agent B | Server rejects without revealing content |
| Minimal logging | Create ticket with synthetic email and sensitive message | Logs contain none of the synthetic test values |
| Scoped sharing | Inspect events sent to analytics | Payload contains only approved fields |
| Valid request handling | Submit update/deletion requests across record states | System applies proper workflow and logs valid exceptions |
| Retention | Seed expired records and trigger job | Linked stores processed; failures recorded for retry |

A release workflow can embed these items into its *Definition of Done*:

1. Specification states purpose, needed data, and recipients; changes reviewed by appropriate owners.
2. Data flows, API/event schemas, and access matrices are updated when processing scope shifts.
3. Functional and authorization tests include negative cases; logs verified free of data leaks.
4. Retention/deletion jobs and rights workflows have owners, monitoring, and failure recovery plans.
5. High-risk changes received impact assessments prior to release.

CI can automate schema checks, alert on adding personal fields to events, scan for secrets, run permission tests, and validate configs. **Automation helps detect drift; it does not replace defining purposes and assessing data necessity.**

## 10. Operations Layer: Keeping Controls Effective Post-Deployment

Privacy can erode over time as systems add integrations, staff change roles, deletion jobs break, or data is replicated for analytics. Operations must monitor actionable signals:

- **Access permissions:** active privileged grants, out-of-pattern access, unused service accounts, last access review date.
- **Retention:** overdue record counts, deletion job success/failure counts, age of unresolved backlog errors, status of linked replicas.
- **Data subject requests:** open requests, verification status, resolution outcomes, and cases requiring exception review.
- **Integrations:** data recipients, outbound fields, schema changes, contract/assessment currency.
- **Incidents:** data exposure risks, affected scope, containment, remediation, and notifications per applicable duties.

Logs serving as evidence must also obey data minimization: favor event IDs, resource IDs, roles, and timestamps; control who reads logs, log retention periods, and linkable identifiers. Never collect excessive personal data merely to "prove privacy was protected."

When drift is detected (e.g., a deletion job stops running), assign an owner to clear backlogs, assess impact, fix root causes, and add checks to prevent recurrence.

## 11. Privacy Impact Assessment When Scope Changes

Before a new feature or major change, conduct a **privacy impact assessment** (PIA; exact formal requirements depend on applicable regulations). This spots risks before they become collected data.

Signals calling for thorough review include: collecting sensitive data, large-scale location/behavior tracking, combining multiple data sources, user profiling, automated models with significant impact, sharing with new recipients, or expanding cross-border flows.

Practical workflow:

1. **Describe the change:** purpose, expected value, data subject groups, and involved systems.
2. **Map flows:** fields, sources, storage points, recipients, access, retention periods.
3. **Assess necessity:** is there a lower-data approach or more restrictive default design?
4. **Analyze risks:** out-of-purpose use, disclosure, re-identification, loss of control, incomplete deletion, harm to users.
5. **Mitigate:** update UX, schemas, permissions, architecture, contracts, retention rules, and verification plans.
6. **Identify residual risks and approve:** record decisions, accountability, launch conditions, and re-evaluation date.

Not every product needs the same PIA complexity; assessment depth must match data, scale, and risk.

## 12. Cross-Layer Scenario: Class Reminder Feature

A learning platform wants to remind learners before sessions. The product team proposes collecting phone numbers, precise locations, and pushing full learner profiles into the notification service for "easy future expansion."

Start from the **true purpose**: send timely reminders to learners via their chosen channel. Sufficient data may just be learner ID, session schedule, their chosen contact channel, and info needed to send the notice. Precise location is unrelated to standard class reminders; the full profile is unnecessary.

Trace one requirement across layers:

| Layer | Decision for reminder feature | Verification point |
| --- | --- | --- |
| Policy | Process info solely for reminders, within defined scope and basis | Approved purpose and scope record |
| Product | Let users pick channel; explain data used for reminders; honor preference changes | UX specs and behavioral tests |
| Architecture | Reminder service receives schedule and contact info for chosen channel; no location | DFD and per-flow field lists |
| Data | Separate learning profile from contact data; grant duty-scoped permissions only | Schema and permission matrix |
| Source code | `ReminderRequested` event uses minimal payload; no full learner object | Contract tests, code review, log samples |
| Operations | Handle preference changes, queued notices, valid requests, and data retention limits | Processing reports, queue errors, execution audit trail |

Suppose three months later marketing wants to use phone numbers from reminders to promote new courses. Even though the data already exists, this is a **different purpose** requiring separate assessment of basis, notice, user choice, recipients, usage limits, and enforcement. "Having technical access" does not mean "permitted to use for a new purpose."

## 13. Traceability Matrix: Linking Policy to Code and Evidence

In real projects, a compact table prevents drift between documentation and implementation:

| ID | Commitment / requirement | Enforcement point | Verification | Owner |
| --- | --- | --- | --- | --- |
| PRIV-01 | Collect only fields needed for support | Form, API DTO, repository | Test that non-allowlisted fields are not persisted | Product + Backend |
| PRIV-02 | Do not share support data with marketing | Event schema, export permissions | Contract tests and integration reviews | Architecture + Data owner |
| PRIV-03 | Only assigned agents view tickets | API authorization, scoped queries | Test accessing another agent's ticket | Backend + Security |
| PRIV-04 | Expired data is handled | Retention policy, scheduler, replica actions | Overdue reports and job execution logs | Data owner + Operations |
| PRIV-05 | Users have an appropriate rights channel | Intake UX, workflow, handler permissions | End-to-end request tests and outcome confirmation | Product + Privacy |

When adding a new data source, API field, or recipient, update the corresponding row. If an **enforcement point** or **verification** cannot be identified, the requirement risks remaining an empty promise.

## 14. Common Anti-Patterns

| Anti-pattern | Privacy risk | Fix |
| --- | --- | --- |
| "Collect first, find a purpose later" | Over-collection, hard to justify usage | Lock purpose and required fields before implementation |
| "Our terms already cover every feature" | New purposes go unassessed | Revisit basis, transparency, and choice when processing changes |
| "Encryption is enough" | Data can still be accessed or misused out of purpose | Pair encryption with collection limits, permissions, and retention caps |
| "Backend accepts all, frontend strips fields" | Excess data still traverses infrastructure and logs | Enforce allowlists and controls at APIs/events |
| "Deleting a database row deletes everything" | Copies remain in caches, indexes, exports, backups, partners | Manage lifecycle across the entire data flow |
| "Anonymize by dropping names" | Re-identification via other IDs/attributes | Assess linkability and re-identification |
| "Check only at launch" | Changes and integrations erode controls | Review on purpose changes, in CI, and via operational monitoring |

## 15. Checklist for Designing or Reviewing a Feature

Check off each item only with **concrete evidence**, not verbal assurances:

- [ ] Processing purpose and appropriate basis are defined, with an accountable owner.
- [ ] Every data field has a necessity rationale; lower-data alternatives were considered.
- [ ] Notices, choices, and default settings align with actual processing.
- [ ] Flows are mapped across APIs, datastores, logs, analytics, queues, backups, and relevant third parties.
- [ ] Access policies enforce proper roles, resources, and purposes.
- [ ] API/event/response schemas restrict fields; source code avoids writing raw payloads to logs.
- [ ] Retention rules, deletion/de-identification mechanisms, and replica handling exist.
- [ ] Workflows exist to receive, verify, fulfill, and respond to valid data subject requests.
- [ ] Major changes undergo risk assessment; privacy tests run before release.
- [ ] Owners are assigned to track exceptions, deletion failures, integration changes, and periodic reviews.

### Self-Check Questions

1. Why can a system encrypting all data still violate data minimization?
2. If policy states "support data is not shared with marketing," which data paths beyond the primary database table would you inspect?
3. A deletion job reports "success," yet the search index still holds old emails. Which layers need added controls and what evidence would catch this bug?
4. A pull request adds `phoneNumber` to an event payload. What questions must be asked before approving?
5. Why are system access permissions and permission to use data for a new purpose two separate issues?

**Practice exercise:** Pick an existing feature and draw a DFD containing at least the data source, API, primary store, logs, and one integration. Write three concrete privacy requirements, then identify for each: the enforcement location in code/config, the verification test, and the operational owner. For items lacking evidence, log them as remediation tasks with owners and completion criteria.

## 16. Key Takeaways

Privacy emerges from many small yet tightly linked decisions. Policy defines **why** data is processed; product explains and provides appropriate choices; architecture shows **where data goes**; schemas and code limit **what is collected and who uses it**; testing and operations generate evidence that **rules remain enforced**. For every critical commitment, always verify all three parts: **clear rule → enforcement where data flows → verifiable outcome**.
