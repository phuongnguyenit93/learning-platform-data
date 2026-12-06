# Recording Decisions, Rationale, and Accountable Owners

During incident response, operations teams must make decisions with incomplete information: should we roll back the latest deployment, temporarily disable a feature, shift traffic, scale resources, isolate a dependency, or keep investigating? A decision may be right in the context of the moment yet later prove unsuitable as new evidence emerges. If the discussion lives only in a meeting or chat channel, incoming responders struggle to see **who chose which option, why it made sense at the time, who was assigned to execute it, and what conditions would force a change of direction**.

This lesson belongs to the **Communications and Evidence** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module, where learners build skills from detection, impact classification, and Incident Command organization to investigation, mitigation, recovery verification, emergency communications, blameless postmortems, runbook improvements, and response drills. In this chain of activities, the **decision log** serves as the incident's operational memory: linking known facts, locked-in choices, execution accountability, and verification outcomes.

> **Principle:** A decision has operational value only if a reader can answer: **What was decided? When? Who had authority to lock it in? Based on what facts? What alternatives were weighed? Who executes it? How are success or failure verified? When must it be reconsidered?**

You do not need to find the root cause before taking action to reduce impact. Equally, you must never turn an unverified hypothesis into a "confirmed cause" merely because the team chose an action based on that hypothesis.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **observations**, **hypotheses**, **proposals**, **approved decisions**, **execution actions**, and **verification outcomes**.
2. Maintain a decision log aligned with the timeline, evidence log, and action tracker under the same Incident ID.
3. Clearly record the decision maker, authority scope, executor, outcome verifier, and communications owner.
4. Write evidence-backed rationale capturing notable alternatives, risks, preconditions, and uncertainties.
5. Pre-define verification criteria, time limits, stop conditions, and reversal plans for mitigation decisions.
6. Supersede, replace, or revoke decisions while preserving history and supporting shift handoffs.
7. Use the decision log to evaluate developments in blameless postmortems, update runbooks, and run response drills.

## 2. Why Record Decisions as a Separate Artifact?

Consider a hypothetical chat snippet during a payment incident:

~~~text
10:12 UTC | IC: Roll back gateway to v2.7.0.
10:14 UTC | Gateway Lead: Rollback started.
10:18 UTC | Deployment bot: Rollback complete.
10:20 UTC | On-call SRE: 5xx still high.
10:23 UTC | IC: Shift 10% canary to fallback payment route.
~~~

Simply pasting that chat into a document omits crucial details: what evidence did the IC rely on to approve the rollback? Was temporary rate limiting considered? Who checked the risks of switching to the backup provider? Must the measure be reversed if duplicate transactions appear? How do we tell checkout has recovered?

A **decision log** supplies those details in structured form. It also separates what was **decided** from what was **executed** and the **actual outcome**. In the example, "rollback complete" is evidence the deployment job finished; it does not prove users stopped seeing errors. "Shift 10% traffic" may be an approved decision, not yet proof the traffic shift occurred.

### 2.1. Record Types That Should Not Be Collapsed Into One

| Type | Question answered | Example |
| --- | --- | --- |
| **Observation / evidence** | Which source shows what? | "During 10:05–10:10 UTC, dashboard E1 measured checkout 5xx in sg at ~18%" |
| **Hypothesis** | What mechanism might explain the symptom? | "The new gateway release may have altered timeouts when calling provider P" |
| **Proposal** | What is someone suggesting we do? | "Technical Lead proposes rollback before rerouting traffic" |
| **Decision** | Who locked in doing or not doing what, within what scope? | "IC approved gateway rollback to v2.7.0 at 10:12 UTC" |
| **Action** | Who accepted and performs the task, and what is its status? | "Gateway Lead started rollback at 10:14 UTC; job completed 10:18 UTC" |
| **Outcome / verification** | What effect do measurements show? | "In the post-rollback window, 5xx stayed between 18–22%" |
| **Communication** | Who was notified, and when? | "Comms Lead sent internal update at 10:15 UTC" |

A decision *can* appear in the timeline as an "IC approved" event, while the full explanation belongs in a uniquely numbered entry in the decision log. The timeline points to that decision ID; the action tracker points to the same ID when assigning work.

### 2.2. Situations Requiring a Decision Record

Not every technical command needs a lengthy write-up. Prioritize clearly recording choices that affect:

- Severity and Incident Command scope: declaring the incident, changing severity, transferring roles, shift handoff, closing response.
- Technical mitigations: rollback, failover, traffic shifting, disabling feature flags, throttling/rate limiting, controlled degraded mode.
- Customers and data: pausing transactions, switching to read-only mode, reconciling or replaying requests, adjusting refund processes.
- Safety and security: changing authentication mechanisms, isolating components, handling sensitive data under dedicated authority.
- Communications: emergency notices, update cadence, corrections, or recovery announcements.
- Resource allocation: mobilizing specialist teams, escalations, decisions *not* to perform high-risk operations.

In particular, also record **decisions to defer or take no action** when the team weighed a major option. For example: "Hold off restarting the database due to high risk to in-flight transactions; revisit if error rate exceeds threshold X or evidence Y arrives."

## 3. Lifecycle of a Decision

Treat a decision as a stateful sequence rather than an isolated "agreed" comment.

~~~mermaid
flowchart TD
    A[Observe impact and question needing decision] --> B[Gather evidence, propose options]
    B --> C[Assess risks, alternatives, approval authority]
    C --> D{Authorized approver locked it in?}
    D -- No --> E[Proposal stays open, request data or escalate]
    E --> B
    D -- Yes --> F[Record Decision ID, approver, time, rationale]
    F --> G[Assign action owner and execution conditions]
    G --> H[Execute, log event time and evidence]
    H --> I[Measure outcome against defined criteria]
    I --> J{Criteria met and risk acceptable?}
    J -- Yes --> K[Confirm outcome, update status and comms]
    J -- No --> L[Reverse or create superseding decision]
    L --> F
    K --> M[Preserve history for handoff and postmortem]
~~~

In practice, some steps happen in parallel and at high speed. A team may have to decide within minutes because customers are impacted. However, **urgency does not remove the duty to clarify who approved, who executes, and what verifies success**. The Scribe can log a brief entry during execution and append timestamped details afterwards.

### 3.1. Statuses to Distinguish

| Status | Suggested meaning | Should not be read as |
| --- | --- | --- |
| `PROPOSED` | An option is under consideration | Already approved |
| `APPROVED` | Authorized role has signed off, possibly conditionally | Action has started |
| `IN_PROGRESS` | Owner has begun executing per decision | Measure is already effective |
| `IMPLEMENTED` | Execution step finished | Service has recovered |
| `VERIFIED_EFFECTIVE` | Pre-defined verification criteria met | Root cause is proven |
| `INEFFECTIVE` | Criteria not met or expected effect absent in observation window | Prior decision was necessarily irrational |
| `SUPERSEDED` | Replaced by a newer decision | Old history can be deleted |
| `CANCELLED` | Decision revoked prior to or during execution | Any effects were automatically undone |

These labels are **a data-organization pattern**. Incident tools may use different workflows; teams should define them clearly. A decision approved with unmet preconditions must be marked "not yet cleared for execution" rather than assuming the owner already has authority to run it immediately.

## 4. Minimum Structure of a Decision Log Entry

For a multi-role incident, use the following fields. Not all need completion in the first 30 seconds; fields lacking data must say `UNCONFIRMED`, never fabricated to fill the form.

| Field | What to record | Why it matters |
| --- | --- | --- |
| **Incident ID & Decision ID** | E.g., `INC-20261014-042 / D01` | Links the right incident and cross-references timeline/actions |
| **Question to decide** | "Should we roll back the gateway?" | Helps latecomers understand what problem the choice addresses |
| **Decided at (UTC)** | Time the authorized person locked it in | Reconstructs exact coordination sequence |
| **Recorded at (UTC)** | Time the Scribe entered it into the document | Identifies retrospective additions |
| **Decision maker / authority** | Approver, role, and basis of authority | Separates IC decision from specialist recommendation |
| **Decision & scope** | What to do or not do; service/region/version/traffic % | Prevents executing broader scope than approved |
| **Context, current impact** | Severity, user impact, priority objective | Evaluates the decision against information known then |
| **Known facts** | Links E1/E2, metrics, time windows, refuting observations | Traces the basis of reasoning |
| **Assumptions / unknowns** | Uncertainties on cause, data, or compatibility | Avoids presenting speculation as fact |
| **Alternatives considered** | Primary option and significant alternatives; why not chosen | Shows tradeoffs and prevents hindsight bias |
| **Risks, preconditions** | Blast radius, data impact, pre-execution check requirements | Lowers risk of the mitigation causing a new outage |
| **Action owner & checkpoint** | Responsible executor, start time / check deadline | Prevents unowned tasks |
| **Success / failure criteria** | Metrics, region/route, observation window, user journeys | Separates execution completion from outcome |
| **Reversal / replacement triggers** | Rollback/failback triggers, who signs off, reversal mechanism | Controls risk if outcome diverges from prediction |
| **Outcome & related decisions** | Pass/fail, timestamp, evidence, superseding decision | Closes verification loop and preserves history |
| **Communications** | Who must know, which notice was sent, timestamp | Prevents stakeholders from acting on stale status |

There is no need to invent an artificial "decision quality score." What matters is whether the data answers **was the decision reasonable under the conditions at the time**, and **did the measure prove effective**. Those are two independent questions.

### 4.1. Timestamp Rules

Record all milestones with full dates and timezones, preferring UTC in ISO 8601:

- `2026-10-14T10:12:00Z`: IC **approved** rollback.
- `2026-10-14T10:12:23Z`: Scribe **recorded** decision in document.
- `2026-10-14T10:14:00Z`: Gateway Lead **started** rollback job.
- `2026-10-14T10:18:00Z`: Rollback job **completed**.
- `2026-10-14T10:20:00Z`: Post-action metrics **reviewed**.

Do not replace all of those with one line saying "10:12 rollback." If an engineer reports a decision late in chat, preserve the verified actual decision time and the recorded time—do not secretly alter times to make the timeline look seamless. When source timestamps are uncertain, explicitly state the degree of uncertainty.

### 4.2. Source Rules

When writing "5xx errors ~18%," attach evidence containing:

- Dashboard/log/trace URL or evidence ID, service, region, route filters, and time window.
- Metric formula, resolution, denominator, and accuracy limits when relevant.
- Observation time and when the team received the information.
- Unconfirmed aspects such as unique affected users, log delay, or clock skew.

The decision log does not replace log stores, traces, or deployment systems. It holds links and interpretations of **facts available at sign-off time**, while primary records reside where appropriate permissions and retention apply.

## 5. Who Decides, Who Executes, and Who Is Accountable?

In Incident Command, "accountable person" should not be a single vague label. At least three distinct responsibilities must be separated:

1. **Decision maker:** the person with authority to choose an option and accept tradeoffs within assigned scope.
2. **Action owner:** the person responsible for coordinating or directly executing the specific operation, reporting progress and outcome.
3. **Verification owner:** the person or role confirming criteria pass/fail based on trustworthy evidence.

The decision maker may double as executor in a small incident, yet must still clearly note which hat is worn for each step. Operations affecting data or security may require approval from a system owner or specialist role outside the IC per organizational rules; **the IC does not automatically hold authority to bypass all controls**.

### 5.1. Sample Responsibility Matrix

| Role | Decision-related responsibilities |
| --- | --- |
| **Incident Commander (IC)** | Maintains response priorities, locks in or coordinates decisions within authority, resolves conflicts, assigns owners and review schedules |
| **Technical Lead** | Proposes options, explains technical risks, provides evidence, measurement criteria, and reversal paths; confirms feasibility |
| **Service Owner / Data Owner / Security Approver** | Approves when decisions exceed IC authority or involve data, financial, security, compliance, or architectural constraints per policy |
| **Action Owner** | Executes strictly within approved scope; logs timestamps, versions/configs, outcomes, and blockers; stops or escalates on stop triggers |
| **Scribe / Incident Recorder** | Captures core decision wording, rationale, approver, UTC timestamps; links evidence, actions, outcomes, and corrections |
| **Communications Lead** | Turns IC-confirmed status into audience-appropriate messages; records approver, sent time, and corrections if needed |
| **Verification Owner** | Measures and confirms effectiveness via metrics, synthetics, backlog, transaction data; reports uncertainties prior to status closure |

Avoid assigning tasks to "DevOps team" with no individual taking concrete ownership. For multi-person actions, designate **one single-point owner** and list collaborators if needed.

### 5.2. Approval Authority Does Not Come from Job Title Alone

A technical specialist may know how to roll back yet lack authority to change customer data state. Conversely, the IC owns response prioritization yet needs the service owner's evaluation before modifying data. Therefore, log:

- **Who proposed?** And based on which observations?
- **Who was consulted?** Technical Lead, Data Owner, Security, Business Owner?
- **Who approved?** Under which authority in the runbook/policy?
- **Who executes?** Did they accept the task and repeat back the execution scope?
- **Who verifies and accepts the result?** Metrics, conditions, confirmer?

If an approving role is absent, trigger the defined escalation path. Never write "approved" merely because someone on the call voiced agreement without decision authority.

## 6. Recording Rationale Without Distorting Facts

A solid rationale usually has four parts: **goal**, **basis**, **tradeoffs**, **limits**.

Shallow example:

> "Rollback because deploy caused errors."

Better example:

> "During 10:05–10:10 UTC, sg checkout 5xx rose to ~18% per dashboard E1. Gateway v2.7.1 was deployed immediately prior to this window per release log E2. Error mechanism is **unconfirmed**, yet rolling back to v2.7.0 is well-scoped with a reversal path verified by Technical Lead; IC elects to test rollback to reduce impact. Holding steady to investigate further risks prolonging impact; immediate provider failover carries compatibility and duplicate-transaction risks requiring further checks. Post-rollback, evaluate 5xx, latency, and synthetic checkout before deciding the next step."

In this example, **deploy preceding errors** is a temporal fact; "deploy caused errors" remains only a hypothesis. The IC can make a sound decision under incomplete evidence, without claiming the cause was solved merely because an option was picked.

### 6.1. Logging Alternatives and Why They Were Not Chosen

| Option for elevated checkout errors | Potential benefit | Risks / cost | Rationale at hypothetical time |
| --- | --- | --- | --- |
| **Rollback gateway** | Reverses latest change, familiar operation | Temporarily loses new features; may be unrelated to errors | Try first if scope and reversal conditions are clear |
| **Switch payment provider** | Isolates suspected call path | Must verify idempotency, reconciliation, fallback provider capacity | Deferred until safety preconditions are checked |
| **Increase retries/timeouts** | May mask some transient errors | Can amplify load, worsen latency, or cause duplicate transactions | Not prioritized until retry behavior and capacity are understood |
| **Continue observing only** | Introduces no new changes | Prolongs customer impact | Suitable only if impact is low or all interventions carry higher risk |
| **Pause a flow** | Limits operations causing data fallout | Loses ability to serve partial demand | Consider if confirmed data-integrity risk exists |

You are not forced to pick whichever option gets the highest "score." Safety constraints, blast radius, and approval authority can serve as **disqualifying conditions** that cannot be offset by a simple scoring table.

### 6.2. Recording Both Assumptions and Unknowns

A decision should state explicitly:

- "We **know** rolling back v2.7.1 to v2.7.0 is a supported runbook procedure."
- "We **assume** the latest change may be a contributing factor; causal evidence is insufficient."
- "We **do not yet know** how many transactions are impacted or whether a dependency has an independent issue."
- "If error rates do not drop within the defined observation window after rollback, **revisit the plan** rather than clinging to the old hypothesis."

Documenting uncertainty protects decision quality and helps the postmortem evaluate real-world context. It does not diminish the IC's authority.

## 7. Attaching Risks, Stop Conditions, and Verification Criteria to Decisions

A technical decision is incomplete if it only says "do X." It must state **when X is cleared to start, within what scope it runs, which outcomes to monitor, and when to stop or pivot**.

### 7.1. Designing Criteria Before Execution

Suppose the IC approves rolling back the gateway. An illustrative set of conditions:

| Component | Example to record |
| --- | --- |
| Scope | Checkout gateway, sg region, from v2.7.1 to v2.7.0; do not expand to other regions without approval |
| Preconditions | Technical Lead confirms prior version is schema-compatible and recoverable; deploy system supports runbook rollback |
| Risks | New features temporarily disabled; older version may alter call paths or request formats |
| Owner | Gateway Lead |
| Operational success | Deploy job reports complete; target instances run the expected version |
| Service success | Checkout 5xx rate, latency, and synthetic transactions return to acceptable operational thresholds; observed over adequate window |
| Stop / escalation trigger | Data integrity errors appear, errors surge sharply, or outcomes exceed approved scope |
| Check deadline | Evaluate metrics within the agreed window after rollout completes |
| Next option | If no improvement, revisit hypotheses, dependencies, and routing via fallback provider |

Thresholds must follow specific SLOs, runbooks, and policies; **never invent a single threshold for all services**. When thresholds are missing, note that the owner must confirm them with the IC before considering verification complete.

### 7.2. Effectiveness Does Not Equal Root Cause

If 5xx drops after rollback, that is an **observation of action effectiveness** within a window. Concurrent changes may still exist: traffic falling, autoscaler expanding, dependency recovering. Until ruled out, write "error rate dropped after rollback," not "proven v2.7.1 was the root cause."

Conversely, if rollback has no effect, that weakens the hypothesis "simply reverting to the old version fixes everything," yet does not automatically rule out the new version being one contributing factor. Data may be incomplete or the bug may have left lingering backlog effects.

### 7.3. Decisions with Hard-to-Reverse Impact

For operations such as replaying payments, deleting data, rotating security keys, bypassing authentication checks, or bulk refunds, **reversibility may be low or nonexistent**. The decision log must clarify:

- Scope of affected data objects, customers, or assets.
- Safety checks, specialist approval gates, and proof of sign-off.
- Remediation plan if issues occur, instead of assuming rollback is possible.
- Potential for duplicate transactions, idempotency failures, or loss of consistency.
- Stop conditions and post-action monitoring.

If required conditions are not met, the decision may be **hold execution and escalate**. Never let incident urgency bypass operational authority automatically.

## 8. Ready-to-Use Decision Log Template

Below is a **suggested template** for use in each incident's central document. Keep decision IDs immutable so timelines and action trackers can reference them. Short versions can be filled during a hot incident and expanded with timestamps later.

~~~markdown
## Decision log — INC-<YYYYMMDD-NNN>

### D01 — <Short question/decision>
- **Status:** APPROVED | IN_PROGRESS | IMPLEMENTED | VERIFIED_EFFECTIVE |
  INEFFECTIVE | SUPERSEDED | CANCELLED
- **Decided at (UTC):** <YYYY-MM-DDTHH:mm:ssZ>
- **Recorded at (UTC):** <YYYY-MM-DDTHH:mm:ssZ>
- **Decision maker / authority:** <name, role, authority basis>
- **Consulted:** <Technical Lead, Service Owner, relevant roles>
- **Decision & scope:** <action/inaction, service, region, version, traffic %>
- **Goal:** <what impact to reduce, which data/journey to protect>
- **Known facts at decision time:** <E01, E02, sources and timestamps>
- **Hypotheses / unknowns:** <unconfirmed points>
- **Alternatives:** <other options, why not picked>
- **Rationale / tradeoffs:** <why chosen option fits at this moment>
- **Preconditions / approval gates:** <checks required before execution>
- **Risks / blast radius:** <impact, reversibility, residual risk>
- **Action owner / action ID:** <assignee, A01>
- **Start / check deadline (UTC):** <target milestones, distinct from actuals>
- **Success & failure criteria:** <metric, scope, window, synthetics/backlog>
- **Stop / rollback / replacement trigger:** <threshold, action, and approver>
- **Communication owner:** <who updates and target audience>
- **Observed outcome:** <post-action evidence or NONE_YET>
- **Follow-up decision / correction:** <D02, D03 or NONE>
~~~

A structured record for automation can use equivalent fields. The following YAML illustrates required fields and a decision **awaiting execution**, not a schema mandated by a specific tool:

~~~yaml
incident_id: INC-20261014-042
decision_id: D01
status: APPROVED
decided_at_utc: "2026-10-14T10:12:00Z"
recorded_at_utc: "2026-10-14T10:12:23Z"
decision_maker:
  role: Incident Commander
  name: "On-call IC (example)"
question: "Roll back gateway v2.7.1?"
choice: "Roll back checkout gateway, region=sg, to v2.7.0"
goal: "Reduce checkout HTTP 5xx"
observations:
  - ref: E01
    finding: "5xx increased in 10:05-10:10 UTC"
  - ref: E02
    finding: "v2.7.1 deployed right before error window"
hypotheses:
  - "Deploy may be a contributing factor; unconfirmed"
alternatives:
  - "Switch to backup provider: awaiting transaction safety check"
action:
  id: A01
  owner_role: Gateway Lead
  state: TODO
verification:
  owner_role: On-call SRE
  success_criteria:
    - "Target service version matches v2.7.0"
    - "5xx, latency, and synthetic checkout return to approved thresholds"
  pending: true
superseded_by: null
~~~

Use `null` or `"unconfirmed"` for fields lacking data; never fabricate approvers or timestamps from the template. The example uses role titles rather than real identities to avoid attributing accountability to nonexistent people.

### 8.1. Summary Table for Incoming Responders

For incidents with many decisions, place a short table at the top:

| ID | UTC time | Approver | Decision | Owner | Status / outcome |
| --- | --- | --- | --- | --- | --- |
| D01 | 10:12 | IC | Roll back gateway to v2.7.0 | Gateway Lead | IMPLEMENTED; 5xx not yet improved |
| D02 | 10:23 | IC, after condition check | Shift 10% canary to provider Q | Payments Lead | VERIFIED_EFFECTIVE within canary scope |
| D03 | 10:34 | IC | Controlled expansion of route Q | Payments Lead | IMPLEMENTED; monitoring |
| D04 | 10:55 | IC | Transition to MONITORING phase | On-call SRE | Continue checking backlog, transactions |
| D05 | 11:12 | IC | Confirm RESOLVED per simulation criteria | On-call SRE | VERIFICATION COMPLETE |

This is **hypothetical data** from the scenario in the next section. Every "outcome" cell must point to evidence, measurement times, and checks in the detailed log; never treat a status label alone as sufficient evidence.

## 9. End-to-End Example: Rising Checkout Errors and Two Mitigation Pivots

**Hypothetical scenario, not production data:** The checkout service in Singapore sees rising HTTP 5xx after a gateway deploy. The team declares `INC-20261014-042`; the IC coordinates Technical Lead, Gateway Lead, Payments Lead, On-call SRE, and Communications Lead.

### 9.1. Facts Available to the Team at 10:12 UTC

| ID | Time / scope | Verifiable fact | Uncertainties |
| --- | --- | --- | --- |
| E01 | 10:05–10:10 UTC, `POST /checkout`, `region=sg` | Dashboard records elevated 5xx, ~18% of requests in this window | Unique affected user rate; other regions' data |
| E02 | 10:00 UTC | Gateway v2.7.1 deploy job reports complete | Whether deploy caused the errors |
| E03 | 10:07 UTC | Checkout 5xx alert fires; on-call acknowledges afterwards | Alert time is not automatically impact start time |
| E04 | 10:11 UTC | Sample of failed traces shows timeouts calling provider P | Sample does not prove all errors are from P |

The IC sets the top priority as **reducing checkout errors without risking lost or duplicate payments**. Temporal data suggests checking the deployment, yet cannot lock in root cause. The first decision is a controlled mitigation.

### 9.2. Decision D01: Conditional Rollback

| Field | D01 |
| --- | --- |
| **Decided at** | `2026-10-14T10:12:00Z` |
| **Decision maker** | On-call IC, within service rollback runbook authority |
| **Decision & scope** | Roll back sg checkout gateway from v2.7.1 to v2.7.0 |
| **Rationale** | Deploy preceded error spike; rollback is an established, TL-verified executable path |
| **Known facts** | E01 (5xx spike), E02 (deploy time), E04 (timeouts in sample traces) |
| **Uncertain** | Unconfirmed whether deploy caused errors; could also involve provider P, network, or load |
| **Alternatives** | Switch to provider Q: insufficient transaction safety checks; wait further: prolongs impact |
| **Preconditions** | Gateway Lead confirms version/schema compatibility and ability to roll forward if risks emerge |
| **Action owner** | Gateway Lead, action A01 |
| **Success checks** | Target version applied; 5xx/latency and synthetic checkout improve to runbook thresholds |
| **Review trigger** | If metrics show no sustained improvement, revisit hypotheses and alternatives |

**Progression:** A01 begins at 10:14 UTC, deploy job completes at 10:18 UTC. By 10:20 UTC, the dashboard across the same scope still shows 5xx hovering around 18–22%. The Scribe updates **D01: IMPLEMENTED; error-reduction effectiveness unconfirmed, current observations fail expectations**. The team neither deletes D01 nor writes "rollback failed because the decision was wrong": it was a practical test yielding new information.

### 9.3. Decision D02: Canary Shift to Backup Route

Post-rollback data lowers confidence in the hypothesis "v2.7.1 alone is the cause." Technical Lead proposes shifting part of traffic via provider Q. Before approval, transaction safety, idempotency, reconciliation, limits, retry behavior, and fallback to P must be examined.

| Field | D02 |
| --- | --- |
| **Decided at** | `2026-10-14T10:23:00Z` |
| **Decision maker** | IC after consulting Payments Lead and payment integration owners per example process |
| **Decision & scope** | Shift canary up to 10% of eligible sg checkout traffic to provider Q; execute only after safety preconditions pass |
| **Rationale** | Trace E04 shows timeouts on path P; rollback did not improve; Q offers a small-scope impact reduction test first |
| **Alternatives** | Full immediate shift: blast radius too large; increase retries: risks load amplification or duplicate transactions |
| **Preconditions** | Verify idempotency, payment state mapping, circuit breaker, and reconciliation; do not open canary if unmet |
| **Action owner** | Payments Lead, action A02 |
| **Verification owner** | On-call SRE and Payments SME |
| **Success checks** | Canary Q achieves better transaction success rate, latency, and error count than P with matching filters; no duplicate-transaction signs |
| **Stop / fallback** | Halt expansion and notify IC if payment errors, consistency loss, duplicate transactions, or provider Q overload occur |

**Simulated progression:** Technical conditions are confirmed by Payments Lead at 10:25 UTC; canary begins at 10:27 UTC. By 10:32 UTC, checks over the same window show lower error rates on canary Q than route P, synthetic checkout passing, and no duplicate-transaction signals in the checked set. **D02 is assessed effective within canary scope**, insufficient alone to auto-shift 100%.

### 9.4. Decision D03: Phased Expansion and Verification

At 10:34 UTC, IC approves **expanding routing via Q up to 70% of eligible traffic**, in steps controlled by Payments Lead. Specify that remaining traffic stays on P for comparison, along with stop triggers and approval authority for further expansion. Expansion completes at 10:38 UTC.

By 10:42 UTC, overall checkout metrics within incident scope return to 5xx below 1% per the runbook's hypothetical threshold; latency and synthetic transactions on target flows also improve. This rate holds steady across a 10-minute observation window until 10:52 UTC. The Scribe logs E09 with query link, sample count, route, region, timestamps, and filters.

**Note:** The sub-1% threshold and 10-minute window are **illustrative assumptions**, not standards applicable to every system. In real operations, rely on approved SLOs, baselines, payment risks, and runbooks.

### 9.5. D04 and D05: Not Confusing Error Reduction with Full Recovery

- **D04, 10:55 UTC:** IC transitions to `MONITORING` after primary metrics stabilize for the required window. Assigns On-call SRE to continue monitoring, Payments SME to reconcile failed/pending transactions, and Communications Lead to update status.
- **D05, 11:12 UTC:** After simulated data confirms end-to-end synthetic transactions succeed, no abnormal backlog appears, and runbook criteria are all verified, IC locks `RESOLVED`. Cause analysis and long-term impact assessment move to the postmortem with assigned owners.

Closing active response **does not mean provider P was proven at fault**. Retain hypotheses regarding network, client configuration, timeouts, and deployment for postmortem testing.

### 9.6. Combining Timeline, Decision Log, and Action Tracker

| Event time UTC | Event | Reference |
| --- | --- | --- |
| 10:00 | Gateway v2.7.1 deploy completed | E02 |
| 10:07 | Checkout 5xx alert triggered | E03 |
| 10:12 | IC approved rollback | D01 |
| 10:14–10:18 | Gateway Lead executed rollback | A01; deployment job |
| 10:20 | No sustained improvement observed | E05; D01 outcome updated |
| 10:23 | IC approved canary Q with preconditions | D02 |
| 10:25 | Payments Lead confirmed safety preconditions | A02 |
| 10:27 | Canary Q started | A02 |
| 10:32 | Canary Q met favorable criteria | E07; D02 outcome |
| 10:34 | IC approved expanding Q to 70% | D03 |
| 10:38 | Expansion completed | A03 |
| 10:42–10:52 | Metrics met thresholds and stabilized in observation window | E09 |
| 10:55 | IC moved to MONITORING | D04 |
| 11:12 | IC confirmed RESOLVED after end-to-end checks | D05 |

Incoming responders can see **decision time**, **execution time**, and **verification time**. A "decision" column in the timeline can point to D01–D05, avoiding duplicating full rationale in multiple places and risking conflicts during updates.

## 10. Changing, Revoking, and Superseding Decisions

During prolonged incidents, the IC may rotate, severity may change, new evidence may appear, and active options may prove ineffective. Decision history recording must stay flexible yet **never erase tracks**.

### 10.1. Decision Succession Rules

Each new decision can include:

- `supersedes`: ID of the replaced decision, e.g., D02 supersedes D01's primary mitigation track.
- `reason_for_change`: new evidence or risk prompting the shift.
- `effective_at`: when the new direction takes effect, if different from approval time.
- `remaining_actions`: whether tasks from the old decision continue or must stop.
- `notification_owner`: who must be notified so they do not act on obsolete instructions.

Never overwrite D01 into "decision to switch to provider Q" and delete the rollback trail. D01 happened and affected the system. D02 must be a new record, linking history and stating the basis for adjustment.

### 10.2. Handling Apparently Conflicting Decisions

Suppose the outgoing IC authorized restarting a component, and the incoming IC orders a pause upon spotting data-loss risk. The team should:

1. Check who currently holds the IC role per handoff record; determine which decision takes precedence.
2. Create a revoking or superseding decision **with UTC timestamp**, rationale, and authority basis.
3. Assign someone to clearly notify the action owner and active operators; do not assume they read chat.
4. Log whether operations started/unstarted, steps to halt or restore, and check results.
5. Pin the updated status at the top of the document and coordination channel to avoid two parallel instruction versions.

If authority cannot be determined, escalate per procedure. Do not automatically treat "whoever spoke last" as canonical when approval authority is unclear.

### 10.3. Fixing Mistakes While Keeping History

If the Scribe entered the wrong timestamp or approver name, update the current entry and add a timestamped correction note, e.g.:

> "10:46 UTC — Correction D02: approver is on-call IC, Payments Lead confirmed technical preconditions; prior version mistakenly listed Payments Lead as approver. Cross-checked internal recording/ticket E12."

Use the tool's version history. Do not silently edit history when an error could affect authority, decision evaluation, or communications.

## 11. Update Protocol During Active Response

When time is tight, a decision exchange should follow a brief read-aloud structure:

> "**Decision D02:** I, on-call IC, approve up to 10% sg checkout canary via Q **after** Payments Lead confirms idempotency and reconciliation. Payments Lead executes; On-call SRE verifies 5xx, latency, transactions, and duplicate risk over the agreed window. If transaction errors occur or checks fail, halt expansion and notify IC. Scribe, log timestamps and evidence links."

The Scribe echoes back **a confirmation line** if anything is ambiguous: "Approved 10% conditionally, not full traffic yet, correct?" Repeating back scope is especially valuable for high-impact actions.

### 11.1. Locking Decisions When Key People Are Not on the Call

Some decisions are approved through tools with audit trails or designated chat channels. Record:

- Sender of the approval and identity verification mechanism per active system.
- Evidence supplied for the approver to evaluate.
- Exact approved content, timestamps, and bounding conditions.
- Recipient who accepted and confirmed understanding of scope.
- Linked channel/record for post-incident review.

Never turn "proposal sent in chat" into "approved" without a response from the authorized approver. Emergencies follow existing escalation rules or emergency mechanisms—do not invent new authorities mid-incident.

### 11.2. Shift Handoff

A good handoff includes:

1. **Active decisions:** which D currently steers the response?
2. **Scope and conditions:** which decisions have unmet preconditions or expiring test windows?
3. **Action owners:** who is doing what step, status, check deadline, and contact info.
4. **Outcomes:** which steps executed, which metrics improved, what uncertainties remain.
5. **Risks and stop thresholds:** what forces the new IC to change direction immediately?
6. **Communication cadence:** what notices were sent, when the next one is due, who owns it.

The incoming responder confirms assuming the role and understanding stop conditions. Record the handoff timestamp, not just the new person's name. Any decision owned by someone leaving shift must be explicitly reassigned.

## 12. Connecting Decisions to Communications and Evidence

The decision log helps the Communications Lead speak accurately about response direction, yet **does not replace external content approval processes**.

| Internal decision made | What can be communicated | Claims to avoid |
| --- | --- | --- |
| IC approves conditional rollback | "Team is deploying impact-reduction measures and will verify metrics" | "Fixed the issue" before execution even starts |
| Rollback complete, 5xx not yet down | "The initial measure has not shown sustained improvement; evaluating alternatives" | "Root cause is definitely not the deployment" |
| Canary Q meets criteria within 10% scope | "Team is testing an alternate routing option in stages" | "All payments are back to normal" |
| IC confirms MONITORING | "Key metrics improved; we continue monitoring and checking transactions" | "All fallout resolved" while backlog remains |
| IC confirms RESOLVED with evidence | "Service has recovered per verified operational criteria" | "Root cause concluded" if postmortem is unfinished |

The communications log must capture **approver, audience, channel, published content/link, and actual sent time**. The time the IC decides to send a notice is not the time the message was actually delivered. If updates change, issue corrections on appropriate channels and preserve the trail.

### 12.1. Separating Public and Internal Documents

Decision logs often contain topology details, configurations, transaction data, internal IDs, approval authorities, and unconfirmed hypotheses. When sharing broadly:

- Extract only appropriate facts confirmed by responsible roles.
- Never place tokens, secret keys, personal data, sensitive transaction IDs, or raw customer logs in broadly shared docs.
- Keep raw evidence in access-controlled storage, extracting enough for coordination and linking safely.
- Separate "approved to send" from "sent" so readers know when recipients were actually informed.

## 13. Decision Logs in Blameless Postmortems

A blameless postmortem does not mean every decision was optimal or needs no improvement. It means evaluating **the decision-making process under real information conditions, time pressure, and system constraints**, rather than blaming the approver after knowing the outcome.

A postmortem can use the decision log to ask:

| Question | Data to inspect |
| --- | --- |
| At the moment IC chose rollback, what did the team **know for sure**? | Assessment snapshot, E01–E04, and when they became available |
| Why was rollback prioritized before failover? | Rationale, reversibility, and transaction risk |
| Were signals missed due to observability gaps? | Traces, late timestamps, metric coverage |
| When rollback proved ineffective, did the team pivot promptly? | D01 outcome, D02 decision time, and action timeline |
| Which risks in canary Q were checked vs. merely assumed? | Preconditions, verification evidence, and blind spots |
| Did the runbook adequately cover owners, rollback triggers, and measurement? | Decisions that had to be improvised outside existing procedures |
| Did communications accurately reflect certainty levels? | Communications log and approval/send states |

Findings can turn into concrete improvements:

- Add idempotency and reconciliation checks to the provider-switch runbook.
- Standardize decision templates, UTC timestamp fields, and evidence links.
- Automatically attach deployment jobs, dashboards, and action owners to Incident IDs.
- Add alerts when rollback finishes yet SLIs have not returned to threshold.
- Drill IC shift handoffs while a conditional decision is in flight.
- Define approval authorities for data-impacting operations to avoid disputes during emergencies.

Never rely solely on the final outcome to conclude "they should have switched providers immediately." At 10:12 the team may **not yet have known** the fallback route's safety preconditions; testing rollback first must be evaluated against the facts and risks known at that moment.

## 14. Common Mistakes

| Symptom | Consequence | Fix |
| --- | --- | --- |
| "Already decided" without recording who approved | Unclear authority scope, hard handoffs | Record decision maker, role, UTC milestone, and confirmation channel |
| Writing "due to deploy" when only knowing deploy preceded error | Speculation becomes fact, investigation biased | Log observations and hypotheses separately; attach evidence |
| Single line "rollback at 10:12" | Conflates approval, execution, and verification | Separate `decided_at`, `started_at`, `completed_at`, `verified_at` |
| Recording only the chosen option | Loses tradeoffs weighed | Log major alternatives and reasons not selected |
| Assigning all actions to "the team" | No single-point owner | Designate a concrete action owner and check deadline |
| Decisions without preconditions | Action misread as unconditional approval | Log approval gates, verifier, and stop conditions |
| Treating "job succeeded" as "service recovered" | Closes incident too early | Define SLI, synthetic, backlog, and stability checks |
| Editing old decision into new decision | Erases reasoning history and issued orders | Keep old D, add new D with `supersedes` and timestamp |
| Handover consists of a few chat lines | Incoming shift unaware of stop thresholds and risks | Hand off active decisions summary and owners |
| Over-detailing so Scribe falls behind | Missing timely decision log | Capture 5–7 core fields first; fill timestamped details later |
| Putting logs/tokens/PII in widely shared decision log | Security and compliance risk | Keep originals in restricted storage; link/save safe metadata |
| Postmortem blames approver for bad outcome | Discourages reporting and controlled experiments | Evaluate basis, pressure, authority, and system conditions at decision time |

## 15. Hands-On Exercise: Recording an Auditable Decision

### 15.1. Scenario

An authentication API begins returning more errors after a connection configuration change. The following messages come from the war room in a **hypothetical scenario**:

~~~text
09:00 UTC | Deploy bot: auth-service config update version cfg-17 completed.
09:05 UTC | Alert: HTTP 503 rate increased on /login route.
09:08 UTC | On-call: "Might be cfg-17, though the database is also slow."
09:10 UTC | Technical Lead: "Propose reverting config to cfg-16."
09:11 UTC | IC: "Approved, provided key/session compatibility and rollback path are checked."
09:12 UTC | Scribe: drafted "Rolled back."
09:14 UTC | Auth Owner: compatibility conditions confirmed; rollback started.
09:17 UTC | Deploy bot: cfg-16 apply completed.
09:21 UTC | Monitor: 503 still high, analyzing new sample.
~~~

### 15.2. Tasks

1. Create `Decision ID D01`; record exact **approval time**, approver, and scope. Explain why the 09:12 "Rolled back" note is not proof of action completion.
2. Record two confirmed observations, at least one unconfirmed hypothesis, and one alternative option.
3. Record the **precondition** set by the IC, action owner, and execution start/completion milestones.
4. Propose at least three outcome verification checks, including a user-experience metric.
5. Update D01's status at 09:21 and propose questions to investigate before Decision D02.
6. Write a short internal update without asserting cfg-17 as root cause.

### 15.3. Suggested Answer Key

**D01 — Conditional approval of configuration rollback**

| Field | Sample answer |
| --- | --- |
| Decision maker / decided_at | On-call IC, `2026-10-14T09:11:00Z` per hypothetical data |
| Decision | Roll back `auth-service` from `cfg-17` to `cfg-16`, **only after** Auth Owner verifies key/session compatibility and fallback path |
| Known facts | Config deployed at 09:00; HTTP 503 alert on `/login` at 09:05 |
| Hypotheses | cfg-17 may have changed connections; slow database may also contribute |
| Alternatives | Continue investigating before rollback; shed load / adjust connections if saturation is proven |
| Action owner | Auth Owner; preconditions verified at 09:14, rollback started at 09:14 |
| Completed at | Deploy job reports `cfg-16` applied at 09:17 |
| Success checks | Config version on target instances, `/login` 503 rate, latency, synthetic login, and login success rate |
| Outcome at 09:21 | Job complete, yet 503 remains high: **service recovery expectations not met** |
| Next investigation | Inspect traces and database latency, client scope, session impact; weigh D02 based on new evidence |

The Scribe's 09:12 entry should read "IC **conditionally approved rollback**; not yet executed," followed by actual timestamps 09:14 and 09:17. If the decision was logged in the document at 09:12, preserve `recorded_at=09:12Z` separate from `decided_at=09:11Z`. The mistaken "Rolled back" entry requires a tracked correction, not silent deletion.

Reference internal message:

> "09:21 UTC — Authentication API is experiencing elevated HTTP 503 on the /login route. IC approved rolling back config cfg-17 to cfg-16 after confirming technical preconditions; job completed at 09:17 UTC. 503 metrics have not returned to operational thresholds; team continues checking dependency latency and end-to-end login capability. Insufficient evidence yet to conclude root cause. Next update per IC schedule."

### 15.4. Self-Assessment Criteria

The work meets the standard if someone else can read the log and tell:

- Which commands were **approved**, which were only **proposed**, and when the owner actually executed.
- Who held sign-off authority, who accepted the task, and who is responsible for verifying metrics.
- Which facts drove the decision, and which elements remain hypotheses.
- What safety preconditions and alternatives existed, and when to reconsider.
- What the post-action outcome was, and whether recovery may be declared yet.
- Whether evidence and correction history are traceable after a shift change.

## 16. Pre-, During-, and Post-Incident Decision Checklist

Before considering a major decision "adequately documented," check:

- **Identity:** Incident ID, Decision ID, title, and problem to solve are present?
- **Authority:** Who proposed, who approved, within proper authority or escalation rules?
- **Timestamps:** Separate UTC `decided_at`, `recorded_at`, and execution timestamps?
- **Context:** Impact and severity at decision time stated, with evidence links?
- **Rationale:** Choice linked to goals, facts, assumptions, and notable alternatives?
- **Scope:** Service, region, version, traffic percentage, data, or user cohort defined?
- **Safety:** Preconditions, risks, blast radius, and stop conditions clear?
- **Assignment:** Single-point action owner, verifier, check deadline, and escalation path?
- **Outcome:** Pre-defined success criteria, post-action measurements, without equating job success to service recovery?
- **Changes:** Modified/revoked decisions linked to superseding decisions and correction history?
- **Communications:** Who must be updated, what was sent and when, avoiding unverified causes?
- **Postmortem:** Facts **known at decision time** preserved for fair analysis and runbook improvement?

**Remember:** a good decision in incident management is not merely one that happens to end well. It is a choice **grounded in the facts available when made**, within proper authority, with an accountable executor, measured against clear criteria, and revisited when evidence changes. The decision log makes this explicit so Incident Command aligns quickly, reduces impact safely, hands off cleanly, communicates honestly, and learns through blameless postmortems and drills.
