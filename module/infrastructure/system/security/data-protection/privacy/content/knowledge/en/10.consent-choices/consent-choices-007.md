# Parental or Representative Consent

A learning platform lets children create accounts, study lessons, and receive content recommendations. While building the feature, the product team asks: **"Do we need parental consent, who is allowed to consent, how should we verify them, and what does the system do if the parent changes their mind?"** This is more than adding a checkbox to a form. The answer involves children's privacy, representative capacity, processing bases, transparency, and how data is stored, used, shared, and deleted throughout operations.

This lesson belongs to the **Consent and Choices** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. It explains how to design and manage parental or representative consent when a personal data processing activity requires that mechanism. Safeguards must connect to **Privacy by Design**, purpose specification, minimal collection, appropriate notice, data subject rights, recipient governance, retention limits, deletion, and privacy impact assessments.

> **Important Legal Boundary:** Age thresholds, self-determination capacity, who holds authority to represent, when the child's and/or representative's consent is required, exceptions, and proof conditions **vary by applicable law, service type, and processing activity**. Never apply one universal age threshold or representation rule across all users or countries. This lesson teaches governance workflows; real products require cross-checking current regulations and obtaining proper legal review.

## 1. Learning Objectives

After studying this lesson, you can:

1. Distinguish the **child data subject**, **parents**, **guardians/legal representatives**, and **data-processing organizations**.
2. Explain why parental/representative consent is **not the default basis** for every activity involving children.
3. Evaluate conditions requiring consent, a child's self-determination capacity, representative authority, and potential conflicts of interest.
4. Design understandable notice and choice flows avoiding coercion, purpose bundling, or user confusion.
5. Select **risk-proportionate representative verification** while avoiding collecting unnecessary identity documents.
6. Record, version, change, and withdraw consent per purpose; enforce boundaries across APIs and processing systems.
7. Handle complex scenarios such as schools using services, changing representatives, children reaching self-determination age, and data shared with partners.

## 2. Understanding Roles Correctly

### 2.1. Children Remain Data Subjects

Data such as names, student IDs, progress, photos, voice recordings, access history, and assignment results can directly or indirectly identify a specific child. **The child is their own data subject** even when parents exercise certain rights or provide choices on their behalf within legally permitted bounds.

Children need explanations in plain language, protection against unexpected data uses, and—depending on age and applicable law—the right to participate in decisions or self-determine certain processing activities.

### 2.2. "Parent" and "Representative" Are Not Absolute Synonyms

In everyday language, "parent" may mean a mother, father, caregiver, or person dropping a child off at class. Legally, **who holds authority to represent or permit a specific processing activity** must be determined under relevant regulations and circumstances.

| Role | What Can They Do in Real Scenarios? | What Must Never Be Assumed |
| --- | --- | --- |
| Father / mother | May hold parental responsibility and representation rights under law. | Anyone claiming to be a parent always has sufficient authority in all cases. |
| Guardian / legal representative | May be granted authority within statutory scope or valid rulings. | Every guardian can permit any processing purpose and view all info. |
| Caregiver / pickup person | May be authorized for certain practical tasks. | Caring for or registering a child implicitly grants broad legal authority. |
| Teacher / school | May organize educational activities and process data per roles, bases, and obligations. | Teachers or schools can always consent on parents' behalf for marketing or commercial sharing. |
| Child / learner | May be informed, participate, or make choices themselves depending on conditions. | A child has zero rights merely because a representative is needed for one activity. |
| Platform / vendor | Designs, collects, stores, uses, and transfers data per actual roles. | Having an adult check a box permits using all data for every purpose. |

An account labeled `parent` in a database **is not sufficient proof of legal authority**. Conversely, avoid demanding excessive legal paperwork for low-risk activities when suitable, less intrusive verification exists.

### 2.3. More Than One Person's Data Is Involved

A child's profile may contain parents' names, guardian emails, emergency contacts, and comments about others. When verifying representative status, the system also generates **new personal data about adults**. Define a separate purpose and lifecycle for this verification data rather than treating it as exempt from privacy protection.

## 3. When Is Parental or Representative Consent Needed?

### 3.1. Start from the Activity and Applicable Law

Before picking a "Request parental consent" screen, clarify:

1. **Who is the service for?** Children, families, teachers, or general audiences that may include children?
2. **Which data is processed?** Just learning accounts, or also photos, audio, location, health data, granular behavior?
3. **What is the specific purpose?** Delivering courses, ensuring safety, personalization, marketing, publishing achievements, or model training?
4. **Which laws and roles apply?** Jurisdiction, service type, school relationships, who decides purposes, and who processes on instructions?
5. **Who has capacity and authority to choose?** Is the child's consent, representative's consent, both, or another appropriate processing basis required?
6. **Are there extra conditions or exceptions?** E.g., highly sensitive data, safety mandates, retention obligations, or contextually mandatory services?
7. **What must be demonstrated?** Proof of provided notices, choice scope, authority verification, and withdrawal handling?

**Never take an age threshold from one legal system and apply it automatically everywhere.** Even within one country, different activities and children's rights may carry different conditions.

### 3.2. Consent Is Not a "Blanket License"

If law requires or allows consent as a basis for a purpose, that consent must meet corresponding conditions. A choice permitting learning-account creation **does not automatically include** posting the child's photo publicly, sending personalized ads, transferring study history to partners, or using the child's responses to train models.

Conversely, in some situations another appropriate basis, mandatory obligation, or non-consent processing mechanism may apply. **Never fabricate a fake consent flow** for an activity where individuals lack genuine choice, and then label it a valid legal basis.

### 3.3. Consider the Child's Rights and Best Interests

Parental/representative authority cannot be viewed apart from the child's privacy, maturity, and best interests under applicable law. When conflicts of interest, representation disputes, or risks of harm arise, escalate through specialized review workflows instead of automatically exporting all data to the requester.

## 4. Separating Purposes and Choices

A learning platform may encompass very different activities:

| Activity | Purpose | Question to Assess |
| --- | --- | --- |
| Create classroom account | Enable learning and save progress. | Which basis fits, and who has authority to complete registration? |
| Schedule notifications | Provide information needed for learning. | How do service alerts differ from marketing? |
| Lesson recommendations | Personalize content. | Is behavioral profiling created, needing separate choice or transparency? |
| Using images inside class | Support specific teaching activities. | Who sees them, sharing scope, duration, and necessity? |
| Publishing photos/achievements | Promote program or recognize learners. | Were public-exposure purposes and viral risks assessed separately? |
| Partner marketing | Marketing beyond educational service. | Do truly appropriate sharing bases and conditions exist? |
| Security analytics | Detect anomalous access. | What are the basis, data level, and retention of protective processing? |

Avoid creating a checkbox like "Agree to all current and future uses of the child's data" and reusing it for new activities.

### 4.1. Purpose-Based Choice Model

Conceptual structure example—**not a confirmation that every purpose must rely on consent**:

~~~text
Purpose 1: Manage learning account
    → Determine basis and authority under applicable law.

Purpose 2: Send optional course promo newsletters
    → Separately assess basis, conditions, and choice capability.

Purpose 3: Post child's photo on public showcase page
    → Separately assess publication risk, authority, and conditions.

Purpose 4: Train AI on child's assignments
    → Separately assess necessity, data, vendors, and impacts.
~~~

A safe design approach is **activating optional purposes only after required conditions are met**, rather than enabling them by default and forcing users to hunt for an off switch.

## 5. Principles for Designing Meaningful Consent

### 5.1. Specific and Understandable

Choice content should clearly state **who processes data, which data categories, for what purpose, key recipients, retention periods/criteria, rights, and how to change choices** to the extent required by regulations. Use short sentences and relatable examples; provide age-appropriate explanations for both representatives and children when needed.

**Clearer content example:**

> We would like to post group activity photos showing your child on the program's public introduction page. This is not required for your child to participate in learning. You may choose not to allow this or change your choice through the provided channel.

This is illustrative text, not a complete legal notice template. An actual publishing decision must still evaluate photo scope, other children appearing, hosting platforms, usage duration, and takedown feasibility.

### 5.2. No Bundling or Coercion

The "Agree" button must not be styled prominently so refusal becomes nearly impossible to spot. Do not deceptively bundle essential learning functions with optional data uses. If a purpose is genuinely needed for the service, clearly explain its basis and conditions rather than pretending it is optional.

### 5.3. Changing Choices Must Be Practical

If consent is the basis and law allows withdrawal, provide an easily discoverable, verifiable, and reliable way to exercise it. Upon withdrawal, the system must know **which processing flows rely on that choice**, not merely recolor a UI checkbox.

### 5.4. Transparency for Children

Notices written for adults are not always sufficient for children. Where appropriate, provide plain-language explanations of **what is recorded, who can see it, whom the child can ask, and what choices exist**. Avoid technical jargon or lengthy notices unreadable by young learners.

## 6. Verifying Parental or Representative Status

### 6.1. Three Questions to Separate

**Identification:** which account or individual is performing the action?

**Authority verification:** does that person hold the right to make choices for this child and **this specific purpose**?

**Recording consent:** once appropriate conditions exist, what was that person informed of and what did they choose?

An email matching an adult's record does not by itself prove representative authority. A document proving relationship also does not automatically establish permission across every processing activity.

### 6.2. Verification Proportionate to Risk

Factors to evaluate before selecting a verification method:

- Consequences if an unauthorized person makes the choice.
- How extensively data will be collected, shared, or made public.
- Likelihood a child could impersonate a parent and ease of abuse.
- Existing mechanisms within family, school, or service relationships.
- Cost, convenience, and how much sensitive data **must be additionally collected for verification**.
- How to handle families with multiple representatives or changing relationship status.

For example, verifying access to a representative's contact channel can form part of a workflow in suitable contexts, yet **merely sending an OTP to an address typed by the child does not prove representation**. High-risk activities may demand stronger methods under law and policy. No single method fits every scenario.

### 6.3. Do Not Collect ID Documents by Default

ID card images, guardianship papers, addresses, and biometrics can sharply expand the personal data needing protection. Without valid justification and conditions, forcing adults to upload ID papers merely to confirm a simple choice may **contradict minimization principles**.

When document inspection is genuinely needed, restrict who can view it, mask unneeded fields, secure files, govern verification vendors, limit retention, and consider keeping only the **verification result** instead of storing full document copies.

### 6.4. Authority Can Change

Divorce, guardianship changes, court/authority rulings, expired authorizations, or a child reaching statutory self-determination age can alter who holds decision rights. Build **representative status re-evaluation** instead of permanently binding one person to every choice in a child's profile.

If conflicting requests arrive from multiple people claiming representative authority, never resolve via "whoever sent the latest request wins." Verify, restrict sharing while unclear, and escalate to authorized reviewers.

## 7. Consent Workflow from Signup to Withdrawal

~~~mermaid
flowchart TD
    A["Start feature involving child's data"] --> B["Identify purpose, basis, and applicable rules"]
    B --> C{"Requires representative consent mechanism?"}
    C -- "No / other basis" --> D["Record actual basis, conditions, and separate controls"]
    C -- "Yes" --> E["Determine who holds authority and suitable verification level"]
    E --> F["Clearly disclose purposes and choices"]
    F --> G["Verify authority to required level"]
    G --> H{"Verification and choice valid?"}
    H -- "No / unclear" --> I["Keep consent-dependent purposes off; support handling"]
    H -- "Yes" --> J["Record evidence by purpose and version"]
    J --> K["Activate only permitted scope"]
    K --> L["Monitor withdrawal, purpose change, representative change, or age"]
    L --> M{"Re-assessment needed?"}
    M -- "Yes" --> B
    M -- "No" --> K
~~~

Activities relying on another basis or valid exception must never be mislabeled as "consented." Nor does the diagram allow **collecting unlimited child data while waiting for representative verification**.

### 7.1. Management States to Keep Distinct

| State | Meaning | Impact on Consent-Dependent Activities |
| --- | --- | --- |
| `not_requested` | Request not yet started. | Must not be treated as permitted. |
| `pending_verification` | Representative authority check incomplete. | Do not enable activities needing verified consent. |
| `pending_choice` | Required verification handled, yet no choice recorded. | Do not enable choice-dependent purposes. |
| `granted` | Valid choice recorded for defined scope. | Process strictly within assessed scope and conditions. |
| `denied` | Refused. | Do not run optional activities relying on that consent. |
| `withdrawn` | Withdrawn under applicable rules. | Stop choice-dependent flows; assess remaining data. |
| `review_required` | Authority, conditions, or scope changed. | Re-evaluate; do not keep relying on old evidence when no longer fit. |

Some products also need expired or invalidated states under rules. These codes are **illustrative design only**, not legally mandated state names.

## 8. Recording Evidence Without Hoarding Surplus Data

When relying on representative consent, records should suffice for accountability without turning into an unbounded archive of family documents.

### 8.1. Fields Potentially Needing Management

| Component | Why Needed | Minimization Point |
| --- | --- | --- |
| Child / subject ID | Binds choice to the right person. | Use protected internal references; never expose full profiles. |
| Purpose ID | Identifies permitted activity. | Never use one global flag for all purposes. |
| Representative ID | Knows who made the choice. | Limit identity fields and profile viewing rights. |
| Authority check basis | Explains how authority was verified. | Log method and outcome; avoid keeping full documents by default. |
| Notice version | Knows what info was presented. | Save version ID and centrally managed notice copy. |
| Choice, timestamp, channel | Proves action for specific purpose. | Avoid embedding unneeded IP, GPS, or device traces in every record. |
| Withdrawal / change state | Coordinates processing flows. | Keep only needed traces with appropriate retention. |
| Accountable owner | Resolves disputes and rights requests. | Limit copying sensitive data across tickets/chats. |

### 8.2. Illustrative JSON for a Choice Record

~~~json
{
  "subject_ref": "TEST-CHILD-014",
  "purpose_id": "optional-public-gallery",
  "representative_ref": "TEST-GUARDIAN-003",
  "authority_check": {
    "method": "approved_contextual_verification",
    "result": "verified",
    "evidence_ref": "VERIFY-DEMO-381"
  },
  "notice_version": "gallery-notice-v2",
  "choice": "granted",
  "recorded_at": "2026-11-30T09:00:00+07:00",
  "channel": "guardian-portal",
  "withdrawn_at": null,
  "review_required_at": null
}
~~~

This data is **purely hypothetical**. A `verified` field or `evidence_ref` code does not by itself prove the verification met requirements. Actual valid workflows and evidence are needed, protected and retained only for a justifiable period. Timestamps in samples serve solely as examples, not legal durations or conditions.

### 8.3. Avoid Using a Global Flag

Error-prone design:

~~~json
{
  "child_id": "TEST-CHILD-014",
  "parent_consented": true
}
~~~

This design fails to indicate whether consent covers public photos, marketing, analytics, or all activities; it also lacks notice version, actor, and withdrawal state. **Purpose and basis must belong to the data model**, not be guessed from a generic boolean.

## 9. Enforcement in APIs and Processing Systems

A UI with accurate options where the backend still sends data to partners despite invalid status is a system **failing to enforce privacy**.

### 9.1. Backend Control Points

- Bind stable purpose IDs to real operations; never trust arbitrary client-sent descriptive strings.
- Authenticate callers and verify representative authority within defined scope.
- For consent-based purposes, check state, version, and relevant conditions **before processing**.
- Separate permission to **make choices** from permission to **view detailed learning records**; they need not coincide.
- Process withdrawal and authority-change events across synchronous and asynchronous flows.
- Keep audit logs sufficient for proof without dumping unneeded personal data or ID papers.
- Never let clients pass `guardian_verified=true` and have the server trust it without checking authoritative sources.

### 9.2. Pseudocode for an Optional Purpose

~~~typescript
// Illustrative logic code, not a complete legal or security implementation.
type Decision = "allow" | "deny" | "review";

function evaluateOptionalUse(input: {
  purposeId: string;
  childRef: string;
  requiresRepresentativeConsent: boolean;
  authorityValid: boolean;
  choiceStatus: string;
  noticeVersionAccepted: string | null;
  currentNoticeVersion: string;
}): Decision {
  // Basis, conditions, and age rules must be defined in
  // applicable policy, not inferred from client booleans.
  if (!input.requiresRepresentativeConsent) return "review";
  if (!input.authorityValid) return "review";
  if (input.choiceStatus !== "granted") return "deny";
  if (input.noticeVersionAccepted !== input.currentNoticeVersion) {
    return "review";
  }
  return "allow";
}
~~~

**Note:** not every notice version bump automatically forces re-collecting consent. That decision depends on content changes and applicable legal conditions. Code shows only one way to bind controls to purposes; production systems need authentication, authorization, basis state, tamper resistance, event logging, and asynchronous handling.

### 9.3. Withdrawal Must Take Effect Across Systems

If a purpose moves data through **API → queue → processing service → vendor → analytics store**, withdrawal cannot merely update one settings page. The organization must identify:

1. Which flows depend on this choice?
2. Which tasks are unexecuted, queued, or eligible for replay?
3. Which recipients need coordination under applicable conditions?
4. Does collected data require deletion, restriction, or retention under appropriate obligations/exceptions?
5. Do controls prevent stale requests or backup restores from **re-enabling the purpose** post-withdrawal?

Never promise every copy on the internet can be recalled instantly, especially for previously published content. Limiting public exposure upfront, managing risks, and accurately explaining actual processing scope matter far more.

## 10. Child Reaching Self-Determination Age or Representative Changing

Authority to exercise choices can evolve over time. Define **re-evaluation triggers** in product policy:

- The child reaches statutory age thresholds or self-determination capacity conditions under applicable law.
- The representative changes, authorization expires, or authority is disputed.
- Processing purpose, recipients, or sharing scope changes substantially.
- New technology expands tracking, profiling, or inference capabilities.
- The child or representative submits a privacy rights request.

**Never automatically convert parental consent into the child's independent consent upon reaching age.** Examine context, basis for continued processing, notice/choice capability, and applicable obligations. Likewise, do not continue granting broad representative access when law and the grown individual's privacy no longer permit it.

### Dispute Scenario

Two contacts both claim authority to act for a child. One demands full study logs; the other objects. This is not merely an account-sync bug. The organization must **verify representation rights, consider the child's best interests and privacy, protect data while pending, and escalate to authorized reviewers**. Never use "whoever holds the password first" to decide access rights.

## 11. Relationship to Transparency and Data Subject Rights

Representative consent does not strip the child of protective rights. Review obligations and rights under applicable law, such as:

- Receiving age-appropriate information on what is processed.
- Having channels to ask questions or raise concerns when data is inaccurate, overshared, or causes adverse effects.
- Having access, rectification, deletion, restriction, or objection requests reviewed under permitted conditions.
- Being protected when multiple people appear in photos, group projects, or chats.
- Having growing self-determination rights assessed with age and maturity where provided by law.

**A parent's request is not automatically a right to view every private detail.** Especially with sensitive data or conflicts of interest, analyze roles, rights, exceptions, and child safety under regulations.

## 12. Data Minimization in the Consent Workflow

A privacy-protective workflow should not create a new risk source. Design around: **"What do we need to know to make a valid decision, and how long must we keep the proof?"**

| Step | Data Potentially Generated | Minimization Control |
| --- | --- | --- |
| Determine age conditions | Age or age group. | Consider collecting only needed age precision; full birthdate only with purpose/basis. |
| Contact representative | Email or suitable contact channel. | Do not import the entire family address book if one channel suffices. |
| Verify authority | Relationship info or supplementary proof. | Pick proportionate methods; avoid keeping document copies. |
| Present notice | Policy and purpose versions. | Use version IDs; never copy child profiles into notices. |
| Record choice | Child ID, representative, purpose, state. | Do not log IP, GPS, device details, or biometrics by default if unneeded. |
| Withdraw / change choice | New state and processing log. | Keep traces needed for accountability on justifiable schedules. |
| End of relationship | Choice records and proof data. | Delete or restrict retention per obligations; avoid indefinite storage. |

In particular, authority documents and family relationship details may constitute sensitive data in context. Only authorized personnel with duties should view strictly needed portions.

## 13. Sharing Children's Data with Vendors or Partners

A feature may need vendors to send confirmation emails, host courses, or run support tools. Yet sharing data with new recipients can alter **purposes, processing locations, access permissions, retention, and risk levels**.

Before transferring children's data, clarify:

1. What must the recipient do and what is their actual role?
2. What data is minimal; can internal IDs or aggregates be used?
3. Do the processing basis, sharing conditions, and representative consent (where applicable) cover this activity?
4. Are there subprocessors or cross-border transfers? Which obligations arise?
5. Could data be used for marketing, AI training, or the partner's own product development?
6. Who handles withdrawal requests, subject rights, deletion, and contract termination?

**An overly vague clause like "partners may use data to improve services"** may fail to reflect real purposes and cannot substitute for required legal conditions. For children, consequences of public exposure or profiling can persist for years.

## 14. Retention, Deletion, and Consequences of Withdrawal

If a parent or representative withdraws consent under applicable conditions, the organization must separate:

- **Activities currently relying on that consent:** must stop or adjust per corresponding obligations.
- **Data collected for that purpose:** evaluate deletion/restriction requests, storage locations, copies, and partners.
- **Other activities with valid independent bases:** do not treat withdrawing one purpose as wiping all data, nor abuse another basis to continue the same unsuitable activity.
- **Statutory preservation duties:** may require bounded retention of certain records with purpose and duration controls.

### 14.1. Controlling Copies

Inspect databases, caches, queues, image stores, logs, exports, test environments, backups, and vendors. Copies that cannot be edited directly must be governed via access controls, backup lifecycles, and mechanisms preventing expired data from resurrecting into live systems.

### 14.2. Neither Promise Unconditional Deletion Nor Keep Proof Forever

Consent evidence may need retention for an appropriate accountability window; however, never keep representative ID photos or entire child files indefinitely merely because a choice was once logged. Retention schedules, expiration triggers, and exceptions must reflect actual purposes and obligations.

## 15. End-to-End Scenario: Course with Child Learners

### 15.1. Context

A platform launches a digital-skills course for learners who may be below self-determination age under applicable law. Planned features:

- Create accounts for learning and saving progress.
- Send assignment notifications to contacts.
- Show group activity photos inside the classroom area.
- Propose publishing selected photos on the program's social media.
- Use interaction history to train recommendation models.

Engineering initially plans a single field:

~~~json
{
  "student_id": "TEST-CHILD-014",
  "parent_approved": true
}
~~~

**Problem:** this field cannot answer who held authority, which activity was permitted, within which scope, against which notice, or whether it remains valid. Nor can it substitute for assessing bases of activities **not relying on consent**.

### 15.2. Purpose-by-Purpose Analysis

| Activity | Legal and Business Questions | Risk-Reduction Plan |
| --- | --- | --- |
| Learning account | Service-delivery basis and who has authority to register? | Request only necessary IDs/attributes; determine basis by context. |
| Saving progress | Which fields are needed to resume lessons? | Student ID, lesson, status; avoid logging every click if unneeded. |
| Assignment alerts | Sent to whom, for what purpose? | Separate operational alerts from marketing; limit contact channels. |
| Photos in classroom | Who views them; which children appear? | Class-scoped permissions and suitable retention; handle multi-subject photos. |
| Publicly posted photos | Who can view, share, and download? | Separate review, appropriate choice/basis, and safeguards against unneeded publicity. |
| AI training | Which content used; which vendors involved? | Prefer synthetic or low-identifiability data; evaluate new purpose and impacts. |

Never assume that because account creation is lawful, all remaining purposes are lawful or approved by parents.

### 15.3. Designing the User Journey

**Step 1 — Condition analysis:** determine legal scope, service type, age/capacity, and each activity's basis.

**Step 2 — Pre-collection minimization:** strip unneeded fields; design choices per purpose requiring consent.

**Step 3 — Clear information:** representatives understand purposes, scope, recipients, and rights; children get suitable explanations.

**Step 4 — Proportionate verification:** verify the chooser holds authority for the requested activity at a risk-appropriate level.

**Step 5 — Record evidence:** store purpose ID, representative, verification method/result, notice, state, and timestamp as needed.

**Step 6 — Purpose-based enforcement:** enable qualified activities; keep unqualified purposes inactive.

**Step 7 — Coordinate changes:** upon withdrawal, representative change, recipient update, or the child reaching self-determination conditions, re-review related flows.

### 15.4. Illustrative Per-Purpose State

~~~json
{
  "subject_ref": "TEST-CHILD-014",
  "purposes": {
    "learning_account": {
      "basis_record_ref": "PENDING-LEGAL-REVIEW"
    },
    "optional_public_gallery": {
      "consent_status": "pending_verification"
    },
    "optional_marketing": {
      "consent_status": "denied"
    },
    "ai_training_on_student_work": {
      "basis_record_ref": "PENDING-LEGAL-REVIEW",
      "processing_enabled": false
    }
  }
}
~~~

This sample intentionally avoids filling in an assumed legal basis for every activity. **`PENDING-LEGAL-REVIEW` does not mean deployment is allowed.** Even non-consent states require determination and verification under applicable conditions.

### 15.5. Withdrawing Choice for Public Photos

Suppose an authorized representative previously made a valid choice for posting photos and later withdraws it. The organization must identify which posts, image stores, CMS tools, and recipients it controls. Handle under actual rights, conditions, and obligations, while avoiding promising that copies already downloaded by outsiders can be completely recalled.

The lesson is that **designing to limit publicity and access upfront is usually far more effective than attempting to claw back data after circulation**.

## 16. Complex Cases Requiring Escalation

### 16.1. Schools Registering Accounts on Behalf of Students

Schools may organize educational activities under distinct processing bases and conditions. Never deduce that **schools always represent parents** for every activity, especially marketing, public photos, or non-educational uses. Examine party roles, applicable law, contracts/instructions, necessity, and notice conditions.

### 16.2. Children Without Easily Verifiable Representatives

Missing documents or unreachable representatives do not permit skipping processing conditions. Provide suitable support channels and specialist review; avoid hoarding children's data in indefinite pending states.

### 16.3. Representative and Child Have Differing Wishes

Depending on age, data nature, and applicable law, the child's wishes and rights may need independent consideration. Product teams should avoid simplistic rules like "adults always win" or "children always decide." For sensitive data, child safety, or family conflict, engage authorized review workflows.

### 16.4. Child's Data Inside Photos/Assignments Submitted by Others

One representative for child A does not automatically hold authority over children B and C appearing in a group photo. Before publishing or forwarding materials containing multiple children, identify **all data subjects**, purposes, and relevant bases/conditions, reducing detail or choosing alternative content if needed.

### 16.5. Child Reaching New Age Threshold While Features Run

Never automatically assume old consent states continue forever or all representative rights vanish immediately across every context. Define realistic transition rules, statutory rights and obligations, notices to provide the learner, and handling for ongoing activities.

## 17. Privacy Impact Assessment

Systems processing children's data may require heightened scrutiny, especially involving:

- Long-term behavioral tracking, precise location, or biometric identification.
- Health data, family circumstances, or potentially stigmatizing info.
- Recommendations or scoring leading to decisions significantly impacting educational opportunities.
- Publishing children's photos, locations, or contact details.
- Sharing with multiple partners, feeding AI models, or transferring across jurisdictions.
- Difficulty fulfilling withdrawal, deletion, or preventing inaccurate inferences.

A proper impact assessment examines **purposes, necessity, children's rights, risks of harm, lower-data alternatives, safeguards, and residual risks**. Whether assessment is mandatory, record formats, and approval authority depend on applicable rules. **Never use a representative-checked box to skip impact assessments when real risk is high.**

## 18. Responsibilities Across Parties

| Role Group | Core Work | Required Evidence |
| --- | --- | --- |
| Product / business owners | Define purposes, optional features, and affected child groups. | Activity descriptions, data scope, and design decisions. |
| Privacy / legal leads | Determine laws, bases, representative authority, duties, and impact assessments. | Analysis records, extra requirements, and approval conditions. |
| Product / UX design | Plain-language info, genuine choices, change/withdrawal capability. | UI flows, notice text, comprehension testing. |
| Software / data engineers | Manage choice states, enforcement, APIs, sharing flows, logs, deletion. | Schemas, backend tests, data maps. |
| Security | Protect representative accounts, verification files, and children's data. | Permission reviews, security tests, incident response. |
| Operations / support | Resolve failed verifications, disputes, and rights requests. | Escalation workflows and proper handling logs. |
| Vendor management | Vet recipients, onward use limits, retention, and offboarding. | Vendor dossiers, agreements, and coordination plans. |

Product teams must not arbitrarily assign valid age thresholds or verification methods without basis. Legal teams cannot replace engineering in enforcing state changes across systems.

## 19. Common Mistakes

| Mistake | Why Unsuitable | Remedy |
| --- | --- | --- |
| "Just one parent checkbox approving everything." | Fails to specify scope, purpose, and conditions. | Separate activities, assess bases, log per-purpose choices. |
| "One age threshold fits every country and product." | Rules and conditions vary by law, role, and activity. | Identify applicable frameworks and maintain controlled rules. |
| "Anyone typing a parent email is a representative." | Email proves neither relationship nor authority. | Verify proportionately to risk and context. |
| "Just collect ID photos to be certain." | Creates extra sensitive data and retention risk. | Use needed methods; minimize proof data. |
| "Schools use the service so they consent for all parents." | Educational role does not extend to unrelated uses. | Assess basis, authority, and conditions separately per purpose. |
| "Whatever parents ask to view must be provided." | May conflict with child's privacy or best interests. | Verify rights, scope, exceptions, and child safety. |
| "Once of age, the child inherits old consent automatically." | Bases, rights, and scope may need re-evaluation. | Establish transition workflows and notices when needed. |
| "Removing the agree button withdraws everywhere." | Queues, partners, or copies may keep processing. | Coordinate by purpose, recipients, retention, and deletion. |
| "With strong security, any purpose is fine." | Security does not replace basis, necessity, or transparency. | Tie privacy design to real processing operations. |
| "Post photos now and delete if someone objects." | Public data gets copied uncontrollably. | Limit publicity upfront; assess rights and usage. |

## 20. Self-Check Questions

**Q1.** A platform stores only `parent_consented=true`. Why is that insufficient?

**Hint:** Unknown who held authority, for which purpose, against which notice/version, within which scope, whether still valid, or whether verification and withdrawal evidence exist.

**Q2.** Should one uniform consent age threshold apply to all users worldwide?

**Hint:** No. Must determine applicable laws, service context, activity, self-determination capacity, and representation status.

**Q3.** A child enters an adult's email and confirms an OTP. Does that prove the adult holds representative authority?

**Hint:** No. Verifying control of a contact channel differs from verifying legal representation, especially for high-risk activities.

**Q4.** Parents consent to creating a learning account. Can the company automatically post the child's photo on social media?

**Hint:** Cannot be inferred. Publishing photos is a new purpose/scope requiring separate evaluation of basis, authority, necessity, risk, and transparency conditions.

**Q5.** A representative withdraws marketing preferences. Must the entire study record be deleted immediately?

**Hint:** Not by default. Stop flows depending on that choice and assess related data, while other activities having valid bases/exceptions are handled separately.

**Q6.** A representative demands viewing the child's private logs amid an authority dispute. What should support do?

**Hint:** Restrict disclosure while unclear, verify rights, assess the child's privacy and best interests, and escalate to specialists per workflow.

**Q7.** Why can keeping all parents' ID photos forever violate minimization?

**Hint:** That is supplementary personal data whose full original may be unneeded post-verification; it needs clear purpose, retention, and safeguards.

**Q8.** When a child meets statutory self-determination conditions, what must be reviewed regarding old choices?

**Hint:** Basis for continued processing, child's rights, representative authority, new notices/choices if needed, and active flows.

**Q9.** Why do group assignments containing photos of multiple children require checking multiple data subjects?

**Hint:** One submitter or one representative cannot unilaterally decide for everyone appearing in the material.

## 21. Product Implementation Checklist

Before launching features processing children's data involving consent:

- [ ] Identified each specific purpose, necessary data, and affected child groups.
- [ ] Identified laws, territorial scope, party roles, and age/capacity conditions.
- [ ] Determined whether the activity truly relies on consent or another basis under applicable law.
- [ ] Determined who holds representative authority and exceptions/disputes to handle.
- [ ] Selected proportionate verification avoiding unnecessary sensitive document collection.
- [ ] Built clear notices for representatives and, where appropriate, for children.
- [ ] Separated optional purposes; never bundled or pre-enabled without basis.
- [ ] Recorded choices by purpose ID, notice version, verification result, and appropriate timestamp.
- [ ] Backend checks conditions and states before executing consent-dependent purposes.
- [ ] Change/withdrawal flows enforced across APIs, queues, analytics stores, and relevant recipients.
- [ ] Workflows handle changing representative status, children reaching self-determination age, or disputes.
- [ ] Channels exist to exercise individual rights and protect child privacy when others request access.
- [ ] Sharing flows, vendors, and onward usage purposes assessed.
- [ ] Retention periods/criteria, deletion, or restriction defined for child data and representative proof.
- [ ] Privacy impact screening/assessment conducted when nature/risk or law requires.
- [ ] Assigned accountable owners, decision records, and re-review triggers upon changes.

This checklist helps identify gaps; **it is not a legal compliance certification**. Never enable activities with unverified conditions merely because the UI contains a checkbox.

## 22. Conclusion

**Parental or representative consent is meaningful only when given by the right authorized person, for the right purpose, in the right context, and governed under applicable legal conditions.** Children remain data subjects with their own rights and interests; representative authority is never an unlimited license over all current or future information and processing activities.

In **SECURITY_DATA_PROTECTION_PRIVACY**, sound design begins with determining purposes and bases, minimizing collection, age-appropriate transparency, proportionate verification, recording choices, enforcing rights, governing sharing, setting retention/deletion limits, and assessing impacts. Consent does not sit idle on a form: it must be reflected across entire systems and re-evaluated whenever decision-makers or processing scopes change.

**Before asking a parent or representative to click "Agree," ask: "Who truly holds authority, which exact activity are they permitting, how is the child protected, and how do we handle changes when choices shift?"**
