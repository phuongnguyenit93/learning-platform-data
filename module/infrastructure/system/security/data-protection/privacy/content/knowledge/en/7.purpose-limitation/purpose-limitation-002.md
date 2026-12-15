# Specifying purpose before collection

> **Chapter:** Purpose Limitation  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy throughout the personal data lifecycle, from purpose specification, data minimization, transparent notice, and subject rights to Privacy by Design, sharing management, retention, deletion, and privacy impact assessment.  
> **Audience:** Product Managers, Business Analysts, software and data engineers, Security, Legal/Privacy, QA, and system operators.  
> **Deliverable:** A processing purpose description specific enough to determine necessary data, design features, notices, and tests prior to collection.

## 1. Why specify purpose **before** collecting data?

A product team builds a webinar registration form. Initially, the team only needs an email address to send the ticket. Later, they add date of birth, phone number, company name, and job title reasoning that "we might need them later for analytics." Once those fields exist in the system, another team wants to use them for marketing, customer segmentation, or sharing with partners.

The problem does not necessarily start with a security attack. It starts **before hitting the save button**: the organization has not clarified why each category of data is needed, what it will be used for, where processing boundaries lie, and when use stops. Data collected out of habit tends to be retained too long, reused unexpectedly, and makes it hard for users to understand their privacy.

**Specifying purpose before collection** means clearly, specifically, and verifiably describing **what outcome the data processing activity will achieve and why that activity is necessary**. The purpose must be evaluated under the applicable legal framework and be explainable to the people whose data is involved. Only from the purpose do we decide which fields to collect, who receives them, how to notify, processing conditions, retention limits, and operational controls.

The thinking sequence should be:

1. What specific business outcome do users or the organization need to achieve?
2. Which processing activity is genuinely needed to achieve that outcome?
3. Can it be done **without collecting personal data** or by collecting less?
4. If data is needed, which data categories and subject groups are involved?
5. Which legal bases, processing conditions, and transparency obligations must be verified?
6. Under what boundaries is data used, shared, stored, and deleted?
7. What technical measures and tests prove the system adheres to the specified scope?

**Learning outcomes:** After this lesson, you can write specific processing purposes; distinguish purpose from features, means, legal bases, and general business interests; map purposes to data fields; identify secondary purposes; design a change-approval workflow; and test boundaries in the system.

## 2. Distinguishing purpose from closely related concepts

| Concept | What question does it answer? | Example in webinar registration |
| --- | --- | --- |
| **Business need** | What overall outcome does the organization want? | Host an effective webinar and increase attendance |
| **Data processing purpose** | What specifically is an individual's data used for? | Send a confirmation ticket to the registrant's email address |
| **Feature** | What product functionality is being built? | Registration form, email delivery, ticket scanning |
| **Means of processing** | Which systems or tools process the data? | Registration API, database, queue, email provider |
| **Legal basis / processing condition** | Under applicable rules, why is processing permitted and what requirements must be met? | Must be verified by Legal/Privacy for ticket delivery, marketing, or analytics |
| **Data categories** | What data is collected or generated? | Email, ticket code, registration timestamp |
| **Safeguards** | How are exposure, misuse, or scope creep reduced? | Authorization, limiting outbound fields, access control, deletion upon expiry |

**Purpose is not legal basis.** "Sending event tickets" describes a purpose; "consent was obtained" is a statement about a basis or condition, which must be checked under applicable rules and context. Do not assume every purpose must or can rely on consent.

**Purpose is also not a technology name.** "Collecting data via an analytics SDK" describes the means. A more specific purpose is "counting drop-off rates at each registration step to identify steps needing improvement," and one must still examine whether device IDs or individual behavioral histories are genuinely needed.

## 3. What characteristics should a good purpose have?

The *purpose limitation* principle generally aims at specifying purposes that are **specific, explicit, and aligned with applicable rules**, then limiting data use to those purposes. Evaluation methods and compatible further-processing cases depend on the legal framework; a single descriptive sentence alone cannot conclude lawfulness.

### 3.1. Specific enough to decide which data is necessary

"Improve experience" is too broad. That purpose does not help engineers decide whether email, date of birth, precise location, or click history is required. "Measure checkout step completion rate per session over 7 days to find UI bugs" is more specific; afterward, the team must still evaluate whether the granularity, identifiability, and 7-day window are truly necessary.

### 3.2. Clear to people outside the project

The purpose must be understood fairly consistently by reviewers, implementers, and users. Avoid writing with project codenames or obscure technical jargon, such as "user enrichment pipeline" or "growth intelligence." Replace them with recognizable actions and outcomes: "Send schedule-change alerts to the registered email."

### 3.3. Bounded regarding processing, subjects, recipients, and time

The more a purpose involves multiple data types, recipients, or inference activities, the more clearly its boundaries must be described. An organization can describe the purpose in sufficient detail internally and explain it concisely and understandably in the individual notice; the two documents must **align with each other**.

### 3.4. Verifiable against actual operations

Testers must be able to identify which systems process the data and which behaviors fall outside boundaries. For example: "Email is used to send tickets" leads to checking whether emails are automatically pushed into marketing lists or analytics events.

### 3.5. Pre-determined with an accountable owner

Teams should not collect first and later write a broad justification to legitimize any data use. Purposes must be documented at the design stage, have a business owner, and be reviewed when data or usage changes.

### Phrasing comparison table

| Weak description | Problem | Better purpose description |
| --- | --- | --- |
| "Improve service" | Does not state what data is processed to improve what | "Aggregate ticket-delivery errors by device type to fix registration confirmation failures" |
| "Analyze user data" | Unclear outcome, timeframe, or tracking capability | "Count completions per registration step to identify where users abandon" |
| "Marketing and communications" | Bundles multiple activities that may have different processing conditions | "Send new event newsletters to addresses eligible to receive newsletters" |
| "System security" | Overly broad if used to collect everything everywhere | "Record failed logins and abuse signals to detect unauthorized access" |
| "AI personalization" | Unclear subjects, inputs, outputs, consequences | "Recommend courses from topics selected by the learner within the recommendation feature" |
| "Use data as needs arise" | No boundary to test against | Not yet a purpose; each emerging activity must be separately specified before deployment |

The entries in the last column are **starting points for evaluation**, not self-proving that the activity is permitted or that all proposed data is necessary.

## 4. Eight-step process to specify purpose before writing forms or APIs

A concise practical workflow can follow eight steps and produce a **purpose register** linked to the data inventory.

### Step 1 — Identify the business outcome and user need

Write the feature in the user's language. For example: "Attendees need a ticket code to enter" or "Support needs to troubleshoot when ticket emails do not arrive." Separate core purposes from optional ideas like marketing or behavioral analytics.

**Question:** Without personal data, which feature cannot function? Can it be replaced by temporary tokens, aggregate counts, or local on-device operations?

**Output:** list of desired outcomes; each purpose has a proposer and rationale.

### Step 2 — Translate needs into distinct processing activities

For each outcome, specify actions on data: create registration, send ticket, record delivery status, detect anomalous login, aggregate completion counts. Distinguish activities mandatory to deliver functionality from secondary activities not yet decided.

One feature may need several purposes; conversely, one purpose may encompass several operations like collecting, verifying, sending, and deleting data. Split finely enough so conditions, data, and recipients are not vaguely bundled.

**Output:** each activity has a temporary purpose code and a one-sentence description.

### Step 3 — Identify subject groups and necessary data

Ask whom the data concerns: registrants, attendees registered on someone's behalf, operations staff, or unauthenticated visitors. For each field, establish its **necessary link to the purpose**; a field that is "useful for analytics" is not automatically necessary to provide the function.

For fields whose necessity is not yet proven, **do not include them in default collection**. They can be recorded as a proposed secondary purpose requiring separate assessment.

**Output:** table of purpose – subject – data – necessity rationale – lower-data alternative.

### Step 4 — Define actual uses, recipients, and practical boundaries

Record who will read, edit, export, or receive data; whether there are third-party services, SDKs, analytics warehouses, or derived data. Data passing through APIs or queues is also an activity to examine, even without long-term storage at the source.

**Output:** flow map for the purpose; system boundaries, recipients, access rights, and unverified points.

### Step 5 — Review legal basis and conditions under applicable law

Legal/Privacy identifies the legal regime and corresponding requirements: processing basis, information to disclose, roles of parties, sharing conditions, subject rights, representative/child issues, and whether an impact assessment or special procedure is needed.

**Do not automatically fill in "consent obtained"** in the record just to complete a field. If no conclusion exists, record "pending verification," owner, and due date. Unmet mandatory conditions must be resolved before deploying the corresponding processing.

**Output:** authoritative legal conclusion or conditions and list of open items.

### Step 6 — Design boundaries, notices, and lifecycle

Lock in data types, permitted actions, default states, recipients, retention periods, and end-of-processing actions. Ensure notices describe the exact purpose without overly broad wording; rights mechanisms can locate data per purpose, including copies and relevant processors.

**Output:** actionable Privacy by Design requirements and operational conditions.

### Step 7 — Turn purpose into acceptance criteria and tests

For example, if the purpose is sending tickets: the phone number field does not appear in the API when unneeded; emails are not automatically pushed to marketing lists; analytics events contain no form content; unauthorized staff cannot export all emails; expired records are handled per policy.

**Output:** test cases and evidence enforcing the agreed boundaries.

### Step 8 — Record decisions and re-evaluation triggers

Store the purpose version, accountable owner, systems used, processing conditions, approved decisions, and changes triggering re-review: new data fields, new purposes, new subject groups, SDKs, recipients, inference algorithms, retention periods, or new storage locations.

**Output:** purpose register linked to the feature brief, data inventory, data map, and release checklist. Updates must occur **before** using data for a new purpose.

### Decision flowchart

~~~mermaid
flowchart TD
    A["User need and business outcome"] --> B["Specific processing purpose"]
    B --> C["Subject groups, necessary data,<br/>and lower-data alternatives"]
    C --> D["Processing flows, recipients,<br/>and usage boundaries"]
    D --> E["Review legal conditions,<br/>transparency, and individual rights"]
    E --> F{"Sufficient conditions<br/>and evidence met?"}
    F -->|"Not yet"| G["Narrow scope, adjust design,<br/>or resolve open items"]
    G --> C
    F -->|"Yes"| H["Design controls,<br/>test, and release"]
    H --> I{"Any change in purpose<br/>or processing?"}
    I -->|"Yes"| B
    I -->|"No"| J["Monitor and review periodically"]
~~~

## 5. From purpose to each data field: proving necessity

Consider an online webinar registration app. Purpose **P-REG** is creating registrations and sending tickets, **P-OPS** is operations and troubleshooting, **P-NEWS** is sending future event newsletters, and **P-METRICS** is aggregating registration completion rates.

| Field / data | P-REG: send ticket | P-OPS: operations | P-NEWS: newsletter | P-METRICS: metrics | Suggested decision |
| --- | --- | --- | --- | --- | --- |
| Ticket recipient email | Recipient address needed in email delivery design | Used only to extent needed to investigate delivery issues | Processed only when separate conditions are met | No need to include email in aggregate reports | Collect for P-REG; block automatic copying to other purposes |
| Display name | Needed only if check-in operations truly require it | No need to log full names | Not needed by default | Not needed | Make optional or remove if tickets only need codes |
| Random ticket code | Needed to verify attendance | May be needed to look up errors within scope | Not needed | Counts can be used | Do not embed email directly in URL/ticket code |
| Phone number | Not needed in email-template ticket delivery flow | Not needed by default | Not needed | Not needed | Do not collect "just in case" |
| Date of birth | Not needed unless separately verified business conditions apply | Not needed | Not needed by default | Not needed | Remove from form if no specific purpose exists |
| Step completion timestamp | Not necessarily stored at person level | May help limited error investigation | Not needed | Minimal or aggregate events can be used | Separate measurement flow from registration records |
| IP or anomalous access signals | Not needed by default alongside ticket records | May be needed for system protection with appropriate limits | Not needed | Full storage not needed | Separate log types, permissions, and retention; review separate conditions |

**Reading the table properly:** "Needed" here is a technical assessment for an **illustrative scenario**, not a legal conclusion or mandatory requirement for every product. If the system uses SMS to send tickets, phone numbers may be needed for a different activity; then the corresponding purpose must be described, assessed, and notified. Similarly, security purposes must be specified and appropriately bounded, not turned into an excuse to collect arbitrary fields.

### Practicing the "what if we drop this field?" question

For each field, answer:

1. Without the **field**, which function genuinely breaks?
2. Can it be replaced by **less identifying data**?
3. Can the result be computed via aggregation instead of storing individual activity sequences?
4. Are the proposed precision and retention duration justified by the need?
5. Does this field serve **one** purpose or multiple purposes with different conditions?

If unanswered, mark **requires further justification**. Data may be collected for an appropriate purpose yet not be arbitrarily usable for a new purpose afterward.

## 6. Distinguishing primary and secondary purposes

In real products, there is usually a **primary purpose** to deliver a feature and **secondary purposes** such as marketing, in-depth analytics, personalization, model training, or partner sharing. Separating them does not necessarily depend on "required/optional" UI labels; one must examine actual processing activities and applicable rules.

### Examples within the same system

| Activity | Purpose to describe separately | Question before using data |
| --- | --- | --- |
| Send ticket email | Complete registration, deliver event info | How is email used to send tickets to the right recipient? |
| Send product promotional emails | Communications/marketing | Are separate processing conditions met; are recipients informed with appropriate mechanisms? |
| Count registration volume | Measure feature usage | Can aggregate data alone be used instead of identifiable records? |
| Predict preferences | Personalization or profiling | Which inputs are used, who is affected, and is deeper review needed? |
| Send attendee list to partner | Sharing with a new recipient | Which fields does the recipient need, for what, under what conditions? |
| Retain access logs | Detect and handle anomalous behavior | Can logs, viewing rights, and retention be bounded instead of logging full payloads? |

Do not equate "data already exists in the database" with "permitted to be used for any other activity." Technical capability is not a basis for expanding purposes.

### When purposes expand over time

Suppose an app initially collects purchase history to fulfill and support orders. Six months later, the development team wants to use that history to predict likelihood of buying products and send personalized ads.

Before proceeding, the team must:

1. Describe the **new purpose** and specific new data use.
2. Identify input data, subject groups, recipients, models, outputs, and impact.
3. Evaluate whether further processing aligns with the original purpose and applicable legal conditions, or requires another basis, information, or step.
4. Check whether aggregate data, shorter history, local processing, or non-identifying storage can be used.
5. Update notices, purpose register, data inventory/map, controls, retention, and impact assessment if needed.
6. Deploy only once mandatory conditions are verified and fulfilled.

Some legal regimes assess **compatibility of the further-processing purpose** with the original purpose; criteria and exceptions can differ. Do not deduce that all new purposes are banned, or that all new purposes are permitted simply because the organization finds them useful.

## 7. Relationship between purpose, legal basis, and transparency

Specifying purpose clearly is an **input** to selecting and assessing legal basis under applicable rules; notifying individuals; and determining rights, sharing conditions, and retention periods.

### 7.1. Legal basis must be assessed per activity

Do not automatically equate consent with all processing. Across legal frameworks, multiple bases/conditions may exist, while applicability, withdrawal rights, and evidence requirements vary. When undetermined, mark status **pending legal/privacy review**, accountable contact, and points requiring conclusion. Do not collect or process simply because a template field was filled in casually.

### 7.2. Notices must reflect the actual operating system

Users need to understand what data types are processed, for **which purposes**, recipients, and other details as required. A statement like "we may use your information for all business-related purposes" creates no useful operational boundary. Write plainly without obscuring known specific purposes.

### 7.3. Subject rights depend on processing context

A person may request access, rectification, deletion, restriction, objection, or other rights when applicable conditions are met. Systems must be able to **locate data by activity/purpose**, not merely pull one account row. Some data may need continued retention under valid obligations; do not promise immediate total deletion prior to verification.

### 7.4. Do not use security purposes as an unlimited exception

Authentication, investigating unauthorized access, fraud prevention, or fulfilling obligations may require data processing. However, that purpose still needs to be described, with necessity, access limits, logged data, and retention examined under the applicable framework. A "security" label alone does not replace assessment.

## 8. Purpose register template: from description to verifiable decisions

A purpose record should have a **stable identifier** to link feature briefs, data inventories, data maps, notices, retention, impact assessments, and test cases.

| Register field | Content to record |
| --- | --- |
| **Purpose ID / name** | Unambiguous code and understandable name |
| **Purpose description** | What data is used for and what specific outcome is produced |
| **Business owner** | Who is accountable for explaining the need, scope, and changes |
| **Activities and subject groups** | What is collected, transmitted, stored, analyzed; whose data it concerns |
| **Necessary data and alternatives** | Which fields, why needed, lower-data solutions considered |
| **Sources, systems, and recipients** | Where data comes from, where it goes, who can access it |
| **Basis / conditions** | Conclusion from authorized contact or pending verification status |
| **Notice and rights** | Where users are informed, how requests are received and fulfilled |
| **Retention and deletion** | Trigger event starting retention, appropriate policy, copies, recipients |
| **Risks and controls** | Impacts on individuals and mitigation measures |
| **Evidence and status** | Decisions, test cases, verifier, review date |
| **Re-evaluation triggers** | New purpose, new data, new partner, data transformation, retention change |

### Illustrative YAML example

The template below uses metadata and mock data only. Fields must be adapted to reality; **this is not a mandatory legal template**.

~~~yaml
purpose_id: P-REG-001
purpose_name: "Gửi vé xác nhận hội thảo"
description: "Tạo mã vé và gửi xác nhận tới địa chỉ nhận vé đã cung cấp"
business_owner: "Event Operations"
subject_groups:
  - "Người nhận vé"
  - "Người đăng ký hộ nếu dữ liệu liên quan được lưu"
processing_operations:
  - "Nhận thông tin đăng ký"
  - "Tạo mã vé"
  - "Chuyển email và mã vé đến hệ thống gửi thư"
necessary_data:
  - field: "email"
    reason: "Địa chỉ nhận vé trong thiết kế gửi email"
  - field: "ticket_token"
    reason: "Xác thực vé tại cổng tham dự"
not_approved_for_this_purpose:
  - "Sao chép email vào danh sách tiếp thị"
  - "Gửi lịch sử hoạt động sang SDK quảng cáo"
data_systems:
  - "Registration API"
  - "Registration database"
  - "Transactional email service"
legal_or_regulatory_conditions:
  status: "pending_privacy_review"
  owner: "Legal/Privacy"
notice_reference: "pending_review"
rights_handling:
  channel: "Support/Privacy request"
  lookup_method: "Xác minh thích hợp và tìm bản ghi đăng ký"
retention:
  start_event: "event_end"
  policy_reference: "pending_approval"
  downstream_deletion: "pending_vendor_verification"
control_requirements:
  - "Giới hạn trường gửi nhà cung cấp"
  - "Không đưa email vào sự kiện đo lường"
  - "Chỉ nhân viên được phân quyền xem dữ liệu đăng ký"
verification:
  status: "pending_validation"
  evidence: "API payload, test cases, data flow review"
review_triggers:
  - "new_data_field"
  - "new_processing_purpose"
  - "new_recipient"
  - "retention_change"
~~~

### Three points to understand in the template

First, **purpose does not replace decisions on legal conditions**: fields pending review must be resolved before the corresponding activity can deploy.

Second, the "not_approved_for_this_purpose" section articulates behaviors **outside the current purpose scope**; a new activity must be proposed and assessed separately.

Third, data flowing to providers or backups still needs a lifecycle owner. A transactional purpose does not end merely by removing a field from a form.

## 9. Turning purpose into Privacy by Design requirements

Privacy by Design requires setting boundaries from ideation and architecture design. A purpose documented on paper has operational value only when **actual data and usage permissions** reflect those exact boundaries.

### 9.1. Controls at collection points

Render only fields needed for the specified purpose; clearly mark optional parts; do not enable tracking or secondary purposes by default when applicable conditions are unmet. Check API payloads too: hiding a field in the UI while still sending it in requests is not minimizing collection.

### 9.2. Controls at usage points

Establish API/event schema contracts that accept only approved fields. Authorize by job function and purpose, restrict data exports, log access evidence as needed, and strip unnecessary personal data from logs.

### 9.3. Limits on further use and sharing

When an analytics job or partner wants to use a dataset, check the **requested purpose**, minimal data fields, recipients, conditions, and recorded limits. Do not grant access simply because data already sits in the data warehouse.

### 9.4. Purpose-based retention and deletion

The same email address may exist in datasets or activities with different purposes and retention conditions. Therefore, retention policies must examine **each activity**, starting triggers, valid exceptions, and deletion capability in downstream systems. Do not pick one universal number for all data just for operational convenience.

### 9.5. Purpose is a control condition, not just a label on a record

Purpose IDs can be attached to data or pipelines where appropriate, but **labeling does not automatically prevent improper access**. Enforcement policies, permission reviews, and tests are needed. A simple design:

~~~text
Feature request / purpose register
          |
          v
Allowed data fields + recipients + retention
          |
          v
API validation + role-based access + approved event schema
          |
          v
Runtime logging / audits + tests + deletion workflows
          |
          v
Review when purpose or recipients change
~~~

Pseudocode checking data transmission to a recipient:

~~~pseudo
function shareData(request, dataset, recipient):
    purpose = findApprovedPurpose(request.purposeId)
    if purpose is missing or purpose.conditionsUnmet:
        return denyAndEscalate()

    if not purpose.permits(dataset, recipient, request.operation):
        return denyAndEscalate()

    fields = selectOnlyApprovedFields(dataset, purpose, recipient)
    result = sendThroughApprovedChannel(fields, recipient)
    recordMinimumAuditEvidence(purpose, recipient, result)
    return result
~~~

This is **conceptual pseudocode**, not a complete secure design. To apply in practice, organizations must handle authentication, authorization, derived data, error handling, catalog accuracy, confidentiality, monitoring, and authorized exceptions.

## 10. Practical example: a small change creates a new purpose

An online learning platform initially collects learner emails to create accounts and send course and schedule notifications. Later, the Product team wants to use lesson-viewing history and exercise completion times to predict "dropout risk" and send personalized reminders through a notification provider.

### Step 1 — Identify existing purposes

| Code | Current purpose | Expected data categories | Points to check |
| --- | --- | --- | --- |
| P-ACCOUNT | Authenticate, manage learner accounts | Account email/ID, minimal credentials | Authorization, account security, retention |
| P-COURSE | Store progress and confirm course completion | Learner ID, completed lessons, necessary results | Authorized access groups, necessary duration |
| P-NOTICE | Send operational notices about study schedule | Contact channel, notice content | Distinguish mandatory notices from other-purpose messages |

### Step 2 — Write the new purpose instead of "improve experience"

The proposed purpose could be: **"Estimate learners at risk of dropping a course from recent progress and study behavior to suggest appropriate learning support."** This phrasing enables concrete questions about inputs, necessity, inferred labels, impact on learners, notices, and the ability to object or control under applicable rules.

The purpose can be split further into **risk scoring** and **sending personalized messages** if data, recipients, or processing conditions differ.

### Step 3 — Evaluate lower-data options

It is not necessary by default to store all click histories and second-by-second video watch logs. One can consider weekly completion progress, learner self-assessments, or sending general reminders without individual profiling. Each option must be evaluated for effectiveness and impact before selection.

### Step 4 — Review conditions and impact

Legal/Privacy determines the basis/conditions for inference and sending messages; Product confirms the purpose and UX; Security assesses access, logs, and sharing; Data/Engineering describes the pipeline and ability to delete derived data. Evaluate whether the activity creates detriment, unfair classification, or significant impact on learners, and whether a PIA/DPIA is needed in the applicable context.

### Step 5 — Deploy only within verified scope

Before release, establish allowed data, learner conditions, notices, recipients, duration, and test cases; open items have assigned owners. Learner data collected to store progress **is not automatically a permitted source for any new form of profiling**.

### Lesson drawn from the scenario

Purpose expansion often hides inside seemingly small requests: "add a dashboard," "add an SDK," "use existing data to train a model," "send smart notifications." Purpose review helps recognize what changed **before** data is copied or used outside the old design.

## 11. Testing purpose boundaries in the product

If purposes only exist in documentation, engineering teams cannot know whether the system actually behaves properly. Structure test cases by **purpose, flow, recipient, and lifecycle**.

| Test scenario | Expected behavior in illustrative design | Evidence |
| --- | --- | --- |
| User registers for ticket with email | Form and API collect only fields needed for registration | Test payload and schema |
| Ineligible for newsletters | Registration email is not added to marketing list | Outbound events, recipient lists |
| Measurement event is emitted | Does not include email, phone, token, or form content when unneeded | Network requests, analytics events |
| Staff without permission opens email list | Access or data export is denied | Authorization and audit tests |
| A new job wants to send data to a partner | Sent only when purpose and recipient are verified/approved | Workflow review, configuration, and tests |
| Record reaches policy retention expiry | Data undergoes expiry processing in related systems per design | Job results, failure tests, secondary stores |
| Person registered by proxy makes a data request | Appropriate handling channel exists protecting registrant's data | Trial procedure and response logs |
| Pipeline changes fields or purpose | Triggers change review and updates purpose register/data inventory | Change request, approver, new tests |

Do not use real user data for tests when synthetic data can substitute. Test or staging data copied from production can still contain personal data and requires corresponding controls.

## 12. Shared responsibilities in specifying purpose

| Role | Contribution | Deliverables |
| --- | --- | --- |
| **Product/Business** | Defines business outcome, user behavior, primary/secondary purposes, and lower-data options | Feature brief, purpose description, rationale per data type |
| **Legal/Privacy** | Evaluates legal conditions, transparency, individual rights, purpose changes, and PIA/DPIA needs | Conclusions/conditions, open items, handling contacts |
| **Security** | Assesses access, sharing, inference, log, vendor risks, and boundary enforcement | Threat/risk review, authorization and monitoring requirements |
| **Engineering/Data** | Verifies schemas, APIs, pipelines, minimization capability, destinations, retention/deletion | Data flows, designs, configurations, technical tests |
| **UX/Content** | Crafts understandable notices, choices, and experiences | UI copy matching purposes without misleading users |
| **QA/Operations/Support** | Tests purpose enforcement, handles requests, operates lifecycle | Test cases, checklists, audit trails, handling scenarios |

In small organizations, one person may wear multiple hats, yet **business purpose, legal conclusions, and technical evidence** must still be kept distinct to avoid false assumptions. Internal authority approvals do not substitute for mandatory requirements under applicable law.

### What should a short review meeting answer?

A pre-collection review can walk through seven questions in order:

1. What outcome does the feature achieve for users?
2. What is each specific processing purpose, and are there secondary purposes?
3. Does every data field have a necessity rationale and lower-data alternatives?
4. Who is the data about, where is it received from, and whom will it go to?
5. Which legal conditions and notices are verified, and what remains open?
6. How will retention, access permissions, subject requests, and deletion be enforced?
7. Who has authority to finalize the decision and what conditions will trigger re-evaluation?

Meeting minutes must record **decisions, conditions, evidence, owners, and review dates**. One line saying "Privacy reviewed" cannot replace concrete implementation requirements.

## 13. Common mistakes

| Mistake | Why is it dangerous? | How to fix |
| --- | --- | --- |
| Collecting extra data because "we might need it later" | Cannot prove necessity; increases risk and management cost | Specify purpose first; drop unneeded fields or separate proposals |
| Writing overly broad purposes like "business and growth" | Unclear usage boundaries and hard to test | Write using concrete actions, data, outcomes, and subjects |
| Confusing purpose with a consent checkbox | Fails to properly define activity and conditions | Separate purpose from legal basis/conditions under applicable law |
| Reviewing purpose only at the UI | SDKs, backend, logs, and partners may process differently | Inspect API payloads, pipelines, copies, and recipients |
| Using old data for AI, ads, or partners without review | New purpose may alter risks, rights, and transparency | Create or update purpose ID, evaluate conditions before use |
| Bundling mandatory transactions with marketing | Hard for users to understand and control secondary activities | Separate purposes, data, and appropriate mechanisms |
| Defaulting to the same retention period for all purposes | Keeps data longer than needed or deletes data validly required | Design retention per activity and applicable obligations |
| Tagging purpose in the database without enforcement | New flows can still fetch and send data outside scope | Authorization, schemas, recipient checks, monitoring, and tests |
| Treating Security approval as sufficient for any purpose | Technical controls do not answer necessity or legal conditions | Product, Legal/Privacy, and Engineering review together |
| Not recording decisions and versions | Hard to prove why collected; unclear when to re-review | Maintain purpose register linked to change management |

## 14. Practice exercises: three common requests

### Exercise A — Event registration form

A free webinar plans to ask for: full name, email, phone number, date of birth, company, job title, home address, and an interest question. The organizers need to send tickets, check attendance numbers, and want to promote other events in the future.

**Tasks:** (1) Write at least two specific purposes and separate the marketing purpose; (2) classify each field as needed/may consider/unjustified per purpose; (3) propose a minimal form; (4) list what must be verified for proxy registrations; (5) propose three test cases.

**Guided answer:** The ticket-sending purpose may only need email, ticket code, and display name if check-in truly requires it. Measuring registration counts can use aggregate tallies. Marketing is a separate activity requiring appropriate conditions and experience under applicable law. Date of birth, home address, and phone number are not needed by default for an email-ticket scenario. Test API payloads, preventing automatic addition of emails to ad lists, and data received by providers.

### Exercise B — App wants continuous location collection

A weather forecast app displays forecasts by area. The Product team proposes keeping precise location every minute to "create a better personalized experience."

**Tasks:** Write the specific purpose of the forecast feature; propose three lower-data alternatives; point out what different purpose exists if the app stores location history for advertising; identify questions Legal/Privacy, Security, and Engineering must answer.

**Guided answer:** Area-based forecasts may simply let users select a region, use approximate location, or read location on-demand depending on design. Retaining continuous location history requires a separate purpose and assessment. Examine precision, duration, notice, rights, recipients, ability to infer sensitive info, and degree of necessity.

### Exercise C — Reusing data to train a model

A customer support platform stores chat transcripts to handle requests. The tech team wants to use the entire chat history to train an auto-summarization tool, including conversations mentioning other people and attached documents.

**Tasks:** Identify the original and new purposes; affected subject groups; data types that may exceed necessity; data reduction options; vendor flows; rights and retention; unverified points that must block deployment.

**Guided answer:** Resolving current tickets and training models are two activities requiring separate review. Chats may contain data of customers, staff, and third parties; filtering/de-identification, limiting datasets, choosing synthetic or mock data, access controls, and assessing legal, contractual, and risk conditions may be needed. Do not use "we already collected the data" as justification for direct deployment.

## 15. Pre-collection or pre-use checklist

- [ ] Every processing activity has a **specific purpose**, business outcome, and owner.
- [ ] Primary purposes, secondary purposes, and new activities are clearly distinguished.
- [ ] Every data field has a necessity explanation; lower-data options have been considered.
- [ ] Subject groups and proxy-entry/observed/inferred cases have been identified.
- [ ] Sources, APIs, storage systems, logs, SDKs, and recipients have been described.
- [ ] Legal basis, conditions, and impact assessment needs are verified or have owners resolving open items.
- [ ] Notices and user experience accurately reflect purposes and applicable conditions.
- [ ] Access permissions, sharing, retention/deletion—including copies and providers—have clear plans.
- [ ] Fields or flows outside the current purpose are constrained by appropriate technical controls.
- [ ] Test cases verify actual payloads, recipients, secondary purposes, and expired data.
- [ ] Decision logs, authorized decision-makers, and re-evaluation triggers are recorded.

**Completion criterion:** Someone uninvolved in the project can read the purpose register, pick any data field, and answer **why it is needed → where it is processed → which activity uses it → who receives it → until when it is kept → how boundaries are verified**. If any link is unclear, the document must specify the exact item to verify and its owner.

## 16. End-of-lesson self-test questions

1. Why specify purpose before designing forms, rather than only writing purposes when updating the privacy policy?
2. What is the difference between "measuring registration drop-off rate" and "collecting all events with an SDK"?
3. Why are processing purpose and legal basis not the same concept?
4. If an email was collected to send tickets, can it automatically be used for ads? What must be examined?
5. How do you prove a data field is necessary for a feature?
6. Which fields should a purpose register contain to support testing and the data lifecycle?
7. Why should a new SDK, new partner, or new inference model trigger a purpose review?
8. How can one piece of data held for multiple activities have different retention limits and processing conditions?
9. How do you test purpose restrictions across frontend, API, pipeline, and providers?
10. When legal conditions for a secondary purpose are unverified, what should the team do?

**Reference summary:** Purpose defines the scope of collection and use, while technology only describes the means; legal basis is a separate matter to assess. Pre-existing data does not automatically permit reuse; necessity must be tested alongside lower-data alternatives. The purpose register links owner, data, subjects, systems, recipients, retention, conditions, and tests. New purposes must be reviewed prior to processing, with a pending-verification status and clear owner if open items remain.

## 17. Key takeaways and application

**Purpose must precede data.** When a purpose is specific, clear, and properly evaluated, the product team can decide whether a field truly needs collecting; engineering can constrain APIs, events, and recipients; Security can verify controls; Legal/Privacy can review legal basis, notices, individual rights, and related obligations.

For your next product requirement, write **one purpose statement, one minimal data table, and one list of actions outside the current purpose** before designing forms, databases, or SDKs. Every time data usage is to be expanded, re-check purpose, conditions, impact, and privacy before deployment. That is how the **purpose limitation** principle becomes something you can design, measure, test, and sustain.
