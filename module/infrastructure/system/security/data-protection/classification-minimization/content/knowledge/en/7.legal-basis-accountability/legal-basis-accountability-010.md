# Document decision: recording data processing decisions

**Document decision** is the structured recording of a **data processing decision**, its rationale, accountable owners, reviewed evidence, permitted execution conditions, and when it must be re-evaluated. In data protection, decisions may concern collecting a field, choosing a classification tier, determining purpose and processing basis, sharing with recipients, designing masking, retention, deletion, or permitting real data in test environments.

For example, the product team proposes adding date of birth to a delivery-issue report form. A solid decision record does not merely write "not allowed". It explains that the current purpose is identifying the order and resolving delivery issues, date of birth lacks demonstrated necessity, the data owner evaluated using order ID and authenticated session instead, and consequently date of birth was removed from the form schema. The record also states who approved it, which version it applies to, and what events require re-evaluation.

Within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, recording decisions bridges **data inventory, sensitivity classification, processing purpose, and minimization** with actual enforcement. It helps prove why the system uses each data type, restricts who may read and share it, applies masking where suitable, governs retention and deletion, and protects logs, copies, and test data across the entire lifecycle.

> A decision record is **evidence of the evaluation process and accountability**. Having documentation does not by itself create a valid lawful basis, replace technical controls, or automatically prove compliance with all applicable obligations.

## 1. Why must decisions be documented?

If handled solely through verbal chats or scattered "approved" messages, after a few months it becomes difficult to explain why a field is collected, who allowed exporting customer files, which risks the decision weighed, and whether it still fits current purposes.

Documenting decisions makes operations:

- **Explainable:** reviewers see the original request, options weighed, and reasons for approval or rejection.
- **Accountable:** data owners, proposers, domain reviewers, and approvers are named within their authority.
- **Implementable:** decision outputs translate into API schemas, permissions, field limits, logging rules, retention, and deletion.
- **Inspectable:** clear which systems must satisfy conditions and which operational evidence shows controls work.
- **Maintainable:** when purpose, data types, recipients, technology, or rules change, records show who must re-evaluate.
- **Reconcilable:** supports handling incidents, data requests, audits, or disputes over usage scope.

Effective documentation should be **specific enough for implementers to build and auditors to reconcile**, without containing copies of sensitive data purely for illustration.

## 2. Which decisions need a record?

Detail scales with risk and organizational policy. Changes affecting purpose, data, access permissions, recipients, or lifecycle are generally worth recording.

| Decision | Questions to record | Example |
| --- | --- | --- |
| **Collection** | Why is this field needed; are lower-data options available? | Is date of birth needed on the support form? |
| **Processing purpose** | What is the concrete outcome; is it within approved scope? | Using email to reply to a ticket. |
| **Reuse for new purpose** | How does the new purpose differ; are processing conditions suitable? | Using ticket contents to train a model. |
| **Processing basis and obligations** | Which basis applies and where is condition-check evidence? | Processing data to fulfill a service or under a specific obligation. |
| **Classification** | What impact could data cause if exposed or altered? | Labeling a customer identity document store. |
| **Permissions and sharing scope** | Who needs read access, which fields transfer, and why? | Sending a subset of delivery data to a partner. |
| **Masking or transformation** | How well does sensitivity reduction fit purpose and prevent re-identification? | Displaying partially masked emails on dashboards. |
| **Retention and deletion** | Kept for how long, based on what purpose/obligation, deleted where? | Lifetime for intermediate report files. |
| **Logging and auditing** | Which events are logged, which fields permitted, who reads them? | Not logging request bodies containing customer info. |
| **Backups and test data** | Where are copies, is real data needed, when does it end? | Using synthetic data instead of production copies. |
| **Exceptions** | Why is an exception needed, in what scope, how long, who accepts residual risk? | Opening temporary access for incident investigation. |

There is no need to invent a separate form for every minor edit. Organizations can standardize **one decision record per material change**, referencing the data catalog, feature tickets, risk records, policies, and deployment versions.

## 3. Distinguishing processing basis, purpose, and decision evidence

Three concepts frequently conflated:

| Component | Answers the question | What it does not prove by itself |
| --- | --- | --- |
| **Processing purpose** | What outcome or business task is data used to achieve? | A useful purpose does not make processing lawful. |
| **Legal basis or applicable processing condition** | Under the applicable framework, on what basis/condition is the organization permitted to process? | Naming a basis does not prove concrete conditions were met. |
| **Decision evidence** | Who inspected which conditions, sources, and risks to reach the conclusion? | Complete paperwork does not replace enforcing legal and technical requirements. |

For instance, "product-improvement analytics" is still a broad purpose description. Records must clarify analysis type, data, and output. If processing falls under a regime requiring a specific basis or condition, qualified specialists must determine, assess, and record **the basis under that exact regime**.

In some data protection regimes, basis categories may be termed consent, contract performance, legal obligation, legitimate interests, or other bases. **Their names, conditions, scope, and applicability differ across legal systems.** Do not treat this list of examples as a legal conclusion for a specific project. Special categories of data, cross-border processing, minors, or automated decisions may trigger extra assessment duties depending on context.

### One decision may require multiple review layers

For partner data sharing, layers needing clarification typically include:

1. Specific purpose and the portion of work the partner performs.
2. Processing and sharing basis/conditions under applicable rules.
3. Appropriate field set, data scope, and classification tier.
4. Roles and responsibilities between parties; contractual terms and processing locations where relevant.
5. Safeguards during transmission, storage, access, logging, and copying.
6. Duration, how sharing terminates, handling rectification/deletion requests, and completion evidence.

Checking a "legal approved" box does not replace documenting concrete conditions that the engineering team must enforce.

## 4. Which fields does a decision record need?

A record can follow this structure. For low-risk decisions, organizations may use a streamlined version; for high-impact decisions, deeper evidence and review are needed.

| Info group | Suggested fields | Purpose |
| --- | --- | --- |
| **Identity** | decisionId, version, status, created/effective timestamp | Avoid confusing old and new decisions. |
| **Context** | Business request, system, dataset, SoR, initiating actor | Know where the decision applies. |
| **Purpose** | Source purpose, proposed purpose, concrete output | Evaluate necessity and reuse. |
| **Data** | Data types, fields, subject groups, record scope | Avoid vague "all data" approvals. |
| **Classification** | Labels, classification rationale, linkage/re-identification risk | Set matching protection level. |
| **Applicable basis/conditions** | Identified rules/policies, condition evaluation, check references | Trace why processing is permitted. |
| **Options and trade-offs** | Lower-data options, rejected options, and reasons | Prove minimization was weighed. |
| **Recipients and flows** | Roles, services, partners, environments, data map | Know where data travels. |
| **Controls** | Access, masking, appropriate encryption, logs, audit, monitoring | Turn conclusions into enforceable specs. |
| **Lifecycle** | Retention policy, copies, backups, deletion, permission revocation | Avoid overlooking generated data. |
| **Approvals** | Proposer, owner, reviewer, approver, outcome/conditions | Establish accountability and authority scope. |
| **Evidence** | Links to designs, risk assessments, tests, policy versions | Allow re-checking without copying raw data. |
| **Review** | Trigger events, review date, assignee, new status | Prevent approvals from lasting forever. |

At minimum, a decision must answer: **who decided, for what purpose, based on which grounds and information, precisely which data is permitted to be processed, under what conditions, and when it is revisited**.

## 5. Responsibilities: who proposes, who reviews, who approves?

**Accountability** must be shown through actual roles and evidence, not merely a name at the bottom of a form.

| Role | Typical responsibilities | Required output |
| --- | --- | --- |
| **Request owner / proposing team** | Describes business outcome, data fields, and usage plan | Verifiable proposal and necessity rationale. |
| **Data owner** | Confirms data scope, purpose, labels, and recipients | Business decision within delegated authority. |
| **Privacy/legal reviewer where applicable** | Assesses basis, obligations, data rights, and restriction conditions | Conclusive opinion, conditions, or open issues. |
| **Security reviewer** | Evaluates leak risks, access permissions, logs, backups, sharing | Protective measures and test criteria. |
| **Technical owner** | Translates conditions into schemas, APIs, queries, configs, tests | Implementation plan and test evidence. |
| **Authorized approver** | Approves/rejects or approves conditionally within authority | Status, timestamp, approved scope. |
| **Data steward or control owner** | Maintains catalog, tracks versions, reviews, and exceptions | Current record linked to assets and controls. |

One person may hold several roles in a small organization, yet **decision authority** must remain clear. Code authors do not implicitly self-approve new legal purposes; security leads do not automatically replace data owners on all business goals.

For sensitive decisions, policy may require an independent reviewer or separation between proposal and approval. When disagreements occur, record conclusions, resolution owners, and unmet conditions; never treat silence as approval.

## 6. Workflow from proposal to active decision

~~~mermaid
flowchart TD
    A["Proposed data processing or change"] --> B["Locate asset, SoR, and purpose in inventory"]
    B --> C["Define data, purpose, recipients, lifecycle"]
    C --> D["Assess applicable basis and obligations"]
    D --> E["Assess classification, minimization, and risk"]
    E --> F{"Sufficient info and conditions?"}
    F -->|Missing| G["Request clarification / redesign"]
    G --> C
    F -->|Unsuitable| H["Reject and record rationale"]
    F -->|Sufficient / conditional| I["Record decision, reviewers, and evidence"]
    I --> J["Approve within authority"]
    J --> K["Deploy policy and technical controls"]
    K --> L["Verify effectiveness and store evidence"]
    L --> M["Monitor, review, expire, or revoke"]
    M -->|Material change| C
~~~

### Record statuses should carry clear meaning

- **DRAFT:** being drafted or missing evidence; grants no new processing rights based on this record alone.
- **IN_REVIEW:** submitted to specialist roles; awaiting conclusions and approval.
- **APPROVED:** permitted strictly within **documented scope and conditions**, after mandatory controls are met.
- **APPROVED_WITH_CONDITIONS:** executable only once prerequisite conditions finish; someone verifies completion.
- **REJECTED:** do not execute proposal; record reasons and alternatives if any.
- **EXPIRED / REVOKED / SUPERSEDED:** expired, revoked, or replaced by another decision; related permissions and pipelines must be reviewed accordingly.

Never treat an APPROVED label as an indefinite entitlement. Records must include **validity scope** and events rendering the decision stale.

## 7. Recording evidence without creating more sensitive data

Decision documents are themselves data assets. Attaching emails, tokens, ID documents, raw request bodies, or real customer tables "as proof" creates another copy needing protection.

Helpful practices:

1. **Store references instead of source data:** decisionId, assetId, schema version, permissioned internal links to evaluation reports.
2. **Use controlled synthetic examples:** describe field types and structures instead of pasting real profiles.
3. **Record sources and versions:** requirements docs, data catalog, policies, risk assessments, deployed configs, and verification timestamps.
4. **Protect the record itself:** view permissions, edit rights, version history, classification, and separate retention.
5. **Distinguish conclusions from evidence:** "masking applied" must link to the mechanism and test outcomes, not merely an assertion.
6. **Never use fake data to fake approvals:** owner/approver fields in examples illustrate structure; real environments must record actual delegated individuals.

### What makes strong evidence?

| Claim | Appropriate evidence | Weak evidence |
| --- | --- | --- |
| API accepts only approved fields | Schema/contract version, negative test rejecting excess fields | Comment saying "API is secure". |
| Dataset serves only aggregated reporting | Controlled query/view and output inspection | Dashboard screenshot not showing source. |
| Unauthorized users cannot view data | Policy and authorization test results | Writing "only Team A can view" in ticket. |
| Tokens are not logged | Log schema, config, and synthetic canary test through pipeline | Remark "probably no tokens". |
| Temp copies expire per policy | TTL/lifecycle config, metrics, crash-path tests | Writing "delete after use" only. |
| Decision was approved | Actor, authority, timestamp, version, and scope | Chat "OK" unclear what is approved. |

There is no need to screenshot every screen or save all test logs. Evidence itself must be minimized to avoid expanding sensitive datasets.

## 8. Example decision record: late-delivery report

An analytics team wants to use order data to calculate weekly late-delivery rates. The data owner defines the reporting purpose, engineering proposes an aggregated query, and relevant functions review grounds/conditions under applicable policies.

### Illustrative YAML record

This is a **logical template** for a decision record, not an auto-enforced system config. Use no real personal data in examples.

~~~yaml
decisionId: DEC-DELIVERY-METRICS-001
version: 1
status: IN_REVIEW
title: "Aggregate weekly late-delivery rate"
request:
  requesterTeam: analytics
  businessOutcome: "Count total orders and late deliveries per week"
context:
  sourceAssets:
    - orders-sor
  existingPurpose: order_fulfilment
  proposedPurpose: delivery_metrics
  dataOwnerRole: order_operations
dataScope:
  inputFields:
    - createdAt
    - deliveryStatus
  inputFilters:
    - approved_date_range
  outputFields:
    - reportWeek
    - totalOrders
    - delayedOrders
  explicitlyExcluded:
    - customerEmail
    - shippingAddress
    - paymentDetails
classification:
  source: CONFIDENTIAL
  output: REVIEW_REQUIRED
  rationale: "Report must be assessed for small-group inference risk"
legalAssessment:
  applicableFrameworkRef: REQUIRE_REVIEW
  basisOrConditionRef: REQUIRE_REVIEW
  evidenceRefs: []
  reviewerRole: privacy_legal
minimization:
  selectedApproach: "Aggregate in approved environment"
  rejectedApproach: "Export full customer records"
  rationale: "Purpose does not need identity, address, or personal content"
recipients:
  - reporting_dashboard
controls:
  requireApprovedPurpose: true
  readOnlyView: delivery_metrics_view
  prohibitRawExport: true
  redactSensitiveLogs: true
  verifyAccessChecks: true
retention:
  outputPolicyRef: DELIVERY_METRICS_RETENTION
  temporaryCopyPolicyRef: REPORT_STAGING_RETENTION
deletion:
  propagationPlanRef: DELIVERY_METRICS_DELETE_FLOW
reviewTriggers:
  - new_purpose
  - new_data_field
  - new_recipient
  - retention_change
approvals:
  businessOwner: PENDING
  privacyLegal: PENDING
  security: PENDING
  releaseGate: BLOCKED
evidenceRefs:
  - DATA_CATALOG_ORDERS
  - DELIVERY_METRICS_DESIGN
  - DELIVERY_METRICS_TEST_PLAN
~~~

The record currently stands at `IN_REVIEW` with `releaseGate: BLOCKED` because **conclusions on applicable basis/conditions and required approvals are incomplete**. Having a policy ref or reviewer name in YAML does not mean the activity is permitted to execute.

### Interpreting the decision once evaluation completes

A decision carries operational meaning only when stating clear results—for instance: permitted to build aggregated reports from defined fields, within the approved statistical window, sent solely to the named dashboard, raw profile exports prohibited; prior to deployment, verify permissions, output classification, retention configs, and temporary-copy handling. If any condition remains unmet, the release gate must stay blocked.

For rejections, state which requirement lacks suitable grounds and propose alternatives. Writing "rejected due to risk" is too vague to guide redesign.

## 9. From decision record to technical controls

The biggest reason to standardize records is to **eliminate gaps between what was approved and what systems actually do**. After a decision, engineering must link each condition to corresponding configs, APIs, queries, permissions, and checks.

| Decision condition | Illustrative enforcement mechanism | Verification evidence |
| --- | --- | --- |
| Use only report-needed fields | View/projection with timestamp and status only | Schema and output tests |
| Only approved analytics team uses it | Dedicated service account and purpose-bound policy | Positive/negative role tests |
| No raw customer profile exports | Fixed aggregation API, restricted export permissions | Attempt unauthorized export tests |
| No PII in logs | Event schema and logger/collector controls | Synthetic canary markers absent from logs |
| Staging copies have finite lifecycle | TTL, cleanup on success/failure, independent sweeper | Overdue-copy metrics and crash tests |
| Handle valid rectification/deletion requests | Data lineage and per-consumer handling flows | Destination reconciliation results |
| Stop reuse when decision expires | Revoke permissions, disable jobs, block new requests | EXPIRED/REVOKED state tests |

### Pseudocode for a purpose-control gateway

~~~text
function executeApprovedDataUse(request, principal):
    decision = decisionRegistry.getActive(request.decisionId)

    if decision is null or decision.status != "APPROVED":
        deny("Decision is not active")

    if decision.releaseGate != "PASSED":
        deny("Required controls have not been verified")

    if not policy.canUse(
        principal = principal,
        purpose = decision.proposedPurpose,
        dataset = decision.sourceAssets,
        fields = request.fields,
        recipient = request.recipient,
        scope = request.scope
    ):
        deny("Requested scope exceeds approval")

    result = executeBoundedQuery(
        approvedQueryId = decision.controls.readOnlyView,
        scope = request.scope
    )

    audit.logEvent(
        actorRef = principal.stableReference,
        decisionId = decision.decisionId,
        purposeRef = decision.proposedPurpose,
        action = "AGGREGATE",
        outcome = "ALLOWED"
    )
    return result
~~~

This is **pseudocode**, not a complete access control system. In production, authenticate subjects, protect the decision registry from unauthorized tampering, verify approval authority, bind roles and assets, bound queries, handle policy shifts during running jobs, and store audit logs securely. Never trust a `purposeId` or `APPROVED` state asserted by the client.

Systems can enforce via policy-as-code or manual workflows depending on scale. What matters is **traceability from `decisionId` to policy version and live verification outcomes**.

## 10. Documenting minimization and classification rationales

When evaluating a data field, records should capture **why it is needed** or **why it was excluded**, rather than just listing columns.

| Proposed field | Purpose | Illustrative decision | Rationale |
| --- | --- | --- | --- |
| orderId | Identify order in support flow | Allow within assigned agent scope | Needed to reference exact transaction; check per-order permission. |
| issueType | Route errors | Allow | Supports routing to handling teams. |
| customerEmail | Contact when no built-in channel exists | Conditional | Needed strictly in specific response branch. |
| dateOfBirth | Routine late-delivery report | Reject | No business operation requires this field. |
| identityDocument | Routine late-delivery handling | Reject | Over-collection; special verification requires a separate decision. |
| requestBody in logs | API error diagnosis | Reject default logging | May contain lots of personal info; use error codes and correlation IDs instead. |

A classification label like CONFIDENTIAL does not prove data **needs to be collected**; it dictates protection levels when data exists. Conversely, a low-sensitivity field can still be inappropriate for a purpose. Records must capture both **necessity** and **risk/protection level**.

When masking, pseudonymization, or aggregation is chosen, specify:

- **Where transformation occurs:** at source, API, pipeline, dashboard, or export.
- **Is raw data still retained:** where stored, who holds permissions, and its retention.
- **Can it be re-linked:** existence of lookup tables, reference IDs, auxiliary sources, or small groups.
- **Label of derived output:** who assesses it and what conditions allow changing classification tier.

Never write "anonymized" solely because names were removed or IDs hashed. Re-identification potential must be evaluated in concrete context with the basis for conclusion recorded.

## 11. Document decisions for retention, deletion, and copies

Retention decisions must record **purpose, obligations, expiry conditions, where applied, and exception workflows**. Retention durations cannot be inferred solely from classification levels. Low-sensitivity data is not automatically kept forever; sensitive data may carry obligations requiring retention for a defined period.

| Component | What to record | Illustrative example |
| --- | --- | --- |
| **Data source** | Asset/SoR and in-scope data | support-tickets-sor |
| **Retention purpose** | Ticket handling, dispute support, or valid obligation | SUPPORT_RESOLUTION |
| **Retention policy** | Reference to approved policy and applicability conditions | SUPPORT_RETENTION_POLICY |
| **Start/end triggers** | Ticket creation, close, expiry, or valid request | When ticket closes and obligations end |
| **Copies** | Caches, export files, staging, logs, backups, partners | DATA_MAP_SUPPORT_01 |
| **End-of-life action** | Delete, hide, reduce granularity, stop sharing, or retain with grounds | Delete overdue staging copies |
| **Evidence** | Deletion jobs, reconciliations, error cases, verified scope | DELETION_CONTROL_RUN |

When a valid deletion or rectification request arrives, decision records help identify **accountable owners and target systems**. The SoR may execute the primary change, yet one cannot assume caches, queues, logs, exports, archives, and backups update automatically at the same time.

For immutable backups or audit logs kept under obligations, document rotation/expiry mechanisms and appropriate restore controls. When a retention exception applies, record **reason, scope, approver, review date, and usage restrictions**, rather than claiming all copies are deleted without proof.

## 12. Managing exceptions and decision changes

An activity approved at design time may become inappropriate when fields are added, partners change, or usage expands. Decision records need **review triggers** rather than relying solely on periodic calendars.

Common events requiring review:

1. Adding new fields or sensitive data categories.
2. Reusing data for a different purpose.
3. Adding new recipients, partners, AI tools, or storage locations.
4. Broadening access permissions, enabling exports, or altering masking.
5. Extending retention or creating long-lived copies from temporary data.
6. Discovering a data source carries higher re-identification potential than initially assessed.
7. Changes to applicable rules/contracts/policies or new review opinions.
8. Security incidents, failed deletion jobs, or breaches of approval conditions.

### Time-bound exception records

Suppose operations needs read access to sensitive logs to debug a production outage. The exception record should state:

- Specific incident or request and task to perform.
- Exact data and access scope; whether redacted logs suffice.
- Grantee, approver, start time, and expiration time.
- Compensating controls: export restrictions, access logging, action monitoring.
- Closure conditions: revoke rights, check exported data, update decision record if a lasting need emerges.

Do not turn emergency exceptions into permanent privileges after an incident ends. If an exception is renewed repeatedly, evaluate fixing the underlying technical design or workflow.

### Versioning and history

Never overwrite an old decision in a way that erases historical rationale. Depending on tooling, store versions or linked superseding records:

~~~yaml
decisionHistory:
  decisionId: DEC-SUPPORT-LOGGING-001
  revision: 3
  replacesRevision: 2
  changeReason: "Added new log recipient"
  status: IN_REVIEW
  effectiveFrom: null
  reviewRequired:
    - data_owner
    - security
    - privacy_legal_when_applicable
~~~

A new revision in `IN_REVIEW` does not automatically replace the currently active decision. Rules are needed to identify the active revision and pause changes if conditions are unmet.

## 13. Common mistakes

| Mistake | Why insufficient | Improvement |
| --- | --- | --- |
| "Having an APPROVED ticket means compliance." | Unknown who approved, what scope, or which controls ran. | Record scope, decision version, approver, deployment evidence. |
| "Purpose is to serve the business." | Cannot justify necessity of individual fields. | Describe concrete operations and outputs. |
| "User consent is enough in all cases." | Processing conditions differ by framework and data type. | Record genuinely applicable basis/conditions and verification evidence. |
| "Data is encrypted so it can be shared widely." | Encryption does not broaden purpose or reduce needed access controls. | Separately evaluate purpose, recipients, keys, classification, retention. |
| "Masked means anonymous data." | Re-identifiable via lookup tables or external data. | Record evaluation basis, residual risk, and approver. |
| "Only record decisions for the primary database." | Logs, caches, exports, backups, and tests may hold copies. | Link to data map and per-destination handling plans. |
| "Approved once, approved forever." | Purposes, recipients, tech, or obligations change. | Time-bound statuses and review triggers. |
| "Paste real data into tickets as evidence." | Creates extra sensitive copies with potentially broad read access. | Use asset references and synthetic illustrative examples. |
| "Write policy in YAML and the system obeys." | Documentation alone does not block queries or delete data. | Wire conditions to enforcement, tests, metrics, and periodic checks. |

## 14. Case study exercise: should customer ID photos be stored?

An e-commerce support team wants to ask all customers to upload an ID photo when reporting "late delivery". The stated reason is to speed up verification and make future disputes easier to handle. Currently the form already includes order ID, authenticated session, and issue type.

### Tasks

1. Describe the **current processing purpose** and the future purpose the team expects.
2. Identify relevant fields and alternatives to collecting ID photos.
3. List items to document on sensitivity, applicable basis/conditions, and risks.
4. Propose a conditional approval or rejection; specify participating roles.
5. Suppose an approved special verification flow exists: how must temporary uploads, logs, copies, and retention be governed?

### Suggested solution

**Step 1 – Separate the two purposes.** The current purpose is identifying the order and handling late delivery. "Possible future disputes" must be concretized into specific scenarios and obligations, rather than used as a blanket excuse to collect IDs from every customer.

**Step 2 – Minimize.** For routine flows, order ID and authenticated session may suffice to verify submission authority. If extra verification is needed, design a separate branch with clear triggers instead of forcing everyone to upload photos.

**Step 3 – Assess and record evidence.** ID photos carry high contextual sensitivity; processing must be evaluated for appropriate basis/conditions under applicable law and policy, authorized viewers, leak impact, retention, and deletion mechanisms. The decision record must reference opinions from accountable roles.

**Step 4 – Illustrative decision.** For "default collection on all late-delivery tickets" lacking proven necessity, the sound pedagogical decision is **reject or require redesign**. The data owner and specialist teams should review a dedicated special-flow proposal if genuinely grounded.

**Step 5 – If a flow is approved.** Uploaded files must use restricted storage, protected transport, avoid logging images or PII filenames, inventory staging and backup copies, set purpose-aligned retention/deletion, and test error, crash, and restore paths. Copy classification must match actual content; never downgrade tiers just because files enter test environments.

### Business-language decision summary template

~~~text
Decision: REJECT_CURRENT_DESIGN
Scope: Routine late-delivery report form
Reason: ID photos are not demonstrated to be necessary data.
Alternative: Use order ID + authenticated session; case-specific extra
             verification via a separately governed workflow and review.
Owner: Support operations data owner
Required review: Privacy/legal and security when proposing new flow
Implementation: Remove upload field from routine form and API.
Verification: Tests rejecting excess fields; logs exclude images or
              bodies containing sensitive content.
Review trigger: Change in purpose, obligations, or verification flow.
~~~

This is a simulated exercise; role names and conclusions must be verified against actual systems and regulations when applied.

## 15. Self-assessment checklist

- Does the decision have clear **identity, version, scope, status, and timestamps**?
- Is processing purpose described with **concrete outputs**, separating initial and new purposes?
- Are **applicable basis/conditions and evaluation evidence** recorded rather than generic basis labels?
- Is **necessity** explained per field or data group, having considered lower-data options?
- Is classification based on **content, impact, and linkability**, including derived data?
- Are recipients, systems, environments, access rights, masking, and logging clearly bounded?
- Do retention, deletion, backups, export files, and test data have **owners, policies, and handling paths**?
- Are **proposer, reviewer, and approver** properly authorized alongside approval conditions?
- Are there references to **configs, code, schemas, tests, or metrics** verifying enforcement?
- When purpose, fields, partners, or duties change, are **review triggers, revocation, and version history** present?
- Is the decision record itself protected and minimized, avoiding real personal data/secrets?

**Expected learning outcome:** learners can create a self-explanatory decision record for collecting, classifying, reusing, or sharing data; distinguish purpose from processing basis and evaluation evidence; document accountability, minimization options, protection levels, retention, and deletion; and map decisions into testable technical controls and lifecycle review mechanisms.
