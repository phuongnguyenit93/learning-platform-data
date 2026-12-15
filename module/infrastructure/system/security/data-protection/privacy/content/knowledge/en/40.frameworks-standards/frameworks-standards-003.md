# Control-P and Communicate-P Functions

An organization may already have a privacy policy in place, yet data continues to flow across multiple APIs, SDKs, and vendors without clear accountability. Users may tap “Agree” inside an app without knowing what purposes their data serves, who it is shared with, how long it is kept, or how to change their choices. This is the gap between **paper governance**, **operational processing control**, and **communication with individuals**.

In the NIST Privacy Framework, **Control-P** and **Communicate-P** are two Functions focused on privacy management activities. Control-P focuses on how an organization **manages how data is processed and governs the data processing ecosystem**. Communicate-P focuses on how an organization **communicates transparently, understandably, and actionably with individuals** about how data is processed as well as related choices and rights.

In the **Frameworks and Standards** chapter of the **Data Protection and Privacy** module (`SECURITY_DATA_PROTECTION_PRIVACY`), these two Functions complement each other. Control-P translates purposes, policies, and privacy decisions into processes, configurations, and operational accountability. Communicate-P helps individuals understand processing practices, reasonable expectations, choices, and how to exercise rights. Both must connect to **Privacy by Design**, data minimization, sharing governance, retention/deletion, PIA/DPIA, and monitoring.

After this lesson, you will be able to:

1. Explain the roles and boundaries of Control-P and Communicate-P in the NIST Privacy Framework.
2. Design controls for managing data and the recipient ecosystem by purpose, accountability, and risk.
3. Build privacy communications that are understandable, accurate to reality, timely, and actionable.
4. Link policies, technical configurations, user experience, and operational evidence.
5. Evaluate effectiveness using metrics, inspections, feedback, and continuous improvement.

## 1. Context: Where Do Control-P and Communicate-P Fit?

The NIST Privacy Framework is a voluntary privacy risk management framework that helps organizations understand, assess, prioritize, and communicate about risks arising from data processing. The framework is structured around **Functions**, **Categories**, and **Subcategories**, along with Profiles and Implementation Tiers to help organizations apply it according to goals, maturity, and context.

The five Functions in the NIST Privacy Framework are:

| Function | Guiding Question | Focus |
|---|---|---|
| **Identify-P** | What data is the organization processing and where do privacy risks arise? | Understanding context, systems, data, individuals, and the ecosystem. |
| **Govern-P** | Who sets direction, accountability, and privacy governance policies? | Strategy, roles, policies, and oversight. |
| **Control-P** | How does the organization manage data processing and the processing ecosystem? | Managing processing workflows, data, sharing, controls, and execution accountability. |
| **Communicate-P** | How does the organization communicate processing practices and choices to individuals? | Transparency, notices, understandable communication, and feedback. |
| **Protect-P** | How does the organization safeguard data and processing activities? | Protecting data, systems, access, and information during processing. |

**Control-P and Communicate-P do not stand alone.** Identify-P discovers assets, flows, and impacts; Govern-P establishes accountability and direction; Protect-P provides safeguards; Control-P enforces controlled processing; Communicate-P explains those practices to individuals. A system can have strong security yet still process data outside its purpose; it can also have clear notices while actual behavior differs from what the notice says. Both must be evaluated together.

### Relationship Map

```mermaid
flowchart TD
    I[Identify-P: understand data and risks] --> G[Govern-P: policies and accountability]
    G --> C[Control-P: manage processing activities]
    G --> M[Communicate-P: transparency and communication]
    P[Protect-P: protect data] --> C
    P --> M
    C --> O[Actual processing activities]
    O --> V[Information and choices for individuals]
    V --> F[Feedback, rights, and improvement]
    F --> I
```

## 2. Control-P: Managing Data Processing Activities

Control-P aims to ensure an organization can **control processed data, purposes, scope, recipients, workflows, and accountability**. The focus goes beyond placing database access controls; it also requires knowing which activity data is used for, when it is shared, who approves it, how errors are corrected, and how changing conditions are handled.

Management activities should answer:

- Which purposes have been specified and approved?
- Which data fields are actually needed for each purpose?
- Which systems, staff, service accounts, and third parties are authorized to process?
- Can data be limited, segregated, or minimized along each flow?
- Who is accountable when data is inaccurate, misused, or needs updating/deletion?
- How is data managed across its full lifecycle, including copies and inferred outputs?

### Practical Control Domains

| Domain | Representative Activities | Verifiable Evidence |
|---|---|---|
| **Purpose and processing limits** | Define specific purposes; assess necessity; block out-of-scope use. | Purpose registry, approvals, field-to-purpose mapping, decision logs. |
| **Data management** | Classification, quality, accuracy, provenance, updates, and minimization. | Data catalog, lineage, schemas, validation rules, and review results. |
| **Permissions and access control** | Verify roles, objects, tenants, actions, and context. | IAM policies, access reviews, negative tests, and access logs. |
| **Data processing ecosystem** | Manage controllers, processors, vendors, partners, and subprocessors. | Vendor inventory, contracts, data transfer diagrams, assessments, and deletion proof. |
| **Individual choices and rights** | Update choice states; handle access, correction, deletion, objection requests where applicable. | Consent/preference records, tickets, execution outcomes, and downstream checks. |
| **Retention and end of processing** | Enforce retention schedules, deletion, appropriate anonymization, and exception handling. | Retention schedule, deletion jobs, error reports, recipient confirmations. |
| **Changes and exceptions** | Review when adding purposes, fields, systems, or recipients. | Change records, PIA/DPIA, approval gates, and policy history. |

The domains above are a practical way to organize work for implementing Control-P; when creating formal mappings, use the exact Categories/Subcategories from the framework version chosen by the organization and do not invent control codes absent from the official specification.

## 3. Communicate-P: Communicating Processing Practices to Individuals

Communicate-P focuses on **how an organization informs and communicates** about how data is collected, used, shared, stored, protected, and how rights are managed. Information must reflect reality, be provided at the right time, and match the comprehension level of recipients.

A notice is ineffective if it:

- Only provides a link to a long, hard-to-find, or hard-to-read policy.
- Uses broad phrases like “improve services” without explaining specific data types and activities.
- Claims “we do not share data” while SDKs or providers receive data.
- Asks users to tap agree without providing real choices or a way to change them.
- Announces changes after data has already been shifted to a new purpose.
- Fails to clarify how to contact, escalate, or exercise rights.

### What Needs to Be Communicated

| Content | What Individuals Need to Understand |
|---|---|
| **Who processes** | The responsible organization or unit, and appropriate contact points. |
| **What data** | Data categories collected, generated, inferred, or received from other sources. |
| **Purposes** | Why data is used and which purposes are optional. |
| **Recipients** | Categories of recipients/providers and processing roles at an appropriate level. |
| **Choices and rights** | How to toggle on/off, correct, request access/deletion, object, or withdraw consent where applicable. |
| **Retention** | Appropriate retention period or criteria and conditions for ending processing. |
| **Risks and safeguards** | Information needed for users to understand how data is protected, especially during changes or incidents. |
| **Support channels** | How to contact, complain, verify notices, or request assistance. |

Transparency notices must satisfy applicable legal requirements; this table does not replace checking mandatory disclosures across specific markets, data types, purposes, and organizational roles.

## 4. Differences in Focus and How Both Functions Complement Each Other

| Scenario | What Control-P Must Do | What Communicate-P Must Do |
|---|---|---|
| Adding an analytics SDK | Assess fields, purposes, recipients, permissions, contracts, and retention; approve before enabling. | Update transparency information on data types, purposes, and recipients as needed. |
| User disables marketing | Update state, halt jobs, and verify related delivery channels. | Confirm the choice and explain the scope/effective timing of the change. |
| Receiving a deletion request | Verify request, trace copies, handle exceptions, and verify execution. | Communicate process, outcome, timelines, and legitimate limits. |
| Purpose change | Re-assess necessity, processing conditions, access rights, and approvals. | Explain the new purpose prior to the appropriate point per applicable obligations. |
| Improper sharing detected | Contain, stop the flow, preserve evidence, handle incident. | Notify affected parties/subjects/authorities when applicable criteria are met. |

**Control-P builds credible substance for Communicate-P to convey.** Communicate-P also creates a feedback signal: feedback, complaints, and individual choices can reveal where Control-P workflows fail to meet expectations or execute properly.

## 5. End-to-End Example: Shopping App Using Location Data

An app wants to use location to recommend nearby stores and assist with selecting a delivery address. The product team plans to collect GPS continuously and send it to an advertising SDK to personalize promotions.

### Questions and Controls Control-P Must Address

1. Can the “recommend nearby stores” purpose be fulfilled using one-time location or a broader area?
2. Delivery requires the user-selected address; is there any need to store continuous GPS history?
3. Does the advertising SDK truly need precise location? Does it perform processing beyond the primary purpose?
4. Do role- and purpose-based permissions prevent the marketing team or other services from reading detailed location?
5. When a user disables location permission or changes choices, do APIs, caches, queues, and delivery jobs stop properly?
6. Are there retention limits and workflows for handling copies at providers?

### What Communicate-P Must Help Users Understand

- Which features use location and whether it is optional.
- Whether they can select an area manually or enter an address instead of enabling GPS.
- Whether data is shared with any party and for what purpose.
- Where users change permissions/preferences and what happens after turning them off.
- Retention policies and relevant support channels.

### Selectable Design Outcome

A risk-reducing option is retrieving location only when the user actively opens the store finder, preferring local processing or approximate region, and not sending detailed coordinates to the advertising SDK. The interface clearly explains choices; the backend and vendor registry enforce the configuration; tests confirm location no longer appears in telemetry after the feature finishes.

A good notice cannot compensate for a backend still collecting GPS continuously; a properly configured backend is also insufficient if users are unaware sharing is happening. **Explanations and actual system behavior must stay synchronized.**

## 6. Designing Purpose and Data Controls

One way to implement Control-P is tying purposes to each data-use unit. A unit can be defined by data field/group, processing activity, system or recipient, and subject scope.

Example:

| Use ID | Data | Activity | Purpose | Control |
|---|---|---|---|---|
| `U-101` | Email | Send order confirmation | `send_order_confirmation` | Readable only by order service; minimal payload content. |
| `U-102` | Email | Send promotions | `send_marketing_messages` | Check marketing conditions/choices; stop when state changes. |
| `U-103` | Delivery zone | Recommend stores | `recommend_nearby_stores` | Use approximate region; no continuous GPS needed. |
| `U-104` | Device ID | Failure diagnostics | `diagnose_app_failures` | Reduce identifiability, short retention, and restricted access. |

Purposes must be specific, with an owner and version. A generic code like `business_improvement` is insufficient to decide which APIs can read data, which fields can be sent, when data must be deleted, or what needs to be disclosed.

### Binding Policy into the Execution Flow

```mermaid
sequenceDiagram
    participant U as User
    participant A as App/API
    participant P as Policy Service
    participant D as Data Store
    participant V as Vendor/SDK
    U->>A: Feature request
    A->>P: Subject + purpose + action + context
    P-->>A: Allow/Deny + field restrictions
    alt Permitted
        A->>D: Query required fields
        D-->>A: Minimal data
        A-->>U: Authorized result
        opt Approved recipient exists
            A->>V: Only permitted data
        end
    else Denied
        A-->>U: Safe denial
    end
```

Do not trust a client-supplied `purpose` parameter arbitrarily. The backend must determine the action from trusted context, check per-object authorization, verify relevant preference states, and apply the policy version. An OAuth scope or generic role alone does not prove the caller may read every profile.

## 7. Governing the Data Processing Ecosystem

Data is commonly processed by many parties: the organization, affiliates, cloud providers, analytics tools, delivery partners, AI platforms, and subprocessors. Control-P requires **knowing and governing these relationships**; Communicate-P requires appropriate transparent information about transfers and relevant roles.

### Ecosystem Records to Maintain

- Recipient name and role in each activity.
- Data types, subject groups, and purposes the recipient may process.
- Processing/transfer locations and onward processors, if any.
- Agreements, safeguards, retention periods, rights request support, and incident handling.
- How deletion/return is verified upon service termination.
- How vendor changes, purpose expansions, or new data additions trigger review.

### Vendor Control Examples

| Control | Accountable Party | Evidence |
|---|---|---|
| Pre-integration assessment | Vendor Owner, Privacy, Security | Due diligence, data flows, risk assessment. |
| Purpose and scope definition | Data Owner, Legal/Privacy | Contract, processing addendum, approved purpose. |
| Connection and field restrictions | Engineering, IAM | Allowlist config, token scopes, payload tests. |
| Change monitoring | Vendor Owner, Product | Change notices, reviews, decision logs. |
| Deletion and offboarding | Vendor Owner, Data Owner | Deletion/return confirmations, copy and access checks. |

Communicate-P does not mean publishing every technical detail or confidential contract term. The goal is providing sufficient information for individuals to understand **recipient categories, roles, purposes, and related choices/rights**, within applicable laws and context.

## 8. Layered and Just-in-Time Privacy Notices

A long policy may be needed to explain everything completely, yet users need information right when interacting with a feature. A layered presentation typically includes:

1. **Short info at the point of collection:** clearly states the data, purpose, and action the user is about to take.
2. **Detailed explanation:** links to recipients, retention, rights, how to change choices, and organizational contact details.
3. **Full record:** privacy policy and legally mandated information, versioned with effective dates.
4. **Change notices:** explain new purposes, recipients, or data categories at an appropriate time beforehand; do not bury material changes inside long documents.

### Wording Examples

**Unclear:**

> “We may collect location information to improve our services and deliver a better experience.”

**More Specific:**

> “When you open the store locator, the app may use your approximate location to sort nearby stores. You can also enter a region manually. This feature does not require continuous location tracking.”

Use the second phrasing only when that is actually how the system operates. If the app still captures continuous GPS or sends location to another provider, the wording must be corrected and the processing activity re-evaluated.

### Characteristics of Useful Information

- Use plain words, short sentences, and descriptive headings.
- Put important information first; do not force users to read multiple pages to learn the purpose.
- Distinguish essential functions from optional features.
- Explain choices, consequences, and how to change them in easy-to-find locations.
- Support appropriate languages, age levels, accessibility, and usage contexts.
- Keep aligned with actual processing and track versions.
- Provide verifiable channels to ask questions or request support.

For children or groups needing special support, design appropriate communication and consider guardian/representative roles per regulations. Do not assume a single notice written for adults suffices for every group.

## 9. Communication Mechanisms Beyond Static Notices

Communicate-P does not stop at publishing a policy. Two-way communication helps individuals understand, ask questions, change preferences, and exercise rights.

| Mechanism | Objective | Operational Evidence |
|---|---|---|
| Privacy center | View and manage choices centrally. | Interface, states, and change logs. |
| Event-driven notices | Notify when purposes or sharing change. | Notice copy, recipient group, timestamp, and version. |
| Data request portal | Submit access, correction, deletion, or other requests where applicable. | Tickets, verification, turnaround time, outcomes. |
| Support channels | Explain processing, receive feedback and complaints. | SLAs, response contents, topic categorization. |
| Choice confirmations | Let individuals know choices were saved and how they take effect. | Consent/preference receipts, versions, and timestamps. |
| Incident communications | Explain events and protective measures when required/needed. | Approved text, recipient lists, delivery proof, and updates. |

A “Manage Privacy” button means nothing if interacting with it does not alter backend behavior. Verify that preference changes propagate to downstream systems, queues, delivery campaigns, and providers within appropriate scope.

## 10. Measuring Effectiveness of Control-P and Communicate-P

Do not measure these two Functions solely by policy count or how many users click “Agree”. Check whether **controls actually work** and **users can understand and act**.

| Domain | Illustrative Metric | How to Check |
|---|---|---|
| Purpose | Percentage of data-use units with verified purpose. | Reconcile catalog against APIs, SDKs, events, and recipients. |
| Minimization | Number of unnecessary fields removed from new flows. | Compare pre/post schemas, traffic, and tests. |
| Access rights | Percentage of cross-access tests blocked properly. | Negative tests by tenant, role, and object. |
| Vendors | Percentage of processors with valid purpose, owner, and review records. | Inspect catalogs, contracts, changes, and evidence. |
| Data rights | Percentage of requests fulfilled per applicable workflow/deadlines. | End-to-end sampling, exception review, and downstream checks. |
| Transparency | Percentage of participants understanding purposes correctly in usability tests. | Scenario-based comprehension tests, not just asking “do you understand?”. |
| Notice updates | Time from processing change to appropriate notice update. | Compare change logs, versions, and release timestamps. |
| Communication | Percentage of feedback resolved; count of recurring misunderstandings. | Analyze tickets/complaints by topic and impact. |

KPIs are governance suggestions, not mandatory NIST thresholds. Denominator, numerator, measurement period, and sources must stay consistent. High percentages can mislead if the denominator omits new SDKs or providers.

### Example Executive Dashboard

| Metric | Current Period (Illustrative) | Internal Target | Notes |
|---|---:|---:|---|
| Data-use units with verified purpose | 92% | 98% | Separate out high-risk flows. |
| APIs enforcing object-level authorization | 96% | 100% | Measured across in-scope endpoints handling personal data. |
| Processors reviewed | 88% | 100% | New vendors cannot be bypassed. |
| Notice comprehension tests passing criteria | 81% | 90% | Evaluated via scenario questions. |
| Rights requests handled within internal SLA | 97% | 100% | Exceptions tracked separately. |

Numbers are illustrative only. Do not claim these as certification levels or official NIST benchmarks; targets must rest on organizational risk, obligations, and operational capacity.

## 11. Integrating Both Functions into the SDLC

To avoid updating documentation only at the end of a project, embed Control-P and Communicate-P into development lifecycle gates:

```mermaid
flowchart TD
    A[Feature proposal] --> B[Purpose and data mapping]
    B --> C[Control-P: permissions, fields, vendors, retention]
    C --> D[Communicate-P: notice, choice, support]
    D --> E[PIA/DPIA and risk review if needed]
    E --> F[Build and test]
    F --> G[Reconcile behavior with notice/policy]
    G --> H[Conditional release]
    H --> I[Monitor, feedback, and audit]
    I -->|Changes| B
```

### Change Review Gate

When adding fields, endpoints, SDKs, vendors, or purposes:

1. Create/update the data-use unit and confirm the owner.
2. Specify purpose, necessity, permissions, recipients, retention, and processing conditions.
3. Update policies/configurations, access controls, and API/pipeline restrictions.
4. Determine user disclosures needed, timing, and choice mechanisms.
5. Test both **system behavior** and **notice accuracy**.
6. Archive approval evidence, policy versions, test results, and effective dates.

For example, an API adding `birthDate` must trigger a data and purpose review; you cannot just add the field to a schema. A new vendor receiving events requires an ecosystem assessment, agreements, access limits, and appropriate transparency disclosures.

## 12. Scenario: Changing Data Processing Purpose

**Context:** A financial app collects email addresses to send transaction receipts. The marketing team wants to use the same email addresses to send promotions and proposes uploading the list to a campaign platform.

### Control-P

- Separate transaction confirmation activities from marketing activities.
- Determine processing conditions/lawful bases and choices required for marketing under applicable regulations.
- Check which users are eligible, current choice states, and data provenance.
- Transfer only needed fields to the vendor, limiting access, retention, contracts, and subprocessors.
- When a user changes their choice, stop jobs/queues and check the recipient.

### Communicate-P

- Clearly explain that transactional emails and marketing emails are two distinct types of communications.
- Make marketing choices easy to find, without coercing users to accept them to use transactional features when no basis applies.
- Clarify the campaign platform/recipient category involved and how to change preferences.
- Provide confirmation when preferences are updated.

### Verification

1. Create a test account with marketing disabled; verify no promotional emails are sent.
2. Enable the choice via the proper flow; verify the system sends only to eligible groups.
3. Disable the choice; verify campaigns, queues, and vendors stop sending outside permitted scope.
4. Verify displayed notices match actual payloads.

If the notice states “email is used only for receipts” while the system forwards it to marketing, that is a **mismatch** requiring remediation in both Control-P and Communicate-P. It cannot be fixed simply by adding a vague sentence to the policy.

## 13. Relationship with PIA/DPIA and Other Requirements

Control-P and Communicate-P generate evidence and safeguards for PIA/DPIA:

- **Identify-P:** supplies understanding of systems, data, and subjects.
- **Govern-P:** establishes owners, decision rights, policies, and oversight.
- **Control-P:** enforces purposes, data limits, rights, sharing, and lifecycle.
- **Communicate-P:** ensures individuals are informed and have interaction channels.
- **Protect-P:** supports security, access control, data protection, and system protection.

In a PIA/DPIA for behavioral analytics, Control-P may lead to field reduction, consumer restrictions, deleting data once purposes end, and vendor controls. Communicate-P may lead to new notices, privacy-protective defaults, understandable choices, and inquiry mechanisms. Subsequent assessment must verify whether **safeguards effectively address risks to individuals**, not merely whether the two Functions were “implemented”.

### Do Not Confuse the Framework with Law or Certification

The NIST Privacy Framework is a risk management framework used to organize and communicate work. Mapping an activity to Control-P or Communicate-P:

- Does not automatically prove compliance with all data protection laws.
- Does not replace legal counsel or role/processing condition analysis.
- Does not create a NIST certification or independent audit opinion.
- Does not prove controls work without operational evidence.

Organizations must select a framework version, define a target Profile, and map to their applicable legal, contractual, policy, or other standard criteria. When standards update, assess the impact of the new version before changing baselines.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating Control-P as only IAM. | Misses purposes, necessity, retention, recipients, and subject rights. | Evaluate the entire way data is processed. |
| Treating Communicate-P as writing a privacy policy. | Information arrives too late, is hard to understand, and lacks actionable mechanisms. | Combine notices, preferences, requests, support, and updates. |
| Separating policies from systems. | Actual configurations contradict published statements. | Reconcile schemas, SDKs, traffic, contracts, and notice versions. |
| Assuming OS permission grants consent for all purposes. | Confuses technical permissions with data processing conditions. | Assess purposes and separate bases/conditions. |
| Checking only direct processors. | Unaware of subprocessors or onward data transfers. | Map the ecosystem and track changes. |
| Measuring clicks on “Agree”. | Does not prove users understand or have meaningful choice. | Test comprehension, ability to decline, and changing preferences. |
| Treating longer notices as more transparent. | Users struggle to find key information. | Use layered, clear, context-appropriate disclosures. |
| Updating notices without changing pipelines. | Communication promises what the system does not do. | Enforce release gates checking behavior and notices together. |
| Using mappings as compliance proof. | Creates a false sense of compliance. | Maintain evidence, verify effectiveness, and perform separate legal assessment. |

## 15. Implementation Checklist for Control-P and Communicate-P

**Control-P**

- [ ] Every data usage activity has a specific purpose, owner, and approved version.
- [ ] Data fields are minimized and bound to tasks/recipients.
- [ ] Access controls are tested by role, object, tenant, and purpose.
- [ ] Recipients, vendors, subprocessors, and data flows are inventoried, assessed, and change-managed.
- [ ] Mechanisms enforce individual choices/rights across APIs, queues, caches, and relevant recipients.
- [ ] Retention, deletion, and exception handling are verified across copies and downstream systems.
- [ ] Changes to purposes, fields, vendors, or AI processing trigger corresponding reviews.
- [ ] Evidence exists for configurations, tests, logs, approvals, and accountable owners.

**Communicate-P**

- [ ] Notices accurately reflect actual data, purposes, recipients, and retention periods.
- [ ] Key information appears at the right time and is easy to find.
- [ ] Language suits target audience, age, accessibility, and context.
- [ ] Essential functions are distinguished from optional choices with consequences explained.
- [ ] Individuals can find how to change preferences and exercise rights where applicable.
- [ ] Feedback/support, notice verification, and update mechanisms operate when practices change.
- [ ] Copy and system flows are tested in sync prior to release.
- [ ] Evidence exists for versions, approvals, delivery timing, and feedback.

### Self-Check Questions

1. How does Control-P differ from Protect-P in focus?
2. Why can Communicate-P not be just a single privacy policy webpage?
3. If the backend still sends GPS to an SDK after a user disables the feature, which Functions must the organization inspect and why?
4. Why should the same email used for transactions and marketing be managed as distinct usage activities?
5. What evidence demonstrates that a UI choice actually takes effect in the backend and at recipients?
6. Does mapping controls to the NIST Privacy Framework automatically prove legal compliance or confer certification?

**Control-P governs how data is processed; Communicate-P helps individuals understand that processing and interact meaningfully.** When both Functions are linked with accountability, configurations, processes, user experience, and operational evidence, organizations can close the gap between policy and reality while strengthening trust without compromising individual privacy.
