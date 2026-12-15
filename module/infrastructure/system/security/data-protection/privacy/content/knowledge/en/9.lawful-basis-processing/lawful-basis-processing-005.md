# Processing for Legitimate Interests

> **Chapter:** Lawful Basis for Processing  
> **Topic:** When personal data processing can rely on legitimate interests, how to evaluate the interest, necessity, and individual rights, along with requirements for transparency, data minimization, sharing, retention, deletion, and risk governance.
>
> **Legal scope:** This lesson uses the **legitimate interests** basis under **Article 6(1)(f) of the European Union's GDPR** as a structured example. **Do not mechanically apply** this basis to Vietnam or other jurisdictions. Vietnamese law has its own system of processing conditions, compared in Section 3.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why **"the organization has an interest"** does not mean **"it is permitted to process personal data."**
2. Distinguish the **legitimate interests basis** from consent, contract performance, legal obligation, vital interests, and public task in legal systems that provide these bases.
3. Conduct a **Legitimate Interests Assessment (LIA)** across three cumulative conditions: legitimate interest, necessity, and balancing against individual rights/interests.
4. Identify differences between **GDPR Article 6(1)(f)** and **cases of processing without consent under Article 19 of Vietnam's Personal Data Protection Law No. 91/2025/QH15**.
5. Translate assessment results into **Privacy by Design** requirements, data minimization, transparent notices, the right to object, sharing restrictions, and retention/deletion management.
6. Recognize when to additionally consider **PIA/DPIA**, conditions for sensitive data, marketing/cookie rules, vendors, and data transfers.
7. Evaluate a software system scenario and justify with evidence why a processing activity should be conditionally approved, redesigned, or halted.

## 1. Opening Problem: "We Need Data to Protect the Service"

An online learning platform detects a surge of suspicious logins. The security team proposes storing login signals, IP addresses, timestamps, and risk check results to detect attacks. Simultaneously, the marketing team wants to use that exact login history to predict when learners are likely to purchase courses and send personalized ads.

Both teams could say the processing brings **benefits to the business**. Yet the two proposals differ starkly:

- **Detecting account abuse:** may serve a concrete interest in protecting learners and systems, with data scope demonstrated as necessary.
- **Marketing from security logs:** a new purpose, far less predictable to learners, creating deep behavioral tracking capabilities and potentially requiring different processing conditions.

One cannot conclude the first proposal is always valid or the second is always prohibited without knowing applicable law, data granularity, retention, context, and safeguards. Nor can one conclude merely from **HTTPS being enabled**, **the database being encrypted**, or **the user having an account**.

> **Principle:** An organization's legitimate interest is one factor to consider; the rights, freedoms, and interests of individuals must also be protected. A lawful basis is valid only when **all conditions of applicable law** are satisfied before processing begins.

Responsible design starts with asking "Is processing this personal data necessary to achieve the purpose?" before asking "Which table should we store it in?"

## 2. What Does "Legitimate Interests" Mean?

In the GDPR context, **legitimate interests** is one of the bases permitting a controller to process personal data under Article 6(1)(f), when processing is **necessary for the purposes of the legitimate interests pursued by the controller or by a third party**, except where such interests are overridden by the interests or fundamental rights and freedoms of the data subject.

The invoked interest must be **lawful, specific, present, and real**, capable of clear articulation—never a vague wish or unlawful activity. This interest may be commercial, security-related, operational, or protective of users, depending on context. However, **no interest is automatically approved** merely because it is common in business.

Examples of **candidates for assessment**, not default permissions:

| Stated Interest | Specifically Articulated Purpose | What Still Must Be Proven |
| --- | --- | --- |
| Fraud detection | Analyze anomalous login attempts to block account takeover | Which data is genuinely needed, how long retained, impact, and mitigation measures. |
| System protection | Store minimal signals to investigate API attack behavior | Log scope, viewer permissions, data types, reuse boundaries. |
| Service operations | Analyze lesson loading failures to reduce downtime | Can less-identifiable statistics be used instead? |
| Protecting third-party rights | Investigate a concrete abuse complaint | Is there factual evidence, necessary scope, retention limits, and applicable law? |
| Marketing | Send relevant course recommendations | Alignment with expectations, e-communications rules, right to object, and processing conditions? |
| Feature development | Review usage patterns to improve product navigation | Is individual-level history needed, or just screen-level totals? |

Never write "business interest" into a config and assume processing is valid. Document the **exact activity**, **interest protected**, **beneficiary**, **necessary data**, and **consequences for individuals**.

## 3. Legal Scope: GDPR and Vietnam Do Not Use the Same Formula

### 3.1. When GDPR Applies

GDPR Article 6(1) provides six bases for processing personal data, including **legitimate interests** at point (f). Article 6(1)(f) requires three cumulative conditions simultaneously: **there is a legitimate interest; processing is necessary; and the individual's rights and freedoms do not override that interest**.

An important caveat: **public authorities cannot rely on point (f) in the performance of their tasks**; processing for a public task must be assessed under another appropriate basis. Furthermore, special category data under GDPR may require satisfying **additional conditions under Article 9**, not merely Article 6(1)(f).

**GDPR has other bases.** One should not "switch" from an unfulfilled basis to legitimate interests merely for implementation convenience. The basis must be selected and documented appropriately for the purpose, context, and data **before processing**. At the same time, legitimate interests is not merely a "last resort" used when no other option remains.

### 3.2. When Vietnamese Law Applies

**Personal Data Protection Law No. 91/2025/QH15**, effective **01/01/2026**, regulates consent and **cases of processing without consent**.

Specifically, **Article 19** enumerates concrete groups of cases, including necessity to protect specified rights/interests under statutorily defined circumstances, handling emergency situations or preventing violations, performing certain state functions, performing data subject agreements, and other cases prescribed by law. For the branch protecting rights/interests against infringing acts in point a, clause 1, the law requires **substantiating the applicable case**.

**Do not equate** the phrase "legitimate interest" in a specific scenario of Article 19 with the broader **legitimate interests** basis of GDPR Article 6(1)(f). For example, an organization saying "advertising increases revenue" does not prove it falls under a non-consent exception in Vietnam.

A service serving both Vietnamese and European users may need to evaluate multiple legal regimes concurrently. Legal/Privacy teams must determine scope of applicability, data types, specific bases or exceptions, notice contents, substantiation requirements, and rights workflows. **A GDPR LIA template does not replace a Vietnamese legal assessment.**

### 3.3. Comparison Table for Learning Purposes

| Aspect | GDPR Article 6(1)(f) | Vietnam PDPL No. 91/2025/QH15 |
| --- | --- | --- |
| Approach | "Legitimate interests" basis with three cumulative conditions. | Consent under Article 9 and specifically prescribed non-consent cases, including Article 19. |
| Business interests | Can be evaluated if lawful, necessary, and passes balancing test. | No general right inferred from "the business has an interest"; must identify a legally permitted case. |
| Role of interest assessment | LIA documents interest, necessity, and balancing under GDPR. | Must substantiate conditions of the specific exception and apply governance/oversight under Vietnamese law; LIA can only assist internal analysis. |
| Individual rights | E.g., right to object under GDPR Article 21. | Rights and execution conditions are governed by Vietnamese law and related regulations. |
| Deployment conclusion | Must meet all GDPR conditions and related specialized laws. | Must meet corresponding Vietnamese regulations and extra obligations; do not reuse GDPR conclusions verbatim. |

The remainder of this lesson introduces the **GDPR LIA methodology** as a structured analytical skill, while noting what must be re-verified when deploying in other jurisdictions.

## 4. Three Cumulative Conditions of Legitimate Interests

Under the GDPR Article 6(1)(f) approach and European Data Protection Board (EDPB) guidance, all three conditions must be satisfied:

1. **Purpose test:** Is there a clear, present, real legitimate interest pursued by the controller or a third party?
2. **Necessity test:** Is processing this data in this manner genuinely necessary to achieve that interest; is there a less intrusive solution that is reasonably equally effective?
3. **Balancing test:** Are the controller's/third party's interests overridden by the individual's interests, rights, and freedoms, especially where the data subject is a child?

Never proceed to step 3 if step 1 or 2 fails. There is no automated arithmetic formula saying "revenue score greater than risk score means permitted."

~~~mermaid
flowchart TD
  A["Proposed personal data processing"] --> J{"Does applicable law have a suitable<br/>legitimate interests basis?"}
  J -->|"No / undetermined"| L["Verify basis or exception<br/>under applicable law"]
  J -->|"Yes"| P{"1. Lawful, specific,<br/>present interest?"}
  P -->|"No"| X["Do not rely on this basis"]
  P -->|"Yes"| N{"2. Processing personal data<br/>genuinely necessary?"}
  N -->|"No"| R["Use a less<br/>intrusive option"]
  N -->|"Yes"| B{"3. Do individual rights and interests<br/>override it?"}
  B -->|"Yes"| X
  B -->|"Insufficient info"| V["Reassess / redesign,<br/>consult specialists"]
  B -->|"No, after assessment"| C["Record LIA; check transparency,<br/>rights, security, retention, other laws"]
  C --> D["Deploy with controls,<br/>monitor, and reassess"]
~~~

The diagram depicts the decision flow **when GDPR applies**. "No" branches do not automatically authorize picking an alternative basis; any other basis must be verified independently.

## 5. Step 1 — Purpose Test: Is the Stated Interest Truly Legitimate?

### 5.1. Naming the Interest Properly

Describe the interest with verifiable statements:

- **Too broad:** "Protect company operations."
- **More specific:** "Detect anomalous failed login sequences to prevent learner account takeover."
- **Too broad:** "Optimize business."
- **More specific:** "Measure error rates during course enrollment confirmation to reduce lost registrations from app bugs."

An interest must be **present, real, and lawful**, not a hypothetical assumption that it might be useful someday. State who benefits: learners, the service, the controller, a third party, or the public.

### 5.2. Distinguishing Interest, Purpose, and Processing

| Element | Example |
| --- | --- |
| **Interest** | Protecting learner accounts from unauthorized logins. |
| **Processing purpose** | Detecting anomalous automated login signs to proactively lock/challenge suspicious sessions. |
| **Processing operation** | Collecting event type, timestamp, source address, account ID; computing risk signals within a bounded window. |
| **Result used** | Raising alerts or requiring step-up authentication per evaluated thresholds. |

One interest can be pursued in multiple ways. It is the concrete implementation that undergoes necessity and balancing checks.

### 5.3. Questions Required in Documentation

- Is this interest lawful under relevant legislation?
- Is there evidence of a current need (incidents, operational requirements, measurement criteria)?
- Does the interest relate directly to the proposed processing activity?
- If it is a **third party's** interest, who is that party and what clear basis exists for them to receive the data?
- Is the purpose stated specifically enough for individuals to understand?
- Is it concealing secondary purposes like advertising, model training, or partner sharing?

If this step fails, do not open a pipeline merely because the requester has technical permission to query data.

## 6. Step 2 — Necessity Test: Is This Data Truly Necessary?

**Necessary** is stricter than "useful," "convenient," or "might help a bit." Compare the purpose against **less intrusive options that still achieve the interest reasonably effectively**.

### 6.1. Three Layers of Necessity

1. **Is processing personal data needed at all?** Would group-level statistics, synthetic data, or non-identifying rules suffice?
2. **Is each specific field needed?** Do we really need email, IP, location history, device ID, millisecond timestamps, etc.?
3. **Are this scope, frequency, and retention duration needed?** Do we need continuous collection, multi-service sharing, or 24-month retention?

Example: the system needs to detect password-guessing attacks:

| Option | Preliminary Assessment |
| --- | --- |
| Store every request body, token, password, and user journey | Overbroad, creates new risks; necessity for purpose unproven. |
| Use failure counts per session/account and source signals within a bounded window | Potentially more suitable; still must check granularity and retention limit. |
| Store only system-wide total failure counts | Less granular, yet may fail to detect account-targeted attacks; test effectiveness. |
| Analyze at gateway and send only minimal alerts to operations | Can reduce detailed data flowing across multiple services. |

If a less intrusive measure is reasonably equally effective, prioritize it. Legitimate interests cannot justify an over-collecting design.

### 6.2. Technical Constraints Must Still Be Weighed

High granularity is sometimes needed for fraud investigation, dispute resolution, or security recovery. In those cases, bound scope via **dedicated permissions, reasonably short retention, store partitioning, access limits, proper logging, and re-evaluation**.

"So it can be used later" is insufficient to hold all data indefinitely. If the purpose expands, a fresh assessment under applicable rules is required.

## 7. Step 3 — Balancing Test: Balancing Individual Rights and Interests

This is the step most often done superficially. One cannot simply take **organizational benefit** minus **compliance cost**. The focus is **impact on the data subject's rights, freedoms, and interests** when processing runs exactly as designed.

### 7.1. Factors to Consider

| Factor | Assessment Question |
| --- | --- |
| **Nature of data** | Direct/indirect identifiers, behavioral, financial, health, location, sensitive, or derived data? |
| **Source and collection context** | For what purpose did users actively provide it? What is their relationship with the organization? |
| **Reasonable expectations** | In that context, can users reasonably foresee this processing? |
| **Scale and intrusiveness** | Event-based or continuous; raw or aggregated; few or many people; combining multiple sources? |
| **Impact when used as designed** | Could it cause excessive tracking, harmful targeting, misjudgment, discrimination, or denied opportunities? |
| **Affected individuals** | Are children or vulnerable groups involved? Is there a power imbalance hindering individual control? |
| **Recipients and usage conditions** | Are internal access opened, data sent to processors/partners, regions shifted, or data reused? |
| **Additional safeguards** | Are minimization, retention limits, purpose separation, encryption, access controls, transparency, objection rights, and error correction in place? |

**Reasonable expectations do not mean "the user read a 40-page policy."** Look at actual context: would a learner using an app to finish lessons reasonably expect reading history to be used for credit scoring or sold to advertisers?

### 7.2. Assessing Consequences from the Affected Person's Perspective

For example, a suspicious access detector may temporarily require step-up authentication. One must weigh false positives locking out learners, appeal/unlock channels, signal accuracy, and trace retention.

A model predicting "learners at risk of dropping out" may aid advisors, yet if used to deny scholarships or attach lasting labels, its impact differs dramatically. **Same data, same model, different downstream use can yield a completely different balancing outcome.**

### 7.3. Mitigations Do Not Legitimize Every Scenario

Encryption, RBAC, and logging reduce exposure or abuse risks. They **do not eliminate the impact of the organization itself collecting and using data for an improper purpose**. Some activities must be narrowed in scope or abandoned even when technically secure.

### 7.4. Post-Balancing Conclusions

An LIA may conclude:

- **Conditionally passed after mitigations:** must document mandatory controls and owners.
- **Inconclusive:** missing information on data, context, children, consequences, or vendors.
- **Failed:** individual rights/interests override; do not rely on this basis to process under the proposed design.

Do not turn an LIA into a scoring rubric where one person sets arbitrary thresholds to force a default "PASS."

## 8. End-to-End LIA Example: Anomalous Login Prevention Logs

Suppose `Account Service` wants to store login signals to detect credential stuffing and account takeover. This section **illustrates how to document when GDPR applies**, not an actual legal approval.

### 8.1. Activity Description

| Field | Illustrative Description |
| --- | --- |
| Purpose | Detect and prevent anomalous login sequences to protect learner accounts. |
| Invoked interest | Reduce account takeover and harm to users/systems. |
| Data subjects | Learners, sign-in users; may include younger users if the service serves them. |
| Planned data | Account ID, event type, necessary timestamp, IP/device signals proven necessary. |
| Processing location | Authentication gateway and dedicated fraud detection system with isolated permissions. |
| Outputs | Risk signals, alerts, or step-up authentication prompts. |
| Recipients | Authorized security staff/services only; external vendors only if assessed. |
| Retention | Specific duration set by investigation purpose and appropriate obligations; never indefinite by default. |

### 8.2. The Three Tests

**Purpose test:** protecting accounts is a specific goal. Must substantiate real threat and show processing targets that threat.

**Necessity test:** first try rate limiting, per-session counts, failure signals, and tight time windows. If IP or device signals are needed to catch distributed attacks, document rationale per field, coarsening options, and retention window. Never log passwords, tokens, or full request bodies.

**Balancing test:** logs could be used for activity surveillance; false alerts could wrongly lock out learners. Mitigate via restricted access, defined retention, account recovery channels, false-positive monitoring, zero use for ads, and transparent notice.

### 8.3. Conditions Embedded in Design

- Ingest only events needed for abuse detection; never export security logs to marketing.
- Store detailed signals in a dedicated store separate from product analytics.
- Set retention per defined purpose, owner, and cleanup mechanism.
- Audit all consumers of the topic/log, including retries, DLQs, APM, and processors.
- Explain processing, rights, and contact methods per applicable legal requirements.
- Maintain a workflow to handle objection/restriction where applicable, with safeguards against weakening essential defenses uncontrollably.
- Reassess if adding location signals, biometrics, detailed behavior, vendors, or new scoring models.

**Sample outcome:** "May continue evaluation on an LIA basis when GDPR applies, subject to demonstrating necessity, balancing, and completing controls." This **does not** conclude a concrete project already has a lawful basis.

## 9. Easily Misunderstood Scenarios

### 9.1. "Fraud Prevention" Is Not a License to Log Everything

Reducing fraud can be a legitimate interest, yet it does not mean collecting continuous GPS, every clickstream, or private message contents. Identify the **fraud type**, **signals genuinely aiding detection**, and **least intrusive level**.

### 9.2. "Product Improvement" Must Be Articulated as Concrete Activities

There is a difference between "counting video load errors by device" and "building detailed behavioral profiles to measure each person's attention span." The latter introduces higher surveillance and inference risks requiring separate assessment.

### 9.3. Direct Marketing Has Dedicated Rules

In the GDPR context, legitimate interests **may be considered** for certain direct marketing activities, yet is not automatically valid. One must verify necessity, balancing, expectations, data sources, and sector laws like e-communications/cookie rules where applicable.

Under **GDPR Article 21(2)–(3)**, when an individual objects to processing for **direct marketing**, their personal data **shall no longer be processed for such purposes**, including related profiling. This is a specific rule distinct from objecting to certain other activities under Article 21(1).

Accordingly, a marketing pipeline cannot simply store "has LIA" and ignore suppression lists, opt-out mechanisms, receiving vendors, and other choices mandated by sector rules.

### 9.4. Children's Data and Vulnerable Groups

Balancing under GDPR Article 6(1)(f) must pay particular attention to **children**. In learning apps for children, measuring behavior, inferring ability, ranking, or marketing can affect them more severely than adult users. Designs must minimize data, restrict profiling, and verify supplemental legal conditions.

### 9.5. Sensitive Data and Automated Decisions

If data falls into special categories under GDPR, **Article 9 imposes separate conditions** beyond an Article 6 basis. Relying on legitimate interests alone is insufficient to process health data, biometric data for uniquely identifying a person, and legally specified categories.

When data drives automated decisions producing legal or similarly significant effects, review dedicated rules such as GDPR Article 22 where applicable, alongside data quality, explainability, and rights execution.

### 9.6. Third-Party Interests

Article 6(1)(f) can reference a third party's interest, yet that does not permit transferring data to any interested partner. Must identify **who the third party is, what the interest is, why data is needed, individual impact, and dedicated sharing/transfer requirements**.

## 10. Transparency and the Right to Object

If GDPR applies and the controller relies on Article 6(1)(f), users must be provided appropriate information on the **legitimate interests pursued**, alongside purposes, data categories, and other mandatory details under applicable conditions.

### 10.1. Notices Must Be Meaningful

**Too vague:** "We process data under legitimate interests to improve our services."

**Clearer:** "We use failed login events, timestamps, and necessary source signals to detect suspicious access, protect accounts, and investigate incidents. Data is accessible only to authorized security personnel and retained for the defined period for this purpose."

Actual disclosures must match implementation, applied basis, and legally mandated details. Never place a generic notice in the UI as a substitute for an LIA.

### 10.2. Right to Object Under GDPR

Under **GDPR Article 21(1)**, where processing relies on Article 6(1)(f), the data subject has the right to object on grounds relating to their particular situation; the controller must stop processing unless demonstrating compelling legitimate grounds overriding the individual's rights/interests or for establishing, exercising, or defending legal claims.

Under **Article 21(2)–(3)**, objecting to **direct marketing** carries a stronger mechanism: once objected, processing for that marketing purpose stops unconditionally. The right to object must be clearly brought to attention per rules, and systems must enforce it across relevant flows.

**Do not conflate** the GDPR right to object with the right to withdraw consent. They are two distinct mechanisms tied to different bases and handling conditions.

### 10.3. Software Workflow

~~~mermaid
sequenceDiagram
  participant U as User
  participant P as Privacy Request Service
  participant D as Data Owner
  participant S as Security/Operations
  participant V as Relevant Processors
  U->>P: Objects to processing and states context if needed
  P->>P: Verify, classify purpose and lawful basis
  P->>D: Determine objection type and data scope
  D->>S: Check legal conditions, rights, and exceptions
  alt Direct marketing within GDPR scope
    D->>V: Halt processing for marketing purpose
    D->>D: Stop jobs and restrict use for marketing
  else Objection to point (f) processing in another context
    D->>D: Assess compelling grounds or legal claims
    D->>V: Sync outcome and appropriate measures
  end
  D-->>P: Outcome, rationale, and applicable exceptions
  P-->>U: Respond per workflow and applicable timelines
~~~

The diagram is illustrative and does not mean every request forces full account deletion. One piece of information may serve multiple purposes with distinct bases; stopping one purpose requires controlling corresponding data and evaluating retention for independent purposes, if any.

## 11. From LIA to Privacy by Design

An LIA is a **decision record**, while the system must enforce approved boundaries via architecture, code, and operations.

### 11.1. Controls by Purpose, Not Just by Table

~~~mermaid
flowchart LR
    U["Learner"] --> GW["API Gateway"]
    GW --> ACC["Account Service"]
    ACC --> DB[("Accounts / required data")]
    ACC --> SEC["Security Event Processor"]
    SEC --> LOG[("Security signal store<br/>isolated permissions / TTL")]
    ACC --> ANA["Analytics Processor<br/>reduced fields"]
    ANA --> WH[("Aggregate reporting store")]
    ACC -. "Not automatically allowed" .-> MKT["Marketing Processor"]
    PR["Privacy Controls<br/>purpose / rights / LIA"] --> SEC
    PR --> ANA
    PR --> MKT
    DEL["Data Subject Request Workflow"] --> LOG
    DEL --> WH
    DEL --> DB
~~~

A service holding database read access for operational duties **does not automatically have the right** to reuse data for marketing, model training, or partner disclosures. Data maps must document flows, purposes, fields, and recipients.

### 11.2. Testable Design Requirements

| Layer | Suggested Control | Test Evidence |
| --- | --- | --- |
| Product | Clear purpose; defined fields/features; proper notices | Acceptance criteria, approved notice text |
| Data contract | Field allowlist per purpose, classify IDs/sensitive data | Schema review, payload checks |
| Backend | Authorization by service identity and task; server-side resource checks | Authorization and cross-access tests |
| Event bus | Approved consumers; avoid broadcasting full profiles; topic/DLQ TTLs | Consumer inventory, config, and operational logs |
| Observability | Never log tokens, passwords, sensitive request bodies; restrict access | Sample log inspection and config |
| Analytics | Reduce granularity, proper grouping, restrict raw exports | Filter tests, CSV exports, and inference checks |
| Vendors | Limit payloads, purposes, retention, processing regions, data rights | Vendor records, contracts, and safeguard assessments |
| Retention | Expiry per store/purpose; clean caches, logs, warehouses, backups | Deletion job reports, restore reconciliation |
| Rights | Intake, classify, execute, and respond to requests | Execution outcomes across services/recipients |

### 11.3. Sample Processing Activity Metadata

~~~yaml
processing_activity: suspicious_login_detection
controller_owner: security_product_owner
applicable_jurisdictions:
  - requires_legal_review

data_subjects:
  - account_holders

data_elements:
  - account_reference
  - failed_login_event_type
  - required_event_timestamp
  - security_relevant_source_signal

purpose: detect_and_prevent_account_takeover
legal_basis:
  gdpr_candidate: legitimate_interests_article_6_1_f
  gdpr_lia_reference: pending_approved_assessment
  vietnam_basis: separately_assess_applicable_law
  additional_laws: check_as_applicable

necessity:
  field_level_review: required
  less_intrusive_alternatives: document_and_test
  disallowed_fields:
    - raw_password
    - authentication_token
    - unrelated_learning_history

balancing:
  reasonable_expectations: assess
  vulnerable_subjects: assess
  harms_and_safeguards: document

sharing:
  authorized_recipients:
    - security_incident_team
  external_processor: requires_separate_review

retention:
  security_event_policy: approved_policy_required
  backups_and_derived_copies: inventory_and_control

data_subject_rights:
  objection_intake: required_if_applicable
  disposition: assess_and_record

governance:
  approver: privacy_and_accountable_owner
  review_triggers:
    - new_data_field
    - new_consumer
    - new_purpose
    - new_vendor
    - longer_retention
    - changed_risk_profile
~~~

This is a **design documentation template**, not an automated validator of legal basis. Values like `pending_approved_assessment` and `approved_policy_required` require real documentation and decisions prior to deployment.

### 11.4. Control Pseudocode

~~~text
function processSecuritySignal(request, data):
    requireAuthenticatedService(request.caller)
    requireAuthorizedPurpose(request.caller, "account_security")

    policy = getApprovedProcessingPolicy("suspicious_login_detection")
    if policy is missing or expired:
        return DENY_AND_ESCALATE

    if not processingConditionsAllow(data.subject, policy):
        return DENY_AND_ESCALATE

    signal = selectOnlyApprovedFields(data, policy)
    recordSecurityEvent(signal, policy.retentionRule)
    return OK
~~~

The pseudocode only illustrates principles. Client-supplied `purpose` must never be trusted blindly; it must bind to service identity, workflows, real permissions, and approved records. Nor can a lawful basis be evaluated by a single boolean flag.

## 12. Retention and Deletion: What When the Interest Ends?

An assessed interest does not justify keeping data indefinitely. For each processing activity, specify:

1. **Retention start event:** when and why data is created.
2. **Active purpose served:** the concrete protection or operational activity.
3. **End criteria/duration:** conditions proving data is no longer needed.
4. **Valid exceptions:** statutory retention duties or legal claims to resolve, with limited scope.
5. **Deletion/anonymization targets:** DBs, logs, caches, queues, DLQs, analytics, search, exports, backups, and processors.
6. **Processing evidence:** job outcomes, errors, retries, and rationale for retained parts.

For example, event history for anomalous login investigation may have its own approved retention limit; aggregate dashboards do not need to copy that full history. When a need to extend duration emerges, reassess purpose, necessity, and impact.

**Soft delete** only marks status and usually does not resolve storage termination. Backups may carry different expiry cycles than live records; when restoring from old snapshots, reconcile to avoid accidentally re-introducing validly deleted or restricted data into production flows.

## 13. An LIA Does Not Replace a DPIA/PIA or Other Legal Reviews

An **LIA** answers a narrow question: in the GDPR context, are the three conditions to use the **legitimate interests** basis satisfied?

A **PIA/DPIA** examines broader processing impact on individuals, necessity/proportionality, and risk mitigations; a **DPIA may be mandatory** in high-risk scenarios under applicable law. A solid LIA can feed into a DPIA, yet **passing an LIA does not mean passing a DPIA or skipping a DPIA**.

| Check | Question | Outcome |
| --- | --- | --- |
| **Lawful basis assessment** | Is there an appropriate legal condition for the activity? | Clear, documented basis/exception. |
| **GDPR LIA** | Are interest, necessity, and balancing met? | Three-test conclusion and mandatory safeguards. |
| **PIA / DPIA** | What are the consequences of the full activity for individuals? Is risk high? | Impact mitigations, residual risk, and accountability. |
| **Security threat modeling** | What incidents could hackers, insiders, auth bugs, or outages cause? | Auth, encryption, access, and response controls. |
| **Sharing / transfer review** | Do recipients, locations, and laws allow it or require conditions? | Scope, contracts, safeguards, and extra obligations. |

A large-scale learner behavioral profiling project may pass technical security checks yet still require deep assessment of expectations, consequences, accuracy, and individual rights. If residual risks remain high, the solution may be reducing scope, redesigning, or not deploying.

## 14. What Should a Complete Assessment Record Document?

A useful **LIA record** for engineers, Product, and future reviewers can include:

| Section | Contents to Record |
| --- | --- |
| ID and version | Activity ID, date, changelog description, and owner. |
| Legal scope | Which jurisdictions apply, why Article 6(1)(f) or another basis may be considered. |
| Interest | Specific purpose; whose interest; evidence of present need. |
| Processing activity | Sources, data categories, data subjects, transformation techniques, outputs, and recipients. |
| Necessity | Rationale per field and frequency; compared less intrusive options, test results. |
| Balancing | Reasonable expectations, subject characteristics, impacts, rights, freedoms, risk mitigations. |
| Sensitive data / children | Additional conditions and specialized analysis if relevant. |
| Transparency and rights | Notice content, objection intake channel, execution workflow, and applicable timelines. |
| Sharing and storage | Every service, vendor, copy, processing region, retention, deletion mechanism. |
| Conclusion | Whether the three conditions pass; tasks required before launch; residual risk. |
| Approval | Accountable owner, Privacy/Legal input, and monitoring conditions. |
| Review triggers | New purpose, new fields, higher granularity, children's data, new vendor, longer retention. |

**Sample decision wording:** "Deploy suspicious login detection flow only after restricting data to failed events and necessary source signals, isolating from marketing, setting retention, and completing LIA/applicable law reviews. Any change to purpose, granularity, or recipients requires reassessment."

Do not treat the sample wording above as real system approval; records must be filled out and confirmed by accountable persons.

## 15. Anti-Patterns: Misconceptions to Avoid

| Misconception | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| "Any business interest counts as legitimate interests." | Interest must be lawful, specific, necessary, and pass balancing. | Write a full LIA under applicable law. |
| "User did not object, so they consented." | Silence does not create consent; the right to object is a separate mechanism. | Determine a proper basis and fulfill transparency/rights obligations. |
| "Encrypting data is enough." | Security does not prove purpose or necessity. | Review every field, duration, recipient, and impact. |
| "No LIA needed if the goal is fraud prevention." | No ordinary purpose passes the three tests automatically. | Assess fraud type, lower-data measures, and consequences. |
| "An LIA works in every country." | Lawful basis systems vary. | Determine applicable law, especially distinguishing GDPR and Vietnam. |
| "With an LIA, no need to tell users anything." | Notice duties, right to object, and sector laws still apply. | Design UI notices, request channels, and real controls. |
| "LIA for the whole database; use for any purpose." | Assessment must bind to specific activity, purpose, and processing level. | Document per flow and review upon purpose changes. |
| "Allowed to process security logs means allowed for marketing." | Purpose and impact change substantially. | Segregate flows; run fresh assessment before reuse. |
| "Hashed data is no longer personal data." | Hashes can still link or reveal identity. | Assess re-identification likelihood in context. |
| "Children's data balances the same as adults'." | Children carry dedicated protections and heightened weight on rights. | Assess vulnerable groups and restrict processing. |
| "As long as law allows it, no retention needed." | Valid basis does not remove storage limitation. | Maintain retention and copy deletion policies. |

## 16. Case Study Exercise: Three Purposes, One Dataset

**Context:** A course management platform already collects `account_id`, `login_at`, `ip_source`, `lesson_progress`, and `email` for operational features. Product proposes three new flows:

- **Flow A:** Detect anomalous logins to curb account takeover, based on failed events in a short window.
- **Flow B:** Email ads for partner courses triggered by each learner login.
- **Flow C:** Publish monthly login error rates by device group, needing no individual-level info.

### 16.1. Questions for Learners

1. What are the **interest** and **specific purpose** of each flow?
2. In a GDPR context, which flow can be **brought forward for evaluation** under Article 6(1)(f)? Does any flow pass automatically?
3. Why can Flow B not automatically piggyback on Flow A's security interest?
4. Can Flow C be computed from less-identifying signals? Is there a re-identification risk via small cohorts?
5. If a learner objects to direct marketing under GDPR Article 21, which targets must the system handle?
6. If deployed in Vietnam, why can a GDPR LIA not substitute for an assessment under Article 19 of the PDPL?
7. Which scenarios trigger an impact assessment and reviews of children's data, external vendors, and logs/backups?
8. If the team wants to keep raw logs for two years, what must be demonstrated regarding necessity, balancing, purpose, and retention?

### 16.2. Suggested Solutions

**Flow A:** Anti-account-takeover purpose is specific and a candidate for legitimate interests evaluation when GDPR applies. Must prove necessity per field, false-lockout harm, rights, notices, and retention limits. In Vietnam, review Vietnamese statutory conditions rather than inferring from an LIA.

**Flow B:** Marketing purpose differs from account protection; learners likely do not expect IP/login timestamps to trigger ad targeting. Must assess basis, context, necessity, sector laws, and rights. When an individual objects to direct marketing within GDPR scope, halt processing for that purpose, coordinating with relevant vendors.

**Flow C:** Can aggregate failure counts per month in a controlled zone and output aggregate reports, restricting individual records at the destination. However, small cell counts or multiple filters can leak info; verify re-identification risk and appropriate processing conditions.

**Data flows to map:** Account/Login Service, Gateway, logs/traces, Security Analytics, Event Broker, DLQ, Marketing Service, email provider, dashboards, warehouses, backups, and CSV exports. Bind each destination to its purpose and retention period.

**Learning conclusion:** There is no "single approval for all flows." Interests, necessity, consequences, and legal conditions must be reviewed **per activity and per purpose**.

## 17. Pre-Deployment Checklist for Processing on Legitimate Interests

### Legal Scope and Interest

- [ ] Identified applicable law and genuinely usable bases/exceptions; **do not assume GDPR applies in Vietnam**.
- [ ] For GDPR, clearly documented legitimate interest, beneficiary, specific purpose, and evidence of present need.
- [ ] Checked whether the activity belongs under another basis or is restricted by rules on public authorities, special data, children, or marketing.
- [ ] Verified e-communications/cookie laws and other conditions if applicable.

### Necessity and Balancing

- [ ] Proved necessity of processing personal data, each field, frequency, and retention duration.
- [ ] Compared less intrusive alternatives: non-collection, aggregation, coarsening, edge processing, or reducing copies.
- [ ] Analyzed reasonable expectations of individuals in the collection context.
- [ ] Checked impacts on children, vulnerable groups, automated decisions, and model bias.
- [ ] Evaluated risk mitigations, residual risk, and three-test LIA conclusions if relying on point (f).

### Systems and Operations

- [ ] Purposes, fields, and recipients reflected in data maps, API/event contracts, and system permissions.
- [ ] Privacy notices accurately reflect processing activities and invoked interests where legally required.
- [ ] Appropriate objection/restriction channels and workflows exist; specifically halt direct marketing after objection where GDPR applies.
- [ ] Retention, deletion/anonymization, and controls over logs, caches, analytics, backups, and processors exist.
- [ ] Evaluated PIA/DPIA and data sharing/transfer obligations if needed.
- [ ] Documented decisions, approvers, release conditions, and reassessment triggers upon changes.

## Legal References and Cross-Checks

- **GDPR — Regulation (EU) 2016/679:** [Articles 5, 6, 9, 13–14, 21, and related articles](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/). Article 6(1)(f) is the legitimate interests basis; Article 21 governs the right to object.
- **European Data Protection Board (EDPB):** [Guidelines 1/2024 on processing of personal data based on Article 6(1)(f) GDPR — version 2.0, updated 10/11/2026](https://www.edpb.europa.eu/documents/guideline/guidelines-12024-on-processing-of-personal-data-based-on-article-61f-gdpr_en). The guidelines emphasize three cumulative conditions, pre-processing assessment, and documentation.
- **Vietnam:** [Personal Data Protection Law No. 91/2025/QH15 — Government Official Gazette](https://congbao.chinhphu.vn/tai-ve-van-ban-so-91-2025-qh15-45578-57730?format=pdf), especially Articles 9 and 19. [Official introduction on cases not requiring consent](https://xaydungchinhsach.chinhphu.vn/cac-truong-hop-xu-ly-du-lieu-ca-nhan-khong-can-su-dong-y-cua-chu-the-du-lieu-119250725163811636.htm).
- Practical application also depends on implementing decrees, sector laws, processing timing, data types, data subjects, and processing locations; verify effective texts and guidance at deployment time.

## Key Takeaways

**"Having a legitimate interest" does not mean "permitted to process personal data."** When GDPR applies, the organization must concurrently prove a **specific legitimate interest, necessity of processing, and a balancing outcome where individual rights/interests do not override**, alongside transparency, rights, and related obligations. In Vietnam, apply the **actual cases and conditions of Vietnamese law**, rather than copying GDPR bases. Sound Privacy by Design translates that assessment into minimal data, purpose-scoped access rights, controlled sharing flows, clear retention/deletion limits, and accountability across the entire personal data lifecycle.
