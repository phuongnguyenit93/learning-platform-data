# Direct Collection from the Data Subject

> **Chapter:** Data Collection  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Focus:** Designing and operating personal data collection directly from the data subject in a purposeful, transparent, minimal, secure, and accountable manner; distinguishing data actively provided by the user from data recorded through interaction, as well as distinguishing **direct collection source** from **legal basis for processing**.

A learning application wants to open a new account. The form asks for name, email, password, full date of birth, home address, phone number, workplace, and the contact list on the device. The product team argues that "the user fills it in themselves, so there is no privacy issue." A learner objects: to access lessons, why are home address and contacts needed? Another wants to know whether the phone number will be used for account security or marketing. Support staff cannot answer because all fields are stored in a single table with no purpose labels.

Risk begins right at the **point of collection**. When a system asks for too many fields, marks optional fields as required, omits explanations, or sends data to a third-party tool before the user can make a necessary choice, protecting data in later storage and deletion steps becomes much harder.

Direct collection from the data subject is not merely placing a form on a screen. It is a **personal data processing activity** that must be designed according to privacy principles across the entire lifecycle: purpose, data limitation, just-in-time information, appropriate legal basis/conditions for processing, choice, collection channel security, data quality, recipient management, retention period, rectification/erasure, and impact assessment.

> **Legal Note:** Rights, notice obligations, consent conditions, requirements for sensitive data, children, recruitment records, and retention periods vary depending on applicable law, sector, relationship with the individual, and country. GDPR can be used as a conceptual example of transparency in direct data collection, but **do not assume GDPR applies to every organization in Vietnam**, nor assume every direct collection activity requires an "I agree" button. This lesson is a design and operational guide and does not replace legal assessment for actual operations.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain **direct collection from the data subject** and distinguish it from data received from another organization/individual, behavioral observed data, and inferred data.
2. Analyze the purpose and necessity of each data field before adding it to a form, API, or support channel.
3. Classify fields into **required**, **optional**, **contextual**, and **should not be collected** based on specific purposes and processing conditions.
4. Design point-of-collection notices with clear language, essential information, and links to detailed explanations.
5. Distinguish between the data subject **self-entering data** and having **valid consent**, a contract, a legal obligation, or another processing basis under applicable law.
6. Control sensitive data, children's data, third-party information, and data users inadvertently submit in excess.
7. Integrate Privacy by Design into interfaces, validation, APIs, events, logs, partners, and the retention/deletion lifecycle.
8. Build a field inventory, flow descriptions, and evidence of purpose, notice, choice, verification, and changes.
9. Identify signs of dark patterns, poorly timed notices, enabling tracking before applicable conditions are met, and false mandatory fields.
10. Apply checklists, code examples, and scenarios to test direct collection workflows on real products.

## 2. What Is Direct Collection from the Data Subject?

### 2.1. Operational Definition

**Direct collection from the data subject** occurs when an organization obtains or receives personal data from the very person to whom the data relates, via an interaction, channel, or device used in a defined activity. Depending on the legal framework and situation, this may include information the user actively declares, documents they provide, feedback they submit, as well as certain data generated from that person's interaction with the service.

Common examples:

- A registrant enters their email and display name on a form.
- A buyer provides a shipping address during checkout.
- A candidate submits a CV to participate in recruitment.
- A customer tells a call center agent the information needed to resolve an issue.
- A learner uploads an assignment or selects account configuration options.
- A user sends a message to support inside the application.
- A device records events of user interaction with a feature, provided the nature and source of the activity are properly classified.

**Important:** "Direct collection" describes **the source and manner of obtaining data**, not a conclusion that the activity is **lawful, voluntary, consented to, or permitted for all purposes**.

### 2.2. Four Easily Confused Concepts

| Concept | Focus | Example | What Cannot Be Inferred Automatically |
| --- | --- | --- | --- |
| **Direct collection from the subject** | Data enters the organization from the individual concerned or interaction with them | User submits profile info through the app | Does not automatically imply consent or a valid processing basis |
| **Data actively provided by the subject** | User actively types, uploads, or submits | Email, message content, self-uploaded profile photo | Not every field is necessarily required |
| **Observed data** | System records activities, states, or behaviors | Lesson views, interaction duration, app events | User may not be aware of every field recorded |
| **Inferred/derived data** | Organization generates from analysis or models | Need prediction score, behavioral segment | Not data the user directly declared |

A service may **directly receive an email** and then **infer interests**. The two activities must be classified separately: the source and purpose of the email differ from the mechanism generating inferred scores. Device-observed data carries nuances regarding collection source and corresponding rights depending on the law; one should not assert it is completely voluntary or outside personal data protection scope merely because a field is named "event".

### 2.3. The Direct Collector Is Not Necessarily an App Owned by the Organization

An organization may hire a form provider or call center to receive data **on its behalf**. Even if data is entered through the provider's interface, the **actual roles and responsibilities** of the organization and the processor must be determined. Conversely, a third-party SDK on a website may collect data and send it **directly to a third party** for its own purposes; the entire activity cannot be labeled "direct data residing only in our systems."

### 2.4. Collection Does Not Start Only When Clicking "Submit"

Data may be collected:

- When opening a page or initializing an SDK.
- When typing into a field with an autosave/draft mechanism.
- When a user uploads a file before completing the form.
- When the app sends events about input length, keystrokes, or status.
- When the user clicks the final submit button.
- When a chatbot automatically saves session transcripts.

If the notice only appears **after clicking Submit**, while data has already been transmitted earlier, the experience may fail to meet applicable information requirements or processing conditions at the time of collection. Engineering teams need to **inspect network requests**, not just read UI documentation.

## 3. How Does Direct Collection Differ from Indirect Collection?

### 3.1. Direct Collection

For example, a user creates an account and enters their name and email. The organization sees the source, timing, and collection interface. This can help:

- Inform the purpose right at the point of collection.
- Set required/optional fields according to need.
- Re-confirm or allow correcting information.
- Record appropriate choices and manage copies.
- Build evidence of information provided to the user.

### 3.2. Indirect Collection

For example, a business receives a customer list from a partner or public source, buys marketing data, receives information from a representative, or syncs a dataset from another party's system.

In this case, the organization may need to review:

- Provenance and the transferring party's right to provide the data.
- Each party's purpose and legal basis/conditions for processing.
- Different notice obligations under the law.
- Accuracy, initial collection time, and retention limit.
- Data subject rights, especially when they have never interacted with the receiving organization.

### 3.3. Reference Example on Information Obligations

In the GDPR framework, **Article 13** addresses information to be provided where personal data **are collected from the data subject**, whereas **Article 14** addresses situations where personal data **have not been obtained from the data subject**, with corresponding requirements and exceptions. This example illustrates how **the collection source can affect transparency obligations**, rather than being a legal formula applied verbatim everywhere.

### 3.4. Another Person's Information Entered via a Form Is Not Data "From That Person"

A buyer enters the address and phone number of a **gift recipient**. For the buyer's data, the source may be direct. But for the **gift recipient**, the information may be collected via another person. The data subject, source, purpose, roles, and separate obligations must be analyzed; do not assume the buyer is authorized to consent on the recipient's behalf for all purposes.

## 4. Before Adding a Data Field: Define the Purpose

### 4.1. Every Field Must Have an Articulable Purpose

The product team needs to answer:

1. Which specific function or obligation requires this field?
2. If it is not collected, what becomes impossible to perform, or how does service quality degrade?
3. Can less detailed information be used instead?
4. Can this field be requested **at the moment it is needed** rather than during initial registration?
5. Are there secondary activities such as analytics, marketing, personalization, or sharing?
6. Which systems and recipients will use the field?
7. What are the corresponding legal basis and processing conditions under applicable law?
8. When is the field no longer needed and subject to deletion/restriction review?

Learning example: **email** may serve account creation and access recovery; **shipping address** is only needed when purchasing physical goods; **exact date of birth** should not be needed by default if the service only needs to verify that the user belongs to an age group in a less intrusive way.

### 4.2. Distinguish Primary Purpose and Secondary Purpose

| Field/Activity | Possible Primary Purpose | Secondary Purpose Requiring Separate Review |
| --- | --- | --- |
| Registration email | Send verification, manage account | Promotional emails, sharing with ad networks |
| Delivery phone number | Coordinate delivery | Marketing messages about new products |
| Address | Deliver to the selected address | Analyzing property value or location habits |
| Learning history | Display progress and course completion | Behavioral scoring, sharing with employers |
| Support logs | Resolve bugs, record relevant history | Training external models or building marketing profiles |

Organizations should not use a primary purpose to "piggyback" unlimited usage rights for secondary purposes. **Providing an email to confirm a transaction does not automatically mean the user agrees to receive advertisements.**

### 4.3. Operationalize Purposes Through a Data Map

A purpose needs:

- A short name and understandable description.
- Specific processing activities.
- Required data and source.
- Categories of individuals concerned.
- Identified legal basis/conditions under law.
- Recipients and sharing rules.
- Retention period or determination criteria.
- Relevant rights and choices.
- Business owner, technical owner, and support contact.

**Do not use the label "improve experience" as a catch-all purpose for all data**, when users cannot understand which data is collected and how it is specifically used.

## 5. Data Minimization Right at the Point of Collection

### 5.1. Minimization Is Not Just "Fewest Fields"

The principle is to **only collect data that is adequate, relevant, and necessary for the specified purpose**, at a reasonable level of detail, timing, frequency, and duration.

There are four dimensions worth questioning:

1. **Number of fields:** Are full address, phone number, date of birth, and company details truly needed all at once?
2. **Granularity:** Is province/city sufficient, or are second-by-second exact coordinates required?
3. **Timing/frequency:** Must it be collected at account creation, or only when fulfilling delivery? Must it be collected continuously?
4. **Audience and retention scope:** After collection, how long must details be kept and who needs access?

A form with few fields that continuously collects precise location can still pose greater risk than a form with more fields that has clear purposes and short retention.

### 5.2. Field Classification: Required, Optional, Contextual, Do Not Collect

| Category | Characteristics | Hypothetical Example | Required Design |
| --- | --- | --- | --- |
| **Required** | Needed for a specific function or valid condition at that moment | Email to create an account using email-based login | Clear label, reason, proportionate validation |
| **Optional** | Core function still works if not provided | Preferred salutation/pronoun | Not pre-filled, explain benefit, easy to skip |
| **Contextual** | Only needed when activating another feature or transaction | Shipping address when buying physical goods | Ask just in time, do not require at general signup |
| **Should not collect** | Lacks sufficiently clear purpose/basis or has less intrusive alternative | Phone contacts for an app that only reads lessons | Remove from UI, API, events, logs, and SDKs |

Classification is **purpose- and context-dependent**, not a fixed rule across all organizations. A field may be mandatory in one business workflow and unnecessary in another.

### 5.3. False Mandatory Fields and Consequences of Forced Provision

Warning signs:

- Phone number is marked required when all interactions can occur via email, without a clear reason.
- Users cannot register unless they accept marketing unnecessary for the core service.
- Form requires exact date of birth merely to determine whether the user is above or below an age threshold, despite less data-intensive options.
- An "optional" field still causes an API error if left blank.
- Users must upload an identity document just to ask a routine support question.

Do not automatically conclude all such examples are unlawful: actual purpose, conditions, and obligations must be reviewed. However, these are **signals forcing the design team to justify necessity**.

### 5.4. Progressive Collection

Instead of demanding all data upfront:

1. At account creation: collect only data needed to start.
2. When enabling certificate issuance: ask for display name on the certificate if needed.
3. When placing a physical order: ask for shipping address.
4. When requesting deep support: ask only for diagnostic information.
5. When specialized data processing is needed: clearly present applicable conditions and choices before the collection step.

**Just-in-time collection** reduces storing data that may never be used, increases the likelihood users understand the purpose, and makes retention periods easier to define.

## 6. Direct Collection Does Not Mean Consent Exists

### 6.1. Distinguish the Act of Providing Data from the Legal Basis for Processing

A user may self-enter an email into a form because:

- They want to register an account.
- They must provide it to receive an invoice or complete a transaction.
- They need to contact support.
- They want to subscribe to a newsletter.
- They are only answering one question and do not want a marketing profile created.

These situations may have **different legal bases and processing conditions under applicable law**. Do not use the formula "self-entered = consented to all purposes." Nor is there a formula that "every form must have a consent checkbox," because certain activities may rely on other valid bases under the respective legal system.

### 6.2. Consent, When Used, Must Be Tied to a Real Purpose

When an organization chooses or law requires relying on consent, the conditions of the applicable legal system must be examined, which may include:

- The user knows **what and which data** they are consenting to.
- The purpose is sufficiently specific, not unreasonably bundled with independent purposes.
- The choice is genuinely meaningful, not coerced through interface design.
- The consent action is appropriately recorded and not confused with merely reading a policy.
- There is a way to withdraw or change the choice when required by law.
- Technical systems respect the choice state at the moments it must be respected.

Under GDPR, specific consent requirements exist under Articles 4(11), 6, and 7 and related guidance; for example, a pre-ticked box generally cannot count as a valid affirmative action where active consent is required. **Do not assume that having a checkbox makes every activity compliant.**

### 6.3. Do Not Bundle "Terms" and "Advertising Preferences" into One Button

An interface stating:

> "By registering, you agree to the terms, policy, and all forms of advertising."

can make it difficult for users to distinguish **core service conditions** from **independent marketing purposes**. Describe purposes separately, design appropriate choices under the law, and ensure corresponding flows operate accurately according to state.

### 6.4. Contractual Necessity Is Not a Blank Check to Collect Everything

If processing a field for contract performance is permitted under the applicable legal framework, **genuine necessity** must still be assessed. A clause stating "we need your contacts to create an account" does not by itself prove contacts are necessary.

### 6.5. Do Not Arbitrarily Switch Legal Basis When Users Withdraw Choice

If a data flow was previously designed on consent and the user withdraws it, do not arbitrarily relabel it internally as "contract" or another basis **just to continue the old purpose** without properly analyzing legal conditions. Product, operations, and legal teams must review the specific purpose/flow.

## 7. Transparency Right at the Time of Collection

### 7.1. Information Must Arrive When Users Need It to Decide

A long policy link at the bottom of a website does not necessarily help users understand **why this field is being asked** or **what data is being recorded automatically**. Good design combines:

- **Short point-of-collection info:** What the field is used for, whether it is required, and key choices.
- **Layered explanation:** Link to detailed notice, processing scope, recipients, retention, and rights.
- **Contextual cues:** When enabling another feature, requesting device permissions, or sharing data, information appears in context.
- **Consistent interface:** Descriptions do not contradict the API, SDK, server, or providers.

### 7.2. Information Categories to Consider

Depending on applicable law, a notice upon direct collection may need to state items such as:

1. Identity and contact details of the organization/appropriate responsible party.
2. Specific purposes and legal basis/conditions for processing.
3. Categories of data collected, if needed for user understanding.
4. Recipients or categories of recipients, including relevant providers.
5. Information on data transfers or processing conditions elsewhere when required.
6. Retention period or criteria used to determine it.
7. Data subject rights and how to exercise them.
8. Choices, mechanism to withdraw consent, or object where applicable.
9. Consequences of failing to provide a mandatory field under permitted conditions.
10. Profiling/automated decision-making activities and related information per specific obligations.
11. Contact channels, complaint mechanisms, or redress mechanisms under the law.

This does not mean **every item must fit inside one tiny dialog**. Clear layered design is acceptable, provided a hard-to-find second layer is not used to hide important information.

### 7.3. Example Short Notice for Shipping Address

> "Your shipping address is used to deliver this order and contact you if delivery issues arise. This field is required if you choose home delivery. Information about the carrier, retention period, and how to exercise your rights is provided in the [privacy notice]."

This is an illustrative template that must be adapted to actual operations. If the address is also used for location analytics or marketing, do not hide secondary activities behind a single "delivery" sentence.

### 7.4. Example Short Notice for an Optional Field

> "Preferred salutation (optional): We only use this to display how to address you in the interface and support. You can skip this or change it later."

This design helps users understand **the benefit of providing it** and the ability to decline—it is not an appropriate promise for any system if the data is actually sent to other parties.

### 7.5. Avoid Notices That Diverge from Actual Processing

If a form says "used only for account verification" while an SDK sends hashed emails to an ad network, evaluate both **purpose deviation** and **incomplete information**. Do not fix it by quietly changing one sentence in the policy and continuing an unreviewed flow.

## 8. Collection Interfaces and Choice-Respecting Design

### 8.1. Responsible Input Design

- Clearly label required and optional fields.
- Explain purpose where the user enters data.
- Set appropriate length limits and data types.
- Provide a genuinely working skip option for optional fields.
- Do not block the continue button with an unnecessary field.
- Do not request device permissions such as location, contacts, or camera by default when the feature does not yet need them.
- Provide a way to review/edit information before submitting where appropriate.
- Do not silently alter choices during UI updates.

### 8.2. Manipulative Choice Patterns (Dark Patterns)

Signals requiring review:

| Design | Possible Impact |
| --- | --- |
| "Accept all purposes" button is prominent while reject button is buried | Users struggle to make balanced choices |
| Single checkbox bundling terms with unnecessary marketing | Difficult to establish specific consent when needed |
| "If you don't give this data, you don't care about security" | Exerts pressure without explaining genuine necessity |
| Every field marked `*` even when some are only for personalization | Coerces collection beyond core need |
| Skip button is shown but API still requires the field | UI and backend contradict each other |
| After declining, system repeatedly pops up annoying prompts | May undermine the meaningfulness of choice |

Not every design difference is a legal violation. However, the patterns above can **undermine transparency or voluntariness**, so legal conditions and real-world experience must be checked.

### 8.3. Distinguish "Necessary to Operate" from "Useful for the Company"

A field may help boost sales, segment customers, or lower operating costs. Yet that benefit **does not by itself prove the field is mandatory for the user**. Ask:

> "If the user skips this field, can the core function still be reasonably provided? Is there a less intrusive alternative?"

In sectors with specific identification obligations, consult the specific law instead of assuming all identification fields are optional.

## 9. Manual Entry, Uploads, Phone Calls, and Chat

### 9.1. Structured Fields

Forms for name, email, address, and business IDs usually have clear purposes and validation. Still, check:

- Which fields are collected from the individual, and which come from another source?
- Is old data auto-filled without the user reviewing it?
- Are verification codes or secrets saved into form history?
- Is data sent to analytics while the user is only typing?

### 9.2. Free-Text Fields

A user might write:

> "I need a refund. I am undergoing medical treatment, here is my ID number and my child's condition..."

Most of that private information may **not be needed to process a refund**. Measures to consider:

- Guidance before the input box: provide only relevant details, do not send passwords/OTPs or unnecessary sensitive info.
- Split out structured fields instead of forcing users to tell everything in one wide box.
- Restrict employee and vendor access.
- Have a process to mask/delete mistakenly sent sensitive content under appropriate conditions.
- Do not feed verbatim conversations into marketing or AI training outside the purpose.

### 9.3. File Attachments

CVs, identity documents, screenshots, or support files can contain much unintended data:

- Photo metadata, capture location, or EXIF data.
- Other people's names in documents.
- Screenshots containing emails, tokens, or other accounts.
- CVs with family data, address, date of birth, and photo.
- Log files with IP addresses, keys, and session IDs.

Evaluate **the necessity of the file itself**, file types, size, malicious content scanning, access restrictions, metadata handling, and retention. Do not assume an uploaded file is "safe to share internally" just because the user sent it.

### 9.4. Phone Calls and Recordings

A support call may capture what the user says **and** generated data such as caller number, duration, voice, or audio recording. Distinguish:

- Data the user actively speaks.
- System-recorded metadata.
- Audio recording / automatic speech-to-text transcription if present.
- Sentiment analysis or voice scoring if used.

Each layer may have separate purposes, information obligations, legal conditions, and risks. The user calling in **is not automatically consent for every kind of voice analysis**.

### 9.5. Chatbots and AI Assistants

If a chatbot collects Q&A content directly from users, know:

- Which provider processes the text and metadata?
- Is content used for training or quality assurance?
- Are just-in-time notice and appropriate basis/conditions in place?
- Are there retention limits, access controls, and deletion mechanisms?
- Can excessive collection be avoided via prompts and control mechanisms?

Do not ask users to submit additional medical records, ID numbers, or token-containing logs just so the model can "answer more accurately" if the purpose does not require it.

## 10. Sensor Data, Cookies, SDKs, and Observed Data

### 10.1. Automatic Collection Also Needs Purpose Analysis

Users may not manually type:

- IP address, user-agent, device ID.
- Location from sensors or OS permissions.
- Screen open events, button taps, session duration.
- Motion, health, or activity data from the device.
- Page URL, referrer, or info appended in query strings.
- Cookies or identifiers linkable across sessions.

That a system records fields from interaction with the individual does not place those fields **outside personal data scope**. Assess identifiability, linkability, purpose, basis/conditions, and understandable user information.

### 10.2. Difference Between Actively Provided and Observed Data

A user typing their height into a form is actively providing data. A device measuring steps and sending them to a server is observed data from activity. A system analyzing that data into a "health risk level" is inferred/derived data.

All three types may coexist in one account, yet **do not share the same source, purpose, conditions, and rights across all legal frameworks**. The data catalog needs to record provenance, not just column names.

### 10.3. Before the User Makes a Choice

If an optional SDK belongs to an activity requiring a condition prior to processing, do not let the SDK run on its own and display the notice/choice only afterward. Check:

1. Network requests immediately upon opening the page/app.
2. First launch with no choice made yet.
3. When the user declines.
4. When the user consents within the appropriate scope.
5. When the user changes or withdraws their choice.
6. Upon logout, account switch, or using another device.
7. Upon updating the SDK/tag manager or remote configuration.

Not all cookies or technical logs share the same consent requirements; classify them by function, purpose, and applicable law, avoiding blanket "block everything" or "allow everything" rules.

### 10.4. Location Collection

For a place-finder feature, consider:

- Letting users enter a city/region instead of granting GPS permission.
- Requesting location only when the feature needing it is activated.
- Using approximate location if sufficient for the purpose.
- Limiting history storage rather than sending continuously.
- Explaining relevant recipients or map services.
- Allowing manual entry to continue when feasible.

OS permissions **do not replace the organization's entire personal data notice, legal basis, and obligations**.

## 11. Collecting Sensitive Data and Specially Protected Groups

### 11.1. Why Assess Before Collecting?

Data on health, precise location, biometrics, finance, private life, or categories legally deemed sensitive can cause significant harm if mishandled. Still, **context** matters: a person's class schedule in an ordinary setting differs from an attendance schedule at a specialized support facility.

Implementation teams must check:

- Is data at this level of detail truly necessary?
- Can belonging to an age group or condition be proven without keeping full date of birth/full documents?
- Who has access, and for how long?
- Is there automated processing or third-party sharing?
- Does law require additional conditions, specific consent forms, impact assessments, or dedicated procedures?
- Does the notice explain significant consequences and choices?

### 11.2. Users Under the Age of Majority

Design must be based on **actual age and legal relationship under applicable law**, rather than applying a single global threshold. Points to review:

- Proportionate, minimally intrusive age determination/verification methods.
- Conditions involving a legal representative if required by law.
- Clear language understandable to the individuals concerned.
- Minimizing tracking, profiling, and unnecessary sharing.
- Avoiding pressuring UI or unreasonable trade-offs to collect extra info.
- Verification of authority without creating an excessive repository of children's ID documents.

### 11.3. Individuals in Dependent Relationships

Employees in an employment relationship, students with a school, or recipients of essential services may find it hard to refuse an information request. Assessing **voluntariness of choice**, necessity, and processing basis must account for power imbalances under applicable law. Do not treat a generic checkbox as conclusive proof that the individual had a genuine choice.

### 11.4. Do Not Collect Sensitive Data "Just in Case"

For example, collecting full health records "to provide better support if an incident happens later" when the service only needs confirmation of a simple condition may exceed necessity. Priority practice is **do not collect, reduce detail, collect when needed, limit scope, and plan deletion**.

## 12. Third-Party Data Provided Through Another Subject

### 12.1. Common Scenarios

A user may enter data relating to another person when:

- Ordering for a gift recipient.
- Sending invitations to friends, relatives, or colleagues.
- Uploading group photos or contact lists.
- Filling in an emergency contact.
- Submitting an incident report naming affected individuals.
- Requesting payment on behalf of or support for someone else's account.
- Submitting a job application with references.

This is easily overlooked because the field is entered **directly by the person using the app**, yet **the data may relate to another data subject**.

### 12.2. Mandatory Questions to Consider

1. Who is the person entering the data, and who is the person mentioned?
2. Is third-party data required to perform the function?
3. Does the submitter have authority or an appropriate basis to provide the data?
4. Does the organization have separate information obligations toward the mentioned individual, and in what cases?
5. Will the data be reused for marketing, profiling, or non-transactional purposes?
6. Can data be minimized—for example, sending an invite via a lower-data mechanism instead of uploading the entire address book?
7. If the concerned individual exercises rights, can the system identify their source and role?

Do not assume "the buyer consented" permits adding the recipient's phone number to an ad campaign.

### 12.3. Safe Design for Delivery Recipients

At the delivery step, ask only for information needed for delivery. A "Recipient phone number" field may be required by a specific carrier; check if a reasonable alternative exists. Do not automatically use that number to:

- Create a recipient account.
- Send advertisements.
- Look up profiles from other sources.
- Combine into an evaluation score.
- Share with out-of-purpose vendors.

Other activities must be evaluated **independently**.

### 12.4. Do Not Mechanically Ban All Data About Others

Some transactions genuinely require recipient, guardian, or representative information. The issue is not always refusing collection, but **limiting to true need, ensuring transparency within legal conditions, protecting third parties, and controlling downstream use**.

## 13. Quality and Accuracy of Directly Collected Data

### 13.1. Self-Reported Data Can Still Be Wrong

Direct data is not automatically accurate: users can mistype emails, enter old phone numbers, give incomplete addresses, or swap month/day. Design should help:

- Clearly show the expected format of information.
- Validate syntax at a reasonable level.
- Review before irreversible steps.
- Edit after submission, within an appropriate scope.
- Distinguish "not provided" from "not applicable."
- Clearly display day/month, units, currency, and local formats.

### 13.2. Validation Is Not a License to Collect More

To check email syntax, there is no need to also collect occupation or home address. To verify an age group, keeping a full ID document copy is not necessarily required if another method suffices under applicable obligations.

When building validation, examine:

| Check | Value | Risk If Implemented Inappropriately |
| --- | --- | --- |
| Email syntax | Detects common typing errors | Verifying "email exists" by sending data to an unassessed provider |
| Phone normalization | Reduces region/country errors | Unnecessarily collecting location or extra details |
| Dates | Avoids day/month confusion | Recording exact birth date by default when only age is needed |
| Duplicate prevention | Reduces unnecessary duplicate data | Merging profiles of different people just because names match |
| Malicious file checks | Protects upload-receiving systems | Forwarding personal files to unsuitable analyzers without assessment |

### 13.3. Provenance and Rectifiability

Records should track:

- Which channel and purpose the field was declared under.
- When it was created/updated at the needed granularity.
- Whether the value is **user-declared**, **verified**, **observed**, or **inferred**.
- When it must be reconciled or editable by the subject.
- Which recipients must receive corrections under applicable law.

Do not retain full historical values indefinitely if no valid purpose remains. Source-tracking fields must align with verification needs, retention limits, and individual rights.

### 13.4. Do Not Turn "Self-Declared Data" into Absolute Fact

Information entered by a user does not by itself prove they own the entered phone number, address, or email. In contexts with significant consequences, appropriate verification may be needed before using the information to deliver goods, transfer funds, disclose personal data, or contact another person.

## 14. Securing the Point of Collection

### 14.1. The Point of Collection Is a Trust Boundary

Forms, mobile apps, APIs, and support systems are where personal data moves from a device or user into a processing system. Protect:

- **Transport** and ingestion endpoints.
- **Access rights** per account/object/tenant.
- **Integrity** of submitted data, preventing action spoofing.
- **Safe handling** of files and free-text content.
- **Data limits** recorded in logs, analytics, and crash reports.
- **Anti-automation/abuse defenses** for accounts and profiles.
- **Draft or temporary data** prior to form completion.

### 14.2. Commonly Needed Technical Controls

| Layer | Control to Consider | Risk If Omitted |
| --- | --- | --- |
| UI | Show only needed fields, do not auto-fill sensitive fields beyond need | Over-collection, erroneous input |
| Transport | TLS channels, trusted endpoints, appropriate certificate checks | Data read/modified in transit |
| Server | Validate and field allowlist, schema control | Client sends extra fields that server still saves |
| Authorization | Verify account and object/tenant on backend | Writing data into someone else's account |
| Files | Type/size limits, malware checks, appropriate sandbox | Malicious files or out-of-scope data |
| Logs | Redact/omit sensitive data and tokens | Creating a secondary personal data store |
| API | Rate limits, anti-abuse, anti-enumeration | Fake data collection/submission or account probing |
| Temporary storage | TTL, access control, protection for drafts and unsubmitted uploads | Data persists beyond expectations |
| Vendor | Configure permissions, purpose, destination, and retention | Sharing outside assessed flows |
| Monitoring | Detect errors, anomalous access, and data exposure events | Unaware of improper data processing |

There is no single "default right" control set for every form. Risks must be assessed by data, users, systems, and activities.

### 14.3. Frontend Validation Does Not Replace Server Validation

Users or external actors can call the API directly bypassing the UI. If a form only displays name/email while the backend accepts unapproved **contacts**, **deviceFingerprint**, or **internalNotes** fields, minimal collection on the UI alone is insufficient.

The server needs a **specific allowlisted schema**, rather than automatically writing every property from the request body to the database.

### 14.4. Avoid Logging Sensitive Payloads

Common mistakes:

- Logging the full request body containing name, phone, address, or health details.
- Writing session tokens and verification codes into debug logs.
- Sending URL query strings containing emails to analytics.
- Sending attachment images to external error reporting tools.
- Retaining requests in APM longer than the source data.

Log request IDs, error codes, timestamps, endpoint names, metrics, and minimized technical details instead. If inspecting real data is necessary in exceptional cases, require **authority, time limits, channels, and proportionate safeguards**.

### 14.5. Incomplete Collection Can Still Create Data

A user uploads a CV and then abandons the form. The file may already have been saved in object storage, thumbnails, scan queues, and inspection tools. The system must know **when, why, and by what criteria** to delete incomplete data.

## 15. Direct Collection Flow Model

A direct collection form can be illustrated as follows:

~~~mermaid
flowchart TD
    A[Data Subject] --> B[Form or Support Interface]
    B --> C[Point-of-Collection Notice and Appropriate Choice]
    C --> D[Client Validation and Displayed Data Control]
    D --> E[Collection API Protected by TLS]
    E --> F[Server: Auth, Scope, and Allowlist]
    F --> G[Purpose-Scoped Data Store]
    F --> H[Minimal Logs Without Sensitive Payloads]
    G --> I[Approved Business Flow]
    I --> J[Scoped Processor or Recipient]
    G --> K[Retention, Rectification, Rights, and Deletion]
    J --> K
~~~

**Diagram Limitations:** Not every activity always requires an "opt-in consent action." The "Appropriate Choice" node represents assessing processing conditions by purpose and applicable law; some flows may rely on notice, contractual basis, or other conditions. Additionally, third-party SDKs may collect directly before the organization's API receives data, so actual flows outside the diagram must be inspected.

### 15.1. Source, Destination, and Copy Map

| Point | Data Potentially Present | Privacy Question |
| --- | --- | --- |
| Browser/app | User-entered data, state/drafts | Stored in local storage or sent via telemetry? |
| API gateway | Request metadata, IP, headers, body | What is logged, TTL duration, who has access? |
| Backend | Allowlisted fields | Accepts out-of-schema fields? |
| Source database | Purpose-defined record | Has source label, timestamp, retention? |
| Event bus | Business events and IDs | Sends too many fields to consumers? |
| Analytics | Events/identifiers and properties | Are purpose, conditions, and recipients appropriate? |
| Vendor | Data for service execution | Role, contract, storage location, deletion, onward sharing |
| Backup/logs | Operational and audit copies | Appropriate retention, access, restore/deletion mechanisms? |

Defining "direct collection" does not end at the first API. One must know **where data goes after entry** to provide transparent notice and fulfill individual rights.

## 16. Field Catalog and Data Contract Governance

### 16.1. Each Field Should Have a "Collection Rationale Record"

A data dictionary does more than document data types. It should record:

- **Field name** and meaning.
- **Collection source**: user-declared, observed, third-party, inferred.
- **Subject concerned**: buyer, recipient, employee, learner...
- **Specific purpose** and necessity level.
- **Required/optional/contextual** in which operation.
- **Processing basis/conditions** reviewed by the responsible lead.
- **Corresponding notice/choice** at the point of collection.
- **Source system, recipients, and transformation flows**.
- **Retention period or determination criteria**.
- **How to rectify, erase, export, or restrict** per rights.
- **Field owner and review milestone**.

### 16.2. Example Matrix for a Learning App

| Field | Source and Timing | Purpose | UI Classification | Controls |
| --- | --- | --- | --- | --- |
| email | Learner enters at signup | Account ID, verification/access management | Can be required for email-login model | Appropriate verification, do not auto-enable marketing |
| displayName | Learner chooses at signup or later | Display name in UI | Optional or default name | Easy to edit, do not auto-publish real name |
| shippingAddress | Buyer enters when selecting delivery | Physical delivery | Contextual | Send only to appropriate carrier, retention limit |
| dateOfBirth | Only when a proven need exists | Determine specific age conditions | Not required by default | Consider age/age-band or less-data evidence |
| learningEvent | Observed while learning | Resume lesson/record progress | Activity-based; not a form input | Data catalog, appropriate notice, and rights |
| inferredInterest | System analytics | Recommendations/personalization if present | Inferred data, not directly declared | Separate purpose and rights/conditions analysis |
| marketingChoice | User takes choice action | Manage marketing purpose | Separate choice when appropriate | Record state/scope and sync in practice |

This table is an **example for a hypothetical design**, not a claim of legally mandated fields. Even email may be unnecessary for a service using anonymous accounts or accountless activity.

### 16.3. Recording Notice and Choice Evidence Without Over-Collecting

An organization may need evidence that at the time of collection, the user was shown information and made an appropriate choice. Record only necessary facts such as:

- Notice or screen version.
- Relevant purpose and choice state.
- Timestamp and channel.
- Appropriate reference identifier.
- Withdrawal/change status when applicable.

There is no need to capture a screenshot containing the entire personal profile every time a user clicks a button. **Consent or notice history is itself data that needs governance and protection.**

## 17. Where Does Data Go After Direct Collection?

### 17.1. Mapping Each Purpose to Subsequent Processing

After entering a shipping address:

1. System temporarily stores it in the cart.
2. On order confirmation, address is written to the order record.
3. Necessary data is shared with the delivery carrier per workflow.
4. Support may access it within complaint-handling scope.
5. Some vouchers/records may continue to be kept per appropriate obligations.
6. Copies in cache, logs, or vendors have lifecycles requiring review.
7. If the user requests correction or deletion, determine data/activities within request scope.

This is no longer a single input operation. **Every post-collection flow must preserve purpose limitation and related conditions.**

### 17.2. Use for a New Purpose

Suppose the product team wants to use old shipping addresses to analyze residential areas and sell products regionally. That may be a **different purpose from order delivery**. Suitability, notice, and legal basis/conditions must be evaluated; do not assume "because the customer provided it, the organization can use it any way."

### 17.3. Data Leaving the Product Through Overlooked Paths

Commonly missed paths:

- Error/observability platform receiving request bodies.
- Ad SDK receiving events containing hashed emails or linkable IDs.
- Manual CSV exports sent over email.
- External chatbot receiving form content to suggest replies.
- Fraud system receiving unnecessary extra fields.
- Aggregated BI dashboard still containing identifiable detail tables.

Hashing or labeling something "metadata" **does not make it anonymous by default**. Re-linkability to individuals must be evaluated.

## 18. Retention, Rectification, and Erasure Built into Collection Design

### 18.1. Do Not Wait Until Storage Is Full to Ask When to Delete

Right when requesting a data field, the designer should document:

- During which phase is it used?
- When the transaction, support, or purpose ends, what remains needed?
- Is there a specific record-keeping obligation?
- Can it be stored in less detailed form after a milestone?
- What happens to copies in logs, analytics, cache, queues, and vendors?
- When an individual exercises rights, who locates and processes the data?

Retention periods must stem from **purpose and obligations**, not default to "forever to improve the product."

### 18.2. Collection in Abandoned Forms

When a user starts but does not complete a form:

- Is data already autosaved?
- Are files uploaded to the server before submission?
- Is draft saving needed for the user to resume?
- Are there time limits and deletion mechanisms?
- Is the user appropriately informed about draft saving?
- Is marketing conducted based on abandoned drafts, and under what processing conditions?

"Customer abandoned the final step" flows still require evaluation: **data generated before submission can be collected personal data**.

### 18.3. Right to Rectification and Accuracy

A system that lets a user enter an address only once and never edit it can cause delivery errors or keep inaccurate legacy data. Provide a source update mechanism and identify which historical records must remain unchanged under separate obligations.

### 18.4. Deletion Does Not Equal Account Deactivation

Closing an account may only lock login. Data can remain in CRM, transaction history, logs, and vendors. Upon receiving an erasure request, Support/Operations must follow a process determining scope, exceptions, verification, and truthful response.

### 18.5. Do Not Recreate Already Processed Data

An old sync job may re-write an email after a user requested deletion or changed preferences. Design must examine event replay, backup restore, queue retries, vendor connectors, and search indexes. One successful delete in the primary database **does not prove all flows have stopped**.

## 19. Notice When Changing Collection

### 19.1. Small UI Changes Can Be Major Privacy Changes

An update adding:

- A new required phone number field.
- Precise location instead of city selection.
- An analytics SDK tracking detailed actions.
- Call recording or speech-to-text transcription in support.
- Sharing data with a new provider.
- Automatic profile merging across products.

can alter **data categories, purposes, recipients, risk levels, and user expectations**. Never dismiss a change just because it "doesn't affect checkout" or "just adds a few event properties."

### 19.2. Pre-Deployment Process

1. Update the field and flow map.
2. Reconcile purposes and necessity.
3. Review legal basis/conditions and information obligations.
4. Update point-of-collection notices/choices if needed.
5. Test SDKs, APIs, logs, and vendors with real requests or appropriate synthetic data.
6. Check existing user preferences and prior opt-outs.
7. Conduct risk assessment/PIA/DPIA when conditions apply.
8. Establish a release gate and rollback/remediation plan for already generated data.

### 19.3. Policy Changes Do Not Fix Code Flows

If a website updates a paragraph on behavioral analytics while the SDK still sends data when conditions are unmet, **actual system behavior** must be fixed, not just documentation. Conversely, disabling an SDK while forgetting to inform users of a material change also requires reviewing transparency obligations.

### 19.4. Rollback Does Not Recall Every Copy

Once a release has sent data to recipients, rolling back the app does not delete vendor copies or already analyzed data. Determine the transmitted scope, obligations, and appropriate remediation.

## 20. Roles and Responsibilities in Direct Collection

### 20.1. Who Does What?

| Role | Example Responsibilities |
| --- | --- |
| **Product/Business owner** | Specify purpose, necessity, collection timing, and user experience |
| **UX/Content** | Field labels, short explanations, meaningful choices, accessibility |
| **Engineering** | Allowlists, validation, authorization, collection/sync logic, draft data |
| **Security** | Protect APIs, channels, logs, file uploads, and detect unauthorized access |
| **Privacy/Legal** | Review notice obligations, basis/conditions, sensitive data, rights, and impact assessments |
| **Data/Analytics** | Limit events, metadata, data combining, retention, and recipient flows |
| **Operations** | Control SDKs/vendors, retention, rights, copy deletion, and operational evidence |
| **Support** | Answer collection purpose questions, help rectify/erase, log over-collection complaints |
| **Vendor owner/Procurement** | Roles, contracts, processing conditions, and provider governance |

Not every company needs all these separate departments. What matters is **someone is accountable for each decision and verification step**, even if one person wears multiple hats.

### 20.2. Separate Decision from Action

An engineer can add a field to an API but does not unilaterally decide that data is necessary for a contract. A support agent can see a customer's uploaded document but must not save it as an analytics dataset. Whoever releases a feature must verify that purpose and processing condition decisions **have been reflected in code and configuration**.

### 20.3. Illustrative Direct Collection RACI

In RACI, R = Responsible (executes); A = Accountable (decides/accounts in internal process); C = Consulted; I = Informed. This is a template to adapt to the organization, not a substitute for legal roles.

| Activity | Product | Engineering/Ops | UX | Privacy/Legal | Security |
| --- | --- | --- | --- | --- | --- |
| Decide fields needed for purpose | **A/R** | C | C | C | I |
| Review processing basis/conditions | C | C | I | **A/R** per charter | C |
| Design point-of-collection notice | A | C | **R** | C/approve applicable terms | I |
| Implement allowlist/schema | C | **A/R** | I | C | C |
| Verify point-of-collection authz & security | I | **R** | I | C | **A** |
| Audit SDKs/providers | A | **R** | I | C | C |
| Draft and source data retention/deletion | A on purpose | **R** technical | I | C | C |
| Release decision after review | **A** within authority | R execution | C | C per charter | C |

If a step involves mandatory legal obligations, the organization's dedicated approval process must be respected; do not use a self-made RACI to bypass authority.

## 21. YAML Example: Field-by-Field Collection Contract

The template below describes a **hypothetical learning app registration form**. It shows how each field should be defined by purpose, source, mandatory level, and data flow. No real personal data appears in the example; legal bases are **items requiring assessment**, not inferred from YAML labels.

~~~yaml
form_id: "learning-account-registration"
schema_version: "1.0"
collection_mode: "direct_from_data_subject"
service: "SECURITY_DATA_PROTECTION_PRIVACY"
context: "Hypothetical learning template"
primary_purpose: "Create and manage learning account"
controller_assessment: "Accountable party must be determined for real systems"
notice:
  point_of_collection_summary: "Short description on form"
  detail_reference: "Reference to current privacy notice"
  version: "NOTICE-DEMO-1"
  evidence_policy: "Record notice version displayed when needed, do not capture payload"
fields:
  - name: "email"
    source: "user_provided"
    data_subject: "account_holder"
    type: "string"
    required_for: "email_based_account"
    purpose: "Login/recovery and essential account communications"
    necessity_reason: "Sample service selects email-based login mechanism"
    handling:
      max_length: 254
      share_to_advertising: false
      logging: "redacted"
      retention: "Per account lifecycle and applicable obligations"
  - name: "displayName"
    source: "user_provided"
    data_subject: "account_holder"
    type: "string"
    required_for: null
    purpose: "Display user-chosen name"
    optional: true
    max_length: 80
    public_by_default: false
  - name: "marketingChoice"
    source: "user_action"
    data_subject: "account_holder"
    type: "boolean"
    purpose: "Store marketing purpose choice, if validly applied"
    condition: "Assess under law/basis of separate purpose"
    optional_for_main_service: true
    separate_from_terms: true
    technical_gate: "Marketing flow operates only when conditions are met"
deferred_fields:
  - name: "shippingAddress"
    collect_when: "User selects physical delivery"
    not_required_at_registration: true
    purpose: "Deliver user-requested order"
prohibited_by_this_form:
  - "contacts"
  - "preciseLocation"
  - "dateOfBirth"
  - "governmentIdImage"
backend:
  validate_schema_server_side: true
  reject_unknown_fields: true
  log_raw_request_body: false
  require_authenticated_scope_for_follow_up: true
data_flow_review:
  analytics_sdk: "Check trigger conditions and actual payload"
  processors: "Recipient list evaluated against reality"
  backups: "Lifecycle managed under approved policy"
rights:
  rectify: "Route updates to fields and related copies"
  erase: "Evaluate scope and legal exceptions"
  access: "Able to retrieve exact subject data"
release_gate:
  field_purpose_reviewed: false
  notice_reviewed: false
  network_trace_verified: false
  privacy_impact_screening: "pending"
~~~

### 21.1. Field Records Help Detect Unnecessary Requests

If Product wants to add **phoneNumber** to registration, they must provide:

- New purpose and why email cannot be used in that context.
- When the field is required or optional.
- Whether it is sent to any vendor.
- Separate retention/deletion rules.
- Whether the point-of-collection notice changes.
- Risks of mis-verifying phone numbers or out-of-purpose contact.

If a substantiated reason cannot be filled in, the better choice may be **not adding the field yet**.

### 21.2. Separate Form Config from Legal Decisions

Setting **optional_for_main_service: true** does not prove consent is valid; **field_purpose_reviewed: true** also creates no evidence if written automatically by a tool. Proper owners, approvals, documentation, and testing are required.

### 21.3. Data Inventory Must Match the Real System

If YAML states **preciseLocation** is not collected yet an SDK enables GPS or adds geolocation to crash reports, the documentation is wrong. Actual data from frontend, mobile SDKs, backend, and recipients must be inspected—not just the contract.

## 22. TypeScript Example: Server-Side Allowlist and Contextual Collection

The code below illustrates how to prevent **mass assignment** (inadvertently saving every field the sender submits) in a registration API. It is not a full authentication system, does not handle real login secrets, and does not automatically evaluate legal bases. Data used is test data.

~~~ts
type RegistrationInput = {
  email: string;
  displayName?: string;
};

type Parsed =
  | { ok: true; value: RegistrationInput }
  | { ok: false; code: "INVALID_INPUT" | "UNKNOWN_FIELD" };

const allowedKeys = new Set(["email", "displayName"]);

function isPlainRecord(value: unknown): value is Record<string, unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value) &&
    Object.getPrototypeOf(value) === Object.prototype
  );
}

function parseRegistration(payload: unknown): Parsed {
  if (!isPlainRecord(payload)) {
    return { ok: false, code: "INVALID_INPUT" };
  }

  // Prevent clients from injecting phone numbers, GPS, contacts,
  // internal flags, or marketing fields outside separate flows.
  for (const key of Object.keys(payload)) {
    if (!allowedKeys.has(key)) {
      return { ok: false, code: "UNKNOWN_FIELD" };
    }
  }

  if (typeof payload.email !== "string") {
    return { ok: false, code: "INVALID_INPUT" };
  }

  const email = payload.email.trim();
  // Minimal syntax check for illustration; production systems need
  // reliable business-appropriate validation and verification when required.
  if (
    email.length === 0 ||
    email.length > 254 ||
    !email.includes("@")
  ) {
    return { ok: false, code: "INVALID_INPUT" };
  }

  if (
    payload.displayName !== undefined &&
    (
      typeof payload.displayName !== "string" ||
      payload.displayName.length > 80
    )
  ) {
    return { ok: false, code: "INVALID_INPUT" };
  }

  const value: RegistrationInput = { email };
  if (
    typeof payload.displayName === "string" &&
    payload.displayName.trim() !== ""
  ) {
    value.displayName = payload.displayName.trim();
  }

  return { ok: true, value };
}

const demonstration = parseRegistration({
  email: "learner@example.invalid",
  displayName: "Sample Learner",
  preciseLocation: "Not allowed via this endpoint"
});

// demonstration.ok === false, because preciseLocation
// is outside the registration form's allowlist.
// Production apps also need authentication, rate limits,
// anti-abuse, session management, logging policies,
// purpose controls, and post-collection sync flows.
void demonstration;
~~~

### 22.1. Why Must Checks Run on the Server?

A user can craft requests manually, browser plugins can inject fields, or an SDK can be misconfigured. The backend must not write code like "copy entire payload into profile," because unneeded data can enter databases, logs, analytics, and backups even when the UI lacks that field.

### 22.2. Do Not Store Marketing Choices via Arbitrary Fields

The example above **does not accept marketingChoice** in the registration endpoint. If the product implements marketing choice in a separately evaluated flow, ensure:

- Clear purpose notice at the time of choice.
- Defined processing conditions and basis.
- State rules and ability to change/withdraw where applicable.
- Gating at sending systems and vendors, not just a UI flag.
- Proportionate notice-version/state evidence.

### 22.3. Validation Is Not the Only Access Control

Valid email format does not prove the sender owns that email. An account registered with someone else's address requires appropriate verification before sending sensitive data, linking accounts, or performing impactful actions. Collection APIs also need rate limits, cross-access checks, logging controls, and file management.

### 22.4. Do Not Log Payloads on Error

When the server returns **UNKNOWN_FIELD**, do not log the full payload to "debug" because the payload may contain passwords, verification codes, location, or third-party info. Log endpoint ID, error code, request ID, and minimized metadata; limit access and retention per operational purpose.

## 23. Testing Direct Collection Flows

### 23.1. Form Functional Testing

| Test | Expected Result |
| --- | --- |
| Leave truly optional field blank | Core function still completes |
| Leave truly required field blank | Clear explanation of why and how to fix |
| Omit contextual field not yet needed | No fake empty values or API errors |
| Enter long strings, Vietnamese Unicode, special characters | Consistent handling, no truncation overflow or data leakage |
| Submit out-of-schema field | Server strips/rejects per design, does not silently save |
| Edit previously declared info | Source updates accurately and related copies handled |
| User abandons before submit | Draft data has appropriate purpose and lifecycle |
| User opts not to provide optional field | Core function not blocked without reason |

### 23.2. Information and Choice Testing

1. Is clear notice shown **before or at the time of collection** per applicable conditions?
2. Can users understand why required fields are needed and what optional fields are used for?
3. Do different choices lead to different transmission flows?
4. On decline or withdrawal, do SDKs, queues, APIs, and vendors stop in-scope activity?
5. Are there any dark patterns, fake skip buttons, or settings flipping back on?
6. When a notice changes, does the system know which version was shown to the user?
7. Is a choice made on this device handled appropriately when logging in on another device?

### 23.3. Pre- and Post-Submit Network Testing

Do not check only the database. Use a test environment or appropriate synthetic data to observe:

| Milestone | Inspection Points |
| --- | --- |
| First page load | Which SDKs run, which requests fire, which cookies/IDs appear |
| Starting to type in a field | Any autosave, analytics capturing input content, or keystroke logging |
| Before clicking submit | Any draft payload or file already sent to server |
| After declining optional purpose | Is the related flow genuinely blocked |
| After valid consent for appropriate purpose | Only in-scope data/recipients receive data |
| After withdrawal | No out-of-scope processing remains; check batch/retry |
| After app/SDK update | Do contract, fields, and recipients still match |

### 23.4. Security Testing

- Does the endpoint enforce authentication/authorization properly?
- Can user A write data into user B's profile?
- Is there an endpoint downloading someone else's files without authorization?
- Does data appear in logs, error reports, or URLs?
- Are attachments properly checked and constrained?
- Does the UI leak another person's account details through validation errors?
- Are reasonable rate limits and anti-abuse controls in place?
- Are client-supplied values treated as untrusted on the server?

### 23.5. Storage and Deletion Testing

Inspect a record after:

1. User completes the form.
2. User abandons and draft expires.
3. User edits a field.
4. User changes a choice.
5. User closes account or exercises defined rights.
6. System replays queues or restores backups.
7. Vendor receives the corresponding processing request.

A "deleted" status in one table does not prove full lifecycle compliance; reconcile related copies/flows.

## 24. Risk Screening and Privacy Impact Assessment

### 24.1. Collection-Time Risk Scenarios

| Scenario | Consequence to Individual | Prevention/Mitigation |
| --- | --- | --- |
| Form requires unneeded home address | Loss of control over private info, higher breach impact | Do not collect or ask only when needed |
| SDK sends hashed email externally | Possible unexpected identity/behavior linking | Review purpose, conditions, payload, and recipients; do not send if inappropriate |
| Full ID upload required for simple ticket | Concentrates unnecessary sensitive data | Use lower-data verification, limit uploads |
| Chatbot stores chats with third-party data | Outsiders access out-of-scope info | Separate data, restrict vendor, avoid verbatim forwarding |
| Form records data before showing notice | Individual loses opportunity to understand/choose | Fix technical order, inspect autosave and SDKs |
| User enters unverified typo email | Sensitive info sent to wrong person | Verify email before consequential actions |
| Draft files never expire | Unneeded data persists indefinitely | TTL, cleanup, and verification |
| Optional UI field enforced as required on server | Users forced to disclose data to proceed | Sync frontend/backend contracts and test |

### 24.2. Assessing Likelihood and Impact

For each scenario:

- **Likelihood:** Under what conditions and timeframe, and how probable is the event? For example, an SDK transmitting every session has a different likelihood than a rare mis-send error.
- **Impact:** If it occurs, how might the individual lose control, be identified, face discrimination, suffer financial/physical/psychological harm, or struggle to rectify/erase?
- **Uncertainty:** Have network tests, vendor maps, bug histories, data dictionaries, and corresponding evidence been gathered?
- **Controls:** Reduce data/purpose, change defaults, add controls, and monitor effectiveness.

Do not score impact solely by legal fines or organizational reputation. Harm to individuals—especially vulnerable groups and severe situations—must be evaluated directly.

### 24.3. When Is Deep Assessment Needed?

PIA/DPIA screening, specialist review, or statutory conditions may be needed when:

- Collecting highly sensitive or children's data on a significant scale.
- Tracking location, detailed behavior, or automated profiling.
- Combining data from multiple sources to infer attributes affecting rights/benefits.
- Using biometric recognition or high-impact new technologies.
- Sharing data broadly with many parties or with unclear downstream reuse.
- Power imbalances exist making refusal difficult.
- The design could cause serious harm if wrong.

**PIA/DPIA conditions and requirements vary by law**; not every form automatically needs a DPIA, nor should assessment be skipped merely due to a low internal score formula.

### 24.4. "Ready to Ship" Does Not Just Mean Code Runs

Before launching a new collection feature, know:

- Are purposes and data approved by the right authority?
- Do notices and choices work at the right time?
- Has the actual data flow been tested?
- Are recipients and retention defined?
- Can data subject rights be exercised?
- Do identified risks have verified controls?

A functionally complete update may still be **ineligible to ship for privacy** if applicable obligations are unmet.

## 25. End-to-End Execution Process from Field Proposal to Operations

### Step 1 — Propose Need

Product/Business owner describes the feature and planned data, separating primary/secondary purposes. Do not write generic requests like "collect enough data to analyze later."

### Step 2 — Necessity Analysis

List each field, rationale, less-data alternatives, required/optional/contextual status, and consequences if omitted.

### Step 3 — Processing Condition Review

Appropriate lead determines legal basis/conditions, notices, special subject groups, choice rights, recipients, and specialized assessment obligations if any.

### Step 4 — Experience Design

UX/Content designs labels, just-in-time help, purpose separation, skip options, notice links, and edit/withdrawal mechanisms where applicable.

### Step 5 — Technical Design

Engineering/Ops designs allowlists, authorization, validation, SDK/telemetry flows, data contracts, minimal logging, retention, and deletion mechanisms.

### Step 6 — Verification Testing

Test UI, API, network, copies, choice states, third-party data, and access rights. Use appropriate synthetic data; never send production data to vendors just to test.

### Step 7 — Release Decision

Owner verifies conditions are met; parts needing Privacy/Security/Legal review are completed per process. Have scope-reduction or deferral plans if unresolved risks remain.

### Step 8 — Post-Release Monitoring

Track form errors, "asking too much" feedback, rectification/erasure requests, incidents, SDK/vendor changes, and payload drift. Re-review when purposes or technologies change.

### 25.1. Decision Flow Diagram

~~~mermaid
flowchart TD
    A[Propose Collecting Data Field] --> B[Document Purpose and Individuals Concerned]
    B --> C{Truly Needed for This Purpose?}
    C -- No --> D[Do Not Collect or Use Lower-Data Alternative]
    C -- Yes --> E[Classify Required / Optional / Contextual]
    E --> F[Assess Basis, Conditions, and Notice]
    F --> G{Risks or Additional Assessment Obligations?}
    G -- Yes --> H[PIA/DPIA or Specialist Review When Needed]
    G -- No --> I[Design UI, API Schema, and Data Flow]
    H --> I
    I --> J[Test Conditions, Payload, Vendors, Retention, and Rights]
    J --> K{Passed Release Gate?}
    K -- Not Yet --> L[Reduce Data, Fix Design, or Hold]
    L --> I
    K -- Passed --> M[Release and Monitor]
    M --> N[Re-review When Purpose, Data, or Recipients Change]
    N --> B
~~~

This is a governance diagram and **does not replace applicable law**. Some cases require prior consultation or specific conditions before processing; in those cases, the release gate must reflect that obligation.

## 26. Edge Cases Frequently Overlooked

### 26.1. User Types Without Clicking "Submit"

A form has autosave sending content to the server every few seconds. The user leaves the page thinking they provided nothing. In reality, the system already received partial data.

**What to do:** Identify which events create saved records, explain appropriately, consider local draft storage or data limits, secure temporary records, and set deletion limits. Do not rely on the "Submit" button label as the sole indicator of collection time.

### 26.2. Auto-Filled Data

Browsers or apps may autofill old full names, addresses, or phone numbers. Users may not notice those fields. Provide review mechanisms and do not transmit out-of-scope data merely because autocomplete populated a value.

**Verification point:** Which autofilled fields actually enter the request, are appropriately confirmed by the user, and meet necessity?

### 26.3. Data in Hidden Fields

A form may include hidden fields for campaign, device ID, referral, or employee ID. Data invisible to the user can still be personal data or increase linkability. Assess purpose and conditions like any other field; do not treat "hidden in HTML" as exempt from obligations.

### 26.4. URLs Leaking Content

If an email or private detail is placed in a query string, it can appear in browser history, logs, referrers, SDKs, or analytics tools. Use proper transmission/storage designs; do not put sensitive data in URLs just for implementation convenience.

### 26.5. Direct Collection via a Representative

A representative may register an account for a dependent or their client. Clarify:

- What authority does the submitter hold?
- Who does the data relate to?
- Who is entitled to receive notices or exercise rights?
- Is age/capacity verification required by law?
- Can the representative's profile be separated from the data subject's profile?

Do not merge two individuals into a single "user ID" giving the representative perpetual access to all data.

### 26.6. Public Information Still Needs a Purpose

That a user publicly displays their name on social media and re-enters it on a form does not mean the organization can automatically match that name with other datasets or build a private-life profile. Public sources and reuse must be analyzed separately under law and purpose.

### 26.7. Offline Event Collection

Businesses may receive:

- Business cards at conferences.
- Paper registration slips.
- Class attendance signatures.
- Event audio recordings or photos.
- Notes taken by staff during interviews.

Having no digital form does not mean having no information and protection obligations. Check **who receives the paper, where data goes, how it is digitized, access-controlled, retained, and destroyed**. A business card handed over in a professional networking context does not automatically grant permission for every campaign or onward sharing.

### 26.8. ID Numbers and Data "Verified on Behalf"

A service hires an identity vendor to verify user-provided info. Two flows may exist:

1. User sends info directly to the service or a provider acting on its behalf.
2. Service receives verification results, reference data, or data from another source.

Distinguish **source, role, purpose, retention, and access rights** for each flow. Do not automatically store ID images if a properly designed verification outcome suffices.

## 27. Eight Practical Scenarios

### Scenario A — Course Signup Requiring Home Address

An online learning platform offers only digital content. The signup form requires home address and phone number, even though account verification uses email. Product argues the data might be useful for market analysis later.

**Analysis:** Address and phone lack a clear reason for the core function; "might be useful" does not prove necessity. Separate account creation from secondary purposes and distinct choices.

**Remediation:** Review required fields, remove or move to contextual collection if a physical delivery or support need exists; update schema, UI, notice, and retention; review whether legacy data has a valid retention purpose.

**Takeaway:** **Collecting from the user themselves does not mean collecting beyond need.**

### Scenario B — Marketing Integration Fires Before Selection

A signup page displays a privacy notice and marketing toggle below the form, but the ad SDK already sends device IDs and page-load events as soon as the website opens.

**Analysis:** The technical flow may have collected/sent data before the user could make the choice required by the activity and applicable law. A banner does not retroactively fix already fired requests.

**Remediation:** Inspect network traces before and after each choice, classify SDK purposes, determine processing conditions, block initialization if needed, update tag manager, and review already transferred data.

**Takeaway:** **Actual collection timing must match processing conditions and notices.**

### Scenario C — Buyer Enters Gift Recipient's Phone Number

A customer buys a gift and enters the recipient's phone number for the courier. The company later adds that number to an ad audience and automatically creates an account.

**Analysis:** The buyer enters it directly, yet the phone number may belong to someone else. Collecting for delivery does not justify account creation or marketing.

**Remediation:** Use strictly for delivery operations within scope, assess indirect source obligations toward the recipient, apply statutory notices/conditions, limit recipients and retention.

**Takeaway:** **The person typing and the subject to whom the data relates can be two different people.**

### Scenario D — Support Form Inadvertently Captures Health Records

A customer reports being unable to log in and attaches medical record photos, an ID document, and a screenshot containing an OTP code "as proof." The ticketing system keeps all files for 10 years and sends them to an AI summarizer.

**Analysis:** Excess and sensitive data may have entered multiple systems, creating far higher risk than resolving a login error requires.

**Remediation:** Guide customers not to send unneeded OTPs/IDs; quarantine received files, restrict access, and evaluate deletion/masking per conditions; review AI vendor, retention, and alternative verification mechanisms.

**Takeaway:** **Upload boxes and support chats are collection points requiring full governance.**

### Scenario E — User Abandons Job Application

A candidate uploads a CV and enters details without clicking submit. The system keeps drafts forever, recruitment marketing emails are sent based on partial input, and an analyst downloads data to profile candidates.

**Analysis:** Data may have been collected during autosave, yet the submission purpose was never completed. Review notice at draft-save time, conditions for email use, retention, and sharing.

**Remediation:** Limit draft duration and purpose, explain before autosave when appropriate, do not automatically use incomplete data for secondary purposes, verify draft and copy deletion.

**Takeaway:** **Abandoning a form does not mean the system collected no data.**

### Scenario F — App Wants to Verify Age

A service needs to know users meet a minimum age requirement. The team proposes collecting full date of birth, ID document, and facial photo from everyone, stored forever "for proof."

**Analysis:** Legal requirements and actual proof level must be identified. Lower-data options may exist, though some industries/contexts carry specific verification mandates.

**Remediation:** Assess how to verify the age threshold, fraud risk level, data needed to store, verifying party, retention period, and extra conditions for children/sensitive data. Never assume the simplest method always suffices or the most data-heavy method is safest.

**Takeaway:** **Necessity and proportionality must be justified in context.**

### Scenario G — UI-Minimal Data, API Saves Extra Fields

The UI only has email and display name. A test tool sends a payload with **contacts**, **preciseLocation**, and **internalRole**. The backend copies the entire object, saving those fields into the database and logs.

**Analysis:** Minimal frontend design does not protect the server from out-of-schema fields or crafted requests. Unneeded data can persist across stores and recipients.

**Remediation:** Backend allowlist and validation, prevent mass assignment, test out-of-schema fields, review logs/analytics that received data, restrict access, and handle unneeded copies per procedure.

**Takeaway:** **Field policies must be enforced at the trust boundary, not just on screen.**

### Scenario H — Location Service App Upgrade

An app previously let users pick a city to find nearby services. A new version requests precise GPS and keeps minute-by-minute tracks for months, citing "better results."

**Analysis:** Granularity, frequency, duration, purpose, and consequences changed significantly. This cannot be treated as a routine UI upgrade.

**Remediation:** Compare objectives with lower-data alternatives, check device permission and notice conditions, screen for PIA/DPIA under law, limit retention/sharing, and offer manual area entry when appropriate.

**Takeaway:** **Direct collection via sensors also requires purpose, granularity, and lifecycle limits.**

## 28. Metrics for Monitoring Collection Quality

### 28.1. Do Not Measure Only Form Completion Rate

A form forcing everyone to enter a phone number might increase collected data while creating privacy risk, higher abandonment, or poor data quality. A success metric based solely on **filled fields** can encourage over-collection.

Track also:

| Metric | Governance Question |
| --- | --- |
| % of fields with clear purpose and owner | Are there fields no one can justify? |
| % of optional fields genuinely working | Does the server force entry despite UI saying optional? |
| Number of fields removed after review | Is Privacy by Design reducing collection at source? |
| % of forms with point-of-collection info | Can users understand right when deciding? |
| Drift between schema and actual payloads | Do SDKs/APIs send unlisted fields? |
| Choice state enforced across systems | Do decline/withdrawal stop related flows? |
| Number of expired unpurged draft files | Do autosaves/uploads have proper lifecycles? |
| % of rectification requests executed accurately | Are data quality and rights supported? |
| Count of "asked for irrelevant info" complaints | Are forms or support over-collecting? |
| Count of collection-point/log exposure incidents | Are channel and logging controls effective? |
| Number of unreviewed SDK/vendor changes | Are unassessed new flows emerging? |

### 28.2. Do Not Optimize the Wrong Metric

- Reducing abandonment by pre-ticking choice boxes can weaken privacy.
- Speeding up support by demanding full records can generate unneeded sensitive data.
- Eliminating all logs can destroy the ability to investigate unauthorized access; use **purposeful minimal logs**.
- Forcing fake values into required fields degrades accuracy and risks misdirected communications.

### 28.3. Treat User Feedback as a Design-Change Signal

User questions like "Why do you need my date of birth?", "I opted out—why am I still getting ads?", "Where does this data go?", or "I typed without submitting—how did you know?" are **assessment signals**, not just tickets to close quickly. Support should have a channel to feed them back to Product, Engineering, Operations, and Privacy.

## 29. Pre- and Post-Deployment Checklists

### 29.1. Before Opening a Collection Point

| Question | Expected Evidence or Outcome |
| --- | --- |
| Does the activity have a specific purpose? | Feature description, primary/secondary purposes, and owner |
| Who is data collected from and who does it relate to? | Distinguish submitter, subject, representative/recipient |
| Is it declared, observed, or inferred data? | Data dictionary with source and generation method |
| Does every field have a necessity rationale? | Field-to-purpose map and lower-data alternatives |
| Are required/optional/contextual statuses justified? | Feature matrix and collection conditions |
| Are sensitive data, children, or vulnerable groups involved? | Conditions and impact screening per law/context |
| Is an appropriate legal basis/processing condition in place? | Review record with accountable person |
| Is point-of-collection notice clear and timely? | Versioned UI/notice and UX check |
| Are choices, if needed, independent and meaningful? | State tests, no pre-checking/improper bundling |
| Is auto-collected SDK/cookie data verified? | First-load network trace, before/after choices |
| Does the backend accept only in-schema fields? | Unknown fields / mass assignment tests |
| Is content minimized in logs, telemetry, and crash reports? | Redaction config and payload tests |
| Are typos, third-party data, and uploads protected? | Validation, access control, and handling policy |
| Are destination systems/recipients known? | Data flow, contracts, rights, scoped storage locations |
| Are retention and lifecycle rectification/erasure in place? | Retention schedule, jobs, copy/draft policies |
| Is there a channel for subjects to exercise rights? | Support guide and data retrieval capability |
| Were risks reviewed before launch? | PIA/DPIA screening when needed, clear decision |
| Tested with synthetic data and user-decline cases? | UX, API, vendor, security, logging tests |
| Is there a post-update check plan? | SDK/schema/recipient triggers and responsible owner |

### 29.2. After Release

| Question | How to Verify |
| --- | --- |
| Do actual payloads still match the data contract? | Compare requests with schema and recipients |
| Are optional fields genuinely skippable? | Test form and backend |
| Does the notice still match product behavior? | Check version, features, vendors |
| Are user choices enforced cross-system? | Test SDK, API, batch, providers, and retries |
| Are drafts/attachments retained longer than needed? | Audit TTL, storage, and cleanup |
| Did updates introduce new data collection? | Change review and network inspection |
| Can users rectify/erase within defined rights? | Run synthetic DSR scenarios |
| Have support staff permissions expanded beyond need? | IAM review and access testing |
| Any signs of data exposure in logs, URLs, or tickets? | Inspect logging and environment protections |
| Is there evidence resolving over-collection complaints? | Tickets, Product/Ops/Privacy actions, and outcomes |

### 29.3. Stop Gate When Conditions Are Unmet

If any of these are found:

- Unclear who data is being sent to.
- Organization cannot explain purpose or necessity.
- SDK sends data outside required processing conditions.
- Form collects sensitive data without appropriate safeguards.
- Backend accepts and silently saves out-of-scope fields.
- Data store or vendor lacks controls for draft/temp data in a risky context.
- No decision lead for critical obligations and exceptions.

then **notify the owner and appropriate lead, reduce scope, or pause new collection** per runbook/policy, rather than logging a "fix later" ticket and shipping anyway. Specific measures must be proportionate to risk, obligations, and user impact.

## 30. Common Misconceptions

**"The user entered it themselves, so all subsequent processing is permitted."** No. Direct source does not determine lawfulness, purpose, or reuse conditions.

**"The form has a checkbox, so valid consent certainly exists."** No. Purpose, information, voluntariness, specificity, choice action, and applicable law must all be checked.

**"Every direct collection must rely on consent."** Not necessarily. Some activities may rely on other legally recognized bases/conditions. Determine per purpose and activity.

**"User enters data for themselves, so no one else's data is involved."** They may enter gift recipients, emergency contacts, colleagues, or conversation content; distinguish subjects.

**"Required because Product wants data for analytics."** Business benefit does not automatically make a field mandatory for the core service.

**"Reducing field count alone achieves minimization."** Granularity, frequency, timing, recipients, and retention must also be considered.

**"Before clicking Submit, the system has not collected data."** Autosave, SDKs, and uploads may transmit before submission.

**"Direct collection means only typed info."** Observed data and interaction metadata may exist, with conditions and scope requiring classification.

**"Hashed data is definitely anonymous."** Hashes and pseudonyms can still be linked or re-identified in many contexts.

**"OS permission satisfies all privacy conditions."** Sensor access permissions do not replace determining purpose, basis/conditions, notice, and statutory rights.

**"Cookies or technical logs always need the same consent button."** Legal conditions vary by processing type and country; classify substantively.

**"A footer notice suffices even if an SDK sends earlier."** Check timing and content of information against actual processing flows.

**"A field optional on UI can be required in the API."** That implementation creates contradiction and can coerce improper collection.

**"Frontend lacks the field, so server cannot receive it."** If the backend copies the full payload, out-of-schema fields can still be saved.

**"Info in support tickets is not personal data."** Tickets, chats, images, and recordings can contain highly sensitive data.

**"User-uploaded files can be freely used to train internal AI."** Appropriate purpose and conditions, vendor analysis, rights, and retention limits are needed.

**"We can keep all abandoned forms because the user might return later."** Valid purpose, notice, retention limit, and draft/temp deletion mechanisms are needed.

**"One primary-database delete deletes all data."** Logs, analytics, queues, caches, backups, and vendors may still hold copies.

**"Updating the policy suffices to enable new collection."** Processing conditions, actual implementation, notice/choice, and control effectiveness must be reviewed.

**"No hackers means no privacy risk."** Over-collection, unexpected disclosure, or purpose misuse can still harm individuals.

**"Third-party data entered by customers is the customer's responsibility; the organization need not care."** The organization must still assess roles, purpose, provenance, obligations, and the third party's statutory rights.

**"Every strictly validated field is quality, necessary data."** Validation does not prove data should be collected.

**"More data always enables better support."** Over-collection increases risk, cost, errors, and privacy burden.

**"PIA/DPIA is only needed after an incident."** Many risks should be addressed in design, and law may require assessment prior to certain activities.

## 31. Self-Check Questions and Exercises

### 31.1. Conceptual Questions

1. State the differences between "direct collection from the subject," "data actively provided by the user," and "system-observed data."
2. Why does a user self-entering their email not automatically mean they consented to advertising?
3. A buyer enters a gift recipient's phone number. How should the organization classify the source and subject of this field?
4. When a form only needs residential area, how does continuous precise GPS collection differ in purpose, granularity, and risk?
5. An optional field can be skipped in the UI, yet the API rejects requests missing that field. What are the design and transparency risks?
6. Why can network request inspection reveal issues invisible when only reading the form and policy?
7. When can form-entered data end up in logs, queues, vendors, and backups?
8. Why does a user abandoning a form not prove the system holds none of their data?
9. An uploaded file contains health data unrelated to the support request. What factors should Ops and Support evaluate?
10. Distinguish a short point-of-collection notice from a detailed privacy notice. Why must they be consistent?
11. When a field collected for a transaction is reused for marketing, what factors must be analyzed?
12. Does hashing an email eliminate all personal data obligations? Why or why not?
13. How does contextual collection reduce data compared to asking everything at signup?
14. What fields does a data dictionary need to execute rectification or erasure across the lifecycle?
15. Why do backend allowlists and validation not replace assessing processing basis/conditions?
16. What must change when a new vendor or SDK starts receiving directly collected data?
17. When an individual withdraws a choice for a secondary purpose, where should operations verify beyond the UI?
18. Why might a PIA/DPIA need to examine collection-point impacts even when system security is strong?

### 31.2. Exercise A — Redesign Learning Registration

**Hypothetical Context:** A form requests email, password, real name, phone number, date of birth, address, occupation, and contacts. The service mainly delivers digital lessons. A few learners want certificates bearing their real name and buy printed materials.

**Tasks:**

1. Create an inventory of each field and its proposed purpose.
2. Classify as required, optional, contextual, or should not collect yet.
3. Propose when to ask for real name for certificate printing and shipping address for materials.
4. Draft short notice samples for the two contextual fields.
5. Identify data flows to inspect when adding an email provider and a courier.
6. Design a test ensuring optional fields are genuinely skippable in the API.
7. List conditions still requiring legal review before finalizing the interface.

**Success Criteria:** Substantive purpose per field, reduced collection at signup, no single legal basis blindly applied across all purposes.

### 31.3. Exercise B — Autosave and Analytics Audit

**Hypothetical Context:** A counseling/support form lets users write free text. Without clicking "Submit," the browser autosaves every 5 seconds and an SDK sends events containing typed text.

**Tasks:**

1. Draw a data diagram from typing start to server, SDK, and vendor.
2. Distinguish data the user intended to send from data collected before submission.
3. Identify purposes, conditions, and notices requiring review.
4. Design an approach that avoids sending free-text content to analytics.
5. Set lifecycles for abandoned drafts and attachments.
6. Propose tests before/after choices and upon leaving the page.

**Success Criteria:** Identifies actual collection timing, reduces transmitted data, avoids using the "Submit" button as a false boundary.

### 31.4. Exercise C — Collecting Delivery Recipient Info

**Hypothetical Context:** A buyer wants to send a gift to someone else. The form has recipient name, phone number, and address, plus a "consent to promotions" flag enabled by default for the recipient.

**Tasks:**

1. Distinguish the two subjects and collection sources of each field.
2. Identify data needed for delivery and data that can be minimized.
3. Assess whether using the recipient's number for marketing is an independent purpose.
4. State information/rights obligations to verify under applicable law.
5. Propose a data contract preventing automatic push of recipients into marketing CRM.
6. Design handling when the recipient requests no contact outside delivery.

**Success Criteria:** Does not conflate submitter with data subject; does not infer proxy consent for non-transactional purposes.

### 31.5. Exercise D — Testing Collection API and Logs

**Hypothetical Context:** Backend accepts JSON and writes all keys to the database. Error logs include request bodies. Product adds an optional field, yet backend marks it required. A browser plugin can inject location data into payloads.

**Tasks:**

1. Point out where out-of-scope data is collected and propagated.
2. Design server-side allowlist and schema validation.
3. Explain how to log errors without storing excess personal payloads.
4. Write test cases for unknown keys, optional fields, Unicode data, and requests containing tokens.
5. Determine how to handle data erroneously written to logs or vendors.
6. Establish a release gate ensuring UI/API/notice/data catalog align.

**Success Criteria:** Fixes server-side root cause and data flows, not merely hiding fields in the UI.

### 31.6. Exercise E — Sensor Data Collection

**Hypothetical Context:** An app recommends nearby locations by area. A new version requests continuous GPS, keeps tracks for 180 days, and shares device IDs with two different SDKs.

**Tasks:**

1. Write risk scenarios affecting individual rights and freedoms.
2. Compare manual city entry, on-demand approximate location, and continuous GPS.
3. Analyze changes in purpose, data, recipients, and retention.
4. Identify notice and processing conditions requiring legal review.
5. State when PIA/DPIA screening or specialist review is needed.
6. Propose tests with users denying location permission and SDK tests before activation.

**Success Criteria:** Less intrusive design alternatives, contextual risk assessment, and genuine technical verification.

### 31.7. Group Exercise — "Mandatory Field" Critique

Divide into:

- **Product:** Presents product value and why collection is desired.
- **Engineering:** Explains collection, storage, transmission, logging, and deletion.
- **UX:** Checks how users understand/choose.
- **Privacy/Legal:** Evaluates purpose, conditions, and rights.
- **Support/Operations:** Reports real-world feedback and post-collection data handling capability.

Each group must answer:

1. If the field is removed, what specific feature is lost?
2. Is there a lower-data solution?
3. Can the field be collected at another time?
4. Who receives the data and how long does it persist?
5. How are users informed and how do they exercise rights?
6. What tests prove the design is implemented accurately?

**Output:** A reviewed field catalog, uncertainties, owners, decisions to collect or refrain, and pre-release conditions.

### 31.8. Guiding Answers

There is no single right form for every product. A strong solution requires:

- **Clear data source:** Know who inputs, who data relates to, and what is observed/inferred.
- **Clear purpose:** Each field has a corresponding collection rationale, not vague benefits.
- **Minimal data:** Consider not collecting, reducing detail, optionality, and contextual collection.
- **Right conditions:** Do not equate typing with consent; cross-check applicable law.
- **Transparency:** Users understand point of collection and secondary activities within obligations.
- **Matching engineering:** Frontend, backend, SDKs, logs, and recipients enforce the defined scope.
- **Clear lifecycle:** Retention, rectification/erasure rights, and copy/draft handling exist.
- **Evidence:** Tests, network traces, data contracts, owners, and decision records.
- **Risk screening:** Recognizes sensitive contexts and obligations for deeper assessment if needed.

## Conclusion

**Direct collection from the data subject** is the starting point of much of the personal data lifecycle, yet does not guarantee data was provided voluntarily, is necessary, or may be used for every purpose. Collection source, act of provision, observed data, inferred data, processing basis, and data subject rights **must be clearly distinguished**.

Good design begins by asking **"What do we truly need to collect, for what purpose, at what moment, and for how long?"**. The organization must then clarify required/optional/contextual fields, deliver just-in-time information, provide meaningful choices when required by law, limit sensitive and third-party data, secure forms/APIs/files/SDKs, govern providers and logs, build rectification/erasure capabilities, and assess impacts under appropriate conditions.

When those requirements are embodied in data contracts, UX, backend allowlists, SDK flows, retention, testing, and support workflows, **Privacy by Design** ceases to be a promise on a policy page. It becomes the mechanism helping individuals understand and control data collected from them, reducing risk and preserving organizational accountability **throughout the entire personal data lifecycle**.
