# Recording the incident timeline

## 1. Lesson objectives and context

When an incident involving personal data occurs, responders often must answer numerous questions under incomplete information: when did the event start, who detected it, which accounts were affected, when were containment measures applied, was data accessed or exported, and on what basis were notification decisions made? An **incident timeline** is a structured record answering those questions with sourced timestamps and explicit certainty levels.

In the **Data Incidents and Breaches** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, the timeline is part of protecting privacy across the personal data lifecycle: from purpose definition and minimal collection, security during use and sharing, to retention, deletion, transparency, data subject rights, and privacy impact assessments. A sound timeline enables accurate investigation, limits blast radius, supports response decisions, and demonstrates how the organization acted—yet **the timeline itself may contain sensitive data** and must be protected.

After this lesson, learners will be able to:

1. Distinguish when an event **actually occurred**, **was detected**, **was recorded**, and **was verified**.
2. Design a timeline entry with source, evidence, confidence, owner, and links to handling decisions.
3. Normalize timestamps across systems, identifying clock skew, ingestion lag, and undetermined intervals.
4. Construct a timeline spanning detection, verification, containment, impact assessment, notification, recovery, and improvement.
5. Update new findings while preserving edit history, avoiding turning speculation into fact.
6. Use the timeline to support breach notification duties and privacy rights **under applicable regulations**, without inventing a single fixed deadline for every incident.

## 2. How does an incident timeline differ from system logs?

**System logs** are raw events emitted by applications, infrastructure, and security tools. Logs can be verbose, unsynchronized, duplicated, and devoid of business context. An **incident timeline** is a curated synthesis annotated by investigators with evidence and explanations: what happened, how we know, what remains uncertain, and how the organization responded.

For example, thousands of HTTP logs might condense into one timeline entry: "Between 08:01–08:05 UTC, an apparently compromised credential called the data export API from an unfamiliar network; evidence in EV-014 and EV-015; returned payload under verification." Never paste raw tokens, payloads, or copies of personal profiles into timeline rows.

| Characteristic | Raw logs or alerts | Investigative timeline |
| --- | --- | --- |
| Purpose | Record technical events; support search | Reconstruct sequence, explain decisions and actions |
| Source | Individual emitting systems | Multiple correlated sources |
| Certainty | May reflect a single isolated observation | Clearly states facts, hypotheses, and verification status |
| Time | Source timestamps, potentially skewed | Normalized times alongside raw timestamps and uncertainty |
| Content | May hold raw sensitive data | Minimized summary linking to separately protected evidence |
| Audience | Operations, SOC, or authorized personnel | Response team, privacy, legal, and scoped stakeholders |

A single log line does not prove a data breach occurred. Likewise, the first alert is not necessarily when the attacker began or when the organization gained sufficient basis to be "aware" of a breach under a legal rule. Timelines must record **each time concept independently**.

## 3. Time milestones that must never be conflated

### 3.1. Common milestone types

| Milestone | Meaning | Example |
| --- | --- | --- |
| **event_time** | When the technical event is believed to have happened at the source | API gateway logs suspicious request at 08:02 UTC |
| **first_suspected_time** | Earliest time currently suspected of related activity; may shift during investigation | Investigation spots an earlier similar request at 07:51 UTC |
| **detected_at** | When systems or operators first detected an indicator | SIEM fires alert at 08:11 UTC |
| **reported_at / received_at** | When the intake channel received the report | Support receives ticket at 08:13 UTC |
| **acknowledged_at** | When on-call responder or response team acknowledged receipt | On-call acknowledges at 08:16 UTC |
| **validated_at** | When investigation confirmed a specific fact or scope | Confirmed credential misuse at 09:06 UTC |
| **contained_at** | When a containment measure was verified effective | Credential revocation verified effective at 08:37 UTC |
| **decision_at** | When a key decision was made | Decided to expand investigation to secondary store at 09:20 UTC |
| **notified_at** | When notice was actually sent or acknowledged by authority, per evidence type | Notice dispatched via official channel at 12:05 UTC |
| **recorded_at** | When an investigator added or updated the timeline entry | Entry for 07:51 event added at 11:40 UTC |

For example, a request occurred at 07:51, the system detected it at 08:11, and investigators added the row at 11:40. All three timestamps carry value: **07:51 is the hypothesized occurrence time**, **08:11 is detection time**, and **11:40 is record creation time**. Never overwrite all three to 07:51 just to make rows look neat.

### 3.2. When the exact time is unknown

Occurrence time may only be known within a **window**—for example, between the last verified safe check at 02:00 and the alert at 06:00. Record **earliest_possible_time** and **latest_possible_time**, or "unknown," alongside the determination method. Never pick the midpoint and present it as an exact timestamp.

Also distinguish:

- **Initiating event:** access rights exposed or misconfiguration deployed.
- **Data access event:** query or data download took place.
- **Disclosure/impact event:** did data reach unauthorized recipients, backed by what evidence?
- **Remediation event:** action executed and effectiveness verified.

An incident can have multiple start milestones depending on perspective. Phrases like "incident started" must therefore carry a **definition** and confidence level.

## 4. Normalizing time across sources

### 4.1. Store UTC and preserve original time-zone traces

Timeline entries should carry a standardized **UTC timestamp in ISO 8601**, such as **2026-11-29T08:11:00Z**, plus the raw timestamp if cross-checking is needed. When recording local time, always use explicit offsets: **2026-11-29T15:11:00+07:00** equals 08:11Z.

Avoid entries like "Sunday 08:11 AM" lacking time zone, date, and source. Across international teams, local times without offsets easily scramble event order, especially where daylight saving transitions apply.

### 4.2. Clock skew and transmission lag

Never assume every log source maintains accurate clocks. Common pitfalls:

- Unsynchronized servers, offline mobile devices, or VMs with drifting clocks.
- Log agents batching uploads so **ingested_at** trails actual event time.
- Retry queues or buffering delivering events out of occurrence order.
- One source logging UTC while another logs local time without an offset.
- Second-granularity timestamps causing multiple events to collide on the same timestamp.
- Logs manually pasted into tickets, screenshots, or CSV exports after the fact.

Record **source_timestamp**, **time_zone_or_offset**, **normalized_time**, **ingested_at**, and **clock_skew_assessment** whenever they affect conclusions. If evidence proves a source clock runs +3 minutes fast against reference time, document that adjustment as **an analytical step** while preserving the raw source timestamp for auditability.

### 4.3. Comparing order under uncertainty

If event A falls in **08:00–08:04** and event B occurred at **08:02**, you cannot assert with certainty that A preceded B. Use request IDs, sequence numbers, correlated logs, deployment outputs, and trusted sources to establish causality. In the timeline, mark **order uncertain** rather than forcing rows into a false causal chain.

When recording inferred timestamps, phrase as: "based on source S logs and estimated clock offset, the event likely occurred within ..." rather than turning an estimate into an absolute timestamp.

## 5. Structure of an auditable timeline entry

Every timeline event must be clear enough for another investigator to understand and verify without inspecting sensitive data directly on the summary table.

| Field | Role | Notes |
| --- | --- | --- |
| **incident_id** | Links row to managed case | Use IDs free of affected individuals' names. |
| **entry_id** | Immutable row identifier | Used for cross-referencing reports and revisions. |
| **category / phase** | Detection, investigation, containment, impact, notification, recovery, closure | Select from consistent taxonomy; never use category alone to assert proof. |
| **event_time_start / event_time_end** | Timestamp or interval when event likely occurred | May be undetermined; keep source offset or origin. |
| **detected_at / recorded_at** | Detection time and timeline entry creation time | Never substitutes for event_time. |
| **summary** | Brief description free of personal payloads | Mention event and involved systems only at needed level. |
| **source_system** | System/ticket/observer providing the fact | Distinguishes direct technical evidence from verbal reports. |
| **evidence_ref** | Reference ID to separately protected evidence | Never embed raw log files, tokens, or affected-person lists. |
| **classification / confidence** | FACT, INDICATION, HYPOTHESIS and confidence level | Clarifies what is verified vs. merely suspected. |
| **analyst / owner** | Person responsible for logging, verifying, or handling | Use organizational accounts per authorization. |
| **action / decision_ref** | Action, decision, and approved basis | Links to ticket/minutes proving why action was taken. |
| **status / version** | Open, verifying, supplemented, superseded; edit history | Never silently overwrite old versions. |

**FACT** should be understood as an evidenced fact within a specific scope: for example, **a log recorded a successful request**; it does not necessarily prove **a human actually read all the data**. **HYPOTHESIS** denotes a possibility under investigation. **INDICATION** is a signal insufficient on its own to prove the target conclusion. These terms must share consistent internal definitions.

### 5.1. Simulated JSON example of a timeline entry

~~~json
{
  "incident_id": "INC-EXAMPLE-2026-011",
  "entry_id": "TL-0007",
  "phase": "detection",
  "event_time_start": "2026-11-29T08:11:00Z",
  "event_time_end": null,
  "detected_at": "2026-11-29T08:11:00Z",
  "recorded_at": "2026-11-29T08:16:42Z",
  "source_system": "siem-alerts",
  "summary": "Alert on data export API access from session using anomalous credential",
  "evidence_ref": ["EV-014"],
  "classification": "FACT",
  "confidence": "HIGH",
  "owner_role": "incident-analyst",
  "decision_ref": null,
  "status": "CURRENT",
  "revision": 1
}
~~~

This is **simulated training data**, not a real incident. FACT here means only **the alert was recorded at 08:11**; it does not confirm data was extracted. Separate timeline entries will record investigative findings on record counts and risks to data subjects.

### 5.2. Recording "unknowns" as well

A useful timeline also explicitly tracks unanswered questions:

| Open question | Why it matters | Owner and evidence needed |
| --- | --- | --- |
| When was the credential exposed? | Defines exposure duration and access window | Identity team reconciles audit logs and permission changes |
| How many profiles did the API return? | Estimates impact scale | Data team correlates gateway, DB audits, and log retention policies |
| Did content reach unauthorized devices/accounts? | Separates query, access, and disclosure | Response and privacy correlate evidence |
| Do copies exist at vendors or in exports? | Identifies where to contain and retrieve | Service owner and partners via governance channel |
| Did blocking take effect for previously issued sessions? | Assesses actual containment | Auth team inspects sessions/tokens and runs safe verification |

Marking **UNKNOWN / INVESTIGATING** is far more accurate than writing "none" before checking.

## 6. Evidence sources and timeline integrity

A timeline typically draws from: audit logs, IAM, API gateways, proxies, WAFs, databases, object storage, queues, CI/CD, cloud control planes, EDR, SIEM, APM, tickets, user reports, and vendor communications.

### 6.1. Distinguishing direct evidence from narratives

- **Direct technical evidence:** logs/events with identifiable origin, format, and verifiable retention state.
- **Indirect evidence:** metrics derived across sources, screenshots, dashboard states, or aggregated logs.
- **Reports/statements:** a user reporting strange data, a vendor describing an indicator, or support relaying a phone call.
- **Analytical conclusions:** linking facts, explaining hypotheses, and stating their limits.

When adding a report/statement to the timeline, log **who reported, intake channel, and receipt time**, then note the reporter's described occurrence time if given. Never treat a reporter's "roughly last night" as an exact occurrence timestamp.

### 6.2. Linking evidence instead of copying sensitive content

Raw evidence stays in an appropriately permissioned repository. The timeline needs only reference IDs like **EV-014**, vault locations, and minimal summaries. Never paste **access tokens, passwords, request bodies with personal data, ID document photos, medical details, or victim lists** directly into a shared timeline.

Where integrity assurance is required, evidence workflows should govern:

1. **Source and collection time:** system, extraction method, and authorized collector.
2. **Integrity hash** of the preserved artifact, plus algorithm and creation timestamp.
3. **Chain of custody:** who received, accessed, copied, or transferred it, and for what purpose.
4. **Access control and retention:** safeguarding personal data, logs, and sensitive content inside evidence.
5. **Working analysis copies:** separated from preserved originals, with transformations logged.

A hash detects changes to the hashed bytes, yet never proves by itself that the log source was truthful or the server uncompromised. Cross-check sources and assess reliability independently.

### 6.3. Never rewrite history to make a timeline "look cleaner"

Timelines evolve as new evidence emerges. If initially recorded as "first event 08:02" and a request from 07:51 is later found, **add an update entry with rationale and evidence**, marking the prior conclusion as superseded. Keep traces of editor, edit time, and old value. Avoid deleting rows that informed major decisions.

Duplicate rows from multiple systems can be **linked** into a correlated group while preserving source evidence references. Never merge distinct actions simply because they share a request ID or timestamp.

## 7. Timeline workflow during incident response

~~~mermaid
flowchart TD
    A[Receive signal or report] --> B[Log receipt time, source, and initial status]
    B --> C[Assign incident owner and protect evidence]
    C --> D[Verify facts and normalize timestamps]
    D --> E[Assess impact scope and personal data risk]
    E --> F[Contain, recover, and log effectiveness of each action]
    E --> G[Assess notification duties per law and role]
    F --> H[Update timeline with new evidence]
    G --> H
    H --> I{Unverified hypotheses or events remain?}
    I -- Yes --> D
    I -- No --> J[Reconcile, close, and capture lessons]
~~~

### Step 1 — Initialize the incident record upon a credible signal

Create an **incident_id**, log reporting source, **received_at**, receiver, potentially involved systems and data types, and initial priority. If unclear whether it is a personal data breach, label it **suspected**; never wait for final conclusions before logging intake.

Urgent actions such as restricting tokens, isolating systems, or preserving logs must follow authorized playbooks. Never delay containment just to build a pretty timeline table.

### Step 2 — Lock initial milestones and preserve sources

Store initial indicators in a permissioned space; reference alerts, tickets, logs, and relevant configs. Record system times, ingestion times, and offsets. When preservation is required, route through proper procedures; never delete originals or arbitrarily alter retention.

### Step 3 — Track event track and action track

View the timeline across **two complementary streams**:

- **System / actor progression:** config changes, access events, data exports, anomalous actions, access termination.
- **Organizational response:** alert receipt, assignment, verification, containment, privacy review, notices, recovery, and post-mortem.

Both streams can share one table provided **phase/category** is explicit. For instance, "detected 08:11" is not "contained 08:11"; "revocation command sent 08:31" is not yet "revocation verified effective 08:37."

### Step 4 — Record hypotheses, unknowns, and confidence

Correlate multiple sources whenever possible. Distinguish:

- **OBSERVED FACT:** what did the emitting source record?
- **INFERENCE:** what conclusion follows from sources, under which assumptions?
- **OPEN QUESTION:** what evidence is still needed to verify?
- **DECISION/ACTION:** what did the organization decide or execute, and who approved it?

Avoid definitive phrasing like "data was stolen" when only an HTTP 200 is confirmed. Write: "API returned HTTP 200 to suspicious request; verifying data volume and recipient."

### Step 5 — Assess personal data scope

Update **data categories**, systems, data subject groups, estimated scale, sensitivity, potential recipients, existing safeguards (e.g., encryption or access restrictions), and potential harm. Each figure needs a **source, estimation timestamp, and uncertainty range**.

Example: "estimated 120–180 accounts across invoked API set" does not mean "120–180 individuals definitely had full data exposed." Upon reconciliation, log updated versions and explain any deltas.

### Step 6 — Record decisions and when measures became effective

For each action, distinguish:

| Milestone | Example entry |
| --- | --- |
| **requested_at** | 08:31 UTC — Incident commander requests credential revocation |
| **started_at** | 08:33 UTC — IAM service begins updating permissions |
| **completed_at** | 08:35 UTC — System confirms command completed |
| **verified_effective_at** | 08:37 UTC — Post-change test confirms affected session can no longer access |

Use **verified_effective_at** only with supporting evidence. Otherwise log "unverified" so investigators know residual risk remains.

### Step 7 — Update regularly and reconcile before closure

Pick an update cadence matching severity and organizational policy; log major decisions or new evidence immediately. Before closure, reconcile timestamps, sources, status changes, notification decisions, recovery steps, and post-incident tasks. Intervals lacking data must be labeled **observability gap**, never "no events occurred."

## 8. Complete example: simulated incident at a profile service

This is a **purely simulated training scenario**. A data-export API was accessed using an apparently compromised credential. All counts and timestamps below serve solely to illustrate recordkeeping.

### 8.1. Preliminary timeline at 09:30 UTC

| Time UTC | Category | Event / recorded action | Status and source |
| --- | --- | --- | --- |
| **29/11 08:02** | Suspicious activity | Gateway logs export request using credential outside normal environment | FACT about request; EV-011; unclear if data reached recipient |
| **29/11 08:11** | Detection | SIEM raises alert on anomalous request sequence | FACT about alert; EV-014 |
| **29/11 08:13** | Receipt | Ticket enters on-call incident queue | FACT; EV-016 |
| **29/11 08:16** | Acknowledgment | On-call acknowledges and opens incident | FACT; EV-017 |
| **29/11 08:31** | Containment requested | Incident commander approves revoking affected credential | FACT about decision; DEC-003 |
| **29/11 08:37** | Containment verified | Permission check confirms revoked credential fails against authorized test API | FACT within tested scope; EV-020 |
| **29/11 09:06** | Validation | Audit reconciliation confirms credential acted outside granted purpose | Verified conclusion per EV-021; data scope under investigation |
| **29/11 09:20** | Impact assessment | Started reconciling data categories, affected subjects, and exports | FACT about activity; ACT-008 |

At 09:30, investigators **do not yet know** the earliest start time or exact number of profiles accessed. Never write in internal updates that "the incident began at 08:02 and leaked N profiles" without sufficient evidence.

### 8.2. Update with new evidence at 11:40 UTC

| Reconstructed time | Supplemental discovery time | Added to timeline | Impact |
| --- | --- | --- | --- |
| **29/11 07:51 UTC** | **29/11 11:40 UTC** | Secondary gateway audit shows earlier suspicious request; EV-026; medium confidence pending clock check | Earliest suspected activity shifts from 08:02 to 07:51 |
| **29/11 08:02–08:05 UTC** | **29/11 11:40 UTC** | Request ID correlation shows queries belong to one sequence; EV-011 and EV-027 | Updates access-window hypothesis |
| **29/11 10:58 UTC** | **29/11 11:40 UTC** | Data team supplies initial estimate of profile cohort potentially in result set; EV-030 | Opens task to verify exact data types and headcount |

**Do not change detection time 08:11** to 07:51. 07:51 is an earlier event milestone discovered **later**. Adding an older timestamp can alter scope assessment, yet does not prove the organization was aware of the breach back then.

### 8.3. Two timeline tracks shown separately in reports

~~~mermaid
gantt
    title Fictitious Example - UTC 29/11/2026
    dateFormat YYYY-MM-DD HH:mm
    axisFormat %H:%M
    section System Activity
    Early suspicious request       :milestone, a1, 2026-11-29 07:51, 0m
    Initially identified request   :milestone, a2, 2026-11-29 08:02, 0m
    section Response
    SIEM alert fired               :milestone, b1, 2026-11-29 08:11, 0m
    Response team acknowledged     :milestone, b2, 2026-11-29 08:16, 0m
    Revocation verified            :milestone, b3, 2026-11-29 08:37, 0m
    Credential misuse validated    :milestone, b4, 2026-11-29 09:06, 0m
~~~

This diagram merely visualizes **the listed milestones**; placing them on one axis does not mean every point shares equal certainty. Notes in the evidence table govern interpretation.

## 9. Timeline and data breach notification obligations

Timelines are routinely used when privacy/legal teams evaluate **whether an incident is a notifiable personal data breach, whom to notify, on what basis, and how deadlines run**.

Regulations across markets may:

- Define **personal data breach**, **awareness**, **discovery**, **confirmation**, and clock-start triggers differently.
- Specify different notice recipients such as regulators, data subjects, customers, controllers, or processors.
- Impose differing risk thresholds, exemptions, minimum content, or phased-update requirements.
- Allocate responsibilities across **controllers, processors, service providers, and related parties** by role.

Consequently, **no single formula `deadline = detected_at + X hours` holds for every incident**. Before applying one, authorized teams must verify actual laws/agreements, valid triggers, recipient scope, deadline calculation, and supporting evidence. Never mark "notified on time" simply because an email was sent.

### 9.1. Milestones to log separately for obligation evaluation

| Decision milestone | Example recording without assuming a fixed statutory limit |
| --- | --- |
| First signal intake | When alert/ticket was received and via which channel |
| Investigation started | Who was assigned, when, and with what scope |
| Basis establishing personal data involvement | Which verification finding, evidence, and timestamp |
| Preliminary risk assessment | Impact level, subject groups, sensitivity, mitigating factors |
| Notification yes/no decision | Authorized approver, rationale, assessment version |
| Notification dispatched | Timestamp, channel, recipients, version sent |
| Receipt confirmation / updates | Acknowledgment ID if any, supplemental updates and reasons |

If full data scope cannot yet be established, document **knowns, unknowns, verification plan, and expected update schedule per procedure**. Compliance decisions must not stall merely awaiting final counts if applicable rules require acting on current information.

### 9.2. Notification events carry their own evidence

Example timeline row: "On 29/11/2026 at 12:05 UTC, notification version N-001 submitted via approved portal; file ref DOC-006, submission receipt ACK-003; owner privacy lead." There is no need to copy affected-person lists or sensitive report bodies into the shared timeline table.

## 10. Privacy when creating and sharing timelines

A breach-response timeline may mention employee names, account IDs, IP addresses, customer details, and exposed data. Apply **minimization and access control**:

| Audience | Common need | Permissible content |
| --- | --- | --- |
| Technical response team | Reconstruct events, contain, and recover | Needed technical lines, evidence refs, statuses, and tasks |
| Privacy/legal team | Assess personal data, risk, and notices | Awareness times, data types, impact estimates, decisions, and evidence |
| Management | Understand impact, risk, ongoing actions | Summary timeline, confidence levels, and open uncertainties |
| Support team | Answer user inquiries per approved scripts | Verified facts, channels, and appropriate explanations |
| Partners / authorities | Fulfill obligations or coordinate handling | Approved version within scoped boundaries via secure channel |

Never send full timelines to broad group chats, public documents, or mass emails. Maintain a **detailed investigative timeline**, a **data-minimized internal report**, and **approved external messaging**, each with a cutoff time, version, owner, and verification reference. Keep links to source records inside appropriately permissioned stores.

When incidents involve children, health data, financial data, or specially sensitive data, apply stricter safeguards to evidence logging, list exports, and need-to-know access.

## 11. Practical table template for incident response

A minimal template may include:

| Entry | Event time (UTC) | Recorded at (UTC) | Phase | Summary | Evidence | Confidence | Owner | Action / status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TL-001 | 29/11 08:11 | 29/11 08:16 | Detection | Anomalous access alert | EV-014 | High, alert verified | SOC | Assigned |
| TL-002 | 29/11 08:31 | 29/11 08:34 | Decision | Approved credential revocation | DEC-003 | High | Incident commander | In progress |
| TL-003 | 29/11 08:37 | 29/11 08:39 | Containment | Revocation verified in test scope | EV-020 | High within verified scope | Identity team | Test scope complete |
| TL-004 | 29/11 07:51 | 29/11 11:40 | Investigation | Added earlier request milestone | EV-026 | Medium, checking clock | Forensic analyst | New question opened |

This template can add columns for **source timestamp, offset, revision, decision ref, status**, or links to detailed files depending on scale. Values above are mock illustrations, not real evidence, and do not confirm real personal data was leaked.

### 11.1. Rules for writing clear descriptions

**Write:**

> "08:37 UTC — Testing revoked credential via approved procedure confirmed loss of access to data export endpoint; EV-020. Previously issued independent sessions remain unverified."

**Avoid writing:**

> "08:37 — Completely safe now."

The second version omits test scope, source, confidence, and unverified alternative access paths.

## 12. Reconciling timestamps through controlled processing

When merging data across systems, use organization-approved tools operating on **authorized records**, rather than exporting raw PII logs to personal laptops.

The Python example below processes **minimized mock data only**, normalizing offset strings and sorting by occurrence time. It neither verifies source clocks, establishes causality, nor confirms a breach:

~~~python
from datetime import datetime, timezone

rows = [
    {
        "entry": "TL-002",
        "event_time": "2026-11-29T15:11:00+07:00",
        "recorded_at": "2026-11-29T08:16:42Z",
        "source": "siem-alerts",
    },
    {
        "entry": "TL-001",
        "event_time": "2026-11-29T07:51:00Z",
        "recorded_at": "2026-11-29T11:40:00Z",
        "source": "gateway-audit",
    },
]


def as_utc(text: str) -> datetime:
    # Accept only timestamps with an explicit offset.
    value = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timestamp must include a time zone or UTC offset")
    return value.astimezone(timezone.utc)


ordered = sorted(rows, key=lambda row: as_utc(row["event_time"]))
for row in ordered:
    print(
        row["entry"],
        as_utc(row["event_time"]).isoformat(),
        "recorded:", as_utc(row["recorded_at"]).isoformat(),
    )

# TL-001 2026-11-29T07:51:00+00:00 recorded: 2026-11-29T11:40:00+00:00
# TL-002 2026-11-29T08:11:00+00:00 recorded: 2026-11-29T08:16:42+00:00
~~~

Although TL-001 was logged into the case **later**, its event likely occurred **earlier** than TL-002. If an audit source suffers clock skew, normalized values remain merely time-zone conversions, **not clock-skew corrections**. Accuracy evaluation must be performed and evidenced separately.

### 12.1. What automated checks can assist with

Timeline validation rules can catch:

- Missing **entry_id**, **incident_id**, source, owner, or evidence ref for FACT entries.
- Timestamps lacking time zones or unparseable; missing **recorded_at**.
- **Event time** later than **recorded_at** without explanation (e.g., future schedules, clock errors, or typos).
- Rows marked **verified** without evidence or authorized approver.
- Edits to **detection time, awareness time, or notification decisions** lacking revision history.
- Unexamined access gaps, missing log sources, or unassessed clock skew.
- Data scopes or affected counts lacking **estimated**, **verified**, or **unknown** labels.

These checks help reviewers prioritize audits; never auto-correct critical timestamps without evidence.

## 13. Common mistakes when recording timelines

| Mistake | Consequence | Proper practice |
| --- | --- | --- |
| Using log timestamp as when the organization "knew" | Distorts response metrics and notification evaluations | Store event, detected, received, validated, and recorded separately. |
| Timestamps without time zones | Easily misorders events across sources | Use UTC ISO 8601, keeping raw timestamp and offset. |
| Writing "no leak" when no evidence appears | Turns missing visibility into a conclusion | Record UNKNOWN, checked scope, and sources needed. |
| Saying "contained" when only a request was sent | Overstates containment effectiveness | Log requested, completed, and verified effective separately. |
| Overwriting old entries without revisions | Loses initial decisions and investigative trail | Preserve revision history with editor, time, reason, and evidence. |
| Copying entire logs into reports | Multiplies PII/secret copies and leak risk | Reference evidence IDs and data-minimized summaries. |
| Sorting by ticket-entry time | Mixes late discoveries with early progression | Separate event_time and recorded_at; support multiple views. |
| Treating all events sharing an ID as one action | May merge distinct steps or miss critical actions | Correlate by source, scope, and causality. |
| Omitting who approved decisions | Hard to audit and improve response | Link decision records and authorized approvers. |
| Closing incident with unassigned critical questions | Hides residual risk and follow-up duties | Assign owners, review dates, and residual risk levels for open hypotheses. |

## 14. Post-remediation timeline and lessons learned

A timeline does not end when suspicious activity is blocked. Also record:

1. **Recovery:** service restored, data integrity verified, risky access paths addressed.
2. **Scope reconciliation:** data categories, affected objects, evidence status, remaining uncertainties.
3. **Notification decisions:** basis, approvers, dispatched notices, receipt confirmations, and updates.
4. **Long-term measures:** config fixes, architecture updates, privilege reduction, logging/monitoring upgrades, retention/deletion updates.
5. **Operational lessons:** time to detect, time to respond, time to contain, observability gaps, and playbook revisions.

### 14.1. Metrics measurable from the timeline

| Metric | Meaning | Limitations |
| --- | --- | --- |
| **Time to detect** | Delta between earliest substantiated activity and first detection | If start time is unknown, metric is an estimate requiring stated assumptions. |
| **Time to acknowledge** | Delta between intake and on-call acknowledgment | Measures intake operations only. |
| **Time to contain** | Delta between defined reference milestone and verified containment effectiveness | Never substitute command-sent time for verified-effective time. |
| **Time to assess impact** | From investigation start to evidenced impact-scope assessment | Preliminary differs from final; label status clearly. |
| **Evidence coverage** | Share of major milestones backed by source and evidence references | Does not prove all events were observed. |
| **Timeline correction rate** | Rows added, edited, or superseded with reasons | Not a "lower is better" metric; investigations evolve via updates. |

Never game metrics by backdating detection milestones or hiding inconvenient entries. Timelines serve **learning, risk reduction, and accountability**, not vanity statistics.

### 14.2. Pre-closure report review

Investigators, privacy, and authorized reviewers should verify:

- Does every major milestone and conclusion cite at least one clear source?
- Are FACT, INDICATION, and HYPOTHESIS distinguished?
- Do all timestamps state UTC/offset, units, and source skew where relevant?
- Are detection, receipt, verification, decision, and containment milestones kept distinct?
- Do data scope and impact state **estimated / verified / unknown**?
- Is there proof of notification decisions and dispatches where obligations applied?
- Is data protected inside the timeline, evidence, exports, and viewing permissions?
- Do modified milestones carry revisions, reasons, editors, and evidence references?
- Is there an open-items list with owners and verification criteria?

## 15. Practical scenarios

### Scenario A — Alert arrives after the event

The gateway logged a suspicious request at 07:40 UTC, yet the first alert reached SOC at 08:25 UTC; the incident ticket was opened at 08:33 UTC.

**Question:** Which three milestones must be logged separately? Can we say responders were aware at 07:40?

**Hint:** Log event_time = 07:40, detected/alert = 08:25, and ticket/received = 08:33 with respective sources. Never equate a log event with when accountable personnel knew or received information. Assessing "breach awareness" under applicable law requires a dedicated determination by authorized leads.

### Scenario B — Server logs have skewed clocks

Investigators see machine A logging 10:05 and machine B logging 10:03 for seemingly linked steps, and discover machine A's clock runs three minutes fast.

**Question:** Should machine A's raw log silently be rewritten to 10:02?

**Hint:** No. Keep raw times, record skew measurement evidence and measurement time, create a separate normalized/estimated milestone with confidence, and correlate request IDs and other sources before concluding causality.

### Scenario C — Block decision issued before taking effect

The incident commander requested disabling an API key at 09:00, the system confirmed the update at 09:04, yet approved verification testing only confirmed the key failed from 09:07 onward.

**Question:** Which timestamp is the containment milestone?

**Hint:** Log all three timestamps. When measuring **verified effective containment**, use 09:07 within tested scope; never treat the 09:00 request as proof of safety.

### Scenario D — Additional personal data found after preliminary report

An initial assessment stated "roughly 50 accounts may be affected," yet supplemental logs show the accessed set may be larger.

**Question:** How should the timeline and notification decision be updated?

**Hint:** Record the new source and discovery time, create a revision for the estimate with updated confidence and range, and escalate to authorized teams to evaluate whether supplemental notification is needed under applicable rules; never erase traces of the preliminary report.

## 16. Self-check questions

1. Why must **event_time**, **detected_at**, and **recorded_at** be three separate fields?
2. If the exact start time of unauthorized access is uncertain, how should it be represented?
3. Does an HTTP 200 log prove personal data was definitely read and saved by an outsider?
4. Why separate containment approval time from verified effectiveness time?
5. Upon discovering evidence of an earlier timestamp, should the initial detection timestamp be overwritten?
6. Who determines notification deadline triggers when multiple legal frameworks apply?
7. Why should timelines exclude raw tokens and affected-person lists?

**Answer hints:**

1. They represent source occurrence, signal detection, and case-record entry respectively, and may be hours apart.
2. Use an earliest/latest range, noting source, assumptions, and unverified status.
3. No; inspect what data was actually returned, recipient, access evidence, and observability limits.
4. Sending a command does not prove the change took effect across all sessions or access paths.
5. No; add a new entry and a revision to the earliest-activity conclusion while preserving detection time and update history.
6. Authorized legal/privacy teams grounded in statutes, contracts, party roles, and actual trigger definitions.
7. Because timelines serve multiple roles as summaries; copying sensitive data adds risk and can undermine evidence preservation rules.

## 17. Key takeaways

**An incident timeline is the record of events, evidence, uncertainty, and organizational response.** It must separate occurrence, detection, intake, verification, action, effectiveness, and record-entry times. Every significant entry requires a source, confidence level, owner, and edit history; never use missing logs to assert no leak occurred.

For personal data incidents, a **Privacy by Design** timeline must also minimize sensitive details in summaries, protect evidence, support impact and statutory notification assessments under applicable rules, control sharing, and manage retention/deletion. When new evidence arrives, **append and explain** new milestones in the investigative history rather than silently altering milestones that previously anchored decisions.
