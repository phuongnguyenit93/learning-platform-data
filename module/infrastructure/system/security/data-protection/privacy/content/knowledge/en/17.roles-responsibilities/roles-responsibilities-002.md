# Responsibilities of the Product Manager

**Chapter:** Roles and responsibilities  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose specification and collection minimization to transparent notices, data subject rights, Privacy by Design, sharing management, retention, data deletion, and privacy impact assessments.

Suppose a Product Manager (PM) at LearnHub proposes a feature to “remind learners at risk of dropping out.” To launch quickly, the product team wants to collect all click events, support history, quiz scores, and login logs; the Data team wants to keep data long-term for model training; and an enterprise customer asks to receive employee prediction scores. Engineering can build it, yet **who asks about the purpose, required data scope, recipients, and impact on learners before writing code?**

**The Product Manager plays a pivotal role in Privacy by Design**: translating business needs into a product with **clear processing purposes, proportional data scope, appropriate defaults, transparent experiences, sharing boundaries, rights fulfillment paths, and verifiable pre-release conditions**. A PM does not do the work of Privacy, Legal, Security, Engineering, or Data Owners; the PM must **embed those requirements into the product, clarify missing decisions, assign ownership, and track them to completion**.

> **Legal boundary:** A PM’s internal responsibilities differ from an organization’s **controller/processor** status under applicable law. The PM title does not by itself make that individual a “data controller,” DPO, or person authorized to approve legal bases. Duties regarding notice, consent, data transfers, retention, subject rights, and PIA/DPIA depend on the legal regime, activities, contracts, and actual roles. This lesson uses learning examples and coordination workflows; it does not replace legal assessment or the organization’s governance rules.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why a PM is accountable for **turning privacy into implementable and testable product requirements**, rather than merely “passing a ticket to Legal.”
2. Distinguish the PM’s **proposing, coordinating, and product decision-making** from the authority of **Privacy/Legal, Data Owner, Security, Engineering, the DPO, and the controller/processor organization**.
3. Identify privacy questions for the **discovery, PRD, UX design, architecture, release, operations, and feature retirement** phases.
4. Write clear processing purposes, data boundaries, sharing conditions, retention/deletion requirements, and appropriate **acceptance criteria** for a user story.
5. Practice recognizing when to **escalate for risk assessment or PIA/DPIA**, particularly with sensitive data, AI, and B2B reporting.
6. Use responsibility matrices, release checklists, product metrics, and decision records to operate **Privacy by Design** consistently.

## 2. What Is the Product Manager Accountable For?

The PM bridges **product value, implementation feasibility, and impact on individuals**. If Product optimizes solely for “signups,” “course completion rate,” or “revenue,” it is easy to overlook excessive data, new purposes, enterprise boundaries, and future costs of fulfilling rights.

Practical PM responsibilities can be described with six verbs:

| Verb | PM’s Work | Visible Output |
|---|---|---|
| **Clarify** | User need, purpose, affected individuals, and functional value. | Problem statement, purpose statement, subject groups. |
| **Bound** | Data, features, recipients, defaults, and out-of-scope uses. | In-scope/out-of-scope, data requirements, non-collection decisions. |
| **Connect** | Product with Privacy, Legal, Engineering, Security, Data, Support, and vendors. | Owners, review contacts, handoff points, decision log. |
| **Prioritize** | Put privacy controls into the backlog and release milestones. | Acceptance criteria, release gates, risk-reduction items. |
| **Verify** | Demand evidence that the system behaves as required, not just an approval checkbox. | Test cases, review results, UX/API/SDK/retention reconciliation. |
| **Maintain** | Review when adding fields, changing purposes, models, vendors, or data lifecycles. | Change reviews, notice updates, ops backlog, decommission plan. |

**A PM does not necessarily write encryption controls, operate data warehouses, or decide legal obligations.** Yet if a feature has not clarified which data categories are transferred to an enterprise, the PM should not declare “ready” just because the API runs.

### A Guiding Question

> “Can we clearly describe **why** this data must be processed, **which exact data** is needed, **who may use it**, **until when**, **how users know/choose/exercise rights**, and **what evidence proves the product behaves correctly**?”

If any part lacks a responsible answer, that is a product or governance gap requiring resolution.

## 3. Distinguishing PM Responsibilities from Legal and Technical Roles

**Controller/processor** status is determined by activities and applicable law, not department names. A **DPO** or Privacy focal point carries distinct specialist/independent responsibilities when appointed as required; a PM must not treat their own review as a legal opinion.

| Role | Typical Responsibility | How Should the PM Coordinate? |
|---|---|---|
| **Product Manager / Product Owner** | Decide feature goals and scope within authority; manage priorities, product risks, and acceptance criteria. | Proactively embed privacy requirements into PRDs, designs, release gates, and operations. |
| **Privacy / Data Protection team** | Advise on processing principles, risk assessment, transparency, individual rights, and organizational safeguards. | Provide facts about the activity; run reviews, absorb improvement requirements. |
| **Legal** | Analyze legal bases, rights/obligations, terms, data transfers, and exceptions. | Do not self-conclude “lawful” from consent or terms drafted by Product alone. |
| **DPO when designated** | Independent oversight/advisory role under relevant legal frameworks and structures. | Consult at the right checkpoints; respect function and escalation paths. |
| **Data Owner / Business Owner** | Organizationally assigned accountability for datasets/processing rules, quality, and lifecycle. | Identify the Owner per dataset, especially when reusing data from other products. |
| **Engineering / Architecture** | Design and implement schemas, APIs, authorization, events, retention, error handling. | Hand over testable criteria; avoid vague requests like “ensure privacy.” |
| **Security / SRE** | Safeguard security, access management, logs, monitoring, incident response, recovery. | Distinguish security controls from data purpose/necessity. |
| **Data / AI** | Analyze data, create inferences, check model quality and limits. | Require stating data sources, purpose, affected groups, outputs, and recipients. |
| **UX / Content Design** | Understandable info, meaningful choices, accessibility, and rights journeys. | Embed notices/consent/DSAR contextually into the design. |
| **Support / Privacy Operations** | Intake, route, and handle individual feedback/requests. | Ensure features have correction paths and do not create unexecutable promises. |
| **Procurement / Vendor Management** | Vet vendors, contract terms, subprocessors, data deletion. | Propose outbound data scope; do not integrate SDKs prior to assessment. |

### Accountability Cannot Be “Delegated by a Tick”

A PM can ask Privacy to review a feature, yet **cannot thereby skip updating scope and acceptance criteria**. Privacy can confirm conditions or require risk reduction, yet **cannot replace Engineering in ensuring actual payloads exclude excess data**. Every handoff needs clarity on **who decides, who does, who checks, and when to escalate**.

## 4. RACI: Who Is Accountable for Which Decision?

**RACI** is an internal role-assignment tool: **R** (Responsible — does the work), **A** (Accountable — accountable for approval/outcome under governance), **C** (Consulted — consulted), **I** (Informed — informed). The table below is only an **organizational example for a product group**, not a mandatory legal liability statement.

| Task/Deliverable | PM | Privacy/Legal | Engineering/Data | Security | UX/Support |
|---|---|---|---|---|---|
| Define problem, product purpose, and feature scope. | **A/R** | C | C | C | C |
| Assess processing basis and statutory notice/consent conditions. | C | **A/R** per internal process | C | C | C |
| Specify needed data categories in PRD and review minimization. | **A/R** for product requirements | C | R for feasibility/schema | C | C |
| Design APIs, events, access control, copy handling, and retention jobs. | C | C | **A/R** in technical domain | C/R security | I |
| Design UI for notices, choices, and rights. | **A** for product experience | C | C | I | **R** for design/content |
| Conduct impact/privacy risk assessment or PIA/DPIA where applicable. | R for product context | **A/R** for methodology/specialist opinion per assignment | C | C | C |
| Test actual behavior, regression, and release gating. | **A** for product readiness within authority | C/review conditions | **R** for technical tests | R for security tests | R for UX/rights tests |
| Operate rights request intake and execution reconciliation. | C/A for product-side fixes | C | R in relevant systems | C | **R** for intake/response |

In practice, each activity should have **one designated ultimately accountable person/unit** per enterprise structure; when one cell holds multiple functions, split into sub-decisions. RACI **does not replace** non-transferable obligations of controller/processor organizations or the required independence of certain functions.

### An Example of Conflict

A PM wants to ship a feature using AI scores to classify employees; Privacy assesses the basis and required safeguards as insufficient. **The PM must not switch the status to “privacy accepted” simply because of a business deadline.** Record the disagreement, check decision authority, address specialist requirements, and **reduce scope or hold release of the activity** if mandatory conditions remain unmet.

## 5. PM Role Across the Entire Feature Lifecycle

Privacy by Design is not a legal sign-off meeting at the end of a sprint.

~~~mermaid
flowchart TD
    A["Discovery: purpose, users, impact"] --> B["PRD: data, recipients, scope, criteria"]
    B --> C["Design: defaults, UX, permissions, data flow"]
    C --> D["Review: Privacy/Legal/Security/Data/Vendor"]
    D --> E["Build & Test: API, SDK, rights, retention"]
    E --> F{"Release gate met within scope?"}
    F -->|"No"| G["Reduce scope, remediate, clarify Owner"]
    G --> B
    F -->|"Yes"| H["Launch: accurate notice and operations"]
    H --> I["Operate: monitor, fulfill rights, changes"]
    I --> J["Retire: end purpose, data, and integrations"]
    I -->|"Purpose/data/AI/vendor changes"| A
~~~

| Phase | PM Responsibility | Evidence to Have |
|---|---|---|
| **Discovery** | Frame the problem, identify users and genuinely needed data. | Problem statement, less intrusive alternatives. |
| **Product requirements** | Document purpose, data scope, boundaries, and rights behavior. | PRD, purpose–data–recipient table, excluded fields. |
| **UX/Architecture** | Join reviews on defaults, data flows, choices, tenants, partners. | Flow diagrams, wireframes, data contracts, access policies. |
| **Implementation** | Prevent Privacy requirements from dropping off the backlog on scope changes. | Ticket ACs, code/test reviews, and clear Owners. |
| **Pre-release** | Collect test evidence, confirm conditions are resolved. | Release checklist and traceable decisions. |
| **Operations** | Track purpose/flow/recipient changes, support data issue resolution. | Change log, incident follow-ups, DSAR improvements. |
| **Decommission** | Account for residual data and notices when retiring a feature. | Data retirement plan, copy/vendor handling, reconciliation. |

**Not every minor change requires a massive dossier.** Review depth must be proportional to risk and applicable law, yet **a small code change can create a major data change** — such as adding a tracking SDK in a few-line pull request.

## 6. Discovery: Asking Questions Before Collecting Data

During discovery, the PM usually leads **user problem framing**, evaluates product opportunities, and defines success metrics. Here, distinguish “nice to know” from “necessary to process.”

### Ten Starting Questions

1. **What exact outcome does the user want?** Log in, resume a lesson, get support, or receive course recommendations?
2. **Which processing purpose serves that outcome?** Are there multiple purposes worth separating?
3. **Whose data is it?** Individual users, enterprise learners, employees, partners, or third parties?
4. **What data already exists?** Is there authority to use it for this purpose, or does it exist only from an older activity?
5. **Is there a way without personal data or with less data?**
6. **What happens if the data is wrong or misinterpreted?**
7. **Who will see the results and what actions can they take based on them?**
8. **If the user opts out of an optional activity, is core value still usable?**
9. **When does the purpose end and where does the data go afterward?**
10. **Who can explain, correct errors, or respond when individuals ask questions?**

### Example: “Reducing Dropout Rates”

Business need: increase the number of learners completing courses. Options exist:

- Send reminders based on **due dates and incomplete status**.
- Let learners choose their own reminder schedule without deep behavioral profiling.
- Improve failed submission UX using minimal diagnostic logs.
- Generate predictive scores from behavioral history and send them to managers.

The options do not share the same **data volume, recipients, and harm**. The PM should compare the **incremental value** of a more intrusive option against **privacy protection costs, feasibility, and risks to learners**, rather than treating all collectible data as a default requirement.

## 7. Purpose Specification: PMs Must Write Specific Purposes

A sentence like “We use data to optimize experience” neither tells Engineering which fields are needed, nor helps learners understand processing, nor lets Privacy assess boundaries.

| Weak Description | More Specific Phrasing | Follow-Up Needed |
|---|---|---|
| “Improve learning.” | “Store last lesson ID so learners resume the course upon logging back in.” | Which fields, duration, recipients? |
| “Behavioral analytics.” | “Record submission error codes and app version to detect and fix submission bugs.” | Are IP/learner IDs needed, kept how long? |
| “AI personalization.” | “Rank course suggestions based on completed courses and learner-selected topics.” | Any new inferences, outputs, conditions? |
| “Enterprise support.” | “Provide completion status reports for enterprise-assigned courses to authorized admins.” | Tenant scope, report columns, eligible recipients? |
| “Contact when needed.” | “Send critical security change alerts to the affected account.” | Separate service alerts from optional marketing. |

**The PM proposes purposes from product needs**; authorized functions must assess basis, processing conditions, and onward use. Do not attach a new purpose to old data merely because it could generate business value.

### Multiple Functions on One Data Type

A learner’s email may be used for login, invoices, security alerts, and marketing newsletters. The PM must **separate materially distinct activities**, identify sources and appropriate choice states, and avoid one purpose ID like `ALL_BUSINESS_USES` for everything.

## 8. Data Minimization: PMs Decide What Not to Collect

Engineering teams often ask “which fields go in the schema?”. The PM must answer with **purpose and necessity conditions**, rather than “keep everything just in case for the future.”

### Minimization Matrix for Resume-Learning Feature

| Proposed Data | Needed for This Purpose? | Rationale and Handling |
|---|---|---|
| Learner ID in account context | May be needed. | Link progress to the right user; backend authorization. |
| Course ID and last lesson ID | Needed. | Identify where to resume. |
| Completion status | Needed when feature requires it. | Avoid sending false reminders for finished lessons. |
| Learner email | Not necessarily in the resume-learning API. | Used separately in auth or notification systems when that purpose applies. |
| Per-question quiz scores | Not needed to reopen the last lesson. | Keep in separate learning assessment flow if justified. |
| Phone number | Not needed if unused by the feature. | Do not require entry “just in case.” |
| Precise GPS | Not needed for the described scenario. | Do not collect. |
| Second-by-second click history | Not needed to remember lesson position. | Only consider minimal telemetry if a separate assessed purpose exists. |
| Support ticket content | Not needed. | Do not mix support data into progress records. |

**Minimization is not only field count**: it includes collection frequency, observation window, granularity, record count, identifiability, copy count, and recipient count. The PM should ask “if we drop this field, at which step does the feature fail?” and require evidence.

### Do Not Confuse Field Reduction with Dropping Security Controls

Some security logs may need processing under their own basis and purpose to protect accounts. A PM should not demand “delete all logs for privacy” without assessing security needs. Instead, coordinate with Security to define **needed components, duration, access controls, and purpose separation**.

## 9. Data Flows: PMs Must Know Where Data Goes

A diagram showing only “Frontend → Backend → Database” is insufficient when deciding on an activity involving individuals.

~~~mermaid
flowchart LR
    U["B2C/B2B Learner"] --> APP["Web/App"]
    APP --> AUTH["Identity"]
    APP --> LEARN["Learning: progress"]
    LEARN --> DB["Learning DB"]
    LEARN --> EVT["Bounded-schema Event"]
    EVT --> BI["Warehouse / Reporting"]
    LEARN --> NOTIF["Notification"]
    NOTIF --> VENDOR["Email vendor"]
    LEARN --> RIGHTS["Rights & retention workflow"]
    DB --> RIGHTS
    BI --> RIGHTS
    VENDOR --> RIGHTS
    RIGHTS --> EVID["Reconciliation and evidence"]
~~~

For each arrow, the PM should understand:

- **Which data** actually crosses, not just the service name.
- **Have purpose and recipients** been assessed, and are there third parties or subprocessors?
- **Do data sources and subjects** belong to B2C, B2B programs, employees, or third parties?
- **Are there copies/derived data** in caches, BI, search indexes, exports, backups, or models?
- **What are retention periods/criteria** and expiration handling mechanisms?
- **Which systems/partners** will receive an individual’s rights requests?
- **Who owns the flow** and verifies when new consumers are added?

**PMs do not manage every database table.** Yet PMs must require a **reliable data inventory/lineage** and clear ownership whenever new processing impacts the product or users.

## 10. Privacy by Default: Initial States Decided by Product

A design may let users adjust settings, while the **default configuration** already processes more data than expected.

| Design Point | Problematic Default | What the PM Must Require Checking |
|---|---|---|
| **Registration** | Phone number mandatory even though only email is needed. | Which fields are truly required for the service? |
| **Learner profile** | Newly created accounts publish course lists publicly. | Necessary visibility level, permissions, and opt-in expansion. |
| **Marketing** | Newsletter checkbox pre-ticked in an activity requiring affirmative action. | Separate optional activities, consent conditions, and proper defaults. |
| **Analytics SDK** | Optional tools load before required conditions are processed. | Gate on actual state/basis and test network traffic. |
| **B2B reporting** | Every admin sees all courses of people sharing an enterprise domain email. | Scope by tenant/program, test backend authorization. |
| **Push/email notifications** | Display scores or sensitive content on the lock screen. | Minimize content; require authenticated app entry for details. |
| **Export** | Export entire objects “for convenient analysis.” | Export only fields with approved purpose and recipients. |

**Privacy by Default does not mean disabling all core features.** Processing necessary for the service can still occur when conditions and bases are genuinely appropriate. The goal is avoiding **unnecessary expansion of collection, sharing, and tracking** before users choose.

## 11. Transparency and Consent: PMs Own Meaningful Experiences

Privacy notices must be **written accurately for the product and findable at the right moment**. The PM coordinates UX, Content, and Privacy/Legal to determine placement, short notices, detailed notices, choice flows, and execution outcomes.

### Do Not Conflate Different User Actions

| User Action | Meaning to Verify | Product Mistakes to Avoid |
|---|---|---|
| Opening the notice page. | Seeking information. | Recording it as consent to use data for optional purposes. |
| Confirming “I have read.” | May be an acknowledgment step depending on workflow. | Treating it as valid consent for all activities. |
| Turning on newsletter option. | May signal marketing opt-in when statutory conditions are met. | Bundling with account creation or unrelated partner sharing. |
| Withdrawing consent. | Changes validity for consent-based activities. | Turning off UI only while queues/vendors keep sending. |
| Closing account. | Ending or deactivating a usage relationship. | Promising immediate deletion of all data without checking retention duties and secondary systems. |

### Questions PMs Must Bring to UX Reviews

1. Do users understand the **purpose, data types, recipients, retention/criteria, and choices** required by law?
2. Does information appear **before the decision** when processing conditions require it?
3. Can users **refuse optional activities** without manipulation or losing core service inappropriately?
4. Do button labels accurately reflect actual operations?
5. Are accessibility, languages, devices, and B2B users supported?
6. If data is inaccurate, where do users find a path to correct or inquire?

**Do not measure success by “Accept All” rate.** An informed user choosing to decline can be evidence that the choice experience works properly.

## 12. B2B/B2C: PMs Protect Context Boundaries

LearnHub may have learners using **personal accounts** while also taking **enterprise-assigned courses**. A matching email or ID does not make all data eligible for enterprise reporting.

| Flow | Purpose and Recipients to Define | Problem the PM Must Prevent |
|---|---|---|
| Self-purchased courses. | Provide personal learning service and assessed related activities. | Automatically pulling this history into enterprise reports. |
| Enterprise A assigned courses. | Training activity within defined context/relationship. | Reporting outside the program or to unauthorized recipients. |
| Private support tickets. | Resolve learner requests. | Sending ticket content to managers as a progress report. |
| Security login logs. | Protect accounts/investigate per appropriate purpose. | Scoring employee productivity outside assessed purpose. |
| AI dropout risk score. | New inference purpose if deployed. | Turning into HR labels or decisions affecting opportunities. |

### Required Acceptance Criteria

- Enterprise A admins access only **data authorized by tenant and program**, not merely by email.
- Backend must enforce **record-level** permissions, even if the client alters `tenant_id` or `learner_id`.
- Exports and dashboards share the same authorization scope; no full-table `SELECT` “shortcuts” on CSV download.
- Support data, B2C data, and inferred profiles are not merged into reports automatically.
- Explanations given to learners and admins match verified sharing flows.

**Inter-organizational relationships** must be determined by Privacy/Legal and Owners per activity. A PM should not tell learners “the enterprise pays for the service so it owns all data,” as that may be wrong both technically and legally.

## 13. Data Subject Rights: PMs Must Design Executability

A notice page saying “you may access, correct, or delete your data” is insufficient if the product lacks **intake channels, retrieval systems, exception handling, and status updates**.

### Typical Journey

1. Data subject submits a request via settings, email, Support, or relevant channel.
2. System logs receipt timestamp, linking requests from the same person once appropriately verified.
3. Authorized unit assesses identity, right scope, basis, and exceptions.
4. Engineering/Data locates data in primary systems, caches, analytics warehouses, AI, and vendors.
5. Workflow executes under applicable conditions and reconciles evidence.
6. Response team explains outcomes accurately, including pending items or lawful retention where needed.

### What Must the PM Do?

| PM Responsibility | Example Design Decision |
|---|---|
| **Provide a reasonable path** | Privacy settings in account; option for locked or closed accounts. |
| **Avoid over-collection at intake** | Forms do not force ID uploads for every inquiry; proportional verification before sensitive actions. |
| **Traceable data** | New features have clear data lineage and Owners, enabling record lookup upon request. |
| **Avoid breaking other rights** | If someone requests both data export and account deletion, coordinate order before execution per law/procedure. |
| **Substantive status** | Distinguish “received,” “in progress,” “partially completed,” and “evidenced.” |
| **Check partners** | APIs/vendors support requests within obligations and contracts. |

**Response deadlines depend on applicable law**. PMs do not invent a “global standard” number of days; instead, they equip Product Operations with deadline fields, Owners, and alert mechanisms grounded in proper assessment.

## 14. Retention and Deletion: Product Responsibility Does Not End at the Database

When a PM proposes a new data field, they must also ask **when the purpose ends** and **what happens to copies**.

| Data Category | Example Purpose | Rules to Clarify Before Release |
|---|---|---|
| Account profile | Maintain account and access. | Active/termination conditions, valid exceptions, close/delete path. |
| Learning progress | Resume learning, certificates/programs. | Course/program completion milestone and retention per defined purpose. |
| Transaction records | Payments, refunds, and record obligations. | Separate retention duty/criteria; do not use to keep the entire profile forever. |
| Security logs | Account protection and incident detection. | Retention milestone, duration/criteria, access, and valid investigation exceptions. |
| Support tickets | Resolve requests. | Closure milestone, content/attachments, vendor, and retention limit. |
| Analytics events | Measure experience per assessed purpose. | Identifiability, duration, retention in warehouse and SDKs. |
| AI outputs | Recommendations/predictions per dedicated purpose. | Limits on inputs/outputs, recipients, and stale-output update policy. |

### Two False Promises PMs Must Avoid

- **“We immediately delete all data when you close your account.”** This can be false if records must be lawfully retained or copies live in systems with separate workflows.
- **“We keep everything due to legal obligations.”** Specific exceptions do not automatically allow keeping all data beyond purpose.

**Required Product outputs:** list of data categories, trigger events, duration or criteria approved by Owner/legal, systems and recipients, exception conditions, expiration actions, and verification methods. Engineering builds jobs; PM tracks requirement completeness and release evidence.

## 15. Vendors, SDKs, and Partners: No “Black Boxes” in Product Scope

PMs frequently propose integrations to ship fast: email, analytics, chat, payment, AI, CRM. Yet each vendor can introduce **new recipients, new access, derived data, and separate retention terms**.

### Pre-Integration Question Checklist

1. **For what purpose are we engaging the vendor?**
2. **Which exact fields cross over?** Is the full profile needed, or only a target email and message token?
3. **Does the vendor use data for its own purposes** or model training?
4. **Have controller/processor roles** and contractual obligations per activity been determined?
5. **Where is data stored/processed**, and are there subprocessors or transfers requiring assessment?
6. **How are access restrictions, retention/deletion/return, and execution confirmation handled?**
7. **When an incident or privacy request occurs**, who coordinates and via which channel?
8. **Does the SDK auto-fire events**, sending IPs/IDs/cookies beyond what the PRD describes?

### Payload Scope Example

To send a study reminder email, a vendor may need:

~~~json
{
  "template_id": "course_due_reminder_v1",
  "destination_ref": "verified_email_destination",
  "course_display_name": "Data Protection Course",
  "due_label": "Per program deadline"
}
~~~

This is hypothetical data. The vendor **does not by default need** quiz scores, home address, support tickets, full progress, or AI labels. Check whether email content on lock screens/previews could also expose private information.

**PMs do not sign on behalf of Legal/Procurement**, yet should not mark SDKs as “locked” in the backlog before mapping data flows and critical review conditions.

## 16. Analytics and Product Experiments: Measuring Value Without Collecting Everything

PMs need to measure feature effectiveness, yet saying “track everything so we can analyze later” creates granular behavioral data without a specific enough purpose.

| Product Question | Data Potentially Sufficient in a Design | Risk of Over-Broad Approach |
|---|---|---|
| How many learners finished the course? | Completions per appropriate program/term; can be aggregated. | Capturing every click and navigation path unnecessarily. |
| Which submission step fails most? | Error code, step, app version, timestamp, and bounded correlation ID. | Logging full submission content and authentication credentials. |
| How many reminders succeeded? | Template ID, delivery status, needed failure events. | Replicating full learner profiles to an analytics vendor. |
| Can users find the privacy notice? | Task/findability test results and de-identified feedback. | Recording all mouse movements/unnecessary session replays. |
| Which A/B layout helps learners understand choices? | Comprehension/choice clarity from appropriate research. | Optimizing “Accept All” click rates over true understanding. |

### A Good Brief for the Analytics Team

> “We want to know submission success rates by app version within one release to reduce bugs. Propose **minimal events**, appropriate retention, needed identifiability, and ways to avoid capturing assignment content. Any new SDK/consumer must be assessed against purpose.”

**A/B testing** does not exempt transparency or choice duties. Do not create a test arm that intentionally omits mandatory info or uses dark patterns as a control group.

## 17. AI and Profiling: PMs Must Look at Output Consequences

With AI, personal data is not only input fields: **inferred outputs, classification labels, and prediction scores** can attach to individuals and affect how they are treated.

### Scenario: Dropout Risk Score

A prediction score might be used to:

- Suggest lessons or reminders **directly to the learner**.
- Cue academic support advisors within an assessed scope.
- Feed into enterprise reports or employee evaluations.

These three uses differ in **recipients, consequences, purposes, and risks**. A PM must not assume the paying customer is entitled to receive every AI score.

### Questions PMs Must Bring to Model Reviews

1. **Specific purpose and output:** predicting to support or to decide opportunities?
2. **Data sources:** using support tickets, private behaviors, or data collected for other purposes?
3. **Necessity:** would a simpler model with less data deliver enough value?
4. **Bias and reliability:** if inputs contain errors, which groups might the model misclassify?
5. **Explainability:** can signals/limits be stated accurately without fabricating causality?
6. **Recipients:** who sees results and what decisions may they make with them?
7. **Rights and feedback:** how do learners correct wrong data, ask about outcomes, or request review where applicable?
8. **Retention:** lifetimes of inputs, derived data, training sets, and inference logs?
9. **Model changes:** does a new model alter purpose, features, or impact?
10. **PIA/DPIA:** is additional assessment needed before deployment under law and risk level?

Do not frame a prediction as fact: “The learner will drop out due to lack of discipline” cannot be inferred from a risk score. **Correlation, feature importance, and causation** are distinct concepts.

## 18. Risk Assessment, PIA/DPIA: PMs Frame Inputs and Track Safeguards

When a feature may significantly impact individuals, the PM must supply complete facts so authorized teams can **assess Privacy risk and PIA/DPIA obligations**. PMs should not self-label “low risk” merely because no financial data is involved.

### Signals Requiring Escalation for Assessment

| Signal | Why Look Closer? | Inputs PM Must Provide |
|---|---|---|
| Using data with special statutory protection. | Can increase harm or trigger specific conditions. | Data classes, sources, purpose, recipients, subject count. |
| Processing data of children/dependent groups. | Comprehension, choice, and consequences differ. | User journey, representative status, consequences. |
| Large-scale or high-frequency behavioral tracking. | Builds detailed profiles, erodes autonomy, cumulative impact. | Event schema, observation duration, identifiability, retention. |
| AI creating profiles or outputs affecting opportunities. | Risk of misinference, labeling, discrimination. | Model purpose, feature sources, outputs, decision-makers. |
| New data sharing with B2B managers or partners. | Recipient authority and purposes may differ. | Tenant/program scope, data contract, recipient role. |
| Linking data across multiple sources. | Increases re-identification or unexpected discovery. | Data lineage, join keys, derived outputs. |
| Long retention or hard-to-delete data. | Residual profiles and reuse risk. | Retention policy, copies, backups, and vendors. |

These signals are **screening cues**, not a self-executing list of mandatory DPIAs. Evaluate under the actually applicable law.

### What Must the PM Do After the Review?

- Record each **risk scenario** via its pathway of harm to individuals, not merely “high data leak.”
- Convert mitigations into **tickets with Owners and acceptance criteria**.
- Update scope, design, or roadmap if safeguards change how the feature works.
- Define **evidence required before launch**; without test verification, do not mark as “remediated.”
- If residual risk or missing mandatory conditions remain, **escalate to the proper authority**; do not let deadlines override them.

## 19. Privacy PRD: Turning Vague Requests into Actionable Records

In a PRD or equivalent document, the PM need not copy entire legal policies, yet must document **product facts** and leave space for specialist evaluation.

### Recommended Minimum Fields

1. **Problem & expected value:** what problem do users face, and what outcome metric applies?
2. **Purpose ID and description:** what the feature processes data for; separate distinct purposes.
3. **Data subjects:** subject groups (B2C/B2B/employees/third parties).
4. **Data categories and sources:** directly collected, observed, obtained externally, inferred; mandatory/optional fields.
5. **Excluded by design:** data considered unnecessary for this purpose.
6. **Recipients/access:** who can read, which organizations receive reports, tenant/program scoping.
7. **Legal/Privacy review:** bases/conditions still to verify, Owner, and decision.
8. **Notice/choice UX:** notice text, timing, choices, and change/withdrawal where applicable.
9. **Retention & rights:** duration or criteria, triggers, copies, rights execution path.
10. **Vendor/AI/transfer:** external systems, derived data, risks, and review points.
11. **Tests/metrics:** needed evidence, release-blocking criteria, monitoring metrics.
12. **Change triggers:** adding fields, consumers, models, purposes, or durations.

### YAML Template for a Feature Record

~~~yaml
feature_id: LEARN_REMINDER_01
service_name: SECURITY_DATA_PROTECTION_PRIVACY
document_status: DRAFT_NOT_FOR_RELEASE
product_owner: learning_product_team
user_problem: learner_needs_reminder_for_assigned_course_deadline
business_goal: improve_course_completion
processing_purposes:
  - id: ASSIGNED_COURSE_REMINDER
    description: notify_learner_before_assigned_course_due_date
data_subject_groups:
  - learner_in_assigned_program
data_categories_required:
  - learner_reference
  - assigned_course_reference
  - course_due_date
  - completion_state
excluded_from_this_purpose:
  - precise_location
  - support_ticket_content
  - raw_keystrokes
  - external_employment_profile
recipients:
  - authorized_notification_service
  - approved_delivery_provider_minimum_fields
b2b_scope: assigned_program_only
privacy_default: do_not_expand_optional_tracking
legal_basis_review: PENDING_LEGAL_PRIVACY_ASSESSMENT
notice_review: PENDING
retention_policy_ref: TO_BE_APPROVED
rights_workflow_ref: PRIVACY_REQUESTS
vendor_review: PENDING_IF_EXTERNAL_SERVICE
data_owner: learning_data_owner
acceptance_tests:
  - no_cross_tenant_export
  - no_unapproved_fields_in_payload
  - correct_reminder_condition
  - retention_and_rights_workflows_verified
release_gate: BLOCK_UNTIL_REQUIRED_REVIEWS_AND_TESTS_PASS
review_triggers:
  - add_field
  - add_recipient
  - new_ai_feature
  - material_purpose_change
  - retention_change
~~~

Fields marked `PENDING`, `TO_BE_APPROVED`, and `DRAFT_NOT_FOR_RELEASE` indicate **incomplete assessment**; do not use this hypothetical template as a live production config. A purpose code is a traceability tool, **not a self-created processing basis**.

## 20. Backlog and User Stories: Privacy Is Not “Nice to Have”

Adding requirements to the backlog is useful only with an Owner, priority, and **testable criteria**.

### Example User Story

> As a learner, I want to receive reminders before assigned course deadlines so I do not miss completion dates.

Having only the acceptance criterion “can send email” is inadequate.

| ID | Acceptance Criterion | Verification |
|---|---|---|
| **AC-PM-01** | Only learners in relevant assigned programs are selected for reminders. | Test dataset with B2B/B2C and distinct tenants. |
| **AC-PM-02** | Reminder condition relies on defined due dates and completion states. | True/false tests and delayed progress sync. |
| **AC-PM-03** | APIs/events sent to vendors contain no out-of-allowlist data. | Inspect payloads and redacted network traces. |
| **AC-PM-04** | Recipients are resolved via approved channels and permissions. | Test wrong account, wrong tenant, wrong template. |
| **AC-PM-05** | Notification content does not expose scores or sensitive info in out-of-app previews. | UX/security tests on target devices. |
| **AC-PM-06** | Confirmed retention policy exists for delivery states and copies. | Check job, vendor TTL, and Owner. |
| **AC-PM-07** | Feedback path exists when progress is wrong, plus related workflows. | End-to-end test correcting progress and sync. |
| **AC-PM-08** | Any activity relying on optional choice is gated on live state as needed. | Test decline/withdrawal, queues, and vendors. |
| **AC-PM-09** | Adding AI scores or new recipients triggers pre-change review. | Review triggers in schema/scope change process. |

### Definition of “Done”

“Done” is not just running code. For features processing personal data, demonstrate that **purpose and scope are clarified, mandatory conditions reviewed, permissions and defaults tested, data flows match docs, and no unresolved blockers remain**. Evidence rigor must match the activity and organizational workflow.

## 21. Release Gate: PMs Decide Readiness Within Delegated Scope

PMs often face launch pressure, yet should not turn privacy uncertainty into “another team will fix it later.”

### Sample Gate Check

~~~mermaid
flowchart TD
    A["Feature ready for release review"] --> B{"Purpose, data scope, and Owner clear?"}
    B -->|"No"| HOLD["Block risky scope, supply missing info"]
    B -->|"Yes"| C{"Legal/Privacy conditions addressed?"}
    C -->|"No"| HOLD
    C -->|"Yes"| D{"API, access, UX, SDK, retention tests PASS?"}
    D -->|"No"| HOLD
    D -->|"Yes"| E{"Vendor/AI and residual risks reviewed if applicable?"}
    E -->|"No"| HOLD
    E -->|"Yes"| F["Release per authorized decision"]
    F --> G["Monitoring, individual rights, and change review"]
    HOLD --> H["Revise design or reduce scope"]
    H --> A
~~~

**PMs do not unilaterally approve lawfulness.** A PM may decide to drop a module, hide a feature, or delay a release within delegated authority while coordinating specialists to confirm conditions. An internal “risk acceptance” cannot substitute for a mandatory statutory requirement.

### When Deadlines Conflict with Controls

The PM may consider options:

- **Drop the risky item from the release**: e.g., send simple rule-based reminders, postpone AI scores.
- **Reduce data and recipients**: exclude inferred data from enterprise exports prior to assessment.
- **Switch vendors or technical flow** if payloads cannot be adequately minimized.
- **Complete review/testing** before enabling, using feature flags only if guaranteed no out-of-scope processing happens while off.
- **Do not release the activity** until legal or individual-protection conditions are satisfied.

“Feature flag off” is insufficient if the SDK already loads and collects data before users toggle the feature.

## 22. Harm to Individuals: PMs Must Factor Harm into Product Value Decisions

A “technically working” feature can still cause harm via **misinference or authorized users applying data out of context**.

| Product Activity | Potential Harm to Individuals | PM’s Role |
|---|---|---|
| AI dropout risk scores sent to enterprise managers. | Mislabeling, lost training opportunities, or adverse evaluation. | Re-examine purpose, recipients, uncertainty, correction path, and use limits. |
| Dashboards over very small groups. | Re-identification from aggregates, exposing personal progress. | Require group-threshold/permission checks and inference analysis. |
| Behavioral SDK logging every action. | Surveillance beyond expectation, loss of autonomy, chilling effects. | Reduce events, duration, identifiability; check purpose and notice. |
| Support data routed to marketing. | Targeted via private issues; reluctance to seek help. | Define new purpose and assess appropriateness before use. |
| Rejecting rights requests due to wrong channel. | Loss of access, edit/delete, or data control. | Design multi-channel intake and proper routing. |
| Not deleting stale inferred scores. | Inaccurate profiles keep propagating, prolonged harm. | Require data lineage, output updates, and retention. |

**Risk to the company** (revenue, fines, reputation) does not replace **risk to individuals** (safety, opportunity, dignity, psychological impact, autonomy). PMs must ensure reviewers see both, rather than picking features merely because organizational costs appear low.

## 23. When Incidents, Rights Requests, or User Feedback Occur

The PM is not necessarily the Incident Commander, DPO, or DSAR responder, yet PM features and decisions can **create or reduce risk**.

### When Processing Discrepancies Are Discovered

For example, the system sends B2C progress into B2B reports. The PM must:

1. Coordinate with Security/Incident Response/Privacy per workflow; **do not hide events or destroy evidence**.
2. Identify affected feature scope, flows, and versions.
3. Propose halting/limiting the feature or emergency mitigation within authority.
4. Provide Product source-of-truth on intended purpose, recipient scope, and usage.
5. Coordinate root-cause fixes in the backlog; ensure regression tests and re-enable criteria.
6. Leave assessment of incident notification duties and stakeholder communications to authorized focal points per law.

### When Individuals Report Inaccurate Data

Do not simply reply “the system is right per the algorithm.” The PM must check **correction paths, sync delays, impact of erroneous outputs on recipients, and honest explanations**. If the API updated yet BI/vendors still hold stale copies, do not claim “fixed everywhere” without evidence.

### When Users Request Deletion

The PM must know which features can delete data, which create copies, and what happens when an account closes. Statutory exceptions require the right focal point; yet the PM must **build execution paths and status visibility**, rather than leaving policy on paper.

## 24. Measuring PM Effectiveness on Privacy

Do not measure by “number of Privacy forms signed” or “number of users consenting to sharing.” Measure **decision quality, prevention capability, and evidence the product behaves properly**.

| Metric/Observation | What It Tells You | Interpretation Limit |
|---|---|---|
| **Purpose clarity in PRDs** | Do new activities have specific enough purposes and Owners? | Presence of metadata does not prove lawful basis. |
| **Pre-build data reduction requests** | Were less intrusive options considered? | Do not optimize for “fewest fields” if it breaks core function or security. |
| **% of features with reviewed data contracts** | Are fields and recipients controlled? | Must inspect actual payloads, not only docs. |
| **B2B/B2C auth bugs caught pre-release** | Prevents cross-tenant exposure. | Low bug counts can reflect weak testing, not safety. |
| **Notice vs. actual flow drift** | Does transparency match the product? | One severe gap can outweigh many minor issues. |
| **% of retention and DSAR flows tested** | Can edit/delete/access execute within scope? | Job success does not guarantee all copies handled. |
| **Time to close risk blockers** | Does Product prioritize issues and Owners? | Do not downgrade severity on paper to game KPIs. |
| **User comprehension/choice usability** | Do notices and settings enable real action? | High “Accept” click rates do not prove better transparency. |
| **Post-change vendor/AI/schema reviews** | Are new activities caught early? | Do not treat all changes as equal risk. |

**KPIs can also cause harm** if they incentivize PM teams to hide rights requests or maximize consent opt-ins. Combine quantitative tracking with qualitative checks, audits, and user feedback.

## 25. End-to-End Case Study: PM Redesigns LearnHub Study Reminders

**Hypothetical context:** LearnHub serves B2C learners and B2B enterprises. One customer requests “a dashboard predicting which employees are at risk of failing to complete courses, updated daily, with as much data as possible.” This holds business value yet carries an **unclear purpose and high potential impact on individuals**.

### Step 1 — Separate the Business Problem from the Data Solution

**Problem:** help learners finish courses on time.  
**Do not assume:** must build individual AI scores, track continuous clicks, or expose full profiles to HR.

The PM forms a product hypothesis: “Reminders using course deadlines + completion status can improve outcomes with far less data.” Validate value via a trial with appropriate purpose/conditions before expanding into complex prediction.

### Step 2 — Build a Purpose–Data–Recipient Matrix

| Purpose | Data to Assess | Recipients | PM-Proposed Boundary |
|---|---|---|---|
| Remind learners before due date. | Account ID, assigned course, deadline, completion state. | Learner, notification service. | No GPS, tickets, or AI scores needed. |
| B2B program progress report. | Program learner ID, authorized completion state. | Authorized program administrators. | Exclude self-bought courses and tickets. |
| Measure reminder effectiveness. | Send/success events and necessary outcome metrics. | Authorized analytics team. | Do not build detailed behavioral profiles. |
| Predict dropout risk if considered later. | Feature sources and outputs requiring fresh review. | Undecided. | Block scope until AI/risk/basis review. |

### Step 3 — Walk Processing Paths with Engineering

The PM requires the flow: Learning Service decides who is due, Notification Service creates a minimal message, email provider receives only delivery fields, and B2B reports stay program-scoped. The Data team presents event schemas, BI copies, and retention schedules; the PM does not pick retention numbers unilaterally before approved policy exists.

### Step 4 — Write Just-in-Time Info with UX/Privacy

Learners receiving reminders should understand why: **course deadline approaching and system has not recorded completion**. Clarify this is learning support, not an employee performance judgment. Learners have a path to check/correct wrong progress; messages do not leak sensitive scores over inadequately protected channels.

### Step 5 — Separate Risk Decisions

The customer wants AI scores for employee evaluation. The PM marks **this request out of current scope** and routes to Privacy/Legal to assess purpose, basis, employment context, recipients, and harm. Do not add `dropout_risk_score` to reports simply because an internal model exists.

### Step 6 — Write Acceptance Tests and Release Gate

| Test ID | Scenario | Expected Outcome |
|---|---|---|
| **LH-PM-01** | Learner finished lesson, yet report sync lags. | Reminder rules and error handling do not mis-send or misstate uncontrollably. |
| **LH-PM-02** | One account holds both personal and B2B courses. | Only program courses appear in enterprise reports. |
| **LH-PM-03** | Client alters `tenant_id` on export API. | Backend blocks unauthorized access. |
| **LH-PM-04** | Email vendor receives reminder event. | Payload contains only allowlisted fields. |
| **LH-PM-05** | Secondary analytics SDK enabled. | Does not collect/send before corresponding processing conditions are met. |
| **LH-PM-06** | Learner fixes wrong progress. | Workflow updates and tracks dependent copies/outputs. |
| **LH-PM-07** | Reminder data hits retention limit per approved rule. | Cleanup job and reconciliation operate within scope. |
| **LH-PM-08** | Product asks to add AI scores to reports. | Triggers fresh scope and risk review; does not auto-ship. |

### Step 7 — Launch Lower-Risk Version First

The PM can decide to **ship transparent rule-based reminders first**, with required conditions approved and tested, rather than waiting to build high-impact AI scores. Post-launch, track reminder effectiveness, sync bugs, privacy feedback, and rights requests to inform next steps.

### Step 8 — Requirement Changes After Three Months

Suppose a partner asks to use reminder data to train their marketing model. **This is no longer the original service flow**. The PM must trigger review of the new purpose, basis, recipient, contract, data types, and impact; do not allow it merely because “we already have the data.”

**Case lesson:** A PM creates value not only by shipping many features fast, but by **framing the right problem, choosing sensible scope, preventing data misuse, and keeping the product explainable, correctable, and erasable when needed**.

## 26. When PM and Stakeholders Hold Conflicting Priorities

In practice, conflicts require transparent resolution.

| Scenario | Improper Response | Direction PM Should Take |
|---|---|---|
| Sales promises “customers can view all data.” | Agree immediately and ask devs to open exports. | Check contract scope, basis, recipients, B2B boundaries, and consequences. |
| Data wants to retain raw events forever. | Agree because “future analytics are useful.” | Define current purpose, aggregation, retention, and future collection options. |
| Legal/Privacy asks for more review near launch. | Label low risk and skip it. | Clarify blockers/conditions, trim scope, decide within authority, leave evidence. |
| Engineering says deleting from backups is hard. | Promise users “instant deletion everywhere.” | Assess feasibility, backup/restore rules, and realistic responses per law/policy. |
| UX wants only one “Accept All” button. | Pick layout maximizing conversion without reviewing purpose. | Check conditions, granular choices when required, voluntariness, and comprehension tests. |
| Support sees learners reporting wrong AI scores. | Reply “model is tested, surely accurate.” | Coordinate checking source data, uncertainty, impact, and correction/review paths. |
| Vendor says data “is encrypted so zero privacy risk.” | Skip purpose and scope review. | Inspect transferred fields, reuse rights, recipients, and retention beyond security. |

### Distinguishing Permitted Trade-Offs from Missing Mandatory Conditions

A PM may decide **feature prioritization** and lower-data alternatives, yet cannot “trade off” mandatory legal obligations for launch speed. When processing conditions are missing, the right choice may be **not collecting the data, not enabling the feature, or delaying** until met.

## 27. Product Manager Anti-Patterns

1. **“Privacy is Legal’s job.”** PM fails to describe purpose/data so nobody has inputs to evaluate.
2. **“Once we have consent, anything goes.”** Ignores specific purpose, proper basis, minimization, and rights.
3. **“Collect now, figure out uses later.”** Builds huge profiles lacking proven need.
4. **“No names means anonymous.”** Ignores persistent IDs, IPs, cookies, inferred data, and linkability.
5. **“Frontend hides it so it’s not shared.”** APIs, exports, and events may still return excess data.
6. **“Every B2B customer sees everything because they pay.”** Conflates purpose scope, tenants, and B2C data.
7. **“The AI model is accurate so there’s no risk.”** Ignores recipients, impact, error-affected groups, and explainability limits.
8. **“Vendor has good security so send whatever.”** Security does not substitute for basis/purpose/data limits.
9. **“DPIA/PIA done, no need to test.”** Safeguards remain unbuilt or flows changed.
10. **“Single privacy review at project end.”** Blocks too late once schemas, SDKs, and partners are locked.
11. **“Deletion ticket closed means deleted everywhere.”** No reconciliation across BI, caches, backups, and vendors.
12. **“Ship first, fix the notice later.”** Disclosures and conditions may be required prior to processing.
13. **“Keep everything for evidence.”** Fails to classify purposes, data types, and retention periods.
14. **“High Accept click rate equals good UX.”** Dark patterns or vague notices inflate clicks while eroding choice.
15. **“No complaints means low risk.”** Users may not know how to act or find rights channels.
16. **“One generic Owner is enough.”** Unclear who owns schemas, retention, vendor flows, and rights handling.
17. **“No breach means no privacy harm.”** Harm can still arise from excessive surveillance, misinference, or technically authorized out-of-context use.
18. **“PM self-accepts all risks.”** Exceeds specialist authority and governance processes.

## 28. Practice Exercises with Solutions

### Exercise 1 — Who Does What When Adding a Field?

**Scenario:** Sales asks to add `date_of_birth` to the learner signup form for “future personalization.”

**Suggested solution:** PM asks for specific purpose and value, evaluates lower-data options, and marks the field out of scope if not yet needed. Privacy/Legal reviews processing conditions when an activity is genuinely proposed; Engineering does not add columns just because Sales asked. If an approved purpose exists, add UI/notice/retention and tests.

### Exercise 2 — Privacy Review Approved, Yet API Leaks Extra Fields

**Scenario:** Privacy approved a resume-learning feature needing only lesson ID and status, yet the API response returns email, phone, and support notes.

**Suggested solution:** PM treats this as design-vs-implementation drift, files a blocker/bug with tests; Engineering fixes allowlists and backend authorization, Privacy assesses exposure scope if needed. Do not declare completion merely because a review sign-off exists.

### Exercise 3 — B2B Wants Personal Course History

**Scenario:** Enterprise A’s admin asks to export all courses employees ever took, including self-purchased ones.

**Suggested solution:** PM does not infer rights from payment; examines purpose, party relationships, program scope, applicable data/law, and technical permissions. Proposes a report restricted to required fields and authorized program courses; escalates expansion requests to Privacy/Legal.

### Exercise 4 — Consent Withdrawn, Yet SDK Still Runs

**Scenario:** A user turns off optional analytics. The UI saves successfully, yet the SDK and event bus still transmit identifiers.

**Suggested solution:** PM classifies this as a critical enforcement bug; coordinates Engineering/Privacy to halt choice-dependent activities as needed, checks queues/vendors, and fixes end-to-end tests. Do not treat UI toggle state as proof of compliance.

### Exercise 5 — Can the PM Decide “No DPIA Needed”?

**Scenario:** The team plans to rank employees with AI scores; the PM thinks it is just learning progress data so no impact assessment is needed.

**Suggested solution:** PM must supply facts and risk screening, routing to Privacy/Legal/DPO where present. PIA/DPIA obligations cannot be inferred from data labels or PM opinion alone; examine purpose, impact, decision automation, recipients, and applicable law.

### Exercise 6 — Retention Undefined

**Scenario:** A feature storing inferred scores is ready, yet nobody defined retention; Data suggests keeping forever to retrain models.

**Suggested solution:** PM asks Data Owner/Privacy/Legal to define retention criteria and processing conditions, evaluates shorter/aggregated storage, clarifies copies; puts retention rules and tests into the release gate. Do not guess a duration or launch thinking “we’ll delete later.”

### Exercise 7 — Customer Wants Results “ASAP”

**Scenario:** An enterprise wants the predictive dashboard this term, while cross-tenant tests do not exist yet.

**Suggested solution:** PM does not drop critical safeguards. Can defer the dashboard, launch a scoped and properly tested progress report, or reduce data/recipients. If mandatory risks remain unaddressed, do not launch that activity.

### Exercise 8 — Post-Launch Complaint

**Scenario:** A learner says their company received a wrong AI score and denied them an advanced course.

**Suggested solution:** PM coordinates with privacy focal points, Support, Data/AI, and B2B to trace data, recipients, purpose, and consequences; does not assume all scores are accurate. Prioritize stopping ongoing harm within authority, fixing bugs, providing review/rights paths where applicable, updating the risk register and tests.

## 29. PM Pre-Proposal and Pre-Release Checklist

- [ ] **Purpose:** clearly stated one or more separable purposes, not merely “optimize experience”?
- [ ] **Value and alternatives:** evaluated ways to achieve the goal with less data or less sharing?
- [ ] **Subject groups:** distinguished B2C/B2B, employees, children, or third parties where relevant?
- [ ] **Data categories:** identified direct/observed/third-party/inferred sources, granularity, and unneeded fields?
- [ ] **Legal basis and conditions:** reviewed by authorized focal points, with unconfirmed items tracked?
- [ ] **Processing flows:** data map includes relevant recipients, SDKs, events, BI, caches, exports, AI, vendors, and backups?
- [ ] **Access controls:** tested record-level, tenant, program scope, not relying on client filters alone?
- [ ] **Privacy by Default:** initial states restrict optional processing/sharing per applicable conditions?
- [ ] **Transparency:** UX and notices accurately describe data, purposes, retention, recipients, and rights?
- [ ] **Choice:** consent-dependent activities are separated, recorded, and genuinely revocable where applicable?
- [ ] **Retention:** each data category has triggers, duration/criteria, Owner, exceptions, and delete/restrict paths?
- [ ] **Individual rights:** intake channels, verification, data lookup, edit/delete, and accurate status replies exist?
- [ ] **Vendors:** reviewed purpose, payloads, roles, subprocessors, transfer conditions, and deletion/rights support?
- [ ] **AI/analytics:** evaluated inferred data, semantic limits, bias, recipients, and potential harm?
- [ ] **PIA/DPIA/risk:** completed screening, escalation, and safeguard tracking per process when needed?
- [ ] **Acceptance criteria:** concrete tests exist for data fields, recipients, access control, SDKs, and retention?
- [ ] **Release readiness:** mandatory blockers resolved; decisions have proper authority and evidence?
- [ ] **Monitoring:** mechanisms catch notice–system drift, deletion errors, cross-tenant leaks, and user feedback?
- [ ] **Change management:** adding fields, models, purposes, vendors, or recipients triggers re-review?
- [ ] **Decommission:** plan exists to end purposes, remove integrations, and handle copies upon feature retirement?

## 30. Summary

**The Product Manager’s privacy responsibility is ensuring the product is not only useful, but also has clear purposes, proportional data processing, bounded sharing, transparency, executable rights, and verifiability.** The PM bridges business needs with design, engineering, legal, operations, and impact on individuals; **they do not become the DPO, controller, or legal-basis approver merely because they own the roadmap**.

A PM executing Privacy by Design well can answer and evidence the chain: **Why is the feature needed? → Which data is required? → Who may receive and use it? → What are the defaults? → When does data lifecycle end? → How do users understand/choose/correct/delete? → What residual risks remain? → What evidence confirms release conditions?**

**Remember:** Privacy is not a backlog label; it is a **collection of owned decisions** running from discovery to feature retirement. PMs do not do everything themselves, yet must proactively ask the right questions, coordinate the right specialists, bake requirements into the product, and never declare work done until the system proves it processes data within scope.
