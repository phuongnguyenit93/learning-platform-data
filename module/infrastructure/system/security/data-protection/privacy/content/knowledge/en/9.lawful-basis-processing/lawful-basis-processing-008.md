# When Lawful Basis Assessment Is Required

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what a **lawful basis for processing personal data** is, why it must be assessed per processing activity, and why having data in a system does not automatically mean permission to use it.
2. Identify **when initial assessment is required**: before collecting, using, sharing, retaining, or generating inferred data for a defined purpose.
3. Recognize **triggers mandating reassessment**, such as changing purposes, adding sensitive data, deploying AI models, changing partners, extending retention periods, or new data subject rights/requests.
4. Distinguish lawful basis from **processing purpose, consent, necessity, compatibility, transparency, security obligations, and privacy impact assessments**.
5. Use a decision workflow and minimal documentation set to substantiate **who processes which data, for what purpose, under which conditions, for how long, and when reassessment is required**.
6. Know when to escalate issues to privacy, legal, or compliance teams instead of guessing regulations.

> **Key message:** Identify and verify the lawful basis **before starting a processing activity**, then **reassess whenever conditions or purposes change**. Never ask a user for consent once and assume all future uses of the data are permitted.

**Lesson scope:** Terms regarding lawful basis are used to explain privacy governance methodology. Each legal system has its own **bases, conditions, exceptions, evidentiary requirements, and specific rules**. Examples of familiar bases in certain legal frameworks, particularly GDPR, **are not a default list applicable to every organization in Vietnam or every country**. Before deployment, verify currently effective regulations applicable to the organization, activity, and data subjects.

## 2. What Is a Lawful Basis?

### 2.1. The Legal Question Behind a Technical Operation

A **lawful basis (legal ground for processing)** is an appropriate legal condition or ground permitting an entity to carry out a personal data processing activity in a defined context, under the applicable regulatory system.

For example, the following technical operations can all process personal data:

- Saving a user's email upon registration.
- Querying a profile to deliver an order.
- Sending a phone number to a shipping carrier.
- Analyzing interaction history to generate a predictive score.
- Sending health information to another unit.
- Retaining records after an account closes.
- Deleting or restricting data usage upon a valid request.

An SQL statement or API call does not reveal whether an activity is permitted. Answering requires knowing the **purpose, data types, roles of the parties, data sources, affected individuals, timing, legal conditions, and execution methods**.

### 2.2. Lawful Basis Differs from Processing Purpose

- **Purpose** answers: "What outcome are we processing data to achieve?"
- **Lawful basis** answers: "Under which legal condition is processing for that purpose permitted?"
- **Necessity / minimization** answers: "How much data is needed and which operations must occur to reach the purpose?"
- **Transparency** answers: "Are individuals appropriately informed about the processing?"
- **Security** answers: "How is data protected against unauthorized access or misuse risks?"
- **Data subject rights** answers: "What rights do individuals hold over this activity and data, and how does the organization support them?"

These questions **complement one another**. Establishing a lawful basis does not erase duties of purpose limitation, minimization, transparency, security, bounded retention, and supporting individual rights.

### 2.3. Order Example

A customer places a home delivery order. To complete the order, the system needs recipient info and address. The product team must determine a lawful basis suited to the transaction and applicable rules. Yet even when order processing is permitted, that **does not automatically allow**:

- Collecting extra ID document scans if unnecessary for the defined function or obligation.
- Sending multi-year purchase histories to the shipping carrier.
- Using the delivery address to build interest profiles for ads without assessing the separate purpose and conditions.
- Keeping all information indefinitely "for convenience later."

Thus, **assessing lawful basis is not checking a "lawful" box for the entire database**. It must tie to actual activities and proper boundaries.

## 3. When Is Initial Lawful Basis Assessment Required?

### 3.1. Before Deploying Personal Data Processing

The operational principle is **assess before collecting or starting a processing activity**. For a new feature, assessment must occur during requirements or design—not waiting until after release to backfill paperwork.

Establish early:

1. **Who** are the individuals whose data is involved and which organization/party decides the purpose.
2. The **specific purpose** of processing.
3. **Data types and sources**: user-entered data, system-generated data, third-party data, or inferred data.
4. **Operations**: collecting, recording, storing, analyzing, combining, sharing, deleting, or making decisions based on data.
5. **Legal conditions** applying to that activity, including supplemental conditions if any.
6. **Limits and controls**: necessity level, notices, choices/rights, recipients, durations, security, and demonstrability.

### 3.2. Not Only When Users Fill Out Forms

An organization can process personal data **without opening a new form**:

- SDKs automatically capture IPs, device IDs, or usage events.
- Systems generate interest tags, predictive scores, or embedding vectors.
- A table is joined with partner data.
- Operational data moves into an analytics warehouse.
- Staff export customer lists to files.
- Data is retained after the original purpose ends.

These activities also require reviewing purpose and lawful basis; one cannot assume "the data already exists so no assessment is needed."

### 3.3. Checkpoints Before Expanding Features

| Stage | Appropriate Timing | Required Output |
| --- | --- | --- |
| Requirements framing | When an idea involves personal data processing | Description of purpose, affected persons, needed data |
| Design | Before locking forms, schemas, SDKs, models, or integrations | Assessment of lawful basis/conditions, data-minimization measures |
| Pre-release | Before real data is processed or sent to new recipients | Confirmation actual flows match approved records |
| Operations | When purpose, data, recipients, or risks change | Reassessment and updated policies/controls |
| Feature retirement | When purpose or processing conditions no longer apply | Halt collection/use; manage retention, deletion, or restriction |

**Lawful basis must be determined from actual activities.** Never pick a legal basis first and try to rewrite feature descriptions to match it.

## 4. Situations Requiring Reassessment

A basis evaluated at launch is not an unbounded license across time and scope. **Trigger a review** when processing conditions change enough to potentially affect prior conclusions.

| Change Event | Why Reassess? | Example |
| --- | --- | --- |
| **New purpose** | A basis fitting the old purpose may not fit the new one | From order support to targeted advertising |
| **Reusing data for analytics or research** | Purpose, expectations, and secondary use conditions may differ | Using support messages to train a classifier |
| **Collecting extra data categories** | New info types can raise requirements or impact | Adding ID photos, exact location, health data |
| **Processing particularly sensitive data** | May carry extra legal conditions beyond general basis | Using biometrics for identification |
| **New user groups** | Children, employees, or dependent relationships carry different requirements | Opening app to young students |
| **Predictions, profiling, automated decisions** | Outputs and impact differ from source data processing | "Dropout risk" scores from usage behavior |
| **New partners / vendors** | New recipients and data reuse possibilities appear | Forwarding events to ad SDKs |
| **Transferring data or changing processing location** | Rules on recipients, locations, and data transfers may arise | Changing storage region / processing contractor |
| **Adding data sources / combining profiles** | Identifiability and inference purposes change | Joining order data with location data |
| **Extending retention periods** | Basis to retain part of data may have ended | Keeping customer logs from weeks to years |
| **Changing verification or consent management** | Conditions permitting processing may no longer hold | Removing child representative verification step |
| **Individual changes choice or exercises rights** | Must check which activities continue, stop, or restrict | User withdraws consent for one purpose |
| **Changes in relevant rules or obligations** | Applicable conditions can evolve over time | New regulations for data types / products |
| **Service closure, contract end, or business transfer** | Basis for some initial activities may cease | Closing account while keeping records for another purpose |
| **Unexpected collection detected** | Live flow differs from approved description | Gateway logging raw payloads containing sensitive data |

A minor UI tweak does not necessarily require a full legal review if data, purpose, conditions, and risks remain unchanged. However, there must be a **change-screening mechanism** to determine when deep review is needed rather than letting engineering skip it unilaterally.

## 5. Examples of Lawful Basis Types in Certain Legal Frameworks

There is no **single list of bases applying to every country**. To understand how distinctions work, one can reference bases commonly discussed in the **European Union's GDPR**. This is purely an educational example of reasoning; verify currently effective texts and applicability in concrete scenarios.

| Example Basis Under GDPR Structure | General Meaning | Assessment Question |
| --- | --- | --- |
| **Consent** | Processing per qualifying agreement of an individual with decision capacity | Is consent freely given, specific, informed, and withdrawable as required? |
| **Necessary for contract performance** | Processing genuinely needed for a contract with the individual or pre-contractual steps at their request | Without processing this data, can the specific contractual obligation be performed? |
| **Compliance with a legal obligation** | Processing needed to fulfill a legal obligation applying to the organization | Which rule imposes the obligation, which fields are required, and how long retained? |
| **Protecting vital interests** | Processing needed to protect life/vital interests in appropriate circumstances | Is there a severe threat genuinely requiring such processing? |
| **Public interest task / official authority** | Processing needed for a public task or exercising vested authority | Is there a valid task/authority and clear legal boundary? |
| **Legitimate interests** | Weighing legitimate interest, necessity, and individual rights/interests under applicable conditions | Can need, necessity, and rights balancing be demonstrated? Are there subject-type restrictions? |

**Key takeaway:** The structure above belongs to one specific legal framework. Elsewhere, lawful processing mechanisms, non-consent cases, or proof duties may be structured differently. Never self-tag `legitimate_interests`, `contract`, or `consent` and assume the system complies with local law where processing occurs.

### 5.1. Consent Is One Basis, Not the Default Answer for Everything

Where law requires consent, examine scope, notices, collection method, voluntariness, capacity of the consenting person, and withdrawal mechanisms. Conversely, some activities fall under other conditions/bases under applicable rules; avoid forcing every operation behind a checkbox if doing so misleads users.

### 5.2. Do Not Infer a Basis from Internal Labels

Items like "implicit consent," "needed for operations," "business interest," "company policy compliance," or "serving customers" **are not valid legal bases on their own**. There must be alignment between actual operations and conditions prescribed by applicable law.

## 6. Decision Process: Assess Before, Reassess on Change

### 6.1. Overall Assessment Flow

```mermaid
flowchart TD
    A["Proposed or changed personal data processing activity?"] --> B["Describe purpose, data, sources, operations, and affected persons"]
    B --> C["Identify laws, party roles, and applicable conditions"]
    C --> D["Evaluate appropriate lawful basis for the activity"]
    D --> E{"Additional conditions or significant risks?"}
    E -- "Yes" --> F["Review special data, children, sharing, PIA/DPIA, rights, safeguards"]
    E -- "No" --> G["Review necessity, transparency, retention, and rights"]
    F --> H{"All conditions fully met?"}
    G --> H
    H -- "No / unclear" --> I["Adjust or pause; escalate to accountable reviewer"]
    H -- "Yes" --> J["Document, approve, and deploy with controls"]
    J --> K["Monitor changes, rights requests, and retention limits"]
    K --> L{"Any change affecting conclusion?"}
    L -- "Yes" --> B
    L -- "No" --> K
```

The diagram is a **governance framework**; it does not replace verifying a valid basis under a specific legal text.

### 6.2. Seven Practical Steps

1. **Identify the activity:** Don't just name the feature; record which data is pulled, transformed, used, and transferred.
2. **Define the purpose:** The purpose must be concrete enough to test necessity and compatibility.
3. **Identify laws and roles:** Where does the org operate, whose data is it, who decides the purpose, who processes on instructions?
4. **Examine bases and conditions:** Assess why the cited basis fits the activity; if data/subjects carry extra requirements, review separately.
5. **Narrow scope:** Process only genuinely needed fields, sources, subjects, durations, and recipients.
6. **Design rights, transparency, and protections:** Provide disclosures, preference controls, access control, security, and proper retention/deletion workflows.
7. **Document and monitor:** Save conclusions, approvers, evidence, conditions, and triggers for re-review.

Never choose a basis merely because it is **most convenient for the product**. When uncertain, escalate to the accountable team rather than guessing or deploying "temporarily" with real data.

## 7. When a New Purpose Emerges

### 7.1. One Dataset Can Serve Multiple Purposes

Suppose a learning service collects emails to create accounts and send course enrollment notices. Later, the growth team wants to use emails to advertise partner products.

This is not just an email-sending code change; **the purpose of using the data has changed**. Evaluate:

- How does the new purpose relate to the original purpose?
- Were users informed and could they reasonably foresee the further use?
- Which processing basis/conditions apply to the new purpose?
- If consent or separate choice is needed, can the system enforce it?
- Who will receive the data, use it for their own purposes, or share further?
- Is there a way to achieve the goal without exporting individual-level lists?

**Do not automatically reuse the old conclusion.** Account processing may have been vetted as appropriate without proving any right to use emails for partner ads.

### 7.2. Assessing Compatibility of Further Processing

Some legal frameworks require checking **compatibility between the original purpose and further purpose**, or prescribe separate conditions for further processing.

Important factors often include the link between the two purposes, collection context, individual expectations, data nature, consequences, and safeguards. **Compatibility review does not replace checking other legal conditions.** Concluding "it's new but benefits users" is never enough.

### 7.3. When Only Technical Means Change

Migrating a database to a new service to continue the exact same purpose may not be a new purpose. However, verify factors that can alter processing conditions: vendor, storage region, access rights, new log data, retention limits, and whether the vendor uses data for its own purposes.

**Do not review purpose names superficially; review actual changes in data and risk.**

## 8. When Adding New Data or Increasing Sensitivity

### 8.1. Data Needed for a Feature Is Not Always All Data Collectible

An app only needs aggregate counts of lesson completions yet proposes collecting date of birth, GPS location, and message contents to "analyze deeper." When adding those fields, assess separate purpose and conditions **before enabling collection**, rather than waiting until data sits in storage.

A basis suited to a delivery address **does not automatically** cover health or biometric info added later.

### 8.2. Sensitive or Specially Protected Data

Certain data types carry stricter conditions depending on law, such as health info, biometrics used for identification, genetic data, beliefs, intimate life, children's data, or records posing high impact.

**Under the GDPR framework**, certain "special categories of personal data" carry dedicated condition regimes beyond identifying an ordinary lawful basis; criminal conviction data also follows dedicated rules. Specific classifications **should not be copied verbatim to other legal systems**.

When high-impact data appears, the team must:

1. Classify data under applicable regulations and policies.
2. Determine general basis and supplemental conditions if required by law.
3. Prove necessity; check whether verification outcomes or coarser data suffice.
4. Review who can view, for what use, retention, vendors, and inference potential.
5. Check whether privacy impact assessment, enhanced safeguards, or specialist consultation is needed.

### 8.3. "Non-Sensitive" Data Can Still Cause Harm When Combined

Access timestamps, frequented locations, or content viewing history can help infer deeply private facts. When **combining sources** or creating **derived data**, organizations must examine whether the nature and impact changed enough to warrant revisiting the lawful basis/conditions.

## 9. When Processing Data of Children or Vulnerable Persons

### 9.1. Age and Representative Authority

A service initially built for adults that later opens to young students must re-review **data subjects, notices, lawful basis, consent where applicable, representative rights, and safeguards**.

No single age threshold applies across all services and countries. A child's autonomy, parent/guardian roles, and verification requirements vary by age, processing type, and legal regime.

A "parent consents" checkbox is not automatically sufficient for all activities, particularly when data powers continuous tracking, sensitive profiling, or external sharing.

### 9.2. Power Imbalance and Voluntariness

In employment, education, healthcare, or essential services, an individual may struggle to refuse requests for data. This requires serious scrutiny **if the organization intends to rely on consent** or any mechanism needing genuine choice.

Example: employees forced to accept facial image usage for an auxiliary feature to keep working raises questions around voluntariness and alternatives. Assess applicable legal conditions, purpose, necessity, and less intrusive solutions.

### 9.3. Do Not Turn Protection into Unbounded Surveillance

A child safety feature may need location in appropriate situations, yet "protection" does not automatically permit collecting detailed GPS history at all times. **Basis, purpose, proportionality, and actual impact** must still be examined.

## 10. When Adding Partners, Analytics Tools, or Moving Processing Locations

### 10.1. Sharing Is Not a Neutral Technical Step

Carriers, email providers, crash-reporting tools, analytics vendors, or AI platforms may receive differing fields. Whenever a new recipient appears, review:

| Question | Why It Relates to Lawful Basis? |
| --- | --- |
| For what purpose does the recipient process? | May be an approved purpose or the recipient's own purpose |
| What are the parties' roles? | Duties for setting purposes, instructions, and legal obligations may differ |
| Which fields genuinely need transfer? | Over-sharing cannot be justified merely because a partner can ingest it |
| Does the recipient reuse, combine, or re-share? | New processing activities and conditions may arise |
| Where is data located and who accesses remotely? | Dedicated transfer or remote access rules may trigger |
| Are rights and end-of-purpose deletion supported? | Processing conditions and lifecycle must be enforceable in practice |

**NDAs or transport encryption are not automatic legal bases for every data transfer.** They are governance/protection measures working alongside purpose and basis review.

### 10.2. Data Flowing Through SDKs Even Before Users Submit Forms

An SDK can process IP, session IDs, behavioral events, or technical telemetry as soon as an app opens. When enabling an SDK or altering config, inventory **actual data flows**, purposes, recipients, and appropriate processing conditions.

Never assume what an SDK collects. Inspect versions, configs, device permissions, logs, metadata, and actual outbound payloads.

### 10.3. Cross-Border Transfers May Trigger Separate Obligations

Even when the basis for a processing purpose remains valid, **transferring data to a new region or recipient** may require independently assessing transfer conditions, contracts, and safeguards under applicable law. Never merge "has a lawful basis" with "all data transfers are permitted."

## 11. When Generating Scores, Inferred Profiles, or Decisions from Data

### 11.1. Derived Data Is Part of Processing Activities

A system may hold source data like learning history, login times, and quiz scores. It then generates:

- A "dropout risk" score.
- A "low attention" label.
- Support need predictions.
- Priority service lists.
- Embedding vectors from conversation contents.

These outputs can remain **personal data** if linked or linkable to an individual. Creating and using them requires appropriate purpose and processing conditions—never argue "the system computed it internally so nothing new was collected."

### 11.2. When to Escalate Assessment Level?

Review specifically before:

1. Combining multiple sources that increase identifiability or expose private traits.
2. Generating sensitive labels or predictive scores liable to be treated as hard facts.
3. Using scores to allocate benefits, restrict opportunities, or make decisions with significant effects.
4. Training or deploying models on personal data beyond original purposes.
5. Passing data to model providers that may log, retrain, or use data for their own purposes.
6. Expanding processing to children or groups facing disproportionate impact.

### 11.3. Do Not Mechanically Reuse the Source Data's Basis

For example, learning events are stored to display progress. Building predictive aptitude profiles to classify students is an activity with a **different purpose and consequence**; inspect separate processing conditions, necessity, reliability, and learner rights.

For models, also examine memorization/tracing potential, input reconstruction, impact when source data is edited/deleted, and limits on output usage.

## 12. When Retention Periods, Copies, or Obligations Change

### 12.1. End of Purpose Does Not Mean Indefinite Retention

Completing a purpose can alter conditions for continued data use. Examples:

- Order delivered.
- Course ended.
- Account closed.
- Support ticket resolved.
- Recruitment or trial ended.

The organization must determine **which purposes remain valid, which retention duties apply, and which fields truly require keeping**. Retaining one record type under an obligation does not justify reusing all related data for arbitrary purposes.

### 12.2. Copies and Recovery Archives

Data can exist in primary DBs, read replicas, backups, logs, caches, search indexes, analytics warehouses, and recipients. Changing retention policies must assess impact across **dependent locations**.

Backups serve a separate recovery purpose with appropriate durations and controls. However, a backup must never become a mining source for personal data for new purposes simply because data still sits there.

### 12.3. Reassess When Extending Retention

If a team wants to keep interaction history for extra years to "train AI later," they must define the new purpose, processing conditions, needed data, impact, and less intrusive options. **Still having the data is not a sufficient reason to keep holding it.**

## 13. When Consent Changes or No Longer Meets Conditions

### 13.1. Distinguish Consent from Checking a Checkbox

If law requires consent for a specific activity, governance must examine:

- Does the consenting person hold authority/eligibility under applicable rules?
- Was provided info clear on purpose, data types, and processing scope?
- Was the choice meaningful and voluntary given the relationship context?
- Does processing stay within the consented scope?
- Can consent status be recorded, verified, and managed per purpose as needed?
- Is there a mechanism to withdraw or change choices under applicable conditions?

Do not treat one account-wide `consent = true` flag as sufficient for multiple distinct purposes.

### 13.2. When an Individual Withdraws Consent

If an activity **relies on consent** and the user validly withdraws it, the organization must assess continued collection, use, sharing, or retention for **that purpose** per applicable rules. Withdrawal does not necessarily render prior processing unlawful, nor automatically delete data the organization still has a valid duty to keep.

Identify linked systems and recipients, update states, stop flows that must stop, and handle copies within required scope.

### 13.3. Never Switch Bases Opportunistically to Bypass User Choice

An anti-pattern is announcing processing based on consent, then upon refusal or withdrawal **immediately relabeling to another basis** just to keep doing the same behavior without independent evaluation. Lawful basis must be identified and explained accurately upfront under factual legal conditions; never assume arbitrary switching is permitted to evade obligations.

When genuine legal grounds lead to changing an activity/basis, route to accountable reviewers, document conclusions, and update transparency, engineering, and individual rights under applicable rules.

## 14. Evaluating Frequently Misunderstood Bases

### 14.1. "Necessary for Contract" Does Not Mean "Written in Terms"

In some legal regimes, contract-related basis requires processing to be **genuinely necessary** to perform the contract or statutorily prescribed steps. Adding a clause stating "may collect all data to improve services" does not make arbitrary analytics or ads necessary for the contract.

**Question:** Removing the proposed processing, would the specific contractual duty truly become impossible to perform? Is a lower-data option available?

### 14.2. "Legal Obligation" Requires Naming the Specific Obligation

A department claiming "we keep this because the law requires it" must identify the **actual rule or obligation, required data types, obligated subjects, and related timeframe/conditions**.

Internal policies or operational preferences do not become legal obligations. And if an obligation only needs keeping a set of fields, do not use it to justify keeping unrelated user behavior.

### 14.3. "Legitimate Interests" Does Not Mean "Any Business Interest"

In legal systems having a **legitimate interests** basis, one typically must prove a concrete interest, verify necessity, and evaluate balancing against individual rights/interests under that regime's conditions.

A reference method:

1. **Identify interest:** Who holds the interest and what is it specifically?
2. **Necessity check:** Is there a less intrusive option still achieving the goal?
3. **Impact balancing:** Would users reasonably expect this? What are the data type, risks, and mitigations?
4. **Document and monitor:** Are relevant rights, objection mechanisms, and change-review triggers in place?

This is a **reasoning model**, not a default way to invoke legitimate interests in every country. Specific actors and activities face limits; do not abuse it to replace mandatory bases.

### 14.4. Vital Interests and Emergencies

A genuinely critical situation may have suitable processing mechanisms under applicable rules. However, never expand "safety protection" into unbounded surveillance or routine profile sharing.

Assess **urgency, necessity, minimal data, recipients, duration, and human consequences**. Once the situation ends, purpose and retention conditions may change.

## 15. Data Subject Rights Can Trigger Reassessment

### 15.1. Rights and Lawful Basis Are Connected Yet Distinct

Depending on the legal system, individuals may have rights to be informed, access, rectification, erasure, restriction/objection, withdrawal of consent, or other related rights.

**Specific rights can depend on the activity and invoked basis.** Consequently, if an organization does not know which data is processed for which purpose and under which conditions, accurately answering requests is very hard.

### 15.2. Deletion Request Example

A person requests account deletion. The system holds:

- Login profile supporting account usage.
- Transaction history requiring retention-obligation review.
- Security logs with a separate retention schedule.
- Preference profile used for an auxiliary purpose.
- Data already sent to several partners.

Handling should not be "delete all or keep all." Determine **remaining valid purposes/bases per dataset**, applicable rights and exceptions, involved recipients, and how outcomes are communicated.

### 15.3. Proportionate Identity Verification

When individuals request access or deletion, protect data from disclosure to impersonators. Yet forcing everyone to send full ID photos over insecure channels creates new collection risks. Assess proportionate verification and alternative methods where suitable.

## 16. Practical Example: Ordering App

### 16.1. Context

An ordering platform processes recipient name, address, phone number, payment status, and order history. Development proposes five activities:

1. Send needed recipient details to the delivery carrier.
2. Retain partial transaction info due to applicable obligations.
3. Send SMS ads to all phone numbers used for deliveries.
4. Generate predicted income scores from shopping history.
5. Export full buyer profiles to a new analytics partner.

### 16.2. Screening Matrix

| Activity | Purpose | Why Assess Lawful Basis? | Illustrative Handling Direction |
| --- | --- | --- | --- |
| Send data to carrier | Fulfill active order | Introduces recipient yet ties directly to delivery; requires right role, fields, and conditions | Identify appropriate basis; send only delivery-needed info, bound duration |
| Retain needed transaction files | Meet specific retention duty | Post-delivery, some retention conditions may differ from initial operational purpose | Verify actual obligation, fields, retention; lock out-of-purpose use |
| SMS ads to delivery numbers | Marketing | Purpose differs from providing delivery service | Never enable based on delivery conclusion; assess conditions/consent/choices |
| "Predicted income" score | Profiling / inference | New output may be sensitive, inaccurate, and impactful | Check purpose/conditions and need; check PIA; consider dropping processing |
| Export profiles to partner | Analytics / sharing | Recipients, locations, reuse, and processing scope change | Screen purpose, roles, minimal fields, sharing/transfer conditions |

### 16.3. Conclusion

One cannot assign the same basis to the entire `orders` table and permit all five activities equally. Each purpose/operation carries different conditions and limits. Some directly serve the transaction, some trigger retention duties, and others are further processing requiring separate evaluation that may prove inappropriate.

## 17. Practical Example: Online Learning Platform for Children

### 17.1. Context

The platform currently uses email/ID for account management, assignment scores to display progress, and parent contact channels for valid notices. Product wants to:

- Open the platform to younger age groups than currently served.
- Capture camera video to analyze student emotions.
- Use learning outcomes to predict dropout risk.
- Send predictive scores to ad partners "to personalize content."
- Keep behavioral history for years to train future AI.

### 17.2. When Must Assessment Happen?

| Change | Trigger Point | What Must Be Reviewed |
| --- | --- | --- |
| Open to new age group | **New data subjects** | Children's rights, representation, age-appropriate transparency, applicable basis/conditions |
| Capture camera | **New data type / collection scope** | Necessity, sensitive/biometric data if relevant, non-camera alternatives |
| "Dropout risk" score | **New inference and impact** | Reliability, purpose, rights, labeling risk, and PIA |
| Share scores with ads | **New purpose and recipient** | Processing/sharing conditions, actual need, personal profiling risk |
| Keep long-term for undefined AI training | **Vague future purpose & extended retention** | Do not stockpile; define concrete task, minimal sources, retention limits |

In particular, emotion analysis or prediction can be unreliable and significantly affect learners. Claiming "improving educational experience" does not replace determining **what the model does, which data is needed, what rights the child holds, and how outputs are used**.

### 17.3. Alternative Design

The platform can test aggregate lesson completion counts, voluntary learner feedback, or student-/teacher-initiated support workflows instead of defaulting to video capture, continuous monitoring, and psychological scoring.

With a clear purpose, conduct basis review, notice, representative rights (if applicable), data minimization, sharing, security, retention/deletion, and impact assessment **before releasing the feature**.

## 18. Practical Example: Healthcare Service and Health Information

A medical booking service only needs contact details and appointment time. Business wants to collect full medical histories at account signup "just in case" the user books specialist care later.

**Issues to determine:**

- Does the booking purpose truly need full medical history?
- Can health info be requested when the user selects the relevant medical service?
- Do applicable rules impose dedicated conditions on health data and healthcare facility roles?
- Is data sent to ad parties, SDKs, or analytics stores outside care scope?
- Are transparency, rights, retention, and cancellation handling defined?

**Guidance:** Do not infer a right to collect full health files from the necessity of contact details. Evaluate each purpose against actual functions, applicable conditions, and lower-data options. Where legitimate care requires specialized info, determine who gets access, dedicated basis/conditions, collection timing, and retention scope.

## 19. How to Document a Lawful Basis Assessment

### 19.1. Processing Activity Inventory

An accountability record should not just have a "consented: Yes/No" column. It must allow tracing back:

| Record Field | Contents to Record | Illustrative Example |
| --- | --- | --- |
| Activity ID | Governance ID | `PROC-REMINDER-01` |
| Owner | Business need decision-maker | Notifications feature team |
| Purpose | Concrete outcome | Send schedule reminders via selected channel |
| Data and source | Fields and origin | Email address provided by user |
| Data subjects | Affected individuals | Users opting into reminders |
| Operations | Collect, store, access, send, delete | Send notice on schedule event |
| Applicable basis & conditions | Assessment outcome, rule source / approval opinion | Link to legal assessment record |
| Additional conditions | Age, data type, sharing/transfers | Record only if actually applicable |
| Notice and choices | Notice link/version, control mechanism | Info shown at feature enablement |
| Recipients | Internal teams, vendors | Notification delivery provider |
| Necessity | Minimum fields and alternatives | Date of birth unnecessary |
| Retention / deletion | Expiry criteria and linked copies | Per approved policy |
| Individual rights | Access, change, delete, or choice mechanism | Notification channel settings |
| Impact / controls | Risks and appropriate safeguards | Access control, minimal logs |
| Re-review triggers | Triggers upon changes | Changing purpose or vendor |
| Reviewer / date | Accountability and check cadence | Link to assessment record |

Such an inventory can store **metadata without containing real personal data values**. The record itself still requires access controls because it documents systems and operations.

### 19.2. Example YAML Structure for Description, Not Auto-Concluding Lawfulness

```yaml
processing_id: PROC-REMINDER-01
purpose: send_course_schedule_reminder
data_categories:
  - email_address
source: user_provided
processing_actions:
  - store_contact
  - send_reminder
recipients:
  - notification_provider
legal_assessment:
  status: review_completed
  reference: approved_processing_assessment
privacy_controls:
  - collect_at_feature_activation
  - no_unrelated_profile_fields
  - restricted_access
retention_rule: approved_reminder_contact_policy
review_triggers:
  - new_purpose
  - new_data_category
  - new_recipient
  - law_or_policy_change
owner: learning_product_team
```

The `legal_assessment.status` field is a **governance status**, not a lawful basis. The `approved_processing_assessment` reference must point to a real record approved by an accountable party; never mark `review_completed` without an actual review.

### 19.3. When One Activity Has Multiple Purposes

A single email address may participate in three activities: login, learning notifications, and marketing. Describe **three distinct purposes and conditions** rather than attaching one single `basis` to the `users.email` column.

Purposes may have differing retention periods, recipients, and rights/choices. Withdrawing marketing choice does not necessarily disable the login channel, yet must halt processing within the rights scope and applicable conditions of the affected purpose.

## 20. Embedding Assessment into Technical Design

### 20.1. Binding Purpose to Processing Flows

A governance mechanism can define:

- Catalog of reviewed processing purposes.
- Allowed field set per purpose.
- Roles and systems permitted to perform operations.
- Approved recipients and sharing conditions.
- Retention durations / expiry criteria.
- Individual choice states when required.
- Change events forcing record re-review.

Systems should not simply check a global `processing_allowed = true` flag for the whole profile.

### 20.2. Server-Side Control Example

The JavaScript snippet below illustrates a **technical gate** blocking calls for an unapproved purpose. It **does not determine a legal basis** and does not replace accountable human review:

```javascript
// Illustrates policy enforcement; not a legal ruleset.
const processingPolicy = {
  "COURSE_REMINDER": {
    approved: true,
    allowedFields: ["email", "course_id"],
    allowedActions: ["send_course_reminder"],
  },
  "TARGETED_ADS": {
    approved: false,
    allowedFields: [],
    allowedActions: [],
  },
};

function mayProcess({ trustedPurposeId, action, fields }) {
  const policy = processingPolicy[trustedPurposeId];

  if (!policy || !policy.approved) return false;
  if (!policy.allowedActions.includes(action)) return false;

  return fields.every((field) => policy.allowedFields.includes(field));
}

mayProcess({
  trustedPurposeId: "TARGETED_ADS",
  action: "export_students",
  fields: ["email"],
}); // false
```

**Example limitations:** Real deployments must additionally check identity, role-/record-based permissions, processing conditions and individual choices where applicable, data sources, recipients, current rights/rules, and approval status. Clients must never pick `trustedPurposeId` arbitrarily to bypass policy. `approved: true` only reflects a reviewed and recorded conclusion—**the boolean itself does not prove lawfulness**.

### 20.3. Triggers for Reassessment

A change-approval system can auto-flag when:

- Adding a personal data column/source to a schema or pipeline.
- Enabling an SDK, connecting a partner, creating an export API, or syncing to a new store.
- Creating predictive scores, models, segments, or inferred processing.
- Changing retention limits or adding copies.
- Changing purpose, feature, or user audience.

Automated detection is only an **alert step**, not a substitute for human review of impact and law.

## 21. Combining with Privacy by Design and Minimization

**Privacy by Design** requires asking "under what conditions is processing allowed?" **right when selecting architecture and data flows**, not after the system has finished collecting.

| Design Decision | Lawful-Basis Question | Practical Measure |
| --- | --- | --- |
| Adding a field to a form | Which purpose and conditions need this field? | Collect only needed fields; ask just in time |
| Adding an SDK or log | Does the new collection flow have valid purpose/conditions? | Inspect configs and payloads; minimize data |
| Moving data to analytics store | Does statistical purpose need individual records? | Aggregate near source when sufficient; drop IDs |
| Adding AI prediction | Do inference purpose and impact differ from original? | Assess purpose, reliability, necessity, and PIA where suitable |
| Sharing with partners | Will recipient process for own purposes? | Bound fields, reuse conditions, and retention/deletion |
| Retaining data longer | Are retention purpose and obligation still valid? | Review periods; delete or restrict processing |
| Exercising individual rights | Which rights apply per purpose/condition? | Trace purposes; process across true flows and copies |

If **collecting data is unnecessary** to achieve the purpose, it is better not to create a processing activity you later must justify, store, and protect.

## 22. Does a PIA/DPIA Replace Lawful Basis Assessment?

**No.** Both assessments serve complementary purposes:

- **Lawful basis assessment:** Is there an appropriate legal condition for the activity, and are its conditions satisfied?
- **Privacy Impact Assessment (PIA/DPIA):** How might the activity affect individuals, what is the risk level, and what mitigations apply?

An activity expected to have an appropriate lawful basis can still carry high risk requiring heightened controls. Conversely, a low-risk PIA **does not create a legal basis** if the activity fails to satisfy processing conditions.

### 22.1. Scenarios to Screen for Deeper Assessment

- Large-scale behavioral or location tracking.
- Combining data sources increasing identifiability or private inference.
- Processing health data, biometrics for identification, or specially protected categories.
- Individual profiling, sensitive predictions, or decisions with significant impact.
- Processing data of children, disproportionately affected people, or individuals unable to refuse easily.
- Transferring data to new partners/regions, broadening access, or extending retention.
- Technical changes causing unexpected reuse or disclosure.

The obligation to perform a **PIA, DPIA, or equivalent record** depends on applicable rules and context. Avoid imposing a single universal threshold across all processing types.

### 22.2. What Questions Should an Impact Assessment Ask?

1. Do individuals know about and understand the activity?
2. Are data types, granularity, and frequency proportionate to the purpose?
3. Is there unexpected inference, discrimination, or surveillance potential?
4. What are the exposure/misuse risks for each user group?
5. Are lower-data or zero-collection alternatives available?
6. Who can view it and who is accountable if errors occur?
7. How is data retained, shared, and deleted, including derived data/copies?
8. Can users exercise rights safely, accessibly, and meaningfully?

## 23. Roles and Responsibilities During Assessment

| Role | Typical Responsibility |
| --- | --- |
| **Product / Business Owner** | State purpose, business need, and planned changes; justify processing value |
| **Privacy / Legal / Compliance** | Check legal conditions, extra requirements, rights, notices, and appropriate approval decisions |
| **Engineers / Architects** | Describe real data flows, APIs, SDKs, copies, permissions, destinations, updates/deletions |
| **Security** | Assess unauthorized access risks, privilege abuse, encryption, monitoring, and incident response |
| **Data / Analytics / ML** | Describe inputs, computations, sources, necessity, inferences, risks, and derived-data retention |
| **Operations / Support** | Intake individual requests, verify proportionately, coordinate handling per purpose |
| **Partners / Vendors** | Enforce purpose limits, protect data, coordinate requests/incidents per applicable duties |

**Do not ask engineers to pick a lawful basis purely from table names**, and do not ask legal teams to issue conclusions without technical descriptions of actual data and recipients.

## 24. Checklist: When Is Lawful Basis Assessment Needed?

- [ ] **Before initial collection or processing:** determined purpose, source, data, affected persons, and applicable legal conditions.
- [ ] **Before using data for another purpose:** checked compatibility, basis, and relevant rights/choices.
- [ ] **When adding fields, sources, granularity, or frequency:** proved necessity and assessed extra conditions.
- [ ] **When particularly sensitive or sensitive derived data exists:** classified and reviewed appropriate legal rules.
- [ ] **When children or new user groups are involved:** checked age, representative authority, comprehension, and specific rules.
- [ ] **When adding AI, classification, inference, or automated decisions:** assessed purpose, bias risk, and impact.
- [ ] **When adding SDKs, partners, subprocessors, or export flows:** verified each party's purpose and actual transferred data.
- [ ] **When changing storage/transfer locations:** checked independent transfer duties and conditions if applicable.
- [ ] **When extending retention or adding copies:** confirmed retention basis, purpose, security, and deletion/restore procedures.
- [ ] **When an individual withdraws consent or exercises rights:** identified flows to halt, continue, or adjust per applicable conditions.
- [ ] **When contracts, service relationships, or obligations end:** reviewed remaining valid purposes and bases.
- [ ] **When laws, products, or target audiences change:** scheduled reassessment and updated policies.
- [ ] **When unexpected data collection is found:** inventoried SDKs/logs and halted or adjusted improper activities.
- [ ] Documented evidence, reviewer/approver, scope, timing, and triggers for next review.
- [ ] Concurrently verified **necessity, transparency, security, sharing, retention, and data subject rights**.

## 25. Common Misconceptions

**"Lawful basis assessment is only needed when asking for consent."** Incorrect. Proposed processing must be assessed under the legal regime's conditions whether the appropriate basis is consent or another mechanism.

**"We only need to determine one basis for the whole database."** Incorrect. The same database table can serve multiple purposes and operations with different conditions.

**"Once data is lawfully collected, it can be used for any future purpose."** Incorrect. Further processing and new purposes must be evaluated under applicable conditions.

**"Once a user signs a contract, all data analytics are necessary for the contract."** Incorrect. Must prove actual need of the activity for the specific contractual duty.

**"Having a security policy means having a lawful basis."** Incorrect. Security is a protective measure, not a legal condition authorizing a purpose.

**"One general checkbox covers every activity."** Cannot be assumed. If relying on consent, scope, information, voluntariness, and choice management must fit requirements.

**"Machine-inferred data needs no lawful basis."** Incorrect. Creating or using predictive scores tied to individuals can still constitute personal data processing.

**"Changing partners is just swapping an API, no review needed."** Not necessarily. Recipient, location, secondary usage, and transfers can trigger new obligations.

**"Purpose ended yet backups remain, so reuse data in backups."** Incorrect. Recovery retention has its own purpose and bounds; backups cannot be turned into arbitrary analytics/marketing sources.

**"If a user withdraws consent, switch to another basis simply by flipping a flag."** Cannot be assumed. Examine actual conditions and law; avoid relabeling to evade individual rights/choices.

**"Low-risk PIA means no lawful basis needed."** Incorrect. Risk assessment and lawful conditions are two distinct questions.

**"GDPR has six bases so use those exact six everywhere."** Incorrect. Identify the legal system, subjects, and obligations that actually apply.

## 26. Self-Check Questions

1. Why should lawful basis not be stored as a single flag across the entire `users` table?
2. An email-signup service wants to start sending ads for partners. Which changes trigger reassessment?
3. An app adds no new forms yet turns on an SDK logging detailed events. Why is review still needed?
4. Distinguish "purpose," "lawful basis," and "necessity" in a delivery scenario.
5. If a company writes in its terms that all data is "necessary for the contract," does that establish valid processing conditions?
6. Why might adding health or biometric data to an existing feature require supplemental assessment?
7. When a learner withdraws consent for an auxiliary purpose under applicable conditions, which places must the system check?
8. Why might transferring data to a vendor in a new region need separate assessment even if the initial processing purpose hasn't changed?
9. A model generates a "dropout risk" label from lesson data. Beyond lawful basis, which privacy issues need review?
10. Why does "completed a PIA" not mean "has a legal basis"?
11. Name five events that can trigger a lawful basis review across a feature's lifecycle.
12. If an organization has not yet established an appropriate basis or condition for a new pipeline, what should the engineering/coordination response be?

**Suggested answers:**

1. One table serves multiple purposes and recipients; processing conditions, rights, and retention may differ.
2. New purpose, new recipient, data reused, user expectations, and sharing/choice-management conditions.
3. SDKs can collect and transmit personal data outside form flows, creating new processing activities.
4. Purpose is delivering the order; basis is the suitable legal condition; necessity is collecting/sending only fields strictly needed for delivery.
5. Not yet; must evaluate factual necessity, data types, legal conditions, and related obligations.
6. Data category and impact level change, potentially triggering extra processing conditions.
7. Collection flows, databases, analytics, vendors, copies, and derived data tied to that purpose.
8. Transfer conditions, recipient roles, processing locations, and safeguards may differ.
9. Accuracy, bias, impact, transparency, rights, and lower-data alternatives.
10. A PIA assesses impact and mitigations; it does not supply legal authorization to process.
11. New purpose, new data type, new partner, extended retention, new user group, new law, AI inference, rights choices.
12. Do not process real data in unassessed flows; narrow or pause the proposal and escalate to accountable reviewers.

## 27. Key Takeaways

- **Assess lawful basis before starting** collection, use, inference, sharing, or retention of personal data for a defined purpose.
- **Reassess when conditions change**, especially for new purposes, sensitive data, children, predictive models, partners, transfers, extended retention, and changes in individual rights/choices.
- **Lawful basis does not equal consent**, nor does it replace purpose limitation, minimization, transparency, security, bounded retention, or fulfilling data subject rights.
- **Each purpose and operation needs sufficiently clear records**: data, sources, affected individuals, legal conditions, recipients, retention, safeguards, approvers, and review triggers.
- **Bases stated in one legal framework do not automatically apply everywhere.** Always verify effective law and actual context; when unclear, escalate for review before guessing.
- For any new processing proposal, the decisive question is: **"Why are we permitted to process this data, for what purpose, within what boundaries, and what could cause that conclusion to require re-examination?"**
