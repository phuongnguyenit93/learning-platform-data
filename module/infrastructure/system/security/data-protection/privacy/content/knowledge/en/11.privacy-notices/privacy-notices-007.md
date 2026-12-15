# Notice at Collection

A learning app displays a sign-up form asking for email, name, and department. Underneath the form is only a link to a “Privacy Policy” dozens of pages long. Meanwhile, the system also automatically sends device IDs, access timestamps, and usage events to an analytics SDK. Learners may not know which data has already been collected, why it is needed, or who will receive it before they click **Sign Up**.

This is the challenge of **notice at collection** (or *just-in-time privacy notice*): delivering privacy information **at the right place, at the right time, and clearly enough** so individuals can recognize processing activities concerning them.

This lesson belongs to the **Privacy Notices** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. Content connects transparent notice to the full personal data lifecycle: purpose specification, collection minimization, processing basis, *Privacy by Design*, data subject choices and rights, sharing governance, retention, deletion, and privacy impact assessment.

> **Legal Scope Note:** Information duties, mandatory items, timing, delivery methods, exemptions, and notice language vary by applicable law, data categories, relationship with the individual, and direct vs. indirect collection. This lesson teaches practical design and controls; examples do not substitute for determining specific obligations under current enactments.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the purpose of notice right at the point of collection and why a single generic policy link is often insufficient.
2. Distinguish **notice**, **processing basis**, **consent**, and **choices** in product interfaces.
3. Identify notice points across forms, apps, APIs, SDKs, devices, attachments, and indirect collection flows.
4. Design layered notices with a visible short section and accessible details reflecting real processing activities.
5. Map purposes, data fields, recipients, retention periods, and subject rights to verify notice completeness.
6. Establish versioning, display-timing testing, update-on-change workflows, and accountability evidence.
7. Analyze tough scenarios: automatic collection before clicking submit, third-party individuals’ data, children, and purpose changes.

## 2. What Is Notice at Collection?

### 2.1. Core Meaning

**Notice at collection** means providing data subjects with essential information about collection and processing activities when they are about to provide data, are providing it, or when the system begins receiving it, per the timing and content rules of applicable law.

In product design, a notice is not just a legal text. It is **part of the decision-making experience**: users understand why the system asks for info, which fields are required, for what purpose, what choices exist, and where to contact for more detail or to exercise rights.

Short example beside an email field:

> We use your email to create and protect your learning account and send necessary course communications. View details on data, recipients, retention periods, and your rights in the privacy notice.

The example above illustrates bringing content close to collection time. Final wording depends on actual operations and applicable legal requirements. If the same email is also used for optional advertising, explain and handle that purpose separately rather than leaving users to guess.

### 2.2. Three Properties of a Useful Notice

| Property | Meaning | How to Verify |
| --- | --- | --- |
| **Timely** | Data subjects receive info when deciding whether to provide data or when collection starts, per applicable rules. | Does any SDK send data before the notice appears? |
| **Contextual** | Info ties to the actual field, feature, or sensor collecting data. | Does the explanation beside a location toggle accurately describe location usage? |
| **Clear and discoverable** | Key info is easy to understand; detailed sections are reasonably accessible. | Do users know purposes, key recipients, and where to ask about rights? |

A well-worded document **displayed too late** may fail transparency objectives. Conversely, a neat prompt omitting major recipients, key purposes, or retention limits is incomplete too.

### 2.3. Notice Differs From a Generic Promise

“We respect your privacy” is a value statement; it does not explain specifically which data is collected or what it is used for.

“All data is used to improve services” is overly broad unless specific activities are stated.

A good notice helps answer **who collects – what is collected – why – how used/shared – kept until when – what data subjects can do**.

## 3. Notice, Consent, and Processing Basis: Three Distinct Issues

A common mistake is writing “By continuing, you agree to the Privacy Policy” as though that sentence serves simultaneously as full notice, establishes every legal basis, and authorizes every future purpose.

In practice, distinguish:

| Concept | Question Answered | Role in Design |
| --- | --- | --- |
| **Privacy notice** | How is data being processed? | Provides appropriate transparent info about real operations. |
| **Processing basis** | Why is the activity grounded under applicable law? | Evaluated separately by purpose, data type, and conditions. |
| **Consent** | Did the individual make a valid choice for a purpose using this basis? | Where appropriate as basis, requires mechanisms to request, record, and manage/withdraw per rules. |
| **Product controls** | What can users turn on, off, or configure? | May support rights or preferences, yet does not prove processing basis by itself. |

**Notice does not create authority to process.** Showing a policy does not mean an individual gave valid consent. A checked box does not automatically satisfy requirements around necessity, purpose, sharing, retention, and safeguards.

Conversely, **not all processing relies on consent**. Depending on law and context, other bases may apply. Transparent explanations generally still need consideration even when consent is not the basis.

### 3.1. Example: Two Purposes Using the Same Email

- **Purpose A:** create an account and send mandatory course notifications, assessed under an appropriate basis.
- **Purpose B:** send newsletters introducing new programs, a separate activity needing its own assessment of basis, disclosures, and choice mechanism.

Do not merge both into one line “Your email helps us contact you when needed” and use the data for marketing too.

### 3.2. Do Not Design Misleading Choices

Transparent notice is not a screen pressuring users to click “Agree” to everything. Where optional purposes exist, the UI should clearly show that purpose, genuine available choices, and corresponding consequences. Never use colors, prominence, hidden decline buttons, or pressuring wording to make user choice difficult.

## 4. Identifying Actual Collection Points

A key lesson of *Privacy by Design* is that **the collection point does not necessarily coincide with the Submit button**. Even before a user finishes filling out a form, the app may already contact analytics services or record device events.

### 4.1. Collection Channel Map

| Collection Point | Data That May Appear | Where or When Notice Must Be Evaluated |
| --- | --- | --- |
| Account creation form | Name, email, phone, role. | Near fields and before/at submission per applicable requirements. |
| Support form | Free-form text, images, files, others’ data. | Before submitting; remind to minimize unnecessary data and link to details. |
| Enabling location/audio/camera | Location, audio, images, and metadata. | When user prepares to grant permission or enable feature; distinguish OS prompt from service notice duties. |
| Analytics SDK on app open | IP, session ID, device, usage events. | Check before first SDK collection, not just at account sign-up. |
| Cookies / tracking tech | Browser ID, events, interactions. | Determine info and choice rules under applicable laws before activating where needed. |
| Third-party sign-in | Identifiers, email, profile, or tokens. | Before or at data-receipt flow under proper conditions; describe participating parties. |
| File uploads & bulk imports | Multiple records, free text, metadata. | Before upload; instruct uploader to check third-party data. |
| Partner APIs | Records transferred via integrations. | Analyze each party’s transparency duties and indirect collection sources. |
| Smart devices | Sensors, location, activity history. | Right at function, control UI, or suitable channel for screenless devices. |
| Offline touchpoints | Paper forms, QR codes, event registration. | At collection area, on slips, or equivalent appropriate channel. |

### 4.2. Distinguishing Direct vs. Indirect Collection

**Direct collection:** the data subject enters, speaks, uploads a file, or performs an action causing data about them to be received.

**Indirect collection:** data is received from another person, school, partner, public source, linked database, or inferred from other activities.

In many legal frameworks, indirect collection has **distinct timing, content, or notice exception rules**. Therefore, do not assert all cases require notice at the exact same moment as a direct form, nor assume the sender already notified every data subject sufficiently. Determine party responsibilities and applicable legal requirements.

### 4.3. App-Generated Data Also Needs Consideration

Device IDs, risk indicators, lesson-view histories, behavioral segments, or forecast scores can relate to an individual even though users never typed them into a form. Notices must reflect **actual collection and processing activities**, not solely the list of visible UI inputs.

## 5. What Content Must Appear in the Notice?

Applicable law determines mandatory items. In practice, build an **information map** so product and privacy teams check every activity.

| Info Category | User’s Question | Example Presentation |
| --- | --- | --- |
| Responsible entity | Who collects and decides purpose? | Operating entity name and appropriate contact channel. |
| Data types | What info does the system collect? | Email, account ID, learning progress; or location when location feature is enabled. |
| Purpose | What is it used for? | Save current lesson position to resume next session. |
| Processing basis when required | Why is processing permitted? | Describe assessed basis under applicable law; never fabricate basis labels. |
| Mandatory / optional | Must I provide it? | Fields required to create an account vs. optional fields. |
| Consequences of not providing | What happens if I refuse? | Dependent feature cannot work, while independent parts remain usable if applicable. |
| Recipients | Who may access or receive onward? | Infrastructure providers or notification services within real scope. |
| Data transfers | Where is data processed; transferred to other regions? | Necessary info under applicable rules on processing locations/transfers. |
| Retention | Kept until when? | Specific duration or expiry criteria per approved policy. |
| Subject rights | What rights can I request and how? | Contact channels, choices, and rights under applicable conditions. |
| Automated decisions when applicable | Is data used to score or decide about me? | Appropriate explanation of purpose, effects, rights, and controls under law. |
| Indirect data source | Where did the organization get my info? | Source category or specific source per applicable obligations. |
| Changes and versions | What changed since before? | Date/version and how material changes are communicated. |

**Not every row is mandatory in every country or interface.** The table’s goal is preventing significant omissions; final content and presentation must fit legal obligations and context.

### 5.1. Prioritize Info Needed to Understand at Collection Point

Where a user is choosing to supply a data type, be especially clear on:

- **The specific purpose for which the asked data will be used.**
- **Whether the field is genuinely required for the feature or optional.**
- **Whether any sharing or usage is especially material to the choice.**
- **Where the full notice and contact channel can be found.**

Do not condense so far that users miss key activities; nor cram an entire long description into a hard-to-read tooltip.

### 5.2. Be Careful With Absolute Claims

Statements like “never share data” or “immediately deleted everywhere” may be untrue if the service uses infrastructure providers, holds backups, or faces legal retention duties.

Claim only what operations **can demonstrate through real architecture and policies**. If retention is described via criteria, those criteria must be concrete and already defined.

## 6. Layered Notices and Contextual Notices

A **layered notice** pairs a short, visible snippet at collection with a clearly structured detailed document. This lets users grasp key points immediately while still accessing deeper obligations/details.

### 6.1. Three Designable Layers

| Layer | Where It Appears | Typical Content |
| --- | --- | --- |
| Layer 1: at collection point | Beside fields, buttons, timely popups, settings panels. | Data, direct purpose, mandatory/optional status, and link to read more. |
| Layer 2: activity summary | Brief explanatory screens, “My Data” tables. | Data categories, recipients, retention, choices, rights, and other essential info. |
| Layer 3: full document | Privacy center or accessible policy page. | Detailed legal disclosures, roles, workflows, contacts, effective date, and version. |

**A link to Layer 3 does not substitute for content required at Layer 1 or Layer 2** when law mandates upfront info. Furthermore, layered designs must avoid contradictions: Layer 1 saying “transactional emails only” while Layer 3 says email is also used for default ads.

### 6.2. Account Registration UI Example

~~~text
Create Learning Account

Email *       [________________________]
              Used to sign in, protect your account,
              and send essential course notifications.
              [View privacy information]

Display Name * [________________________]
              Shown inside your learning account.

Receive new-course newsletters (optional)
[ ] I want to receive newsletters introducing courses.
    [Learn how data is used for newsletters]

[ Create Account ]
~~~

This sample only illustrates structure. Which activities rely on consent vs. necessity, exact display text, choice recording, and whether notices may be combined must be determined per specific legal and business context.

### 6.3. Location-Enable Notice Example

~~~text
Enable regional course suggestions?

If you turn on this feature, the app uses
location as needed to find classes near you.
You can skip and search courses by city.

[Learn how location is used]

[Not now]         [Continue]
~~~

After this screen, the OS may show a location permission dialog. **An OS permission prompt does not replace the service provider’s privacy notice.** Verify when the system collects location, at what precision, and whether background collection occurs.

### 6.4. Content Must Meet Accessibility Needs

Consider language, age, readability, screen readers, keyboard navigation, contrast, font size, and small-screen devices. Never hide vital details inside unlabeled icons, mouse-only hovers, or links broken on mobile.

## 7. Determining Timing Through Real Data Flows

A form may display a notice before submission, yet **the system already collected data earlier** via auto-save, analytics, session replay, or SDKs. Therefore, teams must inspect **when data truly leaves the device, gets recorded, or reaches third parties**.

~~~~mermaid
flowchart TD
    A["Open screen or trigger feature"] --> B["Identify all data generation/collection points"]
    B --> C["Check purposes and notice duties"]
    C --> D{"Are users informed timely?"}
    D -- "No" --> E["Block or adjust collection flow as needed; design notice"]
    D -- "Yes" --> F["Receive data within evaluated scope"]
    E --> G["Test UX + API + SDK + gateway"]
    G --> D
    F --> H["Apply basis, choices, access controls, retention"]
    H --> I["Monitor changes in data/purpose/recipients"]
    I --> J{"Material change?"}
    J -- "Yes" --> C
    J -- "No" --> H
~~~~

This diagram is a governance model; some collection types carry specific statutory timing and legal conditions. **Do not infer every SDK must halt in all cases**; assess data types, purposes, and applicable duties before technical decisions.

### 7.1. Timing Test Questions

1. On initial page load, which requests already fire?
2. Is any data saved while typing (auto-save) before clicking submit?
3. Does an SDK generate identifiers or fire events before the notice UI appears?
4. When declining an optional purpose, are related requests still sent?
5. When opening a deeplink mid-flow, do users bypass the notice screen?
6. When the app works offline and later syncs, are collection timing and notice managed properly?
7. Do any screens/systems show the notice only after data has finished uploading?
8. Whenever adding a new event, endpoint, or SDK, is there a re-assessment step?

A UI screenshot test is insufficient. Inspect **network requests, generated logs, and live configs** to verify whether collection precedes notice.

## 8. Special Collection Scenarios

### 8.1. Analytics and Telemetry SDKs

SDKs may automatically collect IPs, device properties, app-open events, install IDs, routes, or interactions. If a notice describes only “user-entered data,” it omits significant processing.

Appropriate controls include cataloging SDKs, actual data categories, purposes, recipients, choice mechanisms where needed, retention, and initialization timing. Integrating a “free” library does not waive obligations for data sent to its vendor.

### 8.2. Cookies and Similar Technologies

Do not write only “This website uses cookies” when technologies serve distinct roles such as session maintenance, measurement, personalization, or advertising. Depending on law, info and/or choices may be required before activating certain technologies. Activities sharing the name “cookie” do not automatically share identical processing conditions.

### 8.3. Images, Video, Audio, and Attachments

A user uploading a bug screenshot may accidentally include colleagues’ names, emails, or phone numbers. Files can also embed metadata such as location or author.

Notice at upload points should state **purpose of receiving the file, needed info types, who can view it, appropriate retention/handling, and how senders minimize excess data**. If third-party individuals’ data appears, the organization must still consider duties toward those subjects; the uploader seeing a notice does not automatically satisfy duties toward others.

### 8.4. Children’s Data

A notice aimed at children may need age-appropriate language, format, and channels. Where regulations require representative involvement or consent, notices for parents/guardians must align with exact purposes and conditions.

Do not hardcode one universal age threshold. Do not assume a parent viewing a notice proves representative authority, consent, or access rights to all of a child’s data.

### 8.5. Event Collection and Paper Forms

At a registration desk, attendees may write names, organizations, and emails on slips. Privacy info should appear or be supplied via an appropriate channel **at the time collection occurs**, per applicable duties. A QR code can help reach detailed docs, yet account for people lacking smartphones or unable to scan.

### 8.6. Data Received via APIs or Partners

A partner sends a learner list into the platform. Determine who collected initially, who decides purposes, who processes under instructions, what notices subjects already received, indirect notice duties, and relevant exceptions. Never rely solely on “partner confirmed they notified” while ignoring accountability and real data flows.

### 8.7. Screenless Devices

Sensors or attendance terminals cannot show long text. Consider posted signage at usage sites, companion digital channels, quick-reference guides, or methods compliant with applicable rules. **Alternative methods must let affected individuals genuinely access info**, not merely exist somewhere unobserved.

## 9. Writing Clear, Non-Misleading Notices

### 9.1. Write From Purpose to Data

Strong wording: “We use lesson progress to show where you stopped so you can resume next time.”

Weak wording: “We process info for legitimate purposes matching operational needs and improving user experience.”

The strong sentence tests **whether the data is genuinely needed**. The weak one is too broad to support choices or guard against purpose creep.

### 9.2. Terms Needing Explanation

| Hard Term | Clearer Explanation |
| --- | --- |
| “Device identifier” | A code helping the system distinguish a device or session, which may relate to you. |
| “Inferred data” | Information the system predicts or derives from your activity. |
| “Processing provider” | An entity supplying tools/infrastructure to perform part of the service. |
| “Retained per policy” | Must state sufficiently clear duration or criteria, not merely point to a generic label. |
| “Personalization” | E.g., picking suggested lessons from topics you studied; clarify which data is used. |
| “Shared with partners” | Specify recipient categories, purposes, and other disclosures required under applicable law. |

### 9.3. Avoid Pressuring Design Patterns

Warning signs include:

- Continue button simultaneously enables optional ad purposes without clear indication.
- “Decline” button is hard to see or buried behind more steps than “Accept.”
- Phrasing like “Not agreeing means you aren’t protected” to push an unrelated choice.
- Pre-checked boxes in situations requiring active opt-in under rules.
- Bundling transactional notices with unnecessary marketing.

Whether a UI pattern is lawful depends on regulations and context; the general design rule is **never let presentation distort the meaning of a user’s decision**.

## 10. Collection-Point Notice Samples for a Learning Platform

### 10.1. Registration Form

~~~text
Why do we ask for email?

We use email to create, protect, and manage your learning
account and send essential service information.

Email is required for this registration method.
You can find details on recipients, retention periods,
your rights, and contact channels in:

[View full privacy notice]

If you want new-course newsletters, that option
is presented separately in the next step.
~~~

The sample does not establish legal basis; check against how the system actually works. If email is not genuinely required for a feature, do not label it mandatory.

### 10.2. Uploading Bug Screenshots

~~~text
Before sending a screenshot

We use screenshots to inspect the issue you report.
Please send only the needed area and mask emails, phone numbers,
chats, or unrelated third-party details.

Images may be viewed by authorized support staff.
[Learn how we store, share, and handle images]
~~~

If images are forwarded to vendors or kept longer, detailed disclosures must accurately reflect evaluated activity. Do not promise all images are deleted instantly if evidence retention or separately managed copies exist.

### 10.3. Enabling Recommendations

~~~text
Next lesson recommendations

If you turn on this feature, the system uses topics
and lesson completion status to suggest content.
You can continue browsing lessons manually without enabling it.

[View details on purpose, data, and choices]
~~~

Whether the feature requires consent or another basis must be analyzed under applicable law; do not infer it from “if you turn on” in this example.

### 10.4. Short Explanation for Children When Appropriate

~~~text
The app remembers lessons you studied so you can continue next time.
You can ask your responsible adult or contact us
if you want to know how your information is used.

[View easy-to-read explanation]
~~~

Child-friendly explanations supplement rather than replace representative disclosures or workflows where law requires them.

## 11. Linking Notices to Data Maps and Purposes

Notices are rarely accurate when writers do not know what systems collect. Therefore, maintain a map of real processing activities and data sources.

### 11.1. Pre-Drafting Verification Matrix

| Component | Verification Questions | Typical Participating Owners |
| --- | --- | --- |
| Feature | What is the specific task and purpose? | Product owner, business ops. |
| Data fields | Which fields do APIs/SDKs transmit? | Software/data engineers. |
| Source | Direct, indirect, or auto-generated? | Business ops, data team. |
| Processing basis | Under what context was it assessed? | Privacy/legal lead. |
| Recipients | Which gateways, infra, partners, analytics systems receive it? | Platform, security, vendor management. |
| Retention | Which stores hold this data category and how does it expire? | Operations, data governance. |
| Rights | Where are access, correction, deletion requests handled? | Privacy, support, engineering. |
| Notice content | Do point-of-collection notices and detailed notices match? | UX/content, legal, product. |
| Changes | What must update when deploying new features? | Product owner and related teams. |

Do not copy real user data into governance tables just to list field types; use **category descriptions and references**.

### 11.2. Never Use Notice as a Substitute for Collection Minimization

If recommendations need only studied topics, sending GPS coordinates and full interaction history cannot be legitimized by adding “we may collect many types of data” to the notice. **Minimization and purpose limitation still require independent assessment.**

A longer notice does not grant permission to process more data.

## 12. Updating Notices When Features or Purposes Change

A notice accurate at v1 launch becomes wrong if later the app adds SDKs, switches vendors, increases granularity, or uses data for a new purpose.

### 12.1. Events Triggering Review

- Adding form fields, file types, device permissions, or behavioral signals.
- Enabling analytics, session replay, AI assistants, or new inference models.
- Transferring data to a new vendor or changing partner usage scope.
- Shifting purpose from service support to marketing, scoring, or public display.
- Extending retention periods, changing deletion methods, or adding data stores.
- Receiving data indirectly from new sources or expanding subject groups.
- Entering new markets, changing user types, or offering features to children.
- Changing user rights, contact channels, or choice mechanisms.

**Not every punctuation edit requires the same re-notification form.** Evaluate materiality, timing duties, substantive impact, and processing conditions under applicable law.

### 12.2. Sample Change Workflow

1. Product team logs changes to features, purposes, or data categories.
2. Engineering updates collection flow maps and actual recipients.
3. Privacy lead determines disclosures, basis, choices, and re-notification timing where applicable.
4. UX/content updates contextual notices and detailed documentation.
5. QA checks displays, deeplinks, multiple devices, languages, and real network requests.
6. Release team enables new collection only after pre-release conditions are complete.
7. Operations logs version, effective date, display locations, and appropriate verification results.

### 12.3. Recording Evidence Without Over-Tracking

Record document versions, effective timestamps, UI placement IDs, test results, and approval decisions. **Do not by default record full-session videos of everyone reading policies, locations, or device fingerprints** merely to prove notice occurred.

If a purpose truly uses consent, choice evidence must be managed separately per applicable conditions. Logging a “notice displayed” event does not equal valid consent.

## 13. Metadata and Verification Evidence Examples

### 13.1. Describing a Collection Point in YAML

~~~yaml
collection_point_id: signup-email-v1
screen: learning-signup
data_categories:
  - account_email
purpose_id: create-and-secure-learning-account
data_source: user_entered
notice:
  short_text_location: beside_email_field
  full_notice_ref: privacy-notice-v3
  display_trigger: before_form_submission
  language_policy: user_accessible_language
  evidence_ref: signup-notice-qa-report
processing:
  recipients_ref: account-processing-map
  retention_rule_ref: account-retention-policy
change_triggers:
  - new_data_field
  - new_sdk
  - new_recipient
  - purpose_changed
owner: learning-product-team
status: illustrative_only
~~~

This is a **technical inventory template**, not a default valid notice template. `display_trigger` must be verified against requests firing as soon as the page opens. References must point to genuinely managed documents.

### 13.2. JSON Example of a Test Run

~~~json
{
  "test_case": "NOTICE-SIGNUP-001",
  "collection_point": "signup-email-v1",
  "expected_notice_version": "privacy-notice-v3",
  "checks": {
    "notice_visible_before_submit": true,
    "notice_link_accessible": true,
    "additional_sdk_collection_reviewed": true,
    "request_fields_match_documented_scope": true,
    "optional_marketing_separated": true
  },
  "test_result": "illustrative_pass_only"
}
~~~

The `true` values are illustrative; real QA must check browsers, apps, SDK configs, endpoints, language versions, and edge cases. Do not treat a sample JSON file as proof a live system is compliant.

### 13.3. A Test Requirement Written as Acceptance Criteria

~~~text
Given: An unregistered user opens the account creation screen
When: The user views the email field and begins interacting
Then:
  - Text explaining the email's purpose must be easy to find and understand.
  - A working link leads to the detailed notice of the right version.
  - Optional newsletter purposes must not be bundled into account purpose.
  - Any automatic requests firing before submit have been reconciled
    with corresponding purposes and notice/choice duties.
  - Displayed text, payloads, and real recipients must align.
~~~

Test criteria must rest on the real system and applicable regulations—never copy a template and mark pass without observing real behavior.

## 14. End-to-End Scenario: Learning App With Three Collection Points

### 14.1. Context

The “Simulated Classroom” learning platform deploys:

1. An account creation form asking for email, display name, and department.
2. A performance-measurement SDK sending session ID, load time, and some device info on app open.
3. A feedback feature accepting free-form text and bug screenshots.

The product team already has a general policy page, yet only links it at the bottom of the registration page and has never reviewed the SDK.

### 14.2. Per-Point Analysis

| Collection Point | Whose Data? | What Must Be Clarified at Collection |
| --- | --- | --- |
| Registration | Learner; occasionally others’ data via typos or registering on behalf. | Purpose of each field; mandatory vs. optional; detailed info and rights. |
| Performance SDK | Device user, session; potentially linkable to account. | When SDK begins sending, which fields, which recipient, purpose, and retention. |
| Feedback & bug images | Sender; anyone appearing in screenshots/comments. | Support purpose, needed data, masking instructions, access rights, and retention. |

### 14.3. Design Decisions

**For the registration form:** place short explanations beside email and department, keeping only fields necessary for evaluated purposes; link to full notice. If department is unneeded for accounts, drop it or make it appropriately optional. Separate marketing mailings if any.

**For the SDK:** inventory all requests and properties sent before clicking Sign Up. Compare against defined performance-monitoring purpose. Assess whether notice, processing basis, and choice duties are met; trim fields and adjust init timing as needed.

**For bug images:** show explanation before upload, instructing to crop relevant areas and mask others’ details. Control free-form fields, viewers, original files, logs, copies, and retention. Consider duties regarding third-party individuals’ data.

### 14.4. Example of Discrepancy Found

During testing, QA finds:

- The registration page says data is collected only to create accounts.
- The SDK already sent device identifiers and screen history to an external party.
- The detailed notice fails to describe that activity and recipient clearly.

**Remediation:** do not just drop a generic line into the policy. First determine SDK purpose, necessary data, recipient role, basis, timing and processing conditions, minimization options, or halt non-compliant flows. Then update notice text and placement, re-test requests, and record decisions and evidence.

### 14.5. Post-Fix Lesson

An accurate notice is not just **text in a file**. It must match **real timing and data**. One small SDK update can invalidate a prior notice even though UX never touched a line of copy.

## 15. Subject Rights, Sharing, and Retention: Notices Must Match the Lifecycle

Notice at collection is the gateway to transparency, yet data continues to be used, shared, and retained. Do not explain collection in isolation from what happens afterward.

### 15.1. Data Subject Rights

Users should know how to contact or exercise rights under applicable conditions—e.g., requesting access, correction, deletion, restriction, objection, or changing choices. Never promise an absolute right in every situation when statutory conditions and exceptions exist.

For individuals without accounts whose data appears in files uploaded by others, consider suitable request channels and proportionate verification.

### 15.2. Sharing

If the platform uses email, file storage, analytics, or AI providers, evaluate **recipient categories, roles, purposes, and required disclosures**. Never state “data is shared with no one” if real infrastructure involves relevant recipients, and never hide separate advertising purposes under a generic “technology partners” label.

### 15.3. Retention and Deletion

State durations or retention criteria accurately per defined policies, which may differ across accounts, technical events, support files, and preference records. Upon deletion or expiry, inspect logs, queues, file stores, backups, and recipients too.

A promise to delete “immediately across all systems” may not be feasible. Describe according to rules and real capability, with governance over legal retention exceptions.

### 15.4. Impact Assessment

When collecting sensitive data, conducting deep tracking, handling children’s data, profiling, or inferring outcomes significantly affecting people, run risk screening and impact assessments when law or risk requires. **A full notice does not replace risk mitigations or an appropriate processing basis.**

## 16. Responsibility Assignment and Evidence

| Role Group | Responsibilities | Appropriate Evidence |
| --- | --- | --- |
| Product owner | Define purposes, collection points, fields, and feature enablement conditions. | Product requirements, collection-point list. |
| UX / content | Write short and detailed notices; design understandable, accessible UX. | Designs, content versions, usability tests. |
| Privacy / legal lead | Determine info duties, basis, rights, timing conditions. | Review notes, workflow approvals, legal refs. |
| Frontend / mobile engineers | Place notices properly, gate SDKs, ensure working links and choice states. | App configs, network traces, tests. |
| Backend / data engineers | Map data, purposes, events, recipients, and storage locations. | Schemas, pipelines, limited inspection logs. |
| Security / operations | Control access, logs, incidents, and data lifecycle. | Access audits, review outcomes. |
| Vendor management | Determine roles, transferred data, and onward-use conditions. | Recipient catalog, assessment files, contracts. |
| QA | Verify exact timing on real devices and real flows. | Test cases, network test results, sanitized screenshots. |

Actual assignments may vary. The core rule is **never let one team write copy while another silently changes collection flows**.

## 17. Common Mistakes

| Mistake | Why Dangerous | Fix |
| --- | --- | --- |
| Placing policy link only in footer. | Users may miss info relevant to fields just entered. | Add short contextual explanation and detailed link. |
| Displaying notice after SDK already collected data. | Data processed before expected transparency moment. | Inventory requests, adjust timing and collection conditions. |
| Using “by continuing, you agree” for all purposes. | Improperly conflates notice, basis, and consent. | Analyze basis; separate purposes and choices. |
| Listing only form fields. | Misses IDs, logs, sensors, and inferences. | Map data from device through recipients. |
| Notice says one thing while pipeline does another. | Data subjects misled about actual processing. | Compare wording against schemas, SDKs, and network traffic. |
| Calling all external parties “trusted partners.” | Fails to clarify recipient category or major purpose. | Describe per legal scope and actual flow. |
| Making unnecessary fields mandatory by default. | Collects data beyond purpose. | Review necessity and granularity of every field. |
| Long notice lacking plain summary. | Users struggle to find info to decide. | Design layered, plain-language, accessible notices. |
| Swapping SDKs without updating notice. | Content quickly goes stale. | Mandate collection-point review in release workflow. |
| Treating “displayed” as “consented.” | Fails to prove valid choice when required. | Manage consent with dedicated mechanisms and proof. |
| Promising deletion of every copy immediately on request. | May conflict with technical limits or retention duties. | Define real rules, exceptions, and accurate response flows. |

## 18. Self-Check Questions

**Question 1.** A form has a long policy link at the bottom. Why must the product team still evaluate notice at collection?

**Hint:** Users may not notice per-field purposes and key activities; display timing, context, and accessibility require inspection.

**Question 2.** An app automatically sends device IDs to an SDK on launch before users see any notice. What needs checking?

**Hint:** Real data, purpose, recipient, basis, transparency/choice conditions, and launch timing; alter collection flow if conditions aren’t met.

**Question 3.** Does showing a policy mean users gave valid consent for advertising?

**Hint:** No. Notice and consent are distinct mechanisms; assess actual basis and conditions.

**Question 4.** Why should notices not cover only fields users type on screen?

**Hint:** SDKs, logs, IPs, sessions, metadata, sensors, and inferred data can be personal data processed outside the form.

**Question 5.** A user uploads a bug screenshot containing a colleague’s email. What needs attention?

**Hint:** Third-party individual data exists; instruct minimization before sending, restrict access/retention, and assess duties to affected subjects.

**Question 6.** Why is an OS location permission popup unlikely to suffice?

**Hint:** It does not necessarily describe the service’s full purposes, retention, recipients, and conditions; check appropriate notice obligations.

**Question 7.** Engineering swaps analytics providers without changing UI. Does the notice need review?

**Hint:** Yes, because recipients, roles, data, purposes, or processing conditions may have changed.

**Question 8.** In indirect collection, can we assume the data supplier already notified everyone on our behalf?

**Hint:** No. Determine each party’s duties, timing, content, and exceptions under applicable law.

**Question 9.** Why avoid recording videos of everyone reading notices to prove transparency?

**Hint:** Collecting extra behavior and identifiers can be excessive; use versions, designs, test results, and proportionate evidence instead.

**Question 10.** A notice says “we only collect email to create accounts,” yet email is also auto-forwarded to a marketing tool. What is the problem?

**Hint:** Content mismatches reality, omits another purpose/recipient, and may lack processing basis, choice, or other conditions.

## 19. Notice at Collection Implementation Checklist

Before releasing or changing a personal data collection flow, confirm:

- [ ] Identified specific processing activity, subjects, and purposes.
- [ ] Reviewed data collected via forms, APIs, SDKs, cookies, devices, files, and auto-generated fields.
- [ ] Determined actual collection timing, including before Submit or sign-in.
- [ ] Distinguished direct vs. indirect collection and corresponding duties under applicable law.
- [ ] Determined processing bases; never assumed notice creates consent.
- [ ] Minimized fields, granularity, frequency, and unnecessary data.
- [ ] Content at collection clearly explains key data/purposes and mandatory requirements where applicable.
- [ ] Detailed notice contains required info on entity, recipients, retention, rights, and other statutory items.
- [ ] Contextual notice and detailed version stay consistent with working links.
- [ ] Interface is easy to understand, accessible, and fits user language and audience.
- [ ] Optional purposes and consent (when the appropriate basis) are managed separately.
- [ ] Checked recipients, SDKs, sub-tools, and data transfers.
- [ ] Defined retention periods/criteria, deletion, and rights-handling accountability.
- [ ] Checked children, third-party individuals, or sensitive data scenarios where relevant.
- [ ] Reviewed risks and conducted impact assessments when needed.
- [ ] Tested network requests, pre/post-choice states, deeplinks, offline behavior, and page-load failures.
- [ ] Recorded version, effective date, owner, and appropriate verification evidence.
- [ ] Established re-evaluation triggers when adding fields, purposes, SDKs, recipients, or retention changes.
- [ ] Addressed non-compliant cases before enabling the related collection.

This checklist is a design and operations check tool, **not a certificate of legal compliance**. Exact obligations must be determined under applicable regulations.

## 20. Conclusion

**Notice at collection succeeds when data subjects understand processing activities in the right context and before/at the appropriate moment under applicable law.** One cannot rely solely on a long document tucked away, nor treat displaying a notice as consent for every purpose.

In **SECURITY_DATA_PROTECTION_PRIVACY**, notice connects **purposes, minimal data, processing basis, choices, subject rights, recipients, retention, deletion, and impact assessment**. Above all, displayed content must **match data actually collected and how the system truly processes it**, including SDKs and intermediary services.

**Before adding a field, event, or collection tool, ask: “What will data subjects learn about this collection, when will they learn it, and can we prove our notice matches reality?”**
