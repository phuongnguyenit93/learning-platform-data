# Establishing an Incident Document as a Single Source of Truth

In service incident management, recovery time does not depend solely on finding the technical bug. The response team must also know **what has been confirmed, who is doing what, what decisions have been made, and when the next update is due**. When information is scattered across chat channels, calls, dashboards, tickets, and personal notes, someone joining a new shift struggles to distinguish the latest facts from outdated speculation.

A **central incident document** (canonical incident document, or *incident record*) is the place recognized by all members to grasp the current handling status and trace evidence, decisions, and actions throughout the incident. This is a foundational capability of the **DEVOPS_INCIDENT_MANAGEMENT** module: from detection and impact classification, organizing Incident Command, investigation and mitigation, to recovery verification, emergency communications, and blameless postmortems. The central document enables these activities to share a single set of information with clear provenance, owners, and timestamps.

> **Principle:** There is **one designated canonical coordination record** per incident. Logs, traces, dashboards, tickets, and deployment records remain the original sources of evidence; the incident document points to those sources, states the verified status, and clearly notes uncertainties. Do not copy entire logs into the document and treat the copy as source data.

## 1. Learning Objectives and Expected Outcomes

After this lesson, you will be able to:

1. Initialize a shared incident document as soon as response coordination is needed, choosing a storage location that remains accessible during a system outage.
2. Structure the document so readers can grasp **the current situation in about one minute**, while still tracing past developments.
3. Separate **confirmed facts**, **hypotheses**, **actions**, **decisions**, and **evidence** to avoid turning speculation into conclusions.
4. Assign update responsibilities and establish a synchronization cadence with the Incident Commander (IC) and the communications team.
5. Preserve timestamps, access permissions, and evidence links for handoffs, recovery verification, and blameless postmortems.

## 2. Why Is a Single Unified Place for Information Needed?

Suppose the payment gateway is returning many HTTP 5xx errors. In the chat channel, one engineer writes "maybe due to deploy"; another says "rolled back"; on the dashboard, the error rate is still high; meanwhile, customer support receives a message saying "it's fine now." All four statements may be true at **different points in time**, yet without timestamps, sources, and confirmation levels, they create four conflicting understandings of the same incident.

A central document answers four practical questions:

| Question | Section to read in the document | Value during active incident handling |
| --- | --- | --- |
| **What is the state of the system right now?** | Current summary, impact level, status, latest update | Helps the IC and stakeholders share the same assessment at a given point in time |
| **What is the team doing and who owns it?** | Action list, responsible owner, re-check deadline | Reduces duplicated work or critical tasks going unowned |
| **Why did the team choose this direction?** | Decision log and supporting evidence | Allows the next shift to understand context, risks, and rollback options |
| **What is the basis for declaring recovery?** | Recovery criteria, verification metrics, confirming owner | Prevents closing the incident merely because a rollback command finished running |

### 2.1. What Does "Single Source of Truth" Mean?

In this context, *single source of truth* is a **coordination convention**, not a claim that a document page can replace observability systems. A document should have:

- **One canonical URL and one unique incident ID**, pinned in the response channel, ticket, and meeting invite; any copies, if they exist, must point back to the canonical record.
- **An actively maintained current-status section**, so latecomers are not forced to read hundreds of chat messages.
- **A timestamped log of events and decisions**, to explain how the status evolved.
- **Links to original evidence**: dashboards with defined time ranges and filters, log queries, traces, deployment history, configuration changes, and customer tickets.
- **Clear distinction of certainty levels**: verified observations differ from guesses about the root cause.

Chat channels and calls remain appropriate for real-time coordination. Public status updates are still written for customers. However, if channels contain conflicting information about the **current response status**, the IC must verify and clarify it in the canonical record, and then have other channels reference the unified information.

### 2.2. Distinguishing the Incident Document from Related Artifacts

| Artifact | Primary role | How it links to the incident record |
| --- | --- | --- |
| Incident document | Coordinate the ongoing incident and record developments | Is the canonical page; holds summary, owners, timeline, decision log, action tracker |
| Chat channel / war room | Q&A, quick exchanges, paging helpers | Pin the document link; transfer decisions and key milestones into the document |
| Dashboard / alert / log / trace | Measurement evidence and signals from the system | Attach query links, time ranges, filters, and necessary snapshots |
| Runbook | Standardized operational instructions | Link the version used and record actual deviations |
| Status page / customer notice | Communicate impact and progress tailored to each audience | Use IC-confirmed information; record publication time and notice link |
| Postmortem | Post-incident analysis and preventive actions | Inherit timeline/evidence from the document; re-verify conclusions |

## 3. Preparation Before an Incident Occurs

It is difficult to design a documentation workflow while everyone is trying to restore a system. The operations team should agree on the following components in advance:

1. **Canonical location and access permissions:** a document repository or incident management tool accessible to the IC, scribe, on-call engineers, and communications owner. Grant view/edit access by role; verify usability from backup devices or approved accounts.
2. **Reusable document template:** with fixed sections, UTC timestamp fields, action tables, and evidence sections; do not force people to recall structure under stress.
3. **ID and naming conventions:** for example `INC-YYYYMMDD-NNN | <service> | <symptom>`. IDs must be unique in the real system; this example is illustrative only.
4. **Roles and sign-off authority:** define who is responsible for updating status, who approves mitigation decisions, and who issues communications to each audience.
5. **Fallback channel:** if the primary documentation tool is affected, use a pre-designated backup location. Clearly announce which record is **currently authoritative**, record the switchover time, and once the primary system recovers, merge changes and close the secondary copy.
6. **Security and retention rules:** separate broadly shared sections from sensitive data; establish log retention periods, personal data handling, audit mechanisms, and access controls.

There is no need to wait until the cause is known to create the document. An alert likely to require multi-person coordination or cause significant service impact is sufficient reason to open a record with status **investigating**. Specific declaration thresholds follow organizational policy.

## 4. Minimum Structure of a Living Document

The document should have two layers: a **status block at the top** for quick reading and an **historically immutable log** below for reviewing the progression. Here, "immutable" means not silently editing past events to make history look neat; errors are explicitly annotated with corrections, subject to the tool's version history capabilities.

### 4.1. Identification and Current Status Block

Useful fields include:

| Field | Meaning and how to record |
| --- | --- |
| `Incident ID`, title | Unique ID; symptom and service name, avoiding unverified claims of cause |
| `Status` | E.g., `INVESTIGATING`, `MITIGATING`, `MONITORING`, `RESOLVED`; organizations define their own workflow |
| `Severity` | Active priority/impact level per organizational policy; record reason and time of any severity change |
| `Detected at`, `Declared at` | Time signal was detected and time incident process was activated; these two milestones may differ |
| `Impact window` | Known or estimated impact start/end times; explicitly write `unconfirmed` if data is insufficient |
| `Affected services/users` | Services, user journeys, regions, error rates, or impacted customer scope |
| `IC`, `Scribe`, `Technical Lead`, `Comms` | Owner for each role, contact channel, and shift handoff replacement when applicable |
| `Last updated`, `Next update` | Time the summary was last verified and expected time of the next update |
| `Links` | Response channel, bridge call, dashboard, ticket, runbook, and fallback document if any |

Use a timestamp format with an explicit timezone, such as `2026-10-14 14:05 UTC` or ISO 8601 `2026-10-14T14:05:00Z`. When teams operate across multiple timezones, **using UTC as the standard** prevents timeline skew; local time may be added for readability. Never write bare `14:05` when the timestamp will be used to correlate logs.

The **current summary** should briefly answer: how the system is affected, what has been confirmed, what actions are underway, what risks remain, and when the next update will be. Update only after new signals or decisions emerge; when there is no progress, still note "no confirmed changes" and the next evaluation time.

### 4.2. Operational Tables Below the Summary

**Timeline**: lists detection, investigation, actions, status changes, user updates, and recovery verification. Record when an event occurred (*event time*) separately from when it was entered into the document (*recorded time*) if the two differ.

**Action tracker**: records tasks to do and expected outcomes; each action has one primary owner, status, update time, and completion verification method. Do not mark `DONE` merely because a command was run if the outcome has not been observed.

**Decision log**: records who decided, when, options considered, supporting facts, risks, and rollback/reversal conditions. Decisions affecting traffic, data, or recoverability require clear approvers per organizational process.

**Hypotheses & evidence**: each hypothesis has an origin, supporting/refuting signals, confidence level, and next check. You may mark `UNCONFIRMED` rather than forcing every hypothesis to `true/false` prematurely.

**Communications log**: target audience, approved message/summary, channel, release time, responsible owner, and next update time. Do not present guesses about cause in customer notices as fact.

**Recovery checks & follow-up**: measurable criteria for recovery, results of each check, confirming owner; open questions, follow-up items, and postmortem link after the incident concludes.

## 5. Assigning Roles to Keep the Document Up to Date

| Role | Responsibility for the document |
| --- | --- |
| **Incident Commander (IC)** | Designates the canonical record, aligns severity, priority, and status; requests updates at decision milestones; verifies information reliability before publishing; decides handoff or closure per process |
| **Scribe/Incident Recorder** | Maintains summary, timeline, action tracker, and decision log; records sources/speakers; prompts owners for confirmation; flags uncertainties |
| **Technical Lead/Operations Lead** | Provides technical observations, impact assessments, mitigation proposals, and verification evidence; confirms technical actions and actual outcomes |
| **Communications Lead** | Drafts and sends messages appropriate to each audience, logs sent history; relies on the IC-aligned status section |
| **Subject Matter Expert/Action Owner** | Updates progress on assigned tasks, links logs/traces/runbooks, reports risks and completion verification conditions |

One person may wear multiple hats during a small incident, but **responsibilities must be explicitly stated**. If the Scribe goes off shift, the IC must designate a replacement. If no Scribe is yet assigned, the IC records at least the decision milestones, actions, and owners as they happen, then fills in details later with recorded-time annotations.

Do not let note-taking slow down system recovery actions. Someone can state briefly on the bridge: "I am starting rollback of version X, beginning 14:13 UTC, will check 5xx errors once done"; the Scribe records it while the owner focuses on execution. High-risk decisions still require confirmation under active operational procedures.

## 6. Workflow for Initialization and Use During an Incident

The milestones below are a **reference cadence**, not a mandatory SLA. Adjust them to team size, severity, and internal playbooks.

| Phase | Tasks | Observable outcome |
| --- | --- | --- |
| **Immediately upon response activation** | IC or on-call creates incident ID, opens record from template, fills symptom and detection time; pins URL in coordination channel | Everyone knows which record is canonical |
| **First few minutes** | Assign IC/Scribe/Technical Lead; record provisional severity, affected services, alert source; create dashboard link with fixed time range | Top of document is sufficient for newcomers to understand the situation |
| **During investigation** | Update hypotheses and evidence, record action owners; link traces/logs; lock in each mitigation decision | Observations are not mixed with speculation; critical tasks are not missed |
| **When deploying mitigation** | Record start conditions, risks, rollback plan, execution time, and before/after measurements | Actual effectiveness of the measure can be evaluated |
| **During recovery monitoring** | Verify each metric, user journey, and backlog; record stability window | Objective basis exists to transition to `MONITORING`/`RESOLVED` |
| **At handoff or closure** | Fill in final status, open items, owners, deadlines, evidence; link postmortem | Next shift and postmortem author can seamlessly continue work |

A typical update cycle proceeds as follows:

```mermaid
flowchart TD
    A[Detect signal and create Incident ID] --> B[Create canonical doc, pin in coordination channel]
    B --> C[IC and Scribe confirm impact, severity, owners]
    C --> D[Collect evidence and log hypotheses]
    D --> E[Make decision, assign tasks, define verification criteria]
    E --> F[Execute, re-measure, update timeline]
    F --> G{Recovery criteria met?}
    G -- No --> D
    G -- Yes --> H[Monitor stability and confirm impact scope]
    H --> I[Finalize status, hand off evidence to postmortem]
```

### 6.1. Update Rules During Active Handling

To keep the document trustworthy, the team needs a short agreed protocol:

1. **Who has authority to state what?** The IC locks status/severity, technical owners confirm measurements and action effectiveness, and the Comms Lead owns message versions. The Scribe may record statements from other roles but must cite the source and mark `pending confirmation` if unverified.
2. **When to update?** Immediately after milestones such as severity change, newly confirmed impact, mitigation start/end, newly discovered risks, recovery, and handoff; otherwise follow an appropriate regular cadence, e.g., every 10–15 minutes during a hot incident.
3. **What goes into an update?** `timestamp` → `latest observation/impact` → `actions and owners` → `unknowns` → `next update milestone`.
4. **What if data conflicts?** Mark `verifying`, record the source of each observation, and assign someone to check. Never silently pick whichever metric looks more favorable.
5. **What if something was written incorrectly?** Correct the current summary, add a "correction" line in the timeline or change history stating the time and basis; leverage the tool's version history.

A short message suitable for an internal channel might read:

> `14:15 UTC | INVESTIGATING → MITIGATING. Confirmed elevated checkout HTTP 5xx rate in Singapore region; affected user scope is being measured. Gateway team is starting rollback of v4.8.2 per IC decision. Root cause not yet concluded. Next update expected 14:25 UTC. Canonical doc: [internal link].`

This message establishes progress without claiming "rollback fixed the bug" before metrics confirm it. If the organization has a separate public update schedule, record that schedule and its owner in the communications log.

## 7. Reusable Incident Document Template

This is a **suggested template** to adapt to specific workflows and tools. Fields lacking information must say `Unconfirmed`, `Collecting`, or `N/A`—avoid filling in speculative values.

```markdown
# INC-<YYYYMMDD-NNN> | <service> | <symptom>

**Canonical record:** <URL>; **Status:** INVESTIGATING
**Severity:** <per policy> (reason: ...)
**Detected:** <YYYY-MM-DD HH:mm UTC>; **Incident declared:** <... UTC>
**Impact window:** <confirmed/estimated/unknown>
**IC:** <name/channel>; **Scribe:** <...>; **Technical Lead:** <...>
**Comms Lead:** <...>; **Response channel/bridge:** <link>
**Last updated:** <... UTC>; **Next update:** <... UTC>

## Current Summary
- Symptom and user impact: <metrics, scope, source>
- Confirmed facts: <1–3 points, with sources>
- In progress: <action, owner, status>
- Unknowns / remaining risks: <...>
- Criteria for next status transition: <...>

## Reference Links
- Dashboard/alert: <URL, time range, filters>
- Logs/traces: <query URL, time range>
- Deployment/configuration changes: <URL, version>
- Runbook: <URL/version>; Ticket/status page: <URL>

## Timeline (UTC)
| Event time | Recorded time | Event/observation | Type | Source |
| --- | --- | --- | --- | --- |
| ... | ... | ... | Confirmed / Unconfirmed | ... |

## Actions
| ID | Task / expected outcome | Owner | Status | Check deadline | Evidence |
| --- | --- | --- | --- | --- | --- |
| A1 | ... | ... | TODO/DOING/DONE/BLOCKED | ... UTC | ... |

## Hypotheses and Verification
| Hypothesis | Supporting/refuting signals | Confidence | Next check/owner |
| --- | --- | --- | --- |
| ... | ... | Low/Med/High; inconclusive | ... |

## Decisions
| Timestamp UTC | Decision/approver | Evidence and rationale | Risks/reversal conditions |
| --- | --- | --- | --- |
| ... | ... | ... | ... |

## Communications Log
| Timestamp UTC | Audience/channel | Published content/link | Approver/sender | Next update |
| --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... |

## Recovery Verification
| Criterion | Source/measurement window | Result | Confirming owner |
| --- | --- | --- | --- |
| ... | ... | PASS/FAIL/UNCONFIRMED | ... |

## Handoff, Open Items, and Post-Incident Review
- Final status and confirmation time: <...>
- Known impact scope, duration, and uncertainty: <...>
- Remaining tasks, owners, deadlines: <...>
- Evidence to retain and access permissions: <...>
- Postmortem / follow-up action items link: <...>
```

The template need not become a lengthy form requiring full completion before saving the system. In the first few minutes, only the incident ID, URL, timestamp, symptom, owners, current state, and first evidence link are needed. The remaining tables are filled in as data arrives.

## 8. How to Record Facts, Hypotheses, Decisions, and Evidence

A wordy document without sources degrades investigation quality. Every important piece of information should answer: **Who observed it? Based on what source? Over what time range? To what degree is it confirmed?**

### 8.1. Four Statement Types to Distinguish

| Type | Proper example | Risk if written ambiguously |
| --- | --- | --- |
| **Confirmed fact** | "Dashboard `checkout`, Singapore region, window 14:05–14:10 UTC, shows average 5xx of 29% (query link)" | Numbers lacking window/filters are hard to re-verify |
| **Hypothesis** | "Deployment v4.8.2 may have increased timeouts; need to compare traces and config pre/post-deploy" | Temporal correlation gets turned into causal conclusion |
| **Action** | "A3 – Ha checks gateway timeout traces, update by 14:18 UTC" | Task lacks an owner or expected outcome |
| **Decision** | "14:13 UTC, IC approves rollback; basis: error rate rose after deploy, tested rollback path exists; risk: loss of new feature" | Later no one knows why the measure was chosen or who approved it |

The `Low/Med/High` level for hypotheses is a qualitative scale to prioritize checks, **not a quantitative probability** and not a substitute for evidence. Record refuting data alongside supporting data to avoid confirmation bias. When a hypothesis is ruled out, keep the test result trail; it is valuable knowledge for the postmortem.

### 8.2. Evidence Must Be Re-Verifiable

Example of a well-formed evidence inventory:

| ID | Type | Source and scope | Collected at (UTC) | Access level and purpose |
| --- | --- | --- | --- | --- |
| E1 | Dashboard | `checkout` HTTP 5xx rate, `region=sg`, 13:50–14:40 UTC, fixed query link | 14:10 | Internal; measure impact and recovery |
| E2 | Distributed trace | Sample traces of failed requests, query link with same time range; sensitive IDs masked if exported | 14:12 | Role-restricted; inspect timeout point |
| E3 | Deployment history | Release v4.8.2 at 14:01 UTC and rollback to v4.8.1 at 14:20 UTC, deploy system link | 14:23 | Internal; compare changes and timing |
| E4 | Synthetic checks | Checkout flow test results by region, 14:24–14:34 UTC, job link | 14:35 | Internal; confirm end-to-end transactions |

Depending on the system, a dashboard URL may show altered data over time due to downsampling, retention changes, or differing access permissions. Therefore, to preserve evidence for postmortem review, save **the query, filters, time range, units, version labels, and collection timestamp**, accompanied by an approved screenshot or export. Do not put tokens, cookies, passwords, request bodies containing personal data, or logs with customer details on a broadly shared page. When sensitive details must be retained, use an appropriately access-controlled evidence store and link it safely.

An auditable timeline avoids phrases like "earlier CPU spiked" or "fixed afterwards." Record `event time`, `recorded time`, affected region, and links. If an event occurred at 14:05 but was only discovered at 14:12, record both timestamps so readers do not assume the team was responding at 14:05.

### 8.3. Rules for Correcting Data When Mistakes Are Found

For example, suppose the document initially stated "all users affected," and a per-region dashboard later showed only one region was impacted. The **current summary** is updated to "confirmed impact in Singapore region; remaining regions show no elevated error rate within the observed window." The timeline adds a line: `14:18 UTC — Correction to initial scope assessment; based on E1`. This history demonstrates iterative refinement of accuracy, not an error to hide.

## 9. End-to-End Example: Post-Deployment Error Rate Spike

**Hypothetical scenario:** service `checkout-api` in the Singapore region experiences an HTTP 5xx spike following a deployment. The team activates response procedures and uses `INC-20261014-002` as the canonical record. The timestamps and metrics below are for learning purposes only, not production data.

### 9.1. Current Summary as of 14:15 UTC

> **INC-20261014-002 | checkout-api | Elevated HTTP 5xx**  
> **Status:** `MITIGATING` · **Severity:** `SEV-2` (hypothetical per internal policy)  
> **Confirmed impact:** `checkout-api` 5xx rate in `region=sg` averaged ~29% during 14:05–14:10 UTC; continuing to measure total failed requests/transactions.  
> **Known:** deployment v4.8.2 completed at 14:01 UTC; sample traces show timeouts on a downstream dependency call. Insufficient evidence yet to confirm deployment as root cause.  
> **In progress:** gateway team executing rollback to v4.8.1, approved by IC at 14:13 UTC.  
> **Risks:** traffic may not return to normal immediately after rollback; need to check queue/backlog and end-to-end transactions.  
> **Next update:** 14:25 UTC. **Evidence:** E1, E2, E3.

This summary is valuable because it states what has been observed and what is happening next, rather than writing "cause is deploy, fixing now." Even if the rollback succeeds operationally, the incident is not yet considered recovered.

### 9.2. Illustrative Timeline

| Event time (UTC) | Recorded time (UTC) | Event | Evidence/status |
| --- | --- | --- | --- |
| 14:01 | 14:08 | Deploy system records `gateway v4.8.2` deployment completed | E3; confirmed from deploy system |
| 14:05 | 14:06 | Alert detects anomalous 5xx spike on `checkout-api`, Singapore region | E1; error increase confirmed |
| 14:07 | 14:07 | IC opens document and assigns Scribe; provisional classification `SEV-2` | Incident Command log |
| 14:10 | 14:12 | Sample traces record timeouts on downstream dependency call | E2; cause not yet concluded |
| 14:13 | 14:14 | IC approves rollback with fallback plan to return to v4.8.2 if new risk emerges | Decision D1 |
| 14:20 | 14:21 | Deploy system confirms rollback to v4.8.1 completed | E3; **action** confirmed only, **recovery** not yet confirmed |
| 14:24 | 14:25 | 5xx rate drops below 1% target threshold and stability monitoring window begins | E1; transition to `MONITORING` after IC confirmation |
| 14:32 | 14:33 | Queue/backlog check shows no abnormal backlog remaining | Queue dashboard; confirmed |
| 14:34 | 14:35 | 5xx below 1% continuously for 10 minutes; end-to-end transaction tests succeed | E1 and E4; verification criteria met |
| 14:35 | 14:36 | IC confirms `RESOLVED`; defers root cause investigation to postmortem | Decision D2 and closure report |

Impact start time and actual number of affected users may still require investigation after recovery. Do not infer impact start solely from deployment time; rely on telemetry and transaction data. In this example, the 14:05 UTC error-spike detection time is **not automatically** the time the very first request failed.

### 9.3. Illustrative Actions and Decisions

| ID | Description | Owner | Status at 14:15 UTC | Completion verification |
| --- | --- | --- | --- | --- |
| A1 | Rollback gateway to v4.8.1 | Gateway Lead | `DOING` | Deploy system confirms target version on target instances |
| A2 | Check 5xx, latency, and transaction success rate pre/post-rollback | On-call SRE | `DOING` | Charts with identical region, route, time range; meets threshold and stabilizes |
| A3 | Inspect queue/backlog and failed requests needing reconciliation | Payments SME | `TODO` | No abnormal backlog remains or remediation plan has clear owner |
| A4 | Send IC-confirmed internal update | Comms Lead | `TODO` | Link or ID of sent message exists, with timestamp and approver recorded |

**Decision D1, 14:13 UTC:** IC approves rolling back v4.8.2 to v4.8.1 because it is a reversible action already evaluated by the gateway team, given errors rose immediately after the change. The hypothesis that the deploy caused the error is **unconfirmed**; the immediate goal is impact reduction. Recorded risks: losing new v4.8.2 functionality, need to monitor compatibility and queues. Checkpoints: deployment status, 5xx metrics, synthetic checks, and backlog. All linked to E1–E4.

**Decision D2, 14:35 UTC:** IC confirms closing the active response phase after errors stay below the 1% threshold for 10 consecutive minutes, synthetic checkout passes, and backlog shows no anomalies. Follow-up items are still created to determine root cause and assess failed transactions. Closing the response does not imply a definitive conclusion on root cause.

### 9.4. Takeaways from the Example

- "Rollback completed" is a different event from "users are using the service normally." *Recovery checks* must prove the latter.
- A deployment preceding an incident is temporal evidence, insufficient by itself to prove causation.
- Retaining both hypotheses and refuting data lets the postmortem review reasoning without blaming individuals.
- The IC, operators, and Comms Lead can read the same summary and extract the data relevant to their respective duties.

## 10. Criteria for Moving to Monitoring and Confirming Recovery

Setting verification criteria **before or immediately upon taking mitigation action** reduces the risk of prematurely declaring success. Reference criteria for an API service include:

| Verification layer | Question | Example measurements |
| --- | --- | --- |
| Infrastructure/deployment | Have the target version and config been applied everywhere? | Deploy status across all instances, healthy pod count |
| Service metrics | Have errors, latency, and traffic returned to acceptable thresholds? | HTTP 5xx, p95 latency, request rate by region/route |
| User experience | Do critical flows run end-to-end? | Synthetic transactions, canary, and support confirmation if appropriate |
| Data/backlog | Are there dropped requests, stuck jobs, growing queues, or transactions needing reconciliation? | Backlog, dead-letter queue, compensating processing status |
| Sustained stability | Have metrics stayed stable long enough to rule out false recovery? | Observation window per runbook, e.g., 10 minutes if approved |

The "below 1% for 10 minutes" threshold in the example above is **hypothetical only**; in practice, use approved SLOs, baselines, and runbooks. If test results diverge across regions, note the unrecovered region and continue coordinating. Transitions to `MONITORING` or `RESOLVED` follow IC authority and organizational process, with a named confirmer and timestamp.

When lingering consequences are discovered (e.g., transactions needing reconciliation), record the scope, risk, and follow-up owner. Some organizations keep the incident open until this impact is resolved; others convert it into a separate tracked work item. Either way, the document must accurately reflect what remains open rather than stating "no further issues" without evidence.

## 11. Shift Handoff, Communications, and Post-Incident Review

### 11.1. One-Screen Handoff Package

An incoming Scribe or IC needs to see immediately:

- **Current status and impact** (what is confirmed so far, when metrics were last updated).
- **Top three next priorities**, owners, and deadlines/checkpoints; any blockers or needed approvals.
- **Locked decisions**, reversal conditions, and links to supporting evidence.
- **Unverified risks or hypotheses**, especially anything that could cause the incident to recur.
- **Upcoming communications schedule**, approver/sender, and contact channels.

The outgoing shift updates the top of the document; the incoming shift reads back the action items and confirms taking over coordination in the response channel. If a fallback channel was used due to primary tool failure, explicitly state which record is authoritative and when consolidation back to the primary will occur to avoid two diverging sources of status.

### 11.2. Connecting to Emergency Communications

Not all technical details should be shared with every audience. The underlying facts remain the same set of data; **phrasing, level of detail, and access permissions** differ:

| Audience | Required information | What to avoid |
| --- | --- | --- |
| Response team | Symptoms, technical evidence, actions, risks, owners | Premature definitive claims or contextless log dumps |
| Leadership / stakeholders | Impact level, priority, decisions needing support, update cadence | Unsourced numbers or unverified recovery ETAs |
| Customers | Affected functionality, handling status, workarounds if any, update schedule | Sensitive details, unconfirmed cause attribution, unfounded time promises |

The communications log is not just a scratchpad for drafts. Distinguish **sent**, **pending approval**, and **scheduled**, along with timestamp, owner, and the official published text. If inaccurate information was sent, log the correction and recipients so readers do not continue relying on an outdated version.

### 11.3. Inputs for a Blameless Postmortem

After recovery, the document provides the raw material to build the timeline and analyze the system: did alerts detect early enough, did decisions have sufficient data, did the runbook help, and why did technical guardrails fail to block the impact? When writing the post-incident review, avoid conclusions such as "Engineer A caused the incident" without analyzing system context and conditions. A more useful framing is: "The deployment pipeline did not validate timeout constraints on the downstream path, allowing the change to reach production without detecting the mismatch." That conclusion must still be checked against evidence; the live document **does not automatically establish root cause**.

At response closure, freeze or version the core information, preserve evidence links according to retention policy, assign owners to all improvement actions, and link the postmortem. When the live document and the postmortem differ because new facts emerged, the postmortem should explicitly note what was revised and with what additional evidence.

## 12. Common Pitfalls and How to Fix Them

| Symptom | Consequence | Fix |
| --- | --- | --- |
| Each team keeps its own notes without a canonical link | Conflicting statuses and difficult handoffs | Pin one canonical URL; point other copies to it and define fallback switchover rules |
| Document consists solely of pasted chat logs | Readers cannot tell the current state | Maintain a "Current Summary" block at the top and update after every key milestone |
| Writing "cause found" just because errors appeared after deploy | Flawed reasoning skewing decisions | Move to a hypothesis and list verifying/refuting evidence |
| Decisions lack owners or timestamps | Cannot trace operational accountability or evaluate effectiveness | Add IC/decision-maker, timestamp, rationale, and rollback conditions |
| Evidence is an axis-less screenshot with no time window | Hard to reproduce observations | Save query link, filters, timezone, units, and collection timestamp |
| Mitigation command succeeds so incident is closed immediately | Users may still be impacted | Verify metrics, user flows, backlog data, and stability window |
| Pasting logs containing tokens/PII onto a widely shared page | Sensitive information leak | Keep sensitive copies in access-controlled storage; put safe metadata/links only |
| Failing to record corrections | History appears contradictory and untrustworthy | Update current status and add a timestamped/sourced correction line |
| No scribe assigned during IC shift change | Decisions and actions get lost | Assign a Scribe or dual-hatted owner; use a standardized handoff package |

## 13. Hands-On Exercise: From Fragmented Chat to a Canonical Record

You are the Scribe for a simulated scenario. The team receives four messages:

```text
09:02 UTC | Monitor: alert triggered for elevated checkout error rate in region=sg.
09:05 UTC | Engineer B: "Looks like errors started after the 08:58 deploy."
09:07 UTC | Engineer C: "I can roll back, need IC sign-off."
09:10 UTC | IC: "Rollback approved; check 5xx and synthetic checkout afterwards."
```

Practice tasks:

1. Open a record with a unique ID, status `MITIGATING`, `Detected at = 09:02 UTC`, hypothetical IC and Scribe, and canonical document link.
2. Write a 4–5 sentence current summary that **does not** call the deploy the root cause and **does not** treat rollback as completed.
3. Add four timeline rows, marking which message is a confirmed observation, which is a hypothesis, and which is a decision.
4. Create separate owned actions for executing the rollback and re-measuring metrics; add criteria required to move to `MONITORING`.
5. Create two evidence entries still to be collected: deployment history and the 5xx dashboard with time range/filters; write `not yet collected` rather than inventing URLs.

**Self-check prompt:** Can someone who was not on the call read the record and answer "what is happening, who is doing what next, what decisions have been made, where is the data from, and when is the next update?" If not, refine the summary or action tracker.

## 14. Criteria for Evaluating a Good Incident Document

Before handing off or feeding into a postmortem, check the following questions:

- **Discoverable:** Is there an Incident ID, one canonical URL, coordination channel, and real access permissions for participants?
- **Understandable:** Does the top section accurately state impact level, status, active actions, and last update time?
- **Accountable:** Do key decisions and actions have owners, timestamps, and expected outcomes?
- **Evidenced:** Do key numbers have sources, filters, time ranges, timezones, and re-verifiability?
- **Honest about uncertainty:** Are hypotheses clearly labeled, mistaken assessments corrected, and causes left unconcluded when data is insufficient?
- **Verified recovery:** Is closure status backed by service metrics, user flows, and relevant backlog checks with a named confirmer?
- **Usable post-incident:** Are the timeline and decision log sufficient to reconstruct events, identify open items, and feed into the postmortem?
- **Secure:** Is sensitive data protected, with document history and retention aligned to policy?

**Remember:** incident document quality is not measured by page count. A good document helps on-call responders **act immediately on the latest information**, while leaving an **auditable chain of evidence and decisions** for incoming shifts and reliability improvement teams. In Incident Command practice, it is the bridge between operational coordination, responsible communication, verified recovery, and post-incident learning.
