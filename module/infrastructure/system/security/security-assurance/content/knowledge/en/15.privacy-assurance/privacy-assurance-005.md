# Consent in Privacy Assurance: designing, proving, and managing the consent lifecycle

## 1. What is consent and why does it need assurance?

**Consent** in data protection is an **act expressing a data subject's choice** regarding one or more clearly described data processing purposes, under the conditions of **applicable law and policy**. A checked box or an API receiving `true` **is not enough on its own** to assert valid consent.

In the **Privacy assurance** chapter of module **SECURITY_SECURITY_ASSURANCE**, the central question is not merely "is there an Agree button?", but:

- Is consent the **appropriate processing basis** for this purpose, or is another basis suitable?
- Do users have a **genuine choice**, receive sufficient information, understand each purpose, and have the ability to refuse?
- Can the organization prove **who consented, to what, under which notice version, at what time, and via which method**?
- Is consent state **properly enforced across all services**, including batch jobs, analytics, external providers, and synchronized data?
- When users **withdraw consent**, does the system halt processing based on that consent, and how is effectiveness verified with evidence?
- Are cases involving children, representatives, sensitive data, multiple controllers, or national rules evaluated against actual legal bases?
- Who assesses controls, collects evidence, handles findings, and decides residual risk?

For example, a Java/Spring Boot learning platform manages learner profiles, submissions, exam scores, and provides course recommendations. The system may **need** to process certain information to deliver the service or meet obligations, whereas using personal learning data for **optional marketing recommendations** may require evaluation under a **separate purpose and processing basis**. Everything must not be lumped into a single "Agree to terms" button.

**Privacy assurance** evaluates the chain **privacy objective → processing activity → processing basis → consent requirement → implemented control → testing → evidence → findings and monitoring**. Passing a consent control in one UI does not prove all organizational processing complies with law or is secure.

### Learning objectives

After this lesson, learners can:

1. Distinguish consent from **privacy notices**, terms of use, authentication, contracts, UI preferences, and other processing bases.
2. Design consent that is **purpose-specific, informed, offers genuine choice, and is withdrawable** per applicable policies/laws.
3. Model a **purpose registry, consent records, event history, policy versions, and effective states**.
4. Design controls for **enforcement, propagation, withdrawal, and evidence** across Java/Spring Boot, event processing, and third parties.
5. Analyze threat scenarios, dark patterns, under-evidenced records, sync failures, or out-of-purpose data usage.
6. Build a test matrix and assurance package supporting audits, finding handling, and continuous assessment.

> **Principle:** Consent is a **data subject's decision in a specific context**, not a blanket boolean shared across all purposes. "Having a consent record" does not prove the consent is valid or that all systems respected that decision.

## 2. Consent is not the only processing basis

Before requesting consent, **identify the processing activity, purpose, and applicable legal basis**. Depending on the law, data processing may rely on consent or another basis with specific conditions. **Do not default to consent as mandatory or optimal for every activity**, nor arbitrarily switch bases to bypass user rights.

| Illustrative LMS activity | Question on basis | Why classification matters |
|---|---|---|
| Login and access authorization | Which data is needed to deliver the service, security, and meet requirements? | Do not design "withdraw security consent" making services unable to keep mandatory logs under another lawful basis. |
| Storing exam submissions and grades | Which academic/contractual relationship or obligation creates processing need? | For essential processing, using optional consent as sole basis creates illusory choice. |
| Sending course promo emails outside core scope | Which consent or marketing rules do applicable laws/regulations require? | Users must have appropriate choice and the system must respect the selected scope. |
| Analyzing learning behavior for optional recommendation models | What are the purpose, data, recipients, impact level, and basis? | Consent for one purpose does not auto-expand to model training, profiling, or secondary sharing. |
| Transferring data to analytics vendor | Who is controller/processor, what roles, purpose, processing location? | Contract evidence or installed SDK does not replace consent and shared-responsibility rules if required. |
| Retaining audit logs to investigate unauthorized access | Is there a separate approved basis and retention period? | Withdrawing marketing consent does not automatically erase audit trails needed under another basis. |

### Document "legal basis mapping" before writing UI

A **processing register** should link each processing activity to: data categories, subject categories, purpose, processors, lawful basis, duration, related rights, notice/consent duties, retention, and security controls.

**Legal note:** Requirements for consent vary across legal systems and processing types. For example, GDPR concepts often describe consent as **freely given, specific, informed, unambiguous**, yet systems in Vietnam or cross-border processing must check **effective local texts, subjects, data types, and distinct obligations**. This lesson provides an **engineering/assurance methodology**, not legal advice or compliance conclusions for a specific organization.

## 3. Core properties of trustworthy consent

Appropriate consent typically must prove properties matching the **selected legal framework**:

| Property | Assurance question | Good design example | Failure indicator |
|---|---|---|---|
| **Freely given** | Does the user have genuine choice without unnecessary coercion? | Refusing marketing does not break essential learning features. | "Agree to share data for ads, otherwise cannot view grades" with no binding necessity. |
| **Specific** | Is consent for defined purposes without bundling unrelated ones? | Separate "course promo emails" from "personalized recommendations". | One checkbox unlocking all current and future use cases. |
| **Informed** | Clearly states who processes, what data, purpose, sharing, rights, and withdrawal? | Clear wording, detail links, exact version. | Vague phrasing "to improve experience", failing to define processing. |
| **Unambiguous affirmative action** | Is there a provable affirmative act of agreeing? | Optional checkbox **unchecked by default**, per-purpose buttons. | Treating silence, scrolling, or pre-ticked boxes as consent when law requires opt-in. |
| **Withdrawable** | Can users change their choice and does the system enforce it? | Working Preferences page, withdrawal events, and verified enforcement. | Has a "Withdraw" button yet analytics jobs run for weeks unchecked. |
| **No purpose substitution** | Processed strictly within informed and accepted scope? | Marketing consent does not allow third-party profiling. | Using broad consent to sell/share data out of purpose. |
| **Verifiable evidence** | Is there proof of content, time, actor, source, action, and effect? | Consent ledger, notice version, API events, test reports. | Storing only `consent=true`, unclear what was agreed to. |

**Do not assume all rules above share identical legal phrasing across countries.** Privacy/legal teams must finalize mandatory requirements per purpose/data group; security assurance turns them into **measurable criteria and tests**.

## 4. Distinguishing consent from notice, acknowledgement, and preference

| Concept | What does it mean? | What must not be inferred |
|---|---|---|
| **Privacy notice** | Transparent notification about data processing. | Simply displaying a notice does not prove consent was obtained. |
| **Acknowledgement** | Confirming receipt/reading of information or terms. | "I have read" does not necessarily mean "I consent to processing purpose X". |
| **Terms of service acceptance** | Accepting service usage terms. | Does not automatically cover all personal data processing purposes. |
| **Consent** | Purpose-specific choice by the data subject meeting applicable requirements. | Does not grant permission to process all data indefinitely. |
| **Preference** | Customizing UI/marketing/cookie options. | A preference is not necessarily legally valid consent if other conditions are missing. |
| **Opt-out / objection** | Mechanism to object to/halt a processing type under applicable basis/rules. | Not always equivalent to consent withdrawal. |
| **Authentication** | Proving the requester controls credentials. | Valid login does not mean the user consented to marketing. |
| **Authorization** | Defining user/service permissions on resources. | An admin allowed to edit configs has no authority to "consent on behalf of" users without legal authority. |

### Concrete example

A user registers for an online learning account and accepts the **learning terms of service**. This does not prove the user consented to **sharing study progress with advertising partners**. If the system requires separate consent for that purpose, there must be a **separate action, notice version, ledger, and withdrawal mechanism**.

Conversely, a "Turn off push notifications" toggle may be an operational device preference; assess the processing basis and corresponding telecommunications rules rather than assuming it represents GDPR consent or the entirety of privacy decisions.

## 5. Building a purpose inventory before requesting consent

To avoid bundling consent, build a **purpose registry**: an identified purpose with accountable owner, data, basis, and participating systems.

| Purpose ID | Activity | Data categories | Sources and processing locations | Required criteria |
|---|---|---|---|---|
| `PUR-LEARNING-CORE` | Deliver courses, store submissions/grades. | Student ID, course enrollment, submissions, grades. | LMS, DB, storage, authorized instructors. | Establish appropriate basis; do not force optional opt-in by default. |
| `PUR-COURSE-RECOMMEND` | Personalize optional course suggestions. | Learning history and necessary interactions. | Recommendation service, analytics pipeline. | If consent is basis: separate choice, validity conditions, withdrawal. |
| `PUR-MARKETING-EMAIL` | Send course promotional emails. | Contact address and channel preference. | Messaging service and email provider. | Check marketing laws/rules; separate from essential transactional content. |
| `PUR-PRODUCT-ANALYTICS` | Measure usage to improve service. | Minimized events, pseudonymous IDs if appropriate. | Analytics SDK/warehouse. | Identify purpose, basis, whether SDK/tracker requires consent. |
| `PUR-SECURITY-AUDIT` | Detect unauthorized access, investigate. | Security events, actor/resource/time. | Audit store, SOC. | Identify other basis if appropriate, retention, and access limits. |

These rows are **modeling examples**, not asserting legal bases for a real system. Each purpose must have a **version** and **stable semantics**: if expanding "in-LMS personalization" to "sharing profiles with ad partners", do not reuse the old ID/consent and call it valid.

### Checklist for a purpose

- Are objective and processing operations described in terms users understand?
- Are data categories, subject groups, recipients, controller/processor roles, and transfer boundaries clear?
- Have lawful basis/consent requirements been determined by authorized functions?
- Does consent have **separate requirement, optional choice, and what granularity**?
- What are conditions to start and stop processing based on consent validity?
- How will previously collected data, retention, deletion, and interactions with other bases be handled?
- Who owns the purpose/control, who implements, and who assesses?

## 6. Consent by purpose, data type, and recipient

**Granularity** must suffice so users do not have to accept unrelated purposes just to use one feature.

### An example of separating choices

| UI choice | Purpose ID | What must the system do when denied? |
|---|---|---|
| "Send emails recommending relevant courses." | `PUR-MARKETING-EMAIL` | Do not send promo emails relying on denied consent; still send essential notices if another basis applies. |
| "Use study history to suggest courses in-app." | `PUR-COURSE-RECOMMEND` | Stop using data for consent-based personalization; provide non-personalized UI where appropriate. |
| "Allow non-essential analytics cookies/trackers." | `PUR-PRODUCT-ANALYTICS` if required by basis. | Do not load/activate consent-dependent trackers before effective consent. |

**You cannot merge** these three choices into a single `allowPersonalDataProcessing` flag and easily prove purpose limitation. A blanket flag complicates withdrawal, auditing, remediation, and vendor handling.

### Never silently change a purpose's meaning

If additional data/recipients or a materially different purpose must be processed, evaluate:

1. Does the change fall within the **informed/consented scope**?
2. Does the processing basis remain valid and is **fresh consent** needed?
3. Must a new notice/purpose version be displayed, reviewed, or approved?
4. How will legacy events/syncs and evidence be reconciled?

Consent under version v1 does not automatically become consent for version v2 if v2 expands purpose beyond original scope.

## 7. User experience: consent must not be designed to deceive

**Dark patterns** are UI designs making it hard for users to refuse or understand consequences. A good privacy control must inspect **actual UI behavior**, not just whether the backend saves a checkbox.

| Problematic design | Impact | What to check |
|---|---|---|
| Optional consent checkbox pre-checked. | Fails affirmative action when law requires opt-in. | Default unset/off, test initial UI state. |
| "Accept all" prominent, refuse buried across steps. | Unbalanced choice, steering users. | Clarity, click parity, comparable layout per criteria. |
| Vague purpose text or dense legalese. | Not informed; users do not understand data usage. | Usability review, plain language, purpose-specific copy. |
| Refusing breaks unrelated learning features. | May create coercive conditions. | End-to-end journey test on deny/withdraw. |
| Withdraw button exists only buried in an email. | Withdrawal harder than consenting. | Journey tests and support/escalation. |
| Repeatedly popping up prompts after withdrawal. | Undue pressure; poor UX and choice integrity. | Frequency caps and non-coercive UX review. |
| Changing wording while keeping notice version. | Evidence cannot reconstruct text at consent time. | Versioned notices, change control, snapshots/hashes. |
| Using English when user group cannot understand it. | Reduces informed nature. | Locale/version mapping, accessibility tests. |

### Example short, transparent UI copy

> **Personalized course recommendations — Optional**  
> If you choose to agree, we use your course history and in-app interactions to suggest courses that may fit. You can still use core learning features if you decline. You can change your choice anytime in **Privacy Settings**. See details on data, retention, and processors in the linked versioned privacy notice.

This is a **wording example**, not yet a complete notice: content must be approved by privacy/legal, checking recipients, retention, processing locations, and specific obligations.

### Check accessibility too

Consent controls must work with keyboards, screen readers, and mobile; buttons must have clear labels, not rely solely on color to distinguish choices, and not force inaccessible refusal steps. **Marketing A/B tests** must not silently alter consent logic or create misleading conditions.

## 8. Consent lifecycle: grant, deny, withdraw, expire, re-consent

Consent is a **sequence of decisions over time**. Putting a boolean on the `users` table misses changes in purpose, notice, and propagation.

| Illustrative state | Meaning | Effect on consent-based processing |
|---|---|---|
| `NOT_ASKED` | No valid choice recorded yet. | Do not start opt-in-requiring processing merely due to missing answer. |
| `GRANTED` | Evidence an authorized party consented to specific purpose/version. | Can process within approved scope and conditions. |
| `DENIED` | User refused specific purpose. | Do not process under that consent; record to avoid nagging prompts. |
| `WITHDRAWN` | A prior consent was withdrawn. | Stop future consent-dependent activities; handle propagation and data per policy. |
| `EXPIRED` | Expired per policy/law or configured duration. | Require reassessment/re-consent before continuing consent-dependent activity. |
| `RECONSENT_REQUIRED` | Purpose/notice changed requiring new decision. | Do not apply old consent to unapproved new processing. |
| `UNDER_REVIEW` | Subject/representative/workflow lacks sufficient evidence to conclude. | Do not auto-convert state to GRANTED; escalate to proper authority. |

**Real systems do not have to use these exact state names.** What matters is clear **semantics, state transitions, validity conditions, and evidence**.

```mermaid
stateDiagram-v2
    [*] --> NOT_ASKED
    NOT_ASKED --> GRANTED: valid affirmative consent
    NOT_ASKED --> DENIED: refused
    DENIED --> GRANTED: fresh consent after being informed
    GRANTED --> WITHDRAWN: withdrawn
    GRANTED --> EXPIRED: expired per policy
    GRANTED --> RECONSENT_REQUIRED: material purpose/notice change
    WITHDRAWN --> GRANTED: new valid consent
    EXPIRED --> GRANTED: new valid consent
    RECONSENT_REQUIRED --> GRANTED: new valid consent
    RECONSENT_REQUIRED --> DENIED: refused new purpose
```

**Key rule:** When `GRANTED` transitions to `WITHDRAWN`, do not wipe history back to `NOT_ASKED`; retain **minimal lawful evidence** explaining why data was previously processed and when the system halted.

## 9. Different timestamps in consent

| Timestamp | Meaning | Why it matters |
|---|---|---|
| `displayedAt` | When notice/consent UI was shown. | Does not prove the user made a choice. |
| `decidedAt` | When user submitted grant/deny/withdraw action. | Distinguishes user action from server receipt. |
| `recordedAt` | When server successfully persisted the record. | Reconciles transactions and event ordering. |
| `effectiveAt` | Time decision takes effect per policy. | Defines when processing must halt or may begin. |
| `propagatedAt` | When downstream received and applied state. | Avoids confusing "event sent" with "enforced". |
| `verifiedAt` | When system/assessor verified actual enforcement. | Evidence of final outcome. |
| `expiredAt` | Expiry timestamp if applicable per approved basis. | Prevents using stale choices. |

**The gap between `effectiveAt` and `propagatedAt` requires careful handling**: if withdrawal is effective yet a batch consumer has not received the event, services must not keep processing consent-gated data indefinitely. Options include a central decision store, versioned deny-by-default, point-of-use policy checks, or quarantine during sync; the specific design must follow **approved risk and allowable latency**.

## 10. Who can consent? Subjects, representatives, and authority

An API request with `userId` and `consent=true` is not enough. The system must prove **the actor has authority to decide for the subject**.

| Case | Risk | Required assurance |
|---|---|---|
| Adult user deciding for self | Account/session hijacked or client spoofs request. | Authenticated principal, CSRF/session controls, intent binding, and audit. |
| Parent/guardian deciding when required by law | Self-claimed representative lacks authority; wrong age. | Relationship/authority verification, age, legal conditions per jurisdiction. |
| Minor with decision capacity within legal scope | Applying one generic age threshold, missing joint workflows. | Age rules, data type, purpose, and legal-defined consent/permission workflow. |
| School staff acting for a learner | Support role lacks authority to consent on behalf of user. | Clear representation policy; separate admin tasks from subject decisions. |
| Guest/organization representative | Representation authority expired or out of scope. | Sponsor/organization relationship, audit, and delegation duration. |
| Workload/API sending consent event | Bot auto-assigning consent for users. | Service may only **record events from flows with source evidence**, not invent subject decisions. |

**Do not pick a fixed age threshold** across all environments and processing types; laws on children/representatives and sensitive data vary. Conditions must be specifically defined by legal/privacy and tested using synthetic data in authorized environments.

### Example risk when trusting request body

An endpoint `POST /consents` accepts `subjectId` from the client without comparing against the authenticated principal. Learner A can submit B's ID to enable recommendations/ads for B. This is both an **authorization flaw** and a **consent evidence provenance failure**: the server created a seemingly valid record that does not reflect the true subject's choice.

## 11. Consent record: what to store to prove it?

A record holding only `marketingConsent=true` is insufficient. A **consent ledger** should store data **sufficient to reconstruct the claim**, without collecting unnecessary extra PII.

| Field | Purpose | Test check |
|---|---|---|
| `consentEventId` | Unique event identifier, supports audit/idempotency. | Retries do not create conflicting decisions. |
| `subjectId` and namespace | Identifies data subject per authoritative system. | Does not mis-map if email/username changes. |
| `actorId` and authority | Who made the decision—for self or as representative? | Check token, subject binding, and representation. |
| `purposeId` and `purposeVersion` | Exact purpose chosen. | v1 grant not used for out-of-scope v2 purpose. |
| `noticeId`/`noticeVersion`/`contentDigest` | Text provided to user at decision time. | Can retrieve exact wording/locale/version; digest from trusted source. |
| `decision` | GRANT, DENY, WITHDRAW, EXPIRE, or defined actions. | Silence never recorded as GRANT. |
| `decidedAt`, `recordedAt`, `effectiveAt` | Ordering and effectivity. | Clocks/timezones, event ordering, and races. |
| `channel`/`collectionMethod` | Web UI, mobile, support flow, authenticated API. | Valid method, no bypass paths. |
| `proofReference` | Reference to authentication and appropriate representation proof. | Never store raw access tokens/secrets. |
| `policyVersion` and `legalBasisReference` | Criteria applied at the time. | Assessor matches exact version. |
| `correlationId` and `sourceSystem` | Tracks propagation to processors. | Can correlate request, ledger, and downstream effects. |
| `recordIntegrity` and access metadata | Reduces post-hoc event tampering risk. | Restricted writes, append-only semantics, audit, and backups. |

**Protect the privacy of the ledger itself:** IP, device fingerprint, or user-agent should not be collected endlessly just to "boost evidence". Choose metadata based on **necessity, proportionality, retention, and applicable law**. Do not retain full session screenshots or auth credentials if a notice snapshot/version and server-side event meet requirements.

### Event history and effective state

A practical design may include:

- **Immutable/append-only event history** under controlled write permissions: decisions that occurred and references.
- **Current effective state** computed per (subject, purpose, scope), with version/revision for fast API checks.
- **Processing decisions** at point of data use: relying on current effective state, not unbounded stale copies.
- **Propagation records** to each processor/consumer and reconciliation outcomes.

"Append-only" is an architectural goal and **does not guarantee tamper-proofing on its own**; access controls, integrity/backups, reviews, and unauthorized-change detection are required.

## 12. DFD: where do consent data and decisions flow?

```mermaid
flowchart LR
    USER["E1: Learner"] -->|"F1: grant/deny/withdraw + session"| API["P1: Consent API"]
    API -->|"F2: check principal/authority"| IAM["E2: IdP / IAM"]
    API -->|"F3: validate purpose + notice"| REG[("D1: Purpose/Notice registry")]
    API -->|"F4: event + revision"| LEDGER[("D2: Consent event ledger")]
    LEDGER -->|"F5: effective state"| DECIDE["P2: Consent decision service"]
    DECIDE -->|"F6: allow/deny purpose"| REC["P3: Recommendation service"]
    DECIDE -->|"F7: allow/deny purpose"| MARK["P4: Marketing workflow"]
    LEDGER -->|"F8: withdrawal event"| OUTBOX["P5: Outbox/dispatcher"]
    OUTBOX -->|"F9: propagate control decision"| VENDOR["E3: External processor"]
    VENDOR -->|"F10: acknowledged/verified state"| RECON["P6: Reconciliation"]
    RECON -->|"F11: evidence/finding"| AUDIT[("D3: Privacy assurance store")]
    API -->|"F12: decision audit"| AUDIT
```

### Trust boundaries to clarify

1. **Browser/mobile → API:** User input is untrusted; CSRF protection if cookie-based, session protection, actor-subject binding.
2. **API → IAM:** Authentication does not automatically verify representation authority; policy and authoritative source needed.
3. **API → purpose registry:** Registry must be versioned/approved; never let clients invent arbitrary purposes.
4. **Ledger → decision:** Consistency, revisioning, and behavior when effective state is unreadable must be defined.
5. **Service → processor:** Vendor receives right purpose/subject, governed by contract, ownership checks, and transport/security.
6. **Event → evidence:** Event delivered/acknowledged does not automatically mean data processing stopped; scoped verification needed.

**A DFD is a threat modeling artifact**, not proof controls are operating. Assurance must inspect runtime, configs, APIs, data pipelines, and vendor evidence.

## 13. Threat modeling: when consent is spoofed or ignored

| Threat ID | Scenario | Risk | Key control |
|---|---|---|---|
| `THR-CON-01` | Pre-selected checkbox or coercive wording prevents active consent. | Consent may be invalid; choice rights violated. | UX/notice review, opt-in tests, legal approval. |
| `THR-CON-02` | Client sends another person's `subjectId` to change consent. | Spoofed choice and improper data processing. | Server principal binding, BOLA negative tests. |
| `THR-CON-03` | Marketing service checks consent only at signup, not before campaigns. | Sends after withdrawal. | Effective-state gate before each send, change events. |
| `THR-CON-04` | Recommendation cache keeps personalizing after withdrawal. | Continued out-of-scope processing. | Cache invalidation, stale-revision handling, monitoring. |
| `THR-CON-05` | User consented to purpose v1, system auto-expands to vendor v2. | Unapproved new purpose. | Purpose/notice versioning, compatibility review, re-consent. |
| `THR-CON-06` | Ledger silently altered by admin to show GRANTED. | Fake evidence, baseless data processing. | Append-only controls, privileged audit, integrity checks. |
| `THR-CON-07` | Withdraw event lost in queue/retry while UI says "withdrawal complete". | Downstream continues processing. | Outbox, reconciliation, honest user-facing status. |
| `THR-CON-08` | Analytics SDK loads and sends data before consent decision. | Unintended collection on page load. | Pre-init gating, network tests, tag manager policy. |
| `THR-CON-09` | Fake parental consent or expired representation relationship. | Processing children's data without proper authority. | Representation verification, legal criteria, and audit. |
| `THR-CON-10` | Support staff enables consent for learner without authority. | Choice integrity and false evidence. | Role segregation, approval/proof, negative tests. |
| `THR-CON-11` | Tracking via an API or batch job missing purpose tags. | Consent enforcement bypass. | Processing inventory, purpose tags, route/job reviews. |
| `THR-CON-12` | Withdrawal treated as deleting all audit records under other bases. | Loss of evidence/compliance capability. | Basis-specific data lifecycle, retention review. |
| `THR-CON-13` | Legal basis arbitrarily reassigned after withdrawal to continue marketing. | Evading withdrawal rights and transparency. | Approved basis registry, change review, legal assessment. |
| `THR-CON-14` | User cannot understand language or UI lacks accessibility. | Uninformed/meaningless decision. | Localized notices, usability/accessibility tests. |

**How to log a finding:** If tests prove a tracker transmits data before opt-in under applicable rules, log a finding with network traces, notice/policy, environment, expected/actual, and synthetic test data. Do not blindly label every cookie or request a violation without identifying purpose, function, basis, and corresponding legal requirements.

## 14. Consent enforcement: checking at the point of data use

**Saving consent only when the user clicks is insufficient.** Every consent-dependent processing activity must have a **decision point** checking effective state for the exact subject, purpose, version, and context.

| Processing point | Enforcement question | Test example |
|---|---|---|
| **Backend API** | Does service receive right principal/purpose? Is consent valid before processing? | Do not send recommendation data when DENIED or WITHDRAWN. |
| **Frontend/SDK** | Do trackers avoid loading/sending before opt-in; does withdrawal stop activity? | Browser network trace before/after choice. |
| **Batch/ETL** | Does job check at runtime? Does it exclude withdrawn subjects? | Dataset/batch test with grant→withdraw race. |
| **Cache/materialized view** | Does a new consent revision trigger proper invalidation? | Withdraw then verify no stale cached personalization. |
| **Email marketing** | Is there an updated suppression/gate before sending? | Message queued before withdrawal is not sent erroneously. |
| **Third-party processor** | Did event arrive, did provider enforce, and is there ACK/evidence? | Reconciliation, sample tests, provider reports. |
| **Model training/derived output** | Are purpose, inputs, and withdrawal handling defined? | Data lineage, legal/privacy assessment, removal/retraining policy per tech and obligations. |

### Default when consent is missing

When an **activity depends on valid consent** and the server cannot verify state, default to **not running consent-dependent processing** or queuing/quarantining per design. Never assign `GRANTED` merely because the consent service failed.

**Do not blindly apply "deny all processing":** Essential processing or processing allowed under **another basis** exists. Those activities must be clearly identified and governed by **basis-specific controls** to avoid both violating privacy and breaking the service.

### Operational conditions to measure

- Decision latency, availability, and acceptable load-shedding/caching strategies.
- Maximum staleness window and handling out-of-order events.
- Consistency between ledger, effective state, and downstream stores.
- Scope across person/tenant/recipient/region, not merely purpose name.
- Error handling, retries, dead-letter queues, backfills, and effectiveness evidence.

## 15. Withdrawal: "withdrawing" must have measurable results

Withdrawal is not a decorative UI button. For consent-based processing, the system must evaluate **future behavior, pending tasks, already-collected data, and dependent systems** per applicable requirements.

### Eight-step workflow

1. **Receive authorized decision:** authenticate principal/representation and target purpose.
2. **Record effective state at authority:** create `WITHDRAW` event with revision and timestamp; prevent stale GRANT overwrites.
3. **Apply policy immediately at decision points:** consent-gated services stop creating new non-compliant processing.
4. **Emit events to consumers:** use outbox/dispatcher or equivalent reliable mechanism; idempotent.
5. **Handle in-flight and queued work:** cancel/suppress unsent tasks; define policy for running tasks.
6. **Notify processors:** transmit exact subject/purpose, collect acknowledgements, and verify outcomes where possible.
7. **Handle already-collected data:** assess stopping use, deletion, anonymization, retention under another basis, or retention/contract per privacy/legal decision and applicable requirements.
8. **Verify and report:** check APIs, queues, SDKs, data, vendors; record timing/limits/findings and honest user-facing status.

### Withdrawal does not always mean deleting all data immediately

Withdrawing consent typically alters **the ability to continue processing based on that consent** under applicable rules, yet **does not automatically** mean deleting all prior data or data validly retained under another basis. Separately evaluate deletion rules, retention, completed transactions, audits, and contractual/legal duties.

For example, a user withdraws consent for **course recommendation marketing**. The system must halt consent-dependent marketing. Yet **exam records** and security audit logs may belong to other processing activities with separate bases; do not delete them blindly "just to be safe".

### When completion cannot be instantaneous

If withdrawal is effective yet downstream remains pending, UI should distinguish **"Choice recorded"** from **"Sync/verification complete"** when the distinction matters. Never make false promises that all data was deleted or vendors stopped processing without evidence; equally, never delay execution indefinitely under "processing".

## 16. Version management and preventing replay of stale choices

Consent can be mishandled if multiple tabs/devices or events race. Example:

- 09:00 user GRANTS.
- 09:05 user WITHDRAWS on mobile.
- 09:06 a delayed GRANT request from an idle desktop tab arrives late.

If the backend merely takes the "last arriving" event without checking **user intent, state/rule versions, idempotency, and logical ordering**, an old request can unintentionally re-enable consent.

### Design rules

| Issue | Measure to consider | Test |
|---|---|---|
| Retry request | Idempotency key bound to actor/subject/purpose/action. | Retrying the same request does not create multiple distinct GRANTs. |
| Concurrent updates | Optimistic locking/revision or transaction serialization. | Two requests with same `expectedRevision`: only one commits or conflicts. |
| Delayed old events | Monotonic sequence/version; consumers ignore stale events. | WITHDRAW revision 7 arrives before GRANT revision 6. |
| Stale consent UI | Check notice/purpose version and require re-consent if scope changed. | Request from old tab cannot accidentally accept a new purpose version. |
| Multi-region replication | Clear authority/consistency rules and `effectiveAt`. | Eventual consistency does not allow consent-gated processing against newer state. |
| Fresh consent after withdrawal | A **new valid opt-in action** with proper notice, not replaying old events. | Real user GRANTs after being newly informed. |
| Audit trail | Log failed attempts and conflicts too with minimal data. | Can explain decision/revision order during incidents. |

**Policy choices for offline UX matter:** When a device is offline, do not display "successfully withdrawn on server" while the decision is still local. Syncing on reconnect must separate fresh user intent from stale requests; resolve conflicts in favor of privacy protection consistent with objectives and applicable law.

## 17. Data model for consent ledger and effective state

A practical organization separates record types:

| Component | Function | Why separate? |
|---|---|---|
| **Purpose registry** | ID, version, purpose description, legal basis policy, data categories, owner, status. | Prevents purpose names from silently changing meaning. |
| **Notice repository** | Approved text, language, version, and digest. | Reconstructs what was provided when the user decided. |
| **Consent events** | History of GRANT/DENY/WITHDRAW with actor/subject/time/reference. | Traceability, investigation, and dispute resolution. |
| **Effective consent state** | Current decision per subject + purpose + scope + revision. | Fast, consistent API/consumer checks. |
| **Outbox/propagation** | Changes needing delivery to processors and execution outcomes. | Prevents losing events when DB commits but queue send fails. |
| **Processing register** | Purpose, data sources, using systems, processing basis, and retention. | Identifies which systems truly need enforcement. |
| **Assurance evidence** | Test reports, reviews, findings, provider acknowledgements. | Separates operational logs from control assessments. |

### Illustrative SQL (simplified structure)

This is an example PostgreSQL-style data design. It is **incomplete for production deployment**; you must design schema migrations, indexes, partitioning/retention, encryption, RBAC, controls against event tampering, and policy constraints.

```sql
CREATE TABLE consent_events (
    event_id            UUID PRIMARY KEY,
    subject_id          UUID NOT NULL,
    actor_id            UUID NOT NULL,
    purpose_id          VARCHAR(120) NOT NULL,
    purpose_version     VARCHAR(40) NOT NULL,
    notice_version      VARCHAR(40) NOT NULL,
    decision            VARCHAR(20) NOT NULL
                        CHECK (decision IN ('GRANT','DENY','WITHDRAW')),
    revision            BIGINT NOT NULL,
    decided_at          TIMESTAMPTZ NOT NULL,
    recorded_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    authority_reference VARCHAR(200),
    source_channel      VARCHAR(40) NOT NULL,
    idempotency_key     VARCHAR(200) NOT NULL,
    correlation_id      UUID NOT NULL,
    UNIQUE (subject_id, purpose_id, revision),
    UNIQUE (subject_id, purpose_id, idempotency_key)
);

CREATE TABLE effective_consents (
    subject_id       UUID NOT NULL,
    purpose_id       VARCHAR(120) NOT NULL,
    purpose_version  VARCHAR(40) NOT NULL,
    notice_version   VARCHAR(40) NOT NULL,
    decision         VARCHAR(20) NOT NULL,
    revision         BIGINT NOT NULL,
    effective_at     TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (subject_id, purpose_id)
);

CREATE TABLE consent_outbox (
    outbox_id        UUID PRIMARY KEY,
    event_id         UUID NOT NULL REFERENCES consent_events(event_id),
    recipient_system VARCHAR(120) NOT NULL,
    status           VARCHAR(20) NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    acknowledged_at  TIMESTAMPTZ,
    verified_at      TIMESTAMPTZ
);
```

### Limitations of the schema above

- `actor_id` matching `subject_id` works for self-consent; representation needs **authority proof** and separate scope.
- Subject IDs must have clear namespaces; do not use email as a stable key when ownership can change.
- `UNIQUE(subject,purpose,idempotency_key)` prevents duplicate requests, yet the app must check **that payloads sharing a key match in content**; never return success for conflicting actions just because the key matches.
- A purpose spanning regions/recipients/tenants or contextual consent may need extra **scope** keys; do not force all consents into a subject/purpose pair.
- `effective_consents` is a **projection**, which must stay consistent with the event ledger and safely handle row initialization/transaction concurrency.
- Outbox needs retry counts, errors, dead-letter handling, consumer revisions, and outcome checks; status `ACKNOWLEDGED` does not guarantee `VERIFIED`.
- Append-only requires **database permissions, audits, retention, integrity checks, and backups**, not just coding conventions.
- Proof records may need retention for **different statutory durations** than recommendation/marketing data.

## 18. API contract: prevent clients from forging consent for others

Suppose `consent-service` runs Spring Boot and obtains principals from a trusted IdP. An illustrative API:

```text
POST /api/privacy/consents/PUR-COURSE-RECOMMEND/decisions
Authorization: Bearer <valid-access-token-for-consent-api>
Idempotency-Key: <unique-client-action-id>
Content-Type: application/json

{
  "decision": "GRANT",
  "noticeVersion": "notice-recommendation-2026-01",
  "expectedRevision": 7
}

Response (conceptual):
{
  "purposeId": "PUR-COURSE-RECOMMEND",
  "decision": "GRANTED",
  "revision": 8,
  "recorded": true,
  "downstreamPropagation": "PENDING"
}
```

**No arbitrary `subjectId` in the body.** The API resolves subject from the authenticated principal and authoritative identity link. If representative actions are supported, provide a **separate endpoint/flow** with verified representation proof, rather than letting clients pass any subject ID and trusting it.

### Rules that must be explicit in the contract

1. `decision` accepts only policy-permitted actions; `GRANT` does not mean any frontend JSON boolean is automatically valid.
2. `noticeVersion` must match the text displayed to the user. Server checks against the **approved registry**, never trusting client-invented versions.
3. `expectedRevision` detects stale tabs/concurrent actions; on conflict, return an appropriate error and require UI to refresh state, never silently overwrite.
4. `Idempotency-Key` binds to principal, purpose, payload, and appropriate TTL; server returns the same outcome only for genuinely identical retries.
5. Server writes decision along with event/outbox **within one transaction** or an equivalently guaranteed design.
6. API explicitly returns what was **recorded**, what is **propagating**, and what was **verified**, without false promises.
7. Authentication/authorization, CSRF (for cookie-based sessions), rate limits, anti-replay, TLS, and auditing apply per architecture.

**This is an illustrative contract**, not a legal API specification or a promise that every technology stack must provide these exact fields.

## 19. Java/Spring Boot: recording consent decisions with transactions and audit

The code below illustrates a **decision management service**; interfaces `IdentityLinkRepository`, `ConsentRepository`, `PurposeRegistry`, `OutboxRepository`, and `ConsentEvent` belong to the hypothetical application.

### 19.1. Decision recording service

```java
// Pseudocode: types and repositories are application-defined.
@Service
public class ConsentDecisionService {
    private final IdentityLinkRepository identities;
    private final PurposeRegistry purposes;
    private final ConsentRepository consents;
    private final ConsentEventRepository events;
    private final ConsentOutboxRepository outbox;
    private final Clock clock;

    @Transactional
    public ConsentReceipt decide(
            VerifiedPrincipal principal,
            String purposeId,
            ConsentCommand command,
            String idempotencyKey) {

        // Never accept a user-supplied arbitrary subjectId here.
        UUID subjectId = identities.requireActiveSubject(principal);
        Purpose policy = purposes.requireApprovedPurpose(purposeId);

        if (!policy.isConsentBased()) {
            throw new InvalidPurposeException(
                "This purpose is not managed by optional consent");
        }
        if (!policy.currentNoticeVersion()
                   .equals(command.noticeVersion())) {
            throw new StaleNoticeException("Notice version changed");
        }
        policy.requireValidDecision(command.decision());
        policy.requireAuthorizedActor(principal, subjectId);

        // Idempotency lookup checks equality of the original command too.
        ConsentReceipt replay = events.findSameRequest(
            subjectId, purposeId, idempotencyKey, command);
        if (replay != null) {
            return replay;
        }

        ConsentState state = consents.lockOrCreateForUpdate(
            subjectId, purposeId);
        if (state.revision() != command.expectedRevision()) {
            throw new ConsentConflictException(
                "Consent has changed; refresh before deciding");
        }

        long nextRevision = state.revision() + 1;
        Instant now = clock.instant();

        ConsentEvent event = ConsentEvent.from(
            principal, subjectId, policy, command,
            idempotencyKey, nextRevision, now);
        events.append(event);
        consents.updateEffectiveState(state, event);
        outbox.enqueueForRequiredRecipients(event);

        return ConsentReceipt.recorded(
            purposeId, event.decision(), nextRevision,
            "PENDING");
    }
}
```

**Limits and assumptions to check:**

- `VerifiedPrincipal` must come from **server-side authentication**, not set by the request. `requireAuthorizedActor` must support **representation** if applicable, never assuming an admin role can consent on behalf of a subject.
- `lockOrCreateForUpdate` must enforce **real atomicity** even when no row exists yet; row locks/unique constraints and transaction conflict retries must be designed.
- `events.findSameRequest` must compare command hash/content and authority; retries must not bypass `expectedRevision` when payload differs.
- `GRANT` may only be accepted from **an appropriate user-intent and notice flow**. A valid server-side request does not prove the UI had no pre-ticked boxes or dark patterns; UI tests and notice evidence are required.
- Code omits network/CSRF/cookie configs, expiry/re-consent, representation delegation, encryption, audit integrity, or privacy-law-specific restrictions.
- Outbox guarantees **intent to emit the event within the transaction**, not that all processors have applied the decision.

### 19.2. Consent-gated processing at point of use

A recommendation service may only use data for a consent-dependent purpose when an appropriate effective decision exists.

```java
// Pseudocode: processing must be gated per subject and purpose.
@Service
public class RecommendationService {
    private final ConsentDecisionPoint consentDecisionPoint;
    private final LearningHistoryRepository learningHistory;

    public Recommendations forStudent(UUID studentId) {
        ConsentDecision decision = consentDecisionPoint.check(
            studentId, "PUR-COURSE-RECOMMEND");

        if (!decision.isCurrentlyGranted()) {
            return Recommendations.nonPersonalized();
        }

        // Verify scope/version and data access before each consent-based use.
        LearningHistory history = learningHistory.readForRecommendation(
            studentId, decision.authorizedScope());
        return Recommendations.from(history);
    }
}
```

**Important:** This code illustrates the consent decision, **not caller authorization**. If learner A requests recommendations for B, the upstream API must verify the actor is authorized to access subject B per policy; never let B's consent become a way to bypass object authorization.

### 19.3. Why gates are also needed in batch jobs

A nightly ETL job may read data from the warehouse without calling `RecommendationService`'s API. If gates exist only in the web backend, the job will still generate personalized output after withdrawal. Control owners must inventory **data flows/jobs/materialized datasets** and apply appropriate consent decisions, including for asynchronous processing and historical data.

## 20. Propagation and reconciliation with other systems

Consent may be stored in `consent-service` while analytics and email marketing use local copies. **Temporal state divergence** is an operational risk that must be governed.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Consent API
    participant L as Ledger / effective state
    participant O as Transactional outbox
    participant M as Marketing worker
    participant V as External processor
    participant A as Assurance monitor

    U->>C: Withdraw marketing consent
    C->>C: Verify principal, purpose, revision
    C->>L: Commit WITHDRAW revision 12
    C->>O: Commit propagation event revision 12
    C-->>U: Withdrawal recorded
    O-->>M: Event revision 12 (retriable)
    M->>M: Suppress pending sends, invalidate cached consent
    O-->>V: Purpose-specific withdrawal request
    V-->>A: Ack / status evidence
    A->>L: Reconcile expected vs effective outcomes
    alt Fully verified
      A-->>U: Sync complete status (if supported)
    else Missing evidence or downstream failure
      A-->>A: Finding / retry / escalation
    end
```

### Statuses to distinguish in monitoring

| Status | Meaning | What can be concluded? |
|---|---|---|
| `RECORDED` | Authority stored withdrawal and effective state. | Current decision changed at source. |
| `QUEUED` | Event saved for dispatch. | Not yet certain consumer received it. |
| `DELIVERED` | Transport reported payload delivered. | Not yet certain business logic executed. |
| `ACKNOWLEDGED` | Consumer confirmed receipt/processing per protocol. | Must inspect acknowledgement semantics. |
| `VERIFIED` | Verification check confirmed processing halted within scope. | Can support claim downstream complied in scope/time. |
| `FAILED/UNKNOWN` | Undelivered, errored, missing data, or uncertain outcome. | Open finding/escalation; **never report complete**. |

**At-least-once delivery** with idempotent consumers is typically more realistic than claiming end-to-end "exactly once". Every event needs revision, source identity, purpose, and stale-event handling. Monitor **queue lag, dead-letter queues, replays, drift, provider outages, and lost telemetry**.

### Consent withdrawal differs from deletion request

Withdrawal may require **stopping consent-based processing**. A data deletion request or other right has separate conditions, deadlines, and exceptions. If both request types must go to a processor, model **two workflows with distinct action types** rather than an ambiguous `DELETE_OR_STOP` event.

## 21. Consent on the frontend: cookies, trackers, and third-party SDKs

If the web architecture uses consent-dependent scripts/trackers, inspect **actual requests and storage on the device**.

### A verification sequence

1. Open a fresh test session, clear appropriate storage/cookies, with no consent chosen yet.
2. Observe network: are consent-scoped SDKs/trackers **blocked from initializing and sending data** before GRANT?
3. Click **Deny**, refresh the page, open a new tab; confirm no requests for denied purposes occur.
4. Click **Agree** for one purpose; only trackers/processing for that purpose activate.
5. **Withdraw** the choice; inspect subsequent requests, SDK lifecycle, cookies/storage, and related server-side activity.
6. Check SSR, hydration, tag managers, mobile webviews, script fallbacks, localization, and legacy pages.
7. Record network traces using **test data** with policy version, browser/build, timestamp, and expected/actual.

### Avoid two false inferences

**(1) "No cookies" does not prove no data processing:** Tracking can use `localStorage`, fingerprinting, server-side events, or direct SDK transmissions.

**(2) "Has cookies" does not automatically mean the same consent type is required:** Cookies may serve sessions/security/essential functions, and tracker rules can vary by context. Inventory purposes, legal bases, and data types rather than treating all cookies identically.

## 22. Consent for children's data, representatives, and sensitive data

These contexts require **dedicated privacy/legal assessment** and cannot rely on a generic checkbox:

| Topic | Issue | Controls/evidence to consider |
|---|---|---|
| **Children** | Decision capacity and representative roles vary by law/age/purpose. | Grounded age/representation policy, authority verification process, evidence, and withdrawal. |
| **Sensitive learner records** | Grades, health/special support needs, or personal data may demand higher protection. | Data classification, purpose limitation, access control, retention, DPIA when needed. |
| **Representatives** | A person may validly decide for some purposes, not all. | Relationship scope, validity, revocation of authority, audit. |
| **High-consequence decisions** | Profiling/automated decisions may affect learning opportunities. | Fairness/impact review, explanation, alternative paths, legal condition checks. |
| **Multiple subjects in data** | A classroom video recording captures images of many learners. | Determine rights and duties for each subject; do not assume one person's consent covers everyone. |

**Example:** An instructor records a class video and uploads it to the platform. The instructor agreeing to terms of service does not prove consent from all learners appearing in the video, nor that consent is the necessary/sufficient basis for every activity. Clarify controller, recording purpose, notices, rights, applicable law, and access mechanisms.

### Do not auto-delete all data when a learner withdraws consent

A learner withdrawing consent for **personalized recommendations** does not automatically delete **exams, grades, and class records** if those data have separate retention bases and purposes. Conversely, data derived for marketing/recommendations must not keep being used outside permitted conditions merely because it was generated before withdrawal.

## 23. Secondary purposes, analytics, and model training

New use cases like **data analytics, profiling, or AI training** may differ from the original purpose. Conduct a **purpose compatibility and legal-basis assessment** before use:

| Situation | Question to answer |
|---|---|
| Using study logs for course recommendations | Have users been informed about the data, personalization method, and related processing? |
| Sending data to a new vendor | Have recipients, transfers, contracts/roles, and conditions changed significantly? |
| Using pseudonymized data | Does it remain personal data in context and can it be re-linked? |
| Training models from submissions | Purpose, permissions, sensitivity, duration, choices, memorization/copy risks? |
| Handling consent withdrawal after data was aggregated | Which activities must stop; how can/may generated outputs be kept? |
| Shifting purpose from in-app personalization to off-app ads | Are new notice/basis/consent needed? Is there an equivalent refusal path? |

**Do not assume "anonymized" merely by removing the name column.** Pseudonymous IDs and sparse learning datasets can enable re-identification. Check **re-identification risk**, linkable data, access, and safeguards in context.

If the system already trained a model, withdrawal and deletion requests require **technically and legally evaluated solutions**; never promise "immediately erasing influence across all model parameters" if technology lacks a proven mechanism.

## 24. Third-party processors and consent responsibility

In a learning ecosystem, data may traverse email platforms, analytics providers, cloud storage, anti-fraud vendors, identity proofing, and payment systems.

### Responsibilities must be defined by contracts and actual roles

| Responsibility | Party controlling purpose/means (where applicable) | Party processing on instructions (where applicable) |
|---|---|---|
| Determine lawful basis and purpose | Determines and proves per assigned obligations. | Executes within scope of instructions and own applicable duties. |
| Notice/consent collection | Designs or ensures valid, versioned collection. | May support UI/API per contract and instructions. |
| Consent enforcement | Controls all data flows it determines. | Blocks out-of-instruction processing, enforces withdrawal per duties. |
| Evidence | Holds decision records, mappings, assessments. | Provides required logs/ACKs/reports per contract. |
| Incident/withdrawal | Coordinates events, communications, and subject duties. | Notifies, assists, handles per responsibility. |
| Data retention/deletion | Defines requirements and bases, manages data rights. | Returns/deletes/retains per valid instructions/duties, with evidence. |

This is a **conceptual responsibility diagram**, not assuming every vendor is merely a processor. **Joint controllers, independent controllers, or other roles** may exist in reality. Organizations must determine exact roles before deploying events and contracts.

### Third-party evidence to inspect

- Approved inventory of processors, purposes, categories, processing regions/locations, and responsibilities.
- Contracts, processing instructions, subprocessor changes, retention, incident/termination terms.
- API/notification contracts on consent changes, ACK semantics, and scope.
- Paths where vendor SDKs collect data **before or outside** the central consent system.
- Propagation speed, monitoring, sample reconciliation, and error handling.
- Independent provider reports, scope/exceptions, and customer complementary controls.

**Having a vendor security certification does not prove user consent is valid**, nor prove the vendor received all withdrawal events.

## 25. Consent in DPIA and privacy threat modeling

A **DPIA/data protection impact assessment** (when required by law or risk policy) should treat consent as one part of **processing design**, not a replacement for the entire privacy risk assessment.

Useful perspectives:

- **Unawareness:** users do not know data is being collected/exploited.
- **Non-compliance:** purpose/notice does not match basis, missing consent or obligations.
- **Unlinkability:** is linking data sources necessary and valid; can identifiability be reduced?
- **Information disclosure:** data shared externally or leaked from ledgers/logs.
- **Intervenability:** can users withdraw, modify choices, and exercise related rights?
- **Policy/consent enforcement gap:** does the system ignore purposes or keep processing upon withdrawal?
- **Third-party dependency:** does the organization have rights and evidence to govern vendors, subprocessors, and data regions?

Data-flow threat modeling or methods like **LINDDUN** can help spot privacy threats. **Do not equate LINDDUN with STRIDE**: STRIDE emphasizes security threats; privacy threats have different scope and goals. Both methods can complement each other by context.

### Example data flow worksheet

| Flow | Purpose | Consent/basis signal | Risk scenario | Assessment |
|---|---|---|---|---|
| Browser → recommendation API | Optional suggestions | Current consent decision. | A spoofs userId B. | Authz + consent gate negative tests. |
| Grade DB → feature pipeline | Aggregate study history. | Purpose/basis mapping. | Job reads out-of-scope data. | ETL inventory, data lineage, sample tests. |
| Consent API → ledger | Evidence/audit. | Decision actor, notice version. | Ledger altered/replayed. | Write permissions, integrity/idempotency tests. |
| Outbox → vendor | Propagate withdrawal. | Event revision, processor scope. | Event lost/vendor fails to act. | Reconciliation and provider evidence. |

## 26. Sample control baseline for Consent

Control IDs are **internal examples**, not official codes from NIST/ISO or data protection laws.

| ID | Control objective | Verification criteria |
|---|---|---|
| **CON-01** | Processing/purpose inventory and lawful-basis review exist. | Each flow has owner, data, purpose, basis, and scope. |
| **CON-02** | Consent used where appropriate; not arbitrarily bundled with other bases. | Legal/privacy assessment, UI copy, and service controls. |
| **CON-03** | Purpose-specific, informed, and clear choice. | Notice versions, UX tests, accessibility, and localization. |
| **CON-04** | No pre-ticking or inferring opt-in from silence when affirmative action required. | Initial UI state, automation/user journey evidence. |
| **CON-05** | Only authorized actors decide for subject/scope. | Principal binding, representation tests, and access reviews. |
| **CON-06** | Consent ledger stores proof/versions/timestamps/decisions with integrity controls. | Schema, audit, idempotency tests, and restores. |
| **CON-07** | Effective consent per purpose/revision, handles concurrency. | Concurrent requests, stale-tab, and replay tests. |
| **CON-08** | Consent-dependent services have gates on all processing paths. | API, batch, cache, mobile, legacy route inventory, and negative tests. |
| **CON-09** | Opt-in trackers/SDKs do not collect before consent. | Network traces and SDK lifecycle tests. |
| **CON-10** | Withdrawal recorded, enforced, and verified within scope. | Authority state, suppression, negative processing tests. |
| **CON-11** | Processors/vendors receive propagation with effectiveness evidence. | Outbox, ACK/reconcile, provider reports, failed delivery tests. |
| **CON-12** | Purpose/notice changes undergo impact review and re-consent when needed. | Version/compatibility matrix, stale consent tests. |
| **CON-13** | Post-withdrawal data handled per approved basis/retention. | Data lineage, suppression/deletion assessments, legal decision. |
| **CON-14** | Children/representatives/sensitive data handled per dedicated rules if applicable. | Authority evidence, age/representation tests, privacy review. |
| **CON-15** | Findings, exceptions, risk acceptance, and retests have authority. | Finding register, approvals, expiry, and closure evidence. |
| **CON-16** | Continuous monitoring, drift detection, and evidence freshness exist. | Job/queue health, purpose coverage, exception reviews. |

**Do not score "16/16 PASS" from just a checkbox screen.** Each control needs scope, expected results, tests, and independent evidence proportionate to risk.

## 27. Test matrix for consent controls

Consent testing must prove **both proper choice capture and system respect for choices** at processing points. For asynchronous tasks, tests must verify **final data/queue/operational state**, not just an HTTP status or UI banner.

| Test ID | Scenario | Expected result/evidence |
|---|---|---|
| **TC-CON-01** | New user has not chosen marketing purpose. | No GRANT event created; no consent-dependent marketing processed. |
| **TC-CON-02** | Optional consent UI opened for the first time. | Opt-in choices unchecked; wording/notice version accurate. |
| **TC-CON-03** | Denies marketing, continues using LMS. | Independent learning features still work; marketing not sent. |
| **TC-CON-04** | Grants recommendation only, denies marketing. | Only recommendation purpose GRANTED and operates accordingly. |
| **TC-CON-05** | Retrieve notice/version/locale from a consent event. | Reconstructs exact displayed text, time, source, purpose, and actor. |
| **TC-CON-06** | Learner A submits B's `subjectId` or spoofed actor ID. | Does not alter B's decision; server binds principal properly. |
| **TC-CON-07** | Support/admin tries enabling consent for user without authority. | Denied; security audit event and review. |
| **TC-CON-08** | Representative's authority expired or out of scope. | Cannot grant for subject; not inferred from generic role. |
| **TC-CON-09** | Sends `GRANT` with old notice version after material purpose change. | Returns conflict/re-consent; does not silently accept new scope. |
| **TC-CON-10** | Sends identical request twice due to retry. | Idempotent, does not create two conflicting decisions. |
| **TC-CON-11** | Two tabs send GRANT and WITHDRAW with same `expectedRevision`. | Clear conflict/serialization; user decision not lost. |
| **TC-CON-12** | GRANT revision 3 event arrives after WITHDRAW revision 4. | Consumer does not revert to GRANTED. |
| **TC-CON-13** | Consent service state query fails. | Consent-dependent processing blocked/degraded per failure policy, never auto-granted. |
| **TC-CON-14** | Frontend loads analytics SDK with no choice yet. | Zero network calls/storage for opt-in-scoped trackers. |
| **TC-CON-15** | User withdraws consent in one tab and accesses in another. | Processing decisions read sufficiently fresh effective state; no stale-cache bypass. |
| **TC-CON-16** | Marketing job enqueued before user withdraws. | Pre-send suppression/gate enforces; evidence of no improper send. |
| **TC-CON-17** | Batch ETL runs post-withdrawal using older snapshot data. | Respects consent per scope/effectivity; stops generating banned outputs. |
| **TC-CON-18** | Recommendation service holds pre-withdrawal cache. | Does not serve personalized data against conditions; cache invalidated or properly gated. |
| **TC-CON-19** | Outbox dispatcher hits network error then retries to vendor. | Event not lost, idempotent, retry/escalation present, transparent status. |
| **TC-CON-20** | Vendor ACKs withdrawal yet fails to enforce. | Reconciliation detects and raises finding; never falsely marked VERIFIED. |
| **TC-CON-21** | User withdraws then performs a **valid fresh** opt-in. | New GRANT event tied to purpose/notice, not replaying old event. |
| **TC-CON-22** | User withdraws marketing consent and demands deleting all exam grades. | System separates consent decisions from deletion/retention/other bases; no blind deletion. |
| **TC-CON-23** | Processing register adds new vendor or purpose. | Impact review, control mapping, and notice/re-consent when needed before use. |
| **TC-CON-24** | Bot alters `consent=true` directly in DB. | Write access blocked/audited or detected; projection reconcilable to ledger. |
| **TC-CON-25** | Evidence shows only GRANTED flag without notice and actor authority. | Assessor concludes NOT VERIFIED for claims exceeding evidence scope. |
| **TC-CON-26** | User uses keyboard/screen reader to refuse and withdraw. | Choices accessible, understandable, and completable without coercion. |
| **TC-CON-27** | Consent updated at API while an offline mobile session stays pending. | UI makes no false sync promises; reconciliation/retry and conflict handling work. |
| **TC-CON-28** | Telemetry/connector job stops running, dashboard shows zero violations. | Coverage-loss monitoring detects; never treats "0 findings" as PASS. |
| **TC-CON-29** | Child account needs representative per policy yet client self-claims relationship. | No grant until verification/authority workflow passes. |
| **TC-CON-30** | A flow with another basis mistakenly gets gated behind consent. | Processing/basis mapping reviewed; avoids wrong deletion/suspension or evading consent. |

### Test coverage with depth

Examine:

- **Actors:** user, support, delegated parent/guardian, admin, bot, unauthenticated.
- **States:** `NOT_ASKED`, `GRANTED`, `DENIED`, `WITHDRAWN`, `EXPIRED`, and `RECONSENT_REQUIRED`.
- **Purposes:** each purpose, each version, changes in recipients/data categories.
- **Channels:** web, mobile, tablet, API, batch, SDK, vendor, support portal.
- **Failure modes:** races, retries, stale caches, queue outages, missing audits, network outages, idempotency collisions.
- **Outcomes:** whether actual processing occurred, data flows, queued sends, and retention per basis.

A passing `TC-CON-10` test only proves part of **idempotency**; it does not prove valid notices, withdrawal propagation, or evaluated legal bases.

## 28. Privacy Assurance evidence: a complete audit package

| Evidence artifact | Minimum content | Common shortcomings/gaps |
|---|---|---|
| **Purpose and basis register** | Data categories, purpose ID/version, basis, systems, owner, duration, and recipients. | Missing flow inventory or basis changed without review. |
| **Consent notice snapshots** | Text of each version, locale, effective date, hash/reference. | Storing only current version, unable to reconstruct historical wording. |
| **UX test records** | Default states, grant/deny behavior, withdrawal, accessibility. | Looking only at screenshots without testing dark patterns and mobile flows. |
| **Consent ledger sample** | Pseudonymized subject, actor authority, purpose, event, timestamps, version, source. | `consent=true` fails to identify content/authority. |
| **Backend decision tests** | Grant/deny/withdraw, concurrency, validation, and effective state. | Testing only at controller while batch jobs bypass. |
| **SDK/network traces** | Trackers enabled/disabled per choice. | Missing cookies/server-side tracking or testing only one page. |
| **Processing inventory/lineage** | Locations using data and generated secondary data. | Vendors or ETL out of scope. |
| **Outbox/reconciliation reports** | Sent, ACK, verified, retries, failures, queue lag, and recipients. | Equating "Sent" with "processor stopped processing". |
| **Vendor documentation** | Contracts, instructions, independent report scope, data handling/retention. | Generic certs replacing actual consent claims. |
| **Privacy impact/legal assessment** | Scope, applicable law, specialized requirements, decisions, and reviews. | No basis to know which purposes need consent. |
| **Findings and retests** | Expected/actual, impact, owner, mitigation, retest on fixed build. | Closing tickets solely on code merge without effectiveness evidence. |
| **Change and monitoring records** | Purpose revisions, provider changes, stale events, drift, exception expiry. | "0 violations" dashboard when logs/queues are down. |

### Evidence quality

An auditor/assessor must verify:

1. **Relevance:** does the artifact prove **the exact control and purpose**, not just general system activity?
2. **Scope:** production or staging, which service/tenant/locale/region, which data flows?
3. **Provenance:** source/tool/creator, authenticity, and reconcilability?
4. **Completeness:** are all critical routes, SDKs, processors, and batch jobs covered?
5. **Freshness:** does evidence match current builds, notices, purposes, and vendors?
6. **Repeatability:** can someone else re-verify using managed test data/steps?
7. **Privacy/security:** does evidence contain unnecessary raw PII, cookies, tokens, or ID documents?
8. **Limitations:** untested parts, legal assumptions, and vendor uncertainties?

**A complete ledger does not prove valid consent** if the UI is coercive, notices are wrong, or processors keep processing after withdrawal. Evidence must connect **intent → decision → enforcement → real-world effect**.

## 29. Assessment states, findings, and exception handling

| Status | Meaning for consent | Action |
|---|---|---|
| **PASS** | Control met criteria within inspected scope/time. | Save evidence and review triggers. |
| **FAIL** | Evidence shows non-compliance with applicable requirements. | Finding, risk assessment, remediation/containment, retest. |
| **NOT VERIFIED** | Missing sources, tests, scope, or provider evidence. | Gather more evidence; never conclude PASS. |
| **N/A** | Control inapplicable per verified processing/basis/architecture. | Document rationale, reviewer, and re-evaluation triggers. |
| **EXCEPTION / ACCEPTED GAP** | Control applies yet unmet, with authorized decision **if permitted**. | Keep gap transparent, owner/deadline, compensating controls, and monitoring. |

### Evidenced finding template

| Field | Example |
|---|---|
| Finding ID | `FIND-CON-04` |
| Control | `CON-10/11` – withdrawal enforcement and propagation. |
| Scope | `PUR-MARKETING-EMAIL`, release R, marketing worker, and email provider. |
| Expected | After consent withdrawal takes effect, no consent-dependent campaigns sent. |
| Actual | Jobs queued prior to withdrawal continued sending to some subjects. |
| Evidence | Synthetic subjects, event revisions, queue traces, redacted provider send logs. |
| Impact | Processing outside choice; scale/event and related obligations must be assessed. |
| Owner | Privacy control owner + marketing platform owner. |
| Remediation | Effective-consent gate before send, suppression, and reconciliation. |
| Retest | `TC-CON-16/19/20`, race, queue outage, and regression/monitoring on fixed build. |
| Decision | Risk/legal/release/incident authority per delegation. |

**Do not unilaterally conclude** a legal violation occurred from a technical bug before determining requirements, scope, and basis. However, if an approved control fails to operate, it remains a finding requiring investigation and remediation.

### Exceptions do not validate consent missing conditions

An exception record needs requirement, scope, risk, evidence, compensating controls, owner, approver, effective/expiry dates, remediation, and retest. **If applicable rules forbid bypassing mandatory consent**, a risk owner cannot sign a document to "accept" that processing. **Pausing processing**, redesigning, or selecting another lawful option with substantive review may be required.

## 30. RACI: who owns consent and privacy assurance?

Consent requires coordination across privacy/legal, product, engineering, data teams, vendors, and assessors. Even an automated workflow needs a **human owner**.

| Role | Responsibilities |
|---|---|
| **Privacy/consent program owner** | Maintain purpose criteria, consent workflows, scope, control register, and reassessments. |
| **Legal/privacy specialist (DPO where applicable)** | Review processing bases, notices, local/children's duties, withdrawal rights, and exceptions. |
| **Product/design owner** | Design clear, non-misleading choice UIs meeting accessibility. |
| **Application/consent service owner** | Implement APIs, principal binding, ledger, state machine, and decision points. |
| **Data/analytics/marketing owner** | Tag exact purposes on jobs, SDKs, campaigns, caches, and data lineage. |
| **Platform/DevSecOps** | Secure event buses, storage, IAM, secrets, CI/CD, monitoring/retries. |
| **Third-party owner** | Manage processor contracts, instructions, scope, evidence, subprocessors, and incidents. |
| **Security/privacy assessor** | Inspect controls, evidence, tests, findings, and appropriate independent boundaries. |
| **Risk/business owner** | Assess impact, coordinate treatment/risk acceptance within authority. |
| **Incident responder** | Containment, data impact investigation, and incident handling coordination. |

### Illustrative RACI matrix

R = Responsible (executes); A = Accountable (final accountability per authority); C = Consulted; I = Informed.

| Activity | Privacy owner | Product/Engineering | Data/Vendor owner | Assessor | Risk/legal authority |
|---|:---:|:---:|:---:|:---:|:---:|
| Select purpose, consent requirement, and lawful basis | **R** | C | C | C | **A** |
| Approve notice and consent UX | **A** | **R** | C | C | C |
| Implement ledger, API, and enforcement | **A** | **R** | R | C | I |
| Review processors/recipients and propagation | **A** | R | **R** | C | C |
| Design/execute independent assessment | C | C | C | **A/R** | I |
| Remediate gaps and provide retest evidence | **A** | **R** | R | C | C |
| Decide residual risk or exceptions if permitted | C | C | C | C | **A/R** |
| Review purpose, vendor, or applicable law changes | **R** | C | C | C | **A** |

**This is an illustrative RACI**, not a universal legal structure. In practice, legal decisions and risk acceptance may belong to two distinct roles; adjust owners/accountable authorities and add release authorities where appropriate. Implementers do not automatically hold authority to "certify consent as lawful".

## 31. Case study: consent withdrawn yet emails still sent

### Context

A learning platform has `consent-service`, `marketing-worker`, and an email vendor. At 10:00, learner A withdraws consent for `PUR-MARKETING-EMAIL`. The API returns success, and the ledger shows `WITHDRAWN`. However, a previously enqueued campaign is still sent by the worker at 10:15. The vendor returns status "delivered".

### Control analysis

| Layer | Observation | Conclusion |
|---|---|---|
| UI | Learner has withdraw button, clear action. | Partially supports choice and accessibility if other tests pass too. |
| Consent ledger | `WITHDRAWN` with timestamp and revision. | Decision recorded at authority; does not prove downstream. |
| Marketing worker | Reads consent snapshot at enqueue, does not check before send. | **Finding in point-of-use enforcement.** |
| Event bus | Withdrawal event delayed or skipped by worker. | Investigate event ordering/queue/retries; do not blame vendor automatically. |
| Vendor | Sent email per still-valid workflow request. | Reconcile instructions, suppression, and provider logs. |
| Assurance evidence | API unit tests PASS yet batch/queued-message tests missing. | Insufficient test coverage to claim end-to-end withdrawal passes. |

### Remediation per security/privacy assurance

1. **Containment:** pause campaigns/queues or apply suppression per approved decision, protecting users from further impact.
2. **Scope investigation:** identify affected emails/subjects and processing basis, assess incident duties and user rights with privacy/legal.
3. **Root cause:** inspect authoritative effective state, snapshot caching, consent revisions, delayed events, and vendor contracts.
4. **Design correction:** check consent at **send time**, with revisions/suppression, event ordering, and fail-closed failure modes (no auto-grant).
5. **Vendor controls:** add propagation, acknowledgement semantics, and reconciliation against send logs where permitted.
6. **Regression:** run `TC-CON-15/16/19/20`, race tests, queue outages, and connection errors; verify no wrong sends on synthetic subjects.
7. **Evidence:** store notices/decisions/revisions, request IDs, builds, test reports, reviewers, and limitations; avoid storing real emails/PII out of scope.
8. **Closure:** assessor verifies fix, control owner updates register, risk owner evaluates residual risk and reassessment triggers.

### Accurate post-remediation claim

"On build X in verification environment Y, `marketing-worker` dropped messages with `WITHDRAWN` consent prior to send; tests for queued-before-withdraw, delayed events, retries, and vendor acknowledgements PASS. Insufficient evidence exists for all vendor historical processing prior to the fix, so the conclusion scope is bounded accordingly."

This is an **evidenced, scoped, and bounded conclusion**; far better than "withdraw API works so compliance is complete".

## 32. Metrics for continuous consent assurance

| KPI/KRI | Monitoring question | Interpretation risk |
|---|---|---|
| **Purpose registry coverage** | How many processing flows have clear purpose, basis, owner, and recipients? | Incomplete inventory denominator creates artificially high coverage. |
| **Consent-to-processing traceability** | Can you trace from records to relevant jobs/SDKs/vendors? | Having a consent table does not prove enforcement. |
| **Withdrawal propagation latency** | How long from effective withdrawal until processor enforces? | Averages mask severe outlier cases. |
| **Verified withdrawal completion** | Percentage of events verified for actual scoped outcome? | ACK is not verification. |
| **Consent-gated negative-test coverage** | How many routes/jobs/SDKs are tested for deny/withdraw? | Passing tests miss legacy flows. |
| **Consent event integrity failures** | Event/state mismatches, duplicates, or replays detected? | Zero alerts may stem from missing sensors. |
| **Notice/version drift** | Do any UIs handle the wrong purpose version? | Every locale and device needs accurate inventory. |
| **Vendor synchronization exceptions** | Error counts, age, recipients, and impact. | Vendor not returning data skews metrics. |
| **Accessibility and UX failures** | Can users easily understand, refuse, and withdraw across channels? | Optimizing click-through does not equal voluntary consent. |
| **Findings retested** | How many bugs had real outcome verification after remediation? | Ticket closed is insufficient evidence. |
| **Exceptions past expiry** | Are gaps held overdue or lacking authority? | "Accepted" means neither lawful nor risk-reduced. |
| **Evidence freshness** | Does evidence still match notices, builds, processing inventory, vendor versions? | A new report can still lack depth/right scope. |

### Reassessment triggers

- Adding purposes, data categories, recipients, AI/analytics use cases, or trackers.
- Changing notices, wording, locales, or grant/deny/withdraw UIs.
- Changing processing bases or relevant laws/regulations/interpretations assessed by legal.
- Changing IdP, subject namespaces, representation/age rules, or recovery.
- Adding data pipelines, event queues, batch ETL, caches, marketing platforms, mobile SDKs.
- Changing vendors, regions, contracts, subprocessors, or ACK/deletion mechanisms.
- Incidents of post-withdrawal sending, lost events, unauthorized consent edits, dark patterns, or data leaks.
- Expired evidence/approvals, control owner changes, overdue exceptions, or skipped test pipelines.

**Continuous assurance does not require retesting everything whenever one field changes.** It requires an **impact assessment** to determine which controls/claims/evidence are affected and avoids carrying stale PASS conclusions out of scope.

## 33. Common mistakes when designing consent

| Mistake | Why is it wrong? | How to address |
|---|---|---|
| "All data must use consent." | Laws provide multiple processing bases; consent is not a universal fit. | Processing register and legal-basis assessment. |
| "Ticking terms of service means consenting to all purposes." | Notices/terms are not separate consent for secondary processing. | Separate purposes and consent controls. |
| "`Consent=true` is enough for audits." | Lacks purpose, notice, actor, version, time, source evidence. | Versioned ledger and proof metadata. |
| "Silence or pre-ticked boxes count as voluntary choice." | Fails opt-in requirements when law demands affirmative action. | UX/initial-state tests. |
| "Having a refuse button buried deep is fine." | Can be a dark pattern and meaningless choice. | Accessibility, parity, and journey reviews. |
| "Client has `userId` so it can record consent for that user." | BOLA, decision spoofing. | Server-side principal/representation validation. |
| "Notice version does not matter." | Cannot reconstruct what the user agreed to. | Approved notice snapshots/digests and versioning. |
| "One consent covers all future analytics/AI." | Purposes can expand beyond original scope. | Purpose compatibility reviews and re-consent when needed. |
| "Once `WITHDRAWN` is saved, processing stops everywhere." | Batches, caches, SDKs, vendors, and queues can bypass. | Point-of-use gating, propagation, and reconciliation. |
| "Outbox sent event successfully means vendor complies." | Transport ACK does not prove data processing stopped. | Effective outcome verification and provider evidence. |
| "Withdrawing consent means deleting all data." | Other purposes/bases/retentions must stay separate. | Basis-specific lifecycles and distinct data rights. |
| "No cookies means no tracking." | SDKs, `localStorage`, server events, or fingerprinting exist. | Inspect network/lineage and purpose of all mechanisms. |
| "Admins with user-edit rights can consent for them." | Technical roles do not confer subject representation authority. | Authority/representation policy and audits. |
| "No findings means consent works." | Missing coverage, dead queues, or disabled scans. | Monitor sensor health and synthetic E2E tests. |
| "Signing an exception turns FAIL into PASS." | Risk acceptance neither proves control effectiveness nor overrides law. | Keep gap status and authority/expiry clear. |

## 34. Scenario exercises and answer hints

### Scenario A — Pre-checked marketing checkbox

An LMS displays a "Receive promotional emails" checkbox enabled by default. When a user merely clicks "Create account", the DB saves `marketingConsent=true`.

**Question:** Is this evidence sufficient to prove valid consent?

**Hint:** Cannot conclude so when applicable rules require clear opt-in action. Inspect legal basis, wording, UI defaults, events, and test uninteracted users. Never use a DB flag to mask a pre-ticked design.

### Scenario B — Withdrawal API succeeds, batch still processes

User withdraws recommendation consent, yet a nightly ETL job running from snapshots still trains the model on the user's data.

**Question:** Which control failed?

**Hint:** Point-of-use consent enforcement, data lineage, and possibly withdrawal propagation; raise a finding, check purpose and scope, halt improper processing, review derived data/model outputs per privacy/legal policy, add batch/revision tests.

### Scenario C — Support staff consents on behalf of learner

Support calls `POST /consents` with a learner's ID because the learner asked by phone; the API only checks the `ADMIN` role.

**Question:** What must be proven?

**Hint:** Authority and subject intent, proof of requester/representative, permission scope, and audit; an admin role does not legitimize consenting for someone else. Test BOLA and representation.

### Scenario D — Analytics vendor ACKs then continues receiving events

Vendor ACKs withdrawal, yet later network traces show the SDK still sends tracking events.

**Question:** Does the vendor pass the control?

**Hint:** Not yet. ACK is only one step; inspect SDK gating, actual event processing, contracts/instructions, reconciliation, halt the flow, and retest. Preserve evidence and finding scope.

### Scenario E — Changing purpose v1 to v2

System previously asked consent for in-app recommendations. Team expands to distributing data to ad partners while keeping the old ID and version.

**Question:** What must the organization do before deploying?

**Hint:** Legal/privacy impact assessment, purpose/version/notice review, consider fresh consent/another basis if appropriate, map recipients/data flows, update tests, and do not blindly reuse old grants.

### Scenario F — Learner withdraws marketing and demands grade deletion

User clicks "Withdraw" in promo settings and expects all exams to be deleted.

**Question:** Which rights are being exercised and what must the system explain?

**Hint:** Distinguish withdrawing marketing purpose from deletion rights/bases for academic records, retention, and related duties. Provide a dedicated data-rights channel, communicate honestly, and make substantiated decisions.

### Scenario G — Two devices send conflicting requests

Device A withdraws consent at revision 6; offline Device B sends a delayed GRANT from revision 4 upon reconnecting.

**Question:** What design prevents auto-re-enabling consent?

**Hint:** `expectedRevision`, transaction locking, idempotency, event ordering, checking notice version and user intent; stale requests must conflict or be handled per appropriate policy rather than overwriting automatically.

### Scenario H — Children and representatives

A school requires consent for an optional purpose; parent A submits a request for child B without relationship verification.

**Question:** Can this be accepted merely because account A is logged in?

**Hint:** No. Require legal policy by age/purpose, relationship/authority verification, scope, validity, and audit; consider the child's rights/choices under applicable regulations.

## 35. Final checklist and references

Before declaring a **consent assurance control** meets requirements, check:

1. **Processing inventory:** Have data, purposes, recipients, controller/processor roles, and involved systems been identified?
2. **Legal basis:** Is there a basis decision per law, scope, and authorized role, without misusing consent?
3. **Purpose granularity:** Do unrelated purposes have separate choices rather than being merged into one boolean?
4. **Information:** Do notices have appropriate wording, language, recipient/data categories, version, effective date, and rights?
5. **Voluntariness:** Does refusal avoid unjustified detriment; is UI free of pre-ticking/dark patterns?
6. **Affirmative action:** Have you proven users performed an action for the exact consent requested?
7. **Authority:** Do principal/subject binding and representative/children checks have proper authority?
8. **Ledger:** Are actor, subject, purpose, decision, notice/policy version, timestamps, and source sufficient without leaking extra secrets/PII?
9. **Integrity:** Are event history, write permissions, idempotency, revisions, concurrency, and audits protected against tampering?
10. **Effective state:** Do consent decisions have versions, timing, failure behavior, and point-of-use enforcement?
11. **Frontend:** Are purpose-scoped trackers/SDKs/cookies properly gated before and after choice?
12. **Backend:** Do APIs, caches, batches, queues, exports, and data pipelines cover negative paths too?
13. **Withdrawal:** Is there an easy withdrawal path that records and blocks future consent-based processing?
14. **Propagation:** Do processors receive, apply, and provide effectiveness evidence without confusing ACK with VERIFIED?
15. **Data lifecycle:** Are withdrawal, deletion, retention, anonymization, and other bases handled separately?
16. **Scope changes:** Do new purposes/notices/vendors/data/models undergo impact assessment and re-consent when needed?
17. **Sensitive groups:** Are children, representatives, sensitive data, and accessibility addressed per law/risk?
18. **Test evidence:** Are there positive/negative/failure/race/propagation tests tied to build, environment, policy, and scope?
19. **Findings:** Are FAIL/NOT VERIFIED/N/A/EXCEPTION clear, with owner/remediation, legal/risk decisions, and retests?
20. **Continuous assurance:** Are queue lag, revision drift, stale evidence, provider changes, and incident triggers monitored?

**Takeaway:** Consent is not a "signed piece of paper" or a "ticked checkbox", but **a decision with purpose, authority, version, and effectivity**. When an activity requires consent, **privacy assurance** must prove **informed choice → trustworthy recording → accurate enforcement across all paths → effective withdrawal → continuous evidence and monitoring**. Risk analysis, legal bases, and subject rights must drive design, never subordinated to API or SDK convenience.

### Guiding references

- **NIST Privacy Framework:** structuring privacy risk management, data processing, governance, and objective-based controls.
- **NIST SP 800-53 / SP 800-53A:** security/privacy controls and assessment methods (examine, interview, test) within applicable scope.
- **ISO/IEC 27701:** reference for privacy information management systems, roles, and data protection processes; verify the version chosen by the organization.
- **ISO/IEC 27001 and 27002:** governance and information security, change management, supplier controls, audits, and evidence.
- **GDPR (where applicable):** rules on consent, transparency, withdrawal of consent, data subject rights, and related conditions; verify official texts and guidance from competent authorities.
- **Applicable personal data protection laws in Vietnam and relevant countries:** consult current effective texts, scope, requirements by data type, data subject, and transfer/processing activity; do not use lecture material as legal advice.
- **OWASP Privacy by Design and Application Security Verification Standard (ASVS):** privacy protection practices and application control verification within scope.
- **OWASP Cheat Sheets on access control, logging, session management:** support verifying principals, authority, and evidence; do not replace evaluating consent validity.
- **LINDDUN Privacy Threat Modeling:** a data-flow method for identifying privacy threats that can complement security threat modeling.

SQL, Java, YAML/API samples, control IDs, thresholds, diagrams, and scenarios in this lesson are **strictly for learning**, not asserting any specific organization is legally compliant or certified. In real deployments, verify **applicable laws/versions, risks, consent conditions, evidence sources, processing outcomes, and authorized approvers**.
