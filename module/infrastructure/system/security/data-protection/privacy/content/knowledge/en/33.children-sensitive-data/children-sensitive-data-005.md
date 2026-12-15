# Children's Data

A learning app may need to know a student's grade, exercise progress, and representative contact details to support a child. Yet if the app also collects precise location, contacts, facial photos, browsing history, and shares learning behavior with numerous ad-tech firms, privacy risk rises sharply. Children often struggle to grasp the long-term consequences of sharing data, struggle to protect themselves against coercive designs, and may have to live with digital footprints created very early in life.

In the **Children and Sensitive Data** chapter of the **Data Protection and Privacy** module (`SECURITY_DATA_PROTECTION_PRIVACY`), this lesson focuses on handling **children's personal data across the entire lifecycle**: purpose specification, collection reduction, age-appropriate transparent notice, safeguarding child and representative rights, usage/sharing limits, retention, deletion, and impact assessment. Core thinking centers on **Privacy by Design** and the child's best interests.

After studying, you can:

1. Identify children's data, including inferred data and nameless behavioral traces.
2. Analyze the risk differences between products for children and products for adults.
3. Design notices, establish processing conditions, and manage child/representative participation contextually.
4. Build technical and operational controls for minimal collection, bounded sharing, purpose-aligned retention, and rights fulfillment.
5. Apply a checklist to an educational app or service with child users.

## 1. What Is Children's Data?

**Children's personal data** is information relating to a child who is identified or identifiable, directly or indirectly, under applicable legal definitions. Depending on jurisdiction, the age range considered a "child," age thresholds for consent, and methods of determining decision-making capacity may vary. **No single age threshold applies across every country and every processing purpose.** Systems must rely on approved legal policies in the markets where they operate.

Categories to examine include:

| Data Category | Illustrative Examples | Why Attention Is Needed |
|---|---|---|
| **Identifiers and contact** | Full name, date of birth, student ID, email, account, representative info. | Can link the child to school, family, and daily activities. |
| **Images and voice** | Class photos, videos, reading voice clips, profile photos; biometric templates if generated. | Spreads easily, hard to retract; can reveal identity or sensitive traits. |
| **Location and routines** | GPS, home/school addresses, commute routes, attendance times. | Can infer residence, schedules, or the child's actual location. |
| **Learning and assessment** | Assignments, grades, teacher feedback, learning-material access history. | Can influence how the child is evaluated or categorized. |
| **Health and support needs** | Allergies, medical details, learning support status. | Can cause stigma or harm if disclosed or misinferred. |
| **Digital behavior** | Clicks, usage duration, content views, search history. | Enables building profiles of interests, habits, and vulnerabilities. |
| **Technical identifiers** | Cookies, device IDs, IPs, push tokens, session IDs, telemetry. | Data can link to a child even without storing a real name. |
| **Inferred data** | Predictions of proficiency, attention span, emotions, or dropout risk. | May be inaccurate, causing lasting labels and adverse decisions. |

**Distinguish two dimensions:** data is *children's data* because it relates to a child, whereas *sensitive* data is a classification depending on content and applicable rules. A display name is not necessarily sensitive data by statutory definition, yet paired with location, school schedule, or health records can still pose high risk. Data without a real name is also not inherently anonymous: device IDs or event sequences can enable re-identification.

### Data About Children Is Sometimes Created by Others

A child might not type anything in, yet data still arises from:

- Representatives creating accounts, uploading photos, entering addresses, or declaring health details.
- Schools entering class rosters, academic results, attendance, and remarks.
- Apps automatically collecting telemetry, scoring, or inferring interests or capabilities.
- Peers sharing photos, tagging names, or posting content featuring the child.
- Technology partners receiving data via SDKs, analytics, ads, or storage services.

Thus, privacy assessments cannot inspect only fields on a signup form. You must map **where data comes from, who can read it, where it goes, and how long it is kept**.

## 2. Why Are Higher Protections Needed?

Children hold privacy and personal data protection rights; their comprehension, self-control capacity, and life impacts have distinct traits. Typical risks include:

1. **Difficulty understanding complex terms:** children may tap "Agree" to enter a game without understanding behavioral ads, data sharing, or long-term effects.
2. **Difficulty foreseeing future risks:** childhood photos, grades, and remarks can be reused years later after the original purpose has ended.
3. **Power asymmetry:** apps, schools, organizations, or adults may decide many processing activities that children cannot realistically refuse.
4. **Physical and psychological safety risks:** exposing location, schedules, images, or direct contact channels can increase harassment, bullying, or abuse risks.
5. **Profiling and unfair decisions:** analytical models may label capability, emotion, or behavior in ways children struggle to verify or correct.
6. **Digital footprint accumulation:** data collected across services, devices, and platforms facilitates unexpected data joining.

Not every action by a parent/representative automatically aligns with a child's best interests in every situation. Design needs mechanisms considering **the child's rights, interests, and maturity**, while fulfilling authorized representative duties under applicable law. Specifically, never expose all private child data by default to any adult merely because they know a student ID or hold a device.

### Cross-Cutting Design Principles

| Principle | Application to Services with Children |
|---|---|
| **Specific, defined purpose** | State exact tasks—collecting assignments, learning support, emergency contact; separate from marketing and broad analytics. |
| **Data minimization** | Every field must justify necessity; never request photos, precise location, or contacts unless serving an essential feature. |
| **High privacy by default** | Private profiles, restricted sharing, no automatic public visibility or locating children for others. |
| **Clear transparency** | Age-appropriate language; dedicated explanations for representatives when needed. |
| **Safety and security** | Role- and object-level access control; encryption, export controls, reduced disclosure in logs and notifications. |
| **Empowerment and control** | Ways to view, edit, report, withdraw choices, and request deletion when eligible; no unreasonable barriers. |
| **Limited retention** | End date/trigger for purpose; never keep records "indefinitely to improve algorithms." |
| **Accountability** | Designated owners, approval evidence, vendor checks, risk assessments, and monitoring. |

## 3. Knowing a User Is a Child Without Over-Collecting

A product sometimes needs to determine whether a user belongs to an age group subject to specific protections. Yet **age verification** itself can create highly sensitive collection if implemented carelessly.

### Choose Solutions Commensurate with Risk

- **No need for exact date of birth:** store only an age bracket or policy flag sufficient to adjust UI and permissions, if that meets requirements.
- **Proportionate age recognition:** design age determination matching required assurance, likelihood of inaccurate entry, and service risk.
- **Need to verify a representative:** use a sufficiently reliable workflow for the situation, collecting and retaining only minimal evidence; limit document scanning when unnecessary.
- **Cannot verify with certainty:** consider offering a safer mode, limiting features, or routing to suitable assessment rather than quietly collecting lots of data.

**Example:** a vocabulary game may simply apply child-safe defaults based on product context; forcing everyone to submit ID photos introduces new privacy risks. Conversely, a service with high-risk content, transactions, or stranger interaction may need stronger verification. No single age-verification method fits every case.

Any field used for age or representative verification needs its own **purpose, access control, retention limit, and deletion workflow**. Never repurpose verification documents or outcomes for marketing, ads, or behavioral profiling just because they are already on hand.

## 4. Defining Purpose, Processing Conditions, and Child Participation

Processing children's personal data must comply with applicable law and organizational policy. Depending on region and data type, requirements vary regarding the roles of **the child**, **parents/guardians or legal representatives**, processing conditions, notice obligations, consent verification, exceptions, and objection rights.

### Do Not Confuse These Actions

- **Knowing a user is a child:** helps pick protective policies; by itself does not provide a legal basis for all collection purposes.
- **Representative consenting or permitting an activity:** valid only within applicable scope, conditions, and law; does not unlock unlimited permission for other processing.
- **Child expressing assent or preference:** an important factor based on age, capacity, and rules, though not always a substitute for representative roles when law requires them.
- **Enabling OS permissions:** such as location, camera, microphone, or notifications only permits system-level feature use; does not prove the processing purpose is valid.
- **Accepting Terms of Service:** does not automatically authorize marketing, public profiles, or sharing data with arbitrary recipients.

### Process for Determining Processing Conditions

1. Document a **specific purpose** for each data flow: learning, grading, safety protection, notifying representatives, etc.
2. Assess **processing bases and conditions** in applicable markets/audiences, including child and representative participation where required.
3. Choose the **lowest-collection option** meeting the purpose; check whether aggregated, pseudonymous, or on-device processing works.
4. Explain using **age-appropriate, accessible** wording, with channels for representatives to review details.
5. Record decisions and versions of provided notices when genuinely needed; restrict access to evidence.
6. Enable **changing choices, withdrawing consent if applicable, and exercising rights** without intentionally obstructing users.
7. When purposes or recipients change, re-assess processing conditions and update notices/controls prior to rollout.

**Note:** certain safety, service-operation, or legal-obligation activities are evaluated under distinct conditions. Do not generalize that "all processing of children's data relies solely on a consent checkbox"; nor treat consent as legitimizing every high-risk activity.

### Avoid Coercive Designs

An example UI to avoid is making "Agree to share location with partners" huge while hiding "Do not share" deep away; or forcing a child to enable precise location just to view homework unrelated to location. When seeking meaningful choices, UIs must be clear, understandable, and avoid unnecessary disadvantages for privacy-protective options.

## 5. Age-Appropriate Transparent Notices for Children

Multi-page adult privacy notices are often unsuited for explaining directly to children. Build **layered notices**: short, clear notices at the moment needed; detailed guides when users want to explore; comprehensive disclosures for representatives and accountable parties.

Example simple wording for a vocabulary feature:

> "The app saves the words you have practiced so you can continue next time. Classmates cannot see your score. If you want to delete your progress, open Privacy or ask a trusted adult for help."

To be operationally complete, documentation for representatives must state who operates the app, what data is processed, purposes, recipients, retention, rights, contact channels, and applicable processing conditions. A short, plain notice **does not replace** full transparency obligations if regulations require additional details.

### Layered Explanation Examples

| Audience / Timing | Appropriate Message | Presentation |
|---|---|---|
| Child before creating profile | "The app needs a display name so you can recognize your account." | Short sentences, positive wording, meaningful icons, no hidden choices. |
| Child before enabling microphone | "The mic helps you practice reading. You can stop recording anytime. The app will explain how recordings are used." | Explain inline in the flow; do not force mic access if other features do not need it. |
| Representative at account creation | Data categories, purposes, processing conditions, rights, retention, and contact info. | Detailed layer, easy to revisit, versioned. |
| When adding a vendor | New purpose, recipient, permission changes, and choices if applicable. | Notify before changes take effect per relevant requirements. |
| When fulfilling data requests | Scope, authority check, outcome, valid exceptions, and applicable response timelines. | Secure channel, clear explanation to the valid requester. |

Do not preload photos or sensitive content into push notifications, email subject lines, or lock-screen previews. Use neutral prompts requiring opening the authenticated app to view details.

## 6. Privacy by Design: Reducing Data at Design Time

A practical rule is asking **"If this field is not collected, can the feature still run?"** and **"Is there a less intrusive way?"**

| Product Need | Over-Collecting Design | Minimized Design |
|---|---|---|
| Personalize exercises | Collect address, full DOB, face photo, and off-app history. | Use skill level/study preferences and age bracket if truly needed. |
| Show progress | Public leaderboard with real names and detailed scores. | Private progress by default; use aliases and appropriate sharing choices when needed. |
| Send schedule reminders | Push child name, school, grade, daily schedule to lock screen. | Generic alert and view details post-authentication. |
| Emergency contact | Harvest the device's entire contact book. | Ask only for the needed contact person's info with explained purpose. |
| Product quality analytics | Store every event with child ID indefinitely. | Aggregate over sufficiently large groups; limit identifying events and retention. |
| Technical support | Write full photos, chats, mic audio, and payloads to logs. | Log only essential technical errors; mask content, restrict access by role. |

For children's images, video, and audio, evaluate on-device processing or limiting storage if business logic permits. When recordings must be kept, define viewers, duration, download/export rules, sharing permissions, and deletion workflows.

### Avoiding Risks with Third-Party SDKs and Services

Analytics, advertising, login, chat, crash-reporting, or A/B testing SDKs may automatically collect IPs, device IDs, ad IDs, and usage behavior. Inspect **actual data the SDK transmits over the network**, purposes, vendor policies, and configuration controls; do not just read feature names.

A convenient SDK is not automatically permitted in apps with children. If data, purpose, or sharing rights cannot be verified, replace it, restrict configuration, or withhold deployment for affected user groups.

## 7. Access Control and Sharing of Children's Data

Authorization must reflect **real relationships and necessary purposes**. Teachers may need progress of students in assigned classes; parents/valid representatives hold statutory rights; support staff need minimal info to resolve bugs. Never let every employee, every parent in a class, or app vendors view all data.

### Illustrative Role Model

| Role | May Need Access | Must Be Restricted |
|---|---|---|
| **Child** | View profile, progress, and age-appropriate choices. | Altering legal details or sensitive rights without meeting applicable conditions. |
| **Valid representative** | Assist managing permissions and data requests within lawful scope. | Cannot automatically read all private content without valid basis. |
| **Assigned teacher** | Progress, submissions, and support info needed for assigned class. | Accessing students outside class, unjustified bulk exports. |
| **School administrator** | Info needed for administrative and audit duties. | Default viewing of sensitive content if duties do not require it. |
| **Technical support staff** | Account status, error codes, and data-minimized logs. | Viewing photos, chat messages, health info, or unneeded raw records. |
| **Processing vendor** | Only contracted data within agreement scope. | Reusing data for ads, model training, or onward sharing without permission. |

Checks must run **per object**, not merely by role. For instance, `GET /students/{studentId}/progress` must verify whether the teacher is assigned to that exact class/student, or whether the representative holds valid authority for that subject. Holding a `progress.read` scope alone is insufficient to read every student.

```mermaid
flowchart TD
    A[Caller requests child record] --> B{Authenticated?}
    B -- No --> X[Deny]
    B -- Yes --> C{Valid role and relation to child?}
    C -- No --> X
    C -- Yes --> D{Purpose and policy allow?}
    D -- No --> X
    D -- Yes --> E[Return only needed fields]
    E --> F[Log limited audit metadata]
```

**Note:** Representative-relation and age-verification mechanisms must be carefully engineered because family situations change or involve special circumstances. A shared family account that cannot tell who is logged in cannot guarantee proper authorization for each child's private data.

### Publicizing Photos and Activities

Class photos, activity videos, leaderboards, or named student work may seem like "normal school life," yet remain personal data use/sharing. Clearly define purpose, audience, download ability, appropriate conditions, display duration, and mechanisms for objections/takedown requests when applicable.

Restrict guessable public URLs, searching by child, and bulk downloads. When internal sharing is permitted, grant access strictly to verified class/group members with activity logs and revocation capability.

## 8. Children's Data in APIs, Mobile, and Distributed Systems

Multi-service architectures frequently generate copies: mobile apps, API gateways, profile services, learning systems, analytics, queues, emails, push, and backups. UI protections fail if backends and recipients still hold excess data.

```mermaid
flowchart LR
    A[Child / Representative] --> B[Learning app]
    B --> C[Access-controlled API]
    C --> D[Minimal profile]
    C --> E[Learning progress]
    C --> F[Neutral notifications]
    E --> G[Aggregated analytics]
    H[Rights and data requests] --> C
    H --> E
    H --> F
    D --> I[Retention / deletion policy]
    E --> I
    F --> I
```

### Example API Privacy Contract

The specification below is **illustrative YAML** describing privacy constraints in API docs, not a self-enforcing standard OpenAPI schema:

```yaml
operation: GET /v1/me/learning-progress
owner: learning-service
purpose_code: show_own_learning_progress
subject_category: child_user
subject_binding: authenticated_account
allowed_response_fields:
  - lesson_id
  - completion_state
  - progress_percentage
disallowed_response_fields:
  - legal_name
  - precise_location
  - guardian_contact
  - private_teacher_notes
authorization:
  require_authenticated_session: true
  require_object_level_access: true
default_visibility: private
audit_policy: minimal_metadata_only
retention_policy_ref: LEARNING-PROGRESS-RETENTION
```

Values such as `LEARNING-PROGRESS-RETENTION` must reference approved policies. At runtime, services still must verify subject and current permissions; a `subject_binding` line in YAML does not automatically enforce security.

### Safer Payload Example

When a child completes a lesson, an authenticated internal screen can show:

```json
{
  "lessonId": "lesson-12",
  "completionState": "completed",
  "progressPercentage": 100
}
```

Meanwhile, a push notification sent to the device might simply say "You have a new update in the app," since lock screens can be seen by others. Avoid placing real names, scores, personal remarks, or health conditions in default titles/bodies. A reference ID in a push does not replace authorization checks when opening the app.

## 9. Child and Representative Rights Across the Data Lifecycle

Systems must maintain workflows enabling authorized individuals to make requests under applicable law, such as knowing what data is processed, requesting access, correcting inaccurate info, withdrawing consent where applicable, objecting/restricting processing within legal bounds, and requesting deletion when eligible.

### Receiving and Verifying Requests

1. **Accessible intake:** offer in-app channels and support contacts for children/representatives; use age-appropriate explanations.
2. **Verify requester:** confirm they hold authority over the relevant data without demanding unnecessary documents or extra data.
3. **Determine scope:** info categories, receiving systems, purposes, timing, and sharing relationships.
4. **Assess rights and exceptions:** apply current rules on deletion, mandatory retention, safety protection, or rights/interests of other subjects.
5. **Execute consistently:** update primary databases, indexes, caches, managed copies, and notify necessary recipients per rules/agreements.
6. **Evidenced response:** explain processed actions, valid limits, and escalation channels when needed.

Faulty verification can cause **data exposure to unauthorized people**. For instance, someone claiming to be a parent must not read a child's records simply using name, grade, and DOB easily found on social media.

### Developmental Transitions and Representative Changes

Data collected when a user was young should not automatically continue serving every purpose after they grow up. Maintain policies managing age-group transitions, account self-management, representative viewing rights, and stage-specific data/processing conditions. Previously granted permissions must be re-evaluated when legal status or representative relationships change.

For example, when a user reaches a statutory age recognized for certain decisions, the system may need to update permissions or re-gather suitable choices for optional purposes. **Do not infer age milestones or rights transitions** from a single generic engineering rule; verify legal policy per market.

## 10. Retention, Deletion, and Preventing Off-Purpose Reuse

No single retention period fits all children's data. Registration records, lessons, security logs, support records, uploaded photos, notification routing data, and authority evidence may carry different purposes and retention rules.

| Data Store | Questions to Resolve |
|---|---|
| **Student profiles** | Which fields must remain to deliver the service? What happens upon account closure or school transfer? |
| **Assignments and scores** | Are there educational retention obligations? Who retains access after course completion? |
| **Photos, video, audio** | Is storing raw media truly needed? Once an activity ends, how are copies and viewing rights handled? |
| **Analytics and inferred data** | When analytical purposes finish, can data be genuinely deleted/anonymized? |
| **Queues, caches, logs, backups** | Does data reside in secondary stores? Do expiration, deletion, and restore workflows resurrect handled records? |
| **Third-party services** | How do agreements compel recipients to execute deletion/correction and furnish proof? |

**Pseudonymization is not deletion; hiding names does not guarantee anonymity.** If a record can still link back to a child via keys, other IDs, or auxiliary data, it must still be evaluated and protected accordingly. Genuine anonymization requires assessing re-identification capacity given context and current technology.

When deleting upon valid request, prevent **restored backup copies** from being used contrary to the handling decision; apply technical measures and recovery processes aligned with retention requirements, system capabilities, and applicable rules. Never promise "instant deletion across all systems" without verifying real processing timelines.

## 11. Analytics, AI, and Profiling Children

Apps may want to predict "learning aptitude," "decline risk," or "focus level" to recommend materials. Such predictions are easily mistaken for objective evaluations of a child even when flawed due to sparse data, missing context, or model bias.

Before deploying analytics/AI involving children, clarify:

- **Purpose:** which problem beneficial to the child does the model solve, or does it mainly optimize attention, ads, and screen time?
- **Data and inference:** which fields train, analyze, and score; are specially sensitive data or inferable traits involved?
- **Reliability and bias:** do outcomes disproportionately disadvantage groups, access conditions, or circumstances of children?
- **Impact severity:** does the model merely suggest lessons or could it exclude the child from opportunities, stigmatize, or induce excessive surveillance?
- **Controls:** who can view/correct results; is there proper human oversight, feedback channels, and mechanisms to address wrong conclusions?
- **Processors and reuse:** is data sent to external model platforms or used to train for other purposes?
- **Retention:** do training data, embeddings, prompt logs, outputs, and copies have aligned lifecycles?

For systems significantly impacting children, in-depth impact assessments, fairness testing, and human review mechanisms may be needed per regulations and context. Never feed a child's private writings, health info, or conversations into third-party AI tools merely because uploading is convenient.

## 12. Scenario-Based Privacy Impact Assessment

A privacy impact assessment (PIA/DPIA under the applicable framework) should occur early, especially for children's data, location, images, health, broad behavioral tracking, multi-party sharing, or high-impact decision-making.

### Analysis Workflow

```mermaid
flowchart TD
    A[Identify service and affected children] --> B[Map data and purposes]
    B --> C[Assess necessity and proportionality]
    C --> D[Analyze risks to children and related people]
    D --> E[Select safeguards and data reduction options]
    E --> F[Assess residual risk and approve]
    F --> G[Test, monitor, update upon changes]
```

A brief analysis table helps design teams turn insights into action:

| Risk | Potential Impact | Mitigations | Required Evidence |
|---|---|---|---|
| Public leaderboard with real names | Embarrassment, bullying, inferring academic performance. | Hidden by default; consider personal progress or aliases when valid. | Viewing-permission and default-UI tests. |
| Cross-class / cross-group access | Unrelated parties view assignments and support info. | Verify teacher–student relation per request, limit data exports. | BOLA/IDOR tests, access-control audits. |
| Over-collecting analytics SDK | Tracks children across apps or shares off-purpose. | Swap SDK / tighten config, restrict IDs and outbound fields, processor contracts. | SDK inventory, traffic inspection, approvals. |
| Photos/videos outlive service termination | Leakage or reuse in unexpected contexts. | Retention policy, download permissions, deletion across copies and recipients. | Deletion logs, storage audit results. |
| AI model mislabeling | Unfair impact on learning options or treatment. | Reduce data, bias testing, human review, feedback and result correction. | Test reports, review procedures. |

**Residual risk must be honestly recognized.** Never declare a system "safe" solely because encryption exists. Encryption does not fix unnecessary collection, overbroad sharing, or harmful analytical outputs.

## 13. Practical Scenario: Student Homework Platform

**Context:** A school wants an app for children to view homework, submit assignments, get feedback, and track progress. The product team proposes collecting date of birth, home address, personal photos, real-time location, scores, and contacts, while enabling public leaderboards and personalized ads to "motivate learning."

**Step 1 – Separate purposes:** To view and submit homework, the service may need an internal student ID, class info, submissions, and relevant teacher permissions. Continuous location, contacts, and personalized ads are not inherently necessary.

**Step 2 – Minimize data and defaults:** Use internal student codes and suitable display names; keep academic results private; keep public leaderboards disabled by default. Push notifications carry only generic reminders.

**Step 3 – Roles and relationships:** Children see their own data; assigned teachers see work-related data; valid representatives exercise rights within defined scope. Every API verifies object and relationship, not just role.

**Step 4 – Processing conditions and transparency:** Separate data required to deliver functionality from optional choices; evaluate child and representative participation requirements under rules; explain clearly and provide details to responsible parties.

**Step 5 – Retention and partners:** Define lifecycles for profiles, submissions, logs, photos, and copies; review analytics SDKs, cloud providers, and notification services; strip unnecessary collection flows.

**Step 6 – Pre-release verification:** Test cross-student access, logout/account switching, lock-screen data, payload leaks in logs, view/edit/delete request flows, and default privacy settings.

A better approach is **personalized learning using genuinely needed data**, with clear access controls and lifecycles, instead of turning every study interaction into continuous tracking data.

## 14. Implementation and Self-Audit Checklist

- [ ] Identified whether the product or feature involves children as data subjects, even when adults create accounts.
- [ ] Maintained an inventory of source data, inferred data, SDKs, copies, and recipients; indirectly linkable data examined.
- [ ] Each data group has a purpose, processing condition, owner, and necessity justification.
- [ ] Identified legal requirements by market, age, and child/representative roles; process exists to review edge cases.
- [ ] Transparent, age-appropriate UI; no coercive designs forcing sharing.
- [ ] Privacy-protective defaults; profiles, locations, photos, or results are not made public automatically.
- [ ] APIs verify role **and** per-object relationship; export controls and processor governance exist.
- [ ] Sensitive child info excluded from push alerts, URLs, logs, analytics, or test environments unnecessarily.
- [ ] Mechanisms exist to verify and process requests from valid authorities, including access, correction, choice withdrawal, and eligible deletion.
- [ ] All copies in caches, queues, backups, devices, and vendors carry equivalent retention, deletion, or control policies.
- [ ] Reviewed AI, profiling, behavioral advertising, and inferred-data risks prior to launch.
- [ ] Impact assessment, misauthorization testing, processing records, and re-review plans upon feature changes in place.

### Review Questions

1. Why can device IDs and click histories still be children's personal data even without real names?
2. Does a parent/representative creating a child's account automatically allow the app to use that data for advertising?
3. When designing a learning app, what data may be needed to return graded work, and what data must be questioned for necessity?
4. Beyond the "teacher" role, what relationships must teacher authorization verify?
5. If data is deleted from the primary database yet remains in SDKs, caches, queues, and backups, what risks persist?
6. Why must an "AI ability prediction" label be treated as a distinct high-risk data processing activity?

Children's personal data must be protected through concrete design decisions from the outset: **collect only for clear purposes, minimize data and sharing, provide controls suited to children/representatives, protect access rights, manage retention and deletion**, and test real-world impact throughout the product lifecycle. Strong protection not only lowers immediate breach risks, but also prevents childhood digital footprints from causing long-term harm to the child.
