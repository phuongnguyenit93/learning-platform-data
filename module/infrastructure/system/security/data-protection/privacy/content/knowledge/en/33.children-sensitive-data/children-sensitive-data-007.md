# Parental Consent

## 1. Why Does Parental Consent Require Dedicated Design?

Children may lack full capacity to recognize the consequences of sharing information, especially when data is analyzed over long periods, combined with other sources, or transferred to third parties. Learning apps, games, healthcare services, smart devices, and social networks may process a child's name, photos, location, academic records, interaction history, health info, or device identifiers.

In many legal contexts, certain processing of children's data requires **the consent of a parent or legal guardian**. However, clicking a button saying "I am a parent" does not prove the clicker holds representative authority. Moreover, even when a representative has validly consented, the organization must still enforce **data minimization, purpose limitation, security, appropriate retention/deletion, and respect for the child's best interests**.

This lesson belongs to the **Children and Sensitive Data** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, tied to protecting privacy across the personal data lifecycle—from purpose specification, collection reduction, transparency, and data subject rights to **Privacy by Design**, sharing, retention, deletion, and privacy impact assessment.

After this lesson, learners can:

1. Distinguish **parental/guardian consent** from **child participation, assent, and rights**, as well as from other processing bases.
2. Design notices and choices **per purpose**, suited to representatives and children across different ages.
3. Evaluate representative-verification mechanisms to ensure sufficient trustworthiness **without over-collecting** identity records.
4. Manage consent state across apps, APIs, SDKs, and processors; record evidence, handle withdrawal, representative changes, and age transitions.
5. Test scenarios such as no consent yet, offline withdrawal, guardian changes, policy updates, and data already sent to third parties.

## 2. Understanding the Concepts Accurately

### 2.1. What Is Parental Consent?

In this lesson, **parental consent** is the act of approval by a person holding **legal representative authority** for a specific processing activity of a child's data, in situations where applicable laws and processing policies require such approval. Depending on circumstances, the authorized person may be a parent or legal guardian; never assume everyone self-identifying as a "parent" holds decision authority.

**Valid consent** must bind to a specific purpose, provided information, data scope, recipients, genuine choice, and recording requirements under applicable rules. A representative verified for Purpose A does not automatically authorize using the child's data for Purpose B.

### 2.2. Parental Consent, Child Assent, and Child Rights

| Dimension | Aspects to Examine | Common Mistakes |
| --- | --- | --- |
| **Legal representative** | Who has authority to act for the child in the proposed processing? Is that authority still active? | Relying solely on an "I am a parent" checkbox or an arbitrary email. |
| **Child's assent** | Can we explain in suitable language and record the child's wishes appropriately? | Treating adult consent as license to ignore all objections from the child. |
| **Child's own consent** | Depending on age, capacity, processing type, and applicable law, the child's assent/consent may be required alongside or instead of a representative's. | Using one global age threshold across all countries and processing activities. |
| **Child's privacy rights** | Rights to be informed, access, correct, delete, object, or other rights under applicable rules, with accessible support mechanisms. | Letting representatives view unlimited private content of the child just because a consent record exists. |
| **Best interests of the child** | Design must reduce risk and prioritize the child's safety and development. | Treating consent as a blanket license for unlimited data exploitation. |

**Assent** here means the child's age-appropriate participation/agreement, not automatically a legal term substituting for consent. Distinguish them clearly in policies and technical specifications.

### 2.3. There Is No Universal Age Threshold

Rules on "child," the age to self-consent, when a representative is required, verification requirements, and when consent must be re-obtained **vary by country, service type, and processing purpose**. A multi-market product should never hardcode one single age threshold globally.

Before implementation, legal/privacy teams must identify:

- Markets and regulations governing children, representatives, online services, sensitive data, and behavioral tracking.
- When representative consent, the child's own consent, or additional conditions are required.
- Distinct processing bases and obligations for essential service delivery, security, healthcare, educational services, marketing, or research.
- Cases where representative authority is restricted, changes, or is disputed, plus safe handling workflows.

Technical examples in this lesson use **hypothetical policies supplied by a governance system**, rather than prescribing an age threshold or legal conclusion for any specific country.

## 3. Define Purpose and Data Before Requesting Consent

Do not start by asking "how do we get the accept button clicked?" First define **why data is processed, which fields are needed, how long they are kept, and whether less intrusive options exist**.

| Hypothetical Activity | Data Potentially Needed | Privacy Questions Before Processing |
| --- | --- | --- |
| Create learning account | Student ID, class/group, minimal contact info for representative if needed | Are exact DOB, photos, or home address genuinely needed? |
| Send learning progress alerts | Class code, assignment status, chosen contact channel | Can aggregated reports replace detailed behavioral histories? |
| Technical support | Device type, app version, standardized error codes | Could crash logs accidentally capture assignments, photos, location, or child name? |
| Content personalization | Group-level proficiency, study preferences | Is long-term behavioral profiling or sensitive data needed? |
| Optional product analytics | Aggregated feature usage counts | Can it be measured at group level without stable individual IDs? |
| Advertising / marketing attribution | Tracking IDs or events, campaign interactions | Does it comply with rules and the child's best interests; should it be avoided altogether? |
| Sharing data with researchers | Statistics or reduced-granularity data | Are per-child records genuinely necessary; who could re-identify? |

**Consent does not automatically make excessive processing appropriate.** Even with representative consent, organizations must still apply purpose limitation, collection minimization, security, retention limits, and child-specific safeguards.

### 3.1. Consent Is Not the Sole Basis for Every Action

Depending on applicable rules, certain activities genuinely needed to deliver a service, secure accounts, or fulfill obligations may be assessed under other processing bases and their corresponding conditions. Never lump those activities into marketing consent, nor assume consent replaces all other legal conditions.

If a system relies on **consent for a specific purpose**, declining or withdrawing must practically stop that purpose. For processing on other bases, describe and manage them separately so users are not misled into thinking a marketing toggle disables mandatory operations.

## 4. Designing Understandable Notices for Parents and Children

### 4.1. Notice for Representatives

A consent prompt should enable readers to answer:

1. **Who** collects and is responsible for processing the data?
2. **Which** data of the child is collected or inferred, including from devices/SDKs?
3. For **which specific purposes** is data used, and which purposes are optional?
4. Which **processors or recipients** exist, and is data transferred outside the organization?
5. **How long** is data retained, and can it be linked or used in automated evaluations?
6. How to **decline, change, withdraw, access, or request data handling** under applicable rights?
7. Which features can the child still use if optional-purpose consent is declined?

Information must be prominent, concise, and link to full explanations. Long walls of text burying every purpose under one pre-checked "I agree to everything" box may fail to represent clear choice, especially when independent purposes are bundled together.

### 4.2. Purpose-Separated UI Illustration

Example display for a representative in a simulated learning app:

> **Managing Your Child's Data in the Learning App**  
> We use minimal information to manage the account and save your child's lessons under our service terms and applicable rules.  
> **Option 1 — Usage Statistics:** Send attribute-limited events to measure which features are useful. Turning this off does not affect learning.  
> **Option 2 — Personalized Content Suggestions:** Use lesson history to recommend fitting materials. If off, your child still sees general content.  
> You can review or withdraw these choices anytime in Account Privacy, per applicable procedures.

This example is **product copy illustration**, not verbatim legal boilerplate for every market. Tailor ages, purposes, recipients, rights, and real processing bases during implementation. Consent prompts should offer an equally visible decline option without deceptive colors or multi-step friction.

### 4.3. Age-Appropriate Notices for Children

For children able to read and understand, offer a dedicated explanation: "The app may note when you open a lesson to see which tools help most. You can ask an adult to view or change this choice." Use short sentences, clear illustrations, explain real-world impact, and provide ways to ask questions.

Never use adult consent to justify manipulative UIs or nudging children to share sensitive data. Children may need a way to express disagreement or ask for help, even where legal decision authority rests with a representative in a given context.

## 5. Verifying the Representative: Trustworthy Yet Minimally Invasive

A confirmation email or OTP sent to a self-entered address can prove **that person controls the contact channel**, yet **does not prove** they are the child's parent or legal guardian. On the other hand, demanding ID card photos from all parents can create an unnecessary repository of highly sensitive identity data.

### 5.1. Evaluating Verification Levels

| Illustrative Level and Mechanism | What Can It Prove? | Limitations to Weigh |
| --- | --- | --- |
| Declaring relationship on a form | Submitter **self-asserts** authority | Insufficient for situations needing stronger assurance; prone to false claims. |
| Email / OTP verification | Control over contact channel at verification time | Does not confirm legal relationship to the child. |
| Representative account verified via a trusted process | Can support identity/relationship checks depending on initial vetting | Must assess trust level, currency, and scope of authority. |
| Confirmation via records of an authorized institution or suitable verifier | Can support verifying relationship via valid data sources | Does not permit reusing records for other purposes; restrict sharing. |
| Document checks for high-risk or disputed cases | Can furnish additional proof of identity, relationship, or guardianship decree | Increases sensitive-record collection risk; needs safeguards and timely deletion. |

No single verification method fits every situation. Assurance must match **sensitivity, service type, consequences of spoofed authority, and specific obligations**. For example, toggling learning-analytics settings differs from authorizing long-term third-party health data sharing.

### 5.2. Data Minimization in Verification

- Prefer storing **verification outcome and assurance tier** instead of retaining raw document copies unless necessary.
- Restrict access by appropriate role, separate identity records from analytics profiles, and audit all sensitive actions.
- Set distinct retention periods for verification data and consent evidence; do not retain indefinitely by default.
- Never allow support staff to casually resend child/representative document files via chat or email.
- Plan for **guardian changes, loss of representative authority, disputes, or safety protection requests**; support workflows may need specialized owners.

### 5.3. Handling Disputes or Safety Concerns

Never assume "the first email registered" holds permanent control. Rights of parents, guardians, or designated caregivers can differ by situation and applicable law. When signs of dispute, spoofing, harassment, or risk of harm to the child appear, **restrict sensitive access/disclosure and escalate to an authorized review workflow**.

Specifically, never automatically expose all health, location, or private communications of a child to any account labeled "parent." Rights-execution mechanisms must weigh the child's best interests, actual authority, and safety requirements.

## 6. The Lifecycle of Consent

Consent is **a mutable state** tied to a verified representative, child, purpose, notice version, and timestamp. Systems must handle not only "granted," but also **undecided, denied, withdrawn, expired, policy changes, and authority transitions**.

~~~mermaid
flowchart TD
    A[Classify purpose and policy per market] --> B[Display appropriate notice]
    B --> C{Representative consent needed?}
    C -- Yes --> D[Verify identity and representative authority]
    D --> E{Authority valid?}
    E -- No or unclear --> Z[Do not enable consent-dependent processing; offer help]
    E -- Yes --> F[Collect per-purpose choices]
    C -- No --> G[Identify other valid basis or subject consent]
    F --> H[Match policy; record evidence]
    G --> H
    H --> I[Enforce policy across APIs, SDKs, and pipelines]
    I --> J[Monitor withdrawal, expiry, age, and authority]
    J --> K{Change requiring re-assessment?}
    K -- Yes --> B
    K -- No --> I
~~~

### 6.1. States to Model

| State | Meaning | Behavior for Consent-Dependent Purpose |
| --- | --- | --- |
| **UNKNOWN** | No valid consent record confirmed yet | Do not begin processing relying on that consent. |
| **PENDING_VERIFICATION** | Request submitted, authority verification incomplete | Keep verified-consent purpose disabled. |
| **DENIED** | Authorized person declined | Do not process for that purpose. |
| **GRANTED** | Appropriate evidence exists, matches purpose/version, and remains active | Process strictly within approved scope. |
| **WITHDRAWN** | Consent was withdrawn | Stop processing relying on that consent; apply downstream effects per policy/rules. |
| **EXPIRED / REVIEW_REQUIRED** | Conditions or authority changed, needing re-evaluation | Stop relying on the stale consent record. |

A `GRANTED` state cannot be honored unconditionally: verify **purpose, data scope, representative, timestamp, applicable conditions, and accepted notice version**.

### 6.2. Refusal and Withdrawal

For optional purposes, refusal must not unreasonably block features independent of that purpose. Representatives should be able to review and adjust choices through an equally accessible path with suitable verification.

Upon withdrawal, systems must address copies across: **mobile queues, SDKs, event buses, backends, data warehouses, vendors, and exports**. Stopping new event emission does not automatically delete previously transmitted data. Determine whether historical data must be deleted, suppressed, stopped from use, or retained under another valid basis. Never promise "instant total deletion" unless architecture and obligations actually allow it.

### 6.3. Changes in Purpose, Recipients, or Policy

Consent to use data for **learning personalization** does not automatically extend to **sharing with advertisers** or **training new models**. When purposes or material details change, assess whether a new notice and fresh consent are required, handling transitions per applicable rules.

### 6.4. As Children Grow Older and Representatives Change

Once the law entitles a child to decide independently for certain processing, the system must **re-evaluate who holds decision authority**, communicate clearly, and adjust choice flows. Never assume old parental consent remains valid forever or silently converts into the child's consent.

If a representative loses authority, update verified relationships, access rights, and notification privileges. Changes should carry protected audit trails without exposing extra sensitive child data.

## 7. Designing Consent Receipts and Evidentiary Data

A **consent receipt** records who consented, when, for what purpose and scope, under which notice content, and by what method. Proper evidence helps resolve disputes, fulfill data rights, and pass audits; yet needing evidence does not justify photographing entire family identity documents in every case.

### 7.1. Logical Fields to Consider

| Logical Field | Simulated Example | Rationale |
| --- | --- | --- |
| **child_ref** | child-token-42 | Controlled internal identifier; avoid email/full name in public events. |
| **guardian_ref** | guardian-token-9 | Links to representative vetted via a separate governance system. |
| **authority_check_ref** | verify-record-301 | Points to authority-verification evidence without putting raw documents in events. |
| **purpose_id** | optional_learning_analytics | Specific purpose with catalog entry and owner. |
| **notice_version** | notice-2026-11-v2 | Identifies exact wording presented at decision time. |
| **decision** | GRANTED / DENIED / WITHDRAWN | Records explicit action; never infer from merely opening a screen. |
| **recorded_at** | Timestamp UTC | Reconciles decision timing against processing timestamps. |
| **verification_level** | policy-defined verified tier | Indicates verification standard met without exposing identity files. |
| **market / policy_version** | policy-VN-example-v1 | Identifies rules applied at that time. |
| **source / evidence_ref** | parental-portal, proof-token | Supports authorized auditing. |

Example using **purely synthetic data**:

~~~json
{
  "consent_event_id": "ce-example-1001",
  "child_ref": "child-token-42",
  "guardian_ref": "guardian-token-9",
  "authority_check_ref": "verify-record-301",
  "purpose_id": "optional_learning_analytics",
  "notice_version": "notice-2026-11-v2",
  "policy_version": "policy-example-v1",
  "decision": "GRANTED",
  "recorded_at": "2026-11-30T03:00:00Z",
  "source": "parental-portal"
}
~~~

In real systems, linking identifiers may still be personal data; protect, scope access, and limit retention. If using an append-only event log for auditability, **append a new event** on withdrawal or change while updating active state for enforcing services. Audit history must never be used to keep processing a withdrawn purpose.

### 7.2. Separating Evidence from Analytics Data

Simple diagram:

~~~text
Representative & verification records ──> Protected Consent Service / Audit
                                                │
                                 Active purpose state
                                                │
                                          API / Mobile SDK
                                                │
                           Only permitted events & attributes
                                                │
                                         Analytics Warehouse
~~~

Analytics systems have no need for document scans, home addresses, or guardianship dispute histories. Keep those details strictly where operationally required, with appropriate viewers and retention limits.

## 8. Enforcing Consent Checks in APIs and SDKs

### 8.1. Fail-Closed Principle for Consent-Dependent Purposes

If an activity **must rely on verified representative consent**, treat unknown state, mismatched purpose, expired records, or insufficient verification evidence as **not permitted to process**. This does not mean blocking operations validly grounded on other legal bases; every purpose must be pre-classified in policy.

The TypeScript example below assumes the consent service returns a valid record retrieved from a trusted source. All age thresholds, markets, and verification rules are externally configured per approved policies:

~~~typescript
type ConsentStatus =
  | "UNKNOWN"
  | "PENDING_VERIFICATION"
  | "DENIED"
  | "GRANTED"
  | "WITHDRAWN"
  | "REVIEW_REQUIRED";

type ConsentRecord = {
  childRef: string;
  purposeId: string;
  noticeVersion: string;
  policyVersion: string;
  status: ConsentStatus;
  guardianAuthorityVerified: boolean;
  validUntil?: number;
};

type RequiredConsentPolicy = {
  purposeId: string;
  noticeVersion: string;
  policyVersion: string;
};

function mayProcessForConsentPurpose(
  record: ConsentRecord | null,
  childRef: string,
  policy: RequiredConsentPolicy,
  nowMs: number
): boolean {
  if (!record) return false;
  if (record.childRef !== childRef) return false;
  if (record.purposeId !== policy.purposeId) return false;
  if (record.noticeVersion !== policy.noticeVersion) return false;
  if (record.policyVersion !== policy.policyVersion) return false;
  if (record.status !== "GRANTED") return false;
  if (!record.guardianAuthorityVerified) return false;
  if (record.validUntil !== undefined && nowMs >= record.validUntil) {
    return false;
  }
  return true;
}

// Data comes from an internal, authorized consent service.
// Never accept guardianAuthorityVerified or status from client requests.
~~~

**Important limitations:** This code only illustrates **an enforcement gate for a purpose already determined to require representative consent**. It does not verify identity or authority, decide when consent is legally required, store evidence, or handle distributed revocation end-to-end. Requiring exact `noticeVersion` equality is a strict illustrative rule; in real products, whether a notice revision requires re-consent depends on materiality and applicable rules.

### 8.2. Never Trust Client-Supplied State

Anti-pattern:

~~~text
POST /track-child
X-Guardian-Approved: true
body: { childId: "...", activity: "..." }
~~~

Client-sent headers or flags are **not proof of consent**. Servers must look up trusted state, match exact child and purpose, verify expiration and authority, and restrict event schemas. Never authorize based on an arbitrary local variable or query parameter.

### 8.3. State Changes While a Device Is Offline

An app may queue analytics events while offline for later upload. If a representative withdraws consent on another online device, stale queued events must not upload blindly simply because the client missed the update.

Design must include:

- Blocking optional-purpose collection whenever valid status is absent.
- Categorizing and time-bounding queues by purpose; purging queued events upon withdrawal policies.
- **Re-checking server-side** upon batch ingestion, as clients may be stale or tampered with.
- Propagating state updates/revocations across devices and vendors, accounting for race conditions.
- Distinguishing events sent prior to withdrawal from attempts made afterward, handling historical data per rules/workflows.

If the consent service is temporarily unreachable, follow a clear policy for **consent-dependent operations**; never fail open to "consented" just to avoid analytics gaps.

## 9. Handling by Data Group and Purpose

### 9.1. Health, Location, and Specially Sensitive Data

Health data, precise location, private images, family details, and certain children's data can cause severe harm if leaked. Additional safeguards and processing bases beyond representative consent may apply. Before collecting, ask whether **aggregated data or lower precision** meets the purpose.

For example, an exercise app does not need continuous precise child GPS if the goal is solely counting active minutes. Consenting to a map feature does not permit passing GPS history to ad partners.

### 9.2. Academic Data and Educational Platforms

Transcripts, assignments, evaluations, teacher messages, or indicators of learning difficulty can be very private. When schools, parents, and vendors collaborate, define **each party's role and accountability**, never assuming teacher or school accounts automatically authorize marketing, profiling, or third-party sharing.

Clearly distinguish curriculum necessities from optional features. Bound permissions per role: child, representative, teacher, technical support, and admin. Statistical exports must avoid small groups that reveal an individual student's results.

### 9.3. Media, Photos, and Child-Created Content

Photos, videos, voice recordings, chats, posts, and metadata (time, location, filename) risk viral spread or irreversibility once published. Clearly separate **storing content to deliver a feature** from **public posting, broad sharing, or model training**.

Even when a representative consents to one activity, enforce distinct protections for public visibility, searchability, friend suggestions, downloads, or external links. Never rely on a single blanket checkbox for purposes with vastly different impacts.

### 9.4. Analytics, Advertising, and Profiling

Long-term cross-device or cross-platform tracking can construct detailed child profiles. When assessing these purposes, review statutory limits on targeted advertising, tracking, or profiling of children in relevant markets. Never use reward points, academic progress, or coercive patterns to pressure children or representatives into optional processing.

Third-party SDKs must be inventoried: does the SDK capture IDs, IPs, device fingerprints, launch events, or data before a choice is made? If so, adding a UI consent button without configuring the SDK accordingly fails technically.

## 10. Sharing with Processors and Lifecycle Controls

A representative may consent to one specific purpose without consenting to **every vendor, every onward purpose, and indefinite retention**. Map data flows:

~~~mermaid
flowchart TD
    A[Child uses service] --> B[App / API]
    C[Verified representative & choices] --> D[Consent service]
    D --> B
    B --> E[Operational data store]
    B --> F[Controlled analytics]
    B --> G[Purpose-scoped processors]
    E --> H[Access, correction, deletion]
    F --> H
    G --> H
    I[Changes in consent, authority, age] --> D
    D --> J[Notify and enforce changes]
    J --> E
    J --> F
    J --> G
~~~

For each destination, define data types, purpose, access permissions, processing location, recipient obligations, retention limits, and deletion methods. Minimize copying children's data into test environments, logs, dashboards, tickets, or support tools needlessly.

### 10.1. Rights of Data Subjects and Representatives

Data-request workflows must verify the requester holds authority to exercise the corresponding right. Never automatically let any account tagged "representative" download all of a child's private content. Valid requests may involve **access, correction, deletion, processing restriction, consent withdrawal, or other rights** depending on regulations.

For vendor-shared data, maintain contractual forwarding and status-tracking mechanisms. If certain data must be retained under another obligation, classify it, restrict further use, and explain accurately; never falsely claim all data vanished instantly.

### 10.2. Logs, Evidence, and Retention Limits

Consent systems need enough evidence to prove decisions, yet should never log **document photos, full birthdates, ID numbers, health details, or auth codes**. Audits can record request ID, action, controlled actor reference, outcome, and timestamp. Clearly segregate privileges among support, developers, privacy, and audit roles.

Design **distinct retention** for service records, optional analytics, verification records, and consent evidence, then inspect backups, archives, exports, and third-party stores. Retention must not rely on a single default number across all data types.

## 11. Operational Risks and Common Implementation Bugs

| Bug | Why It Is Problematic | Remediation |
| --- | --- | --- |
| "I am a parent" checkbox as sole verification | Self-declarers may lack authority | Choose verification commensurate with law and risk. |
| Single "Agree to all" button spanning learning, ads, and research | Fails to express specific choice per independent purpose | Separate purposes, show impact, and offer distinct choices. |
| Analytics SDK fires before consent screen | Data collected before valid basis exists | Block at source, inspect cold starts/network, enable strictly per policy. |
| Client sends `approved = true` and backend trusts it | Easily spoofed or stale | Check trusted consent service for purpose, version, and authority. |
| Withdrawal only hides UI; queue keeps uploading | Data continues transmitting post-choice change | Purge/block queues and re-validate server-side and at vendors. |
| Former representative still views records post-custody change | Unauthorized access, elevated child risk | Manage relationships and change/dispute workflows. |
| Old consent reused for new feature | Expands purpose beyond original decision | Assess change, notify, and re-obtain when required. |
| Child ages up without system re-evaluation | Decision rights may shift under applicable law | Implement market-policy state transitions. |
| Staff export full guardian proofs for reporting | Unnecessary duplication of sensitive records | Use verification outcomes and aggregate stats; restrict access. |
| Primary record deleted while vendor keeps copies | Incomplete lifecycle and data-request execution | Track requests through recipients and copy policies. |

## 12. Testing with Synthetic Data

Never use real children's records or real parents' ID documents to "test" denial or privilege escalation. Build synthetic fixtures, test accounts with child/representative roles across various states, and a staging analytics endpoint to observe transmissions.

### 12.1. Key Test Matrix

| Scenario | Simulated Condition | Expected Outcome |
| --- | --- | --- |
| No consent yet | Child creates test account; analytics requires consent | Analytics remains disabled until valid decision exists. |
| Verification incomplete | Person claims parent status, currently `PENDING_VERIFICATION` | No decision rights granted for verification-dependent purposes. |
| Consent to A, decline B | Representative enables personalization, disables marketing | Only A processes within scope; B stays blocked. |
| Consented to outdated purpose version | Policy materially changed requiring review/re-consent | Stale record cannot authorize new purpose. |
| Withdrawal while offline | Queue holds optional events; representative withdraws | Blocked events are not sent upon reconnection. |
| Client spoofs consent flag | Request sends `approved = true` | Server rejects unverified flag. |
| Representative authority change | Old guardian loses authority; new test account gains it | Former guardian cannot view/modify consent out of scope. |
| Age transition | Child reaches simulated policy age milestone | System switches flow and re-evaluates per policy config. |
| Third-party sharing | New SDK or partner added for optional purpose | Scope, sharing conditions, and consent updates evaluated if needed. |
| Access / deletion rights | Representative/authorized actor submits request | Authority verified; primary and recipients processed with evidence. |
| Authority dispute | Two accounts submit conflicting authority claims | Sensitive data is not blindly disclosed; routed to dedicated verification. |
| System restore | Restoring backup or cache containing old consent | Latest/revoked state re-applied; old purpose does not silently re-enable. |

### 12.2. End-to-End Testing from Mobile to Backend and Vendors

1. **Frontend:** verify purpose clarity, un-preselected defaults, accessible decline/withdrawal, and age-appropriate wording.
2. **Consent service:** test role, scope, and version checks; test uncertain states or invalid authority.
3. **Business APIs:** confirm servers ignore client consent flags and block declined purposes.
4. **Mobile SDK / queue:** capture network traffic on cold start, offline, opt-out, and logout.
5. **Data pipelines:** verify unauthorized events do not reach warehouses, exports, or vendors.
6. **Retention / data rights:** test stopping processing, updating, and deleting per applicable workflows.

When recording test evidence, capture pass/fail status, test IDs, event names, policy versions, and configs; never copy family records, documents, or sensitive details into tickets.

## 13. Three Decision Scenarios

### Scenario A — Learning Platform Wants to Enable Analytics

A learning app wants to identify bug-prone lessons and gather behavioral stats to prioritize product work. A developer proposes sending **the child's email + every screen tap** to an external SDK right upon install.

**Analysis:** Separate minimal operational telemetry from optional analytics. Performance questions can be answered with error codes, controlled lesson IDs, app version, and aggregated counts. Do not transmit emails and detailed behavioral streams simply because the SDK supports it. Optional purposes require separate assessment of processing basis, appropriate consent, recipients, and retention.

### Scenario B — Representative Permits Sharing Photos with the Class

A parent consents for teachers to view activity photos in a classroom group. Later, the growth team wants to publish the same photos on a public marketing page.

**Analysis:** Recipient scope and purpose changed dramatically. Consent to share **within the class** does not extend to **public marketing**. Re-assess processing conditions, child participation, public-exposure limits, choices, and revocation rights under rules.

### Scenario C — Former Guardian Requests Copies of Private History

After caregiving arrangements change, an account previously verified as guardian demands downloads of **all chats and location logs** of the child.

**Analysis:** Do not automatically approve merely because the account once held valid consent. Verify **current** authority, data category, corresponding rights, safety risks, and dispute procedures. Disclosure may need to be restricted and escalated to a specialized support workflow.

## 14. Implementation Checklist

Before launching features processing children's data that require representative consent:

- [ ] Identified applicable markets, ages, regulations, purposes, and when/whose consent is needed.
- [ ] Classified processing bases; avoided using blanket consent for every system operation.
- [ ] Minimized data collection; optional purposes are not coercively bundled with essential functions.
- [ ] Notices to representatives clearly state data, recipients, purposes, retention, rights, and withdrawal paths.
- [ ] Age-appropriate explanations and channels exist for children to voice opinions/seek help.
- [ ] Representative verification matches risk level while limiting collected document data.
- [ ] Workflows handle changes, expiration, or disputes over guardianship authority.
- [ ] Consent receipts capture exact purpose, version, timestamp, decision, and evidence references.
- [ ] APIs/SDKs query trusted states; default deny for consent-dependent purposes with invalid states.
- [ ] Withdrawal takes effect across new collection, queues, backends, vendors, and historical data per workflow.
- [ ] Re-evaluation triggers exist when purposes, notices, laws, or age stages change.
- [ ] Retention and deletion defined for records, consent evidence, copies, backups, and third parties.
- [ ] Child/parent/guardian access and export rights are strictly bounded by verified authority.
- [ ] Tested with synthetic data for unconsented, denied, withdrawn, offline, disputed, age-transition, and backup-restore cases.
- [ ] Conducted privacy impact assessment when scale, data types, or purposes create high risk and rules require it.

## 15. Self-Check Questions

1. Why is an OTP sent to a self-entered email address insufficient to prove someone holds representative authority for a child?
2. A representative consented to learning statistics. Can learning history automatically personalize ads?
3. Upon withdrawing consent, why is deleting queued events only on the phone insufficient?
4. A child reaches an age enabling self-decision under applicable policy. Should the system keep relying on the parent's old consent forever by default?
5. When two representative accounts dispute access to private content, should the system automatically grant access to whichever registered first, or use another workflow?

**Answer Hints:**

1. An OTP only proves control of the contact channel, not legal relationship or authority.
2. Not automatically; that is a distinct purpose needing fresh evaluation of data, recipients, basis, and appropriate consent.
3. Data may already reside in backends, vendors, analytics stores, or copies; downstream handling must follow applicable workflows and obligations.
4. No; re-evaluate who holds decision rights and how to notify/capture choices suited to the new stage.
5. Restrict sensitive disclosure and escalate to an authority-verification workflow weighing the child's safety and best interests.

## 16. Key Takeaways

**Parental consent is a conditional control bound to a legal representative, specific purpose, data scope, and point in time**, not a permanent tickbox covering all processing. Consent does not replace data minimization, security, sharing limits, retention/deletion governance, or child-protection duties.

**Privacy by Design** means defining purpose and processing basis before collecting, explaining clearly to both children and representatives, verifying authority proportionately, recording minimal evidence, enforcing choices across **backends, SDKs, and all recipients**, and supporting withdrawal, authority changes, and age transitions. Whenever authority or disclosure of sensitive child content is in doubt, route requests into proper verification and safety-protection workflows.
