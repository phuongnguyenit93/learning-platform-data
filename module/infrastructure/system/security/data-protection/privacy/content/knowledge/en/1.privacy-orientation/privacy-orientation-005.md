# Principles for Building Privacy-Respecting Systems

> **Chapter:** Privacy Orientation  
> **Scope:** Protecting privacy across the entire personal data lifecycle: purpose specification, collection minimization, transparent notice, fulfilling data subject rights, Privacy by Design, sharing governance, retention, deletion, and privacy impact assessment.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why privacy must be treated as a product and system design requirement rather than merely a policy notice.
2. Apply the principles of **purpose limitation, data minimization, transparency, user control, storage limitation, and accountability** to technical decisions.
3. Identify personal data and trace data flows through system components, including logs, backups, and external vendors.
4. Design verifiable workflows for collecting, sharing, accessing, rectifying, and deleting data.
5. Recognize when to conduct a privacy impact assessment and how to translate risks into concrete technical requirements.

## 1. What Is a Privacy-Respecting System?

A privacy-respecting system enables an organization to fulfill a **clear, appropriate purpose** while limiting the collection, use, disclosure, and retention of information about people. Users can understand how their data is processed and exercise corresponding rights; operations teams can explain, substantiate, and adjust that processing.

**Personal data** is not only full names, phone numbers, addresses, or ID numbers. Depending on context, it also includes account IDs, device identifiers, IP addresses, locations, behavioral histories, and inferences or combinations of data that can identify or contact a person. Data that has been encrypted or replaced with identifier codes can still be personal data if it remains linkable back to the subject.

Privacy and information security are closely related yet not identical:

| Question | Information security | Privacy |
| --- | --- | --- |
| Focus | Prevent unauthorized access, alteration, destruction, or disclosure | Ensure personal data is processed purposefully, necessarily, fairly, and accountably |
| Problem example | An attacker steals the database | A business collects date of birth even though the feature does not need it, then uses it for ads outside disclosed purposes |
| Typical measures | Access controls, encryption, backups, monitoring | Field reduction, purpose limitation, appropriate choices, retention limits, rights execution mechanisms |

A well-encrypted system that covertly collects excessive data can still violate privacy. Conversely, a data-minimizing design without access protection also falls short of requirements.

**Opening scenario:** A conference ticket registration app only needs an email address to send the ticket. If the form asks by default for date of birth, phone number, home address, and opts users into marketing, the development team must justify the necessity of each field. Being able to collect data does not mean you should collect it.

## 2. Core Principles

The principles below form a decision framework for product, architecture, UI, and operations. Specific legal requirements may vary by country, industry, organizational role, and data type.

| Principle | Question to answer | Typical design decision |
| --- | --- | --- |
| **Specific, valid purpose** | Why is this data processed? Is there an appropriate processing basis? | State purpose explicitly per field group; do not silently reuse for new purposes |
| **Necessity and proportionality** | Can the goal be met with less data or a less intrusive method? | Ask only for email to deliver tickets; do not mandate date of birth |
| **Use limitation** | Which activities is the data used for? | Separate transactional data from marketing data |
| **Understandable transparency** | Do users know what happens to their data? | Short notice right at collection points, paired with a detailed policy |
| **Privacy by default** | If users take no action, does the system curb unnecessary processing? | Turn off public sharing or optional marketing by default |
| **Quality and accuracy** | Could inaccurate data harm the subject? | Enable updating details and correcting errors in dependent systems |
| **Storage limitation** | When is data no longer needed and how is it deleted or handled next? | Set durations by purpose and scheduled deletion jobs |
| **Security and integrity** | Who can access data, and how? | Least privilege, encryption in transit/at rest, omit sensitive data from logs |
| **Rights and control** | Can subjects request access, correction, deletion, objection, or withdraw consent where applicable? | Build intake, verification, execution, and response workflows |
| **Accountability** | Is there evidence the system operates as committed? | Processing purpose register, appropriate action logs, test results, and risk assessment records |

### 2.1. Define Purpose Before Collection

Do not start from the list of fields a database *can* store. Follow this chain:

**User need → processing purpose → minimal data → manner of use → permitted recipients → end trigger → deletion method.**

For instance, to send a conference registration confirmation, email is potentially necessary data. Sending promotional newsletters is a different purpose that must be described and handled separately under an appropriate basis. Never infer that users consented to promotional emails merely because they registered for a conference.

A purpose written as "improve experience" is usually too vague to drive decisions. Make it concrete: "measure checkout error rates by device type using aggregated data containing no account identifiers." When purposes change, re-evaluate processing basis, notice, data scope, and related controls before rollout.

### 2.2. Minimize Collection and Linkability

Minimization is more than removing a few form inputs. It also includes:

- **Attribute reduction:** store age brackets when only age distribution stats are needed, instead of full dates of birth.
- **Precision reduction:** store city instead of GPS coordinates when only selecting a service region.
- **Frequency and duration reduction:** avoid continuous location tracking when the feature only needs location at the moment a user actively searches.
- **Copy reduction:** avoid pushing raw form payloads into analytics systems, error trackers, or logs.
- **Linkability reduction:** use purpose-specific or partner-specific identifiers if a universal identifier is not genuinely needed.

Before adding a data field, ask: "If this field did not exist, would the core feature still work? Is there a lower-data solution? Who is responsible for deleting it later?"

### 2.3. Transparency and Meaningful Choice

An effective notice answers at minimum: **what is collected, for what purpose, who receives it, how long or by what criteria it is kept, what users can do, and whom to contact**. Deliver key information right where processing arises; a longer policy can be linked for full details.

Do not bundle marketing preferences into transaction confirmation buttons; do not use pre-checked boxes for optional consent; do not design UIs that make refusing or withdrawing choice unreasonably harder. **Consent is one possible processing basis in certain contexts, not the default answer for every activity.** When relying on consent, manage scope, evidence, and corresponding withdrawal; when relying on another basis, still ensure transparency and related rights.

## 3. Privacy by Design and Privacy by Default

**Privacy by Design** integrates privacy into requirements and architecture from feature inception through development, deployment, and retirement. **Privacy by Default** is an initial configuration state restricting processing beyond what is necessary for the feature chosen by the user.

Apply them across these layers:

| Layer | Concrete practice | Verification criterion |
| --- | --- | --- |
| Product | List purposes and mandatory/optional fields; allow declining secondary features | Users still complete core functions when declining marketing |
| UX | Timely notices; clear choices; privacy settings not buried deep | Test users understand how data will be used |
| API | Accept allowlisted fields only, reject unexpected input; limit response fields | API does not return phone number when UI only needs display name |
| Data | Separate purposes, limit copies, scope access by need | Every data category has an owner, purpose, and retention policy |
| Operations | Mask personal info in logs; time-bound access grants; monitor access | Support staff cannot arbitrarily query all customers |
| Integrations | Restrict shared fields, partners, purposes, and duration | Can state exactly which data each partner receives and why |
| End of lifecycle | Deletion schedules, backup handling, and downstream system workflows | Evidence exists that deletion jobs ran and failures were handled |

You do not need to wait for a complete system to do this. In every feature spec or pull request, add a short section: "New personal data? Purpose? Recipients? Retention? Impact on user rights?" If answers change, assess impact before release.

## 4. Designing Across the Entire Personal Data Lifecycle

Privacy can be impacted at any step, including after data leaves the primary database.

| Stage | Common risk | Required control |
| --- | --- | --- |
| **Planning** | Unclear purpose; hoarding data "for later" | Data map, purpose, processing basis, owner, and necessity review |
| **Collection** | Forms ask too much; SDKs auto-collect identifiers | Minimal fields, notice at collection, SDK config, privacy-protective defaults |
| **Transit and storage** | Insecure connections; uncontrolled data replication | TLS, appropriate storage encryption, access controls, environment isolation, copy controls |
| **Use and analytics** | Out-of-purpose use; staff viewing beyond permissions | Role- and attribute-based access, aggregated queries, access audits, purpose limits |
| **Sharing** | Sending full profiles to a vendor needing only one field | Recipient contracts and controls, data-flow diagrams, minimal field lists |
| **Retention** | Data persists indefinitely in DBs, logs, caches, analytics stores | Category-based retention policies, automation, and exception tracking |
| **Deletion/stop processing** | Deleting primary record while copies or partners remain | Scoped deletion, downstream system handling, backup governance, action logs |
| **Continuous verification** | Controls only accurate at launch time | Periodic reviews, rights testing, config checks, and incident monitoring |

To govern the lifecycle, teams should maintain a **data inventory/data flow map** with minimum attributes: data category, source, purpose, processing basis, storage systems, authorized access groups, recipients, destination countries/regions where relevant, retention period, deletion mechanism, and accountable owner.

For example, if `email` enters the transactional database, mail queue, email provider, analytics warehouse, and customer support system, the deletion policy must explain what happens at **every point**. Architecture diagrams must always include logs, caches, backups, and external services when they actually hold or process personal data.

## 5. Example: Designing a Conference Registration System

**Context:** Users register for an event, receive tickets via email, and may opt into a newsletter. The system needs to validate tickets, handle support requests, and then delete data that is no longer needed.

### 5.1. Separate Purposes and Data

| Function | Data to consider | Applicable principle |
| --- | --- | --- |
| Ticket delivery | Event ID, email, registration ID | Use strictly for confirming, sending, and validating tickets |
| **Optional** newsletter | Email, status, and consent evidence when consent is the basis | Separate from ticket processing; unsubscribed by default |
| Attendance count reports | Total registrations, redeemed ticket counts per event | Prefer aggregated metrics over exporting individual lists |
| Registrant support | Registration ID and contact info needed per ticket | Only assigned staff access during handling window |
| Reconciliation or valid retention duties | Data genuinely required for separate obligations | Isolate scope, permissions, and duration from event operations data |

**Illustrative duration:** Suppose the team determines registration data can be deleted **90 days after the event ends**, as that window suffices to handle support inquiries in this scenario. The 90-day figure is purely an example assumption, **not a legally mandated period**. Actual retention must be grounded in purpose, valid business requirements, laws, and corresponding retention duties.

### 5.2. Purpose-Bounded Data Flow

```mermaid
flowchart LR
    U[Registrant] -->|Email and event ID| API[Registration API]
    API --> DB[(Registration & ticket store)]
    DB -->|Minimal email and ticket| MAIL[Mail delivery vendor]
    DB -->|Aggregated metrics| STAT[Event analytics]
    U -->|Separate newsletter opt-in| OPT[Marketing preference manager]
    OPT -->|Only when appropriate| MKT[Newsletter service]
    SCHED[Retention scheduler] --> DB
    REQUEST[Data subject request] --> RIGHTS[Rights fulfillment workflow]
    RIGHTS --> DB
    RIGHTS --> OPT
    RIGHTS --> MAIL
```

The diagram shows the logical flow; a real deployment must document flows into logs, caches, backups, and support systems if present. Sending emails via an external provider is an external sharing/processing activity that must be governed for purpose, data, duration, and accountability.

### 5.3. Accept Only Needed Fields at the API

TypeScript example illustrating an *allowlist* of fields permitted for processing. Code is simplified and omits full authentication, format validation, abuse prevention, and error handling:

```ts
type RegistrationInput = {
  eventId: string;
  email: string;
  newsletterOptIn?: boolean;
};

async function register(input: RegistrationInput) {
  // Select only fields serving registration; do not spread the entire input.
  const ticket = await ticketRepository.create({
    eventId: input.eventId,
    email: normalizeEmail(input.email),
  });

  // Newsletter is an independent flow; record appropriate evidence when relying on consent.
  if (input.newsletterOptIn === true) {
    await newsletterService.recordChoice({
      email: normalizeEmail(input.email),
      source: "event_registration",
      choice: "opt_in",
    });
  }

  // Log transaction IDs; avoid logging email or full request body.
  logger.info("registration_created", {
    eventId: input.eventId,
    registrationId: ticket.id,
  });

  return { registrationId: ticket.id };
}
```

`newsletterOptIn` must not be pre-checked in the UI. In production, recording choices must capture notice copy version, timestamp, and required evidence metadata; changing or withdrawing choice must be supported per the applicable processing basis. Registration IDs in logs also require protection since they can link to individuals via other systems.

### 5.4. Policy-Driven Deletion with Managed Exceptions

One implementation approach computes `retention_until` at creation or when the event concludes. A scheduled job selects expired records free of retention obligations:

```sql
-- PostgreSQL example; retention_until is computed per policy.
DELETE FROM event_registration
WHERE retention_until <= NOW()
  AND legal_hold IS FALSE;
```

In production systems, operations require batching/transactions, error controls, safe retries, volume monitoring, synchronization with linked data, and avoiding deleting records under retention holds. **Deleting from the primary table does not mean deleting everywhere**: handle analytics warehouses, search indexes, caches, exported copies, partners, and backup lifecycles. For backups that cannot safely be edited directly, establish reasonable expiration windows and ensure deleted data is not restored into live systems without re-applying deletion requests.

## 6. Organizing Data Subject Rights

Depending on applicable regulations and processing bases, data subjects may have rights to be informed, access, receive copies, rectify, request erasure, object to or restrict processing, and withdraw consent. Not all rights are absolute in all circumstances; the system must identify scope, valid exceptions, and resolution deadlines under relevant rules.

A rights execution workflow can span six steps:

1. **Intake:** an easy-to-find in-account form or support channel; issue a request tracking ID.
2. **Proportionate verification:** confirm the requester is entitled to the data without demanding sensitive ID documents by default if account-level verification is sufficiently trustworthy.
3. **Scoping:** locate relevant records, processing purposes, dependent systems, and valid retention obligations.
4. **Execution:** update, export, restrict, delete, or adjust preferences per review outcomes; forward requests to relevant processors when needed.
5. **Response:** inform the requester of outcomes, unfulfilled portions, and valid reasons within applicable deadlines.
6. **Minimal evidence logging:** keep request ID, action, timestamp, and status sufficient for accountability; avoid storing redundant personal content in the tracking tool.

Specifically, **withdrawing newsletter consent** should stop subsequent mailings for that purpose; it does not necessarily erase transactional data still required to deliver tickets or meet other obligations. **Deletion requests** must be assessed per purpose and per data store. If grounds remain requiring partial retention, restrict purpose, access permissions, duration, and explain appropriately.

### What to Test

- User updates email: which info must update in the ticketing delivery system, and which old info must be deleted?
- User opts out of newsletter: how do upcoming sends, queued jobs, and the mail vendor handle the updated state?
- User requests deletion: does the system miss caches, queues, search indexes, export files, and joined tables?
- User requests data export: could the response accidentally include info of other people in the same order, group, or event?

## 7. Governing Sharing and External Vendors

Data sharing is a design decision, not just an API call. Before connecting analytics, customer support, email delivery, or storage services, answer:

- **Who** is the recipient, and do they determine processing purposes or act on instruction? What are each party's responsibilities?
- **What data** truly needs transmission? Can reference IDs, statistics, or reduced-granularity values be sent instead?
- **For what use**, and are they allowed to use it for model training, advertising, profile enrichment, or onward sharing?
- **Where and how long** is data stored, are there sub-processors or cross-border transfers, and what legal obligations apply?
- **How do we control** access rights, incidents, audits, contract termination, and data deletion/return?

Contracts, technical configurations, and verifiability must align. For instance, a purpose-limiting contract is insufficient if an SDK still collects advertising IDs outside approved scope. Inspect SDK permissions, outbound network fields, and vendor policy updates.

## 8. Data Protection Techniques Supporting Privacy

**Least-privilege access control:** record read permissions are granted strictly by job duty, data scope, and needed duration; separate operational, support, analytics, and admin roles. Privileged access should be approved, time-boxed, and appropriately logged.

**Encryption:** use secure transport and appropriate storage encryption; manage keys separately and rotate according to risk. Encryption lowers disclosure risk yet does not legitimize excessive collection or misuse.

**Data reduction in logs and telemetry:** avoid logging request bodies, tokens, emails, phone numbers, or sensitive data; constrain event fields; enforce retention limits and query permissions. Simple email hashing should not be considered anonymous since values remain linkable or guessable.

**Pseudonymization and anonymization:**

- *Pseudonymization* replaces direct identifiers with codes, tokens, or protected mappings; risk decreases, yet data may still remain personal data.
- *Anonymization* aims to eliminate identifiability by means reasonably likely to be used, including combination with other sources. This is a strong bar requiring contextual re-identification risk assessment; deleting names alone is insufficient.
- *Statistical aggregation* is often preferable when business questions only need counts, ratios, or trends. With small cohorts, still check whether individuals can be deduced from displayed figures.

**Environment separation:** do not copy production databases onto personal machines or test environments out of convenience. Use synthetic data or suitably processed datasets; apply access controls and expiration to test data.

## 9. Privacy Impact Assessment (PIA/DPIA)

A privacy impact assessment helps identify and mitigate risks **before** a system affects people. Depending on legal frameworks, certain activities may legally require an assessment with specific formats, contents, or timing. Even when mandatory obligations are undetermined, teams should assess when involving sensitive data, large scale, continuous tracking, profiling/automated decisions with significant impact, multi-source data combination, or high-risk new sharing.

Practical process:

1. **Describe the activity:** purpose, affected individuals, data, sources, duration, systems, parties, and data-flow diagram.
2. **Check necessity and proportionality:** processing basis, less intrusive alternatives, ability to fulfill rights and notices.
3. **Identify risks to people:** exposure, unexpected tracking, discrimination, unauthorized access, inaccurate data, loss of control.
4. **Assess severity:** estimate likelihood and impact level; state assumptions explicitly rather than assigning bare "low/high" labels.
5. **Propose controls:** reduce collection, drop fields, isolate purposes, restrict access, shorten retention, govern vendors, and establish rights execution paths.
6. **Decide and monitor:** record residual risks, owners, actions, deadlines; consult and complete required procedures when mandated by law; update when features or data change.

Example risk register for the conference system:

| Risk | Impact on subjects | Control | Verification method |
| --- | --- | --- | --- |
| Sending ticket email to wrong person | Exposes attendance schedule or contact info | Verify email, limit ticket content, handle bounced emails | Test confirmation and mail delivery flows |
| Including email in analytics logs | Behavioral linking outside purpose | Telemetry attribute allowlist; block personal data in logs | Inspect live logs and SDK traffic |
| Partner keeps list after event | Data processed longer than needed | Retention/deletion clauses, deletion request and confirmation mechanism | Verify deletion capability and vendor proof |
| Staff exports entire list | Exposes attendance info | Export permissions, field limits, audit trails, and reviews | Test unauthorized account and inspect audit logs |

An assessment is an **actionable design input with accountable owners**, not merely a form signed and filed away. If risk remains unacceptable or mandatory requirements are unmet, adjust scope, controls, or deployment decisions before processing data.

## 10. Common Mistakes and Fixes

| Mistake | Why it is dangerous | Fix |
| --- | --- | --- |
| "Collect now, it might be useful later" | No clear purpose, expands risk surface | Design by purpose and minimal data; add only when a concrete need arises |
| "We have a privacy policy so we can use it for anything" | Generic notice does not create valid basis or scope | Tie every processing flow to concrete purpose, basis, notice, and controls |
| "Data is encrypted so privacy is solved" | System can still over-collect or misuse | Combine security with collection, usage, and retention limits |
| "Hashing emails makes them anonymous" | Hashed emails can be dictionary-checked or cross-linked | Assess re-identification; reduce or aggregate data where feasible |
| "Deleting from DB finishes deletion" | Copies can persist in logs, backups, and vendors | Map data flows and build cross-system deletion workflows |
| "Pre-checked boxes boost opt-in rates" | Choice may lack voluntariness and clarity | Separate choices; never pre-check when active consent is required |
| "Assess only after launch" | Architecture fixes and harm remediation are far harder later | Assess at requirements, purpose changes, and vendor additions |

## 11. Pre-Release Checklist

A team can use these criteria as acceptance gates for features processing personal data:

- [ ] Specific purpose and appropriate processing basis exist for each data type; reuse purposes are documented if any.
- [ ] Every collected field has a necessity justification; optional features do not block core functionality.
- [ ] Notice and choice UIs are reviewed; default configurations protect privacy.
- [ ] Data-flow map covers DBs, APIs, logs, caches, analytics, backups, and relevant partners.
- [ ] APIs, reports, and dashboards expose only fields recipients genuinely need.
- [ ] Least-privilege access, transit/storage protection, and logging rules are tested with realistic cases.
- [ ] Retention policy per purpose and functioning deletion/exception mechanisms exist.
- [ ] Workflows to receive, verify, and fulfill data subject requests are tested across dependent systems.
- [ ] All data-processing/sharing partners are assessed for fields, purpose, safeguards, retention, and obligations.
- [ ] Determined whether PIA/DPIA or other legal procedures apply; residual risks have accountable sign-off.
- [ ] Incidents, drift, or purpose changes have detection, response, and communication processes.
- [ ] Controls have operational owners and a post-launch review schedule.

## 12. Applying Principles to Technical Decisions

Suppose a product team wants to add an attendee location map to the conference page. Before choosing a map SDK or adding `latitude` and `longitude` columns, walk through these questions in order:

1. **Purpose:** do users need directions to the venue, or do organizers want to track where users currently are? These two purposes are vastly different.
2. **Less intrusive option:** for directions, display the venue address and open a maps app only when the user clicks, without collecting user location on your server.
3. **Default settings:** browser or device requests location permission only when the user actively invokes a location-dependent feature; never auto-enable continuous tracking.
4. **Sharing flow:** if embedding external maps, examine technical data sent to the provider, how notices appear, and suitable alternatives.
5. **Verification:** use traffic inspection tools to confirm the system neither collects nor stores location beyond the decided scope.

In many cases, the best privacy-protecting decision is **not generating unnecessary data in the first place**. When personal data processing is unavoidable, clarify purpose, limit scope, give users proper information and control, protect data throughout its lifecycle, and maintain evidence of those controls.

> **Key takeaway:** Privacy is a property that can be designed, tested, and operated. Every collected piece of data must have a reason to exist, usage boundaries, an accountable owner, and a predefined lifecycle endpoint.
