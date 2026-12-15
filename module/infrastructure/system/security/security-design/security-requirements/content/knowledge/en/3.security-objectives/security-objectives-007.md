# Privacy

## 1. What kind of security objective is Privacy?

**Privacy**, in system design, concerns how information about people is collected, used, linked, shared, retained, and disposed of. The objective is not only preventing strangers from reading data, but also restricting processing according to defined purposes and conditions.

A system can keep data strictly confidential yet still create privacy risks:

- Collecting full date of birth even though business operations only need to know whether a user belongs to an age group.
- Using support chat contents to build marketing profiles outside decided purposes.
- Retaining location history longer than the identified need.
- Combining datasets to infer information individuals did not expect to be inferred.
- Offering a toggle to disable analytics while still sending events via another SDK.
- Deleting an account in the UI while keeping linkable data in reports, search indexes, and queues.

These scenarios do not necessarily begin with an intrusion. They can arise in business flows running exactly as coded.

One way to state the objective is:

> The system only processes individual-related data within the defined scope of purposes, data, recipients, retention periods, and conditions; and provides information and mechanisms to exercise choices or requests in line with applicable policies.

To be implementable, that sentence must be decomposed into concrete requirements. "Respect privacy" is not yet an acceptance criterion.

### 1.1. Distinguishing privacy from confidentiality

| Aspect | Confidentiality | Privacy |
| --- | --- | --- |
| Primary question | Who may know the data? | Why, how, and within what scope is the data processed? |
| Focus | Preventing unauthorized disclosure | Governing the lifecycle processing of data related to people |
| Violation example | Account in tenant A reads tenant B's conversations | Conversations are kept confidential yet used for another unpermitted purpose |
| Supporting controls | Authentication, authorization, encryption, output filtering | Purpose limitation, data minimization, bounded retention, preference management, sharing controls |
| Limitation | Permission to read does not mean permission to use for every purpose | Proper processing policies still require protection against unauthorized reading and modification |

The two objectives complement each other. Privacy cannot be well protected if data leaks without authorization. However, proper encryption and authorization alone do not prove all processing activities are appropriate.

### 1.2. Distinguishing objectives, obligations, and mechanisms

Three layers must be separated:

- **Objective:** minimize collection and use of data beyond need.
- **Defined obligations:** requirements of the product, organization, agreements, and applicable scope clarified by accountable owners.
- **Mechanisms:** form design, schema restrictions, dataset separation, preference management, retention enforcement, and deletion.

Do not assume every activity must rely on a "consent" checkbox, or that every deletion request has the same handling. Determine policies applicable to each purpose, data type, and circumstance, then translate them into system behavior.

Illustrative durations and policies in this lesson are hypothetical product decisions, not universal limits for every system.

## 2. Identifying data and relevant individuals

In technical analysis, consider both directly identifying information and information that can be combined to identify, link, or describe an individual.

| Data group | Example | Question to ask |
| --- | --- | --- |
| Direct identifiers | Name, email, phone number | Are all these fields genuinely needed? |
| Technical identifiers | Account ID, device ID, session identifier | Can it link to an individual via other datasets? |
| Behavioral | Access history, operations, interaction timestamps | Does it form an individual tracking profile? |
| Content | Conversations, notes, attachments | Does it contain other people's data or info exceeding expected schemas? |
| Inferred data | Interest segments, engagement levels, customer classifications | Where are inferences used, and what impact could they cause? |
| Operational data | Logs, error traces, backups | Do they retain linkable identifiers or content? |

Not only account holders are relevant individuals. A support conversation may mention a delivery recipient, coworker, or customer relative. An attachment may contain multiple individuals.

The scope of concern depends on actual data and applicable obligations. Do not conclude a field is unrelated to privacy merely because its field name does not contain "name" or "email."

### 2.1. Changing identifiers does not equal removing identifiability

- Replacing emails with customer IDs still permits linkage if a mapping table exists.
- Hashed emails can be matched against guessable values.
- Removing names while keeping location, timestamps, and rare events can still enable identification.
- Aggregated reports with very small cohorts can disclose information about one person.

Evaluate the data, auxiliary datasets, potential viewers, and usage context. Do not apply an "anonymous" label as an automatic conclusion after dropping one field.

## 3. End-to-end context: a customer support platform

Suppose a platform serves multiple businesses. Each business is a **tenant**, with its own customers, staff, and data boundaries.

The platform provides functions:

- Accepting support requests.
- Storing conversations and attachments.
- Sending progress notifications.
- Measuring operational quality.
- Offering optional product-usage analytics.
- Handling access, correction, or deletion requests per product policy.
- Logging, backup, and recovery.

In the example, product-usage analytics is a separate optional purpose; customer support is not forced to enable this purpose. This is an assumption to illustrate preference design, not a conclusion that all analytics across every system share the same policy.

### 3.1. Creating a processing-purpose table

| Purpose ID | Purpose | Data intended for use | Parties needing access |
| --- | --- | --- | --- |
| PURPOSE-01 | Accepting and handling support requests | Required contact info, request content, related files | Assigned staff and processing services |
| PURPOSE-02 | Progress notifications | Contact point, request ID, status | Notification service and identified recipients |
| PURPOSE-03 | Optional usage analytics | Events matching approved schemas and appropriate identifiers | Analytics service with restricted scope |
| PURPOSE-04 | Security incident detection and investigation | Authentication trails, actions, outcomes, and required identifiers | Security personnel or services |
| PURPOSE-05 | Business recovery | In-scope backup data and configurations | Controlled recovery process |

This table does not automatically authorize all data to flow into all purposes. For example, PURPOSE-04 does not mean logging entire conversations into security logs. PURPOSE-05 does not mean retaining backups indefinitely.

Identify who decides the purpose, who executes it, who receives data, and who is accountable for answering questions about the data. Do not infer responsibility solely from where data is stored.

## 4. Following data across the entire lifecycle

A form is only the starting point. Privacy also depends on what happens after data is submitted.

~~~mermaid
flowchart LR
    U["Customer"] --> A["Request intake"]
    A --> D["Conversations and files"]
    D --> S["Support handling"]
    S --> N["Progress notifications"]
    S --> E["Controlled exports"]
    A --> G["Policy and preference check"]
    G --> T["Optional analytics"]
    S --> L["Minimal logs and trails"]
    D --> B["Time-bound backups"]
    D --> R["Retention, restriction, or deletion"]
    T --> R
~~~

The diagram illustrates paths to examine. Every arrow must be clarified regarding data fields, recipients, purpose, and conditions. Do not assume support data transfers verbatim into analytics.

### 4.1. Profile for a processing activity

For each purpose, document at minimum:

| Attribute | Content to determine |
| --- | --- |
| Purpose and scope | What processing aims to achieve, which functions it applies to |
| Relevant individuals | Whom the data is about, whether non-account holders are included |
| Data | Fields, sources, inferred data, and granularity |
| Processing conditions | Which policy permits it, what choices or approvals exist |
| Recipients | Services, staff, tenants, vendors, and environments |
| Time limits | Trigger event starting the clock, retention period, and termination conditions |
| Copies | Logs, caches, search indexes, queues, exports, backups |
| Request-handling mechanisms | How access, correction, restriction, or deletion operate per policy |
| Responsibilities | Who approves the purpose, who implements, who verifies |
| Evidence | Design, configuration, test data, and verification results |

Unknown points must be recorded as open questions. For example, "the SDK might automatically send some events" is insufficient to conclude data is controlled.

### 4.2. Common privacy risks

| ID | Scenario | Potential consequence |
| --- | --- | --- |
| R-P01 | Collecting fields or granularity unnecessary for the purpose | Increases data exposed to leaks or use beyond need |
| R-P02 | Support data used for analytics or other out-of-scope purposes | Individuals tracked or evaluated outside defined conditions |
| R-P03 | User preferences not enforced in SDKs, workers, or queues | Processing continues even though optional conditions no longer hold |
| R-P04 | Data persists beyond deadlines or reappears after restore | Retaining and using data past its defined lifecycle |
| R-P05 | Handling data requests for the wrong person or exposing others' data | Unauthorized persons receive exports or trigger erroneous deletion |
| R-P06 | External recipients receive data beyond necessary scope | Loss of control over purpose, recipients, and retention |
| R-P07 | Logs, test copies, or reports retain linkable content | Creates extra individual observation paths outside business operations |
| R-P08 | Combining datasets or small-cohort reports to infer info | Identifying or profiling a person outside intended objectives |

These are risk scenarios for analysis, not conclusions that a particular product already has weaknesses. Priority depends on likelihood, impact, scale, context, and affected individuals.

## 5. Specifying data minimization and purpose limitation

### 5.1. P-REQ-01: collect only necessary fields

> Every data intake point must have a catalog of allowed fields, intended purpose, granularity, and mandatory or optional status. The system must not store or forward fields outside the accepted schema for that activity.

In the support example, if an order ID and one contact point suffice for handling, do not add date of birth, exact location, or device contacts merely because they can be collected.

Minimization applies across multiple dimensions:

- **Data fields:** is this field needed?
- **Granularity:** is the exact date needed or only a range?
- **Frequency:** is continuous collection needed or only on one event?
- **Duration:** how long must it be kept?
- **Population scope:** is the entire customer base needed or only the relevant group?
- **Number of recipients:** does it need to be sent to another service?

Free-text content and attachments require separate policies. A schema with few fields does not prove conversation contents lack excess data. Guidance, file-type limits, filtering, or content-handling flows aligned with risk levels may be needed.

**Verification:** test unknown fields, dropped fields, and unnecessary data using dummy values; inspect databases, queues, and destinations. Merely hiding fields from a form does not prove clients cannot submit those fields.

### 5.2. P-REQ-02: controlling use by purpose

> Services and background jobs may only read, combine, or transfer data according to approved purposes and datasets. Data from PURPOSE-01 must not automatically flow into PURPOSE-03 unless policies applicable to PURPOSE-03 are satisfied.

A client-supplied "purpose" field in a request is not evidence of authorization. Trustworthy binding is needed among:

- Deployed function.
- Service or job identity.
- Permitted datasets and fields.
- Active processing conditions.
- Accountable person or unit for the purpose.

Design may separate service identities, datasets, query permissions, or pipelines. Not every purpose issue can be solved with a single conditional in code; approval workflows, data-usage audits, and export restrictions may be needed.

**Verification:** use the analytics service's identity to attempt reading conversation contents or files outside its schema. Inspect data-export paths and background jobs, not just user APIs.

### 5.3. P-REQ-03: processing info and choices must match behavior

> Prior to or at the collection point per the chosen design, the product must provide easily findable information about required data, purposes, recipients, and mechanisms to exercise choices or requests. Info versions and system behavior must be managed consistently.

Displayed information does not replace controls. If the UI states "conversation content is not sent for analytics," tests must confirm the actual pipeline does not send that content.

Do not bundle optional choices into a mandatory action if product policy separates the two purposes. Labels, defaults, and post-action outcomes must help users understand what they chose.

## 6. Enforcing preferences in distributed systems

### 6.1. P-REQ-04: optional analytics run only when conditions hold

For PURPOSE-03 in the example:

> The system must not generate or transfer optional analytics events prior to a valid choice per that purpose's policy. When state is undetermined or unconfirmable, optional processing must not occur. Turning off optional purposes must not break basic support functions.

Client-side SDKs, APIs, queues, workers, retry paths, and identifier initialization must all be checked. SDKs must not send data first and only read preference state afterward.

"No optional analytics" does not automatically mean halting all security trails or business notifications. Other purposes must have separate policies, schemas, and limits; do not use the label "security" to legitimize unrelated collection.

### 6.2. Choosing effective deadlines and handling in-flight data

Suppose illustrative product policy requires preference changes to take effect at all processing points within at most five minutes of successful recording.

Specify clearly:

- How do clients and services read the new state?
- How are events emitted prior to the change but still queued handled?
- Do running processing batches stop or complete which parts?
- When do preference caches refresh or expire?
- When the state source is unreachable, is optional processing blocked?

In the example, choose the rule: after the five-minute mark, workers must not use queued events for a disabled optional purpose. Ineligible messages must be removed from the processing path or quarantined under policies preventing further use.

Five minutes is a learning assumption, not a default deadline. Agree on stricter windows if the product requires immediate effect or a different window.

### 6.3. Do not promise reversals the system cannot perform

Turning off a purpose does not automatically delete already generated results or retract every shared copy. Define separately:

- Stopping new collection.
- Stopping use of pending data.
- Deleting or restricting stored data.
- Handling derived outputs.
- Notifying or requesting action from recipients.
- Keeping minimal necessary evidence of preference changes.

Preference evidence should contain only necessary info: purpose, relevant info version, state, timestamp, and appropriate identifier. Do not log full personal details into evidence just to prove an action occurred.

## 7. Retention, deletion, and preventing data reappearance

### 7.1. P-REQ-05: every dataset has a lifecycle policy

> Every dataset linkable to individuals must bind to a purpose, retention start trigger, end-of-need deadline, and expiration action. Policies must cover in-scope copies, not only primary records.

A policy must distinguish:

- No longer used for the purpose in question.
- No longer accessible to users or services.
- Removed from active stores.
- Remaining in controlled backups.
- Retained under an exception confirmed by an accountable owner.

Do not use a "deleted" flag to conclude data has disappeared everywhere if copies remain in use.

### 7.2. Example policy with measurable milestones

Suppose the product selects an illustrative policy for optional analytics data:

| Attribute | Illustrative decision |
| --- | --- |
| Dataset | Analytics events linkable to users |
| Start trigger | Event occurrence timestamp per agreed time rules |
| Expiration | Maximum 30 days, unless another condition mandates earlier termination |
| Upon expiration | Blocked from query and processing paths for analytics purposes |
| Active store cleanup | Completed within at most 24 hours after expiration |
| Backups | Have separate policy and must not be used as analytics stores |
| Derived data | Assess linkability and decide handling separately |

Values are assumptions to illustrate measurability. Do not copy them over to support data, logs, or backups without assessing need.

Acceptance criteria must include tests around expiration boundaries, verifying queries, background jobs, and cleanup results. State how clock skew, late-arriving events, and failed cleanup jobs are handled.

### 7.3. Tracking deletion across multiple storage locations

A deletion request may need to traverse:

- Primary stores and query replicas.
- Caches, search indexes, and analytics stores.
- Queues, dead-letter queues, and temporary files.
- Exports, file versions, and download links.
- External data recipients.
- Backups per defined policy.

Each destination needs clear status, evidence, or errors. Sending a deletion command does not mean the destination executed it.

Design must handle retries and partial failures. For example, if the primary store deleted data while the search index has not updated, full completion for that scope cannot yet be reported.

If retaining part of the data remains necessary, record scope, reason, decision-maker, usage limits, and review date. Do not use one exception label to permit all data to remain in use.

### 7.4. P-REQ-08: recovery does not resurrect restricted data

> The recovery process must reapply deletion, processing restriction, and preference changes occurring after the backup point before opening related processing paths. Data from backups must not automatically re-enter optional pipelines if current processing conditions no longer hold.

A trusted reconciliation source or alternative plan is needed to establish current state. If no such source exists yet, that is a design gap, not a step solved on paper.

Reconciliation records must also be minimized, permission-restricted, and time-bound. Do not retain all deleted data just to record that such data was deleted.

In drills, create preference changes or deletion requests after the backup point, restore, and retry read and processing paths. Verifying that the service started successfully is insufficient.

## 8. Handling requests related to an individual's data

The product may provide mechanisms for access, correction, export, restriction, or deletion per defined policies and obligations. Do not assume every request type shares the same scope, conditions, or deadlines.

### 8.1. P-REQ-06: verifying the right person and executing within scope

> The system must receive, verify, and handle requests according to operation type and applicable policy. Do not return data or make changes before establishing sufficient grounds regarding the requester and permitted scope. Outcomes must accurately reflect completed parts, pending parts, and confirmed exceptions.

A workflow may include:

1. Accepting request type and required details.
2. Verifying the requester at an appropriate assurance level.
3. Establishing relationships between that person and records.
4. Identifying tenant, data scope, and accountable parties.
5. Checking for others' data or restricted information.
6. Executing operations across in-scope locations.
7. Returning results via controlled channels.
8. Maintaining minimal handling trails.

Do not collect excessive identifying data merely for verification convenience. Choose methods aligned with risk; demanding sensitive identity documents for every operation can create additional privacy risks.

### 8.2. Common design mistakes

**Confusing accounts with individuals.** One person can appear across multiple records or tenants, while a single conversation can discuss multiple people. Do not search only by account key and conclude all data is covered.

**Returning entire conversations verbatim.** Exports may contain other people's data, internal notes, or authentication secrets. Appropriate filtering rules and scope review are needed before delivering results.

**Deleting based on a self-asserted email.** Others could trigger wrongful deletions or obtain data. Verify relationship to data and authorization to execute the operation.

**Reporting completion immediately upon receiving the request.** Accepted, processing, partially failed, and completed states must be distinguished. A successful response from the intake API does not prove every store has processed it.

**Generating exports and leaving them indefinitely.** Data request outputs are themselves sensitive data. Control who downloads them, expiration, and export cleanup.

**Using request status as a disclosure channel.** Unauthorized persons must not be able to look up details about another person's account or request merely via guessable IDs.

Processing deadlines must be chosen from applicable policies, with start triggers, pause conditions if any, and measurement methods. Do not arbitrarily pick a number of days and treat it as a universal requirement.

## 9. Controlling sharing, operations, and inferred data

### 9.1. P-REQ-07: restricting data sent to recipients

> Every recipient must have a catalog of purposes, data fields, transmission conditions, usage scope, and responsibilities regarding retention or request handling. The system must send only the defined dataset to that recipient.

For example, the progress notification service may need only a contact point, request ID, and status; it does not need entire conversations or all attachments.

Also check data in URLs, headers, metadata, and error messages. An integration with a minimal schema can still leak data via file names or paths.

For data already outside direct management scope, distinguish:

- System stopped sending.
- Sent restriction or deletion request.
- Recipient confirmed receipt.
- Evidence of completion obtained per agreed mechanism.
- Remainder unconfirmable or subject to exception.

Do not report "deleted everywhere" merely because a network request succeeded.

### 9.2. Logs, technical support, and test environments

Security logs have a dedicated purpose yet must still minimize content and read permissions. Prefer necessary fields such as action type, outcome, timestamp, and suitable identifiers over conversation contents.

Test environments, support tools, screenshots, and attachments in bug trackers can all create additional copies. Synthetic test data often avoids the need to copy real data; if other data is required, defined scope and controls are mandatory.

Operational-copy handling requirements must link with P-REQ-01, P-REQ-05, and P-REQ-08. Do not treat logs or backups as zones exempt from privacy analysis.

### 9.3. P-REQ-09: assessing linkage and inference before using derived data

> Prior to providing reports or combining datasets capable of describing individuals, the accountable team must evaluate purpose, recipients, identifiability, and inference capability. Chosen limits must be implemented and verified at query or export paths.

No single cohort-size threshold fits every dataset. Prohibiting small groups alone may be insufficient if users combine multiple queries or already possess auxiliary data.

If the product performs scoring, segmentation, or behavioral profiling, document input data, usage purpose, authorized viewers, and expected impact. Do not conclude an inferred output falls outside privacy scope merely because the system generated it.

## 10. Verifying the privacy objective

Combine behavioral testing, schema and permission inspection, data-flow observation, lifecycle drills, and review of displayed notices. A form with a toggle does not prove processing paths honor the choice.

### 10.1. Traceability matrix

| Risk | Related requirements | Expected verification |
| --- | --- | --- |
| R-P01: collecting beyond need | P-REQ-01 | Send out-of-schema fields; inspect primary store, messages, and destinations |
| R-P02: out-of-purpose usage | P-REQ-02, P-REQ-03 | Test analytics service permissions; reconcile transmitted data against product info |
| R-P03: ignoring preferences | P-REQ-04 | Test before choice, after enabling, after disabling, unknown state, and offline |
| R-P04: retaining past limit or resurrecting | P-REQ-05, P-REQ-08 | Test expiration, partial deletion failure, and post-change restore |
| R-P05: mishandling data requests | P-REQ-06 | Test unrelated users, cross-tenant, and multi-person exports |
| R-P06: over-scope sharing | P-REQ-07 | Observe outbound content, inspect send conditions and recipient feedback workflows |
| R-P07: uncontrolled operational copies | P-REQ-01, P-REQ-05, P-REQ-08 | Inspect logs, error collectors, caches, dead-letter queues, and restored data |
| R-P08: out-of-purpose linkage or inference | P-REQ-09 | Test queries, report cohorts, joinability, and data export permissions |

This table is an illustrative plan, not test results from a running system. Each row must be decomposed by in-scope components and criteria.

### 10.2. Illustrative case: disabling optional analytics

~~~text
Requirement: P-REQ-04
Illustrative policy: effective at all points within at most five minutes.

Preconditions:
- User currently has optional analytics enabled.
- A test event sits in the queue not yet processed by workers.
- Dummy data and correlation IDs exist for tracking.
- Event creation, sending, and processing points have been identified.

Steps:
1. Verify valid analytics flow before the change.
2. Disable the optional purpose; record when the system confirms.
3. Generate product-usage actions after the change.
4. Retain a client or worker holding stale preference cache.
5. Allow pending messages and retry branches to process.
6. Observe destinations after the five-minute mark.
7. Continue using basic support functions.

Expected results:
- After the effective mark, no events are created, sent, or used for the
  disabled purpose contrary to policy, including via cached and retry paths.
- Pending messages are no longer used for that purpose.
- Basic support functions continue operating within defined scope.
- Preference trails suffice for traceability without excess content.
~~~

Add tests for users without a preference set yet. If an SDK emits events before state loads, testing only after the UI shows "off" can miss a leak path.

Expected data must be determined independently of the logic under test. Do not let the same policy bug dictate both system behavior and test expectations.

### 10.3. Illustrative case: partial deletion failure

Create dummy data in the primary store, search index, and analytics store. Confirm a valid deletion request, then take one command-receiving destination offline.

Outcomes to observe:

- Already-deleted portions are no longer served via other paths.
- Incomplete portions have clear status and retry mechanisms.
- UI or API does not report total completion while unhandled portions remain.
- Resending does not mistakenly delete someone else's data or lose state trails.
- After the failed destination recovers, final state is reconciled.
- When restoring from an older backup, deletion changes are reapplied per design.

Know which scope sits inside the test and which scope still depends on recipient evidence. Do not extrapolate one primary-store test into a conclusion that all copies were deleted.

### 10.4. Managing evidence

Each verification run must keep build, policy version, schema, environment, test data, config, and results. Evidence must show which paths were observed, not just a screenshot.

Use dummy data and redact content before storing reports. Do not create a new personal data store under the name "test evidence."

## 11. Measuring and handling trade-offs

Metrics supporting tracking:

| Metric | Meaning | What cannot be inferred |
| --- | --- | --- |
| Fields with purpose and retention over total in-scope fields | Completeness of known catalog | That all processing is appropriate |
| Processing points verified for preference over total relevant points | Coverage of client, service, and worker paths | That no undiscovered processing points remain |
| Time for preference changes to take effect | Actual propagation latency | That old data was deleted |
| Requests completed within chosen scope and deadline | Operational process capability | That all external copies are controlled |
| Expired datasets or open deletion errors | Lifecycle gaps | That datasets without reported errors were certainly deleted |
| Purpose changes assessed prior to deployment | Change management quality | That initial assessments stay true after data evolves |

Do not use a high average percentage to ignore one out-of-policy sensitive data processing path. When reporting percentages, preserve clear denominators, unverified parts, failures, and exceptions.

### 11.1. Privacy and investigability

Deleting all logs can destroy incident detection capability; logging too much creates privacy risks. Select fields sufficient for investigation, read permissions, retention periods, and special access procedures. Do not use investigative needs as a blanket excuse to retain all content.

### 11.2. Privacy and recoverability

Backups create extra copies yet serve recovery. Restrict permissions, retention, usage purposes, and conditions upon restore. Do not turn backups into a way to bypass expiration or deletion in live systems.

### 11.3. Privacy and analytical value

Detailed data can be useful, yet every field and join increases individual profiling capability. Evaluate whether less granular data, shorter durations, aggregated results, or alternative approaches meet goals.

When requirements cannot be met simultaneously, document options, impacts, and decisions of authorized owners. Risk acceptance does not automatically replace defined obligations.

## 12. Common reasoning errors

| Phrasing or practice | Problem | How to fix |
| --- | --- | --- |
| "It's encrypted so privacy is guaranteed" | Ignores purpose and lifecycle | Control collection, use, sharing, and retention alike |
| "Having a consent box allows using for anything" | Fails to distinguish purposes and conditions | Define policies per processing activity |
| "Removing names makes data anonymous" | Indirect identifiers or linkability may remain | Assess the entire dataset and recipient context |
| "Turning off in UI means stopped" | Workers, SDKs, or queues may continue | Verify all creation, sending, and processing points |
| "Deleting primary record means done" | Misses indexes, analytics, files, and recovery | Track status across each in-scope location |
| "User requested so send all data" | May expose others' data or secrets | Verify, establish relationships, and filter scope |
| "Derived data does not relate to individuals" | Inferences can describe or affect specific people | Assess inputs, identifiability, and intended usage |
| "Logs and backups need no review" | Still hold data along with people able to access | Include in copy catalog and lifecycle policy |
| "Vendor received command so it's deleted" | Confuses send success with completion | Persist status and evidence per agreed mechanisms |

## 13. Integrating privacy objectives into the development lifecycle

When clarifying needs, start from purpose and necessary data, then determine relevant individuals, recipients, and responsibilities. Do not start by collecting everything so it "might be useful later."

During design, tie requirements to forms, schemas, pipelines, service permissions, preference states, lifecycles, and data-request flows. Represent where copies arise and failure handling as well.

During implementation, treat every change adding fields, SDKs, analytics jobs, or recipients as potentially altering processing scope. Do not treat reusing an existing dataset as automatically satisfying a new purpose.

Before release, inspect evidence for key flows, incomplete items, and exceptions. In operations, monitor preference-propagation failures, expired data, failed requests, and recovery results.

An implementable privacy specification must answer: **whose data is processed, for what purpose, to what granularity, who receives it, how long it is kept, how it is changed or stopped, and what evidence confirms the system executes accurately**.
