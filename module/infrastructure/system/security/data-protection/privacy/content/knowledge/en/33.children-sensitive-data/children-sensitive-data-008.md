# Minimizing Collection of Sensitive Data

Learning apps, healthcare tools, entertainment platforms, and family services may process children's data: names, ages, academic performance, location, photos, voice, health info, or usage behavior. Once collected, data can be copied into analytics platforms, staff devices, backups, or technology partners. Protecting data afterwards becomes far harder and costlier than **not collecting unnecessary data in the first place**.

This lesson belongs to the **Children and Sensitive Data** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. Its content applies **Privacy by Design** across the personal data lifecycle: purpose specification, collection minimization, transparent notice, designing data subject rights, sharing controls, retention and deletion, and privacy impact assessments when processing carries high risk.

After this lesson, learners can:

- Explain why children's data requires heightened caution when assessing collection necessity.
- Distinguish **do not collect**, **collect at lower granularity**, **collect conditionally**, and **collect when genuinely necessary**.
- Apply minimization principles across forms, cameras, location, SDKs, logs, analytics, AI models, and inferred data.
- Design a workflow justifying necessity for every field, evaluating less intrusive alternatives, and bounding information lifecycles.
- Test collection, retention, sharing, and deletion flows, including data paths invisible in the user interface.

## 1. Why Does "Collecting Less" Matter Especially for Children?

Children may not grasp the long-term consequences of sharing information, are more susceptible to interface nudges, and have less capacity to control data during certain developmental stages. Data collected in childhood can also persist or generate inferences about a person many years later.

Risks do not stem solely from profiles containing full names. For instance:

- Precise location and school commute times can expose travel routes or frequently visited places.
- Learning-support or healthcare records can reveal medical conditions, disabilities, or family situations.
- Voice recordings, face photos, and device fingerprints can create opportunities for identification or tracking.
- Interaction histories in an app can be used to infer interests, emotions, or vulnerabilities.
- Stable identifiers without names can still link activities over long periods.

**Data minimization** means processing only data that is **adequate, relevant, and limited to what is necessary** for a specific, explainable, and authorized purpose. Never base collection on maximum technical capability, wanting to "save it for later," or analyst convenience.

Note: the term **"child,"** categories considered **sensitive**, processing conditions, and parental/guardian representation or consent mechanisms vary across countries, service types, and age groups. In real deployments, verify exact applicable regulations; examples here serve as design guidance, not universal legal conclusions.

## 2. Sensitive Data Can Be Direct, Indirect, or Inferred

Product teams often flag only fields like ID numbers or medical diagnoses as sensitive. For children, that view is too narrow: non-directly-identifying info can still cause major impact when combined or used off-purpose.

| Data Category | Examples | Why Careful Review Is Needed |
| --- | --- | --- |
| Direct identifiers | Full name, home address, contact number, ID documents, identifiable photos | Can identify, contact, or physically locate the child |
| Age, date of birth | Day/month/year of birth, exact age, grade | Aids identification when combined with school, area, or other data |
| Location and schedules | Continuous GPS, home/school coordinates, shuttle schedule | Reveals movements, habits, and where the child is present |
| Health and support needs | Diagnoses, medications, disability status, individual support plans | Can lead to stigma, discrimination, or safety risks |
| Biometrics and multimedia | Face, voice, photos, videos, biometric recognition data | Contains hard-to-change identifiers; recordings may capture bystanders |
| Family and social circumstances | Guardian lists, income, family issues, reports of abuse | Can affect safety, dignity, and family relationships |
| Behavior, interactions, and inference | View history, searches, reactions, mood ratings, "risk" scores | Builds long-term profiles or draws flawed conclusions about the child |
| Linkable technical data | IP, device ID, ad ID, cookies, stable tokens, behavioral logs | Enables tracking and joining records across multiple sources |

Classification must evaluate **context and consequences of exposure/misuse**, not just database column names. A voice clip recorded for pronunciation practice still captures a child's voice even before any biometric recognition is applied; protection must weigh purpose, recipients, storage, and reuse potential.

### Small Details Can Become Sensitive When Joined

Consider a report listing "6th grader, School X, District Y, enrolled in Health Support Program Z." If that cohort has only one student, someone with outside knowledge can identify the child even without names in the table. Therefore, **removing names does not equal anonymizing data**. Using pseudonymous IDs, hashes, or stable random IDs does not eliminate linkability either.

## 3. Four Decision Tiers Before Every Data Field

Instead of asking "can we collect this data?", analyze in priority order:

| Decision | When to Apply | Example |
| --- | --- | --- |
| **Do not collect** | No clear purpose, or feature works fine without the field | Do not ask family income to create a basic math-learning account |
| **Collect less detail** | Only a general trait is needed, not an exact value | Appropriate age bracket instead of full DOB when sufficient for requirements |
| **Collect only when needed** | Field serves only an action explicitly requested by user | Request camera only when the child picks a photo assignment, not upon app install |
| **Collect minimally with strong safeguards** | Field is genuinely necessary for a valid obligation or feature | Guardian contact details serving a defined safety workflow |

**Not collecting** is the strongest control because non-existent data cannot leak, be inadvertently shared, or require purging across replicas. The remaining tiers require strict bounds on access, retention, recipients, and usage purpose.

Do not let the slogan "less is always better" strip data **genuinely needed to protect safety or fulfill lawful duties**. For example, a service assisting special-needs children may require certain details via a dedicated workflow. Collect **strictly the necessary subset**, isolate access rights, and set proper retention rather than demanding comprehensive medical records from everyone.

## 4. Start from Purpose and Prove Necessity

Before adding a form field or analytics event, the feature owner should specify **the exact decision to be made**, authorized consumers, and why less information cannot suffice.

For instance, a children's math app has these needs:

| Product Question | Minimal Data That May Suffice | Data to Avoid Unless Necessity Is Proven |
| --- | --- | --- |
| Suggest exercises by skill | Current skill level, studied topics | Health records, home address, browsing history |
| Show age-appropriate content | Verified age bracket/tier per applicable mechanism | Permanently stored full date of birth |
| Save learning progress | Access-controlled account code, lesson ID, completion status | Real name, GPS location, contact list |
| Remind guardian about requested activity | Contact channel supplied for that purpose | Entire device contact book, friends' contact info |
| Analyze lesson completion rates | Completion counts by topic and broad time windows | Per-action logs linked to child identity unless strictly needed |
| Assist children facing learning difficulties | Type of accommodation needed, via dedicated controlled process | Full medical records or diagnostic inferences unnecessarily |

A brief decision template per field:

1. **Single purpose or multiple?** If multiple, split decisions and processing bases per purpose.
2. **Who requested the feature?** Child, guardian, school, or competent authority? Is the requester's authority verified?
3. **Can the feature run without this field?** Try alternative designs before adding collection prompts.
4. **Can lower-granularity data substitute?** Age brackets, boolean states, reference codes, aggregated counts.
5. **Must it be stored or only checked once?** A check might retain only the **outcome** or minimal proof instead of full input documents, depending on audit/legal rules.
6. **Who will view the data?** Support staff, teachers, analysts, guardians, processing vendors, or ad partners?
7. **How long must it be kept?** One session, one course, statutory term, or specific processing event?
8. **If leaked or misinferred, what harm could the child face?** Assess psychological, safety, and long-term opportunity impacts.

If a field's contribution to an authorized purpose cannot be explained, **remove it from the design** or pause rollout until clarified.

## 5. Age and Age Verification: Capture Only Enough for the Decision

Many services need to know a user's age group to apply content modes, access controls, consent mechanisms, or representative workflows. However, **needing an age tier does not automatically mean storing exact date of birth**.

Design options to consider:

- **Appropriate age band:** store only the group label needed for content or experience if that satisfies real age requirements.
- **Eligibility outcome:** retain threshold-met status and minimal verification trace where rules permit, rather than keeping document scans.
- **Isolate verification workflows:** sensitive inputs are processed only by authorized components and purged/restricted post-completion per obligations.
- **Handle boundary cases:** if a legal rule hinges on exact age on a specific date, broad brackets may not suffice; choose suitable assurance without over-collecting.
- **Do not incentivize lying:** build a child-protective flow; never push users to fake birthdates to reach basic functions.

**Distinguish self-declared age, estimated age, and verified age.** Each carries distinct reliability and risks. An age-estimation model running on face photos or voice can introduce greater risk than the original requirement and should not be treated as a default minimal solution.

Age thresholds defining who is a child, who can validly consent, and when a representative is required **depend on law and context**. Never hardcode one global numeric age threshold across all markets.

## 6. Device Permissions: Camera, Microphone, Location, and Contacts

OS permissions are useful checkpoints, yet **a user granting permission does not make every subsequent collection proper**. Apps must still limit purpose, data scope, and duration.

| Permission / Source | Valid Need in a Feature | Less Intrusive Design |
| --- | --- | --- |
| Camera | Photograph homework when child chooses photo submission | Open camera only during action; allow picking existing photo; no continuous recording |
| Microphone | Record short pronunciation practice on request | Record short clips only; process on-device if viable; delete on clear schedule |
| Location | Show nearby services when genuinely needed | Allow manual area selection; use approximate location; no background tracking |
| Contacts | Invite selected person to an approved group | Manual entry or single-contact picker instead of uploading whole address book |
| Photo library | Submit one illustrative file for a lesson | Use limited photo/file picker; avoid requesting full library read permission |
| Sensors / device IDs | Ensure operations, prevent abuse for defined purpose | Limit technical fields and lifespan; do not mint persistent profiling IDs |

Permission prompts should appear **just-in-time when the feature needs them** using clear language. If declined, offer alternatives whenever possible. Never make an optional permission a gate to keep using the entire service.

### Do Not Treat Whole Multimedia Files as Harmless Single Fields

Submitted homework photos can contain school names, bystanders' faces, uniforms, or location details. Files may carry time and GPS metadata. Audio clips may pick up background voices. Before storing or forwarding to third parties, consider cropping needed regions, stripping unneeded metadata, processing on-device, or keeping only purpose-fit outcomes.

## 7. Analytics, Advertising, and Inferred Data

A child's device or account emits many events: opening lessons, tapping buttons, wrong answers, watch time, online hours, feature trials. Attaching a stable ID to every event and broadcasting to multiple SDKs lets a product build a **highly detailed behavioral history** without ever asking a single private question.

### 7.1. Frame Questions Around Decisions Needed

If the product team only needs to spot overly hard lessons, aggregate **completion counts or error rates** by lesson and time window, checking small groups before sharing. Retaining multi-year clickstreams tied to an individual child is rarely needed.

| Goal | Over-Collection | Data-Minimizing Option |
| --- | --- | --- |
| Spot lessons with high drop-off | Every click, IP, location, device ID, child name, millisecond timestamp | Completion/drop-off metrics by lesson and stage at suitable granularity |
| Analyze UI effectiveness | Session replay recording whole screen and child inputs | Bounded usability testing, aggregated interaction metrics, mask/strip inputs |
| Recommend lessons | Cross-app tracking and long-term history | Progress/skills needed for recommendations; no secondary reuse |
| Evaluate pronunciation | Store all audio recordings forever | Process on-device or retain briefly if needed; keep feedback metrics only |
| Measure ad conversion | Send child profile or identifiers to ad networks | Evaluate removing sharing entirely; use only permitted, maximally minimized methods |

### 7.2. Inferred Data Also Requires Governance

Models can generate labels like "easily distracted," "dropout risk," or "needs emotional support" from behavior. Labels derived from non-sensitive inputs can still **create sensitive impacts** on a child. Never infer, save, or share such labels merely because a model can predict them.

Before generating inferences, clarify necessity, processing basis, reliability, consequences of misprediction, authorized viewers, and review/correction mechanisms where suitable. Avoid feeding automated conclusions into consequential decisions about children without proper governance and risk assessment.

### 7.3. Minimize Right at the Collection Point

~~~mermaid
flowchart LR
    A[Child performs learning activity] --> B[App component]
    B --> C{Which info is genuinely needed?}
    C -->|Save progress| D[Access-controlled learning record]
    C -->|Measure quality| E[Aggregate metrics at suitable granularity]
    C -->|Not needed| F[Do not emit event / strip at source]
    D --> G[Manage retention and deletion]
    E --> H[Check small groups and sharing scope]
~~~

A "counts-only" report can still expose individuals if cohorts are tiny, tables overlap, or repeated queries isolate one child. Reducing granularity, restricting queries, and assessing risks prior to release remain essential. Pseudonymized data **is not inherently anonymous**, and merely adding random noise does not automatically provide Differential Privacy guarantees.

## 8. Forms and Defaults: Do Not Collect "Just in Case Later"

Signup forms tend to accumulate fields with each new feature. Better design **evaluates every field individually** and proactively drops unnecessary ones.

For instance, a reading-app signup might need an account ID and reading tier. Asking additionally for legal name, school, face photo, home address, health info, or guardian occupation requires a dedicated purpose and protection plan for each field.

### Interface Principles

1. **Prefer optional fields when truly appropriate:** core features remain usable if optional fields are left blank.
2. **Avoid overly broad defaults:** never pre-check partner sharing or profiling when separate choice is required.
3. **Explain just-in-time:** explain why a field is needed, who receives it, retention duration, and whether alternatives exist.
4. **Child-appropriate language:** short, clear sentences avoiding confusing jargon; notify guardians when required by applicable rules.
5. **No deceptive UI:** avoid tiny decline buttons, forced questions, or pressuring messages to extract extra data.
6. **No hidden bypasses:** data hidden from a form yet silently harvested by an SDK must be evaluated just like directly asked fields.

Obtaining **consent** from an authorized party, where needed, does not prove the collected data is minimal. Verify necessity and purpose limits **before** designing permission prompts.

## 9. Separating Roles, Purposes, and Data Genuinely Needed for Sharing

In products serving children, multiple actors participate: children, guardians, teachers, support specialists, operations staff, storage vendors, or analytics platforms. They do not all need the same record.

| Role | Info Potentially Needed | Info to Restrict |
| --- | --- | --- |
| Learning child | Lessons, progress scores, session preferences | Other users' profiles, internal notes, and sensitive inferences |
| Authorized guardian | Info needed to manage support and contextual rights | Unrelated data or details kept confidential to protect the child per rules |
| Assigned teacher / support specialist | Progress or accommodation needs required for duties | Full medical history, family details, or unrelated location |
| Analyst | Aggregated metrics aligned with product/research goals | Record-level data, stable identifiers, or unneeded inferences |
| Tech partner | Strictly minimal data to deliver contracted service | Access to full profiles, data for independent advertising |
| Operations staff | Strictly technical parameters and incident status needed | Study contents, private messages, or child health info |

**Guardian rights and child privacy do not always span the exact same absolute scope.** Depending on age, rules, service type, and real safety, establish workflows deciding who accesses what. Never blindly grant sensitive notes to anyone claiming parent status; nor arbitrarily block valid representatives from exercising statutory rights.

Technical controls include **role- and purpose-based authorization**, isolating sensitive domains, auditing necessary access, and APIs returning only recipient-appropriate fields. Encryption in transit/at rest supports protection yet never replaces decryption controls and access governance.

## 10. End-to-End Example: Learning App with Personal Support

Suppose a student reading app has three requirements:

- Save progress so students resume yesterday's lesson.
- Recommend practice matching skill levels.
- Enable assigned staff to provide special accommodations when a family or school properly requests it.

### Over-Collecting Design

An early draft planned to collect full name, date of birth, school name, home address, location history, face photo, every session's voice audio, medical diagnoses, and all screen taps, forwarding everything to analytics.

This design has multiple flaws: far broader data than saving progress requires; sensitive fields collected from every child even though few need accommodations; identity and behavior leaking into analytics; surging costs for deletion and access control.

### Per-Function Design

| Function | Recommended Minimal Data | Access and Retention |
| --- | --- | --- |
| Save progress | Access-controlled profile ID, lesson ID, completion state, skill level | Account holder and authorized parties only; kept while delivering feature |
| Content grouping | Skill/age tier instead of full DOB if sufficient | Restricted readers and review on stage transitions |
| Pronunciation practice | Audio clip of practice phrase when child actively triggers | Prefer on-device processing if viable; if sent to server, store only long enough for feedback |
| Special accommodations | Type of learning adjustment needed, via dedicated workflow | Assigned specialist/staff only; never shared with analytics by default |
| Quality statistics | Aggregated completions and error metrics | Small-group checks; no names or per-action logs |

### Minimal Progress Record

The JSON below shows **illustrative** data, not a complete production identity design:

~~~json
{
  "progress_ref": "progress-demo-042",
  "lesson_id": "reading-lesson-03",
  "skill_level": "level-b",
  "completion_state": "completed"
}
~~~

The `progress_ref` field can still link to a child in the system, so protect it as identifiable data. Avoid stuffing email, address, health info, or audio clips into a progress object "just to be handy later."

For accommodations, storing a preference like "needs large-text UI" instead of detailed medical diagnoses may suffice **if** that meets safe service delivery. Where specific health data is strictly required, enforce a dedicated purpose, restricted readers, retention limit, and privacy impact assessment; never assume all cases reduce to a generic tag.

## 11. Enforcing Minimization in APIs, Storage, and Logs

Paper policies fail if servers still return full records to clients or logging middleware dumps entire requests. Design **server-side field allowlists** and validate data contracts.

### 11.1. Python Example: Building Progress Records with an Allowlist

~~~python
def build_progress_record(
    authenticated_progress_ref: str,
    lesson_id: str,
    skill_level: str,
    completion_state: str,
) -> dict:
    """Example: construct strictly the fields needed to save progress."""
    allowed_states = {"started", "in_progress", "completed"}
    if completion_state not in allowed_states:
        raise ValueError("Invalid completion state")

    return {
        "progress_ref": authenticated_progress_ref,
        "lesson_id": lesson_id,
        "skill_level": skill_level,
        "completion_state": completion_state,
    }


def test_progress_record_excludes_sensitive_extras():
    # Fields outside the purpose must never enter the record.
    source = {
        "lesson_id": "reading-lesson-03",
        "skill_level": "level-b",
        "completion_state": "completed",
        "date_of_birth": "CHILD_DOB_CANARY",
        "health_note": "PRIVATE_HEALTH_CANARY",
        "precise_location": "GPS_CANARY",
    }

    result = build_progress_record(
        authenticated_progress_ref="progress-demo-042",
        lesson_id=source["lesson_id"],
        skill_level=source["skill_level"],
        completion_state=source["completion_state"],
    )

    assert set(result) == {
        "progress_ref",
        "lesson_id",
        "skill_level",
        "completion_state",
    }
    assert "health_note" not in result
    assert "date_of_birth" not in result
    assert "precise_location" not in result
~~~

**Limitations:** this illustrates field allowlisting, not a full secure API. In real systems, `authenticated_progress_ref` **must be resolved and authorized server-side**, never trusting an arbitrary client-supplied ID. Validate `lesson_id` scope, normalize and bound input sizes, validate schemas, secure storage, and avoid logging excess source inputs. Even an allowlisted field name can be abused to hold sensitive text.

### 11.2. Inspect Data "Hidden" from the UI Too

Audit API requests/responses, headers, query strings, message queues, event payloads, crash reports, telemetry, caches, databases, and CSV exports. Hiding a field in the UI does not strip it from network payloads. Hashing names or emails does not automatically anonymize data either.

For analytics SDKs, advertising, or external AI services, verify live outbound payloads, independent vendor purposes, recipient scope, and sharing obligations under applicable rules. Never treat a tool as "necessary" simply because its SDK came bundled in the app.

## 12. Retention, Deletion, and Limiting Secondary Use

Minimizing collection must pair with **minimizing retention** and **minimizing sprawl**. If data is needed only to process one request, do not keep it indefinitely or replicate it into purposeless reports.

| Data | Retention Principle | Required Controls |
| --- | --- | --- |
| Temporary input during a lesson | Keep only until processing finishes unless user requests feature storage | Purge caches and temp files; avoid logging raw inputs |
| Learning progress | While genuinely serving account/curriculum and related obligations | Account-scoped access; delete or export upon valid request |
| Submitted photos / audio | Keep only long enough for grading/feedback within noticed scope | Block reuse for model training absent valid purpose/basis |
| Special accommodation data | Dedicated retention and conditions per support need or obligation | Strict access control; review when support need ends |
| Technical logs | Minimum needed for operations and incident detection | Omit sensitive data unless needed; limit viewers and duration |
| Backups and copies | Defined expiration and recovery workflows | Control data resurrection post-restore, expiry schedules, and access |
| Aggregated metrics | Suitable granularity for long-term use once risks are assessed | Test small-group inference and cross-source joinability |

### Upon Data Rights Requests

Depending on rules, children and/or valid representatives may request access, correction, deletion, processing restriction, or other rights. Systems must know where data resides: primary records, user devices, caches, background jobs, partners, analytics copies, and backups. A deletion request is incomplete if only one row in the primary database is deleted.

Where legal or safety obligations mandate retention, explain and bound the exception scope appropriately. Avoid promising instant deletion across all copies if asynchronous backups or external recipients exist.

## 13. Expanding Risk Assessment: When "Less Data" Still Isn't Enough

Collecting fewer fields does not guarantee low impact. One high-sensitivity value or wrong inference can still cause harm. Assess:

- **Data nature:** health, family circumstances, location, biometrics, or behavioral profiles.
- **Subject group:** age, comprehension and control, vulnerable status, school or clinical setting.
- **Purpose and necessity:** core service, safety support, performance grading, or commercial profiling.
- **Access / sharing scope:** internal staff, authorized guardians, teachers, specialists, partners, or public.
- **Consequences:** safety loss, stigma, misjudged ability, reputational damage, or long-term opportunity harm.
- **Combinability:** external data, historical records, stable IDs, small groups, or inference models raising identifiability.
- **Duration and scale:** number of children, data sources, retention length, number of consumers or partners.

If processing presents high risk, conduct a **privacy impact assessment (DPIA or equivalent mechanism)** under applicable rules and processes. Assessments should drive concrete actions: dropping fields, narrowing audiences, changing architecture, adding safeguards, or halting a processing purpose.

### Note on Using AI

Never feed voice clips, photos, study writings, or child profiles into AI/ML services merely to boost model quality. Define purpose, processing rights, sharing conditions, storage behavior, and whether vendors reuse data for their own purposes. Where possible, consider on-device processing, stripping unneeded IDs, lowering granularity, synthetic test data, and guarding against training-data memorization.

## 14. Product, Engineering, and Privacy Collaboration Workflow

Feature changes involving children should pass these checkpoints:

~~~mermaid
flowchart TD
    A[Feature proposal] --> B[Define purpose and users]
    B --> C[List planned fields and data flows]
    C --> D{Can any fields be dropped or reduced?}
    D -- Yes --> E[Redesign forms, APIs, events, and SDKs]
    E --> C
    D -- No --> F[Assess basis, rights, risks, and retention]
    F --> G[Design access control, sharing, and deletion]
    G --> H[End-to-end test with synthetic data]
    H --> I{Any off-purpose collection?}
    I -- Yes --> E
    I -- No --> J[Approve, deploy, and monitor changes]
~~~

Assign clear responsibilities:

| Role | Practical Accountability |
| --- | --- |
| Product owner | Justify purpose and feature value; select minimal data tier |
| UX / content | Design understandable forms, notices, and choices suited to age/representatives |
| Application engineering | Implement field allowlists, minimize device permissions, limit caches, secure APIs and logs |
| Data / analytics | Request only metrics needed for goals; limit IDs and test small-group inference |
| Security and privacy | Risk classification, impact assessments, access controls, sharing, requests, and compliance duties |
| Operations / support | Enforce retention/deletion schedules, handle subject requests, spot excess data flows |

Document decisions: **data fields, purpose, rationale against further reduction, recipients, retention, owner, tests, and re-assessment triggers**. Whenever purposes shift, SDKs are added, new markets open, or new partners receive data, re-review prior decisions.

## 15. Sensitive Data Minimization Test Matrix

Tests should use **synthetic canary data** in authorized environments. Never use real children's data merely to prove an app can leak it.

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| MIN-01 | Basic signup without exact DOB when unneeded | Registration follows appropriate age flow without forcing excess fields |
| MIN-02 | Skip an optional field | Features independent of that field still function |
| MIN-03 | Open lesson not needing camera/microphone | No camera/mic permissions requested or data captured |
| MIN-04 | Deny location permission when feature doesn't truly need it | GPS-free alternative works; no covert coordinate transmission |
| MIN-05 | Submit homework photo | Only selected file enters pipeline; excess metadata handled per design |
| MIN-06 | Emit lesson completion event | Payload matches allowlist; no DOB, address, health notes, or canary strings |
| MIN-07 | Toggle analytics or ad SDKs | Operates strictly within allowed scope; collects no off-purpose child data |
| MIN-08 | Unauthorized staff tries reading accommodation record | API denies; error responses and logs leak no info |
| MIN-09 | Child/valid representative requests deletion | Related data located and processed across source, caches, copies, and partners per scope |
| MIN-10 | Generate class/school report | Protections against small-group and identifying slices applied |
| MIN-11 | Add new field to user model | Existing events, APIs, and exports do not automatically emit the new field |
| MIN-12 | Network error, retry, or crash occurs | Logs, crash reports, and queues omit sensitive info or raw payloads |
| MIN-13 | Enable special accommodation feature | Collects only task-specific info; isolates permissions and retention from general profile |
| MIN-14 | Change SDK, analytics purpose, or vendor | Fields, recipients, and permissions reviewed prior to release |
| MIN-15 | Process content with AI model | No child data sent to unassessed processors or outside permitted scope |

### Sample Test Case

**Given:** a test account with a synthetic profile and a `health_note` field containing `"PRIVATE_CHILD_CANARY_042"`.  
**When:** the user only completes a reading lesson and the system emits a completion event.  
**Then:** the API and analytics event contain strictly fields from the progress contract; **no** `health_note`, canary string, or inferred attribute appears. Logs, traces, queues, exports, and telemetry must also be inspected within the flow scope.

A "canary not found" result proves only that **the marker was not detected at the inspected points**. Combine with schema reviews, purpose checks, indirect-identifier analysis, third-party audits, and error-path inspection; never claim the entire system is anonymous or free of leakage vectors.

## 16. Applied Exercises

**Scenario A – Learning App:** a product team wants to learn which reading comprehension topics are hardest for elementary students. They propose logging every tap, face photo, school, date of birth, legal name, millisecond timestamps, and ad identifiers.

Propose a minimal dataset, explain which fields to drop, and describe how to prevent individual inference from analytics outputs.

*Hint:* measure completion or error metrics by topic at sufficiently large group and granularity levels; no photos, GPS, ad IDs, or health records needed. If individual data is required to compute progress, keep it inside authorized environments and release only risk-assessed reports.

**Scenario B – Student Accommodations:** a school wants visually impaired students to get large-text displays, yet proposes requiring every student to upload a medical certificate. What less intrusive solution meets the need?

*Hint:* font-size selection can usually be offered directly without diagnoses or documents. When a specialized accommodation genuinely requires professional info via a formal process, collect only appropriate fields from the relevant students under separate permissions.

**Scenario C – Third-Party Sharing:** a pronunciation recording app produces grading scores. The AI vendor asks to keep all audio clips indefinitely to improve its general model. What questions must be answered before permitting this?

*Hint:* re-evaluate purpose and necessity, processing basis, voice sensitivity, vendor role, retraining conditions, retention, child/representative rights, and options for on-device processing or keeping only score metrics. Never expand automatically from "grading" to "model training" without proper basis.

## 17. Pre-Release Checklist

- [ ] Inventory lists every data field, specific purpose, owner, and recipients.
- [ ] Unnecessary fields dropped; lower granularity or on-demand collection explored.
- [ ] Age thresholds and representation/consent mechanisms defined per applicable rules, not guessed.
- [ ] Health, location, face, voice, family circumstances, and inferred data separately evaluated.
- [ ] Camera, microphone, location, photo, and contact permissions prompted strictly when needed and narrowly scoped.
- [ ] APIs, events, SDKs, telemetry, logs, and exports enforce allowlists or equivalent controls; no accidental full-profile dumps.
- [ ] Analytics designed around needed metrics, limiting individual histories, stable IDs, and small-group inference risks.
- [ ] AI tools, ads, and partners receive no child data outside approved purposes/bases.
- [ ] Viewing rights for children, representatives, teachers, support staff, and others defined contextually.
- [ ] Forms and notices transparent, plain, and avoid pre-checked defaults forcing extra data sharing.
- [ ] Retention periods, access rights, and deletion workflows cover source data, caches, exports, logs, backups, and recipients.
- [ ] Data subject rights, error correction, and exception handling built in from design.
- [ ] Privacy impact assessment conducted where risk demands, documenting concrete minimization decisions.
- [ ] Automated and end-to-end tests run with synthetic data, including error branches and schema/SDK changes.
- [ ] Data review workflow re-triggers whenever purposes, jurisdictions, AI models, or partners change.

**Key takeaway:** protecting children's privacy starts by asking **"what do we genuinely need to know to deliver this feature?"** Collecting less, more timely, and at lower granularity reduces exposure, tracking, and misuse risks. Data that still must be processed requires transparency, authorization controls, bounded retention, data subject rights support, and commensurate risk assessments.
