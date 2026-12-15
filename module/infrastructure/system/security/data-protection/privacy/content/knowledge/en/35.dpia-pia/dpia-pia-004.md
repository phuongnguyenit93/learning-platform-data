# Assessing Necessity and Proportionality

> **Chapter:** DPIA and PIA  
> **Scope:** Protecting privacy throughout the entire personal data lifecycle, from purpose specification, collection minimization, transparent notice, and Privacy by Design to managing sharing, retention, deletion, and fulfilling data subject rights.

## 1. Why Must a DPIA/PIA Assess Necessity and Proportionality?

When designing a new feature, product teams usually know what data they **can** collect: GPS, interaction history, photos, voice, contacts, device info, learning behavior, or AI-inferred data. Yet technical ability to collect does not mean that data is **necessary** to deliver the feature; and a useful purpose does not automatically justify every form of tracking.

**Assessing necessity and proportionality** is a critical step in a Data Protection Impact Assessment (**DPIA**) or Privacy Impact Assessment (**PIA**). This step requires the implementation team to prove three things:

1. **Specific and appropriate purpose:** What need are we solving, for whom, on what processing basis, and within what limits?
2. **Necessity:** Why are the proposed processing activity and data fields genuinely needed to achieve that purpose? Is there an option using less data that still reasonably achieves the goal?
3. **Proportionality:** Even when a valid processing reason exists, are the scope, granularity, duration, number of people with access, sharing, and privacy impact balanced against the legitimate benefit sought?

For example, a weather forecast app wants to display weather for the user's area. That goal does not necessarily require recording exact GPS coordinates every 30 seconds and keeping multi-year history. If only a city name or one-time approximate location is needed, continuous collection may fail the necessity and proportionality test.

### Learning Objectives

After this lesson, learners will be able to:

- Distinguish **lawful / having a processing basis**, **necessary**, **proportionate**, and **residual risk**.
- Formulate verification questions for each data field, processing flow, recipient, and retention period.
- Compare the current option against less intrusive solutions, including no-data-collection options.
- Evaluate benefits, degree of intrusion on individual rights, and effectiveness of safeguards.
- Document rationale, evidence, decisions, and re-assessment plans using a verifiable template.
- Apply the process to location, analytics, children's data, sensitive data, and automated processing activities.

## 2. Understanding the Foundational Concepts Properly

| Concept | Core Question | Example |
| --- | --- | --- |
| **Processing purpose** | Why does the organization process data and what valid outcome does it seek? | Suggest stores near the user's location. |
| **Valid processing basis** | Does the activity meet applicable legal conditions for processing? | Must identify the basis suited to the activity and jurisdiction; do not guess from feature name. |
| **Necessity** | Are this data, granularity, and operation genuinely needed to achieve the purpose? | Is city enough or are exact coordinates needed? |
| **Proportionality** | Is the intrusion measured and weighed against the rights and interests of involved people? | Continuous GPS tracking when only selecting an address may be disproportionate. |
| **Data minimization** | Is data collected and processed limited to what is needed for the purpose? | Take only delivery address, not the entire contacts list. |
| **Purpose limitation** | Is data used strictly for the specified and notified purposes? | Location for delivery cannot automatically be used for ad targeting. |
| **Storage limitation** | Is data retained only as long as truly needed and per applicable duties? | Delete temporary coordinates once the drop-off point is set if retention is unneeded. |
| **Residual risk** | After controls, what risk to individuals remains? | Aggregated reports may still expose members in very small cohorts. |

**Necessary does not mean "useful," "convenient," or "might be usable in the future."** A field might help the product team study behavior yet not be needed for the stated purpose. Conversely, some processing activities are necessary for the core function yet still must **reduce scope and add safeguards** to achieve proportionality.

### 2.1. Distinguishing from Legal Basis Assessment

Organizations may need to identify a legal processing basis, consent conditions, limits on sensitive data, or sectoral duties. **The necessity and proportionality test does not replace identifying a valid processing basis.** A user clicking agree does not automatically make an overly broad, non-transparent, or unnecessary activity appropriate. Nor should one assume every business-helpful activity is "necessary for contract performance."

For certain processing bases, proving "necessity" is a legal condition with specific meaning. Additionally, a balancing test of interests (if required by applicable law) may be a separate exercise with its own criteria. When deploying in real products, record the **jurisdiction, processing basis, and applicable rules**, confirmed by privacy/legal leads.

### 2.2. DPIA and PIA May Differ by Framework

DPIA is typically used for impact assessments under data protection laws with specific requirements; PIA can be a broader term for privacy assessments in design. Components, mandatory conditions, forms, consultation rights, and approval procedures can vary across legal systems and organizational policies. This lesson presents a **practical assessment methodology**, not a legal template applied uniformly everywhere.

## 3. Preparation: Know Exactly What the System Processes

One cannot conclude "necessary" without knowing what data is collected and where it goes. Prior to assessment, the implementation team needs a **processing activity map**:

| Component to Describe | Example in a Delivery App |
| --- | --- |
| **Data subjects** | Orderer, recipient, delivery driver, people appearing in delivery photos. |
| **Specific purpose** | Suggest delivery address, dispatch orders, confirm delivery. |
| **Data source** | Address form, GPS on user request, partner systems. |
| **Data fields** | Coordinates, address, recipient name, phone number, delivery timestamp. |
| **Processing operations** | Collect, validate, compute distance, display, store, query, share, delete. |
| **Storage locations** | Device, API, database, cache, backups, analytics platforms. |
| **Recipients** | Authorized ops team, delivery carrier, map service. |
| **Granularity/frequency** | Approximate or exact location; one-time or continuous updates. |
| **Retention duration** | By purpose of each field; must be defined instead of indefinite default. |
| **Rights and choices** | Manual address entry, deny GPS, access/rectify/delete where entitled. |
| **Safeguards** | TLS, authorization, encryption, purpose separation, no raw data in logs. |

Beyond the primary database, examine **SDKs**, cookies, analytics events, logs/tracing, exports, queues, crash reports, backups, and AI-generated data. A feature seeming to use GPS only to set an address might be sending coordinates plus device IDs to a third party via an SDK; in that case the initial data map is incomplete and necessity conclusions will be wrong.

### 3.1. Defining a Small Enough "Unit of Assessment"

Do not assess an entire project with one sentence: "The app needs customer data." Split **purpose → processing activity → data fields → recipients → retention duration**. For example:

- Purpose A: Suggest pickup point → approximate location on button tap → transient processing → no history stored.
- Purpose B: Track delivery status → order status and timestamps → retained per operational policy.
- Purpose C: Measure ads → identifiers and conversion events → requires separate assessment of purpose, choice, and sharing.

If one field serves multiple purposes, each purpose needs its **own justification and enforced limits**. One cannot borrow delivery necessity to justify advertising analytics.

## 4. Overall Assessment Methodology

The process can be structured into seven connected steps:

```mermaid
flowchart TD
    A[Define purpose and processing basis] --> B[Map data and usage flows]
    B --> C[Assess necessity of each activity]
    C --> D[Compare less intrusive options]
    D --> E[Assess proportionality and impact]
    E --> F[Propose controls and measure residual risk]
    F --> G{Acceptable within applicable framework?}
    G -->|Yes, sufficient evidence| H[Record decision, launch conditions, and monitoring]
    G -->|Insufficient| I[Change design, reduce data, or stop activity]
    I --> C
    H --> J[Re-assess upon changes or new evidence]
    J --> B
```

The outcome does not have to be "accept" or "reject" for the whole project. It is possible to approve address suggestion using approximate location, require revising logging mechanisms, and reject continuous tracking for ads within the same product.

### 4.1. Three Output Categories to Keep Separate

1. **Necessity conclusion:** Are the activity and data types needed at the current scope?
2. **Proportionality conclusion:** Are the expected impacts acceptable after weighing individuals' rights and mitigation measures?
3. **Residual risk assessment:** Which risks remain plausible, at what level, who is accountable, and what action is needed?

An activity can have a clear purpose and be necessary yet still require major changes to become proportionate. Conversely, an unnecessary activity should not be "legitimized" merely via encryption, access controls, or nominal consent.

## 5. Testing Necessity: Must This Data Really Be Processed?

### 5.1. Start with Measurable Goals

Phrase the goal specifically enough to know when it has been met:

| Vague Goal | Specific, Evaluable Goal |
| --- | --- |
| "Improve experience" | "Display three stores near the user-selected area." |
| "Increase security" | "Detect failed login attempts within a reasonable time window." |
| "User analytics" | "Measure checkout completion rate by UI version." |
| "Personalize learning" | "Recommend the next lesson based on missed questions in the current course." |
| "Save just in case" | Not yet a clear enough purpose; must specify a business need or drop. |

The vaguer the goal, the easier it leads to over-collection, uncontrolled reuse, and inability to set deletion timelines.

### 5.2. Apply the "Why?" Question Set

For **each field**, ask in turn:

1. **Why needed?** Which outcome does this field directly contribute to?
2. **What if omitted?** Does the function stop working, degrade significantly, or still reasonably meet the goal?
3. **Can less be taken?** Use age bracket instead of birth date, city instead of GPS coordinates, status instead of private content?
4. **Can it be collected later?** Read camera only when clicking scan, request location only when clicking near me?
5. **Can it be processed on-device or aggregated?** Avoid sending raw data to servers?
6. **Is identity linkage needed?** Can request IDs, evaluated anonymous statistics, or pseudonymous data be used?
7. **Does it need to be stored?** Can data be processed in memory and discarded, or only results saved?
8. **Does it need to be shared with third parties?** Is there an internal option or does the recipient need only reduced-detail results?

To conclude necessity, the team must have **reasoning and evidence**: functional specs, technical tests, alternative evaluations, or verified obligations. "Marketing wants more data" is a business wish, not proof that granular data is necessary.

### 5.3. Assessing Necessity Across Dimensions

| Dimension | How to Test | Example Change |
| --- | --- | --- |
| **Data type** | What info is needed to reach the goal? | No birth date needed when only checking age eligibility. |
| **Granularity** | What precision level is needed? | Use regional location instead of exact GPS for weather forecasts. |
| **Frequency** | Needed continuously or event-driven? | Send hourly error counts instead of logging every user action. |
| **Timing** | Can capture wait until user starts the feature? | Open mic only when user actively records audio. |
| **Subject scope** | Need to process every user? | Run controlled tests with small samples and minimal data. |
| **Linkability** | Need persistent IDs across sessions/devices? | Measure latency using short-lived request IDs. |
| **Retention** | How long needed to fulfill purpose? | Delete temporary location after suggesting an address. |
| **Recipients** | Who genuinely needs raw data? | Send aggregated results to dashboards instead of per-person tables. |

### 5.4. Assessing Alternatives: Not Just Asking "Is There Another Way?"

Compare **effectiveness in achieving the goal, intrusiveness, reasonable operational cost, feasibility, and residual risk**. Not all alternatives are equal, yet developers must explain why a lower-data option falls short.

Example: measuring search bugs with logs holding full user search queries helps reproduce some bugs, but queries can reveal health, financial, or family issues. One can try error codes, timestamps, query types, request IDs, test data, and reproduction in internal environments first. Only when a defined need exists should adding data in a strictly limited scope with tighter protections be considered.

## 6. Testing Proportionality: Is the Scope of Intrusion Balanced?

Suppose GPS is deemed necessary for navigation. That **does not automatically allow** capturing background location when the user is not navigating, keeping routes for years, or sharing with ad networks. Proportionality requires weighing the level of impact on individuals against the actual legitimate benefits and purposes achieved.

### 6.1. Factors Requiring Consideration

| Factor | Check Question |
| --- | --- |
| **Benefit and importance of purpose** | Does the data deliver an essential service, protect safety, or only tweak a minor detail? Who genuinely benefits? |
| **Degree of intrusion** | Does the data reveal private life, health, relationships, location, or detailed behavior? |
| **Reasonable user expectations** | Can users predict which data is collected, under what circumstances, and for what? |
| **Autonomy and choice** | Can users refuse, change, use another option, or withdraw choice where applicable? |
| **Vulnerable subjects** | Are children, patients, or people at risk of surveillance, stigma, or dependency involved? |
| **Degree of automation** | Is data used to profile, classify, infer, or make decisions affecting entitlements? |
| **Scale and continuity** | Collected once or continuously over years? Linked across sources/devices? |
| **Recipients and control** | Does data flow to ad vendors, foreign partners, or many internal departments? |
| **Consequences if wrong/leaked** | Could it cause fraud, stigma, financial loss, physical danger, or lasting harm? |
| **Mitigation measures** | Do encryption, access control, masking, retention limits, and reduced precision genuinely reduce risk? |
| **Accountability** | Can decisions be proven and revisited when tech or purposes change? |

Do not assume "high business value" automatically overrides user privacy rights. A product may need to redesign or drop certain processing methods even if they carry revenue potential.

### 6.2. Three Practical Questions for Proportionality

**Question A — Properly scoped?** If location is needed only when the customer opens a map, 24/7 background permission is usually broader than necessary. If one prescription photo is needed, permission to read the entire photo library causes disproportionate intrusion.

**Question B — Appropriate safeguards and choices?** An analytics tool collecting detailed children's data and sending it to multiple recipients is harder to defend if it lacks access limits, age-appropriate notices, and data-minimization measures.

**Question C — Major consequences remain despite safeguards?** Strong encryption lowers storage-breach risk, yet does not stop authorized decryptors from misusing data beyond purpose. If risks of profiling, stigma, or erroneous decisions remain large, reassess the processing activity itself.

### 6.3. Proportionality Does Not Mean Trading Away Rights via a Score

Matrices can keep teams consistent, but do not invent formulas like "benefit 8 minus risk 7 = valid." Mandatory legal requirements, purpose limits, children's rights, and severe harm risks cannot be automatically overridden by addition and subtraction. Decisions need qualitative reasoning, citations, and authorized approval per applicable workflows.

## 7. Applying Across the Personal Data Lifecycle

Necessity and proportionality are not checked solely on the collection form. A field may be needed when processing an order yet **does not need to exist in logs, exports, analytics systems, and long-term backups**.

| Stage | Necessity Check | Proportionality and Safeguard Check |
| --- | --- | --- |
| **Purpose definition** | Is purpose specific, appropriate, and separated from other purposes? | Does the purpose's benefit justify the planned processing level? |
| **Collection** | Which fields are needed, at what precision and frequency? | Request at the right moment; offer manual entry, disable optional features, or use less sensitive data? |
| **Access/use** | Which roles need raw data? | Role/task authorization, bulk-access control, minimal audit logs. |
| **Analysis and inference** | Need individual-level linkage or only aggregated outputs? | Avoid overly detailed behavioral profiles, assess re-identification risk and inference consequences. |
| **Sharing** | Does the recipient truly need each field? | Protect via contracts, access control, secure channels, check usage purpose and onward sharing. |
| **Retention** | How long is raw data needed? | Purpose-based retention, no indefinite storage; manage caches, backups, and logs. |
| **Subject rights** | How must data be linked to support valid requests? | Support access, rectification, restriction, deletion, choice changes per applicable law without over-collecting verification data. |
| **End of processing** | Any remaining reason to keep or need deletion/anonymization? | Controlled deletion, handle copies and recipients; do not lose data required for valid obligations. |

### 7.1. When Deciding Retention

"Might be useful for future analytics" is not a way to set retention periods. Separate parts: data serving active transactions, data needed for warranty/support on a valid basis, data needed for specific retention obligations, and optional analytics data. Each part may have different retention limits and access levels.

For backups, design deletion/overwrite schedules and restore procedures so expired data is not silently reintroduced into live environments. Record technical and legal deletion limits with appropriate transparency.

### 7.2. When Deciding Sharing

For instance, a delivery partner needs the recipient's name, drop-off point, and contact method; they typically do not need the orderer's entire purchase history or behavioral analytics. Transmitting over HTTPS does not make the **number of shared fields** necessary. Assessments must examine how partners use, retain, and onward-share data.

## 8. Structured Alternative Analysis

To avoid gut-feel arguments, tabulate **at least two or three options**, including a less intrusive option and a no-data-processing option where practically feasible.

### 8.1. Comparison Table Template

| Criterion | A — No New Data Collected | B — Minimal Collection | C — Detailed Collection |
| --- | --- | --- | --- |
| Goal achieved | Outcome may be reduced, must specify concretely | Meets most reasonable objectives | May increase accuracy/functionality |
| Data processed | Existing data or manual input | Data categories, selective events, session-scoped data | Raw data, detailed history, persistent identifiers |
| Identifiability | Usually lower if no new linkage arises | Depends on reference ID design and aggregation level | Usually increases if attaching cross-session IDs |
| Recipients | Limited | Necessary components only | May require extra analytics platforms/third parties |
| Privacy impact | Needs assessment but usually fewer processing acts | Can balance goals and privacy | Requires high justification and stronger controls |
| Cost/feasibility | May require UX improvements | Extra design and testing work | Convenient for analytics yet raises duties and risks |
| Decision | Accept if sufficient for goal | Prefer when sufficient for goal | Consider only if increment is truly needed, valid, and proportionate |

The conclusion must explain **why less intrusive options fall short** if the team picks an approach processing more data. Do not just write "Option C is more accurate" without showing how much more accurate, why it matters, and how privacy impacts increase.

### 8.2. How to Gather Evidence

- **Functional testing with synthetic or authorized data:** Measure whether low-data options meet real-world goals.
- **Quality thresholds from product requirements:** Set minimum needed accuracy/speed upfront, avoiding setting thresholds after picking a heavy-data solution.
- **Measure data scope:** How many fields, sessions, days, any direct identifiers.
- **Risk assessment:** Check scenarios of breach, wrong access, re-identification, misuse, inaccurate predictions.
- **Rights support capability:** Can data be found, exported, corrected, deleted upon valid requests, and handled at third parties?
- **Stakeholder input:** Where appropriate, consult user representatives, affected groups, data governance staff, and privacy specialists.

## 9. Detailed Example: Delivery App Requesting Location Permission

Suppose an app wants to help buyers quickly choose a delivery address. The initial proposal requests precise GPS running in the background from app launch, keeping 12-month location history to "improve suggestions."

### 9.1. Separating Purposes

| Component | Proposed Purpose | Initial Finding |
| --- | --- | --- |
| Suggest current address | Pre-fill approximate address on form | May justify location processing, but does not necessarily need background GPS. |
| Track delivery driver | Update order delivery status | Separate flow, different subjects and permission scope; needs separate assessment. |
| Analyze suitable stores | Aggregate demand by area | Can process regional data rather than tracking individuals continuously. |
| Ad suggestions based on route | Build location profiles | Distinct purpose; cannot borrow "delivery" rationale to justify. |

### 9.2. Comparing Three Options

| Option | Ability to Suggest Address | Data and Impact | Preliminary Decision |
| --- | --- | --- | --- |
| **A. Manual address entry** | Achieves ordering function, though may take extra taps | No GPS required; user actively supplies delivery address | Must keep as baseline choice. |
| **B. Location when user taps "Use current location"** | Speeds up entry, may require user confirmation | Accessed only when needed; no need to store continuous history | Basis exists to consider approval when other conditions are met. |
| **C. Always-on background precise GPS, 12-month retention** | Fails to prove notable added benefit for filling addresses | Exposes long-term movements; heightens tracking and reuse risks | Fails necessity/proportionality assessment for this purpose under hypothetical facts. |

### 9.3. Alternative Design

1. By default display **address entry** and map picker, without requesting GPS at app launch.
2. When user taps **Use current location**, briefly explain, request permission scope suited to the feature, and check granted choice.
3. Prefer sufficient precision; if exact coordinates are needed for a specific pickup point, explain at the moment needed.
4. Display suggested address for user edit or confirmation.
5. Do not activate background location capture just to fill a form.
6. Exclude exact coordinates from logs, marketing SDKs, support tickets, or analytics stores by default.
7. Retain only the address portion needed for the order and delete temporary location data once purpose ends.

**Sample conclusion:** "Session location processing on active user request is needed to suggest addresses; no evidence of necessity for background GPS and 12-month history for this purpose. Select Option B alongside manual entry Option A, limiting scope, access, recipients, and retention." This conclusion rests on example assumptions and does not replace legal review or real-app checks.

## 10. Examples with Children's Data and Sensitive Data

### 10.1. Learning Effectiveness Analytics

A student learning platform wants to measure which lessons are hard so teachers can assist. The initial proposal records **every mouse click, page open timestamp, chat contents, location, and persistent ID**, storing them indefinitely.

**Necessity check:** To spot hard lessons, attempt counts and per-question scores aggregated by class or sufficiently large cohorts may suffice. No reason appears for GPS, private chat contents, or linking browsing history across services. When a specific student needs help, authorized teachers can view progress per purpose without a full behavioral tracking warehouse.

**Proportionality check:** Children may suffer lasting impacts from profiling, ability labeling, or mental health predictions. Consider expectations of children/representatives, age-appropriate transparency, learner rights, record exposure risks, and teacher/partner viewing rights. Do not feed children's data into ads just because an analytics SDK is already present.

**Acceptable design for further assessment:** Collect genuinely needed learning outcomes, use reference codes in technical processing, aggregate for class-level dashboards, scope teacher access by class, limit retention of granular events, test small-group re-identification, and establish rights workflows for children/representatives per law.

### 10.2. Health App: How Narrow Should Data Scope Be?

Suppose a medication-reminder app wants the entire medical record to send reminders. Ask: are **medication name, schedule, and user-set alerts** enough? If so, collecting full diagnoses, lab schedules, and relative contacts exceeds need. Even with needed medication data, putting the full disease name in lock-screen notifications can expose private information.

Proportionate measures may include local schedule processing, generic alerts hiding sensitive details, storage protection, access restriction, and deletion mechanisms. When linking health records is needed, separately assess processing basis, recipients, and risks per information type.

## 11. Assessing Impact on Individuals' Rights and Interests

A DPIA/PIA must not stop at "the server could get hacked." Examine **real-world consequences to people** if data is exposed, inaccurate, used out of purpose, or if the system produces erroneous conclusions.

| Impact Type | Illustrative Scenario | Points to Examine |
| --- | --- | --- |
| **Loss of privacy confidentiality** | Exposure of address, exam results, search history | Who can learn what, can subjects be identified? |
| **Tracking and loss of autonomy** | Continuous GPS or access behavior linked | Do users have real choice, know of tracking, and limit scope? |
| **Financial harm and fraud** | Exposure of ID documents, financial info | Can data be used for impersonation, takeover, or scams? |
| **Stigma or opportunity loss** | Health profiles, learning predictions, personal rankings | Do decisions affect jobs, education, services, or fair treatment? |
| **Physical safety** | Publishing shelter addresses or exact location | Is there risk of stalking, harassment, or violence? |
| **Impact on children/vulnerable people** | Long-term learning, behavior, location profiling | Harm can persist and be hard to undo; who represents and assists? |
| **Loss of accuracy/integrity** | Wrong medical record, data attached to wrong person | Can it cause erroneous decisions or actions affecting people? |
| **Inability to exercise rights** | Data sits across unidentifiable vendors | Can data be found, retrieved, fixed, restricted, or deleted per rules? |

Assessments should record both **severity** and **likelihood** consistently; for rare yet extremely harmful risks, appropriate scrutiny and controls remain required. Never use large headcount as the sole criterion: one person's data can cause severe consequences.

## 12. Initial Risk, Safeguards, and Residual Risk

Proportionality assessments can change when substantive mitigations exist. However, **never use safeguards to skip the necessity question**.

| Identified Risk | Mitigation Measure | Limit to Acknowledge |
| --- | --- | --- |
| Continuous exact GPS reveals routes | Access only during feature use, reduce precision, do not store history | Approximate location over many days can still reveal habits. |
| Overly broad access to health data | Role/purpose access control, field encryption, audit | Authorized users can still misuse; needs monitoring and workflows. |
| Analytics links users long-term | Use aggregated data, reduce identifiers, limit retention | Small cohorts or multiple sources can re-identify data. |
| Children's data shared beyond purpose | Do not send to ad SDKs, control APIs, limit partners | Risks may remain in logs, backups, other users' permissions. |
| CSV exports contain personal data | Block bulk export by default, permission approvals, expiry | Downloaded files can be copied; needs usage policy and monitoring. |
| Deletion requests miss copies | Data lineage, retention, backup/partner workflows | Some copies may retain valid legal hold windows; document clearly. |

### 12.1. Distinguishing Three Decision States

- **Must modify/eliminate:** Data or activity is unnecessary, lacks a suitable processing basis, purpose is too vague, or intrusion exceeds defensible bounds.
- **Deployable with conditions:** Activity is necessary, scope reduced, controls defined, residual risk acceptable within applicable framework, and conditions verified pre-launch.
- **Unable to decide yet:** Missing data map, alternative evidence, SDK details, legal review, or unknown extent of risk reduction.

An internal "risk acceptance" decision **never permits overriding mandatory legal requirements**. If residual risk remains high or rules require special procedures, escalate, consult, or perform next steps under the applicable framework before launch.

## 13. Assessment Recording Template for Projects

A note saying "DPIA reviewed" is insufficient for others to verify. Maintain a record for each major purpose/activity alongside design docs and authorized approvers.

### 13.1. Illustrative YAML Example

```yaml
assessment_id: DPIA-DEMO-004
feature: suggest_delivery_address
purpose: suggest_address_on_user_request
legal_basis_review:
  status: needs_jurisdiction_specific_confirmation
data_subjects: [customers]
data_categories: [approximate_location]
collection_trigger: user_taps_use_current_location
frequency: on_demand
retention:
  temporary_location: until_suggestion_confirmed_or_session_ends
sharing:
  third_party: only_if_necessary_and_reviewed
alternatives:
  - manual_address_entry
  - approximate_location_on_demand
  - precise_background_tracking
selected_option: approximate_location_on_demand
necessity:
  decision: justified_for_optional_address_suggestion
  rationale: reduces_manual_steps_without_continuous_tracking
proportionality:
  decision: conditionally_acceptable
  safeguards:
    - manual_entry_remains_available
    - no_background_location
    - no_raw_location_in_logs
    - strict_access_and_retention
residual_risks:
  - inference_from_short_lived_location
required_actions:
  - validate_network_payloads
  - confirm_third_party_processing
  - review_access_and_deletion_flow
owner: product_privacy_engineering
approval: pending
reassessment_trigger: new_tracking_purpose_or_data_recipient
```

**This is synthetic data for learning.** Values like `approved`, `conditionally_acceptable`, or retention periods are illustrative internal decisions and do not automatically ensure legal compliance. Missing confirmed processing bases must be resolved prior to operating the corresponding activity.

### 13.2. Evidence to Link to the Record

- Data flow diagram and field inventory per purpose.
- Feature requirements doc and rationale why fields cannot be omitted.
- Alternative comparison results; agreed effectiveness metrics.
- SDK configs, access permissions, log policies, retention, contracts, or recipient details.
- Risks and consequences to subjects, including vulnerable groups where relevant.
- List of pre-launch required measures and test results.
- Privacy/legal opinions, authorized approver decision, and next review date.

**Do not include real personal data in assessments** when schema descriptions, estimated counts, and a few synthetic examples suffice. DPIA/PIA records may also contain sensitive system and risk info, requiring access controls and versioning.

## 14. Automated Check Example in Development Workflows

Human review is essential, yet tooling can help flag new unassessed fields. Below is **TypeScript pseudocode** to suggest review triggers, not a legality or proportionality decision engine:

```ts
type ReviewResult = "review_required" | "ready_for_human_review";

interface ProcessingChange {
  newPurpose: boolean;
  newSensitiveField: boolean;
  involvesChildren: boolean;
  expandsRecipients: boolean;
  increasesRetention: boolean;
  enablesBackgroundCollection: boolean;
  alternativesDocumented: boolean;
  necessityRationaleDocumented: boolean;
  proportionalityRationaleDocumented: boolean;
}

function checkDpiaEvidence(change: ProcessingChange): ReviewResult {
  const materialChange =
    change.newPurpose ||
    change.newSensitiveField ||
    change.involvesChildren ||
    change.expandsRecipients ||
    change.increasesRetention ||
    change.enablesBackgroundCollection;

  if (
    materialChange ||
    !change.alternativesDocumented ||
    !change.necessityRationaleDocumented ||
    !change.proportionalityRationaleDocumented
  ) {
    return "review_required";
  }

  return "ready_for_human_review";
}
```

`ready_for_human_review` means minimum doc parts exist for authorized human review, **not that requirements are passed**. Flags must originate from trusted sources in the design-change workflow. Risk-increasing cases can fall outside this list, so code reviews and privacy reviews remain necessary.

### 14.1. Checkpoints in the Development Lifecycle

1. **At requirements definition:** Every new processing purpose must have an owner and field table.
2. **At design review:** Compare less intrusive options; review necessity and access/sharing scope.
3. **When editing schemas or APIs:** Check new fields, data sources, recipient changes, SDKs, and retention.
4. **Before release:** Verify mitigations via functional, authorization, network, and log-data tests.
5. **Post-release:** Monitor real risks, detect unintended capture, respond to user requests, and re-assess on changes.

## 15. Roles and Responsibilities in Assessment

Necessity and proportionality should not be declared unilaterally by one team. Stakeholders see different angles:

| Role | Typical Responsibilities |
| --- | --- |
| **Product owner** | Define purpose, legitimate benefit, functional needs, and success criteria. |
| **Engineering/architecture** | Map data flows, propose less intrusive options, assess feasibility, and implement controls. |
| **Data/analytics** | Prove granularity, accuracy, and aggregation level actually needed to answer analytical questions. |
| **Security** | Assess access, transit/storage, privilege abuse, leakage, controls, and remaining hazards. |
| **Privacy/DPO or data protection lead** | Review impacts on individual rights, necessity/proportionality, purpose, and safeguards. |
| **Legal/compliance** | Determine processing basis, rules for sensitive/children's data, special duties, and applicable procedures. |
| **Operations/vendors** | Confirm real processing configurations, received fields, retention, access rights, and deletability. |
| **Authorized approver** | Make conditional decisions based on dossiers, accept or require risk treatment within legal bounds. |

If data components or flows are under-described, privacy cannot assess from a feature name alone. Conversely, engineering needs concrete decisions like **drop background GPS**, **disable APM body capture**, or **cut retention**, instead of vague comments like "need better security."

## 16. Common Assessment Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Needed to improve the product" as entire rationale | Vague purpose, hard to define boundaries | Write specific goals and genuinely needed metrics. |
| Confusing "useful" with "necessary" | Over-collecting fields/history serving no core function | Try dropping fields or replacing with aggregates. |
| Comparing only two equally intrusive variants | Misses zero-collection or local-processing solutions | Include low-data and no-processing options in comparison table. |
| Assuming consent permits collecting everything | Ignores purpose limits, necessity, and other legal duties | Assess each purpose and data category independently. |
| Treating strong encryption as sufficient proportionality | Privilege abuse, profiling, and purpose creep remain | Review total interference with rights, not just storage security. |
| Assessing "the app" instead of each activity | Lumps delivery, marketing, analytics, and telemetry into one excuse | Break down by purpose and recipient. |
| Counting only primary DB data | Misses SDKs, logs, caches, exports, queues, and backups | Map data completely before concluding. |
| Setting retention "as long as possible" | Raises risk and hampers deletion execution | Derive durations from purpose, duties, and deletion mechanics. |
| Assessing risk only for the organization | Misses stigma, surveillance, safety loss for individuals | Use consequence table for data subjects. |
| Using a total score to self-approve | Misses mandatory rules and rare yet severe risks | Maintain qualitative reasoning and authorized escalation paths. |
| Failing to revisit when adding SDKs/purposes | Old decision no longer reflects actual processing | Tie re-assessment triggers to product changes. |
| "Cannot delete at vendor" yet still sharing | Loses control over data lifecycle and rights fulfillment | Re-evaluate vendor, contract, and sharing architecture. |

## 17. Case Study Exercise: Measuring Engagement in a Learning App

A language-learning platform serving both adults and students wants to increase course completion rates. The product team proposes:

- Tracking every tap, app open timestamp, and all text entered into exercises.
- Sending events tagged with email, device ID, and precise GPS to an external analytics SDK.
- Keeping raw data for five years to potentially train predictive models.
- Generating a "dropout risk" label visible to teachers and customer support staff.
- Displaying an "Agree to improve experience" screen before use, with no per-purpose choice.

**Requirements:**

1. Rewrite the purpose into one or two specific, measurable sentences.
2. Identify which fields/activities have not been proven necessary.
3. Propose at least two less intrusive alternatives that still support the goal.
4. Point out factors affecting proportionality, especially with children's data and inferred labels.
5. State mitigation measures, residual risks, and pre-deployment conditions.

### Reference Solution Approach

**(1) Purpose:** "Measure student completion rates per lesson and identify exercise types frequently abandoned to improve content," or "Recommend review exercises from quiz answers within the active course." These are separable purposes; exclude ads and location tracking.

**(2) Necessity:** Precise GPS, cross-app device IDs, all clicks and free-form text, and five-year raw data retention lack proof of necessity for calculating completion rates. Future model training is a separate purpose requiring independent definition and assessment. Email may only be needed for account management, not in every analytics event.

**(3) Alternatives:** (A) Measure lesson start/completion counts by content version and sufficiently large cohorts without direct identifiers. (B) For personalized recommendations, process only needed quiz outcomes within the course, scoped to account and defined retention; consider on-device processing or detail-reduced data.

**(4) Proportionality:** Children are involved, long-term profiling risk, free-text inputs may contain sensitive details, "dropout risk" inferences may err and bias teacher treatment, and analytics vendor might link IDs with external sources. A blanket consent screen does not prove processing scope is proportionate.

**(5) Safeguards and conclusion:** Separate purposes, cut fields and frequency, remove GPS, restrict viewers of predictive labels, evaluate bias, aggregate reports, define short functional retention, and review the vendor. Children's personal data must be examined under appropriate obligations and rights. **Initial proposal not approved**; consider deploying a less intrusive variant only after confirming processing basis, proving necessity, testing controls, and addressing residual risks.

## 18. Necessity and Proportionality Assessment Checklist

- [ ] Purposes described specifically, with measurable outcomes and without bundling independent purposes.
- [ ] Processing basis, legal limits, and special procedures identified when involving sensitive or children's data.
- [ ] Data subjects, vulnerable groups, and others potentially affected accurately identified.
- [ ] Data mapped from source to API, SDK, logs, analytics, third parties, retention, and deletion.
- [ ] Each data category has a clear necessity rationale; none collected merely for convenience or "later use."
- [ ] Checked options to reduce granularity, frequency, timing, identifier linkage, and retention duration.
- [ ] Compared zero-collection or minimal-collection options against heavier-processing options.
- [ ] Evidenced why less intrusive options are insufficient if a broader option is chosen.
- [ ] Assessed intrusiveness, user expectations, refusal/withdrawal rights, and consequences for people.
- [ ] Analyzed children's data, health data, location, biometrics, inferences, and re-identification risks where relevant.
- [ ] Restricted access roles, receiving partners, and secondary-purpose usage.
- [ ] Appropriate technical controls in place: encryption, masking/pseudonymization, local processing, minimal logs, and auditing.
- [ ] Clear retention periods for raw data, aggregates, logs, caches, backups, and exports.
- [ ] Workflows supporting subject rights, including access, rectification, restriction, or deletion where applicable.
- [ ] Initial risk, controls, residual risk, and launch conditions recorded separately.
- [ ] Accountable owner, privacy/legal reviewers, evidence, versioning, and authorized approval present.
- [ ] Re-assessment triggers set for adding purposes, fields, partners, algorithms, or retention.
- [ ] Practical testing performed to verify data is collected and shared strictly as documented in DPIA/PIA.

## 19. Key Takeaways

**Assessing necessity and proportionality is the process of proving data processing is bounded strictly to the purpose and the rights of involved individuals.** Necessity asks whether this data, at that granularity and duration, must be processed to achieve a valid goal; proportionality asks whether processing limits privacy intrusion reasonably and provides sufficient safeguards. Both require comparing alternatives, evidence, assessing human consequences, and accountable decisions. Encryption, authorization, and consent do not justify over-collection or off-purpose use. This method is an essential part of **Privacy by Design**, helping organizations protect personal data from needs definition, collection design, and sharing through deletion and handling data subject requests.
