# Checking Consent Before Processing

> **Chapter:** Consent and Choices  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle: purpose specification, collection minimization, transparent notice, exercising subject rights, Privacy by Design, sharing controls, retention, deletion, and privacy impact assessment.  
> **Audience:** Product, UX, Backend/Frontend, Data/Analytics, Security, Legal/Privacy, QA, and Operations.  
> **Practical Output:** A purpose-based processing-authorization check mechanism prior to every activity requiring consent, backed by evidence, blocking invalid processing, supporting choice changes, and testable.

## 1. The Problem: Having a Consent Box Does Not Mean Data May Be Processed

An online learning app asks learners: "Would you like to receive course recommendations based on usage behavior?" The user selects **No**. The UI records this choice, yet the analytics SDK already sent device IDs and course-view events before the question appeared; a nightly job still builds personalization profiles for all accounts.

The core bug does not lie in the dialog wording: **the allow-or-deny decision was never enforced where data is actually processed**. A checkbox cannot replace conditional checks on servers, pipelines, SDKs, queues, and third parties.

**Checking consent before processing** is the act of determining whether a planned processing activity **must rely on consent**, and if so, whether at processing time there already exists **valid, appropriately scoped, active consent with suitable proof**. If conditions are not met, the system must not run that activity; where processing relies on another basis or exception, it must be evaluated separately rather than guessed automatically.

Practical principle:

**Identify basis and purpose → verify appropriate consent → decide before acting → process strictly within permitted scope → monitor changes/revocations.**

### Learning Outcomes

After this lesson, you can:

1. Determine when consent checks are required and when another evaluation mechanism must be used.
2. Distinguish **notice displayed**, **asked**, **chosen**, **evidence saved**, and **authorized to process**.
3. Design consent records by individual, purpose, data scope, processor, notice version, and timestamp.
4. Implement checks across frontends, APIs, SDKs, message queues, batch jobs, and partner integrations.
5. Handle undecided, declined, granted, withdrawn, expired, and purpose-changed states.
6. Write test cases preventing processing before consent, preventing processing after withdrawal, and catching sync bugs between systems.

## 2. Prerequisite: Not Every Processing Activity Relies on Consent

**Consent** is a mechanism permitting data processing under certain circumstances, not the default answer for every operation. Before writing check functions, Legal/Privacy must establish purposes and processing bases/conditions under applicable law.

| Illustrative Activity | Question to Verify | Design Approach |
| --- | --- | --- |
| Sending tickets or business info to registrants | Under which legal framework's conditions is feature delivery processed? | Design per specific conclusion; do not label every activity consent-based. |
| Behavioral tracking to build ad profiles | What are the corresponding purpose and processing conditions? Is valid consent needed? | If consent-based, block SDKs/jobs until permission exists for that exact purpose. |
| Retaining records under mandatory duties | Which duty, which fields, which period, under which case? | Apply dedicated workflows for valid duties; do not fabricate fake consent as basis. |
| Processing in emergencies | Does it genuinely fit a statutorily defined exception/case? | Verify event, authority, scope, and evidence; do not skip remaining controls. |
| Using course data to train a new model | Is this a new purpose, which data types, and which basis is allowed? | Review before copying data; never infer old consent covers every purpose. |

**Avoid both extremes:** (1) forcing every workflow to carry a checkbox when legal conditions do not rely on consent; (2) assuming merely labeling an activity "needed for service" or "legitimate interest" lets you skip checking applicable law.

### Notes When Applying in the EU and Vietnam

- **EU GDPR:** Consent is one basis under Article 6(1)(a); Articles 4(11) and 7 require consent to be freely given, specific, informed, and unambiguously expressed. Controllers must be able to demonstrate consent; withdrawing must be as easy as giving consent. Special categories of data may require specific conditions under Article 9; never assume one click suffices for every scenario.
- **Vietnam:** Personal Data Protection Law No. 91/2025/QH15 takes effect on 01/01/2026. Article 9 governs voluntary consent, clearly knowing data categories/purposes, controller, and rights/obligations; requiring clear, specific, printable/copyable expression including verifiable electronic or digital formats; consent per purpose; no coercing consent to other purposes; silence is not treated as consent. Article 10 governs withdrawal/restriction requests; Article 11 addresses collection with prior consent unless otherwise provided by law; Article 19 specifies processing cases not requiring consent.
- **No one-to-one mapping:** GDPR's bases and Vietnamese law's consent/exception mechanisms are not identical. Decree No. 356/2025/NĐ-CP effective 01/01/2026 details implementation of Vietnamese law. Check active texts, sectors, party roles, and sectoral rules.

**Reference sources for original texts:** [GDPR on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/); [EDPB — Process personal data lawfully](https://www.edpb.europa.eu/sme/be-compliant/process-personal-data-lawfully_en); [Law 91/2025/QH15 at Official Gazette](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578.htm); [Decree 356/2025/NĐ-CP at Government Portal](https://vanban.chinhphu.vn/?docid=216387&pageid=27160).

This is training material, not a legal conclusion for every product. Exceptions and request-handling timelines must be verified by Legal/Privacy case by case.

## 3. What Constitutes Valid Consent to Serve as a Processing Basis?

Technical checks for `GRANTED` state only carry value if the initial consent-collection flow can produce valid consent under applicable law. If the UI is misleading, coercive, or vaguely worded, logging a click does not automatically make the activity lawful.

### 3.1. Freely Given and Genuine Choice

Users must be able to choose or refuse within legally required bounds. Avoid bundling marketing consent with mandatory conditions to use unrelated features. Asymmetric relationships such as employer–employee require special voluntariness assessment.

### 3.2. Specific by Purpose

"Agree to let us process data to improve services and for other purposes" provides no useful technical boundary. A product may need separate choices for: behavioral measurement, recommendation personalization, receiving marketing communications, and partner sharing. The number of choices and presentation must reflect real purposes and applicable conditions, not meaningless splits just to multiply boxes.

### 3.3. Clearly Informed

Individuals must understand whom they are consenting to, which data types are processed, for what purpose, and other statutorily required details. Documentation must match live behavior: never state "collects anonymous counts only" if the SDK also transmits persistent identifiers and browsing histories.

### 3.4. Action Clearly Expressing Will

Under regimes like GDPR and Law 91/2025/QH15, silence or non-response cannot count as valid consent. Do not treat continued scrolling, closing a banner, or pre-ticked boxes as sufficient proof where a clear consent action is required. Explicit/special consent requirements must be evaluated separately when applicable.

### 3.5. Demonstrable and Withdrawable

Do not store just a Boolean. Capture proof of **individual or representative capacity**, purpose, displayed notice version, method of expressing will, timestamp, and active state. Design withdrawal paths and propagate changes to relevant systems.

| Characteristic | Review Question | Sign of Poor Design |
| --- | --- | --- |
| Freely given | Can the user refuse without losing a feature independent of this purpose? | Must receive ads to open an account. |
| Specific | Does each purpose have a clear description and scope? | "Accept all current and future processing." |
| Informed | Does notice reflect data, processors, and consequences? | Says "anonymous stats" while attaching user ID. |
| Unambiguous | Is there an appropriate action expressing choice? | Enabled by default without interaction. |
| Demonstrable | Can the org prove who consented, to what purpose, under what info? | Stores only `true` in `localStorage`. |
| Changeable | Is withdrawal easy and enforced? | Off button only changes color; SDK keeps running. |

## 4. Core Rules of the Pre-Processing Gate

A **consent gate** is a mandatory decision point prior to an activity identified as requiring consent. It is not merely an `if` checking whether a checkbox was clicked. Decisions must evaluate the tuple **subject, purpose, operation, data categories, scope version, time, special conditions, and current state**.

~~~mermaid
flowchart TD
    A["A task wants to process data"] --> B["Identify purpose and<br/>approved legal policy"]
    B --> C{"Does this activity<br/>rely on consent?"}
    C -->|"No"| D["Evaluate other basis/exception<br/>via separate policy"]
    C -->|"Yes"| E["Look up consent by exact<br/>subject + purpose + scope"]
    E --> F{"Valid proof,<br/>active, not withdrawn?"}
    F -->|"No / uncertain"| G["Do not execute activity;<br/>log minimal status"]
    F -->|"Yes"| H["Allow activity within<br/>specific approved scope"]
    H --> I["Monitor changes/revocations<br/>across jobs and recipients"]
    D --> J{"Valid conditions<br/>for other basis?"}
    J -->|"Yes"| H
    J -->|"No"| G
~~~

### Five Operational Rules

1. **Default deny for consent-requiring activities:** Unknown state, missing evidence, or check-service failures mean that purpose does not run. This is **fail closed** for this activity—not blindly halting unrelated processing backed by valid bases.
2. **Exact purpose and scope:** Newsletter consent does not grant ad-profiling permission; consenting to one notice version does not cover new purposes.
3. **Check close to processing time:** A decision at signup does not suffice by itself for a job running days later; account for state changes prior to task execution.
4. **Use evidence from trusted sources:** Clients may submit choices, yet servers must authenticate subjects, integrity, and versions; never trust self-declared `consent=true` fields in API payloads.
5. **Follow proper workflows for real exceptions:** If an activity does not rely on consent, it needs an assessed basis and policy; never let code silently flip `CONSENT_DENIED` to `LEGITIMATE_INTEREST` to keep running.

## 5. Defining Precisely "Consent for What"

Entries in a consent system must bind to **stable purpose IDs**. Displayed copy may adjust wording, yet changing data, purposes, recipients, or consequences can alter the **consented scope**, requiring evaluation of whether new choices must be sought.

| Scope Component | Example | Failure If Omitted |
| --- | --- | --- |
| Data subject | Learner A, unauthenticated visitor, represented person | Account owner's choice misapplied to someone else. |
| Organization / controller | Learning Platform X | Consent for X interpreted as consent for vendor Y's independent use. |
| Purpose | P-RECOMMEND: suggest learning content by progress | Using recommendation consent to send unrelated marketing. |
| Processing operations | Collect study events, infer topics, send suggestions | Consent to show suggestions fails to cover full location tracking. |
| Data categories | Completed lessons, interested topics | Adding health records or out-of-scope data. |
| Recipients | Internal recommender, vendors disclosed when needed | Transferring data to new unassessed partners. |
| Notice version | NOTICE-REC-v3 / policy scope 2 | Unable to prove what content the user saw. |
| Time and status | Granted on day T, unwithdrawn, active | Jobs relying on stale state snapshots. |
| Special conditions | Representative authority, data type, region | Insufficient conditions for children or special data. |

**Avoid creating a global `consent_all=true` flag.** The same person may consent to course updates while refusing personalized ads; another activity like account security may run on another verified basis.

## 6. Consent States: A Clearer Model Than Boolean

### 6.1. Business States

| State | Meaning | Behavior for Consent-Requiring Activities |
| --- | --- | --- |
| **UNKNOWN / NOT_REQUESTED** | No proof of request or choice yet | Do not run; present choice only when appropriate. |
| **PENDING** | Displayed/awaiting, no valid action yet | Do not run. |
| **GRANTED** | Verified acceptance for exact scope | May run **if** all other conditions also hold. |
| **DENIED** | Subject declined | Do not run; do not nag coercively or bypass choice. |
| **WITHDRAWN** | Consent was withdrawn | Execute no new processing based on that consent. |
| **INVALID / OUT_OF_SCOPE** | Missing/invalid proof or fails to cover current purpose | Do not run; escalate to review or request new choice when suitable. |
| **EXPIRED / NEEDS_REVIEW** | No longer meets defined duration/scope conditions | Do not run until validly re-verified. |

**Note:** Some laws, like Article 9 of Law 91/2025/QH15, tie consent validity to subject changes or statutory provisions rather than automatically expiring consent after 30 days. `EXPIRED` here is a **conditional technical state** when scope, rules, or valid organizational policies require it; never impose an arbitrary statutory expiry on everything.

### 6.2. Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> UNKNOWN
    UNKNOWN --> PENDING: presentNotice
    PENDING --> GRANTED: explicitValidGrant
    PENDING --> DENIED: explicitRefusal
    GRANTED --> WITHDRAWN: validWithdrawal
    GRANTED --> NEEDS_REVIEW: materialScopeChange
    DENIED --> GRANTED: laterValidGrant
    WITHDRAWN --> GRANTED: newValidGrant
    NEEDS_REVIEW --> GRANTED: validNewGrant
    NEEDS_REVIEW --> DENIED: refusal
~~~

Never flip **WITHDRAWN → GRANTED** merely because a user logs back in, reloads a page, or a sync job carries old records. A valid re-grant must be a new evidenced event, never stale data overwriting current state.

### 6.3. Store Events Instead of Writing Only the Last Value

A current-state table enables fast lookups; event history explains why that state exists. Use **append-only consent events** with access controls, integrity, and appropriate retention, alongside a **current snapshot** carrying monotonically increasing versions.

Event history must not become an unbounded personal data store. Keep only evidence needed for proof and operations; define rights, retention, and handling for individual requests under applicable frameworks.

## 7. Data Model for Consent Records

Depending on the system, consent may attach to a logged-in user, an unauthenticated device/session ID, or a verified representation relationship. Never merge identities without evidence: consent on a shared device **does not implicitly** represent every user.

~~~yaml
consent_event_id: "evt-7e2f"
subject_ref: "subject-example-01"
controller_ref: "learning-platform-x"
purpose_id: "P-RECOMMEND"
scope_version: "scope-3"
notice_version: "notice-rec-v3"
data_categories:
  - "course_progress"
  - "selected_interests"
recipients:
  - "approved_recommendation_service"
decision: "GRANTED"
decision_method: "explicit_user_action"
captured_at: "2026-11-30T08:00:00+07:00"
effective_from: "2026-11-30T08:00:00+07:00"
subject_verification: "authenticated_session"
proof_ref: "restricted-audit-evidence-12"
actor_role: "data_subject"
policy_review_status: "approved_for_example"
record_version: 15
~~~

**YAML data is mock data.** This is a logical template, not a mandatory GDPR or Vietnamese statutory schema. Never push credentials, cookies, tokens, or unneeded sensitive content into audit stores.

### Why Are These Fields Important?

| Field Group | Purpose |
| --- | --- |
| `subject_ref` / `actor_role` | Knows whom the choice belongs to and whether the individual or an authorized representative acted. |
| `purpose_id` / `scope_version` | Cross-checks the exact planned task against the requested scope. |
| `notice_version` | Enables tracing back the exact content users were informed of. |
| `decision` / `decision_method` | Distinguishes grant, deny, withdraw, and how will was expressed. |
| `captured_at` / `effective_from` | Verifies event ordering and processing windows. |
| `proof_ref` | Links to protected evidence without copying personal data into every log. |
| `record_version` | Detects late updates and stops stale records from overwriting new choices. |
| `data_categories` / `recipients` | Checks whether out-of-scope data or recipients were added. |

### Fields Typically Better Omitted from Evidence

Full IP addresses, GPS locations, granular device specs, ID card images, or full page HTML are not needed by default in every event. If proving choice validity demands specific proof, Legal/Privacy and Security must evaluate minimal data types, storage, and access limits. Versioned notice templates, reference IDs, and timestamps can replace duplicating fresh identity profiles.

## 8. Decision Function Prior to Every Processing Activity

### 8.1. Conclusions Must Have Multiple States, Not Just True/False

A decision API can return:

- **ALLOW:** Activity permitted within specific scope after all conditions pass.
- **DENY:** Activity disallowed; e.g., lacks valid consent.
- **REVIEW:** Policy, identity, applicable law, or scope indeterminate; pause secondary activity and escalate for check.

Never let `REVIEW` default to `ALLOW` upon timeout. For critical activities relying on another basis, design dedicated paths verified by Legal/Privacy and Security.

### 8.2. Technical Pseudocode

~~~typescript
type Decision = "ALLOW" | "DENY" | "REVIEW";

type ProcessingRequest = {
  subjectRef: string;
  purposeId: string;
  operationId: string;
  dataCategories: string[];
  recipientId: string;
};

async function evaluateProcessing(
  request: ProcessingRequest
): Promise<Decision> {
  const policy = await getApprovedPurposePolicy(request.purposeId);
  if (!policy) return "REVIEW";

  if (!policy.permitsOperation(request)) return "DENY";

  if (policy.basis !== "CONSENT") {
    // Do not self-permit: route to separate policy
    // evaluating approved basis/exception.
    return evaluateOtherApprovedBasis(policy, request);
  }

  const record = await getAuthoritativeConsent(
    request.subjectRef,
    request.purposeId
  );

  if (!record || record.status !== "GRANTED") return "DENY";
  if (!record.hasVerifiableEvidence) return "DENY";
  if (!record.matchesScope(policy, request)) return "DENY";
  if (record.withdrawnOrSuperseded) return "DENY";
  if (!policy.specialConditionsSatisfied(request)) return "REVIEW";

  return "ALLOW";
}
~~~

**This is architectural pseudocode, not a production-ready library.** Real functions must guard against concurrent updates, read properly versioned records, authenticate, authorize, resist tampering, handle system failures, bind evidence, and check specific legal conditions. `matchesScope` must rely on versioned policy rather than matching arbitrary client strings.

### 8.3. Enforcement Points Attached Along Data Paths

| Processing Point | What Must Be Checked Before Acting? | If Disallowed |
| --- | --- | --- |
| Frontend enabling SDK | Does purpose rely on consent; current state and matching policy | Do not load/run SDK or tracking under consent-requiring purposes. |
| Backend API | Identity, purpose, fields, recipients, authoritative state | Do not write/transmit data for that activity. |
| Event producer | Appropriate consent before generating events carrying personal info for the purpose | Do not emit out-of-scope events. |
| Message consumer | Re-check prior to task execution if state may have changed | Skip/cancel task or handle per policy. |
| Batch/ETL job | Processing rights per subject or dataset within relevant scope | Filter/exclude ineligible records. |
| Personalization/ML pipeline | Does consent cover purpose, input data, inference, and recipients? | Do not use data for that purpose; check derived data. |
| Third-party export | Fields, purpose, recipient, state, sync method | Do not transfer data; process update/withdrawal requests for sent copies. |

**Design tip:** Blocking at **servers or trusted enforcement points** is mandatory for server-driven APIs/jobs. Frontend gating improves UX and may be needed to stop SDKs loading early, yet must never serve as final authority for server-side processing.

## 9. When to Check: Before Collection, Before Sending, Before Using

A processing activity spans multiple actions: collecting, writing, accessing, analyzing, combining, storing, sharing, or deleting. **Note that privacy-protective actions—such as processing withdrawal or deletion requests—must not be mechanically blocked merely because secondary-purpose consent is absent.** Classify activities carefully to avoid mistakes.

### Scenario 1 — SDK Loads Before Choice Banner

If an app loads an ad library and emits events containing device IDs right on page load, asking for consent seconds later **cannot fix prior operations**. Checks must run before secondary collection starts; inspect SDK configs, script tags, and network requests.

### Scenario 2 — Consented at Signup, Yet Batch Job Runs at Night

User consents at 10:00, withdraws at 14:00, personalization job starts at 23:00. The job **must not** rely solely on a flag packed into the 10:00 event. Re-evaluate authoritative state close to processing time and process recorded withdrawals.

### Scenario 3 — Purpose Changes After Collection

Learners consent to using study progress for content recommendations. Later the organization wants to use that progress for partner ad targeting. The new purpose must be evaluated and carry matching choices/conditions; never infer old `scope_version` is valid for advertisers.

### Scenario 4 — Declining Consent Does Not Mean Deleting All Data

If part of the data is needed for another activity with an appropriate basis, systems should not blindly delete everything or halt core features upon personalization refusal. Separating purposes and scopes allows respecting choices while operating accurately.

### Scenario 5 — Unauthenticated Users

Browser/device choices may be needed under applicable laws and technologies. However, one browser's consent does not bind reliably to one person, especially on shared devices. When users log in or switch devices, apply verified **identity-linking and scope rules**; never escalate processing rights merely from seeing an `"accepted"` cookie.

## 10. Concurrency, Copies, and Latency: Avoiding Stale State

Distributed systems present a challenge: users may withdraw consent right as tasks sit in queues or server regions read caches. Without event ordering, stale consent copies cause processing after state changed.

### 10.1. Authoritative Source

Designate an **authoritative consent store** or policy service able to explain which record drives decisions. Caches optimize reads yet need refresh, invalidation, version binding, and TTLs matching risk.

### 10.2. Monotonic Versions and Concurrency Handling

Every choice update carries a monotonically increasing version or sequence. Consumers must never overwrite `WITHDRAWN` version 22 with a late `GRANTED` version 21. Apply compare-and-swap, transactions, version checks, or architecturally equivalent safeguards.

### 10.3. Binding to Actual Actions

A previously issued decision token is insufficient to permit indefinite usage. For long-running tasks, re-check before steps creating new impact such as scoring profiles, sending messages, or sharing to recipients.

### 10.4. Handling Network Errors or Consent Service Outages

If reliable conclusions cannot be fetched, **pause secondary consent-requiring activities**, queue awaiting recovery, or drop tasks per policy. Never use stale caches as an excuse to ignore withdrawals. For activities with other bases, maintain separate evaluation paths and approved safeguards.

### 10.5. Data Processed Before Withdrawal

Withdrawing consent **does not automatically make prior processing unlawful** merely by virtue of withdrawal. However, continuing to use, retain, or share data generated after withdrawal must be assessed against applicable scopes and bases; duties may arise to delete, restrict, update processors, or fulfill subject rights. Never assume all generated data must be wiped instantly or may be kept forever.

## 11. Syncing Choices to Processors and Secondary Systems

Once data reaches email, analytics, ad, or recommendation platforms, flipping an app flag **is not enough**. A data map is needed to know who holds copies or continues processing for the withdrawn purpose.

~~~mermaid
sequenceDiagram
    participant U as User
    participant UI as Privacy UI
    participant CS as Consent service
    participant API as Backend / job
    participant V as Processor / SDK
    U->>UI: Withdraw consent P-RECOMMEND
    UI->>CS: Authenticated & scoped request
    CS->>CS: Write WITHDRAWN, bump version
    CS-->>UI: Confirm state recorded
    CS-->>API: Emit controlled change event
    API->>API: Block new P-RECOMMEND tasks
    API->>V: Forward stop/restrict request per scope
    V-->>API: Execution status or error
    API-->>CS: Log result, retries, and open items
    UI-->>U: Notify decision and related status
~~~

### Three Things to Keep Separate

1. **Choice recorded:** Consent service updated authoritative state.
2. **New processing blocked:** Points of use enforced the new version, stopping out-of-scope tasks.
3. **Secondary-system data handled properly:** Required actions requested and verified with vendors or derived datasets.

Never announce "all data has been deleted" merely because the system received a withdrawal click. Responses must distinguish completed actions, remaining obligations, timelines, or exceptions permitted by applicable law.

### Idempotency and Retries

Withdrawal events may deliver multiple times to guarantee receipt. Update handlers must be **idempotent**: processing one event repeatedly neither flips states nor restores withdrawn consent. On failure, record pending status, run bounded retries, alert owners, and resolve manually per runbooks if needed; never drop errors silently.

## 12. Non-Misleading UX and Choice Design

### 12.1. Separating Purposes and Avoiding Coercion

Example of an ordering app with three choice sections:

| Purpose | Suitable Presentation to Consider | What to Avoid |
| --- | --- | --- |
| Order confirmation | Explain necessary operations and applicable basis/conditions | Forcing users to "consent to marketing" to place an order. |
| Promotional newsletters | Separate decision when based on consent | Pre-checked boxes, hidden refuse buttons. |
| Personalized ads | Describe data, purpose, recipients, and separate choice when needed | Bundling with "improve service" and enabling tracking pre-choice. |

UI validity depends on context and applicable law, yet the practical rule is **never letting behavior and defaults deceive users**. A declined choice must stay effective across page reloads.

### 12.2. Explaining Real Consequences

If users decline personalized recommendations, the app can still show general course lists if that feature does not depend on the declined purpose. Never use scare tactics like "Declining leaves your account insecure" when unfounded.

### 12.3. Discoverable and Verifiable Withdrawal Paths

Design purpose-based choice management screens with change confirmation and clear explanations. Under GDPR, withdrawing must be as easy as giving consent; under Vietnamese law, withdrawal mechanisms and request forms must match Article 10 and current guidance. Never treat uninstalling the app or manually emailing an unpublished address as the sole default option.

### 12.4. UI Evidence Must Bind to Real Content

Banner versions, notice text, data scopes, and processors must be version-managed. When A/B testing changes copy, track more than overall UI versions—know which content affected choices and whether edits trigger re-consent or validity checks.

## 13. Children, Representatives, Shared Accounts, and Sensitive Data

**Never assume the logged-in user holds authority to consent for all information in an account.** A parent may manage a child's learning account; a buyer may enter recipient details; an employee may enter client files; a shared device has multiple users.

Questions Legal/Privacy and Product must clarify:

- Who is the **data subject** the processing concerns?
- Is the chooser the subject themselves or a representative, and within what scope is **representative authority** verified?
- For children or individuals with limited capacity, what are additional rules on age, notices, verification, rights, and consent under applicable law?
- Is any data sensitive or requiring separated conditions? Does consent need special form, content, or evidence?
- When representative status changes, account relations end, or the represented person reaches relevant age, how are prior choices handled?
- Can authority checks operate with **minimal data** while remaining trustworthy?

In GDPR, children's rules and conditions have dedicated provisions, such as Article 8 within scope; special-category data requires reviewing Article 9. Vietnam's framework carries dedicated rules for children and data categories, requiring matching assessment. **Never hardcode one universal age threshold across all countries or products.**

## 14. Testing: Proving Data Does Not Run Before Permission

Consent testing is more than toggling a button. Include **negative tests** proving systems do not process when conditions are missing.

| Test Case | Input / Scenario | Correct Result for Consent-Requiring Activity |
| --- | --- | --- |
| No choice made yet | New visitor, UNKNOWN | Purpose SDKs/jobs do not run; no out-of-scope secondary data requests. |
| Banner opened yet unclicked | PENDING | Display never treated as GRANTED. |
| Declined | DENIED for P-RECOMMEND | Collects no events, computes no profiles, sends no data for P-RECOMMEND. |
| Consented to A, declined B | A=GRANTED, B=DENIED | Only scoped task A considered; B blocked. |
| Client spoofs `consent=true` | No trusted server record | API refuses processing based solely on that input. |
| Purpose/data changed | New scope incompatible with old proof | Old grant never used for new scope. |
| Withdrawn before batch runs | New version WITHDRAWN | Consumer re-checks and skips task for withdrawn purpose. |
| Old GRANTED arrives after WITHDRAWN | Older version | Never flips state back to GRANTED. |
| Consent service outage | Timeout/disconnect | Fail closed for consent-based activities; error monitoring active. |
| Stale cache in another region | Cache says GRANTED while source has WITHDRAWN | Does not run tasks off old copy beyond policy limits. |
| Invalid representative | Account A chooses for B | Disallowed based on unverified representative role. |
| Consented before new feature launch | Grant for old version | New purpose does not auto-gain permission. |
| Data exported to vendor | Related consent withdrawn | Blocks new sends, issues suitable update commands, logs and tracks outcome. |
| Transactional data with other basis | User refuses ads | Does not accidentally block separately based activities while sending no ads. |

### Inspecting Signals Outside the UI

Using **mock** accounts and data, inspect Network tabs, queues, database rows, analytics debuggers, batch logs, receiving systems, and policy evaluation outputs. Caution: test logs/screenshots can themselves capture personal data if real data is used; never put tokens or sensitive data into QA reports.

### Technical Acceptance Criteria

A test run passes when it demonstrates:

1. **No pre-consent processing:** events and data for consent-requiring purposes never appear before a valid grant.
2. **Exact scope:** granting A does not unlock B or add out-of-scope fields/partners.
3. **Timely enforcement:** withdrawal affects new tasks and queued jobs per approved design.
4. **Evidenced:** grants/withdrawals bind to subject, purpose, version, and valid actor—never just a Boolean.
5. **No collateral breakage:** declining secondary purposes never mistakenly blocks the whole account or rights requests.

## 15. Practice Scenario: Course Recommendation System

### 15.1. Product Requirements

An app has purpose **P-COURSE** for saving study progress under verified conditions and supplementary purpose **P-RECOMMEND** using progress and selected topics to generate personalized suggestions, relying on consent in this learning scenario. An analytics partner is slated to receive certain model-feeding events.

**Design questions:** If a learner declines P-RECOMMEND, can they keep using the learning system normally? Which components must stop? Who is accountable for already-sent data?

### 15.2. Data Flow and Checkpoints

~~~mermaid
flowchart LR
    U["Learner"] --> UI["Choice UI"]
    UI --> CS[("Consent store<br/>purpose + scope + version")]
    U --> L["Learning / progress"]
    L --> Q["Recommendation events"]
    CS --> G{"Consent gate<br/>P-RECOMMEND"}
    Q --> G
    G -->|"ALLOW"| R["Recommendation engine"]
    R --> V["Analytics partner<br/>if permitted"]
    G -->|"DENY / REVIEW"| X["Do not process for<br/>P-RECOMMEND"]
~~~

**Two places to control:** creating/using recommendation events and transferring to the partner. Never block only the final send step if the pipeline already built out-of-scope personalization profiles upstream.

### 15.3. Decision Table

| Learner State | Save Study Progress P-COURSE | Recommend P-RECOMMEND | Send Events to P-RECOMMEND Partner |
| --- | --- | --- | --- |
| Unanswered | Evaluated under P-COURSE's separate approved basis | Do not run | Do not send |
| Consented P-RECOMMEND in scope | Does not alter P-COURSE's separate basis | Runs strictly in approved scope and conditions | Sends only verified scoped fields/partners |
| Declined P-RECOMMEND | Does not auto-stop P-COURSE | Do not run | Do not send |
| Withdrawn P-RECOMMEND | Does not auto-delete progress with other basis | Block new processing; review derived data | Sync suitable requests and verify outcomes |
| Scope shifted from internal recs to ads | Unchanged | Never use old grant for new purpose | Do not send to new partner before conditions met |

### 15.4. Potential Failure Modes

- Frontend merely hides the recommendations panel while backend keeps scoring.
- SDK fires before users see choices.
- Worker builds events for all learners and filters emails only at the last step.
- `WITHDRAWN` record fails to reach the batch-processing region.
- Late `GRANTED` event overwrites withdrawal due to missing version control.
- Third party keeps using received data despite organization logging withdrawal and sending suitable requests.
- A system halts all account processing by misinterpreting P-RECOMMEND refusal as refusing everything.

### 15.5. Definition of "Done"

Product confirms scopes of P-COURSE and P-RECOMMEND; Legal/Privacy establishes conditions and notice rules; Engineering confirms consent service and path checks; Security reviews auth, caches, recipients, and audits; QA tests refusal, withdrawal, scope shifts, and sync errors; Operations monitors failed tasks and exception channels.

## 16. Template Inventory for Purpose and Processing Gate

The sample below depicts a **learning configuration**, not a mandatory legal format. All fields must be tailored to verified legal frameworks and real data.

~~~yaml
policy_id: "POL-RECOMMEND-003"
purpose_id: "P-RECOMMEND"
purpose_description: "Recommend courses based on progress and selected topics"
business_owner: "Learning Product"
controller: "Learning Platform X"
legal_review:
  jurisdiction: "<verified_by_organization>"
  selected_basis: "CONSENT"
  reviewed_by: "<privacy_owner>"
  status: "approved_for_training_example"
scope_version: "scope-3"
notice_version: "notice-rec-v3"
allowed_operations:
  - "read_approved_progress"
  - "build_recommendation"
allowed_data_categories:
  - "course_progress"
  - "selected_interests"
approved_recipients:
  - "internal_recommendation_service"
required_consent_state: "GRANTED"
missing_or_stale_decision: "DENY"
unknown_policy: "REVIEW_AND_BLOCK"
gate_locations:
  - "event_producer"
  - "recommendation_consumer"
  - "third_party_export"
evidence_requirements:
  - "subject_reference"
  - "purpose_and_scope_version"
  - "valid_affirmative_decision"
  - "notice_reference"
  - "capture_time_and_actor_authority"
withdrawal:
  authoritative_store: "consent_service"
  notify_downstream: true
  block_new_processing: true
  reconcile_failed_notifications: true
  deletion_and_retention_review: "by_privacy_and_data_owner"
quality_checks:
  - "no_processing_before_grant"
  - "no_processing_after_valid_withdrawal"
  - "no_old_version_overwrite"
  - "no_unapproved_recipient"
  - "no_cross_purpose_reuse"
review_triggers:
  - "purpose_changed"
  - "new_data_category"
  - "new_recipient"
  - "legal_or_notice_change"
  - "identity_or_representative_change"
~~~

### Reading the Sample Correctly

**`required_consent_state`** is the operational condition for this exact activity. For tasks having another valid basis, do not mechanically copy `GRANTED`; define an evaluated separate policy. **`gate_locations`** lists enforcement points, **`withdrawal`** describes update flows, and **`review_triggers`** mandate updates when scope shifts.

Every word "approved" in the sample is purely mock training data; live environments require authorized sign-off and evidence.

## 17. Operations, Monitoring, and Auditing

### 17.1. Metrics to Track

| Metric | What It Helps Detect | Note |
| --- | --- | --- |
| Rate of tasks receiving DENY/REVIEW by purpose | Jobs calling wrong purpose, missing grants, or policy bugs | Never optimize by loosening checks to inflate task success. |
| Requests arriving pre-choice | SDKs or producers running too early | Distinguish essential technical requests from purpose-driven tracking. |
| Withdrawal propagation latency | Regions/jobs/recipients updating slowly | Pick targets suited to risk and statutory mandates. |
| Out-of-order update events | Versioning and sync bugs | Check replays, idempotency, and transactions. |
| Records lacking verifiable consent origin | Incomplete migrations or proof gaps | Never infer GRANTED when proof is missing. |
| Vendors lacking change-execution ACK | Backlog risk at recipients | Assign owners, retries, SLAs, and escalation. |
| Unreviewed purpose/SDK changes | Drift between live behavior and notices | Gate inside release and change management. |

### 17.2. Just-Enough Audit Trail

Log gate decisions by **purpose ID, operation ID, policy/consent version, outcome, timestamp, safe technical ID, and request correlation ID**. Never dump all personal data flowing through tasks into logs merely to prove checks ran. Logs also need access policies, retention, and sensitivity reviews.

### 17.3. Auditing Beyond the Consent Table

Reconcile consent stores against emitted events, database reads, SDK traffic, queues, batch reports, and vendor dispatch manifests. A table holding `GRANTED` cannot prove **all system processing** stayed within scope; evidence from enforcement points is needed.

### 17.4. Role Assignments

| Role | Responsibilities |
| --- | --- |
| Product/UX | Purposes, clear choices, refusal/withdrawal experiences, and approved copy. |
| Legal/Privacy | Applicable bases/conditions, consent validity, exceptions, special data, and evidence policies. |
| Backend/Platform | Authoritative store, policy decisions, versioning, fail-closed behavior, API and queue gating. |
| Data/Analytics | Ensuring events, ETLs, training, profiles, dashboards, and partners stay in scope. |
| Security | Subject authentication, authorization, proof integrity, log access, and recipient protections. |
| QA | Negative testing, concurrency, outages, withdrawals, scope, and multi-system flows. |
| Operations/Support | Runbooks, tracking failed tasks, handling requests, and processor confirmations. |

## 18. Common Mistakes

| Mistake | Risk | Fix |
| --- | --- | --- |
| Checking only if checkbox was ticked | Invalid consent becomes "true" | Evaluate initial conditions, purpose, and authoritative proof. |
| One flag for all purposes | User agrees to A yet data used for B | Govern scope and decisions by purpose ID. |
| Blocking only in frontend | APIs, SDKs, or jobs still run | Gate at trusted enforcement points before data transfer. |
| Running SDK before asking | Processing happens pre-choice | Block loading/running consent-requiring parts before grant. |
| Trusting `consent=true` from client | Can be forged via requests | Read state from trusted sources; authenticate user and scope. |
| Saving Boolean without evidence | Cannot prove notice, time, or chooser | Records carrying purpose, notice version, action, time, proof. |
| Using stale GRANTED caches | Ignores withdrawals | Versioning, invalidation, re-check near processing time. |
| Worker reads consent at enqueue, skips at run | Mid-queue withdrawals have no effect | Re-check at consumers / prior to side effects. |
| Allowing by default on timeout | Network glitches leak data | Fail closed for consent-based activities; monitor and retry. |
| Old events overwrite withdrawals | Consent silently restores | Sequences/versions, idempotent event handlers. |
| Withdrawal updates only UI state | Vendors and derived data keep running | Propagate, block new tasks, reconcile recipients. |
| Refusing ads breaks login too | Conflates bases across all purposes | Separate policies by verified activity/basis. |
| Keeping old grants across all notice edits | New scope may exceed old consent | Review change impact; seek new choices when needed. |
| Forcing marketing consent to use service | May lack voluntariness | Separate purposes and choice experiences. |
| Account holder consents for everyone linked | Exceeds authority over others | Verify relationships and representation rights. |

## 19. Practical Exercises

### Exercise A — Early-Firing Analytics SDK

A page displays a banner asking about behavioral measurement. On page load, JavaScript generates a session ID and sends `page_view` to the analytics platform. Seconds later the banner appears; initial user state is `UNKNOWN`.

**Tasks:**

1. Trace the real sequence among page load, SDK, requests, banner, and decision.
2. Distinguish events serving consent-requiring activities from events potentially belonging to separately assessed technical operations.
3. Propose how to block loading/running the SDK prior to decision.
4. List two network tests proving zero consent-purpose processing occurs during `UNKNOWN`/`DENIED`.
5. Design a fallback if the SDK cannot disable automatic collection.

**Guidance:** Block secondary-purpose collection before valid consent; inspect real requests, cookies, and SDK-generated IDs; drop/swap the SDK or switch to lower-data approaches if unable to comply.

### Exercise B — Batch Runs After User Withdraws

A learner-ranking job receives a `GRANTED` event at 09:00 and waits until 23:00. The user withdraws at 12:00. The job's cache still holds `GRANTED`.

**Tasks:** Design re-check points; event versions; behavior for queued tasks; fail-closed controls when consent service fails; status reporting to users; which data needs further review.

**Guidance:** Never trust enqueue-time snapshots; `WITHDRAWN` versions must beat old `GRANTED`; block new processing, review derived data/recipients under applicable duties and conditions, and avoid falsely claiming everything was deleted.

### Exercise C — Consented to Newsletters, Refused Ad Sharing

A user enables `P-NEWS` and disables `P-ADS`. Backend saves one `marketingConsent=true` flag and sends all emails and click events to ad partners.

**Tasks:** Identify data and policy errors; design a per-purpose consent table; write three test cases; propose separated event/recipient allowlists; describe roles of Product, Privacy, and Engineering.

**Guidance:** One aggregate flag is insufficient; `P-NEWS` does not cover `P-ADS`. Policies must check purpose ID, fields, recipients, and states; APIs must never use emails out of scope.

### Exercise D — Parent Managing Student Account

A parent consents to the app saving a child's speaking exercises for instant feedback. Later, Data wants to use those audio recordings for model training and third-party sharing.

**Tasks:** Separate purposes, subject groups, valid representatives, contextual sensitive data, and legal conditions to check; build a consent gate for the new purpose; list lower-data alternatives.

**Guidance:** Never infer speech-practice consent covers model training. Verify representative authority, children's conditions, destinations, retention, and alternatives like local processing or reducing audio storage.

### Exercise E — User Has Data Under Multiple Processing Bases

A user requests turning off personalized ads and deleting their account. The system holds ad profiles, transaction invoices, anti-fraud data, and auth logs.

**Tasks:** Design an activity–basis–condition–post-request matrix; avoid allow-all or delete-all errors; pinpoint items needing Legal/Privacy verification; explain responses per data group.

**Guidance:** Separate marketing consent from invoice duties or other verified bases. Withdrawal affects consent-based activities; remaining data must be reviewed per purpose/conditions and related rights rather than one global flag.

## 20. Pre-Release Review Checklist

- [ ] Recorded purpose and basis/conditions for **every** processing activity, without bundling everything under one checkbox.
- [ ] Legal/Privacy determined which activities need consent and which scopes/exceptions apply under active regimes.
- [ ] Consent wording is clear, specific, transparent, non-coercive, with appropriate affirmative-action controls.
- [ ] Consent records link subject, valid actor, purpose, scope, notice, timestamp, and minimal proof.
- [ ] Undecided, declined, withdrawn, out-of-scope, or unverifiable states block consent-based activities.
- [ ] Frontend never auto-runs SDKs or collects out-of-scope events prior to valid choice.
- [ ] Backend/APIs and data pipelines check consent from trusted sources; client Booleans ignored.
- [ ] Message consumers and batch jobs re-check state close to impactful processing time.
- [ ] Update records carry versions and block old events from overwriting withdrawals.
- [ ] Consent-service outages never turn into default permission to process.
- [ ] Reviewed caches, other regions, recipients, derived data, and withdrawal state sync.
- [ ] Users have suitable change/withdrawal channels with honest outcome reporting.
- [ ] Children's data, representatives, and special data categories have separate condition checks.
- [ ] Negative tests passed: `UNKNOWN`, `DENIED`, `WITHDRAWN`, scope mismatch, stale cache, race conditions, and vendor failures.
- [ ] Updated purpose register, data inventory/map, retention, subject rights, proof, and review triggers.

### Completion Bar

A mechanism is **review-ready** when another engineer can pick any processing operation and trace **purpose → basis → conditions → consent record if needed → policy version → decision point → allowed actions → recipients → withdrawal enforcement → test evidence**.

Never equate **having a code gate** with **the entire operation being lawful**. Legal conclusions, purposes, necessity, and technical controls must be reviewed together.

## 21. Self-Check Questions

1. Why is checking whether a checkbox is ticked insufficient to conclude data may be processed?
2. Must every personal data processing activity rely on consent? Why?
3. Someone consents to `P-NEWS` yet declines `P-ADS`. How must policies behave?
4. What information helps prove a grant matched the displayed content?
5. Why must SDKs be gated **before** loading or running, rather than merely hiding a banner?
6. `UNKNOWN`, `DENIED`, and `WITHDRAWN` differ in proof, yet what do they share for consent-based activities?
7. Why must queue consumers re-check consent instead of relying only on enqueue-time state?
8. What is a stale cache, and how do you stop old choices from overwriting withdrawals?
9. Why does withdrawing consent not necessarily mean erasing all data in the system?
10. When processing parent-managed children's data, what must be verified before using consent?
11. Can GDPR be used automatically as a legal template replacing Law 91/2025/QH15?
12. Which three types of technical evidence prove a system actually stopped a purpose after withdrawal?

**Suggested Answers:** Consent must be valid under applicable law and match person, purpose, scope, time, and version. Other activities rely on verified alternative bases/exceptions; avoid global flags. For consent-requiring activities, `UNKNOWN`/`DENIED`/`WITHDRAWN` disallow processing. Backends, SDKs, queues, batches, and third parties must enforce conclusions; consumers re-check fresh state and block overwrites via versions. Withdrawal affects consent-based processing per rules, while other data/purposes require separate evaluation. Evidence can include consent events, decision logs, and network/batch/vendor test results.

## 22. References

1. **EU GDPR, Regulation (EU) 2016/679**, especially Articles 4(11), 6, 7, 8, and 9: [Text on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
2. **European Data Protection Board** — explaining consent basis, voluntariness, specificity, clarity, and withdrawal: [Process personal data lawfully](https://www.edpb.europa.eu/sme/be-compliant/process-personal-data-lawfully_en).
3. **Vietnam, Personal Data Protection Law No. 91/2025/QH15**, effective 01/01/2026, especially Articles 9, 10, 11, and 19: [Official Gazette](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578.htm).
4. **Vietnam, Decree No. 356/2025/NĐ-CP**, effective 01/01/2026, detailing certain articles and implementation measures: [Government Document Portal](https://vanban.chinhphu.vn/?docid=216387&pageid=27160).

When designing or operating, check **currently effective editions, amendments, sectoral laws, and actual territorial scope**. Technical templates in this lesson serve educational purposes, not automatic compliance conclusions.

## 23. Remember and Apply

**A consent choice protects privacy only when verified and enforced prior to the corresponding processing activity.** Interfaces must produce meaningful choices; consent stores must hold reliable proof; APIs, SDKs, batches, and recipients must respect exact purposes and states; and withdrawal must alter system behavior, not merely one database row.

In your next feature, pick **one activity expected to use consent**, document its specific purpose and three states (**not yet consented – consented – withdrawn**). Map every place data could be collected or used, mark mandatory check points, write at least five **must-not-process** test cases, and test a withdrawal scenario while a job is queued. Once you can demonstrate no task steps outside permitted scope and the system handles every change accurately, you have turned *Privacy by Design* into observable, verifiable behavior.
