# Notice requirement

## 1. From "Having a Policy Page" to a Verifiable Security Requirement

An application has a "Privacy Policy" link in the footer. A user uploads a file for support, without knowing which storage provider receives the file, who can read it, or how long it is kept. Meanwhile, an analytics SDK has already started running before the user sees any explanation.

Simply having a policy page does not prove that the user was notified at the right time or that the notice reflects how the system actually operates.

A **Notice requirement** defines what information about data processing must be communicated, to whom, at what point in the journey, in what form, and with what evidence. Within the Privacy requirement chapter, this is how transparency goals become product behaviors, architectural decisions, and acceptance criteria.

A weak requirement:

> The system must display a privacy policy.

A verifiable requirement:

> At the file attachment step of a support ticket, the UI must display the active contextual notice before sending file contents. The notice states the data sent, processing purpose, accessing groups, retention principles, and a link to full details. If a compatible notice version cannot be loaded, file upload must be blocked according to the feature's contract.

The latter specifies the application point, data, timing, content, and failure behavior. Developers know which flow to fix; testers can observe upload requests and the corresponding notice element.

This lesson develops product and engineering specifications. Elements dependent on applicable policy, market, relationship with data subjects, or specific obligations must be confirmed by the policy owner. Do not infer that a sample notice or illustrative timeframe in this lesson fits every context.

## 2. Distinguishing Notice, Consent, and Action Authorization

The following concepts can appear on the same screen while answering different questions:

| Component | Primary Question | Example |
| --- | --- | --- |
| Notice of data processing | What does the system do with data and what must the user know? | Explaining file submission to the support team |
| Choice or consent | What choice did the user make for a purpose under applicable policy? | Enabling product promotional emails |
| Authentication | Who is the caller? | Support staff login session |
| Authorization | Which operations may the caller perform on which objects? | Staff member can read only files of assigned tickets |
| Business contract | Does the operation meet functional preconditions? | Accept only supported file types and sizes |

Displaying a notice does not mean the user has consented. Clicking a button also does not mean every processing purpose is permitted. Consent, when chosen as a condition for a purpose, requires its own requirements and evidence.

Do not place an "I have read this" checkbox and use that same value to enable advertising, data sharing, and profile access. A UI event does not replace policy decisions or server-side authorization checks.

Conversely, do not assume all data processing requires the same consent mechanism. Specifications must separate notifying users from the permitting conditions defined for each purpose.

For instance, clicking "Send file" expresses the support feature's action of submitting a file. Clicking that button does not create consent for an unrelated advertising SDK.

## 3. Defining Objectives, Risks, and Notice Scope

### 3.1. Transparency Goals Must Tie to Actual Operations

Some objectives that can translate into requirements include:

- Users know what categories of data are about to leave their device in the current operation.
- Users can distinguish information needed for the feature from optional purposes.
- The displayed notice matches the active data-processing configuration.
- Users can locate full details and contact channels without guessing.
- Operations can identify which notice version was provided when an issue occurs.
- Changes to processing flows do not go live alongside an outdated notice.

Do not set a goal that "everyone reads the full policy." Systems can deliver content, test accessibility, and study comprehension; they cannot infer full understanding by every individual from a page view.

### 3.2. From Risks to Control Points

| Risk | Requirement to Specify | Appropriate Evidence |
| --- | --- | --- |
| Collection occurs before necessary explanation | Bind notice to the exact start boundary of the flow | Display order and requests in test flows |
| Generic copy does not reflect feature | Link notice to processing purpose and data categories | Traceability table to processing catalog |
| Users mistake file upload for enabling ads | Separate notice and choices by purpose | Check choice state before and after action |
| New SDK runs under old notice | Coordinated release controls between config and copy | Version combination and feature flag tests |
| Cache serves wrong copy for tenant or language | Define full variant dimensions and cache keys | Multi-tenant, multi-locale, and config test cases |
| Full details inaccessible via keyboard | Design accessibility across the entire journey | Keyboard and assistive technology testing |
| Notice evidence logs extra personal data | Minimize telemetry data and retention | Event schema and actual log inspection |
| Notice content tampered with | Manage edit permissions, content source, and release | Approval history, release integrity checks |

Notices alone do not prevent data misuse. They must pair with corresponding controls on collection, authorization, sharing, retention, logging, and recovery.

## 4. Drawing Inputs from the Processing Inventory

Do not start by copying a long generic policy and inserting the product name. First establish what the system actually processes.

An input table for a feature may include:

| Attribute | Question to Answer |
| --- | --- |
| Affected people or groups | Registrants, existing customers, employees, or subjects whose data others provide? |
| Data sources | Direct user entry, device telemetry, integrated systems, or imported records? |
| Data categories | File content, contact details, device identifiers, or which metadata? |
| Purposes | Which specific feature does each data category serve? |
| Start timing | Page load, file selection, submit click, or background job execution? |
| Destinations and accessing parties | Which internal services, operational teams, vendors, or recipients? |
| Retention | How are policies, start clocks, and copies managed? |
| Processing conditions | Which policy conditions and choices must be satisfied? |
| User controls | Can users skip, change choices, request support, or use an alternative? |
| Exceptions | Error handling, backups, disputed tickets, or defined special cases? |
| Owners | Who approves the copy and who owns the technical flow? |

From this table, decide what goes into the short contextual notice and what belongs in the full details.

If engineering does not yet know how long data is kept, do not write "kept only as long as necessary" as a substitute for a decision. An enforceable, approved policy is needed; the notice must describe that policy in user-understandable terms.

Do not add a vendor or processing type to a notice merely because the product might use it later. Conversely, do not omit an active processing path just because it runs in a background job rather than the main UI.

## 5. Identifying Who Must Be Notified and at What Point

### 5.1. The UI User Is Not Always the Data Subject

An employee may enter a customer's profile, a business may import an HR roster, or a user may upload a file containing someone else's information.

The specification must determine:

- Which groups receive notices directly in the product.
- Whether there are data subjects who never interact with the UI.
- Which party is responsible for informing those groups under applicable policy.
- Delivery channels, triggers, and required recording mechanisms.
- Limits of evidence when a notice is delivered through another party.

Do not assume showing a modal to the importer notifies everyone appearing inside the file. Nor should you automatically choose bulk email sending as a default technical action; channel and responsibility must be defined in the design.

### 5.2. Mapping Processing Start Points

```text
Open application
    -> load assets and issue technical requests
    -> may initialize SDKs per configuration

Open support feature
    -> display contextual explanation

Select file
    -> preview locally or begin upload, depending on design

Click submit
    -> transmit content and metadata to service

Background job
    -> process, forward, or clean up data
```

If the app uploads automatically as soon as the user selects a file, a notice appearing only at the "Submit" button arrives too late for a requirement stating "before sending file contents."

Observe actual runtime behavior. An action designed as a local preview can inadvertently call external services or trigger temporary uploads.

### 5.3. Do Not Set an Unachievable Gate

Upon loading a web app, infrastructure may already receive network addresses and request metadata. Therefore, do not write an absolute requirement that "no data of any kind is processed prior to displaying the notice" if the architecture cannot satisfy it.

Specify the exact flows to govern: for instance, do not initialize optional SDKs, do not send precise location, or do not upload file contents prior to agreed preconditions.

Technical processing occurring on the very first request still belongs in the inventory and appropriate disclosure text. Do not exclude it from scope merely to make a UI criterion easier to pass.

## 6. Designing Layered Content

A helpful structure pairs a brief contextual notice with easily accessible full details.

| Layer | Core Content | Verification Point |
| --- | --- | --- |
| Immediate context | Data about to be sent, purpose, and direct choices | Appears at the right step; not obscured or shown after the request |
| Feature details | Accessing parties, retention, controls, and related scenarios | Link navigates to the right section; content matches the feature |
| General information | Operating entity, processing categories, and contact channels per defined scope | Reachable from appropriate entry points; identifiable version |

A short notice must not be an empty phrase like "we value your privacy." It must help users predict what is about to happen.

Categories to evaluate for inclusion:

- Who operates or bears responsibility for the described activity.
- Data categories and collection sources.
- Purposes and processing conditions under applicable policy.
- Parties or categories of recipients granted access, including relevant vendors.
- Agreed retention principles or periods.
- Choices, impacts of choices, and how to modify them when available.
- How to ask questions, request support, or exercise rights per defined workflows.
- Characteristics such as cross-environment processing, transfers, or automated decisions if genuinely in scope.
- Effective date and version identifier when needed for operations.

This list is a design input, not a claim that the same set of copy and presentation always suffices for every product.

Full details must not contradict the short summary. If the summary says "only the support team reads files" while full details allow other teams to read them, fix the design or wording before release.

## 7. Contextual Notice Example and Application Conditions

Suppose a support feature has agreed upon the following policies for an illustrative environment:

- Receives user-selected file contents and upload metadata required for operations.
- Uses the file to resolve the corresponding support ticket.
- Assigned support staff and the configured storage vendor have design-scoped access roles.
- Active files are scheduled for deletion within 30 days after ticket closure, barring policy-documented exceptions.
- Backup copies follow a separate lifecycle of at most 90 days from backup creation and are not used for routine support operations.
- Users can submit a description without attaching a file.

These numbers belong solely to the hypothetical case; they are not default retention periods or rules for other systems.

A short notice could read:

> When you send a file, we receive the file contents and technical upload details to handle this support ticket. The assigned support team and the service's storage provider access data as needed for their duties. You can submit a description without attaching a file. View details on retention, involved parties, and how to contact us in the "Support Ticket Data" section.

In the details section, accurately explain the 30-day trigger, exceptions, and backup lifecycle. Do not shorten it to "all copies are deleted after 30 days" when architecture and policy do not guarantee that.

The UI may also remind users to submit only information needed for the support issue and redact unnecessary parts. That reminder does not shift full responsibility for safe handling onto the sender.

The "Send file" button must be labeled accurately for its action. Do not rename it "Agree to all" if the feature is not a separately specified consent decision.

## 8. Representing Links Between Notices and Processing Activities

Notices must bind to runtime configuration rather than sitting in disconnected documents. An illustrative configuration record in the lesson:

```yaml
processingId: support-attachment-upload
processingRevision: 4
noticeId: support-attachment-context
noticeSemanticVersion: "3"
noticePresentationRevision: "2"
locale: vi
dataCategories:
  - user-selected-file-content
  - upload-technical-metadata
purposeIds:
  - resolve-support-ticket
retentionPolicyRef: support-attachment-retention-v2
recipientPolicyRef: support-attachment-recipients-v1
entryPoint: support.ticket.attachment
displayBoundary: before-file-content-upload
choicePolicyRef: support-attachment-processing-policy
fullNoticeSection: support-ticket-data
```

This is a linkage model for discussion, not a mandatory framework schema.

Key fields:

- **processingId and processingRevision:** which processing activity runs and which configuration applies.
- **noticeSemanticVersion:** version of copy carrying substantive meaning about data processing.
- **noticePresentationRevision:** layout or phrasing changes that do not necessarily alter meaning.
- **locale:** the actual language version delivered.
- **purposeIds:** described purposes; does not grant permission for those purposes by itself.
- **policyRef:** links to approved policies, avoiding hardcoded divergent values across codebases.
- **displayBoundary:** timing verifiable via specific events or requests.

If configuration changes recipients or retention periods, evaluate whether the notice remains accurate. Never check only that `noticeId` exists and assume all revisions of a processing activity are compatible.

For multi-tenant or multi-variant products, specify which factors may customize copy. Allowing tenants to author custom text also requires edit permissions, verification, and suitable configuration limits.

## 9. Execution Flow: Separating Display Conditions from Processing Conditions

An illustrative flow:

```text
Identify active processing activity and configuration
        |
        v
Select contextual notice matching context, version, and locale
        |
        v
Verify content availability and display at agreed boundary
        |
        v
Offer separate choices if the activity requires choices
        |
        v
Evaluate processing conditions, object permissions, and choice state
        |
        v
Execute operation if all applicable conditions allow
```

Pseudocode illustrating the separation of decisions:

```text
plan = processingRegistry.resolve(feature, tenant, deployment)
notice = noticeCatalog.resolve(plan, effectiveLocale)

if plan.requiresContextNotice and not notice.isCompatibleAndAvailable:
    blockFeatureAccordingToContract()
    recordMinimalDeliveryFailure()
    return

renderNoticeAtRequiredBoundary(notice)

decision = processingPolicy.evaluate(
    plan,
    callerPermissions,
    objectScope,
    independentUserChoices
)

if decision.permitted:
    executeFeature(plan)
else:
    returnPolicyDefinedOutcome()
```

The render function must not automatically record "consented." Opening the details section must also not alter choices for unrelated purposes.

A UI guard can prevent official clients from uploading before the notice is ready. It does not prove a client cannot be modified. The server must still enforce authorization, processing conditions, and required states independently of any client-sent "notice displayed" event.

If a feature contracts to record a notice step, specify how it links to the active session and the trust limits of that evidence. Never turn a `noticeShown` flag in a request into permission to access data.

For optional SDKs, verify load timing, initialization, identifier assignment, and event emission per configuration. Delaying only business events while the SDK already transmits metadata fails when the goal is to block the entire SDK flow.

## 10. Presentation, Accessibility, and Language

### 10.1. Placement and Clarity

UI requirements should describe placement by user journey rather than coordinates alone:

> At the file confirmation step, the contextual notice sits in the same area as the submit action and appears before any request carrying file contents.

Content must not be hidden behind banners, tucked into hard-to-discover tooltips, or shown only on validation errors. On small screens, preserve readability and access to details.

Not every notice needs to be a modal. An inline notice in the right place may be better. Form must follow criticality, length, and the actual decision step.

### 10.2. Accessibility

Test cases can include:

- Navigating to links and choices via keyboard.
- Logical focus order without getting trapped inside the notice component.
- Screen readers recognizing headings, body text, and action labels.
- Increasing text size does not clip content or obscure buttons.
- Not relying solely on color to convey choices or error states.
- Links to full details have descriptive accessible names, not just an icon.
- After closing full details, the user returns to the exact step they were on.

A pretty screenshot does not prove these properties.

### 10.3. Localization and Fallbacks

Decide where effective locale comes from, which setting takes priority, and what happens when a translation is missing. Translating only a heading while leaving core content in another language must be recorded accurately rather than treated as fully localized.

Example contract for a high-risk feature: if an approved Vietnamese notice for the current revision is unavailable, that feature temporarily withholds sending data; the UI explains the error and offers a workaround. This is a feature-specific design choice, not a conclusion that all products must block identically.

Locale codes, copy versions, and detail links must move together. Caching solely by `noticeId` can serve English copy to a user needing Vietnamese or another tenant's copy.

## 11. Notice Changes and Versioning

### 11.1. Classifying Changes by Meaning

| Change Type | Example | Review Needed |
| --- | --- | --- |
| Presentation | Fixing typos, layout, or link labels | Does it alter meaning, accessibility, or evidence? |
| Processing substance | Adding a purpose, recipient, or data category | Must users be re-notified, choices changed, or old flows halted? |
| Operational | Changing contact channels, paths, or component names | Do active links, history, and journeys remain accurate? |
| Retention policy | Changing periods or retention rules | How are enforcement systems and existing data affected? |
| Translation | Fixing phrasing that distorted meaning | Which language variants need updates and remain compatible? |

Do not assume changing `noticeSemanticVersion` automatically invalidates all prior choices. Impact on choices or processing conditions is a separate policy decision.

Nor assume old choices always suffice for new purposes. Inspect original scope, current policy, and approved transition requirements.

### 11.2. Synchronizing Content Releases with Features

A workflow might require:

1. Processing owner updates the catalog and describes changes.
2. Policy owner confirms copy and impact on choices.
3. Product and content teams verify phrasing, localization, and journeys.
4. Engineering links the feature revision to a compatible notice version.
5. Testing covers both active configurations and upcoming release configurations.
6. Notice activates prior to or alongside enabling the feature per plan.
7. Monitoring tracks delivery failures, caching, and post-release data behavior.

If code is rolled back, verify the notice remains accurate for the restored configuration. Never serve an older notice promising less while a newer SDK or sharing flow continues running.

### 11.3. Purposeful History Retention

History helps establish what copy was in effect and resolve inquiries. Store actual copy or immutable references to releases; a URL always pointing to "latest" cannot reconstruct past notices.

Artifact hashes may be stored for verification, though a hash cannot substitute for the reproducible copy itself. It must be possible to retrieve the corresponding artifact and verify the exact locale, tenant, and configuration variant.

Permissions to edit, approve, and activate notices must be controlled according to risk. Do not allow a single content account to silently alter both notice copy and processing configuration to hide expanded collection.

## 12. Notice Delivery Evidence and Limits of Inference

### 12.1. Distinguishing Evidence Levels

| Event | Can Support Proving | Does Not Prove by Itself |
| --- | --- | --- |
| Content published | An artifact was activated | A specific user saw it |
| API returned notice successfully | Content was sent to client | Client rendered it or user read it |
| Client reported render success | Official client reported placing content in UI | Content was in viewport, understood, or client wasn't spoofed |
| User opened details | User interacted to open content | Read everything or consented to all purposes |
| User confirmed a step | Performed action per that step's contract | Authorized data access or implied an unspecified consent |
| Comprehension testing | A user sample understood to a measured level | All future individuals will understand |

High page-open rates do not prove transparency goals are met. Conversely, missing telemetry does not always prove the notice failed to appear: analytics could be blocked or the network could fail.

### 12.2. Minimizing Data in Evidence Records

An illustrative event schema:

```text
eventId
eventType
processingId
processingRevision
noticeId
noticeSemanticVersion
noticePresentationRevision
effectiveLocale
entryPoint
clientBuild
deliveryOutcome
occurredAt
subjectReferenceIfRequired
```

Include personal identifiers only where a defined need exists. Many deliverability checks can use aggregate metrics or short-lived session references instead of full user profiles.

If events must link to a person or session, that reference can still constitute personal data. Replacing an ID with a hash does not automatically make the record anonymous.

Do not log file contents, form values, login tokens, or full requests merely to prove a notice was shown. Evidence records need their own access controls, retention limits, and deletion workflows.

Client-supplied timestamps have limited trustworthiness. For requirements needing temporal reconciliation, distinguish client-reported time from server-received time; never rely on client clocks to assert absolute sequence.

## 13. Error Flows, APIs, Integrations, and Recovery

### 13.1. Error Behaviors Must Have Explicit Contracts

| Scenario | Behavior to Specify |
| --- | --- |
| Contextual notice fails to load | Block or use compatible local copy per feature policy; never silently skip |
| Detail link fails | Observable signal and UI behavior; do not treat full notice as successfully delivered |
| Cache holds stale revision | Detect incompatibility before enabling the corresponding processing flow |
| Current translation missing | Apply decided fallback or block; record actual locale served |
| Telemetry fails | Separate notice delivery failure from evidence recording failure |
| SDK violates deferral config | Do not release or disable flow per operational decision |
| Restore old configuration | Re-verify compatibility across processing, notices, and choices |
| Data deletion request received | Apply policy to related evidence records; do not retain indefinitely by default |

Do not apply one blanket blocking rule to every failure without assessing consequences. If individual evidence is mandatory for a flow, specify behavior when recording fails; if telemetry merely measures delivery quality, do not let measurement failures take down the entire service.

### 13.2. APIs and Headless Channels

For direct APIs, imports, or partner-sourced data processing, define appropriate information delivery channels and party responsibilities. Do not slap a `noticeAccepted` flag onto every endpoint as a generic fix.

Integration docs can explain data and processing flows, yet developer documentation does not prove all data subjects received a notice. Requirements must specify recipient groups and chosen channels.

Mobile or desktop apps may bundle local notice copies for resilience on poor networks. Define rules for version age, compatibility, and when stale bundled copies must stop being used.

### 13.3. Policy Pages Are Data Flows Too

Policy pages can load fonts, images, SDKs, chat widgets, or external services. These components can trigger data processing before the user reads the information.

Include them in testing scope. A page designed to explain privacy should not silently introduce an uncataloged collection path.

Content access permissions also matter. For instance, general information may need to be readable prior to login; a link accessible only after authentication may fail someone evaluating whether to use the service. Internal documentation with separate restrictions must be cleanly separated.

## 14. Sample Requirement Set for Specifications

The IDs below are examples within the support file-upload feature scope. Projects must substitute actual entry points, scopes, thresholds, and owners.

| ID | Requirement | Acceptance Evidence |
| --- | --- | --- |
| NTC-01 | Every in-scope processing activity maps to a notice, audience, entry point, and owner | Traceability matrix and catalog of active processing activities |
| NTC-02 | Contextual notice appears prior to any request carrying file content across all official client upload paths | Inspect UI and request order across file picker, drag-and-drop, retry, and form submission |
| NTC-03 | Notice states accurate data categories, purposes, and direct choices; full details reflect approved recipients and retention | Compare copy against runtime configuration and corresponding policies |
| NTC-04 | Viewing, opening, or confirming a notice does not alter choices for unrelated purposes | Compare choice states and SDK behavior before and after interaction |
| NTC-05 | Client selects exact variant by locale, tenant, and processing revision; cache never mixes variants | Configuration combination tests and cache-key inspection |
| NTC-06 | Do not start processing flow when compatible notice version is missing if feature policy requires notice at that boundary | Fault injection and verify zero corresponding data requests |
| NTC-07 | Detail links function and remain accessible via keyboard and assistive technologies across supported journeys | Interaction testing on target devices and release builds |
| NTC-08 | Changes to purposes, data, recipients, or retention undergo impact review prior to activation | Approval history and compatible version mappings |
| NTC-09 | Previously active notices can be reproduced by locale and corresponding variant | Retrieve artifacts from version records and inspect copy |
| NTC-10 | Evidence records contain no file contents, sensitive form data, or auth tokens | Schema inspection and log checks across success, error, and retry paths |
| NTC-11 | Reporting separates publication, delivery, rendering, interaction, and user choices | Reconcile event definitions with dashboards and test cases |
| NTC-12 | Rollbacks and restores never leave newer processing configs running alongside outdated notices | Version swap drills and post-restore flow verification |
| NTC-13 | Headless entry points have defined notice responsibilities and channels per policy | Review API, import, partner, and information-delivery workflows |
| NTC-14 | Notice edit and activation permissions are controlled; changes retain audit history | Permission checks, history, and ability to reproduce releases |

Concretizing NTC-02:

> For supported desktop and mobile web builds, selecting or dragging a file produces only a local preview before the confirmation step. Requests containing file contents are emitted by the official client only after a compatible contextual notice has rendered and the user initiates submission. Test cases must observe temporary upload requests and retry requests, not solely the final ticket-submit endpoint.

Concretizing latency: in a test environment with documented device, network, and build parameters, p95 time from opening the attachment step until the notice copy is readable does not exceed 500 ms. This is an illustrative product threshold; separate thresholds are needed for network failures, caches, and local fallbacks if any. An HTTP 200 response alone does not prove copy is readable on screen.

## 15. Test Matrix and Conclusion Criteria

| Case Group | Stimulus | Oracle and Observation Points |
| --- | --- | --- |
| Normal flow | Open attachment step and submit synthetic file | Correct notice appears prior to request carrying file contents |
| Premature upload | Pick file, drag-and-drop, or paste content | Zero temporary uploads prior to agreed boundary |
| Notice load failure | Fault the content source in test environment | UI and data flow follow defined failure contract |
| Missing translation | Select locale lacking compatible revision | Approved fallback or block applied; evidence logs actual locale |
| Stale cache | Serve old notice after feature flag change | Feature requiring new copy does not activate if incompatible |
| Multi-tenant | Two tenants with distinct policies | Copy and caches never bleed variants |
| Independent choices | Open notice, close details, click send file | Advertising purposes or out-of-scope SDKs are not enabled |
| Authorization | Call API as unauthorized caller | Server denies per policy despite `noticeShown` flag in request |
| Accessibility | Navigate via keyboard, screen reader, and enlarged text | Readable, able to open details, and returns to exact step |
| Details page | Open content prior to sign-in when required by scope | Correct page loads, not blocked by unintended login wall |
| Logging | Execute success, failure, and retry with marker in file | Content marker absent from forbidden telemetry channels |
| Evidence | API succeeds while renderer or telemetry fails | Delivery is not conflated with render or consent |
| Rollback | Restore prior build or configuration | Notice, processing, and choices remain a permitted combination |
| Integrations | Import or send data via partners | Responsibilities, channels, and evidence match agreed scope |

Suites must use synthetic data and inspect requests in controlled environments. If markers are needed to trace paths, never use real personal data as markers.

Never conclude PASS merely by finding a policy link in the DOM. Check which copy, which version, what timing, which entry point, and actual data behavior.

If background requests cannot be observed or a supported device is unavailable for testing, mark the result as insufficient evidence or not executed. Never count those cases as passed.

Comprehension studies can supplement technical checks: assign participants a task and ask what data will be sent, why, and what choices they have. Define sample, questions, and evaluation criteria upfront; these findings complement technical testing rather than replacing it.

## 16. Case Study: Adding Behavioral Analytics to Support

A platform already displays a notice for support file uploads. The product team wants to measure behavior to improve the screen and proposes a new SDK. The SDK initializes on page load and sends device identifiers and interaction events to a vendor.

### 16.1. Problem Analysis

The file-upload notice describes ticket handling and file contents. It does not cover analytics purposes, device identifiers, the new recipient, or SDK startup timing.

Adding "we may use data to improve the experience" while leaving every technical choice untouched does not solve this. Actual transmitted data, concrete purposes, processing conditions, and applicable choices must be defined.

### 16.2. Decisions and Traceability

| Decision | Impact on Requirements | Verification Case |
| --- | --- | --- |
| Separate analytics activity from file upload | Distinct `processingId` mapping and contextual notice | Sending a file does not automatically enable analytics state |
| Lock SDK activation conditions | Check beyond merely displaying a notice | Unqualified callers or sessions do not initialize/send within blocked scope |
| Add data and recipients to copy | Synchronize policies and notice versions | Reconcile SDK requests against approved catalog |
| Keep support working when analytics is disallowed | Define corresponding business behavior | Submit ticket successfully with analytics disabled |
| Controlled rollout | Pair SDK revision, feature flag, and notice | Old builds, stale caches, and partial rollouts handled properly |
| Minimize evidence telemetry | Do not use sensitive data itself as measurement event | Inspect logs using synthetic markers |

If testing reveals the SDK fires requests immediately upon module import, disabling app-level events is insufficient to defer the full SDK flow. Fix load/init boundaries, SDK configuration, or pick another approach.

This case shows that notice requirements must tie to architecture. Accurate copy combined with wrong collection timing still fails the feature's criteria.

## 17. Specification Exercise

An onboarding intake app lets users enter a phone number, attach identity documents, and submit data to a processing team. A partner also runs an import job. The notice page currently uses a single cache key for all languages, and the product team wants to add a behavioral tracking SDK.

Complete the following:

1. Inventory processing activities and data subject groups, including those not using the UI.
2. Identify when data transmission starts in each flow, including temporary uploads and SDKs.
3. Draft a short contextual notice and specify which details go into the full section.
4. Separate notice requirements from user choices, authorization, and business validation.
5. Design the mapping across `processingRevision`, `noticeSemanticVersion`, `locale`, and policies.
6. Specify behaviors for missing translations, broken links, or stale cached versions.
7. Define minimal evidence; state clearly what the evidence cannot prove.
8. Write at least six test cases with oracles, including premature upload and non-activation of unrelated choices.
9. Describe release, rollback, and retrieval of historically effective copy.
10. Create a traceability table linking risks to requirements, implementing components, and acceptance evidence.

The output should ensure users receive timely information while enabling engineering, QA, and operations to determine unambiguously which notice must accompany each processing activity.
