# Responsibilities of the Service Owner, Customer Support, and Business Representative

A service incident does not end when the HTTP 5xx graph turns green. Users may still fail to complete payments, orders may remain stuck, enterprise customers may still be missing data, or a decision to temporarily disable a feature may be impacting revenue. Therefore, **Incident Command** needs timely participation from three groups that complement the technical response team: the **Service Owner**, **Customer Support (CS)**, and the **Business Representative**.

The Service Owner understands what the system was designed to deliver, its dependencies, reliability objectives, and long-term technical risks. Customer Support sees the incident through real user experiences, concrete cases, and the questions customers are actively asking. The Business Representative helps identify which functions carry the highest business impact, which decisions require risk-acceptance authority, and which commitments with customers or partners are affected. Together, these three perspectives help the **Incident Commander (IC)** prioritize accurately, the **Technical Lead (TL)** select appropriate mitigations, and the **Communications Lead** deliver trustworthy updates.

This lesson sits in the **Incident Command** section of the **DEVOPS_INCIDENT_MANAGEMENT** module: building service incident management capabilities from detection, impact classification, and Incident Command to investigation, mitigation, and recovery verification—alongside emergency communications, blameless postmortems, runbook improvement, and response drills. The delegation models, thresholds, and timeframes in this lesson are illustrative. **Actual authority must always follow organizational policy and formal delegation.**

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish the responsibilities, fact sources, and authority boundaries of the Service Owner, Customer Support, and Business Representative during an incident.
2. Coordinate these three roles with the IC, TL, change executor, and Communications Lead to confirm impact scope, evaluate mitigations, and verify recovery.
3. Collect customer reports safely, convert them into verifiable investigative signals, and supply consistent guidance to support queues.
4. Quantify technical and business impact without equating request error rate with the percentage of affected customers.
5. Handle decisions involving feature throttling/disabling, data risks, customer commitments, and post-recovery backlog.
6. Build checklists, handoff packages, and blameless postmortem inputs to improve runbooks and drills.

## 1. Three Perspectives Serving Recovery

Imagine users reporting "charged but no order created." Engineering may see API errors, yet that metric alone cannot answer whether customers lost money. At that moment:

| Role | Primary perspective | Core questions |
| --- | --- | --- |
| **Service Owner** | Service, dependency structure, reliability level, data correctness, post-incident operations. | "Which commitments is the service failing to meet? Which part can be restored safely? What risks remain unresolved?" |
| **Customer Support (CS)** | Real user experience, ticket volume and types, specific customers, support accessibility, guidance needs. | "What are customers experiencing? What answer can we give right now without putting them at further risk?" |
| **Business Representative** | Critical business flows, operational/financial impact, partner commitments, product priorities, delegated risk-acceptance authority. | "Which impact must be prioritized first? Which decisions involve customer, financial, legal, or operational trade-offs?" |

These three roles **are not three co-commanders**. The IC holds overall incident coordination accountability; the TL leads technical solutions; only authorized executors deploy changes; the Communications Lead coordinates content and publishing channels. The Service Owner, CS, and Business Representative provide data, recommendations, confirmations, and approvals **within their delegated authority**.

One person may wear two hats in a small organization. However, **wearing multiple hats does not automatically grant authority** to approve production changes, accept data loss, promise compensation, or issue legal statements.

## 2. Service Owner: Accountability for Serviceability and Residual Risk

The **Service Owner** is accountable for the lifecycle and service level of a service—either an individual or a team with a named point of contact. Depending on the organization, this may be an engineering manager, owning development team, Platform Owner, or designee in the service catalog. **The Service Owner is not automatically the IC, TL, or authorized to log into production.**

### 2.1. Pre-Incident: Preparing So Other Teams Can Respond

The Service Owner is responsible for driving preparation and maintenance of baseline artifacts:

- **Service catalog and ownership:** service name, primary user flows, primary/backup owners, on-call schedule, escalation path, criticality tier.
- **Dependency map:** APIs, databases, queues, caches, networking, identity, payment partners, deployment regions, and points of cascading failure.
- **Metrics and reliability targets:** SLIs/SLOs and dashboards; how to read error rate, latency, throughput, saturation, transaction completion rate, and data lag. SLOs are operational targets, not automatically contractual SLA commitments.
- **Runbooks:** failure recognition, health checks, safe rollback, failover, change limits, approval authorities, fallback options, and abort criteria.
- **Data risks:** schema compatibility, idempotency properties, retries, RPO/RTO where applicable, consistency, and reconciliation methods when incidents touch financial flows.
- **Recovery verification capability:** synthetic checks, user-journey tests, backlog dashboards, transaction validation, and post-change signals.
- **Drill scenarios:** single-region loss, dependency failure, queue backlog, incompatible rollback, or duplicate data write signals.

The Service Owner does not have to build every piece personally. Their accountability is ensuring **execution owners, due dates, and verification mechanisms** exist; gaps in runbooks or observability must enter improvement backlogs.

### 2.2. During an Incident: Confirming Service Bounds and Supporting Options

When summoned, the Service Owner should quickly provide the IC/TL with:

1. **Service scope:** which functions are most critical, affected regions/tenants/APIs, notable contracts or data flows.
2. **Architecture and dependencies:** bottlenecks, logical recovery order, operations that could widen blast radius.
3. **Recent change status:** releases, configs, migrations, feature flags, infrastructure changes, and evidence links—without turning temporal overlap into causal proof.
4. **Safety boundaries:** rollback compatibility, anti-duplication invariants, data-loss risks, backup-region capacity limits, and failover conditions.
5. **Verification criteria:** which metrics and user journeys must be normal to consider the service recovered; which backlogs require continued watching.
6. **Residual risks:** potentially degraded regions, stuck transactions, data needing reconciliation, disabled features; who owns them after IC closes the incident.

For example, the TL proposes rolling back the payment app from r42 to r41. The Service Owner helps check whether r42 wrote new data structures or ran backward-incompatible migrations; if so, DBA/data owner coordination is needed before acting. The Service Owner **does not automatically approve rollback** simply by knowing the system. Approval levels must follow the emergency change policy and delegated authority.

### 2.3. Recommendation Authority and Approval Limits

| Decision | How Service Owner contributes | Authority boundary |
| --- | --- | --- |
| Expand investigation to a dependent system? | Identifies dependency and brings in specialists. | IC coordinates responders and overall incident priority. |
| Temporarily disable a feature flag? | Evaluates technical impact, reversibility, and lost functionality. | Only authorized persons execute; approval still applies if required by policy. |
| Run the application in read-only mode? | Confirms data, load, and service bounds. | Requires business-impact evaluation and approval when altering customer capabilities. |
| Fail over database regions? | Supplies replication state, consistency, RPO/RTO, runbook. | Data owner/DBA, Security, or other approvers may hold the decision. |
| Declare "recovered"? | Confirms whether the service's recovery criteria are met. | IC closes incident per process based on technical and business facts. |
| Accept post-incident backlog? | Lists risks, owners, due dates, monitoring measures. | Large/out-of-limit risks require authorized risk acceptance; cannot be silently ignored. |

If the primary Service Owner cannot join, a **backup** or escalation path to the owning team must exist. Never let an incident stall because an ownership map is outdated.

## 3. Customer Support: Voice of the User and Safe Assistance Hub

CS often spots symptoms missed by aggregate dashboards: a customer cohort unable to log in, payments showing ambiguous states, or a partner not receiving webhooks. However, **ticket count does not equal affected user count**: one customer may open multiple tickets, one ticket may represent thousands of users, and many affected users never file a report.

### 3.1. Detecting, Triaging, and Escalating Incidents

CS needs criteria to recognize **signals requiring escalation to on-call/IC**, such as:

- Many similar requests within a short window, especially on critical business flows.
- An enterprise customer reporting total API integration failure or missing data transactions.
- Customers reporting **lost funds, duplicate orders, balance discrepancies, data loss**, or unauthorized access.
- A workaround applied from old guidance beginning to produce abnormal results.
- New tickets showing a scope, region, or cohort absent from current incident announcements.

Escalation paths must be clear: ticket system → Support Lead → on-call or IC per SEV/runbook. For suspected security or personal data issues, use the appropriate **Security/Privacy escalation** flow; do not wait for complete proof before raising initial signals.

### 3.2. Information to Collect from Reports

| Field | Example | Principle |
| --- | --- | --- |
| Timestamp and timezone | 10:07 ICT, or ISO 8601 with offset | Record customer observation time and intake time separately if different. |
| Customer flow | Login, checkout, order creation, webhook, report download | Describe behavior and expected vs. actual result. |
| Symptom | "Stuck on processing status"; shareable error code | Do not interpret into root cause. |
| Segmentable scope | Mobile app, browser, region, client version, account tier | Avoid labeling "everyone" without evidence. |
| Correlation IDs | System-issued request ID, transaction ID, or ticket ID | Use proper tools/access; reference IDs instead of copying sensitive data. |
| Business impact | Cannot complete transaction; one partner sync halted | Record only confirmed facts. |
| Guidance already given | Asked to wait for reconciliation; did not advise retrying | Helps TL assess secondary impact from support advice. |
| Response status | Replied / pending verification / escalated | Include owner and customer update time. |

**Never ask customers to send passwords, OTPs, tokens, full card details, API keys, or sensitive data into chat/tickets.** When identity or transaction verification requires sensitive data, use organizationally approved, access-controlled intake flows. When sharing into incident channels, prefer access-controlled reference IDs, aggregated counts, or minimized identifiers.

### 3.3. Turning Tickets into Investigative Signals

CS should summarize by **error pattern and time** rather than pasting raw customer conversations. A helpful update to TL/IC looks like:

~~~text
10:15 ICT | Support signal | INC-042
In the past 10 minutes: 24 tickets on incomplete checkout.
Most reports from mobile app; true user scope not yet determined.
7 cases report funds deducted without order status appearing.
Not concluding lost/duplicate transactions; routed to authorized reconciliation flow.
Sample request/transaction IDs: [access-restricted ticket link].
New impact differing from prior notice: potential cohort of ambiguous-state transactions.
Ask: TL to verify payment state and IC to review impact severity.
~~~

CS should **deduplicate** when counting tickets, group by symptom, and update when new patterns emerge. Conversely, if TL detects a failure class in telemetry before CS receives tickets, that signal still warrants attention: **customer silence does not prove a healthy service**.

### 3.4. Responding to Customers and Controlling Workarounds

CS uses **verified FAQs, macros, and status pages** from Communications Lead/IC/TL. CS may explain impact and support steps within policy, but:

- Never promise ETAs, root cause, compensation, or "no data lost" before verification and approval.
- Never invent workarounds like "try paying 3 times," "clear transaction history," or "switch accounts" if they risk data drift or duplicates.
- Never tell customers to re-initiate a transaction while the prior transaction's state is unclear, unless safe verified instructions exist.
- Never disclose other users' data or sensitive infrastructure details.
- Whenever notices change, audit active macros so outdated answers stop circulating.

Example appropriate reply during checkout disruption:

> "We have recorded an issue where some transactions are not completing or not showing a final status. Our engineering team is verifying. If your transaction status is unclear, please do not retry until guided by our confirmed support process. We will update via [official channel] at [time]."

The "do not retry" instruction in this example must be verified by business and technical teams as appropriate for the actual system. CS's goal is **reducing uncertainty and preventing additional harm**, not unilaterally deciding product policy.

## 4. Business Representative: Quantifying Value, Impact, and Decision Authority

The **Business Representative** represents the affected product, business operations, or customer relationships. Depending on structure, this may be a Product Owner, Operations Manager, Payments Lead, order fulfillment lead, partner contract owner, or delegated operations lead.

This role is essential when a technical measure alters **customer experience or business capability**: switching to read-only, pausing checkout, queuing processing, delaying orders, disabling an integration, or reprocessing backlogged transactions.

### 4.1. Identifying Real Business Impact

A solid impact brief may cover:

- **Affected flows:** checkout, authentication, ordering, reconciliation, reporting, fulfillment, partner APIs.
- **Who is affected:** new/existing users, paying customers, specific partners, regions, or tiers; estimate confidence level.
- **Immediate consequences:** unable to transact, degraded processing, manual workarounds required, rising support load, halted operations.
- **Ongoing consequences:** order backlog, unreconciled transactions, data drift, manual cleanup needed after systems recover.
- **Time-sensitive milestones:** accounting cutoffs, settlement windows, campaigns, contractual SLAs, or real sourced business deadlines.
- **Risks and decisions needing authority:** continue accepting orders despite slowness, disable feature to protect data, switch to backup vendor, issue refunds, or alter service level.

Never cite a single "lost revenue" figure without basis. Failed requests, failed checkouts, uncreated orders, and actual lost revenue **are distinct**. The Business Representative must state estimation methodology, assumptions, and verifiers.

### 4.2. Driving Priorities Based on Consequences

Example: simultaneously, product search is slow and payment confirmation is failing. The Business Representative might state:

> "Based on current observations, payment errors leave transactions stuck and risk customers retrying; recommend prioritizing payment correctness ahead of search optimization. Product/Payments will supply transaction success rates and the list of cases needing reconciliation."

This is a **business-impact-based priority recommendation**. The IC balances it against safety risks, technical scope, user conditions, and execution capacity; the TL selects the technical solution. The Business Representative does not directly order an operator to execute a change outside process.

### 4.3. Risk Acceptance Requires an Authorized Signer

A decision such as "temporarily disable checkout to prevent duplicate transactions" may be right for data safety while causing revenue loss. Decision makers must weigh both **harm of continuing** and **harm of stopping**. The Business Representative may hold delegated approval for certain trade-offs; otherwise, summon the exact risk-acceptance authority.

| Trade-off | Facts to evaluate | Who must participate |
| --- | --- | --- |
| Allow order intake with degraded processing | Duplicate-order risk, state consistency capability, queue endurance. | TL, Service Owner, Business Representative, IC; approver if needed. |
| Switch to read-only mode | Temporarily lost functionality, user-facing messaging, re-enable path. | Service Owner/TL evaluate; business authority decides feature impact; IC coordinates. |
| Switch to backup payment provider | Cost, rate limits, transaction compatibility, compliance, contracts. | Payment Owner, Security/Compliance/Legal if needed, TL, designated approver. |
| Promote partially synced backup data | RPO/replication lag, data-loss or drift risk, reconciliation ability. | Data Owner/DBA, Service Owner, authorized risk acceptor. |
| Promise compensation or SLA credits | Contract terms, customer scope, obligations, cost. | Business/Account Owner, Legal/Finance per policy, Communications Lead. |

**Emergency status does not grant extra approval authority.** If the authorized person cannot be reached, record the blocker, escalate via emergency policy, and consider safe options within existing authority.

## 5. Coordinating with Incident Commander, TL, and Communications Lead

To prevent "too many commanders," each role feeds inputs to the right place and receives closed-loop feedback.

~~~mermaid
flowchart TD
    CS["Customer Support: voice of the customer"] --> IMP["Verified impact facts"]
    SO["Service Owner: architecture, reliability, safety bounds"] --> OPT["Technical options and risks"]
    BR["Business Representative: critical flows, commitments, trade-offs"] --> PRI["Business priorities and authority"]
    IMP --> IC["Incident Commander: coordination and priorities"]
    OPT --> TL["Technical Lead: technical solution choice"]
    TL --> IC
    PRI --> IC
    IC --> DEC["Response plan, owners, checkpoints, escalations"]
    DEC --> OP["Authorized/approved operator executes change"]
    OP --> VER["Verify metrics + customer journeys"]
    VER --> SO
    VER --> CS
    VER --> BR
    SO --> IC
    CS --> IC
    BR --> IC
    IC --> COMMS["Communications Lead: approved messaging"]
    COMMS --> CS
    COMMS --> OUT["Stakeholders, partners, and status page"]
~~~

This model emphasizes **information and verification flow**, not mandating every action pass through the same approver. Emergency change and Security/Privacy procedures still apply where relevant.

### Reference Responsibility Matrix

Legend: **CO** = coordinates; **DM** = domain owner; **EX** = executes within authority; **VF** = verifies facts; **CS** = consulted; **AP** = approves if delegated by the organization. Not a legal matrix or formal RACI.

| Activity | IC | TL / Operator | Service Owner | CS | Business Representative | Comms Lead |
| --- | --- | --- | --- | --- | --- | --- |
| Declare incident and classify SEV | CO | VF technical | CS | Supplies reports | CS impact | Receives status to communicate |
| Analyze cause and solutions | CO | DM / EX | DM on service architecture | Supplies real cases | CS priorities | Tracks verified facts |
| Estimate user impact | Synthesizes | VF telemetry | VF service scope | VF reports | VF business | Frames by audience |
| Select mitigation measure | CO priority | DM, proposes & EX if authorized | Advises technical risk | CS customer impact | CS/AP per delegation | Prepares messaging |
| Approve production change | Coordinates process | Does not bypass | AP only if delegated | — | AP only if authorized | — |
| Customer guidance | Aligns priority | VF safe workaround | VF service bounds | EX per playbook | VF business impact | Drafts/publishes approved copy |
| Verify business recovery | CO synthesis | VF metrics & technical | VF service health | VF reports/tickets | VF transactions & workflows | Updates status per decision |
| Move residual risks to follow-up | CO owner | VF technical | Takes service ownership | Takes follow-up tickets | Takes business/reconciliation | Hands off comms commitments |

The **AP** marker applies **only when that authority is explicitly documented**. In many organizations, the change approver, legal notice approver, and financial risk acceptor are distinct roles outside this table.

### Closed-Loop Communication

1. CS reports: "12 more checkout tickets with unclear status; 4 customers worried about duplicate charges."
2. IC acknowledges, tasks TL/Service Owner to verify data state; Business Representative checks priority and order impact.
3. TL reports technical facts with timestamps and links; Service Owner confirms safe recovery conditions.
4. Business Representative reports customer risk, recommends throttling/disabling actions or escalations.
5. IC locks priorities, owners, checkpoints, and required approvers; Communications Lead standardizes messaging.
6. CS reads back official guidance, applies to tickets; feeds any cases diverging from hypotheses back into the incident record.

Every loop must have **an accountable person and expected deliverable**; avoid "handed off to engineering" followed by silence.

## 6. Impact Assessment: Separating Technical Signals from Real Experience

Severity should not rely on a single error chart. Teams must combine **technical figures, business flows, duration, and certainty level** per organizational SEV criteria.

### 6.1. Non-Interchangeable Measures

| Measure | Question answered | Interpretation limits |
| --- | --- | --- |
| **Request error rate** | How many requests failed in the window? | One customer may send hundreds of requests; retries inflate error counts. |
| **Unique affected users** | How many distinct users/accounts are observed affected? | Requires defining "affected," deduplicating, and respecting data access controls. |
| **Transaction success rate** | How many business transactions completed with valid final state? | An HTTP 200 does not guarantee order, payment, or callback finished. |
| **Backlog/queue lag** | How much work is queued and delayed? | A service may accept new requests fine while old work sits unprocessed. |
| **Support volume** | What issues are customers reporting; any new signals? | Tickets suffer sampling bias, duplicates, and depend on whether users report. |
| **Business throughput** | How are order creation, fulfillment, payment, reconciliation rates shifting? | Influenced by seasonality, campaigns, operating cycles, and external factors. |
| **Contractual/operational deadlines** | Which commitments or business cutoffs risk breach? | Must verify exact terms and cutoffs; do not infer legal duties. |

Example: over 10 minutes there are 10,000 checkout API calls and 2,000 errors. **Request error rate = 20%** in that window. You cannot conclude **20% of customers** were affected or **20% of revenue** was lost. One customer may retry repeatedly; some failures succeed on retry; some orders remain in an unclear state.

### 6.2. Making Responsible Estimates

The Business Representative and CS collaborate with Service Owner/TL to record:

- **Time window** and timezone: e.g., 10:00–10:10 ICT, never "just now."
- **Unit measured:** requests, sessions, unique users, orders, payment transactions, or webhooks.
- **Source and method:** dashboards, access-controlled logs, order system, reconciliation, aggregated tickets.
- **Confidence level:** verified, preliminary estimate, or under check; what missing data or lag could skew results.
- **Scope:** region, version, tenant, customer cohort, platform, or affected function.
- **Consequence:** inability to complete flow, data needing reconciliation, and required follow-up actions.

Sample impact update:

~~~text
INC-042 | Impact assessment at 10:18 ICT
Technical: checkout-api region-a has 20% 5xx requests (10:00–10:10).
Customer: Support logged 38 checkout tickets in 20 minutes;
          unique affected user count not yet reliably determined.
Business: order completion rate is down vs. same-window baseline;
          pending-reconciliation orders being checked by Product/Payments.
Unknowns: have any transactions been duplicated or dropped? Cannot confirm yet.
Verification owners: Checkout TL (metrics), CS Lead (tickets),
                     Payments Owner (reconciliation), Service Owner (service health).
Next checkpoint: 10:30 ICT.
~~~

**When facts conflict**, never pick the "prettiest" source. For instance, 5xx dropped while Support still reports failing checkouts: check app versions, regions, ticket lag, customer segments, retries, and business errors hidden behind non-5xx HTTP statuses.

## 7. Coordination Lifecycle Across an Incident

| Phase | Service Owner | Customer Support | Business Representative | Connection to Incident Command |
| --- | --- | --- | --- | --- |
| **Detection / assessment** | Identifies service, dependencies, anomaly signals, on-call. | Intakes and triages reports, escalates signals per runbook. | Identifies critical business flows and cutoffs. | IC synthesizes, confirms SEV and who to summon. |
| **Establish command** | Assigns service-fluent contact, supplies runbook and dashboards. | Assigns Support Lead and ticket channel, tags incident ID. | Assigns business lead / appropriate approver. | IC assigns roles, owners, checkpoints, comms cadence. |
| **Investigation** | Explains architecture, evaluates hypotheses and data risks. | Aggregates symptoms, safe request IDs, new reports. | Verifies impact across business flows and commitments. | TL leads technicals; IC shifts priorities as impact changes. |
| **Mitigation** | Evaluates blast radius, compatibility, fallback. | Updates FAQ, avoids unverified workarounds. | Proposes evidence-based trade-offs, mobilizes approval authority. | IC coordinates; authorized operator executes; Comms sends approved updates. |
| **Recovery monitoring** | Confirms SLIs, dependencies, backlog, service health. | Checks new tickets, still-failing users, guidance outcomes. | Confirms live transactions/flows, backlog reconciliation work. | IC evaluates resolved criteria; assigns residual risks. |
| **Closure / post-incident** | Takes service and runbook improvement items. | Closes out backlog ticket handling, supplies customer insights. | Approves aftermath remediation per authority, prioritizes follow-ups. | Timeline, blameless postmortem, owners/due dates, next drill. |

### Verification Sequence Before Declaring Recovery

~~~mermaid
sequenceDiagram
    participant TL as Technical Lead
    participant SO as Service Owner
    participant CS as Customer Support
    participant BR as Business Representative
    participant IC as Incident Commander
    participant CL as Communications Lead
    TL->>SO: Metrics, applied changes, remaining technical risks
    SO-->>IC: Confirm service health, dependencies, and limits
    CS-->>IC: New tickets, remaining error patterns, cases needing help
    BR-->>IC: Business flow status, transactions/reconciliation, impact level
    IC->>IC: Check against recovery criteria and residual risk
    alt Criteria met
        IC->>CL: Confirm resolved status and publishable content
        CL->>CS: Updated FAQ/status page, support instructions
    else Criteria not met
        IC->>TL: Assign continued verification or mitigation
        IC->>CL: Maintain appropriate status, set next update time
    end
~~~

This sequence is an illustrative coordination flow. Some steps may run in parallel; **it is not necessary to wait for every customer ticket to close** before closing an incident if service impact is confirmed recovered and backlog has owners and risk acceptance under proper authority. Conversely, falling HTTP 5xx alone is insufficient if transactions are still failing.

## 8. Tough Decisions Requiring Transparency and Proper Authority

### 8.1. Temporarily Disabling a Feature to Protect Data

The system is still accepting payments, yet signs indicate webhooks are replaying and writing duplicates. The TL may propose **temporarily pausing new transactions** to stop further harm; the Service Owner evaluates safe shutoff and maintaining read access; the Business Representative quantifies revenue, operational, and customer impact; CS identifies safe customer guidance; the IC coordinates the decision and approval authority.

A sound proposal covers:

| Component | Questions to answer |
| --- | --- |
| **Current situation** | What impact and evidence exist now? What remains unknown? |
| **If we continue** | Could duplicate transactions, data drift, or wider blast radius occur? |
| **If we pause** | Which functions, user cohorts, deadlines/commitments are impacted? |
| **Narrowing options** | Can we block only one flow/tenant/region/transaction type? |
| **Decision authority** | Who approves the technical change, and who accepts the business impact? |
| **Re-enable criteria** | What evidence guarantees the feature can be turned back on safely? |
| **Notice / support** | What do customers need to know and do during the pause? |

When critical data is missing, state uncertainty explicitly. Never assume "business as usual" is always better than "controlled pause," or vice versa.

### 8.2. Partial Recovery and Handling Residual Backlog

The new checkout API may be working again while **orders created before rollback remain unreconciled**. At that point:

- Service Owner and TL verify the new path is stable, watching metrics and backlogs.
- Business Representative establishes reconciliation ownership, prioritizing cases with lost-funds risk or operational impact.
- CS groups open tickets, shares approved guidance, and triages customers with unclear transactions.
- IC decides whether to keep the incident open or transition remaining work to follow-up per agreed **resolved criteria and risk levels**.
- Comms Lead states accurately "new checkout functionality has recovered; we continue processing earlier affected transactions"—never claiming "all transactions are complete" unless true.

### 8.3. Incidents Involving Security/Privacy or Legal Issues

If CS reports users seeing another account's data, immediately alert security leads and the IC per procedure. The Service Owner helps scope the system, the TL gathers evidence under security guidance, the Business Representative assists evaluating affected parties/commitments, and CS protects personal data in tickets. External disclosures, breach scope claims, and remediation promises are controlled by Security/Privacy/Legal and authorized delegates.

Never let the Business Representative or CS self-confirm "no data leaked" just because no alert fired. Never share sensitive evidence in open channels or attempt to delete logs to "clean up" before investigation.

## 9. End-to-End Scenario: Checkout Errors, Stuck Orders, and Throttling Decision

*Hypothetical scenario for practice; figures, SEV levels, times, and roles are illustrative and not thresholds of a real system.*

### 9.1. Context

An e-commerce platform processes orders via `checkout-api`, an order-creation queue, and an external payment provider. After a change at **09:00 ICT**, HTTP 5xx rate rises from **0.3% to 24%** in region A. At **09:06**, Support begins receiving "charged but no order shown" tickets. The IC declares **provisional SEV-2** per assumed internal runbook, opens an incident channel, and summons TL, Service Owner, CS Lead, Payments/Product rep, Communications Lead, and Scribe.

**Core risk:** it is unclear whether payments succeeded at the provider while internal order records failed to sync, or if it is merely a display error; customers might retry payment.

### 9.2. Time-Ordered Coordination

| Time (ICT) | Progression and evidence | Contributions of the three roles |
| --- | --- | --- |
| **09:06** | Support receives multiple unclear-transaction reports. | CS Lead groups tickets, captures reference IDs via authorized channel, escalates; never asks customers for card info. |
| **09:09** | IC opens incident, requests impact assessment. | Service Owner maps payment → order flow and dependencies; Payments Owner checks reconciliation; CS supplies symptom clusters. |
| **09:13** | Region A 5xx at 24%; insufficient proof for root cause. | Service Owner supplies dashboards and release state; CS reports ticket spike; Business Representative describes impacted order completion flow. |
| **09:17** | TL spots timeout change correlating with errors; proposes rollback. | Service Owner checks data, retry, and rollback compatibility. Business Representative evaluates impact if new transactions keep hitting region A. |
| **09:20** | Several transactions in ambiguous state; lost funds or duplicates unproven. | CS issues "do not retry until status checked" notice after TL/Payments verify. Business Representative requests prioritizing reconciliation. |
| **09:24** | Region-A-scoped rollback passes review with change approval per policy. | Service Owner confirms technical risk; authorized person executes; Business Representative logs interim impact. |
| **09:32** | Rollback completes; 5xx drops to 0.7%, yet order-creation backlog remains high. | Service Owner requests checking queue lag and idempotency. CS continues logging ambiguous-state tickets; Business Representative keeps reconciliation prioritized. |
| **09:50** | New test transactions pass; backlog shrinking though older cases remain. | Service Owner confirms service SLIs; Payments Owner confirms new path works; CS prepares reconciliation FAQ. |
| **10:10** | Recovery criteria met for new transactions; old cases have dedicated flow and owner. | IC assesses resolved conditions; Business Representative owns reconciliation plan; CS ensures open tickets have response times. |
| **10:15** | IC transitions state per policy and approves messaging. | Comms announces clearly scoped recovery; Service Owner takes technical improvements; CS and business continue backlog handling. |

Throughout the scenario, **24% request errors does not mean 24% of customers were affected**. Nor can anyone state "money was lost" or "no money was lost" before sufficient reconciliation data exists.

### 9.3. A Checkpoint with All Three Voices

~~~text
IC: What is current impact, and what decision is needed before 09:25?
TL: Region A checkout 5xx is 24%. Rollback is likely to reduce errors,
    but requires confirming data compatibility and transaction states.
Service Owner: Previous release is schema-compatible within checked scope.
               Must monitor queue and retry behavior post-rollback.
CS Lead: 31 checkout tickets in 15 minutes; 8 report unclear payment status.
         Unique affected user count unknown.
Business Representative: Order creation is impacted; priority is preventing
                         customers from retrying and creating duplicates. Payments
                         will reconcile ambiguous cases and report at 09:40.
IC: I prioritize the evaluated rollback option. TL continues preflight;
    operator executes only once fully approved. Comms prepares customer update
    based on verified facts without promising an ETA.
Scribe: Recorded owners, approval requirements, risks, abort criteria, and checkpoint.
~~~

Without CS, the team easily misses ambiguous transactions; without the Business Representative, the team might treat falling error rates as "done"; without the Service Owner, the team might under-assess rollback data compatibility.

### 9.4. Four Questions Before Moving to Resolved

1. **Service Owner/TL:** is new checkout stable against SLIs and core tests? Any anomalies in dependencies, queues, or data?
2. **CS Lead:** are new tickets with the same symptom still arriving? Do new ticket patterns indicate cohorts still impacted? Is active guidance safe?
3. **Business Representative/Payments:** are new transactions completing accurately? Do backlogged cases have clear owners, priorities, and reconciliation/remediation processes?
4. **IC:** do evidence and remaining risks satisfy incident closure criteria; what risk acceptances are needed; what limits must the final notice state?

If evidence is insufficient, maintain an appropriate monitoring/mitigating status. If sufficient and residual work has owners, closing the incident does not erase post-incident remediation accountability.

## 10. Communications and Cross-Tier Handoffs

The **Communications Lead** owns the cadence and workflow for drafting/publishing approved notices. The three roles in this lesson must contribute to message accuracy:

- **Service Owner:** confirms which service, which region, change status, recovery extent, and technical bounds.
- **CS Lead:** what customers are asking, new reports, whether guidance and FAQs fit.
- **Business Representative:** transaction impact, partner commitments, actions users may need to take, remaining pending items.

### Sample Customer Support Update

~~~text
INCIDENT: INC-042 | 09:35 ICT | Status: monitoring after rollback
Verified: checkout functionality has improved; error rate is declining.
Unverified: final status of some transactions prior to the change time.
Guidance confirmed by TL/Payments: do not instruct customers to retry
transactions with unclear status; use official reconciliation check flow.
Cases to escalate: signs of duplicate charges, balance errors, cross-account data,
or enterprise customers with halted operations.
Ticket monitoring owner: Support Lead.
Reconciliation owner: Payments/Product Owner.
Next update: 09:50 ICT; status page [official link].
~~~

The message above is illustrative. "Do not retry" must rest on appropriate business and technical evaluation rather than serving as blanket advice for every system.

### Sample Leadership and Business Update

~~~text
INC-042 | 09:35 ICT | Provisional SEV-2
Impact: region A checkout errors since approx. 09:00; 5xx dropped post-rollback.
Limits: no exact unique affected user count yet; reconciling ambiguous-status
transactions, financial impact not concluded.
Priority: verify new transactions, process backlog by risk level.
Decision needed: if temporarily throttling a flow is required, identify business approver.
Owners: TL/Service Owner (technical), Payments (reconciliation), CS (tickets).
Checkpoint: 09:50 ICT; no confirmed ETA yet for complete backlog cleanup.
~~~

Never share estimated dollar figures or VIP customer names in broad channels without permission. When customers have custom notification clauses, coordinate with account owners and contractual notification workflows.

## 11. Shift Handoff and Post-Recovery Risks

All three roles must hand off **verified facts, open unknowns, and who owns what next**. Saying "incident is over" is inadequate for the next shift if data still needs remediation.

### Service Owner Handoff

- Current version/config state, applied changes, and logged change links.
- SLIs, dashboards, stability duration, dependencies still at risk, queues/data needing monitoring.
- Temporary feature flags/operating modes still active and criteria to re-enable.
- Ongoing engineering work, owners, due dates, approvals, and stop plan if symptoms recur.

### Customer Support Handoff

- Open ticket counts by **symptom type**, new ticket trend, customer groups still awaiting replies.
- Current FAQ/macros, published notices, active update promises.
- High-risk tickets and access-restricted escalation paths; never copy sensitive data to broad docs.
- Criteria allowing tickets to close or confirming customer resolution.

### Business Representative Handoff

- Verified business impact, measurements, and estimation limits.
- Approved risk decisions, approvers, and expiration conditions.
- Remediation work: reconciliation, policy-based refunds, partner notices, stuck-order handling.
- Owners/due dates, next approval paths, executive update schedule, potentially affected contracts.

### Shared Handoff Form

~~~text
INCIDENT: [ID] | SEV: [level] | Status: [...]
Current IC/TL/COMMS: [...]
SERVICE OWNER: [on-call + backup]
SUPPORT LEAD: [on-call + backup]
BUSINESS REPRESENTATIVE: [role + authority]
VERIFIED CUSTOMER IMPACT: [...]
BUSINESS IMPACT / BOUNDED ESTIMATE: [...]
EXECUTED TECHNICAL CHANGES: [link, residual risk]
UNRESOLVED TRANSACTIONS/DATA/TICKETS: [count, owner, priority]
APPROVED CUSTOMER SUPPORT GUIDANCE: [FAQ link]
ACTIVE APPROVALS / RISK ACCEPTANCES: [...]
NEXT CHECKPOINT / UPDATE SCHEDULE: [time + timezone]
CLOSURE CRITERIA FOR BACKLOG: [...]
INCOMING HANDOFF CONFIRMATION: [...]
~~~

## 12. Blameless Postmortem: Spotting Cross-Team Gaps

After recovery, each role should supply evidence helping the team **understand conditions causing the incident and response delays**, instead of hunting for someone to blame.

| Perspective | Evidence brought to postmortem | Improvement questions |
| --- | --- | --- |
| **Service Owner** | Architecture, dependencies, alerts, runbooks, changes, SLIs, recovery risks. | Why didn't the system catch transaction state drift? What compatibility checks does the rollback runbook need? |
| **Customer Support** | Customer report timeline, ticket clusters, FAQs used, confusing or blocked guidance. | Why did customers spot a symptom before dashboards? What signals/instructions was CS missing? |
| **Business Representative** | Business flow trajectory, risk decisions, lingering impact, cutoffs/reconciliation. | Why was there no decision path for pausing checkout or handling ambiguous transactions? |
| **IC/TL/Comms/Scribe** | Decision log, escalation timestamps, mitigations, updates, recovery evidence. | Which coordination/approval step caused delay, which message lacked basis, what needs redrilling? |

For example, replace "CS escalated too slowly" with "The escalation runbook lacked a threshold for clustered identical-symptom tickets; what trend auto-detection and direct paging path should we add?" Replace "Service Owner was unavailable" with adding backup owners and drilling scenarios where the primary does not answer.

### Turning Findings into Verifiable Actions

| Finding | Concrete action | Verification method |
| --- | --- | --- |
| 5xx dropped while orders stayed stuck | Add "completed orders" SLI, queue lag, and synthetic checkout to recovered criteria. | Game day simulating webhook failure while API stays healthy. |
| CS pinged individual engineers due to missing FAQ | Create status-based FAQ templates, approval owner, central update channel. | Drill 20 simulated tickets and check answer consistency. |
| Unclear who can authorize pausing checkout | Document primary/backup approvers and delegation scope in runbook. | Drill with primary approver unavailable. |
| Reconciliation backlog lacked owner after resolved | Create follow-up action with owner, due date, DoD, and progress reporting. | Verify tickets do not vanish when incident closes. |
| Customer impact misestimated from request counts | Standardize user/transaction counting method, recording source and confidence. | Practice reconciling metrics, support, and transaction data in drills. |

Every action needs **one accountable person, a due date, and completion criteria**. A postmortem succeeds when lessons turn into system and process changes, not just a narrative report.

## 13. Common Pitfalls

| Pitfall | Consequence | How to fix |
| --- | --- | --- |
| Service Owner acts as IC or self-approves all changes. | Dual command, overstepping authority. | Announce roles; IC coordinates, policy governs approval, TL owns technical domain. |
| CS dumps every raw ticket into incident channel. | Information noise, data-exposure risk, hard to spot trends. | Aggregate symptoms, timing, impact level; link access-controlled tickets. |
| Counting tickets or failed requests as affected users. | Overstates or understates impact. | Define unit and confidence; cross-check multiple sources. |
| Business Rep demands "fix by 10:00" without basis. | Creates false ETA, pressures engineering to trade safety for speed. | State real business deadline and ask for options/uncertainty; never invent ETAs. |
| Engineering closes when health checks turn green. | Misses stuck orders, data drift, or cohort-specific failures. | Verify user journeys and business states. |
| CS independently advises customers to retry payment. | Can create duplicate transactions/orders. | Use only workarounds verified by TL, Service Owner, and business. |
| Business Rep waives change process unilaterally. | Data-loss and audit risks. | Engage actual change approver, data owner, Security/Legal per policy. |
| Omitting uncertain scope in disclosures. | Users assume everything has been verified. | Distinguish verified, estimated, and unknown; update over time. |
| Treating data leaks like ordinary application bugs. | Misses specialized investigation and notification duties. | Trigger Security/Privacy response and enforce information access controls. |
| Nobody owns open tickets after resolved. | Customers remain impacted even after incident closure. | Hand off follow-up with owner, due date, verification, and reply schedule. |

## 14. Role-Based Response Checklists

### Service Owner

- [ ] I know relevant services, dependencies, on-call responders, and escalation paths.
- [ ] I provided dashboards, applicable SLIs/SLOs, runbooks, and recovery verification criteria.
- [ ] I separate technical hypotheses from verified facts.
- [ ] I flagged data, version, queue, retry, failover, and blast-radius risks to TL/IC.
- [ ] I confirmed change approval authorities and prerequisites instead of assuming from job titles.
- [ ] I assisted checking business flows, dependencies, and side effects post-mitigation.
- [ ] Residual risks have owners, due dates, monitoring plans, and follow-up runbooks.

### Customer Support

- [ ] I escalated suspected incident signals per runbook thresholds and tagged incident IDs on ticket clusters.
- [ ] Tickets are grouped by symptom, time, and scope; duplicates removed in counts.
- [ ] I use only authorized reference IDs/data; never collect secrets or card numbers in chat.
- [ ] I routed lost funds, duplicate orders, data loss, or suspected security reports via proper paths.
- [ ] All customer guidance is verified and aligned with Comms/Product/TL.
- [ ] I do not promise ETAs, state root causes, or commit compensation policy.
- [ ] Open tickets have owners, reply deadlines, and outcome verification methods.

### Business Representative

- [ ] I specified which functions and customer/partner cohorts are critical and why.
- [ ] I stated impact with measurement unit, source, time window, and certainty level.
- [ ] I clarified real deadlines/commitments affecting response priority.
- [ ] For business trade-offs, I presented benefits, costs, risks, and approvers.
- [ ] I do not substitute for technical change approvers, Data Owners, Security, or Legal.
- [ ] I verified business flows post-mitigation, covering both new and legacy transactions if relevant.
- [ ] I accepted ownership for reconciliation, backlog handling, partner commitments, and post-incident actions.

### Joint Checklist Before Transitioning to Recovery

- [ ] IC/TL/Service Owner agree on current technical state and supporting evidence.
- [ ] CS confirms no significant new uninvestigated symptom clusters remain.
- [ ] Business Representative confirms core business flows work or residual risks are handled under proper authority.
- [ ] Communications Lead knows accurately what recovered and what remains backlogged.
- [ ] Owners and deadlines for tickets, reconciliation, and post-incident investigation are recorded.
- [ ] Organizational resolved criteria are met; decision and timestamp logged in timeline.

## 15. Scenario Exercises and Evaluation Hints

### Exercise A — Three Conflicting Data Sources

TL reports HTTP 5xx down to 0.4%. CS still gets "no order created" reports. Business Representative sees new order creation below baseline. What must the Service Owner check and how should the IC decide?

*Hint:* Check transaction completion rate, queue lag, webhooks, payment/order state, region/tenant segmentation, and metric lag. CS supplies safe ticket samples; business verifies order counts over matching windows. IC holds monitoring or active response until criteria pass; never close solely on 5xx.

### Exercise B — Customer Asks If Money Was Lost

CS receives a ticket reporting a double charge while the UI shows only one order. Reconciliation results are not ready yet. Write two replies: one to the customer, one internal escalation.

*Hint for customer:* "We have received your report of an inconsistent transaction status and routed it to our specialist team for review. We do not yet have enough data to confirm the final outcome; you will receive a response via [support channel] by [approved update time]."

*Hint internal:* "Ticket [access-restricted ID] reports suspected duplicate payment charge; need Payments/Data Owner reconciliation, risk evaluation, and IC alert if error pattern widens." Never paste card numbers or sensitive data into the incident channel.

### Exercise C — Pause Feature or Keep Taking Orders?

Checkout still accepts transactions but double-processes some cases. TL proposes disabling the new payment flow to protect data; sales wants to continue because of an active campaign. Who decides?

*Hint:* TL/Service Owner present technical risk, scope, and mitigations; Business Representative quantifies business impact and finds the **risk-acceptance authority**; IC coordinates priorities, changes, and escalations. Operator acts only after required approvals. Do not treat one role's preference as sufficient to waive safety limits.

### Exercise D — Confirming Recovery with Backlog Remaining

The API runs stably across the required observation window, yet 65 transactions still need reconciliation. Define conditions to move to resolved and responsibilities that continue.

*Hint:* Verify new transactions, current impact, and team resolved criteria; assess risk/impact of the 65 transactions. If policy allows resolved once the system is stable and backlog has an owner, deadline, handling workflow/approval, the IC may close the incident with clear scope limits. CS/Business/Payments remain accountable for resolving and updating affected customers.

### Exercise E — Ownership Gap Drill

During a game day, the primary Service Owner does not answer, CS has 30 matching tickets, the Product Owner is on leave, and a partner demands an ETA. Build a short table listing: **backup roles to page**, **publishable facts**, **what cannot be concluded**, **next update time**, and **required authority to locate**.

*Hint:* The goal is assessing whether runbooks cover backup owners, Support escalation paths, business approvers, and Communications Lead. Never let on-call promise an ETA just to appease a partner; log missing-authority decisions as blockers for IC action.

## Key Takeaways

**The Service Owner ensures someone understands and owns service reliability; Customer Support brings real customer experience into the response room and guides users safely; the Business Representative clarifies business impact and authorized trade-off decisions.** The IC uses these three inputs to prioritize and coordinate, the TL leads solutions, authorized personnel execute changes, and the Communications Lead updates recipients. Recovery is confirmed by **both technical signals and business outcomes**, while customer cases and residual risks always retain accountable owners after the incident closes.
