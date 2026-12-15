# Clear and Understandable Language

> **Chapter:** Privacy Notices  
> **Learning Scope:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose specification, collection minimization, and transparency to sharing management, retention, deletion, exercising data subject rights, and privacy impact assessment. This lesson focuses on **writing and verifying the language** of privacy notices so readers genuinely understand how data about them is processed.

## Learning Objectives

After this lesson, learners can:

1. Explain what **clear and understandable language** means in a privacy notice and distinguish plain wording from completeness and factual accuracy.
2. Spot vague sentences, unexplained technical jargon, actor-hiding passive voice, absolutes, and unsubstantiated promises.
3. Rewrite personal data processing disclosures using the frame **who – collects/uses which data – for what purpose – shared with whom – kept how long – what users can do**.
4. Design **layered, contextual notices** and wording suited to readers, small screens, assistive technologies, and diverse language needs.
5. Reconcile every claim against **data maps and live systems**, avoiding turning readable text into misinformation.
6. Run comprehension tests and improve content based on evidence rather than authors’ intuition alone.

## 1. Opening Scenario: A Sentence Accurate to Engineers That Fails Learners

An online learning platform wants to explain data collection when learners use its lesson recommendation feature. Engineering proposes:

> “Interaction data is processed by relevant systems for the purposes of improving, optimizing, and personalizing user experience, including but not limited to analyzing operational metrics.”

Learners can read every word yet still have no idea:

- What **interaction data** includes: opened lessons, quiz scores, study time, or mouse movements too?
- Which **relevant systems** are involved, and are external providers included?
- Does **improving experience** mean lesson recommendations, evaluating ability, or advertising?
- Is data tied to their account, and until when is it kept?
- What choices or rights do learners have regarding this activity?

A clearer version, **only if it reflects actual operations**, could be:

> “When you complete a lesson, we record the completed lesson in your account to save progress. If the recommendation feature is used, we may use that progress to suggest the next review lesson. You can view details on data, recipients, and related choices in the Privacy section.”

The new version states actions and purposes more clearly. However, it is **not yet ready to publish as a complete notice**: the organization still must verify processing basis, conditions, recipients, retention, rights, and mandatory disclosures under applicable law.

**Lesson focus:** understandable does not mean omitting critical facts. It means presenting **verified truth** so users can comprehend and act.

## 2. What Does “Clear and Understandable” Mean?

In the context of a **privacy notice**, clear and understandable language enables data subjects to:

1. **Recognize:** know a data processing activity concerning them exists.
2. **Understand:** know data categories, purposes, impacts, and recipients at a meaningful level.
3. **Distinguish:** tell which activities are needed for a feature versus separate purposes or dependent on applicable choices/conditions.
4. **Anticipate:** know how data may further be used, retained, or shared.
5. **Act:** find where to view, correct, manage choices, or submit requests under applicable rights.

Notices need not describe every algorithm detail or server layout. Yet decisions that materially change how personal data is processed **should not be obscured** behind generic wording.

### 2.1. Three Requirements to Meet Simultaneously

| Requirement | Verification Question | What Happens If Missing? |
| --- | --- | --- |
| **Accurate** | Does the wording truly reflect running data, purposes, recipients, and system flows? | Readable text that misleads or makes false promises. |
| **Understandable** | Can intended readers explain in their own words what will happen? | Technically accurate info that fails to aid decisions. |
| **Actionable / Sufficient** | Can readers find choices, rights, and necessary detailed explanations? | Brief text missing critical or mandatory information. |

These three requirements must not be traded off as “shorter equals more transparent.” A sentence like “We respect your privacy” is very short yet describes virtually no processing activity.

### 2.2. Put the Data Subject at the Center

Readers may be learners, parents, employees, customers, first-time users, or someone merely mentioned in another person’s data. They do not necessarily understand words like **telemetry, SDK, pseudonymization, retention, or subprocessor**.

Language should be tested with the exact group needing the information. Never assume all users share the same reading level, language, technical literacy, or device type.

## 3. Ten Principles for Writing Understandable Notices

### 3.1. Use Clear Actors and Verbs

**Hard to understand:**

> “The processing of contact information is carried out to support service communications.”

**Clearer:**

> “We use your email address to send notifications about courses you enrolled in.”

The second sentence tells **who acts, uses what info, and why**. Passive voice is not always wrong, yet when it hides the processing entity, readers struggle to identify accountability.

### 3.2. Choose Verbs Naming Real Actions

Replace abstract phrases with concrete verbs:

| Vague Word / Phrase | Verbs Usable When Factual |
| --- | --- |
| “Appropriately process” | Collect, record, store, send, compare, compute, delete |
| “Enhance experience” | Save progress, organize content, suggest lessons, fix bugs |
| “Leverage data” | Generate reports, count completions, detect unusual logins |
| “Share with relevant partners” | Send recipient address to email provider to deliver notices |
| “Manage information” | Display profile, allow editing, reconcile account status |

Change wording **only after understanding the data flow**. Do not replace “process” with “store” if the system also uses the data for inference or sharing.

### 3.3. Each Sentence Should Explain One Main Idea

A long sentence packed with clauses, exceptions, and commas leaves readers unsure which condition applies to which activity.

**Before:**

> “We may collect and use provided or automatically generated information to operate, analyze, ensure safety, personalize, and conduct related activities for an appropriate duration, unless otherwise regulated.”

**After — split by purpose for further review:**

> “You provide an email when creating an account. We use email to operate your account and send appropriate service notices.”
>
> “When you study, the system records completed lessons to save progress.”
>
> “The system may record necessary sign-in signals to detect unusual access.”

After splitting sentences, the organization still must add or link to info on processing basis, data, recipients, retention, and rights per applicable requirements. Splitting sentences **does not validate** the described activities.

### 3.4. Name Specific Data

“User information” could mean email, phone number, device ID, IP, quiz scores, chat content, or location data. Specificity should let readers picture what is involved.

Example:

> “We record the lessons you complete and completion timestamps to display learning progress.”

When illustrating a data category, use **representative examples** and link to a full list when needed. Never use “for example” to hide a qualitatively different data type, like precise location or health data.

### 3.5. State Purposes Understandable by Outcome

Users understand “suggest review lessons based on progress” better than “optimize service quality.” When one dataset serves multiple purposes, **separate meaningful purposes** instead of bundling everything under one vague label.

### 3.6. Distinguish What Happens, What May Happen, and What Is Under Evaluation

Three phrasings are not equivalent:

- **Deployed:** “The system records a completed lesson when you click Complete.”
- **Feature-dependent:** “When you turn on feature X, the app uses data Y to perform Z.”
- **Not yet deployed:** “We are evaluating feature X.” — must never be presented as an existing flow or definite promise.

“May” should not be used to dodge describing an activity **actually occurring**. If data is always sent to recipient A, saying “may share with certain partners” can be insufficiently clear.

### 3.7. Avoid Absolutes Without Evidence

Words like **“always,” “never,” “all,” “100%,” “permanently,” “immediately”** require evidence matching the scope of the claim.

For instance, deleting a profile in the primary database does not prove logs, caches, queues, backups, or copies at partners vanish immediately. Describe **real processes, scope, and conditions**, rather than promising unverified claims.

### 3.8. Use Technical Terms Only When Necessary and Explain Immediately

If “cookie,” “SDK,” “inferred data,” or “backup” must appear, explain them in everyday language on first mention. Advanced details can go into a supplemental layer.

### 3.9. Write How to Exercise Rights Using Action Verbs

Readers need to know “open Settings → Account Info to edit your name” or “submit a request via our published contact channel,” rather than seeing only “We guarantee your rights.”

Paths, button labels, and contact channels must **exist and work**. Never invent an email address or URL while drafting if the product has not confirmed it.

### 3.10. Preserve Both Legal Meaning and Readability

Simplifying does not mean dropping important conditions. For example, “You can delete all data at any time” can be false if a right carries conditions or valid retention duties apply. Explain **request paths, scope, conditions, and exceptions** at a level suited to applicable law.

## 4. Basic Sentence Frame: Who – Data – Purpose – Recipients – Lifecycle – Action

When drafting a notice paragraph, walk through six questions:

| Element | Writer’s Question | Example Needing Verification |
| --- | --- | --- |
| **Who?** | Which unit processes or is responsible? | Learning platform operator |
| **What data?** | Which fields or signals are used? | Email; lesson completion status |
| **Why?** | Specific business purpose? | Create account; save progress; send course notices |
| **Who receives?** | Which services, staff, or external parties receive it? | Email delivery provider receives info needed to send |
| **How long?** | Retention period or criteria; any copies? | Per organization-defined and verified duration/criteria |
| **What can I do?** | Rights, choices, and channels under applicable conditions? | View/edit profile; locate channel for data requests |

There is no need to cram all six elements into **a single sentence**. Layered notices can show key facts right at interaction time and link to details. What matters is that overall disclosures **neither omit nor contradict**.

### 4.1. Activity Description Paragraph Template

> “When [event occurs], [entity/system] uses [specific data] to [purpose]. [Relevant recipients] receive [data scope] for [task], if applicable. Information on [retention, rights/choices] is provided at [real channel].”

Square brackets here are **slots needing verification and real data**, not text publishable verbatim. A sentence can be technically accurate yet still omit processing basis or disclosure duties under applicable law.

### 4.2. Avoid Mixing Different Purposes in One Sentence

For example, the same email might be used to:

1. Create and administer an account.
2. Send essential notifications about courses.
3. Send marketing info for other products, if permitted and meeting related conditions.

Writing only “We use email to contact you” leaves readers unsure **which type of contact**, what basis/conditions, and what choices apply to each activity.

## 5. Accurate Wording for Provided, Observed, and Inferred Data

Users usually see info they type, yet may not realize the system records extra events or derives new conclusions.

| Data Source | Overly Generic | Clearer Wording for Review |
| --- | --- | --- |
| **User-provided** | “Your registration info” | “Display name and email you enter when creating an account” |
| **System-observed** | “Activity data” | “Lessons you open, complete, and completion timestamps” |
| **Device / connection data** | “Technical info” | “IP address and browser info recorded during connections when needed for stated activities” |
| **Inferred data** | “Advanced analytics info” | “Suggested review lessons computed from learning progress; suggestions may not fully reflect ability” |
| **Received from other parties** | “Partner data” | “Payment status returned by payment processor to confirm orders” |

**Note:** the clearer wording column contains examples only. If the system logs duration of every interaction or sends device data to an SDK, never use narrower wording to create an impression of collecting less than reality.

### 5.1. Do Not Call Every Identifier Anonymous Data

An account ID, cookie, or device ID can link to a person through other data. Writing “names and emails are stripped so data is completely anonymous” can mislead. Where accurate, write:

> “The analytics dataset uses a reference code instead of name/email; under certain conditions the code can still link to an account, so the data remains protected.”

Claims of **anonymity** should only be used after methods and re-identification likelihood are assessed in appropriate context.

### 5.2. State Inference Risks in Non-Stigmatizing Language

For inferred data like “risk of dropping out,” avoid presenting a prediction as certain fact or attaching harmful labels to users. An understandable notice should distinguish **observed signals**, **predicted outcomes**, **usage purposes**, and **impacts on individuals**. If results drive significant decisions, transparency and protection duties may differ from simple content suggestions.

## 6. Wording Around Processing Basis and Consent

**Privacy notices** and **consent requests** are related yet not synonymous.

- Notice helps individuals understand processing activities.
- Consent, when used as an applicable processing basis, must be designed and evaluated against relevant legal conditions.
- Some activities may rely on other regulated bases/conditions depending on context; never assume all processing must rely on consent.

### 6.1. Misleading Phrasing

**Do not automatically use:**

> “By continuing to use, you agree to all of our data processing activities.”

Problem: one generic sentence fails to explain individual purposes, scope, and conditions. Continued use does not guarantee forming valid consent for every activity.

**Better approach:**

> “We explain data processed for each purpose. For activities requiring consent under applicable conditions, we provide separate choice mechanisms suited to those activities.”

Use this description **only when corresponding mechanisms actually exist**. If choices aren’t built or processing bases haven’t been assessed, complete them before publishing.

### 6.2. Tie Descriptions to Real Controls

A **“Turn off personalized recommendations”** toggle is meaningful only if the feature, collection systems, and related processing truly honor that choice within stated scope. If pending jobs, SDKs, or external vendors still receive data, determine how toggling off affects those flows.

Do not write “You have complete control over your data” when the product only lets users flip one preference while access, editing, or deletion require another process.

## 7. Writing Clearly About Recipients, Sharing, and Retention

### 7.1. Data Recipients: State Category and Purpose

**Vague:**

> “We may share information with relevant partners.”

**More concrete when factual:**

> “To send course notification emails, the system transfers the recipient email address and notification content to our email delivery provider.”

The second sentence helps readers picture what data leaves the app and why. However, **recipient legal roles, onward use, subprocessors, and other mandatory disclosures** still require assessment and statement per applicable rules.

### 7.2. Never Promise No Sharing When Vendors Exist

Before writing “we do not transfer data to other parties,” check:

- Hosting, storage, backups, and monitoring tools.
- Email, payment, and customer support providers.
- Analytics, crash reporting, and engagement SDKs.
- AI tools or external processing services, if any.
- Integration partners, subprocessors, and data exports.

Not every provider shares the same legal role, yet **actual data flows** must never be masked behind generic sentences.

### 7.3. State Retention Periods or Retention Criteria Clearly

**Vague:**

> “We store information for as long as necessary.”

**Clearer approach:**

> “Progress information is kept as needed to maintain your account’s learning history. Security logs and backups follow separate retention policies. Specific durations or retention criteria for each data group are listed at [verified real section].”

If applicable law requires stating specific durations or criteria, do not use the template above to avoid defining them. **Never invent numbers of days/months** without real policies and retention assessments.

### 7.4. Account Deletion Does Not Automatically Delete Everywhere Immediately

Data layers may include databases, replicas, caches, message queues, retries, DLQs, data warehouses, logs, exported reports, backups, and recipient-held data.

Instead of promising:

> “Your data will permanently vanish immediately upon closing your account.”

Describe real workflows, right scope, and exceptions—for example:

> “When you submit a deletion request, we determine the data scope and process it under applicable conditions. Certain information may need continued retention under valid grounds; we notify you of outcomes through our request-handling process.”

The replacement fits only if the organization operates a **verified workflow** accurately reflecting rights under relevant law.

## 8. Writing User Rights for Actionability

A long list of right names may not help users if they do not know **what to do next**.

| Hard-to-Use Statement | More Actionable Option, If Factual |
| --- | --- |
| “Data subjects have the right to rectify inaccurate details.” | “You can edit your display name in Profile. For other details, use our published data request channel.” |
| “Rights may be exercised under prevailing regulations.” | “Find instructions to request access, correction, or deletion in the Privacy section; scope and exceptions depend on applicable rules.” |
| “We guarantee processing requests per procedure.” | “After you submit a request, we verify and assess appropriate scope, then respond via the stated channel.” |
| “Withdrawal takes effect per due procedure.” | “If processing relies on consent and you can withdraw it, use the choice provided for that purpose.” |

### 8.1. Do Not Use Fake Instructions

Notices must link to **real buttons, pages, or channels**. Lines like “email support” lacking an address, or “click Delete Data” when no button exists, undermine transparency.

When drafting training material or drafts, mark clearly **[insert verified channel]** instead of inventing an email or URL just to make prose look finished.

### 8.2. Do Not Turn Exceptions Into Linguistic Walls

To avoid over-claiming, drafters sometimes pile on phrases like “to the extent feasible, if reasonable, depending on circumstances, at our sole discretion.” That leaves readers unsure what they can actually do.

A better path presents:

1. Actions users can request.
2. How to submit and track requests.
3. Conditions or exceptions **genuinely relevant**, explained in plain language.
4. Where to view needed further info.

## 9. Layered and Just-in-Time Notices

**Layered notices** keep essential info close to actions while keeping details easy to locate. **Just-in-time notices** appear near the moment data is collected or a relevant feature is used.

### 9.1. Illustrative Three-Layer Structure

| Layer | What Readers Need to Know | Example |
| --- | --- | --- |
| **Layer 1 — at touchpoint** | Which data, primary purpose, what happens on action | “Enable recommendations to receive review lessons based on progress.” |
| **Layer 2 — per-feature details** | Data sources, recipients, choices, and consequences | Explains progress events and how to toggle feature if available |
| **Layer 3 — full notice** | Organization, purposes, basis/conditions, recipients, retention, rights, and other items per applicable law | Comprehensive privacy notice page with table of contents |

There is no rule forcing every product into exactly three layers. Layer count depends on content, audience, and UI. What matters is that **short layers do not contradict the full layer** and reaching details is straightforward.

~~~~mermaid
flowchart TD
    A[User prepares action] --> B[Layer 1: short explanation]
    B --> C{Want details?}
    C -->|Yes| D[Layer 2: by feature / purpose]
    D --> E[Layer 3: full notice]
    C -->|No| F[Proceed / choose under conditions]
    D --> F
    E --> G[Path to exercise rights and contact]
~~~~

### 9.2. Example at an Email Form

**Right beside input:**

> “Email is used to create your account and send essential course notifications. View details in the Privacy Notice.”

**In the detailed notice section:** clarify every real activity, recipients, processing conditions, retention limits, and rights. If email is also used for marketing, never hide that activity inside “essential notifications.”

### 9.3. Example at an Audio Upload Feature

**Short-layer sample for review only:**

> “You can upload recordings to receive pronunciation feedback. Audio is processed to generate feedback. Please review processing location, recipients, and retention details before sending.”

If audio passes to an external processor, explanations must reflect **recipients, purpose, and mandatory disclosures**. Evaluate cases where recordings contain another person’s voice or info.

### 9.4. Reduce Friction Without Hiding Information

A long full-screen dialog on every page load causes fatigue. Instead, place explanations where users make relevant choices, using clear links and contents. Yet never push critical information down to a hard-to-find footer merely to minimize steps.

Notices and consent requests, where needed, must keep their **distinct roles and conditions**. Never treat an “I have read” button as consent evidence for every purpose.

## 10. Accessibility and Audience Differences

A privacy notice with simple words can still be hard to understand if layout, device support, or language mismatches users.

### 10.1. Readability on Small Devices

- Use descriptive headings like **“When you use the recommendation feature”** instead of **“Section 7.3.2”** alone.
- Use short paragraphs, putting key points first; avoid wide tables on mobile.
- Keep button, link, and feature labels consistent with the live UI.
- Never force users to scroll through long legal prose to find an important choice at the bottom.
- Allow reopening notices from settings or easy-to-find spots; never let info appear once and disappear forever.

### 10.2. Technical Accessibility

Within web/app interfaces, apply suitable accessibility practices, such as:

- Hierarchical heading structure, descriptive link text, and clear labels.
- Ensure controls work via keyboard and assistive technologies where appropriate.
- Never convey meaning solely via color or a cryptic icon.
- Avoid images containing entire notice text without equivalent accessible text.
- Test how screen readers announce dialogs, forms, and expandable sections.

Technical requirements and accessibility compliance levels must be verified against appropriate standards or rules; never claim compliance solely from applying a few techniques above.

### 10.3. Translation and Localization

For multilingual users:

1. Never machine-translate and publish without checking meaning of **purposes, rights, conditions, and exceptions**.
2. Keep terms consistent: “personal data,” “privacy notice,” “consent,” “delete,” “withdraw.”
3. Avoid legal terms from Country A that carry a different meaning in Country B’s context.
4. Consider date formats, time units, and feature labels per product language.
5. Check links, settings screens, and support channels in each language version.

Do not create versions differing in **substantive reality** unless products, activities, or legal scopes genuinely differ and are described accurately.

### 10.4. Children and Groups Needing Special Support

When products serve minors or people with special accessibility needs, products may need:

- Explanations with relatable examples, suitable vocabulary, and length.
- Separating critical info from technical jargon.
- Additional support channels or explanatory formats.
- Assessing specific legal and protective duties relating to age, audience, and processing activities.

Never assume a short explanation or illustration replaces all duties under applicable rules.

## 11. Technically Accurate: Never Write Faster Than Verification Allows

Clear language has value only when **true to real data and systems**. Claims like “no tracking,” “internal use only,” or “deleted immediately” must be verified against systems.

### 11.1. Data Map as the Information Source

~~~~mermaid
flowchart LR
    U[User] --> UI[Application / form]
    UI --> DB[(Profile / progress)]
    UI --> SDK[SDK / telemetry]
    DB --> Q[(Queue / retry / DLQ)]
    Q --> C[Consumer]
    C --> W[(Analytics store)]
    DB --> K[(Cache)]
    UI --> L[(Logs / monitoring)]
    C --> P[Providers if any]
    DB --> M[Data inventory]
    SDK --> M
    Q --> M
    W --> M
    K --> M
    L --> M
    P --> M
    M --> N[Notice wording needing verification]
~~~~

Every arrow may introduce a new record, recipient, or purpose. In practice, inspect schemas, requests, configs, permissions, and relevant contracts.

### 11.2. Wording-to-Reality Reconciliation Table

| Planned Statement | Verification Source | Questions Before Approving |
| --- | --- | --- |
| “We save learning progress.” | Progress schema and APIs | Are timestamps, IPs, devices, or extra actions also collected? |
| “You can turn off recommendations.” | UI, state, consumers, SDK | Does turning off halt the activity within the described scope? |
| “Info is used to send emails.” | Events, mail service, contracts | Which providers receive data and how is it further used? |
| “Reports omit learner names.” | Aggregation pipeline, query rights | Can IDs or small groups still re-identify people? |
| “Data is deleted upon request.” | Rights workflow, DB, cache, queue, backup | Are deletion scope, exceptions, and recipient-held data handled/documented? |
| “Data is kept for X days.” | Actual per-store retention | From which policy and implementation was X determined? |

**Never fill in X days or a legal basis** just because the document expects a number. If evidence is missing, flag the unverified item in internal records and route to the responsible owner.

### 11.3. Internal Record Template for a Notice Snippet

~~~~yaml
notice_item:
  id: LEARNING_PROGRESS
  audience: learner
  context: after_lesson_completion
  plain_language_draft: "We record completed lessons to save progress."
  data_categories:
    - account_reference
    - lesson_completion
  purpose_id: SAVE_LEARNING_PROGRESS
  related_systems:
    - progress_service
    - event_pipeline
  vendor_and_recipient_review: pending
  retention_review: pending
  lawful_basis_review: pending
  technical_verification: pending
  publication_status: draft
~~~~

This is an illustrative structure only. Having a `plain_language_draft` does not mean the sentence is ready to publish. `pending` items must be resolved, with owners and applicable conditions confirmed before publication.

## 12. Rewrite Table: From Hard-to-Understand to Specific

The examples below practice phrasing skills. **Never copy replacement sentences into real products** before checking operations, rules, and applicable conditions.

| Hard-to-Understand / Unsubstantiated Sentence | Core Issue | Clearer Version for Review |
| --- | --- | --- |
| “We use data to develop the ecosystem.” | Purpose too broad | “We count completions per lesson to see which lessons need improvement.” |
| “Generated data is automatically ingested.” | Fails to say what data | “The app records opened lessons and completion status in your account.” |
| “Information is used by relevant parties.” | Hides recipients and tasks | “Our email delivery service receives recipient addresses and notification content to send.” |
| “Data is optimized inside processing infra.” | Unclear action | “Certain data is temporarily cached so pages load faster.” |
| “We apply comprehensive data protection tech.” | Absolute claim | “The system applies protections such as access controls and encryption within verified scope.” |
| “Consent is assumed upon login.” | Equates login with consent | “Activities requiring consent are explained with suitable choice mechanisms where law requires.” |
| “Data is shared for operational needs.” | Unclear recipients/data | “To send notifications, the system transfers necessary info to our email delivery provider.” |
| “You may retrieve data per regulations.” | Missing how-to | “Find instructions to submit data access requests in the Privacy section.” |
| “We permanently delete all data when inactive.” | Unverified claim | “We handle deletion requests per applicable scope, conditions, and exceptions; workflows are described in Your Rights.” |
| “Data is always in anonymous state.” | Confuses anonymity and pseudonymity | “Reports may use aggregated data; re-identification risk is still assessed in context.” |
| “We do not make AI decisions about you.” | Must verify all features | “Recommendations use progress to suggest content; if automated decisions affect you, scope and rights are explained separately under applicable conditions.” |
| “All info is kept when necessary.” | Unclear retention criteria | “Each data group has retention periods or criteria defined per purpose and related obligations.” |

### 12.1. Checking “Short Yet False” Sentences

**“We do not share data,”** **“Data is deleted immediately,”** and **“You can turn off all tracking”** are all easy to read. Yet if reality differs, they remain **non-transparent notices**.

Practical rule: **verify facts first, clarify wording next, then re-verify facts whenever wording changes**. Never trim away important conditions just to hit a word-count target.

## 13. Checking Whether Readers Actually Understand

Writers grow familiar with jargon, workflows, and architecture, causing them to misjudge paragraph difficulty. Testing with target readers uncovers gaps.

### 13.1. Task-Based Comprehension Test

Instead of asking **“Do you understand?”** (which invites polite “yes” answers), ask readers to:

1. Explain in their own words what data is recorded upon finishing a lesson.
2. Identify whether data is used for saving progress or sending marketing.
3. Locate information about recipients and retention duration.
4. Find how to change related choices if that feature exists.
5. Explain what happens when submitting a data correction or deletion request.
6. Name one item in the notice that surprised them or seemed unclear.

Record **which tasks caused confusion, which sections were skipped, which words weren’t understood, and which info couldn’t be found**. Never treat clicking “Agree” as a comprehension metric.

### 13.2. Metrics Used for the Right Purpose

| Observed Metric | Can Indicate | Does Not Prove by Itself |
| --- | --- | --- |
| Rate of finding “Your Rights” section | Information findability | Readers fully understand legal conditions |
| Rate of explaining purpose accurately in own words | Comprehension of tested text | System actually processes exactly as stated |
| Count of confusing words/concepts | Language needing revision | All transparency duties satisfied |
| Task completion time | Layout convenience | Fast reading equals valid consent |
| Repeat support questions | Confusing text or paths | Silent users understood |

Never pressure users to read quickly. Prioritize **ability to find and understand key info** over a single readability score.

### 13.3. Testing Multiple Usage Contexts

Consider newcomers and experienced users, mobile and desktop devices, screen readers, supported languages, and high-sensitivity situations. If the product serves minors or groups with distinct accessibility needs, use testing methods aligned with context and applicable duties.

### 13.4. Do Not Use Tests to Legitimize Missing Content

Readers quickly understanding a false notice is still a problem. Comprehension testing and **legal, business, and technical** reviews must coexist.

## 14. Authoring and Change Management Workflow

### 14.1. From Data Flows to Copy

~~~~mermaid
flowchart TD
    A[Feature and purpose] --> B[Inventory data, sources, and recipients]
    B --> C[Assess basis, conditions, and duties]
    C --> D[Write concrete, audience-fit wording]
    D --> E[Technical and legal verification]
    E --> F[Test comprehension and accessibility]
    F --> G{Grounded and understandable?}
    G -->|Not yet| H[Adjust data, system, or wording]
    H --> E
    G -->|Yes| I[Approve and publish]
    I --> J[Monitor changes and re-review]
    J --> B
~~~~

### 14.2. Responsibility Assignment

| Role | Contribution |
| --- | --- |
| **Product owner** | Confirms purposes, user scenarios, feature scope, and notice placements |
| **Engineering / Architecture** | Verifies collected data, APIs, SDKs, logs, queues, caches, backups, deletion paths |
| **Data / Analytics** | Verifies observed data, inferences, report outputs, and re-identification risks |
| **Privacy / Legal** | Assesses processing conditions, notice duties, right scopes, and exceptions per applicable law |
| **UX / Content** | Edits understandable language, layout, localization, and tests with readers |
| **Security** | Reconciles claims about access control, encryption, monitoring, and incidents with real controls |
| **Operations / Support** | Verifies rights channels, handling timelines, retention/deletion workflows, and exceptions |

### 14.3. Content Version Management

When adding SDKs, changing purposes, expanding recipients, altering retention, or introducing new inferred outputs, re-review related sections. A once-accurate notice can turn wrong after code or process changes.

Record internally: section, version, owner, data sources, approvers, verification state, display locations, and review triggers. This governance info need not hold real personal data beyond need.

## 15. Case Study: Rewriting a Notice for Lesson Recommendations

### 15.1. Hypothetical Architecture and Features

A learning platform:

- Learners enter email, display name, and learning goals.
- System records completed lessons and quiz results.
- Recommendation service builds a review-lesson list from progress.
- Content team views aggregated completion-rate reports.
- Email provider sends course notifications via an authorized flow.
- Data may appear in database, cache, event stream, analytics store, logs, and backups.

Marketing proposes:

> “We automatically collect all information to enhance experience, using advanced technology guaranteeing absolute security and giving you full control over your data.”

This sentence is too broad, fails to state data sources or purposes, and contains two unsubstantiated absolute promises.

### 15.2. Splitting Activities to Draft

| Activity | Data | Drafted Purpose | Additional Info Needing Verification |
| --- | --- | --- | --- |
| Account creation | Email, display name | “Used to create and manage your account” | Mandatory fields, recipients, retention, processing conditions |
| Recording progress | Completed lessons, per-account status | “Helps you view and continue learning” | Are other granular events stored? |
| Lesson recommendations | Progress, goals, inferred outputs | “Suggests content that may suit review” | Are outputs used to evaluate individuals or shared? |
| Content analytics | Completions/starts per lesson | “Evaluates lessons needing improvement” | Do raw events carry IDs and how long kept? |
| Email sending | Recipient address, notice content | “Sends course notifications” | Which partner receives, which data, what retention? |
| Security | Necessary login signals | “Detects unusual login activity” | Actual data, viewers, and log retention policy |

### 15.3. Layer 1 Drafts at Touchpoints

**At registration:**

> “We use your email to create your account and send essential service information. You can learn more about other data and related rights in the Privacy Notice.”

**Upon lesson completion:**

> “Completed lessons are saved to your account progress so you can resume next time.”

**At the recommendation feature:**

> “Recommendations use learning progress and goals to suggest review lessons. Results are suggestions, not a definitive evaluation of your ability.”

These are **drafts for testing**, not content with confirmed bases and recipients. If users have an on/off choice, describe the mechanism and applicable conditions accurately. If recommendations also supply evaluation scores to instructors, explain that flow too.

### 15.4. Path to the Detailed Information Layer

A detailed notice needs content groups depending on legal requirements:

1. Processing organization and real contact channels.
2. Provided, observed, third-party, and inferred data.
3. Assessed purposes and processing bases/conditions for each activity.
4. Recipients, providers, and data transfers where relevant.
5. Retention periods/criteria, copies, and end-of-processing handling.
6. Rights, choices, how to exercise them, and relevant exceptions.
7. Inference or automated decisions needing explanation where applicable.
8. Notice version and how users receive change notices.

### 15.5. Pre-Release Checks

Engineering creates a test account and compares live requests, event schemas, SDKs, caches, logs, and access rights against wording. Privacy confirms bases/conditions and notice obligations. UX asks test readers to explain:

- What does the system know when they complete a lesson?
- Do recommendations differ from grading or ranking them?
- Who receives emails and why?
- Where might data be stored?
- Where do they go to ask about data or change choices?

If readers think data stays solely in the browser while the system sends events to a provider, the team must **fix the notice and/or data flow**, not just rename a heading.

### 15.6. Acceptance Criteria

- Every notice paragraph has an evidence source, scope, and accountable owner.
- Readers distinguish accounts, progress, content analytics, and recommendations.
- No unverified absolute claims like “100% secure,” “never shared,” or “permanently deleted immediately.”
- Links to detailed notice, settings, and rights channels work.
- Purposes, recipients, retention periods/criteria, and conditions are stated accurately within required scope.
- Vietnamese and other language versions, if any, match in meaning.
- Wording and processing flows are re-reviewed when adding data, SDKs, partners, or purposes.

## 16. Practice Exercise

A language-learning app performs these activities:

1. Learners enter email, target language, and weekly goal.
2. The app records opened lessons, completions, and study timestamps.
3. Users can upload audio to receive pronunciation feedback from an external processing service.
4. An SDK logs app crashes and may receive device information.
5. An analytics system generates next-lesson suggestions.
6. Data is stored in database, cache, event queue, logs, backups, and recipient systems under separate policies.

Current notice:

> “To maximally optimize experience, we may process all necessary data using advanced protection technologies with appropriate partners and retain data for a reasonable period. By continuing to use, you automatically consent to all activities. We guarantee data is always secure and deleted immediately upon uninstalling the app.”

### Tasks

1. Find at least **eight issues** involving language, specificity, scope, or basis in that paragraph.
2. Split activities into meaningful purposes, identifying corresponding data.
3. Write a **Layer 1** notice of about two sentences at the audio upload step.
4. Propose headings for **Layer 2/Layer 3** so learners can find purposes, recipients, retention, and rights.
5. Identify items **that must not be assumed** before technical evidence and legal assessment exist.
6. Create three comprehension test tasks for a first-time learner.
7. If the product team adds a feature using recommendations for public rankings, how must design and notice change before release?

<details>
<summary>Reference Hints</summary>

- Issues include: “optimize experience” lacks specific purpose; “all necessary data” omits data types; omits observed/inferred sources; “advanced technologies” states no real controls; “appropriate partners” hides recipients; “reasonable period” states no criteria; continued use does not prove valid consent; “always secure” is absolute; uninstalling the app does not delete server/backup/partner data; missing rights and how to exercise them.
- Separate account creation, saving progress, audio analysis, crash monitoring, lesson recommendations, and other real purposes. Each activity needs sources, data, recipients, conditions, and lifecycle.
- Layer 1 sample for review: “You can submit audio recordings to receive pronunciation feedback. Audio may be transferred to an audio-processing service; review recipient, retention, and rights info before sending.” Tailor wording to real deployment and applicable requirements.
- Detailed layer might include “Data You Enter,” “Data the App Records,” “Audio Processing,” “Lesson Recommendations,” “Recipients,” “Retention and Deletion,” “Rights and Contact.”
- Never self-conclude processing basis, concrete durations, valid consent, anonymous data, instant deletion, or recipient legal roles without verification.
- Comprehension tasks might be: “What does the app use audio for?”, “Who may receive data?”, “Where do you go to request deletion?”.
- Public ranking alters recipients, purpose, and consequences for individuals; assess necessity, basis/conditions, risks, choices/rights, safeguards, accuracy, and notice content—never just edit one descriptive sentence.

</details>

## 17. Editorial and Verification Checklist

Before releasing a privacy notice section:

- [ ] First sentence clearly states the **activity or feature**, not merely “we respect privacy.”
- [ ] Readers know **which data** is provided, observed, inferred, or received from others.
- [ ] **Purposes** are named concretely and separated where needed.
- [ ] Sentences have **clear actors and verbs**; avoid passive voice hiding accountability.
- [ ] Necessary technical terms are **explained in plain words**.
- [ ] Sentences are short enough to read, yet **do not trim away important conditions**.
- [ ] Considered **recipients, onward sharing, and processing locations** within required scope.
- [ ] **Retention periods or criteria** are determined and described per evidence/applicable law.
- [ ] Avoided “100%,” “always,” “never,” “permanently” without matching justification.
- [ ] Users can locate real **rights, choices, and execution paths**.
- [ ] Distinguished **notice** from **consent requests**, never inferring broad consent from “have read.”
- [ ] Short layers, detailed layers, settings, and policies **do not contradict**.
- [ ] Content works well on mobile, with keyboards/assistive technologies at an appropriate level.
- [ ] Translations are reviewed for **legal meaning and actual actions**, not just fluent prose.
- [ ] Claims are reconciled against relevant **APIs, SDKs, queues, caches, logs, reports, and recipients**.
- [ ] Tested with target readers using **comprehension tasks**, not just asking “do you understand?”.
- [ ] Assigned **owner, version, evidence, and review triggers** when systems change.
- [ ] Unsubstantiated content is **marked pending verification, narrowed, or withheld from publication**.

## 18. Terms to Remember

| Term | Brief Meaning |
| --- | --- |
| **Privacy notice** | Info provided to individuals about how data concerning them is processed and corresponding rights/choices |
| **Plain language** | Choice of words, sentences, and structure helping intended readers understand accurately and use the info |
| **Transparency** | Openness about processing behavior, purposes, recipients, lifecycle, and rights |
| **Layered notice** | Multi-tier info: short explanation at touchpoints and accessible details |
| **Just-in-time notice** | Notice appearing near the time relevant data is collected or used |
| **Purpose limitation** | Processing strictly for specific, permitted purposes within applicable scope |
| **Data minimization** | Limiting data to what is necessary, relevant, and proportionate to the purpose |
| **Consent** | Agreement when used as a processing basis and meeting relevant conditions |
| **Observed / inferred data** | Data recorded from activity / data derived from other sources |
| **Retention** | Duration or criteria for keeping data based on purpose and obligations |
| **Data inventory / data map** | Catalog and map of data sources, flows, storage locations, and recipients |
| **Readability / usability test** | Testing ability to read, find, understand, and act based on a notice |
| **Accessibility** | Usability of content/UI across diverse needs, devices, and assistive technologies |
| **Privacy by Design** | Building privacy requirements into design from the start, rather than patching notices after building systems |

**Key Takeaway:** A clear privacy notice must help users **know which data is processed, why, with whom, for how long, and what they can do**, while never promising what the system has not verified. Write for the intended audience, test with them, and always reconcile wording against real processing operations.

### Further Guiding Reading

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — framework for managing privacy risk and communicating about data processing.
- [OECD Privacy Guidelines](https://www.oecd.org/en/topics/sub-issues/privacy-and-data-protection.html) — principles on notice, purpose, and accountability for personal data.
- [W3C Web Content Accessibility Guidelines (WCAG)](https://www.w3.org/WAI/standards-guidelines/wcag/) — web content accessibility guidance; determine suitable version/level upon implementation.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — example regulatory framework on information and transparency; applies only when scoped conditions are met.

> **Application Note:** This lesson teaches writing and verifying notice language, not a ready-to-use legal template for an organization. Mandatory info types, display timing, processing basis, rights, retention, deletion, sharing, and impact assessments must be determined by applicable laws, contracts, activities, and audiences. Sample excerpts may be used only after verifying live systems and obtaining approval within proper scope.
