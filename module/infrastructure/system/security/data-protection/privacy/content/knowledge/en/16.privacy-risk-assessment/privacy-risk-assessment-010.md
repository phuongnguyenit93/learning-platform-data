# Risk Treatment and Monitoring Plans

> **Chapter:** Privacy Risk Assessment  
> **Scope:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle: purpose definition, data minimization, transparent notice, data subject rights, sharing governance, retention, deletion, and privacy impact assessments. This lesson focuses on **turning risk identification and assessment findings into concrete controls, verification evidence, and continuous monitoring activities**.

## Learning Objectives

After this lesson, learners can:

1. Explain the role of a **privacy risk treatment plan** and distinguish a plan from an issue list or risk-scoring table.
2. Distinguish **inherent risk, existing controls, residual risk, target risk**, along with the roles of risk owners and action owners.
3. Select and justify options to **avoid, mitigate, partially shift/share risk, or accept residual risk** within accountability boundaries and applicable regulations.
4. Design concrete safeguards across the chain **collection → use/inference → sharing → retention → exercising rights → deletion/recovery**.
5. Define **actions, accountability, internal milestones, resources, acceptance criteria, evidence, and residual risk levels**.
6. Use **KRI/KCI** metrics, testing, alerts, reassessment triggers, and reporting/escalation paths to monitor risks post-deployment.
7. Make justified **go / conditional go / no-go** decisions and recognize when impact assessments, consultations, or extra legal measures are needed under applicable regulations.

## 1. Opening Scenario: Risk Table Is “Red” Yet Nobody Knows What to Do

An online learning platform launches a **lesson review suggestion** feature using study history. The team identifies three risks:

- **R-01 — Overcollection:** events sent to analytics contain email and device ID though the feature needs only a reference ID and lesson status.
- **R-02 — Unclear secondary purpose:** predicted “needs support” outputs could be exported to marketing.
- **R-03 — Data does not end its lifecycle:** profiles deleted from the primary database can be recreated from queues or backups.

In a spreadsheet, all three are colored red with notes reading **“Needs privacy compliance”**. A month later, zero changes are deployed: engineering thinks legal will handle it, legal thinks engineering will add controls, and product still wants to ship on schedule.

A **risk treatment plan** must answer the questions a scoring table leaves unanswered:

> Who does the risk affect, via which **data flow**, which control will **alter the risk**, **who implements it**, **by when**, **verified by what**, **who approves**, and **what happens if the control fails**?

The goal is not turning every red cell green in reports. The goal is **reducing or preventing inappropriate impacts on individuals**, proving controls work, and managing remaining risk responsibly.

## 2. Core Concepts

### 2.1. Privacy Risk Always Needs the Individual's Perspective

In privacy assessments, risks must be phrased from a **data processing event** leading to **potential consequences to the person whose data it is**.

Example:

> “SDK logs behavior and sends device identifiers to recipients outside user-expected purposes; learners may face unexpected tracking or segmentation, impacting their autonomy and informational control.”

This states risk far better than:

> “Policy non-compliance — high.”

Legal, reputational, and financial losses to the organization can be supplementary consequences. However, **organizational costs must never replace assessing impacts on individuals**.

### 2.2. A Good Risk Statement Has Four Parts

| Component | Question | Illustration |
| --- | --- | --- |
| **Source / cause** | What in design or operations creates risk conditions? | Event payload carries email across multiple consumers |
| **Risk event** | What could happen? | Data copies sent or used outside purpose |
| **Affected individuals** | Whose data and in what scope? | Learners using the recommendation feature |
| **Consequences** | What could harm rights, autonomy, fairness, or safety? | Unexpected tracking, study history disclosure, flawed inference |

Suggested framing:

> **Due to** [cause/weakness], **when** [event], **data of** [individual group] **may** [be processed improperly], **leading to** [specific consequence].

You do not need to predict an incident will certainly happen. Risks are identified to **prevent or mitigate potential impacts**, not to claim a breach already occurred.

### 2.3. Inherent, Current, and Residual Risk

| Term | Meaning |
| --- | --- |
| **Inherent risk** | Risk level evaluated prior to relevant controls, under chosen methodology |
| **Existing controls** | Measures verified as operating, not merely sitting in plans |
| **Current/residual risk** | Risk remaining after **actually operating** controls |
| **Target residual risk** | Level desired after planned actions, not yet achieved |
| **Risk treatment** | Actions altering probability, impact severity, scope, or recoverability |
| **Risk owner** | Person accountable for monitoring, coordinating, and deciding/escalating within authority |
| **Control owner / action owner** | Person directly deploying, operating, or verifying a specific control |
| **Risk acceptance** | Authorized decision on remaining risk, when acceptance is permitted |

Never mark a risk “mitigated” simply because a fix ticket was opened. **Target risk** becomes **confirmed residual risk** only after measures are deployed, tested, and reassessed.

## 3. Inputs to a Treatment Plan

Risk assessment should generate **enough context to act**. At minimum, a risk item needs:

1. Processing purpose and business function.
2. Data subject groups, vulnerable traits if relevant.
3. Sources, categories, granularity, and linkability of data.
4. Systems, recipients, processing regions, copies, and storage/deletion paths.
5. Risk event, cause, and individual impact.
6. Existing controls with verification evidence.
7. Likelihood, impact, and uncertainty assessment.
8. Legal, contractual, and organizational conditions to consider.
9. Viable treatment options with expected effectiveness.
10. Residual risk and accountable approvers/monitors.

### 3.1. Tying Risk to Data Maps

You cannot coordinate data deletion at storage points you do not know hold data. Likewise, you cannot cut sharing risk without knowing which SDKs or vendors receive which fields.

~~~~mermaid
flowchart TD
    U[Learner] --> UI[Application]
    UI --> DB[(Accounts / progress)]
    UI --> SDK[Analytics SDK]
    DB --> Q[(Queue / retry / DLQ)]
    Q --> WH[(Analytics warehouse)]
    WH --> ML[Recommender / inference model]
    ML --> O[Account-linked outputs]
    O --> BI[Reports / authorized viewers]
    DB --> CA[(Cache / replica)]
    DB --> BK[(Backup)]
    SDK --> V[Vendor]
    Q --> MAP[Data map / risk register]
    WH --> MAP
    BI --> MAP
    CA --> MAP
    BK --> MAP
    V --> MAP
    MAP --> ACT[Per-flow treatment plan]
~~~~

Arrows represent **hypothetical** flows for learning. In real systems, verify requests, schemas, permissions, configs, retention, contracts, and exports. Never treat a component's presence in a diagram as proof it receives data.

### 3.2. Indirect and Inferred Data

Risk treatment plans should not track only names, emails, and phone numbers. Device IDs, IPs, activity logs, embeddings, predicted scores, and segment labels can also link to individuals. Pseudonymization or encryption **does not automatically mean anonymity**.

If a model predicts “learner at risk of dropping out”, unfair consequences can come from **the prediction itself and how staff use it**, even if input data never leaked.

## 4. Prioritizing Risks Without Turning Scores into Absolute Truth

Assessments typically use two dimensions:

- **Likelihood:** how likely the event can arise under real conditions, weighing frequency, exposure surface, weaknesses, and existing measures.
- **Impact:** severity of potential disadvantage to individuals; including lost autonomy, info exposure, discrimination, lost opportunities, or hard remediation.

One can add **scale/headcount affected, detectability, duration, and uncertainty**, yet should not add everything into a pseudo-exact number lacking consistent methodology.

### 4.1. Illustrative Qualitative Scale

| Level | Likelihood — example description | Impact on individuals — example description |
| --- | --- | --- |
| **Low** | Needs multiple hard-to-meet conditions; blocking points verified | Narrow scope, remediable impact, minimal consequences |
| **Medium** | Plausible generation path; some controls rely on process | May cause inconvenience or notable rights/choice effects in context |
| **High** | Existing flows easily generate event or key controls missing | Can cause unexpected surveillance, sensitive leaks, lost opportunities, or lasting impact |

This scale is **not a statutory table or calibrated statistical metric**. Organizations must define clear, consistent criteria and document rationale per rating.

### 4.2. Why Two Risks with the Same Score Still Need Different Responses

A risk where an **SDK sends data to the wrong recipient** may require immediately blocking outbound traffic. A risk of **missing internal guidance on honoring rights** may need process fixes, training, and testing. Though both are red, controls, urgency, and recoverability differ.

In particular:

- **Missing mandatory processing conditions** cannot be resolved merely by accepting a risk score.
- Heavy impact on vulnerable groups may need priority despite low frequency.
- “No incident data” does not mean incidents are unlikely; observation mechanisms may be missing.
- Current and target risk must be recorded **separately**, avoiding mixing goals with actuals.

## 5. Selecting Risk Treatment Options

Treatment plans generally weigh **avoid, mitigate, partially share/transfer, or accept remainder**. These are governance choices, not permissions to ignore data protection duties.

### 5.1. Avoid Risk

**Avoid** means not proceeding with, halting, or altering the risk-creating activity.

Examples:

- Drop precise location collection when lesson suggestions do not need location.
- Do not launch public leaderboards using inferred learner scores.
- Do not enable SDKs with unverified payloads, purposes, or recipient terms.
- Use aggregate reports instead of exporting learner lists with granular behaviors.

This is often the strongest option when **business value fails to justify the risk** or the activity fails mandatory conditions. Avoiding does not necessarily mean halting the whole product; one can **remove specific fields, flows, vendors, or purposes**.

### 5.2. Mitigate/Reduce

**Mitigate** means altering probability or impact via deployed controls:

| Risk | Example mitigation measures | Evidence needed |
| --- | --- | --- |
| Events carry too much PII | Shrink schema, drop email for unneeded consumers, field allowlists | Pre/post payload tests, contract tests, log checks |
| Staff view data outside duties | Purpose-based RBAC/ABAC, tenant checks, export limits | Negative tests, authz logs, approval tables |
| Data reused for marketing | Separate purposes, permissions, and pipelines; check processing conditions | Purpose matrix, consumer configs, choice-change tests |
| Data persists too long | Per-store retention, TTL/lifecycle, copy limits | Job results, DB/queue/backup/export reconciliation |
| ML scores cause misjudgment | Verify labels, confidence, proxies, substantive human oversight | Model cards, data-fix tests, decision audits |
| Deletion requests miss vendors | Orchestration tracking sent/acknowledged/verified states | Sandbox tests, confirmations, error-handling flows |

A control can cut probability without cutting impact. For example, encryption cuts leak risk on lost devices, yet **does not fix** overcollection purposes or wrong inferred decisions.

### 5.3. Partially Share/Transfer Risk

Execution duties can be allocated via contracts, insurance, or choosing capable vendors. However:

- Outsourcing processing to a vendor **does not transfer away legal responsibility** or the organization's relationship with individuals.
- Insurance cannot erase impacts on people whose data it is.
- A vendor's security certificate does not prove product purposes, choices, or legal bases fit.
- Contracts/workflows, data scopes, audit rights, and request handling remain necessary.

Thus this option must pair with **mitigation and monitoring**, never a single line “partner is responsible”.

### 5.4. Accept Residual Risk

Consider **acceptance** only when:

1. Activity satisfies applicable **mandatory duties and conditions**.
2. Suitable avoidance/mitigation options were evaluated and required controls deployed.
3. Residual risk is clearly described regarding **affected individuals and consequences**.
4. An **actually authorized** person approves per process, stating rationale and scope.
5. Time/scope review bounds and **monitoring/escalation thresholds** exist.

**Never “accept risk” to legitimize activities lacking legal basis, skipping individual rights, or refusing mandatory safeguards.** When high unmitigated risk persists in activities carrying extra statutory review/consultation duties, complete required legal steps before processing data.

### 5.5. Combined Options

One risk often demands multiple controls:

> **Overcollecting events for analytics:** drop unneeded fields (partial avoid) → restrict permissions and retention on remaining events (mitigate) → inspect vendor roles and contracts (proper duty allocation) → assess residual risk and monitor post-release.

Do not select treatments by label alone. Ask **which concrete control alters risk-creating conditions and what proves it**.

## 6. Writing an Actionable Treatment Plan

An action item needs enough detail for someone else to execute and verify, independent of the original author.

### 6.1. Plan Row Template

| Field | What to record |
| --- | --- |
| **Risk ID** | Stable ID linking to risk catalog |
| **Risk statement** | Cause → event → individual group → impact |
| **Scope** | Service, environment, data, purpose, subject group, and recipients |
| **Current risk and evidence** | Current assessment with rationale and evidence |
| **Treatment decision** | Avoid/mitigate/share/accept within scope |
| **Action** | Specific technical, business, contractual, or UX change |
| **Risk owner** | Person ultimately accountable for risk and escalations |
| **Action/control owner** | Person directly implementing and maintaining the safeguard |
| **Target milestone** | **Internal** completion target, not a guessed statutory deadline |
| **Dependencies/resources** | Tickets, dependent systems, budget, collaborators |
| **Acceptance criteria** | Observable, testable outcomes, including failure cases |
| **Evidence** | Contract tests, E2E, policies, contracts, configs, minimal audits |
| **Residual risk** | Post-deployment evaluation and unresolved risks |
| **Monitoring** | Metrics, alert thresholds, cadence, responders, reassessment triggers |
| **Decision** | Scope approver, rationale, and go/no-go conditions |

### 6.2. From Vague Sentences to Verifiable Controls

**Insufficient:**

> “R-01: Protect event data better. Owner: engineering. Deadline: soon.”

**More concrete:**

> “R-01: In lesson-completion events, strip email and device ID from payloads sent to analytics consumers unless serving a vetted purpose; implement producer field allowlist and consumer contract tests. Block SDK rollout to real users until network payloads are inspected. Engineering builds, Privacy confirms purpose scope, QA tests normal and error events. Close only when evidence shows payloads, logs, and retries contain zero scope-banned fields.”

Plan deadlines can be **team-chosen sprint milestones**. Never confuse technical milestones with statutory deadlines for honoring rights or breach notifications.

### 6.3. Distinguish Owners from Approvers

The **risk owner** need not write code directly. The **action owner** need not hold authority to accept residual risk. **Reviewers** should not self-certify controls they have no way to verify.

Cross-team risks need **one coordinating lead**, avoiding splitting into six tasks with nobody owning end-to-end outcomes.

## 7. Tracking Progress and Evidence by State

Avoid using only two states **OPEN/CLOSED**. An item might have a design yet remain unbuilt, be built yet failing tests, or work in one environment while missing where needed.

### 7.1. Illustrative State Machine

~~~~mermaid
flowchart TD
    A[Risk identified] --> B[Assessed and prioritized]
    B --> C[Treatment selected]
    C --> D[Action assigned and planned]
    D --> E[Implementation in progress]
    E --> F[Verification / evidence review]
    F --> G{Control effective?}
    G -->|No| H[Rework / escalation]
    H --> E
    G -->|Yes| I[Residual risk reassessment]
    I --> J{Obligations met and release permitted?}
    J -->|No| K[Additional treatment / no-go]
    K --> C
    J -->|Within scope| L[Authorized decision]
    L --> M[Continuous monitoring]
    M --> N{Change, breach, or threshold?}
    N -->|Yes| B
    N -->|No| M
~~~~

An item may be **closed at remediation level** while the risk still needs monitoring. Never equate “ticket done” with “zero risk remains”.

### 7.2. Evidence Classification

| State | Typical evidence | What remains unproven |
| --- | --- | --- |
| **Designed** | Architecture docs, control criteria | Control runs at runtime |
| **Deployed** | Commits, configs, deployment records | Works right without bypasses |
| **Tested** | Unit/contract/integration/E2E, negative tests | All environments and copies match tests |
| **Scope-verified** | Reconciled data map, vendor outcomes, purpose audits | No other risks outside scope |
| **Approved** | Decision record with owner and conditions | No need for monitoring or reassessment |

For privacy risks, happy-path testing rarely suffices. Test **unauthorized accessors, late events, unresponsive vendors, stale caches, backup restores, and changed choices** where fitting.

### 7.3. Avoid Creating Excessive Data in Evidence

Screenshots, exports, and test logs can contain personal data. Favor synthetic fixtures, result references, test names, config versions, and aggregate counts. Evidence files have their **own permissions, purposes, and retention**.

## 8. Treating Risk Across the Entire Data Lifecycle

Good plans avoid patching only one UI screen. This table ties **lifecycle points** to common safeguards and evidence.

| Stage | Concrete risk | Treatable measures | Evidence to track |
| --- | --- | --- | --- |
| **Purpose definition** | Data reused beyond initial purpose | Separate purposes, block unvetted new consumers | Purpose × data × recipient matrix, change reviews |
| **Collection** | Forms/SDKs capture excessive data | Drop fields, cut detail, payload allowlists | Network captures/schema tests with synthetic data |
| **Use** | Staff or services access outside duties | Purpose-based authz, tenant isolation | Negative tests, proper audit queries |
| **Inference** | Model scores cause unfair ratings | Check confidence, restrict uses, human oversight where needed | Model cards, false-positive tests, feedback mechanisms |
| **Sharing** | Vendors receive or reuse beyond scope | Shrink payloads, review contracts, transfer safeguards | Data flows, vendor evidence, request tests |
| **Retention** | Logs, warehouses, exports persist indefinitely | Purpose-based retention, lifecycle/TTL, owners | Policies, configs, deletion/expiry outputs |
| **Edit/delete** | Profiles out of sync or resurrected via queues | Orchestration, versioning/tombstones, replay checks | E2E, source and copy reconciliation |
| **Individual rights** | Request channels broken or wrong answers | Verification workflows, scoping, tracking, communication | DSAR E2E, cross-user access checks |
| **Decommissioning** | Data left behind at vendors or backups | Exit plans, grounded delete/keep schedules, restore runbooks | Exit test outputs and reconciliation |

### 8.1. Notice Controls Do Not Replace Behavioral Controls

If a product sends data to a recipient failing vetted conditions, adding **“We may share”** to the privacy notice does not make that flow sound. Plans must examine **halting the flow, minimizing data, or changing purposes**, alongside accurate disclosures.

### 8.2. Consent and Choice Controls Must Span Pipelines

Suppose a user withdraws consent for a consent-based activity. Risk lies in the UI saving the new choice while batch jobs or SDKs keep running the halted purpose. Plans must define:

1. Authoritative source of choice state.
2. Producers, consumers, scheduled jobs, and vendors reading that state.
3. Handling queued events or existing data per applicable conditions.
4. Tests for toggle on/off, logout, offline/reconnect, retries, and restores.
5. Monitoring if a producer keeps emitting out-of-scope data.

Never claim **“turns off all tracking”** if it actually stops only one purpose or feature.

### 8.3. Third-Party Sharing Requires Managing Residual Risk

Vendors may process accurately within scope, yet risks persist via subprocessors, retention, processing locations, API bugs, or data reuse. Plans need **vendor owners, contractual terms, rights-exchange mechanisms, and periodic verification checkpoints**.

## 9. Selecting Monitoring Metrics: KRIs, KCIs, and Real Outcomes

Once fixed, how do you know risk is creeping back? A **risk treatment plan** needs useful signals spotting control decay or shifting data flows.

### 9.1. Distinguish KRIs, KCIs, and KPIs

| Type | Answers which question | Example |
| --- | --- | --- |
| **KRI — Key Risk Indicator** | What signals rising risk likelihood/impact? | Flows sending data unlisted in inventory; rights backlog overdue per applicable rules |
| **KCI — Key Control Indicator** | Are controls running and hitting expected coverage? | Share of payloads matching schema; share of permissions covered by negative tests |
| **KPI — Key Performance Indicator** | Which operational goal did the process hit? | Task turnaround time, job success rate |

A pretty KPI does not guarantee privacy. E.g., **99.9% export success rate** tells nothing about whether files held someone else's data or went to the right person.

### 9.2. KRIs and KCIs Should Be Measurable, Owned, and Thresholded

| Risk | Suggested KRI | Suggested KCI | Action on anomaly |
| --- | --- | --- | --- |
| **Out-of-scope field capture** | Unvetted new fields/payloads spotted | Contract/payload tests passing approved schema | Block/limit producer, diff builds |
| **Out-of-purpose sharing** | New endpoints or recipients holding personal data | Inventory coverage and vendor reviews | Halt traffic, trace source and scope |
| **Unauthorized access** | Cross-tenant denials, permission anomalies | Negative tests, role/purpose auth reviews | Investigate cause, lock risky paths |
| **Unenforced retention** | Tables or buckets exceeding approved retention | Lifecycle jobs/reconciliation success rate | Fix job, assess scope and lingering data |
| **Incomplete DSAR** | Pending/failed rights tasks near deadlines | Share of scoped systems verified | Escalate, fix consumers/vendors |
| **Unapplied consent** | Events firing after state flips | E2E toggle/replay passes across producers/consumers | Halt flow, inspect policy state |
| **Harmful flawed inference** | Decisions overturned post data fix; valid complaints | Subgroup bias/metric checks, substantive reviews | Restrict score use, re-assess impact |
| **Data resurrection** | Cases restoring out-of-scope old data | Restore/replay tests and version checks passing | Block consumer/restore, fix overwrite guards |

**Measurement caveat:** rising alerts sometimes reflect **better detection**, not proportional risk growth. Conversely, zero alerts may reflect missing logs and visibility. Read metrics alongside observation coverage and system changes.

### 9.3. Setting Justified Thresholds

Internal example:

> “Zero tolerance for email fields appearing in recommendation events sent to analytics consumers when approved contracts allow only account references and lesson status.”

This is a **contract-specific threshold** able to fail builds or halt flows automatically. For error rates or latencies, thresholds must reflect risk levels, operational SLAs, and **vetted deadlines/conditions**, rather than copying numbers from another organization.

A meaningful metric should define:

- Calculation formula and data sources.
- Measurement frequency and time window.
- Denominator/coverage and justified exclusions.
- Alert levels vs. intervention or blocking levels.
- Responding owner and escalation channel.
- Evidence confirming remediation worked.

## 10. Proactive Monitoring vs. Post-Incident Monitoring

### 10.1. Leading Indicators

Metrics spotting issues **before clear consequences occur**:

- Schema, endpoint, SDK, or permission changes.
- Unmapped flows or unconfirmed purposes.
- High-risk fix tickets nearing milestones lacking evidence.
- Failing or unowned retention jobs.
- Datasets newly opened to more roles than expected.
- Missing vendor/PIA/notice reviews on impactful changes.

### 10.2. Lagging Indicators

Signs appearing after risk has already produced effects:

- Complaints about unexpected data usage.
- Confirmed mis-sharing or unauthorized access events.
- Access/rectification/erasure requests missing proper scope or deadlines.
- Decisions built on wrong data needing reversal.
- Erased data reappearing via restores or replays.

**Do not rely solely on lagging indicators**, because affected people may stay unaware or lack capacity to report issues.

### 10.3. Watch the Observability Tools Themselves

Monitoring can spawn **new logs holding personal data**. Avoid capturing entire sensitive payloads in yet another monitoring store just to prove privacy.

Favor:

1. Bounded metadata, counts by event type, and pseudonymous reference IDs.
2. Logs with permissions, lifecycles, and needed content masking.
3. Testing with synthetic data.
4. Alerting mechanisms without attaching full profiles to emails/chats.
5. Evidence just sufficient to reproduce and remediate within permitted scope.

## 11. Alerting, Escalation, and Response When Risk Rises

Monitoring plans fail if alerts route to unwatched dashboards. Design **detect → verify → decide → remediate → verify → update risk**.

### 11.1. Response Workflow

~~~~mermaid
flowchart TD
    A[Metric / test / feedback flags issue] --> B[Verify authenticity and scope]
    B --> C{Active risk or urgent legal duty?}
    C -->|Yes| D[Limit / halt processing per authority]
    C -->|Unclear| E[Investigate and gather evidence]
    E --> C
    D --> F[Notify owner and relevant teams]
    F --> G[Assess risk, obligations, individual impact]
    G --> H[Remediation plan and handling processed data]
    H --> I[Test and reconcile outcomes]
    I --> J{Controls pass and operation permitted?}
    J -->|No| H
    J -->|Yes| K[Approve operational scope and monitor]
    K --> L[Update risk register, KRI/KCI, lessons learned]
~~~~

Not every privacy event is a **security breach** or requires authority notification. Still, never ignore an out-of-scope flow merely because no “breach” was confirmed. Privacy/legal and response leads must evaluate **corresponding duties based on facts and applicable law**.

### 11.2. Escalation Tiers

| Internal response tier | Illustrative situation | Action |
| --- | --- | --- |
| **Routine tracking/remediation** | Review evidence needs updating yet flow barely changed | Assign owner and review milestone |
| **High priority** | Retention job fails or unreviewed new consumer appears | Check scope, cut data, raise monitoring cadence |
| **Block or halt affected flow** | Cross-tenant leak; SDK sends unapproved PII | Restrict processing, investigate, fix, retest before reopening |
| **Escalate to legal/impact review** | New purpose heavily affects rights; unmitigated high risk remains | Hold releasing affected scope until conditions met |

Tiers and authorities must be set by the organization; examples are not mandatory statutory incident taxonomies.

### 11.3. Setting Recovery Conditions

A feature disabled for excess payloads should not flip back on merely because UI errors vanished. Recovery conditions can include:

- Exact risk-causing flow/field blocked.
- Network, schema, and retry tests pass.
- Previously sent data reviewed and handled per applicable duties.
- Vendors and recipients reassessed where relevant.
- Notices, choices, and rights reviewed if activities shifted.
- Authorized person records reopening scope and evidence.

## 12. Risk Register and Action Tracker: Information Structure

A risk register is the **risk catalog**; an action tracker is the **safeguard execution system**. They may share one tool, yet keep clear separation:

- One risk may need **multiple actions** and implementation owners.
- One action may mitigate **multiple risks**.
- Completing one action does not auto-close a risk if other factors remain.
- Residual levels can shift even with unchanged actions when vendors or purposes change.

### 12.1. Example Internal YAML Record

~~~~yaml
privacy_risk:
  id: PRIV-R-010
  title: "Learning events sent to consumers not needing identifiers"
  lifecycle_stage: collection_and_sharing
  purpose: learning_progress_analytics
  data_subject_group: learners
  risk_statement:
    cause: "Event payload holds email and device_id beyond consumer needs"
    event: "Consumer or vendor receives/retains out-of-scope data"
    harm: "Unexpected tracking, hard to control sharing and retention"
  scope:
    systems:
      - learning_event_producer
      - event_broker
      - analytics_consumer
    data_categories:
      - account_reference
      - email
      - device_identifier
  assessment:
    inherent: high_illustrative
    current_residual: high_pending_verification
    target_residual: reassess_after_controls
    legal_requirements_review: pending
  treatment:
    strategy:
      - avoid_unnecessary_data_fields
      - reduce_downstream_access
    risk_owner: product_privacy_owner
    actions:
      - id: ACT-010A
        description: "Producer allowlist; drop unneeded fields from events"
        owner: platform_engineering
        milestone: next_approved_release_gate
        state: in_progress
      - id: ACT-010B
        description: "Consumer, log, retry contract and negative tests"
        owner: quality_engineering
        milestone: before_external_traffic_enabled
        state: planned
      - id: ACT-010C
        description: "Review vendor, purpose, and privacy notice"
        owner: privacy_and_vendor_owner
        milestone: before_release_decision
        state: pending_review
  acceptance:
    prohibited_fields_in_analytics_event:
      - email
      - device_identifier
    evidence_required:
      - verified_payload_contract
      - runtime_network_test
      - retry_and_log_test
      - purpose_and_vendor_review
  monitoring:
    kri: unexpected_fields_sent_to_analytics
    kci: contract_test_coverage
    alert_owner: platform_on_call
    reassessment_trigger:
      - schema_change
      - new_consumer_or_vendor
  decision:
    release_status: NO_GO_FOR_EXTERNAL_DATA
    approver: not_yet_assigned
    next_review: before_release
~~~~

**This is illustrative data**, not an active policy or running config. Values **high_illustrative**, **pending**, **NO_GO_FOR_EXTERNAL_DATA**, and gate milestones solely express methodology; never use them as proof an organization finished legal reviews, risk tiering, or release approvals.

### 12.2. Avoid Risk Register Data-Governance Errors

- Never paste learner lists or PII copies into risk descriptions when data categories suffice.
- Never grant read access to all risks to every employee if records hold restricted details.
- Never overwrite decision history destructively; record new statuses and change rationales.
- Never leave **owner** blank claiming “shared responsibility”.
- Never purge a risk from the catalog just because one test run passed.

## 13. Scheduling Monitoring and Reassessment

Monitoring is not a recurring meeting yielding zero action. Define **risk-based cadences, triggering events, and actionable decisions**.

### 13.1. Three Monitoring Layers

| Layer | How monitored | Who participates? |
| --- | --- | --- |
| **Automated/daily ops** | Contract tests, schema monitors, retention jobs, DSAR status, access events | Engineering, SRE, Security, and ops owners |
| **Appropriate periodic review** | Read KRI/KCI trends, backlog, vendor evidence, residual risk | Risk owner, Product, Privacy, Data, Operations |
| **Change-driven reassessment** | New features, new purposes, new recipients, incidents, rights shifts | Project team and relevant approvers |

Exact frequencies must be set by the organization based on severity, observability, operational capacity, and applicable duties. **No fixed “30-day” schedule automatically fits every privacy risk**.

### 13.2. Triggers That Do Not Wait for Scheduled Meetings

- Adding data fields, SDKs, APIs, vendors, or subprocessors.
- Expanding purpose from study support to marketing, ranking, or decision-making.
- Changing models, features, automated thresholds, or score usage.
- Adding roles, recipient groups, export features, or processing regions.
- Modifying retention, backup policies, deletion jobs, or queue/cache architectures.
- DSAR failures, data resurrection, user feedback, or unexpected processing findings.
- KRI breaching thresholds, KCI dropping, or monitoring blind spots.
- Changes in applicable laws, guidance, or scope.

### 13.3. What Must Change Upon Reassessment?

Do not merely tweak risk colors. Check:

1. Are causes and scope still accurate?
2. Do old controls still run and suffice for new purposes?
3. Are new people or vulnerable groups affected?
4. How have likelihood, impact, or uncertainty shifted?
5. Are new notice/PIA/DPIA duties or safeguards triggered?
6. Which measures must be added, dropped, or replaced?
7. Must owners, deadlines, evidence, and release decisions update?

## 14. Release Decisions and Accepting Residual Risk

A risk treatment plan must support deciding **within what scope data processing may proceed**, not merely reporting meeting counts.

### 14.1. Four Decision Outcomes

| Outcome | Meaning and limits |
| --- | --- |
| **GO** | Mandatory conditions identified and met; controls/residual risk properly approved within concrete scope |
| **CONDITIONAL GO** | Release narrow scope only, with conditions and monitoring when **permitted**; never waives mandatory duties |
| **NO-GO** | Do not enable risky activity in current state |
| **REVIEW REQUIRED** | Missing data, evidence, or vetting; clarify before deciding |

**Accepting residual risk cannot replace a valid legal basis, individual rights, or mandatory statutory measures.**

### 14.2. Typical Blocking Rules

Consider **NO-GO** or halting flows when:

- Evidence shows personal data sent outside permitted recipients and purposes.
- Cross-user/cross-tenant bugs allow unauthorized data access.
- Features tell users they have choices, yet consumers or vendors ignore them.
- Automated models decide key opportunities while legal conditions and safeguards remain unvetted.
- Unclear who receives/stores data or which store handles rights execution.
- High risks remain in activities carrying extra statutory review/consultation duties still unfinished.
- Key controls exist only on paper with zero evidence in representative environments.

No need to block the entire app: disable the feature, block the SDK, or limit the risky purpose if **remaining operations fully meet conditions**.

### 14.3. Decisions Must Have Boundaries

An approval must specify **build version, purpose, environment, user groups, systems, recipients, conditions, evidence, and reassessment point**. Never grant an unbounded “Approved” covering all future purposes.

## 15. Role Assignment and Reporting

### 15.1. Guiding RACI

| Task | Product | Engineering/Data | Privacy/Legal | Security/Operations | Risk approver |
| --- | --- | --- | --- | --- | --- |
| Define purpose and individual impact | Accountable/Lead | Consulted | Vets | Consulted | Informed |
| Data map, SDKs, models, copies | Confirms scope | Accountable/Lead | Reviews | Consulted | Receives evidence |
| Assess processing conditions/rights | Consulted | Supplies reality | Accountable/Lead | Consulted | Reviews decision |
| Design and deploy controls | Defines requirements | Accountable/Lead | Reviews duties | Tests/deploys related controls | Receives outcomes |
| Measure KRIs/KCIs, monitor drift | Business accountability | Supplies telemetry | Interprets risk | Runs alerts | Receives proper reports |
| Approve residual risk and release | Proposes scope | Technical sign-off | Confirms applicable conditions | Confirms controls | Decides per authority |

This table is a suggested split, not a universal mandatory RACI. What matters is **end-to-end ownership** per risk while each group signs off within its exact competence and authority.

### 15.2. Reporting to Decision-Makers

Useful reports go beyond red/amber/green pie charts. Show:

- **Material risks to individuals** and changes since last period.
- Controls **deployed and verified** vs. pending.
- Post-verification residual levels and rationale.
- Risks breaching thresholds or missing mandatory conditions.
- Incidents/recommendations from users, vendors, and rights execution.
- Action items with owners, milestones, dependencies, and pending leadership decisions.

### 15.3. Preventing “Closing Risks for Pretty Reports”

Enforce rules:

- Completed action **does not equal closed risk**.
- Recipient/purpose shifts can **reopen** assessments even with zero security flaws.
- Residual reviews need proper reviewers and **fresh enough evidence**.
- Never change metric formulas or denominators unannotated to fake better trends.
- Never mark risks “accepted” without authorized sign-off.

## 16. Case Study: Risk Treatment Plan for Lesson Recommender

### 16.1. Context

A platform with 10,000 learner accounts is rolling out:

- Storing emails, learning goals, and progress to run courses.
- Counting per-lesson completions so content teams improve materials.
- Using a feature store and model to recommend next lessons.
- Sending notifications via an external vendor.
- Running caches, event brokers, warehouses, BI, and backups.

Three issues surface prior to releasing recommendations:

**R-01 — Overcollection:** SDK sends device ID and email to an analytics vendor, though product stats do not need emails.

**R-02 — Wrong recipient scope:** instructors can view “dropout risk” scores for learners outside their classes, and marketing wants those scores for segmentation.

**R-03 — Stale data reused:** deleting profiles from the DB fails to stop queued events from recreating features; BI exports lack clear end-of-life rules.

### 16.2. Prioritization and Treatment Choices

| Risk | Individual consequence | Primary option | Why |
| --- | --- | --- | --- |
| **R-01** | Unexpected tracking and sharing | Avoid excess fields + reduce permissions/retention | Source minimization beats merely masking reports |
| **R-02** | Inferred labels skew treatment and suffer purpose misuse | Block unauthorized recipients + cut permissions + purpose limit | Risk comes from sharing and result abuse, not just model security |
| **R-03** | Learners lose data control post-deletion | Lifecycle controls and anti-replay | One DB delete fails to cover copies and consumers |

### 16.3. Sample Action Plan

| ID | Action | Execution owner | Acceptance criteria | Monitoring |
| --- | --- | --- | --- | --- |
| **A-01** | Strip unneeded email/device ID from analytics events | Platform engineering | Contract + network tests confirm banned fields absent from payloads/logs/retries | KRI: unexpected fields |
| **A-02** | Update data map and review vendor/notice for recommendation purpose | Privacy + vendor owner | Recipients, payloads, and processing conditions vetted | Trigger: vendor/SDK change |
| **A-03** | Scope inferred scores by class/role and purpose | Backend + Security | Negative tests block cross-class/tenant reads | KCI: auth tests coverage |
| **A-04** | Prevent using inferred scores for marketing unvetted | Product + Data | Marketing consumer cannot read/receive out-of-scope outputs | Trigger: purpose change |
| **A-05** | Unify edit/delete across DB, queue, feature store, warehouse | Data platform + Operations | E2E edit/delete, retry, reconciliation pass in sandbox | KRI: resurrection/reconciliation failures |
| **A-06** | Design retention for events, features, model logs, reports, exports | Data governance + SRE | Configs/schedules and lifecycle tests exist; exceptions logged | KCI: retention jobs verified |
| **A-07** | Check rights, notices, and learner feedback flows | UX + Rights operations | Notices match runtime; rights channels work | KRI: failed rights requests |

**Dependencies:** A-01 and A-02 must lock schemas/purposes before opening traffic. A-03 and A-04 need auth tests before enabling BI. A-05 and A-06 must test sources and derivatives before declaring deletion workflows complete.

### 16.4. Handling a Delayed Safeguard

Suppose A-05 cannot be verified yet because new backup-restore capabilities lack sandbox support.

Never do:

> “A-05 = Done because delete API returns 200; residual risk = Low.”

Instead:

1. Log **unverified restore branch**, noting potential to recreate data.
2. Keep residual status **not fully verified**.
3. Assess whether the risk source can be isolated or release scope narrowed.
4. Check mandatory duties and controls; never permit real data while conditions remain unmet.
5. Assign owner and restore-test target; escalate if affecting release.
6. Update residual and decisions only once proper evidence arrives.

### 16.5. Decision and Post-Release Monitoring

In the hypothetical case, the organization picks **NO-GO for new features processing real data** until R-01/R-02 are controlled and critical permissions/deletions are scope-verified. Synthetic-data tests continue in controlled environments.

Once conditions pass, a monitoring plan must:

- Watch SDK schemas/networks and endpoint shifts.
- Monitor access to inferred scores and denied requests.
- Track deletion/edit jobs, vendor acks, and replay errors.
- Reassess when models, features, purposes, roles, or vendors change.
- Update notices and risk records with live data.

Never use “released” status to conclude zero risk.

## 17. Special Case: Risks from Models and Automated Decisions

An analytics or ML treatment plan must track not only **input protection** but also **consequences of inferred outputs**.

### 17.1. Risk When Scores Are Treated as Fact

“Course completion likelihood” scores could deny scholarships or limit classes despite being built for study reminders. Plans need:

- Explicit **allowed and prohibited purposes** for model outputs.
- Restricting who can read and act on scores.
- Assessing necessity and proxies of features.
- Checking labels, metrics, false positives/negatives, calibration, and subgroup disparities.
- Never presenting internal scores as certain probabilities unverified.
- Ensuring rights, safeguards, or substantive human review when conditions demand.
- Paths to fix sources, recompute outputs, and remediate affected past decisions.

### 17.2. Bias KRIs Must Be Read in Context

Low complaint rates do not prove a model is fair: users may not know they are segmented. Evaluate **performance and impact differences across appropriate groups/conditions**, protect evaluation data, and avoid capturing extra sensitive traits just for dashboards.

### 17.3. When Must Purpose Be Reassessed?

Even without touching model code, shifting scores from **content suggestions** to **pricing, scholarships, ad segments, or learner surveillance** can raise risks and duties. Reopen risk registers and treatment plans **before new use**.

## 18. Connecting to PIA/DPIA and Legal Decisions

A **Privacy Impact Assessment (PIA)** or **Data Protection Impact Assessment (DPIA)** where fitting typically describes activities, checks necessity/proportionality, individual risks, and mitigations. A **treatment plan** turns assessments into assigned work, metrics, and monitoring.

### 18.1. Coordination Points

| Assessment output | How fed into treatment plan |
| --- | --- |
| Activity description and data map | Defines scope and systems needing control |
| Risk and impact catalog | Produces risk statements and prioritization |
| Processing-condition assessment | Identifies mandatory rules ineligible for “acceptance” |
| Proposed controls | Converts into owned actions, milestones, and evidence |
| Residual risk | Documents rationale, decision authority, and re-check rules |
| Consultation or extra vetting conclusion if applicable | Blocks affected release until required steps finish |
| Monitoring plan | KRIs/KCIs, triggers, and change reporting |

### 18.2. Do Not Equate DPIA with a Safety Certificate

A signed assessment does not prove safeguards were deployed. Verify **live controls**, post-change risks, and individual rights. Conversely, passing technical tests does not prove all legal conditions are met.

### 18.3. Limits That Must Be Stated Clearly

This lesson sets no **global residual risk threshold** or fixed monitoring cadence. Vetting rules, consultation duties, acceptance conditions, and legal liability depend on statutes, roles, data types, and concrete activities. When lacking assessment, record **insufficient basis** rather than guessing values to make files look finished.

## 19. Practice Exercise

A training platform plans to ship **“AI analytics learner support”**:

1. Logs email, student ID, study schedule, practice scores, login hours, and device type.
2. Emits events to a new analytics SDK; auto-attached SDK fields uninspected.
3. Uses a model to produce a “needs support” score shown to instructors and marketing.
4. A “No personalization” toggle only hides suggestion lists in UI; consumers still run.
5. When learners request deletion, accounts vanish from main DB yet warehouse, queues, and backups lack tests.
6. A risk report says: “Overall risk: High. Solution: comply with regulations and raise awareness.”
7. Product wants to open to all users because the marketing campaign was already announced.

### Questions

1. Write **at least four risk statements** structured as cause → event → user group → consequence.
2. Choose **avoid/mitigate/share/accept** per risk and explain why “accept risk” cannot override mandatory conditions.
3. Identify **data fields or purposes removable** to cut risk right at design.
4. Build an action plan table with **risk owner, action owner, target milestone, acceptance criteria, evidence, and projected residual level**.
5. Propose at least **three KRIs and three KCIs** with formulas, data sources, owners, and breach responses.
6. Design tests for **feature toggles, SDK payloads, cross-role access, queue replays, and deletion requests**.
7. Distinguish **command dispatched to vendor** from **confirmed/verified**; how handle vendor timeouts?
8. Issue a **GO/CONDITIONAL GO/NO-GO** decision for current state, detailing required completions and accountability before reversing.
9. List changes in the three months post-launch (if permitted) that must **trigger immediate reassessment**, not waiting for scheduled reviews.
10. Propose how to report risks to decision-makers **without copying full PII** into reports.

<details>
<summary>Reference Hints</summary>

- Risk statements can center on SDK sending out-of-purpose data, scores used in marketing, UI off while pipelines keep running, data resurrecting post-deletion, and overly broad score access.
- Avoid could drop device type, stop sharing scores with marketing, or disable SDK; mitigate includes schema allowlists, separating purposes, authorization, choice sync, retention, and E2E deletion. Sharing duties via vendors does not waive organizational liability. Never accept risks tied to unmet mandatory legal conditions.
- Action plans must link affected data and people to real fixes, not using “train all staff” instead of fixing pipelines.
- Example KRIs: unapproved fields in outbound payloads; failed rights jobs; post-replay data resurrection cases. Example KCIs: contract test ratio for key events, data inventory coverage, and passing API auth tests.
- Tests should use synthetic fixtures, trying unauthorized roles and late events; not just HTTP 200.
- Vendor timeouts must keep incomplete status, assign owners, retry/escalate, and give honest responses.
- Given missing purpose, SDK, and rights execution checks, **NO-GO for unverified real-data flows** is the prudent choice. Work can proceed on synthetic sandboxes where allowed.
- Immediate triggers include model/feature shifts, new recipients, new purposes, broadened permissions, incidents, DSAR errors, or control failures.

</details>

## 20. Risk Treatment and Monitoring Plan Checklist

### A. Inputs and Prioritization

- [ ] Risks describe **cause, event, affected individuals, and consequences**, not merely business losses.
- [ ] Processing purposes, data categories, and **data flows** suffice to define scope.
- [ ] Distinguished **inherent/current/target residual** and noted uncertainty.
- [ ] Mandatory legal conditions, rights, and obligations reviewed.
- [ ] Checked provided, observed, inferred data, metadata, and linkability.

### B. Options and Actions

- [ ] Considered **avoiding unneeded activities or data** before merely adding controls.
- [ ] Each control explains **how it cuts probability, impact, or scope**.
- [ ] Vendors, insurance, or “risk accepted” not used to waive mandatory accountability.
- [ ] Every risk has a **risk owner**; every action has an **action owner**, dependencies, and milestones.
- [ ] Acceptance criteria are **testable**, not merely “improve awareness”.
- [ ] Measures span collection, purpose, access, sharing, retention, rights, and deletion where relevant.

### C. Verification

- [ ] Plan separates **designed, deployed, tested, verified, approved**.
- [ ] Checked APIs, SDKs, queues/retries, caches, warehouses, logs, exports, vendors, and backups in scope.
- [ ] Negative tests exist for **unauthorized users/tenants/roles**.
- [ ] Tests cover **choice changes, late data, replays, restores** where risks relate.
- [ ] Evidence confirms rights checks and live request responses in scope.
- [ ] Evidence protected without duplicating excess PII.

### D. Monitoring and Escalation

- [ ] **KRIs/KCIs specify sources, calculation, frequency, scope, thresholds, and owners**.
- [ ] Tracks both leading and lagging indicators; zero alerts never assumed zero risk.
- [ ] Defined alert recipients and conditions to **halt flows, investigate, and reopen**.
- [ ] Risk-based review schedules and **immediate triggers** exist for purpose, data, model, vendor, permission, or retention shifts.
- [ ] Overdue or test-failing actions escalated, never falsely closed.
- [ ] Decision records, residual risk, and approval scopes kept current.

### E. Decisions and Learning

- [ ] Authorized approver signs **GO/CONDITIONAL GO/NO-GO** and needed conditions.
- [ ] Residual risk updates only once controls **genuinely run and are reassessed**.
- [ ] Conditional go never bypasses mandatory duties or turns real users into unpermitted testbeds.
- [ ] Risks can **reopen** when assumptions, data flows, laws, or monitoring results shift.
- [ ] Reports highlight individual impacts, gaps, owners, and required decisions.

## 21. Key Terms to Remember

| Term | Brief meaning |
| --- | --- |
| **Privacy risk treatment plan** | Plan selecting and deploying safeguards cutting/preventing individual risks, with accountable owners and evidence |
| **Risk event** | Data processing event potentially leading to adverse impacts |
| **Inherent risk** | Risk examined pre-control under assessment methodology |
| **Residual risk** | Risk remaining after verified real-world controls |
| **Target residual risk** | Desired level post-unfinished actions |
| **Risk owner / action owner** | Person governing the risk / person executing a specific safeguard |
| **Avoid / mitigate / share / accept** | Avoid, reduce, partially allocate, or accept remainder when permitted |
| **Control effectiveness** | Verifiable degree to which a control prevents or cuts events/impacts |
| **KRI** | Indicator warning of rising risk danger or impact |
| **KCI** | Indicator reflecting control coverage and effectiveness |
| **Risk register** | Catalog of risks, statuses, assessments, and decisions |
| **Evidence register** | Record referencing deployment evidence and test outputs |
| **Risk acceptance** | Authorized decision on residual risk; never replaces legal obligations |
| **Privacy drift** | Divergence of live data flows and processing from assessed scope |
| **Data resurrection** | Old data reappearing from queues, caches, backups, or copies post-handling |
| **PIA/DPIA** | Privacy or data protection impact/risk assessment where fitting |
| **Go / no-go** | Decision permitting or blocking release based on conditions and evidence |
| **Privacy by Design** | Embedding privacy safeguards from purpose definition through operations and termination |

**Remember:** a privacy risk treatment plan proves its worth by turning a clearly stated risk into **concrete work, accountable owners, acceptance criteria, evidence, and monitoring mechanisms**. Pretty indicators or a single sign-off do not prove risk vanished. Processes must detect when data flows, purposes, and consequences shift to **reassess and intervene in time**.

### Guiding Reference Documents

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — framework for governing privacy risks and selecting organizational controls.
- [NIST AI Risk Management Framework](https://www.nist.gov/itl/ai-risk-management-framework) — reference for governing analytics/AI system risks impacting people.
- [ISO 31000 Risk Management — ISO](https://www.iso.org/iso-31000-risk-management.html) — general risk management principles; verify standard scope and usage terms.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — example legal framework for personal data processing, principles, duties, and impact assessments within applicable scope.
- [European Data Protection Board](https://www.edpb.europa.eu/) — guidance on EU data protection; check versions and effective dates.

> **Application note:** this lesson is guidance on designing and managing privacy risks, not an audit report for a real system or legal advice. Scales, acceptance thresholds, deadlines, processing conditions, rights, PIA/DPIA obligations, and consultation requirements must be determined by applicable law, contracts, roles, data, and real consequences. Sample risk registers, metrics, and release decisions must not declare “compliant” lacking authorized vetting and proper deployment evidence.
