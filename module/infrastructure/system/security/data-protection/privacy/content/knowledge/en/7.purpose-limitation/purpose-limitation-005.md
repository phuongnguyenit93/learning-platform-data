# Compatibility between purpose and processing operations

## 1. Learning objectives

After this lesson, you can:

1. Distinguish **personal data processing purposes** from **processing operations** and understand why a purpose must be examined across the entire data lifecycle.
2. Evaluate whether an operation—collecting, accessing, analyzing, inferring, combining, sharing, retaining, or deleting data—is **compatible with the specified purpose**.
3. Identify cases of further use for related purposes, potentially compatible new purposes, and distinct purposes requiring re-evaluation.
4. Design **Privacy by Design** mechanisms to limit purpose across product policies, data warehouses, APIs, authorization, partner contracts, and retention limits.
5. Document decisions and identify cases requiring re-examination of legal basis, transparency, data subject rights, and privacy impact assessments.

> **Key message:** Having technical access to data **does not mean** every way of using that data is appropriate. Every operation must be tied to a specific purpose, have a necessity rationale, have boundaries, and satisfy corresponding legal, privacy, and security conditions. When a purpose changes, evaluate it prior to deployment; merely renaming a feature or updating notice text is not enough.

## 2. Processing purpose and processing operation are two distinct concepts

### 2.1. Purpose answers the question "what for?"

A **processing purpose** describes the specific business outcome or defined need that leads an organization to process personal data. For example:

- Verify accounts so users can log in.
- Process and deliver orders upon request.
- Display learning progress to learners.
- Send study schedule notifications that users subscribed to.
- Detect unauthorized access behavior to protect accounts.
- Tally course completion rates to improve content, using an appropriate scope of data.

A good purpose must be **clear enough for processors to know what data is needed, for users to understand what will happen, and for auditors to verify against reality**.

For example, "provide services" can be a useful high-level summary, yet it does not separately explain why voice recording, continuous location tracking, or user profiling for advertising is needed. Processing with different impacts must be articulated more specifically.

### 2.2. Processing operation answers the question "what was done to the data?"

A **processing operation** is an action performed on personal data, manually or automatically. Common categories include:

| Operation group | Technical/business example |
| --- | --- |
| Collection, receipt | Form submission, receiving data from SDKs or partners |
| Recording, organizing | Writing to account tables, indexing, and classifying |
| Storage, backup | Saving to database, creating snapshots, sending to backups |
| Access, lookup | Staff opening records, API queries by identifier |
| Update, rectification | Editing addresses, reconciling status, normalizing records |
| Use, computation | Generating invoices, calculating progress, filtering events |
| Combination, inference | Joining data from multiple sources, computing prediction scores |
| Disclosure, sharing, transfer | Sending API calls to shipping carriers, sending files to partners |
| Restriction, deletion, destruction | Revoking permissions, deleting records, disabling copies |

**An operation does not determine its own purpose.** The same "read phone number" operation may serve delivery contact, account authentication, or building marketing lists. Each case has different purposes, accessors, and processing conditions.

### 2.3. The purpose–operation–data relationship

One purpose usually requires multiple operations; one technical operation may serve multiple purposes. Therefore, manage along the relationship:

**Specific purpose → necessary data → permitted operations → executing roles → destinations → duration → control mechanisms.**

For example, for the purpose **"delivering active orders"**:

| Component | Illustrative scope |
| --- | --- |
| Data | Recipient name, contact number, delivery address, order ID |
| Necessary operations | Collect at order placement, display to fulfillment staff, send to carrier, update status |
| Roles | Order handlers and carrier assigned to that exact order |
| Boundaries | Do not transfer multi-year purchase history to the shipping carrier |
| Retention | Per order completion window, issue resolution, and applicable obligations |
| Termination | Restrict use, expire, delete, or retain under control when valid basis remains |

This example does not dictate retention periods or legal bases for every business. They must be specified concretely based on context, applicable rules, and real operations.

## 3. The purpose limitation principle

Purpose limitation requires **specifying explicit purposes when collecting or starting processing, and not arbitrarily using data outside appropriate bounds**. This principle is closely tied to **data minimization, transparency, storage limitation, and accountability**.

### 3.1. Four questions to answer before an operation

1. **What is the purpose?** Is it specified and recorded concretely enough?
2. **Does this operation serve that purpose?** Without performing it, can the purpose still be achieved?
3. **Has the scope been narrowed?** Are the exact data fields, precision, people, frequency, duration, and recipients proposed truly necessary?
4. **Are other requirements satisfied?** Have legal basis, notice, data subject rights, security, sharing, and related obligations been examined?

For instance, storing a delivery address until order completion may directly serve delivery. Storing a recipient's GPS coordinate history for 24 months to predict shopping preferences is a different processing operation in purpose, necessity, and impact, even though both relate to the same user.

### 3.2. "Compatible" and "necessary" are not synonymous

An operation that **seems related** to a purpose can still collect excessively.

For example, to send schedule-change notices, the system may need a contact address or notification channel chosen by the learner. One does not need to retain ID document photos, precise GPS location, browsing history, or all private messages for notification purposes.

Compatibility helps assess the relationship between purposes; **necessity and proportionality** help constrain each operation. The two assessments complement rather than replace each other.

### 3.3. "Having access permission" does not mean "having permission to use for any purpose"

Support staff may be granted permission to view phone numbers to verify orders and resolve complaints. That permission does not automatically permit exporting buyer lists to build personal ad audiences. Similarly, an analytics system may read a table due to technical configuration, yet must still abide by specified processing boundaries.

Consequently, **purpose- and role-based authorization** must supplement standard read/write permissions.

## 4. What is a compatible further-processing purpose?

When data has already been collected for an original purpose, an organization may want **further processing** due to new needs. Compatibility means examining the **link between the original purpose and the subsequent purpose**, placed within the context of collection, individual expectations, data categories, and potential consequences.

This is not matching feature names: "analytics," "product improvement," or "personalization" are labels too broad to automatically conclude compatibility.

### 4.1. Core assessment factors

| Factor | Check question | Signals warranting caution |
| --- | --- | --- |
| **Link between two purposes** | Does the new purpose directly support or reasonably extend the original purpose? | Using transaction data for entirely unrelated advertising |
| **Collection context** | In what relationship was data provided? Did users truly have a choice? | Schools, employees, patients, or essential services hard to refuse |
| **Reasonable expectations** | Could the individual predict this further use from info and circumstances at collection? | Unexpected external sharing or building sensitive profiles |
| **Nature of data** | Are there health, location, children, biometric, private communications, or inferred data? | Particularly private data or easily harmful when combined |
| **Consequences for individuals** | Does it affect rights, opportunities, finances, safety, reputation, or autonomy? | Misclassification, surveillance, discrimination, or disclosure |
| **Safeguards** | Are fields minimized, aggregated, de-identified, access-restricted, and time-limited? | Using full identifiable records when aggregate figures suffice |
| **Scope and recipients** | Does it move to a new department/partner, new region, or different recipient purpose? | Losing purpose control or permitting broad reuse |
| **Duration** | Does data need to be kept longer than for the original purpose? | Extending indefinitely merely because value might be extracted later |

These factors must be **considered together**, not mechanically scored by adding points. A change deemed "very close" to the original purpose can still cause major impact if using sensitive data or affecting children.

### 4.2. Three classification levels for discussion

| Assessment tier | Indicators | Handling direction |
| --- | --- | --- |
| **Directly within the specified purpose** | Operation is a necessary or anticipated step in the process | Apply established basis, data limits, access rights, security, and retention; check specific operation |
| **Potentially compatible further use** | Related supporting purpose, within reasonable expectations, impacts suitably mitigated | Document compatibility assessment, processing conditions, supplemental notices/controls when needed |
| **Distinct purpose or unable to prove compatibility** | Distant purpose, very sensitive data, unexpected, major impact, or wide sharing | Halt deployment until assessing new purpose, legal basis/conditions, transparency, rights, and suitable measures; some cases must not deploy |

This is an **internal decision-making framework**, not three tiers of legal conclusions holding equal weight across every jurisdiction. Applicable regulations may require distinct conditions for further processing, research, public-interest archiving, or statistics.

### 4.3. Do not treat a single indicator as a "license"

- **User consented to purpose A** does not automatically mean every purpose B is permitted.
- **Publicly available data** does not mean an organization can exploit it unboundedly or profile arbitrarily.
- **New purpose benefits the business** does not self-prove necessity or compatibility.
- **Using pseudonymous IDs** still requires evaluating person-linkability and purpose.
- **Encryption and authorization applied** do not fix an inappropriate purpose itself.
- **Updated notices** do not automatically make processing lacking a basis or violating principles lawful.
- **Having a legal basis for the new purpose** does not automatically eliminate purpose limitation, minimization, transparency, and other safeguard obligations.

## 5. Compatibility assessment workflow before further processing

### 5.1. Reference decision flowchart

```mermaid
flowchart TD
    A["Proposed operation or further-use purpose"] --> B["Record original purpose, source, and processing conditions"]
    B --> C{"Operation within specified purpose?"}
    C -- "Yes" --> D["Verify necessity, scope, permissions, retention, and security"]
    C -- "No / unclear" --> E["Assess link, context, data, impact, and safeguards"]
    E --> F{"Can compatibility be demonstrated?"}
    F -- "Conditionally" --> G["Document conclusion and conditions; review basis, transparency, rights"]
    F -- "No / uncertain" --> H["Review new purpose and legal basis; assess impact"]
    H --> I{"Meets all applicable requirements?"}
    I -- "No" --> J["Do not deploy operation"]
    I -- "Yes" --> K["Approve per workflow and controls"]
    D --> L["Deploy with controls and monitoring"]
    G --> L
    K --> L
```

The diagram routes decisions. **Do not deduce** that a purpose assessed as incompatible can always be "fixed" merely by requesting new consent; permitted processing scope must rest on legal conditions and individual rights in the concrete case.

### 5.2. Eight practical steps

1. **Describe the proposal:** State source data, operation, new purpose, outputs, recipients, scale, and timing.
2. **Reconstruct original context:** When was data collected, from whom, under what notice and legal basis, and in what relationship?
3. **Distinguish purpose and means:** A new technology may merely alter how an old purpose is fulfilled, or it may create an entirely new purpose.
4. **Assess relatedness and expectations:** Is further use tightly tied to the first purpose and predictable by users?
5. **Assess impact:** Does it increase surveillance, linkage, inference, sharing, adverse decisions, or risks to vulnerable groups?
6. **Test lower-data options:** Can we avoid individual-level records, use only aggregates, lower frequency, strip identifiers, or shorten duration?
7. **Determine deployment conditions:** Legal basis, notices, choice management, subject rights, recipient contracts, security, retention, and impact assessment when needed.
8. **Record and monitor:** Approver, rationale, scope, validity duration, permitted data, control points, and review dates.

Do not conclude based on comparing purpose names alone. Records must demonstrate concrete reasons and conditions clear enough for product teams and independent reviewers to understand.

## 6. Assessing processing operations across lifecycle stages

### 6.1. Collection and recording

**Question:** Which purpose requires this data field, this granularity, and storage at this moment?

Example: An ordering app needs a delivery address, yet does not by default need continuous GPS location when the user closes the app. If only recipient name and address are needed, additionally collecting ID card photos "to verify later" is a significant change requiring separate explanation.

**Controls:** Each form/API field maps to a purpose and mandatory condition; collect when needed; inspect technical data emitted through SDKs and logs.

### 6.2. Accessing, searching, and viewing records

**Question:** Does the accessing person or service need that data to perform a task within the specified purpose?

A support agent may view an order to resolve a complaint; a marketing employee is not automatically allowed to view private support history merely because both belong to the same organization.

**Controls:** Authorize by role, record scope, and purpose; restrict exports; enforce server-side permission checks; audit access appropriately.

### 6.3. Using, transforming, and analyzing

**Question:** What output does the calculation create, does it characterize a person, or does it lead to new decisions outside the specified purpose?

Counting total orders completed per day may be less intrusive than generating a "financial hardship risk" label per customer. Derived data can still relate to an identifiable person and must be governed.

**Controls:** Minimize individual-level data, limit events and features, document lineage/calculations, verify error rates and retention limits.

### 6.4. Combining with other data

**Question:** Does joining two sources create profiles or inferences users cannot reasonably anticipate?

Example: joining learning history with social media data to infer psychological state substantially changes surveillance capability, even if each source alone was collected for some purpose.

**Controls:** Approve join keys, restrict cross-lookup capabilities, control the purpose of combined datasets, and run impact assessments as risk rises.

### 6.5. Sharing and transferring to third parties

**Question:** Does the recipient need that exact set of fields to fulfill an appropriate purpose? Are they permitted to reuse it for their own purposes?

A shipping carrier may need recipient info for an active delivery. Sending multi-year shopping history, order values, or behavioral labels to the carrier is not automatically compatible with delivery.

**Controls:** Field restriction, recipient roles, reuse limits, duration, deletion/return duties, information security, and onward-transfer controls.

### 6.6. Storage, backup, and retention

**Question:** Which purposes still need the data, under what retention basis and duration? Are copies operational or for recovery?

For instance, backups for disaster recovery have a distinct purpose and require governance, yet having backups does not permit mining them for advertising. Security logs may be necessary, yet should not log personal information indefinitely beyond need.

**Controls:** Expiration schedules by data type and purpose, function-scoped access, copy rules, and measures preventing deleted data from reappearing on restore.

### 6.7. Deletion, anonymization, or restriction of processing

**Question:** When a purpose finishes, a valid rights request arrives, or processing conditions end, which data and systems need updating?

Keeping a copy in an analytics warehouse after source data expires may prolong processing beyond need without a separate appropriate purpose and basis.

**Controls:** Classify data by purpose, map sources to copies, propagate verified update/deletion events, apply lawful retention holds, and handle derived data.

## 7. Operation–purpose matrix

Suppose a system has three separately evaluated purposes:

- **P-ORDER:** Process and deliver orders.
- **P-SUPPORT:** Resolve support requests.
- **P-ANALYTICS:** Compile operational effectiveness metrics with necessary data levels.

The matrix below illustrates asking compatibility questions per operation, **not replacing checks of legal basis and statutory conditions**.

| Proposed operation | Cited purpose | Preliminary assessment | Appropriate action |
| --- | --- | --- | --- |
| Send name and address of active delivery to carrier | P-ORDER | Directly related to order delivery | Scope to order; control recipient and duration |
| Read customer order to resolve an open complaint | P-SUPPORT | Directly related to support request | Grant case-scoped permission, log action appropriately |
| Aggregate daily successful orders | P-ANALYTICS | May align with specified statistical purpose | Prefer unidentifiable stats; check small groups |
| Send entire phone number table to ad partner | P-ORDER | Different purpose from order delivery | Do not execute without separate assessment and valid processing conditions |
| Join purchase history with location to predict income | P-ANALYTICS | Far exceeds routine operational metrics; increases inference risk | Assess new purpose, necessity, impact; consider dropping processing |
| Keep support chats indefinitely as "might be useful" | P-SUPPORT | Hard to justify appropriate retention | Attach retention policy per purpose/obligation, expire |
| Use backups to recover after an incident | Defined recovery purpose | May be necessary for resilience | Restrict access and use; manage lifecycle and restores |
| Use backups to build a promotional mailing list | P-ORDER | Not automatically compatible with delivery or recovery | Block out-of-purpose use; review separately if newly proposed |

**Why record the "cited purpose"?** When a team says "we just ran a SELECT" or "we already had table read permissions," the governance question remains **SELECT to achieve what outcome and who will use that outcome**.

## 8. When changing technical means while keeping the same purpose

Not every technical change creates a new purpose. For instance, migrating from an old database to a new system to continue managing accounts may still serve the same purpose, yet still requires reviewing:

- Are new vendors, authorized users, or storage regions added?
- Does extra data arise via logs, monitoring tools, SDKs, or supporting services?
- Do retention limits and copies change?
- Does it shift from local computation at source to centralized profiling?
- Does the new technology use data to train the recipient's product or own purposes?
- Are data subject rights and transparency conditions still supported?

**Conclusion:** Keeping the old purpose name does not automatically eliminate risks of a new implementation. Purpose review must accompany operation scope, recipient, and impact review.

## 9. Compatibility when using data for statistics, research, and service improvement

Many further-processing activities are proposed under names like "statistics," "research," "quality improvement," or "model experimentation." Such activities **can be reasonable under certain conditions**, yet require clarifying:

1. **Concrete output:** Quantity reports, group analysis, or individual predictions?
2. **Identification level:** Is storing full history with `user_id` or email needed?
3. **Re-identification potential:** Are statistical groups too small; can they combine with other sources?
4. **Purpose of using results:** Only tweaking UI or deciding individual rights/opportunities?
5. **Impact and recipients:** Are there sensitive classifications, partner sharing, or ad use?
6. **Processing conditions:** Are there specific exceptions or rules for research, archiving, or statistics under the applicable regime? Which safeguards are mandatory?

For example, counting lesson completions to find difficult content is less intrusive than building psychological profiles per student and selling those labels to third parties. Both might be called "data analytics," yet their **actual purposes and consequences** differ starkly.

Some legal frameworks dedicate distinct further-processing mechanisms for research, public-interest archiving, or statistics given conditions and safeguards. Do not apply that mechanism to any activity self-labeled "research" or "analytics," nor infer that all statistics are automatically anonymous.

## 10. Processing derived data and inferences

### 10.1. New purposes can hide inside derived outputs

From user events, a system produces:

```text
Source record: learner completed lesson at 20:30
         ↓
Metric: active days in past 30 days
         ↓
Label: "low engagement" group
         ↓
Prediction: "dropout risk" score
         ↓
Action: prioritize / deny a support program
```

Each step may serve a different purpose. An initial event collected to store progress does not automatically mean the learner was informed or appropriate processing conditions exist for every subsequent profiling and decision step.

### 10.2. Questions that must be answered

- Does derived data still relate to an identified or identifiable person?
- Does it infer sensitive info not directly provided by the individual?
- How are reliability, error rates, and bias potential verified?
- Are results used to suggest, assist, or make decisions with significant impact?
- Is it sent to other systems, partners, or new models outside the described purpose?
- When source data is corrected/deleted, how are dependent labels and prediction scores handled?

**Encryption, pseudonymization, or converting to embeddings does not automatically remove purpose limitation requirements.** A vector, score, or label can still help infer or link to a person.

### 10.3. Using personal data to train or improve models

Do not treat "AI training" as a sufficiently concrete name in all cases. One must specify **input datasets, preprocessing, model goal, destination, output types, data memorization potential, result consumers, and retention duration**.

For example, using support chat contents to improve a question classifier can raise different issues from processing chats solely to resolve each support request. If transferring data to a model provider, one must also assess recipient role, reuse for their own purposes, logs, retention, and appropriate processing conditions.

## 11. Purpose compatibility in data sharing

### 11.1. One recipient may have multiple purposes

An SMS provider may receive phone numbers to send verification codes. If the recipient wants to use those phone numbers to build its own ad network, a **new purpose** has emerged, no longer merely a code-delivery service.

Integrations must establish at least:

| Aspect | Questions to finalize |
| --- | --- |
| Data categories | Which fields must be transferred to perform the service? |
| Purpose | What outcome is each party processing data to achieve? |
| Roles/responsibilities | Who determines purpose, who processes under instructions? |
| Further use | Can it be combined, analyzed, used for proprietary products, or onward-shared? |
| Access and security | Which staff, systems, and subprocessors have access? |
| Location/region | Where is data stored, processed, or accessed under actual config? |
| Duration | Upon service completion, how is data retained, returned, deleted, or de-identified? |
| Individual requests | How do both parties coordinate access, correction, deletion, and responses? |
| Incidents | Who detects, notifies, and handles risks? |

Reviewing contracts does not replace reviewing actual data transmitted by APIs. If payloads include full names, transaction histories, and locations when a partner only needs an order ID, the priority measure is **reducing the payload**.

### 11.2. Internal sharing across departments

An internal analytics team is also a data consumer for a specific purpose. Do not treat an organization as "one place" permitting every team to use every data source.

For example, the complaints team needs conversation contents to assist customers; product teams may need complaint counts by category; advertising does not inherently need to read verbatim full support transcripts.

Authorization, data catalogs, export controls, and internal data-usage agreements help bind purposes even without transferring data to another legal entity.

## 12. Binding purpose to data fields, roles, and policies

### 12.1. Purpose registry

A purpose catalog should describe at least:

| Attribute | Meaning | Illustrative example |
| --- | --- | --- |
| `purpose_id` | Stable code to trace purpose | `PURPOSE-SHIP-01` |
| Purpose name | Concrete business outcome | Deliver active order |
| Owner | Accountable reviewer | Order Operations team |
| Data source | Where data comes from | Recipient form and order |
| Allowed fields | Minimal necessary set | Order's name, address, contact number |
| Operations | Collect, store, query, transfer, edit, delete | Transmit to carrier, update status |
| Roles | Permitted actors | Shipping service, order handlers |
| Recipients | Internal and external parties | Carrier assigned to order |
| Legal basis / processing condition | Review outcome under applicable regime | Reference approved record |
| Notice and choice | Corresponding copy/flow | Notice at checkout step |
| Retention period | Expiry conditions or retention basis | Per approved order policy |
| Rights handling | Access, correction, deletion, restriction workflow | Reference data-request procedure |
| Risk assessment | Impact, controls, review date | Review findings and owner |

The purpose catalog should describe **metadata and rules**, without copying real personal data values into governance docs. Fields like basis, retention, or handling mechanisms must point to real approved records.

### 12.2. Purpose–field–operation matrix

| Data field | Deliver order | Send transaction notices | Order count report |
| --- | --- | --- | --- |
| Order ID | Used for order processing | Can be used for notices | Can be used for counting |
| Recipient name | Only when needed for delivery | Not needed by default | Not needed if only counting |
| Delivery phone | Only for delivery contact | Only if notification channel fits | Not needed if only counting |
| Detailed address | When delivering to address | Not needed by default | Not needed in aggregate reports |
| Order status | Needed to operate | May need update content | Needed to count by status |
| Detailed location history | Not needed by default | Not needed by default | Not needed for successful-order metrics |

The table illustrates a way of thinking, not a mandatory checklist for every business. One field may serve multiple purposes, yet each purpose must have its **own evaluation and access permissions**, rather than unlimited reuse simply because it was collected once.

## 13. Embedding purpose limitation into technical architecture

### 13.1. Authorization based on roles and purpose context

RBAC (role-based access control) answers "which role can use which function?". Enforcing purpose may require adding **context-based** policies: request type, related record, approved purpose, and user rights/choice status where applicable.

For example, a delivery handler can view a contact number **only for assigned orders**, during active fulfillment. Data access should not automatically extend to other orders or marketing operations.

### 13.2. Example policy-check logic in an application

The JavaScript snippet below illustrates denying an operation lacking an approved purpose. This is a conceptual server-side example, **not a complete authorization system**:

```javascript
// Purpose is only permitted when a matching policy config exists.
const purposePolicy = {
  "SHIP_ORDER": {
    allowedActions: ["read_recipient", "send_to_carrier"],
    allowedFields: ["recipient_name", "recipient_phone", "delivery_address"],
  },
  "ORDER_STATS": {
    allowedActions: ["aggregate_completed_orders"],
    allowedFields: ["order_status", "completed_day"],
  },
};

function isAllowed(request) {
  const policy = purposePolicy[request.purposeId];
  if (!policy) return false;

  const actionAllowed = policy.allowedActions.includes(request.action);
  const fieldsAllowed = request.fields.every((field) =>
    policy.allowedFields.includes(field)
  );

  return actionAllowed && fieldsAllowed;
}

// Example: statistics operation cannot fetch phone number.
isAllowed({
  purposeId: "ORDER_STATS",
  action: "aggregate_completed_orders",
  fields: ["order_status", "recipient_phone"],
}); // false
```

In real implementation, one must still authenticate callers, check record- and tenant-level permissions, verify data subject legal conditions/choices, recipient contracts, environments, auditing, and data risks outside payloads. Having the client send a `purposeId` string **cannot prove** the caller is allowed to choose any arbitrary purpose.

### 13.3. Controls along the data path

- **At collection:** Forms/APIs know the purpose and accept only necessary fields.
- **At business processing:** Services enforce permissions per record, role, and purpose.
- **At analytics warehouse:** Pass only fields, granularity, and retention needed for measurement.
- **At recipients:** Configure export flows per approved purpose and field set; do not use an "export all" API for every task.
- **At logs/caches/backups:** Ensure copies serve true operational goals, are protected, and have appropriate lifecycles.
- **At deletion:** Halt processing when purpose/basis ends and handle copies and derived data per applicable conditions.

### 13.4. Logging decisions without creating excessive collection

Audit logs can record **who/which role, which action, approved purpose, object or event ID, timestamp, and outcome** to the extent necessary. Do not dump full names, ID numbers, sensitive contents, or raw payloads into logs just to prove a decision happened.

## 14. When purpose changes: transparency, choice, and legal basis

### 14.1. Re-check conditions, not just notice edits

Before using data for a new purpose, examine:

- Is the new purpose **compatible** with the old purpose in the applicable context?
- What are the appropriate basis and processing conditions? Are there specific requirements regarding consent, notice, representation, sensitive data, or data transfers?
- Does info provided to individuals reflect the new purpose and new recipients?
- Which rights/choices do data subjects have and can they exercise them easily?
- Must contracts be reviewed, impact assessments run, and technical policies updated?

A transparent notice is necessary when applicable, yet **notice alone does not replace legal basis**, nor make excessive operations appropriate.

### 14.2. Consent is scoped and not the default choice for everything

Depending on regulations, an activity may rest on different legal bases. If **consent** is the required basis in a given situation, establish who can consent, which purpose is covered, voluntariness, recording method, and withdrawal capability per relevant legal rules.

**Example:** Consenting to receive order notices (if a specific consent mechanism applies) does not automatically include transferring purchase history to advertisers. Do not bundle two purposes into "agree to all processing to enhance experience" if this prevents individuals from understanding or having a real choice.

### 14.3. Ensure purposes do not change silently

Common situation: an SDK is added to log crashes yet simultaneously sends user events to a vendor for its own purposes; or business teams gradually use customer support data to score users. Changes like these can happen outside collection forms.

Embed **purpose review** into checkpoints such as new feature approval, SDK integration, dashboard creation, warehouse joins, new access grants, and partner changes.

## 15. Purpose-based retention and deletion

### 15.1. One record can serve multiple purposes with different retention limits

Suppose an order initially serves delivery; some transaction info may still be needed to handle complaints or meet legal obligations. That does not mean every field must continue to be retained or serve advertising.

Instead of just one generic `retention_days` column for the whole account, govern by **data category + purpose + retention basis + system + action upon expiry**.

| Data category | Illustrative purpose | Retention questions |
| --- | --- | --- |
| Courier location at delivery | Support active order fulfillment | Is storing detailed history needed after order completion? |
| Support interaction content | Resolve specific request | When does the case close? What retention obligations apply? |
| Operational aggregate metrics | Trend analysis | Can less identifiable stats be used and kept per reporting period? |
| Authentication logs | Detect security incidents | What retention milestone fits investigation needs and data risk? |
| Records for legal duties | Fulfill specific duty | Which fields are mandatory, who views them, how to handle once duty ends? |

### 15.2. When one purpose terminates

Depending on context, one may need to **stop collecting, stop accessing, stop sharing**, then delete, expire, reduce identifiability, or keep under remaining properly specified purposes/bases.

Ending one purpose does not necessarily permit immediately deleting the entire record if valid retention duties exist; conversely, a retention duty on some fields does not permit any department to reuse every field for new purposes.

### 15.3. Source data, copies, and derived data

Know where data resides across primary databases, replicas, caches, analytics warehouses, search indexes, logs, export files, backups, and partners. Derived data such as segment scores, predictions, or embeddings may also relate to individuals.

A request to delete or stop a processing purpose must be evaluated across dependent places. For backups unable to selectively delete immediately, enforce appropriate finite lifecycles, protect backups, and establish procedures preventing old data from unintentionally reappearing after restores.

## 16. Purpose compatibility with data subject rights

Applicable rules may grant individuals rights to be informed, access, rectify, request erasure, object, restrict processing, or withdraw consent under certain conditions.

When fulfilling requests, know **which data is processed for which purpose**:

- An objection to using data for one purpose may require halting corresponding usage flows/partners.
- When correcting source data, derived metrics serving active purposes may need updating.
- When deleting data upon valid request, relevant copies and recipients may need handling within applicable scope.
- When an individual asks what their data is used for, the organization must describe actual processing activities, including analytics and sharing appropriately.
- For data involving multiple people, children, or representatives, rights and interests of others must be examined, along with requester verification.

**Common design flaw:** Storing only a single `user_consented = true` flag for all processing, unaware of which purpose, when, or which notice version the user chose. Proper mechanisms must manage **choice scope and state per purpose** when regulations require.

## 17. Privacy impact assessment when purpose changes

A **Privacy Impact Assessment (PIA)** helps examine how data processing affects individuals and how to mitigate impacts. Some legal regimes require a **Data Protection Impact Assessment (DPIA)** or corresponding record in certain cases.

A purpose change particularly warrants review when it:

- Increases capability to track or link user behavior over time.
- Creates sensitive labels, classifications, or predictions from ordinary data.
- Uses data of children, employees, patients, or people unable to easily refuse the service.
- Transfers data to new partners, regions, or model platforms.
- Uses data to make decisions significantly affecting rights, opportunities, finances, or safety.
- Extends retention duration or increases the number of people with access.
- Combines multiple sources making actual usage hard for users to recognize.

### 17.1. New purpose assessment table

| Component | Content to record |
| --- | --- |
| Original purpose | What the data was collected or processed for |
| Proposed further use | What output will be created, who will use it |
| Link | Why the new purpose is considered related or unrelated |
| Collection context | Reasonable expectations, relationship, and individual's choice capability |
| Data and operations | Source fields, scope, frequency, combination, inference, sharing |
| Affected subjects | User groups, vulnerable groups, indirectly linked individuals |
| Consequences and error potential | Impact if predictions err, leak, or are misused |
| Data reduction alternatives | Do not process, aggregate, reduce fields, pseudonymize, time limits |
| Conditions and basis | Legal assessment, transparency, individual rights, vendors |
| Conclusion and limits | Approved / additions needed / do not deploy; enforcement conditions |
| Accountability and review | Approver, ops team, re-check date |

There is no need to assign a fixed risk level to every situation. Assessments must rely on scale, data categories, impact, likelihood, and actual controls.

### 17.2. Relationship to threat modeling

**Threat modeling** asks who might access, alter, or steal data without authorization. **Purpose compatibility assessment and PIA** ask whether the organization's planned processing activity itself is appropriate, necessary, and respectful of individual rights. Both are needed: a fully encrypted pipeline can still build profiles beyond its purpose.

## 18. Practice scenario: Online learning platform

### 18.1. Context

An online learning platform collects email, course enrollment details, assignment scores, and lesson completion timestamps. Published purposes are **managing accounts, delivering lessons, showing progress, and sending notices about enrolled courses**. The product team puts forward four proposals:

1. Count completion numbers per lesson to learn which lessons are difficult.
2. Generate a "focus score" from mouse hover duration and second-by-second clicks.
3. Share individual learning history with an advertising partner for targeting.
4. Send a list of learners needing support to the course's assigned instructor.

### 18.2. Analyzing each proposal

| Proposal | Link to original purpose | Risks and questions to resolve | Illustrative handling direction |
| --- | --- | --- | --- |
| Lesson completion statistics | Related to learning content quality | Are learner identifiers or detailed histories needed? | Prefer source-level aggregation, bound periods and group sizes |
| "Focus" score from dense interactions | Has a learning-support goal yet introduces new surveillance/inference | Accuracy, necessity, expectations, impact, and minors? | Do not collect merely because tech permits; run purpose/PIA review, less intrusive options |
| Learning history to advertising | Distant from delivering courses | Unexpected sharing, profiling impact, recipient further use | Do not send without establishing separate appropriate purpose and conditions; consider dropping proposal |
| Support-needed list for instructors | May tie to learning support | Who views it, is prediction accurate, could it stigmatize? | Restrict to assigned instructors, data fields, and review workflow |

The conclusions above are **assessment guidance**, not asserting that statistical calculations are always lawful or contacting instructors is always permitted. Check processing conditions, learner ages, notice content, and applicable regulations.

### 18.3. Designing two flows sharing source data yet having different purposes

```mermaid
flowchart LR
    A["Lesson completion event"] --> B["Statistics pipeline"]
    B --> C["Count report per lesson / day"]
    A -. "Only when assessed and conditions met" .-> D["Individual-level analytics pipeline"]
    D --> E["Metrics serving approved support purpose"]
    E --> F["Assigned instructor"]
    D -. "Do not transfer automatically" .-> G["Advertising partner"]
```

This design highlights **the difference between aggregate outputs and individual-level outputs**. Systems must control data paths rather than merely labeling both pipelines "analytics."

### 18.4. Payload reduction example

If only lesson completion counts are needed, the output can be:

```json
{
  "lesson_code": "LESSON-015",
  "date": "2026-11-30",
  "completed_count": 186
}
```

Do not automatically include name, email, learner ID, location, or submission content in this report. When statistical groups are too small, still check inference/re-identification potential from filters. SDKs, logs, cookies, and infrastructure metadata also need evaluation as they may process personal data outside the displayed payload.

### 18.5. Governance decisions

Product documents concrete purposes and value; engineers design field- and permission-bounded flows; privacy/legal teams review basis, transparency, and learner rights; security checks transport and access; operators attach retention limits and update/deletion mechanisms. If learners include minors or dependents, also examine age thresholds, representatives, and disproportionate impacts under applicable law.

**Lesson:** One learning dataset can serve multiple operations, yet each purpose leads to different **data levels, authorized users, and processing conditions**. Never apply one blanket usage license to the entire dataset.

## 19. Second practice scenario: Order data and marketing proposal

A shopping app collects name, email, contact number, delivery address, and order history. The growth team wants to build a list of "customers likely to buy health products" by combining purchases, in-app searches, and SDK location data, then send it to an ad partner.

### 19.1. Decomposing the request into operations

| Operation | Actual purpose | Needs evaluation |
| --- | --- | --- |
| Read order history | Build marketing profile | How does it differ from original transaction purpose? Is it anticipated with appropriate basis? |
| Combine search data | Infer interests/buying propensity | Is sensitive information being inferred? |
| Collect location from SDK | Enrich profile and target | Is location necessary, transparently disclosed, and choice-managed? |
| Generate health-product label | Classify individual customers | Are there health-inference risks, error risks, and adverse impacts? |
| Export labels to partner | Targeted advertising | Recipient role, further-use rights, retention, and safeguards? |

This proposal cannot be evaluated simply by saying "we want to improve customer experience." **Advertising purposes, information sources, and inferred labels must be examined separately**. Less intrusive options might be in-session product suggestions based on what the user is actively viewing, without building long-term profiles or sharing to third parties unnecessarily.

### 19.2. Sample decision

If purpose, necessity, and appropriate processing conditions cannot be demonstrated, the team does not deploy the combination and transfer. If the proposal is adjusted to reduce data, conditions must be documented, transparency flows, rights, and retention updated, and the change re-evaluated before real use.

**Point to remember:** Useful marketing features can be designed without exploiting every available data source. **Purpose limitation** drives selecting options delivering value with narrower processing scope.

## 20. Assigning responsibilities across the organization

| Role | Primary responsibility questions |
| --- | --- |
| **Product/business** | Which need is being solved? Are proposed operations and data necessary? |
| **Engineers/architects** | How are data flows, access rights, copies, derived outputs, and retention implemented? |
| **Data/Analytics** | Do metrics or models genuinely need individual-level granularity and those data sources? |
| **Privacy/legal/compliance** | How are purpose, compatibility, legal basis, transparency, rights, and impact assessed? |
| **Security** | Who could access without authorization or abuse permissions? Are protection, monitoring, and response adequate? |
| **Operations/support** | Which purposes do individual requests relate to? Can stores and recipients process them? |
| **Partners/vendors** | What do they receive data for, how far can they reuse it, how do they retain and handle requests/incidents? |

There should be a **purpose owner** and an approver when scope changes. Without clear accountability, "reusing existing data" can happen through database read permissions, exported files, or SDK integrations without anyone checking against initial commitments.

## 21. Checklist before approving a processing operation

- [ ] Has a **clear, sufficiently concrete purpose** and accountable owner.
- [ ] Source data, collection method, notice content, and applied processing conditions are identified.
- [ ] Proposed technical operation is distinguished from actual business purpose/output.
- [ ] If further use, **link between old and new purposes**, context, expectations, data types, consequences, and safeguards are assessed.
- [ ] Encryption, table read permissions, new notices, or "analytics/research" labels are not treated as self-sufficient proof of compatibility.
- [ ] Valid legal basis and processing conditions under applicable law are determined; consent/choices managed where needed.
- [ ] Options **not to collect, reduce fields, reduce granularity, aggregate, or process at source** are explored if achieving the same goal.
- [ ] Derived data, inferences, linkability, and impact on vulnerable groups are reviewed.
- [ ] Each role and system has operation limits scoped by purpose, record range, and needed duration.
- [ ] Internal/partner sharing checks recipient purpose, minimal fields, reuse, onward transfer, and duration.
- [ ] Transparent notices reflect actual processing and appropriate rights/choice mechanisms exist.
- [ ] Retention limits are set by **purpose, data type, storage location, and applicable obligations**, including logs, backups, and derived data.
- [ ] Plans exist to halt processing, update, or delete when purpose ends or valid requests arise.
- [ ] PIA/DPIA or corresponding procedures are considered when increasing surveillance, profiling, sharing, or impact.
- [ ] Conclusions, conditions, approvers, deployment status, and review schedules are recorded.

## 22. Common misunderstandings

**"Data is already in the system, so we can reuse it any way."** Incorrect. Usage scope must follow purpose, processing conditions, and corresponding safeguards.

**"Same data table means same purpose."** Incorrect. The same phone number can serve delivery or ads; those are distinct purposes.

**"If both purposes benefit the company, they are compatible."** Incorrect. Business benefit does not replace evaluating user expectations, data categories, and impact.

**"Just renaming it 'service improvement' works."** Incorrect. Actual processing must be articulated: what is computed, who is affected, what results are used for.

**"Consent for the original purpose covers all future purposes."** Incorrect. If relying on consent, scope and conditions must be managed per applicable rules.

**"Just updating the privacy policy allows deployment."** Incorrect. Transparency is one requirement; legal basis, compatibility, necessity, and other duties still need evaluation.

**"Derived data is always data no longer linked to individuals."** Incorrect. Labels, scores, or embeddings can link people and disclose new info.

**"With encryption and authorization, processing is privacy-compliant."** Incorrect. Technical security does not legitimize an excessive purpose.

**"Statistical processing never needs purpose review."** Incorrect. Identification level, outputs, purpose, and conditions of that processing type must be checked.

**"A new purpose only arises when sharing externally."** Incorrect. Internal analysis and use for new decisions already can change purpose.

**"If a new purpose is incompatible, just asking consent suffices."** No blanket conclusion can be made. Legal conditions, voluntariness, scope, and other applicable principles must be reviewed; some cases cannot deploy.

## 23. Self-check questions

1. Distinguish the purpose "process orders" from the operation "query phone number" using an example.
2. A company collects email to send invoices, then wants to use that email to send a partner's ad list. Which factors must be evaluated?
3. Why is producing lesson completion counts different from assigning a "learner at risk of dropping out" label?
4. A staff member has read access to the support database. Why is this permission insufficient to export data for marketing?
5. Name five factors for assessing compatibility when data is further used for a new purpose.
6. A service migrates from an old database to a new cloud provider without changing its purpose name. What additional items must be assessed?
7. When a user withdraws a choice for a secondary purpose under applicable conditions, why is updating the UI alone insufficient?
8. When generating prediction scores from personal data, how must reliability and user rights be considered?
9. Why should retention periods be defined by purpose and data category rather than keeping everything indefinitely?
10. In the online learning scenario, which purpose would you recommend using aggregate figures for, and why?

**Suggested answers:**

1. Purpose is the business reason, querying is the action; querying phone number to deliver an order differs from querying for marketing.
2. Link between purposes, expectations at collection, legal basis, notice methods, choices, and recipient sharing conditions.
3. Lesson-level statistical output can be less identifying; a predictive label characterizes an individual, has error rates, and can affect treatment.
4. Technical permission only grants access capability; purpose, roles, and usage scope still need evaluation.
5. Link between two purposes, context/expectations, nature of data, consequences for individuals, and safeguards; also examine recipients and duration.
6. Storage region, recipients, access, logs, copies, duration, data transfer conditions, security, and user rights.
7. Corresponding processing flows/partners must halt upon valid request, technical policies updated, and collected data handled within applicable scope.
8. Evaluate sources and error rates, do not treat predictions as certain facts, provide review/explanation/rights channels under applicable regimes.
9. Once a purpose ends, retention needs change; excess data increases linkage, misuse, and exposure risks.
10. Counting lesson completions to improve content, since that goal typically does not need individual learner profiles.

## 24. Key takeaways

- **Purpose** answers *why process*; **operation** answers *by what action is data processed*. The same operation can serve vastly different purposes.
- During further use, assess **link to original purpose, context and user expectations, nature of data, consequences, and safeguards**. Never conclude from feature names alone.
- **Compatibility does not replace checking legal basis, necessity, transparency, subject rights, security, sharing, and retention** under applicable rules.
- **Privacy by Design** requires binding purpose to data, roles, APIs, analytics flows, recipients, logs, and deletion mechanisms right from design.
- When purpose changes, **record and assess first**, prioritize lower-data processing, deploy only when conditions are fully met, and review throughout the data lifecycle.
