# Pre-Release Privacy Assessment

> **Chapter:** Privacy by Design  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle: from purpose specification, minimizing collection, transparent notice, and fulfilling data subject rights to governing sharing, retention, deletion, and impact assessment. This lesson focuses on the **pre-release privacy review process before putting new features, data, models, or integrations into live use**.

## Learning Objectives

After this lesson, learners can:

1. Explain what a **privacy release review** is and why it belongs to Privacy by Design rather than a last-minute document sign-off.
2. Identify **changes triggering assessment**, such as collecting new fields, adding new purposes, onboarding SDKs, swapping vendors, deploying inference models, broadening access, or changing retention.
3. Use **data flow maps, purpose registries, recipient matrices, risk classifications, and evidence records** to evaluate each activity prior to release.
4. Check alignment across **legal basis/processing conditions, privacy notices, individual choices, technical controls, and rights-fulfillment workflows**.
5. Write **test cases and release-blocking criteria** for out-of-scope data, cross-user leakage, ineffective choices, ungoverned copies, and unhandled rights requests.
6. Distinguish **verified with evidence**, **risk accepted within proper authority**, and **not ready for release**; organize canary rollouts, rollbacks, monitoring, and post-deployment re-reviews.

## 1. Opening Scenario: Feature Passed QA — Is It Ready for Privacy?

An online learning platform prepares to launch **study-habit lesson recommendations**. Engineering confirms:

- APIs enforce authentication and role authorization.
- UI displays suggestions accurately on test data.
- Page loads fast; zero critical defects in functional QA tests.
- Database uses encryption where configured.
- The feature includes a "Disable suggestions" toggle.

Yet inspecting the data flow reveals:

1. A new SDK automatically sends device IDs and interaction events to an external vendor.
2. Event queues carry payloads containing email, even though the algorithm needs only account ID and lesson status.
3. The model trains on study history — a purpose not clearly disclosed in current notices.
4. Turning the UI switch off changes only a display flag; consumers keep ingesting and processing events.
5. Feature tables and prediction logs lack any defined retention period.
6. When a learner requests deletion, the primary service deletes the profile while leaving caches and warehouses untouched.

**A working feature does not equal privacy readiness.** Pre-release review must ask whether the processing activity has a defined purpose, minimal data, proper conditions, transparent notices, and **genuinely working operational controls**.

The product team may need to **redesign collection**, add tests, or hold off activating a purpose — rather than merely tacking a sentence onto the privacy policy page.

## 2. What Is a Privacy Release Review?

A **privacy pre-release review** is a structured activity verifying privacy risks, obligations, processing conditions, and safeguard readiness **before exposing changes to real users or live data**.

It covers:

- **What changes:** features, purposes, data categories, sources, storage locations, recipients, retention, rights.
- **Who may be affected:** existing users, new users, people outside the system, vulnerable groups.
- **Which conditions apply:** under regulations, contracts, organizational policies, and real risk levels.
- **Which safeguards are deployed:** configs, code, human workflows, vendor contracts.
- **What evidence proves it:** tests, data maps, review outcomes, notices, rights paths.
- **Release decision:** permitted within scope, conditional, held, or blocked.

### 2.1. Not the Same as a Security Review

| Question | Security review | Privacy review |
| --- | --- | --- |
| **Can anyone access without permission?** | Authorization, auth, confidentiality, integrity | Also asks whether data and recipients align with purpose |
| **Is data encrypted?** | Config, key governance, transit and at rest | Encryption does not decide whether data needs collecting or may be used |
| **Are too many fields collected?** | Can enlarge attack surface | Core question on minimization and necessity |
| **What do users know?** | May involve security alerts | Transparent notices, comprehension, contextual choices |
| **How does data reach end of life?** | Secure deletion, backups, and recovery | Retention/erasure rules, individual rights, copies, onward use, recipients |
| **What does a model infer?** | Protecting models and inputs | Impact, accuracy, purpose, rights, and sensitive inference risks |

Both reviews complement each other; **passing security tests does not pass privacy controls**. Conversely, an approved privacy dossier does not prove the API is secure.

### 2.2. Not Just a Checkbox Form

Checking "Has Privacy Policy" does not prove:

- Collected data matches the description.
- Valid basis or processing conditions exist for each purpose.
- Choice toggles actually control collectors and consumers.
- Caches, logs, and copies follow proper lifecycles.
- Live recipients are inventoried and governed.
- Rights requests work end to end.

**A privacy review adds value when it drives design changes and verifiable evidence.**

## 3. Spirit of Privacy by Design and Privacy by Default

**Privacy by Design** means considering privacy from problem discovery, architecture, data selection, implementation, and operations through modifications and decommissioning.

**Privacy by Default** emphasizes evaluating defaults so systems do not process data more broadly than necessary for the specified purpose within applicable conditions. Never default to enabling every tracker simply because users can hunt for a disable toggle.

### 3.1. Three Distinct Checkpoints

| Stage | Question | Expected output |
| --- | --- | --- |
| **Discovery / design** | Do we need that data and purpose? | Drop unneeded features/data; pick lower-risk designs |
| **Pre-release** | Are conditions, controls, and evidence met? | Scoped go/no-go decision with rationale and owner |
| **Post-release** | Do live data and usage match what was approved? | Monitor, remediate, catch purpose/flow drift |

A pre-release review **cannot fully salvage bad initial design**. Once pipelines spread data across many systems, refactoring is far harder than choosing clean schemas upfront.

### 3.2. Privacy Review as a Continuous Loop

~~~~mermaid
flowchart LR
    A[Idea and purpose] --> B[Data map and impact assessment]
    B --> C[Minimal and default design]
    C --> D[Implement controls]
    D --> E[Pre-release privacy gate]
    E --> F{Meets scoped conditions?}
    F -->|Not yet| G[Fix design / evidence / workflow]
    G --> D
    F -->|Yes| H[Controlled release]
    H --> I[Monitor and feedback]
    I --> A
~~~~

**Note:** This diagram does not mean projects pass the gate only once. Adding new purposes, data sources, recipients, or models can trigger re-evaluation even without major software version bumps.

## 4. Which Changes Must Trigger a Review?

Not every CSS tweak needs the same ceremony as launching a high-impact inference engine. Establish **change triage based on privacy signals**.

### 4.1. Trigger Signals

| Change | Why review is needed | Example |
| --- | --- | --- |
| **Collecting new fields** | Alters necessity, notices, rights, and risk | Adding DOB, location, health details |
| **New data source** | Alters expectations and provenance | Syncing profiles from a partner |
| **New processing purpose** | May not share conditions with old purpose | Using study progress for ads |
| **Linking datasets** | Increases identifiability/inference power | Joining learning events with device data |
| **New model or decision logic** | Generates new labels, predictions, or effects | Scoring dropout risk |
| **New recipient / SDK** | Introduces new destinations and sharing rules | Email services, analytics, AI tools |
| **Moving processing region** | Can shift transfer obligations and risks | Switching cloud regions or subprocessors |
| **New role / access scope** | Changes who views and uses data | Letting advisors view inferred scores |
| **New retention, backup, export** | Data lingers longer or moves elsewhere | Adding long-term event archives |
| **Changing defaults / consent** | Affects user autonomy and legal basis | Enabling tracking by default for new accounts |
| **New or changed rights workflow** | Risks gaps or mishandling requests | Routing erasure calls to vendors |
| **Incident or out-of-scope data found** | Requires revisiting purposes and controls | SDK leaking extra payload fields |

### 4.2. Sizing Review Scope

A change may be classified as:

- **No verified change to personal data handling:** log rationale and inspection scope.
- **Limited impact:** review specific affected activities and dependencies.
- **Significant or unclear impact:** open full assessment, consider PIA/DPIA, and enforce an authorized release gate.

This classification is a **governance suggestion**, not a rigid statutory tiering. Never mark "low risk" simply because names are absent; IDs, IPs, embeddings, and inferred attributes can still identify individuals.

## 5. Minimum Inputs for a Review

Before asking "safe to release?", teams must provide **factual, verifiable descriptions**:

1. Change name, release scope, and target environments.
2. Business purpose and value to individuals.
3. Affected subject groups, including people not directly using the service if any.
4. Data provided, observed, inferred, or ingested from external sources.
5. Data flow from collection through storage, reports, copies, and disposal.
6. Authorized people/systems, external recipients, or vendors.
7. Changes to processing conditions, notices, choices, and rights.
8. Default configs, retention/criteria, deletion, and recovery handling.
9. Potential individual impacts and uncertainty bounds.
10. Test results, evidence gaps, accountable owners, and remediation plans.

### 5.1. Never Review Based Solely on Slide Decks

A tidy architecture diagram **is insufficient** if runtime still loads a different SDK, logs full payloads, or generates out-of-scope derived tables. Reviews should compare:

- **Intended design:** diagrams, contracts, feature flags, policies.
- **Actual implementation:** code, configs, schemas, network calls, jobs, queues, permissions.
- **Operational evidence:** tests, reconciliations, vendor governance, monitoring, support workflows.

Discrepancies must become **tracked issues with owners**, never dismissed with "will check later."

## 6. Pre-Release Data Flow Mapping

Privacy reviews must inspect the entire chain, not just the primary database.

### 6.1. Study Recommendation Flow Example

~~~~mermaid
flowchart TD
    U[Learner] --> UI[Web / app]
    UI --> API[Account and progress API]
    UI --> SDK[Telemetry SDK]
    API --> DB[(Account / progress DB)]
    API --> Q[(Event queue / retry / DLQ)]
    Q --> ETL[Consumer / transforms]
    ETL --> WH[(Warehouse)]
    ETL --> FS[(Feature store)]
    FS --> ML[Recommendation service]
    ML --> OUT[Recommendations list]
    OUT --> UI
    OUT --> LOG[(Prediction logs / cache)]
    SDK --> EXT[Analytics vendor]
    DB --> BK[(Backup / replica)]
    WH --> EXP[Report files / exports]
    EXP --> TEAM[Report recipients]
    EXT --> MAP[Recipient catalog]
    BK --> MAP
    LOG --> MAP
    TEAM --> MAP
    FS --> MAP
~~~~

This diagram is illustrative. In real systems, never assume all partners get all data or all table rows hold PII. Specify **payloads, purposes, linking IDs, permissions, and retention/criteria** for each edge.

### 6.2. Flow-Based Inventory Table

| Processing node | Potential data | Purpose | Pre-release questions |
| --- | --- | --- | --- |
| Forms & APIs | Email, goals, progress | Account and learning functions | Any excess fields or out-of-purpose forwarding? |
| SDK | Events, device ID, IP, metadata | Analytics or error tracking | Tested live payloads, conditions, and recipients? |
| Queue / DLQ | Events carrying learner ID | Async processing | Retention, replays, consumer auth, deletion handling? |
| Warehouse | Events, derived tables, aggregates | Reporting | Who can drill down to individuals? |
| Feature store | Account-linked features | Suggestions or predictions | Sensitive data or proxies? Retention? |
| Model service | Inputs, outputs, logs | Inference | Recipients, who outputs affect, are inputs saved? |
| Cache / replica | Read copies and old results | Performance | Do edits/deletions sync properly? |
| Backups | Historical snapshots | Recovery | Which retention policy; can restores resurrect data? |
| Exports / BI / email | CSV, reports, alerts | Business operations | Access control, temp files, recipients, revocability? |
| Vendors / subprocessors | Integration payloads | Outsourced services | Proper contracts, roles, transfers, and rights workflows? |

### 6.3. Look Beyond Names and Emails

Dropping a `name` column does not remove identifiability if account IDs, locations, event histories, or lookup tables still link back to individuals. When inventorying, check:

- Direct and indirect identifiers.
- Observed data, metadata, and inferred data.
- Mapping tables, join keys, and related logs.
- Small-cohort re-identification risk in aggregate reports.
- Third-party personal data appearing inside learner-submitted content.

## 7. Checking Purpose, Legal Basis, and Transparency

### 7.1. Every Activity Needs a Concrete Purpose

The same learning progress data could serve:

1. Saving position so learners resume.
2. Suggesting review lessons.
3. Computing content quality stats.
4. Flagging advisors to offer help.
5. Targeting promotions for another course.

Never write **"improve experience"** and assume all five share one legal basis, access scope, and retention schedule.

### 7.2. Pre-Release Purpose Matrix

| Activity | Planned data | Basis/conditions to evaluate | Risk if uncontrolled |
| --- | --- | --- | --- |
| Saving progress | Account ID, completed lessons | Determine under applicable law and service relationship | Capturing too many events or keeping needlessly |
| Review suggestions | Goals, completed lessons, inferred outputs | Check purpose, necessity, choices, and conditions | Bad inferences or out-of-scope reuse |
| Group reporting | Aggregates and required raw data | Check basis, aggregation method, small cohorts | Re-identification or staff viewing raw records |
| Sending email | Recipient address and message body | Separate service alerts from marketing where relevant | Repurposing email for unconditioned promotions |
| Anti-fraud | Minimal login signals | Assess purpose, conditions, retention, access | Over-monitoring or false accusations |

**Never assume every activity needs consent, or that consent alone suffices.** Bases and conditions must be evaluated by authorized roles per activity, data type, subjects, and applicable law.

### 7.3. Consent and Choice Questions

If an activity relies on consent:

- Were users informed of the **exact purpose, data categories, and recipients**?
- Do choices meet legal conditions, free of improper bundling or deception?
- Is state recorded with scope/version where proof is required?
- Do changes or withdrawals propagate to relevant **collectors, queues, consumers, SDKs, and vendors**?
- Are events queued before choice changes handled properly within scope?

**A working UI checkbox does not prove pipelines halted.** Pre-release tests must trace concrete events all the way downstream.

### 7.4. Auditing Privacy Notices

Cross-check collection-point notices and detailed policies against:

- User-provided, system-observed, and model-inferred data.
- Specific purposes, choice mechanisms, and consequences of withholding data.
- Recipients, sharing, and processing locations where required.
- Retention limits or criteria per activity group.
- Individual rights, exercise channels, and relevant conditions/exceptions.
- Impactful automated processing, if present.

Never write **"we do not share data"** in UI while payloads ship to an SDK. Short inaccurate promises mislead worse than complete descriptions.

## 8. Checking Data Minimization Across Every Dimension

**Minimization** goes beyond column counts. Examine:

| Dimension | Question | Possible reduction |
| --- | --- | --- |
| **Fields** | Do recommendation events need email/IP? | Send only needed fields |
| **Record scope** | Need full history when recent window works? | Bound event timeframe |
| **Granularity** | Need millisecond timestamps? | Day/week buckets where suitable |
| **Copies** | Need multiple extracted tables and CSVs? | Views or aggregate queries |
| **Recipients** | Who genuinely needs individual-level data? | Purpose-scoped access; separate aggregate reports |
| **Frequency** | Need per-second events? | Reduce cadence or process on-device |
| **Retention** | Why keep raw data after aggregation? | Define per-store expiry |
| **Linkability** | Need persistent join keys across purposes? | Limit linkage or controlled pseudonymization |

### 8.1. Example Over-Collecting Event

**Original event:**

~~~~json
{
  "event": "lesson_completed",
  "account_id": "learner-demo-042",
  "email": "learner-42@example.test",
  "full_name": "Learner Example",
  "device_id": "device-demo-1",
  "ip_address": "192.0.2.25",
  "lesson_id": "lesson-108",
  "completion_status": "completed",
  "free_text_notes": "some optional user text"
}
~~~~

If consumers only update course progress, consider:

~~~~json
{
  "event": "lesson_completed",
  "account_ref": "learner-demo-042",
  "lesson_id": "lesson-108",
  "completion_status": "completed"
}
~~~~

Never assume the trimmed event is anonymous or automatically compliant. **`account_ref` can still identify individuals** via lookup tables; apply proper protection, retention controls, and legal basis.

### 8.2. Comparing Lower-Collection Alternatives

Sometimes instead of streaming detailed behavioral events to a vendor, the product can compute aggregates inside controlled internal infrastructure and share only needed figures. Re-evaluate **business value, reliability, re-identification risk, and operational cost**. Lower-data options deserve real testing, not rubber-stamping "considered" before defaulting to collecting everything.

## 9. Checking Privacy Defaults and Access Control

### 9.1. Default Settings

For example, when a learner creates an account:

- Progress visibility restricts to the learner and purpose-authorized roles.
- Public progress sharing does not expose data beyond vetted needs by default.
- Optional activities requiring legal choices sit in an appropriate default state.
- Vendor connections stay off when pipelines lack valid legal basis/conditions.

No single default template fits every activity: evaluate by **purpose, conditions, and consequences**. Fundamentally, data must not flow wider just because users haven't found settings yet.

### 9.2. Access Matrix by Purpose and Role

| Role | Personal profile | Other learners' progress | Aggregate reports | Individual inferred scores |
| --- | --- | --- | --- | --- |
| Learner | Own data per features | None by default | When suitably published | Own data if feature exposes |
| Instructor | Per duty scope | Assigned learners for permitted purpose | When duty requires | Only after assessing purpose/impact |
| Content team | Usually unneeded | Usually unneeded | May be needed | None by default |
| Marketing | None by default | None by default | Depending on valid purpose | Never repurposed by default |
| Support | Per ticket and least privilege | No bulk queries | Only when needed | Strictly per approved workflow |

This sample is a review prompt, **not an active RBAC policy**. Enforce permissions across APIs, databases, service accounts, BI tools, and exports — never just hide UI buttons.

### 9.3. Negative Tests Needed

- User B swaps `account_id` in requests to read A's progress.
- Tenant C opens Tenant A's report URL.
- Unassigned staff tries opening individual score dashboards.
- Recommendation service account tries reading unneeded billing data.
- User disables feature yet batch job still exports to vendor.
- Generated export embeds hidden sheets or metadata holding out-of-scope data.

Passing only authorized positive tests is **insufficient** to declare readiness.

## 10. Retention, Deletion, and Recoverability

Pre-release review must specify **end-of-lifecycle rules before collection starts**, even while user volume is small.

### 10.1. Retention by Data Type and Location

| Data | Where it may live | What to confirm |
| --- | --- | --- |
| Account profile | Primary DB, replicas, backups | Period or criteria, edit/delete, and restores |
| Learning events | Queues, logs, warehouses, snapshots | Granularity, retention per topic/table, purpose |
| Recommendation data | Feature store, model logs, caches | Who reads, purpose, recomputation, rights handling |
| Reports | BI, CSV/XLSX/PDF exports | Identifiers, access, temp files, expiry |
| Vendor data | Vendor systems, subprocessors | Contracts, rights, retention, execution proof |
| DSAR records | Tickets, audits, response files | Minimization of evidence and retention limit |

Never plug in a blanket retention number just to fill a form field. Limits or criteria must be **defined, validated, and enforced** per purpose and applicable duties.

### 10.2. End-to-End Deletion Testing

Where deletion or restriction rights apply in test scenarios:

1. Create fixtures across primary sources and truly in-scope targets.
2. Trigger requests via verified support, API, or UI channels.
3. Verify authorization, scope, and exceptions.
4. Execute commands and reconcile every service rather than stopping at HTTP 200.
5. Check caches, indexes, queues, warehouses, and exports per policy.
6. Simulate replays or sandbox restores; old data must not return into prohibited flows.
7. Verify user-facing replies **never claim completion beyond evidence**.

Backups retained under justified schedules are **not automatically bugs**, yet require access control, expiry schedules, and restore procedures preventing restricted data from re-entering active use.

### 10.3. Anti-Data Resurrection

**Data resurrection** happens when old data reappears post-edit/erasure/restriction — e.g., consumers replaying stale events or jobs re-importing snapshots into live stores.

During review, ask:

- Are versions/tombstones or rules preventing stale writes from overwriting newer states?
- Do consumers check rights or purpose state when processing delayed events?
- Are reconciliation steps defined post-restore, disaster recovery, or migrations?
- Do exports and vendors have coordination mechanisms per applicable conditions?

## 11. Third Parties, SDKs, Sharing, and Off-Site Processing

Adding an SDK is not merely adding a library. It can alter data recipients, transmitted attributes, and processing purposes.

### 11.1. Pre-Integration Due Diligence Questions

| Area | Question |
| --- | --- |
| **Role** | Which entity processes, and what are roles/duties under applicable rules? |
| **Payload** | Which fields actually transmit, both normally and on errors? |
| **Purpose** | Which task does the recipient serve; do they reuse data independently? |
| **Subprocessors** | Do downstream vendors receive or access the data? |
| **Location** | Where is data stored/transferred/processed; do extra transfer conditions apply? |
| **Controls** | How are access, encryption, breach notice, and access limits enforced? |
| **Lifecycle** | Is data returned/deleted/restricted after contract end or valid requests? |
| **Evidence** | Which configs, payload tests, docs, contracts, and verifications can be inspected? |

### 11.2. Live Network and Choice-State Testing

In controlled environments, inspect SDK-emitted traffic:

- Immediately on app open before user interaction.
- When users toggle features or change choices.
- When going offline, reconnecting, and flushing buffered events.
- When exceptions or automatic error logs fire.
- When signing out, switching accounts, or deleting accounts.

Do not rely only on inspecting SDK call sites in code. Libraries often auto-collect metadata or phone home under defaults undocumented in product specs.

### 11.3. Never Equate Security Certifications with Privacy Compliance

A vendor's security certificate or audit report helps confirm certain security controls within their scope. It **does not prove** your product's processing purpose, sharing basis, secondary data reuse, or individual rights are satisfied.

## 12. Analytics Models, Inference, and Automated Decisions

Before launching new models or analytics, clarify:

- Do inputs, features, embeddings, observed data, or inferences link to individuals?
- Does training purpose differ from live inference purpose?
- Who sees outputs, and do they affect opportunities, rights, or treatment of individuals?
- Are scores calibrated, and do metrics reflect real-world usage and subgroup error rates?
- Are feedback, input correction, or outcome review paths available per applicable rights?
- How are models, input/output logs, feature stores, and snapshots retained and governed?

### 12.1. Two Distinct Impact Levels

**Study review suggestions:** learners can ignore them. Risks center on inputs, transparency, accuracy, recipients, and secondary reuse.

**Scholarship eligibility scoring:** models can significantly affect opportunities. Requires deeper assessment of legal basis/conditions, bias, automation degree, meaningful human involvement, safeguards, and statutory obligations per context.

Never let a model approved for **content recommendations** automatically feed scores into **scholarship rejections**, even without altering model code. That is a **change in purpose and consequence** demanding separate review.

### 12.2. Transparency Does Not Mean Publishing Full Source Code

Subjects need info on the activity, impacts, and rights per applicable conditions — not necessarily every model weight. Feature importance tables also **do not prove causation**, nor substitute for fairness or privacy verification.

## 13. Risk Triage and Impact Assessment Needs

**Privacy risk triage** directs deep assessment effort where it belongs. Where statutory **PIA/DPIA** or equivalent reviews apply under governing rules, execute them rigorously; never treat internal risk scores as replacing legal mandates.

### 13.1. Guiding Questions

1. **Scale:** how many people affected, frequency, and data volume?
2. **Sensitivity:** can direct or inferred data expose sensitive matters?
3. **Identifiability:** how easily can data link across systems and time?
4. **Surprise:** can users reasonably expect the purpose and usage?
5. **Voluntariness:** do individuals hold genuine choice when asked?
6. **Impact:** are there risks of lost opportunities, discrimination, unexpected monitoring, or harm?
7. **Reversibility:** can wrong outputs be corrected, halted, or remediated before harm?
8. **Recipients:** how many entities and locations receive the data?
9. **Lifecycle:** does data spread into backups, events, exports, or hard-to-retract models?
10. **Vulnerable people:** are minors or groups needing special protection involved?

### 13.2. Illustrative Risk Matrix

| Scenario | Likelihood / scope | Potential impact | Response direction |
| --- | --- | --- | --- |
| Minimal progress saved; learner-only view | Bounded | Typically lower, still needs controls | Review data, access, notice, retention |
| SDK sends device ID to vendor with unclear purpose | Potentially wide and hidden | Unexpected tracking/sharing risk | Halt unclear transmission; verify conditions and payloads |
| Dashboard shows "dropout risk" tags broadly | Inferred and shared | Can bias treatment | Impact assessment, viewer roles, explanations, feedback |
| Model auto-rejects scholarships | Affects major opportunities | High in hypothetical context | Block release until conditions and safeguards vetted |
| Exporting multi-class personal data via public link | Broad exposure | Data breach risk | Block release; fix permissions and download channels |

This is **qualitative prioritization**, not legal advice or standardized risk scoring. Even "low risk" cases must still satisfy applicable duties.

### 13.3. Never Treat Promises as Risk Reduction

"We will delete after 30 days" is not a mitigation if the deletion job isn't built and tested. "Only authorized staff can view" holds zero evidentiary weight if marketing can still query the dashboard.

Each mitigation requires:

- Implementation owner.
- Concrete technical/procedural behavior.
- Verification test or evidence.
- Date, version, and applicable scope.
- Status: incomplete, verified, or needing re-review.

## 14. Control-to-Evidence Matrix

Reviews can use a control matrix so "Yes/No" answers never create false comfort.

| Control | Expected evidence | Who confirms? | When checked |
| --- | --- | --- | --- |
| Specified purpose | Activity catalog, vetted conditions | Product + Privacy/Legal | At design / purpose change |
| Minimal collection | Schemas, requests, payload tests, option comparisons | Engineering + Data | Pre-release |
| Accurate notice | Notice text, UI placements, runtime check | Product/UX + Privacy | Before data collection |
| Rights & choice states | Toggle/collection/processing tests, events/retries | Engineering + QA + Privacy | Pre-release |
| Access control | Role matrix, negative tests, tenant checks | Security + Engineering | Pre-release |
| Vendors & recipients | Data flow, contracts, configs, payload tests | Vendor owner + Privacy | Before enabling integration |
| Retention | Grounded policy, config, lifecycle tests | Data/Operations | Pre-release and periodically |
| Rectify/delete/DSAR | E2E across sources and related copies | Operations + Engineering | Pre-release if flows change |
| Analytics/models | Model card, quality tests, impacts, limits | Data Science + Product + Privacy | Before model deployment |
| Incident/rollback | Runbooks, shutoff authority, reasonable drills | SRE + Security + Product | Pre-release |
| Evidence & sign-off | Release record, open issues, decisions | Authorized approvers | At release gate |

### 14.1. Qualities of Good Evidence

Prefer evidence that is:

- Traceable to exact build, config, or policy versions.
- Tested on flows **truly representative** of what releases.
- Clearly scoped: tenant, region, user segment, feature flag.
- Free of real personal data beyond assessment needs.
- Honest about **unverified or simulated parts**.

Never label a planned design doc "tested." Never treat sandbox results as proof all environments share identical configs without checking.

## 15. Testing Privacy Before Flipping Feature Flags

Testing must trace from the UI to **downstream systems** and operational outcomes.

### 15.1. Key Scenario Matrix

| ID | Scenario | Pre-release expectation |
| --- | --- | --- |
| PR-01 | New user hasn't used recommendations | No collection outside vetted default scope |
| PR-02 | User enables feature validly | Processes only permitted data, purpose, and recipients |
| PR-03 | User disables/withdraws relevant choice | Collectors/consumers/vendors reflect scoped change |
| PR-04 | Old event retries after state change | Stops processing against effective state |
| PR-05 | User B guesses ID to access User A's data | Denied; no leakage in APIs or errors |
| PR-06 | Tenant C opens Tenant A's report | Denied; zero cross-tenant access |
| PR-07 | Newly installed SDK in default state | Payloads verified; no out-of-scope fields transmitted |
| PR-08 | Data sits in queues, warehouses, caches | Inventory covers all participating stores |
| PR-09 | Learner requests progress correction | Authoritative source and dependent derivatives updated/restricted |
| PR-10 | Erasure request in vetted scope | Verified across relevant processing points, not just HTTP 200 |
| PR-11 | Stale event replays after delete/edit | Neither recreates nor overwrites current state |
| PR-12 | Vendor times out on request | No fake completion; owner and tracking exist |
| PR-13 | Delete/edit data under valid hold in fixture | Retains only justified subset; purpose and access restricted |
| PR-14 | CSV/XLSX/PDF export | No hidden sheets, metadata leaks, others' data, or public links |
| PR-15 | Logging enabled on SDK error | No out-of-scope sensitive payloads leaked |
| PR-16 | Test restore from snapshot in sandbox | Restricted data does not enter prohibited active use |
| PR-17 | Add role or support group | Least privilege, audits, and purpose verified |
| PR-18 | Model outputs wrong score due to stale progress | Path exists to fix source and handle affected outputs |
| PR-19 | User reads notice on small viewport | Key facts visible; links and choices work |
| PR-20 | Emergency kill switch on feature flag / SDK | Stops related flows as designed; plan covers existing data |

**Test fixtures:** use synthetic data with at least two users and two tenants for multi-tenant apps; plant stale items deliberately in queues/caches/warehouses and confirm they exist before testing.

### 15.2. A Given–When–Then Scenario

~~~~gherkin
Feature: Pre-release privacy for recommendations feature

  Scenario: Choice updates propagate across relevant processing points
    Given test account A has validly configured states and purposes
    And SDK and consumer flows run in a controlled sandbox
    When A updates their choice via the vetted workflow
    And a stale event for A replays from the queue
    Then in-scope processing points halt further processing
    And remaining permitted points adhere to their separate scope
    And displayed states and reconciliation logs match real outcomes

  Scenario: User B tries accessing A's recommendation outputs
    Given A and B are two test accounts with independent permissions
    When B calls the results endpoint using A's identifier
    Then B receives none of A's private data
    And error responses expose no sensitive metadata
~~~~

### 15.3. Release Gate Pseudocode

~~~~python
def privacy_release_gate(change, evidence):
    # Illustrates governance flow, not an automated legal rule engine.
    if change.has_personal_data_change and not evidence.data_flow_verified:
        return "BLOCKED: DATA_FLOW_NOT_VERIFIED"

    if change.has_new_purpose and not evidence.purpose_review_approved:
        return "BLOCKED: PURPOSE_REVIEW_MISSING"

    if change.has_new_vendor and not evidence.vendor_scope_verified:
        return "BLOCKED: VENDOR_SCOPE_MISSING"

    if not evidence.high_risk_privacy_tests_passed:
        return "BLOCKED: PRIVACY_TESTS_FAILED"

    if evidence.unresolved_critical_privacy_findings:
        return "BLOCKED: CRITICAL_FINDING_OPEN"

    if evidence.required_impact_review_pending:
        return "BLOCKED: IMPACT_REVIEW_PENDING"

    # Approval still requires an authorized human within proper scope.
    return "READY_FOR_AUTHORIZED_HUMAN_DECISION"
~~~~

This is **pseudocode**; never treat it as an autonomous compliance engine. Automated gates verify technical preconditions, whereas legal evaluation, impact severity, and residual risk demand authorized human judgment.

## 16. Go / Conditional Go / No-Go

The goal of review is not "force everything to PASS." Clear criteria must govern **whether deployment to live users/data proceeds**.

### 16.1. Decision States

| State | Meaning | Usage conditions |
| --- | --- | --- |
| **GO** | Required conditions and evidence met for defined scope | Release strictly within approved version, region, users, and purposes |
| **CONDITIONAL GO** | Narrow bounded scope allowed if safeguards and authority permit | Feature flag, data/user limits, owner, completion deadline, and monitoring |
| **NO-GO** | Must not activate in current state | Unresolved mandatory risks/conditions or missing critical evidence |
| **REVIEW REQUIRED** | Insufficient data to decide | Gather maps, tests, or legal/impact assessments |

**Conditional go never waives mandatory obligations.** Internal risk acceptance cannot excuse missing legal basis, notice mandates, or statutory safeguards where applicable.

### 16.2. Serious NO-GO Triggers

- Undefined purpose or processing conditions for new data collection.
- SDK observed transmitting personal data out of scope and left uncontrolled.
- Vulnerability permitting cross-user or cross-tenant access.
- Disclosed user choices unimplemented in systems.
- Feature significantly affects individual opportunities while safeguards/duties stay unassessed.
- Deletion/edit bugs resurrect data from queues/restores causing out-of-scope processing.
- Vendors receive data with undetermined roles, purposes, or conditions.
- Unable to identify storage locations or viewers due to major inventory gaps.

Thresholds and sign-off authority must be clearly established. For severe issues, **shutting down risky data flows** is far safer than shipping and promising paperwork later.

### 16.3. Sample Decision Record

~~~~yaml
privacy_release_review:
  change_id: PBD-REVIEW-DEMO-010
  feature: learning_recommendations
  version: candidate-v1
  scope:
    environment: preproduction
    audience: internal_synthetic_testers
  processing_purposes:
    - personalized_learning_suggestions
  evidence:
    data_map: verified_for_test_scope
    notice_review: pending
    lawful_basis_review: pending
    vendor_review: pending
    privacy_impact_review: pending
    rights_e2e_tests: not_complete
    retention_tests: not_complete
  findings:
    - id: P-001
      issue: sdk_payload_exceeds_approved_scope
      severity: blocking
      owner: engineering
  decision:
    status: NO_GO
    rationale: "Conditions unmet for release to real user data"
    approver: not_assigned
    revisit_when:
      - finding_P_001_resolved_and_verified
      - required_reviews_complete
~~~~

This is an **unapproved illustrative record**. Never overwrite `pending` with `approved` based merely on plans; keep statuses and evidence accurate.

## 17. Assigning Accountability and Sign-Off Timing

### 17.1. Roles

| Role | Responsibility |
| --- | --- |
| **Product owner** | Purpose, value, user impact, product release conditions |
| **Engineering / Architecture** | Data flows, schemas, pipelines, access control, SDKs, retention, edits/erasure, tests |
| **Privacy / Legal** | Applicable law, basis/conditions, transparency, rights, duties, and exceptions |
| **Security** | Auth, authorization, vendor security, monitoring, incident response |
| **Data / ML** | Features, inferred data, training sets, model cards, bias, outputs |
| **Design / Content** | Contextual notices, understandable choices, accessibility |
| **SRE / Operations** | Environment configs, rollbacks, logs, backups, retention, recovery |
| **Support / Rights operations** | Intake channels, verification, coordination, responses |
| **Release decision owner** | Go/no-go conclusion within authority, tracking conditions and residual risks |

### 17.2. Evidence-Based Accountability

Never force QA alone to sign "all laws met" when they only tested functionality. Each role signs off strictly on **what falls within their knowledge and authority**:

- Engineering attests tested payloads and systems.
- Privacy/Legal attests legal assessment within specialist scope.
- Operations attests rights and backup workflows operate.
- Product attests purposes and user-visible content.
- Release decision owner reconciles verified items against release criteria.

### 17.3. Never Sign Off Purely from an Earlier Release

If v1 ran Model A on progress data and v2 adds device location or Vendor B, prior sign-off **does not automatically cover the change**. Assess the impact diff and fresh conditions.

## 18. Controlled Rollout, Rollback, and Post-Release Monitoring

A strong release gate does not end accountability at "Deploy."

### 18.1. Feature Flags Do Not Automatically Halt Data Flows

Hiding UI or blocking user entry **does not necessarily stop**:

- Scheduled batch jobs.
- Background SDK initialization.
- Event consumers draining backlogs.
- Automated vendor syncs.
- Events emitted by legacy app versions or offline clients.

Therefore, kill switches must be tested at **collection and processing points**, not just UI.

### 18.2. Canaries and Controlled Scope

Where law/conditions allow and risks are assessed, restrict rollout by:

- Environments holding zero real data.
- Internal test groups with synthetic data.
- Vetted regions or tenants.
- Narrow purposes while riskier ones remain disabled.

**Never run canaries on real users to test an activity lacking legal basis or mandatory preconditions.** Canaries limit blast radius for already-permitted activities — never excuses for unconditioned experiments.

### 18.3. Runbook for Privacy Drift

Privacy drift occurs when live processing diverges from assessed scope — e.g., a vendor SDK updates and starts sending a new field.

A runbook may cover:

1. Detection via payload/schema monitoring, user reports, code review, or alerts.
2. Identifying affected versions, timeframes, data, and people.
3. Halting or scoping non-conforming activities under proper authority.
4. Preserving needed evidence without copying extra PII into tickets.
5. Coordinating Engineering, Privacy, Legal, Security, and vendors as needed.
6. Assessing incident, notification, or remediation duties under applicable law.
7. Fixing flows, handling out-of-scope data, retesting, and updating decisions.

Neither automatically call every drift a "notifiable breach" nor ignore it because no external intrusion occurred. Assess data types and real duties.

### 18.4. Post-Release Monitoring Signals

| Signal | What it helps detect |
| --- | --- |
| Schema drift and new payloads | Collecting fields outside inventory |
| New outbound endpoints | SDKs or services transmitting to new recipients |
| Unusual read spikes | Roles or service accounts exceeding purpose |
| Failed retention jobs | Data lingering beyond design limits |
| Pending/failed DSARs | Rights going unfulfilled per workflow |
| Large model output shifts | Models or inputs diverging from assessed baseline |
| Subgroup error disparities | Unwanted impacts and fairness issues needing review |
| Rollbacks or consumer failures | Old data potentially resurfacing |
| Transparency complaints | Users confused or notices mismatching reality |

## 19. Case Study: Pre-Release Review of Personalization

### 19.1. Project Context

An existing learning platform holds:

- Learner profiles (email, display name, learning goals).
- Study progress and practice scores.
- Email service for course alerts.
- Data warehouse for the content team.

Product wants to add:

1. **Recommendation service** consuming progress and practice scores.
2. **Telemetry SDK** measuring suggestion quality.
3. **Feature store** and a BI tool for outcome reporting.
4. **"Enable/disable personalized suggestions"** toggle in-app.

The release note reads:

> "Data is encrypted and we fully protect privacy. When users disable suggestions, all data is permanently deleted immediately."

Pre-release review must challenge this baseless claim: encryption does not establish legal basis; disabling lacks pipeline sync proof; retention across distinct purposes needs separation.

### 19.2. Before / After Change Log

| Aspect | Before | Proposed after | Question |
| --- | --- | --- | --- |
| Data | Profiles, progress | Adds interaction events and derived features | Are full granular events needed? |
| Purposes | Progress saving, content stats | Adds personalization and quality measurement | Do purposes carry separate conditions? |
| Recipients | Email vendor and current infra | Adds analytics SDK/vendor | What are payloads and contracts? |
| Access | Learners and needed support | Model service and analysts | Scoped strictly by purpose? |
| Retention | Per existing DB | Features, model logs, caches, exports | Retention, deletion, restores covered? |
| Experience | Shows progress | Suggestions, choice toggles | Notices and choices match reality? |
| Subject rights | Existing workflows | Adds inferred data and copies | Does DSAR cover new data? |

### 19.3. Findings and Decisions

**Finding P-01 — Over-collecting SDK:** payloads send device IDs and emails when analytics needs only aggregate events. **Action:** restrict schema/SDK or pause integration; run network tests.

**P-02 — Off toggle ineffective downstream:** consumers keep building features. **Action:** align purpose policies, fix consumers, test stale events.

**P-03 — Unclear retention:** inference logs, snapshots, and warehouse lack limits/criteria. **Action:** define policies, implement, reconcile, test lifecycles.

**P-04 — Over-broad BI access:** content staff can view individual learner progress outside duties. **Action:** switch to aggregate reports, restrict permissions, run cross-access tests.

**P-05 — Notice omits training and recipients:** learners only know data saves progress. **Action:** assess purpose/basis, revise notices, check UI placement before processing.

**P-06 — DSAR misses feature store:** primary DB edits/deletes ignore account-linked derived outputs. **Action:** update inventory, orchestration, and E2E tests.

Illustrative decision: **NO-GO on live learner data processing** until critical findings resolve with evidence. The team may keep testing in controlled synthetic sandboxes.

### 19.4. Remediation Design

- Trim events to fields needed for the exact function; omit email when unnecessary.
- Assess training data use separately from live online inference.
- Separate operational and analytical purposes with tailored access, conditions, and retention.
- Place short notices at feature activation linking to vetted full details.
- Sync choice updates across collectors and consumers within applicable scope.
- Restrict BI access to aggregate metrics; test small-cohort re-identification.
- Design edits/deletion/restriction across feature stores and derived targets where relevant.
- Verify rollbacks halt corresponding SDKs, batch jobs, and vendor traffic.

### 19.5. Retesting Prior to GO

| Test | Scenario | Needed evidence |
| --- | --- | --- |
| 1 | New account created, suggestions off | Network and events stay within defaults |
| 2 | Enable feature | Only needed fields reach intended recipients |
| 3 | Disable / change choice | Collectors, consumers, backlogs, vendors match state |
| 4 | Content staff queries individual table | Blocked outside permission scope |
| 5 | Progress correction request | Source and dependent outputs handled |
| 6 | Conditioned erasure request | Reconciled across source, cache, queue, feature store, vendors |
| 7 | Replay stale event | Does not recreate out-of-scope actions |
| 8 | Vendor times out | Pending state tracked; no false completion |
| 9 | Release flag flipped off | Collection/ingestion stops per designed scope |
| 10 | Read notice as a new learner | Understands data, purpose, recipients, rights, choices |

### 19.6. Acceptance Criteria

1. Versioned, verified inventory of **data flows and processing purposes**.
2. Every new field has necessity rationale, source, and destination without excess payloads.
3. Legal basis/conditions, notices, rights, and duties vetted across scope.
4. Choices genuinely enforced across frontend and downstream.
5. Recipients/SDKs assessed; payloads and configs tested in representative environments.
6. Role/tenant permissions tested against unauthorized attempts.
7. Retention and rectify/delete/restrict workflows cover relevant systems.
8. Logs, backups, and replays cannot cause out-of-scope reprocessing.
9. Risk records and release sign-offs exist without hiding unfinished work.
10. Shutoff/rollback runbooks, monitoring, and post-release owners in place.

## 20. Practice Exercise

A learning platform wants to launch a **"program completion likelihood"** model. The system:

- Reads progress, quiz scores, login hours, and device type.
- Calls an AI vendor API to compute scores.
- Stores scores in caches, databases, and the data warehouse.
- Displays scores to instructors for "learner care."
- Plans to use scores to prioritize scholarships.
- Lacks a defined way for learners to request score reviews.
- Notice says only "we use data to improve services."
- Turning off the UI toggle still lets batches call the model API.

### Tasks

1. Separate at least **three current or planned purposes** and explain why one blanket approval fails.
2. Build a minimal **data flow** table covering sources, features, model vendor, outputs, recipients, copies, and retention items needing confirmation.
3. Identify at least **eight flaws or gaps** warranting holding the release.
4. Flag fields acting as **proxies** or unnecessary; propose collection reductions.
5. List **legal and impact assessment** questions requiring resolution before using scores for scholarships.
6. Write four E2E tests: at least one **cross-user/tenant**, one **disable feature then replay event**, one **source data correction**, and one **vendor timeout**.
7. Draft short layered notice text helping learners see the score is an estimate rather than certainty, noting items requiring verification before publishing.
8. Formulate a **GO/NO-GO/CONDITIONAL GO** decision naming owners, missing evidence, scope, and revisit conditions.
9. Design a runbook when discovering the vendor began storing an uninventoried field.
10. Explain how to verify that **the review wasn't mere paperwork**, proving actual configs and systems changed.

<details>
<summary>Comparison Hints</summary>

- Purposes could cover study support/recommendations, quality analytics, and scholarship prioritization. Each differs in data, recipients, and impact; never bundle under "improve service."
- Risks include unclear necessity of login hours/device type, proxy bias, AI vendor and processing location, missing notice/basis, wrong scores, repurposing scores for scholarships, overly broad access, UI toggle ignored by batches, unclear retention, missing contestation/correction paths, caches/warehouses omitted from rights flows, and model logs retaining PII.
- Before using scores for scholarships, assess significant impact, automated decision scope, necessity/fairness, transparency, legal basis/conditions, meaningful human review, and applicable rights under law.
- Tests should use synthetic users A/B/C and a vendor sandbox, verifying state before/after across systems rather than just HTTP 200.
- Example notice copy to vet: "The system may use defined progress data to generate signals helping instructors spot support needs. Signals can be wrong and are not conclusions about ability. Learn about purpose, viewers, and how to give feedback in feature details." Use only if true to live systems and duties.
- Given the stated flaws, **NO-GO on live data** is prudent until critical gaps are assessed and fixed; continue testing in controlled environments. Conditional go cannot replace mandatory legal bases or obligations.
- Verification evidence includes minimal event schemas, live network captures, authz tests, choice sync, verified retention jobs, DSAR E2E, and scoped sign-offs.

</details>

## 21. Pre-Release Privacy Checklist

### A. Purpose and Scope

- [ ] Processing purposes and user value described **specifically**, not just "enhance experience."
- [ ] Changes classified: data fields, sources, purposes, recipients, permissions, retention, models, or defaults.
- [ ] Accountable owners assigned per activity and affected subject group.
- [ ] Legal basis/conditions and duties vetted under relevant jurisdictions.
- [ ] Secondary data uses assessed separately, never assumed inherited from initial purpose.

### B. Data and Design

- [ ] Real data flow map covers APIs, SDKs, queues, caches, logs, warehouses, backups, exports, and vendors.
- [ ] Data classified across **provided, observed, derived, and inferred**.
- [ ] Every field carries necessity rationale, granularity, and appropriate retention.
- [ ] Default configurations audited; never collect/share broader than permitted.
- [ ] Read/write permissions, tenant isolation, and service accounts aligned with purpose.
- [ ] Models and automated features assessed for inputs, accuracy, impact, and limitations.

### C. Transparency and Rights

- [ ] Privacy notices, point-of-collection notices, and choice UI **reflect live runtime**.
- [ ] Where consent applies, collection/recording/changing/withdrawal meet applicable conditions.
- [ ] Users have clear rights workflows, support channels, and notices.
- [ ] Rights workflows tested across sources and copies, governing exceptions.
- [ ] No unsubstantiated claims like "100%," "always anonymous," "never shared," or "deleted immediately."

### D. Sharing and Lifecycle

- [ ] Recipients/SDKs/vendors inventoried with verified payloads, roles, and conditions.
- [ ] Cross-border transfers or subprocessor rules checked where relevant.
- [ ] Retention/deletion criteria defined per DB, queue, log, feature store, snapshot, and export.
- [ ] Tested edits/deletions/restrictions and preventing stale data return via replay/restore.
- [ ] Backups and exports included rather than skipped as out-of-band.

### E. Evidence and Release Gate

- [ ] Tests use synthetic data covering positive, negative, security, and risk-aligned E2E cases.
- [ ] Mandatory evidence carries scope, version, owner, timestamp, and verification outcome.
- [ ] PIA/DPIA or equivalent impact assessment completed when duties/risks require.
- [ ] Critical findings assigned owners; never marked resolved prior to retesting.
- [ ] **GO / CONDITIONAL GO / NO-GO** decision carries clear rationale, scope, and authority.
- [ ] Feature flags, kill switches, rollbacks, and data-flow monitoring tested.
- [ ] Re-review triggers set for changes to purposes, models, schemas, vendors, access, retention, or laws.

## 22. Key Terms to Remember

| Term | Meaning |
| --- | --- |
| **Privacy by Design** | Embedding privacy from discovery and design through operations and retirement |
| **Privacy by Default** | Default settings designed not to process beyond what is necessary/permitted in context |
| **Pre-release privacy review** | Assessing processing scope, controls, evidence, and release readiness prior to rollout |
| **Release gate** | Control checkpoint deciding whether to permit, restrict, or block release |
| **Processing purpose** | Concrete goal served by a data processing operation |
| **Lawful basis / processing condition** | Legal ground or condition under applicable law; varies across jurisdictions |
| **Data minimization** | Limiting fields, records, granularity, recipients, copies, frequency, and storage period |
| **Data inventory / lineage** | Catalog and provenance/flow map of data across systems |
| **Data subject rights / DSAR** | Individual rights and requests over personal data, scoped by applicable law |
| **PIA / DPIA** | Privacy / data protection impact and risk assessment where appropriate |
| **Privacy default / feature flag** | Default config / toggle governing activation of a capability in releases |
| **Retention / deletion** | Criteria/periods for keeping data and ending processing under valid conditions |
| **Data resurrection** | Old data reappearing after edit/erasure/restriction via replays, copies, or restores |
| **Subprocessor** | Downstream entity processing data on behalf of a processor |
| **Residual risk** | Risk remaining after safeguards; requires an owner and appropriate acceptance level |
| **Go / No-go** | Decision to launch or block based on conditions, evidence, and authority |
| **Privacy drift** | Live processing diverging from the assessed privacy scope |

**Takeaway:** pre-release privacy assessment is not a "tick every box" formality. It is a process of **verifying purposes, data, conditions, recipients, UX, rights, lifecycles, and real-world impacts**. Features must process data strictly within assessed, permitted scope once mandatory controls **genuinely work**, evidence suffices, ownership is clear, and shutoff/remediation paths are ready.

### Guidance References

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — framework governing privacy risk across workflows, data, and technology.
- [NIST AI Risk Management Framework](https://www.nist.gov/itl/ai-risk-management-framework) — risk governance guidance for AI systems performing analytics or inference.
- [OWASP Privacy Risks](https://owasp.org/www-project-top-10-privacy-risks/) — practical privacy risk categories for application reviews.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — authorization principles, object-level access, and unauthorized access testing.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — example statutory framework detailing processing principles, by-design/default protection, rights, and impact assessments where applicable.

> **Application note:** this is training material on technical/process design and verification, not legal advice for a specific project. Obligations, retention periods, legal bases, rights, exceptions, and PIA/DPIA requirements vary by law, contracts, party roles, and actual data/outcomes. Never use sample checklists, pseudocode, or illustrative decisions to claim a product "complies with all regulations" without authoritative assessment and proper evidence.
