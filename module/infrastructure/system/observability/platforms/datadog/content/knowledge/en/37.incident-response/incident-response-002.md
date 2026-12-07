# Declaring incidents, severity, and impact scope

When a system throws errors, the first task is not just finding an anomalous chart. The operations team also needs a shared record: what is happening, who is affected, what urgency level applies, and who is coordinating verification. If everyone describes the outage with a different number or screenshot, investigation fragments right from the start.

This lesson belongs to the **Incident Response** chapter, guiding how to declare an incident in Datadog using data from metrics, logs, APM traces, and related observability sources. The focus is declaring at the right level of currently known info, choosing severity by policy, and describing impact scope with evidence. All service names, figures, and timestamps shown are fabricated for the lab. This article does not create real incidents, edit settings, or send real notifications.

## 1. An incident is the unit of response coordination

A monitor can detect a threshold-crossing signal. An incident gathers context so multiple people can respond together: impact, evidence, coordinator, decisions, and timeline. You do not need every red monitor to create a separate incident.

Datadog considers issues with actual or potential customer impact, as well as internal situations needing urgent handling, as appropriate cases to declare an incident. Therefore, you should not wait until every impact is confirmed or root cause is found before starting coordination. [Declare an Incident docs](https://docs.datadoghq.com/incident_response/incident_management/investigate/declare/)

Fabricated examples:

- A pod restarts while the service continues serving normally may only need on-call investigation per workflow.
- Checkout timeouts for many users requiring coordination across application, infrastructure, and customer support may need an incident.
- An internal recovery system breaking right when needed can be an urgent situation even without external customer error reports.

These examples are thinking prompts, not replacements for organizational policy. Clear trigger criteria are needed so on-call responders can act while information is still incomplete.

```mermaid
flowchart LR
    A["Signal or report"] --> B["Quick verify and find related incidents"]
    B --> C["Declare if urgent coordination needed"]
    C --> D["Temporary severity and known scope"]
    D --> E["Investigate via metrics, logs, traces"]
    E --> F["Update impact and decisions"]
    F --> E
```

Quick verification helps avoid mixing up environments or duplicating incidents; it does not mean completing the investigation before declaring.

## 2. Distinguish four easily mixed pieces of information

| Information | Question it answers | Lab example |
|---|---|---|
| Severity | What response level does current impact or known risk require? | High level per policy because purchasing functionality is disrupted |
| Status | What stage is the response in? | Currently Active |
| Impact scope | Who, which feature, and which environment is affected? | Portion of checkout in production in one region |
| Confidence | How strong is the evidence for the claim? | Timeouts confirmed; payment impact unverified |

Confidence in the table is this lesson's way of recording certainty, not a claim that every organization has a built-in field with that name. It can be expressed in the description or a managed custom field.

High severity does not prove root cause is known. Conversely, knowing the exact cause of a minor bug does not make the outage more severe. An incident can keep the same severity while cause hypotheses change multiple times.

Status is also not a second severity scale. Moving from Active to Stable reflects a change in response progress; it does not automatically downgrade historical impact to a smaller level.

## 3. Write an initial declaration complete enough for others to join

A good declaration tells someone just joining where to start. Avoid generic titles like "production has a problem" or premature conclusions like "database is dead" when only seeing request timeouts.

Fabricated title structure example:

```text
[TEST] Checkout timeouts increasing in production in region lab-a
```

In this lesson, the word production describes a simulated scenario, not a real system under test. The `[TEST]` label merely helps readers recognize a practice scenario; a later section distinguishes it from the Test Incident feature.

The initial description can answer six questions:

1. **Symptom:** what are users or systems observing?
2. **Location:** which service, environment, region, or business flow?
3. **Time:** when did signs start appearing, and in what timezone?
4. **Impact:** what is confirmed, and what is unknown?
5. **Evidence:** which monitors, dashboards, queries, or traces support verification?
6. **Coordination:** who is leading, and when is the next update?

Draft example:

```text
Observed at 09:10 +07:00:
Timeout rate on checkout requests in env:prod, region:lab-a increased.
In window 09:05–09:10 there were 90 timeouts / 600 recorded checkout requests.
Confirmed order placement flow is failing within this request group.

Unconfirmed:
Unique affected user percentage, other regions, and payment transaction state.
Telemetry coverage for checkout paths outside the current filter.

Evidence:
Links to monitors and queries using the same window, environment, and region.

Planned coordination:
Checkout on-call lead; next update in 10 minutes or sooner if impact grows.
```

This is content to read and fill in, not an API payload or sent notification. Do not put tokens, payment info, or user data into descriptions for illustration.

## 4. Check context before creating a new record

Before declaring, the responder should do a quick check:

- Correct Datadog organization/site, environment, and service under investigation.
- Whether an open incident already exists for the same symptom, timeframe, and business flow.
- Whether the coordinator or initial intake lead is clear.
- Severity, visibility, and required fields for the incident type in use.
- Whether declaring triggers any communication channels, notifications, or automations.

This is an operational prep step, not an excuse to delay response during an emergency. If not all info is found yet, note what is missing and assign someone to fill it in.

If an active incident is already handling the same impact, signals can be added to that record per team workflow. If they are two independent issues, keeping separate records can improve assignment and tracking. Do not merge solely because two monitors share a `team` tag, and do not split solely because monitor names differ.

A shared dependency is a hypothesis worth investigating, not enough to assert all symptoms share a cause. Record suspected links alongside evidence before deciding to merge coordination.

## 5. Declaration paths in Datadog

Datadog supports declaring from the Incidents page, a monitor, or a graph. When declaring from a monitor, the monitor is attached as an incident signal; from a graph, the graph can also be brought into investigation context. In the declaration modal, title and severity are required components; Incident Commander is the person leading response. Additional fields depend on organization config. [Declaration modal and entry points docs](https://docs.datadoghq.com/incident_response/incident_management/investigate/declare/)

In an environment permitted for practice, the sequence can be:

1. Open the Incidents area on the Datadog site in use.
2. Choose the declaration action appropriate for the exercise.
3. Read helper text and your organization's severity descriptions.
4. Fill in title, initial severity, coordinator, and required fields.
5. Review visibility, impact, and integration options before confirming.
6. After creating, inspect the record and signals to ensure content matches intent.

Button names and displayed fields may vary by site, permissions, or configuration. This lesson does not require enabling a new integration to follow these steps.

Declaring from a monitor does not make every service related to that monitor confirmed as impacted. The signal explains why investigation started; the impact description needs separate evidence of effect.

If automatic declaration is configured, verify values populated from the source before using them for conclusions. A wrong or missing tag can distort context even when the alert signal is real.

## 6. Severity must have a shared definition

Severity helps teams pick appropriate mobilization and coordination cadence. It is useful when teams share the criteria, not just the same character string.

By default Datadog uses SEV-1 through SEV-5, with lower numbers being more severe. Organizations can change config, start the highest level at SEV-0 or SEV-1, replace descriptions, and enable an Unknown level. Therefore read the active definitions; do not assume SEV-1 always carries the same meaning in every organization. [Severity configuration docs](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/information/)

The table below is a **fabricated lab policy**, not Datadog defaults:

| Lab level | Illustrative meaning | Question to decide |
|---|---|---|
| SEV-1 | Core business function broadly disrupted or severe consequences ongoing | Do multiple teams and decision leads need immediate mobilization? |
| SEV-2 | Important function significantly degraded within a defined scope | Which user group cannot complete primary work? |
| SEV-3 | Limited impact, with a verified workaround | Are scope limits and workaround effectiveness confirmed? |
| SEV-4 | Minor impact, needs coordination without blocking main flow | Is there evidence the impact is genuinely minor? |
| SEV-5 | Trivial issue per lab workflow | Is there still a reason for an incident over normal operational work? |

Do not use the lab table to replace your organization's existing criteria. In practice, data, transaction integrity, business timing, key accounts, or loss of recovery capability can raise urgency even when affected request volume is small.

Severity is not necessarily a formula taking the maximum error percentage. Consider level of functional loss, scope, duration, recoverability, and what consequences uncertainties might create.

## 7. Use Unknown to mean undetermined

If the organization enables Unknown, this level can express that severity has not yet been determined. Unknown does not mean "lighter than SEV-5," nor does it mean zero customer impact.

Suppose on-call just received a checkout alert without knowing scope yet. A record stating "severity undetermined; checking production and incomplete request count" is more useful than picking a low level just to complete the form.

It must be accompanied by:

- Observed facts, source, and timestamp.
- Unknowns that could change mobilization level.
- Person responsible for re-triaging.
- Next update time or condition requiring immediate review.

A 5- or 10-minute mark used in a lab is a training choice, not a Datadog product SLA. When signs suggest severe consequences, do not hold Unknown waiting for every number; apply the organization's escalation workflow.

If Unknown is not in the config, pick a temporary level per active policy and note the reason and confidence. Do not edit the severity list during declaration just to make the form match study examples.

Severity can change as understanding improves. Well-grounded reclassification is a normal part of response; keep history so everyone knows what info prior decisions relied on.

## 8. Describe scope along useful dimensions

"Checkout impacted" is still too broad for others to investigate. A scope description should show the boundaries of impact and the boundaries of evidence.

| Dimension | What to record | What to avoid |
|---|---|---|
| Function | Place order, confirm payment, view cart | Writing only machine or pod names |
| Service | Service showing symptoms and services confirmed involved | Calling every dependency impacted |
| Environment | Production, staging, or lab environment | Mistaking staging data for production impact |
| Location | Regions, zones, or entry points checked | Extrapolating one region to global |
| Audience | Tenant group, account type, device, or request route | Exposing unnecessary user identities |
| Time | Observation window, known or estimated start | Saying "since earlier" without a timestamp |
| Degree | Total failure, timeout, slow, inconsistent data | Lumping every degradation as "down" |
| Certainty | Confirmed, suspected, unchecked | Turning missing signal into proof of no impact |

These dimensions are a descriptive framework; not all exist as native fields. Choose info relevant to the system; record details in the summary or organization-managed fields.

Example:

```text
Confirmed:
Order creation flow in env:prod, region:lab-a has timeouts in window 09:05–09:10.
90/600 checkout requests recorded by lab source timed out.

Checking:
Mobile users, region:lab-b, and orders charged without confirmation.

Insufficient evidence to conclude:
Entire platform is disrupted; database is the cause; data was lost.
```

A good scope can expand once new evidence arrives. You do not need the broadest sentence right away to convey urgency.

## 9. Separate confirmed impact from technical hypotheses

Metrics show degree and trend. Logs and traces can show where failed requests go. These sources must be combined in the same context to avoid confusing correlation with causation.

In the lab scenario:

- Metrics confirm timeouts rose in `checkout-lab`.
- A group of traces show prolonged spans calling `payment-lab`.
- Logs on a worker report connection wait timeouts.

Those three facts help form a hypothesis about the call path or waiting resources. They do not themselves prove the payment service, database, or network is the root cause. A request can spend significant wait time in an earlier layer before reaching the dependency.

Structure descriptions into three parts:

```text
Observation:
Checkout request timeouts increased; inspected traces show high wait time.

Hypothesis:
Possible connection bottleneck on the payment call path.

Verification:
Compare failed and successful request sets; check connection pool, dependency,
and recent changes for the same environment, region, version, and time window.
```

This is an operational note style, not three mandatory Datadog fields. If placing a hypothesis into Root Cause for tracking, state clearly that it is unconfirmed and update it if disproven.

A statement of "cause undetermined" can still accompany a very specific impact description. Conversely, knowing a host ran out of memory is not enough to know how many customers were affected.

## 10. Record counts and rates with explicit denominators

Quantified impact requires units, filters, and a time window. The figure 15% does not itself say whether it is percent of requests, sessions, users, or transaction value.

With lab data:

```text
Window: 09:05–09:10 +07:00
Observed set: checkout requests, env:prod, region:lab-a
Timeouts: 90 requests
Total requests in set: 600 requests

Timeout rate in observed set = 90 / 600 × 100% = 15%
```

Appropriate phrasing: "15% of recorded checkout requests in this observed set timed out." Do not convert it into "15% of global customers cannot buy anything."

Questions to ask before generalizing:

- Does the source capture completely or only sample?
- Do retries cause one user action to generate multiple requests?
- Could timed-out requests have completed backend work after the client gave up?
- Does the filter omit a path or user group?
- Does total requests belong to the exact same set as failed requests?

Successful request count also may not equal successful order count. If decisions depend on transaction impact, use the appropriate business source and agreed reconciliation method.

Suppose the whole platform has one million requests in the same period, but only 600 requests are checkout in the viewed set. Dividing 90 by one million can make the error level look tiny while the relevant group's purchasing function is severely degraded. Pick the denominator matching the business question to answer.

If reliable numbers do not exist yet, note "not yet quantified" alongside qualitative evidence. Do not fill in 0 just to complete a table.

## 11. Distinguish the timestamps

An incident is often declared after impact has begun. Keep separate when customers first experienced impact, when it was detected, when it was declared, and when impact ended.

Datadog distinguishes `declared`, `detected`, and `resolved`. Per docs, `detected` can be pulled from the source resource when declared from a Datadog signal; if not declared from such a source, it equals `declared`. Therefore do not assume the auto-filled timestamp is when humans actually recognized all impact. [Incident timestamps docs](https://docs.datadoghq.com/incident_response/incident_management/analytics_and_reporting/)

Lab table using date 2026-11-29, timezone +07:00:

| Milestone | Fabricated time | Meaning |
|---|---|---|
| Impact started | 09:02 | After investigation, first affected request confirmed |
| Monitor signaled | 09:07 | Sign detected via monitor |
| Incident declared | 09:12 | Coordination record started |
| Impact ended | 09:25 | Business flow returned to verified acceptable level |
| Moved to Resolved | 09:40 | Response portion completed per active definition |

In the example, the impact window 09:02–09:25 is 23 minutes, while declaration to Resolved is 28 minutes. Do not substitute one duration for the other.

At declaration at 09:12, impact might only be known since 09:05. After verifying evidence back to 09:02, update the milestone and record the basis; do not fabricate precision the source does not support.

State timezones clearly. `2026-11-29T09:02:00+07:00` and `2026-11-29T02:02:00Z` denote the same instant. When sharing across teams, avoid sending a timestamp without date or offset and letting everyone guess.

Timestamp overrides in Datadog must be enabled and require appropriate permissions. Overrides can change analytics calculations without rewriting auto-recorded timeline history; retain reasons and evidence when adjusting. [Timestamp overrides docs](https://docs.datadoghq.com/incident_response/incident_management/analytics_and_reporting/#timestamp-overrides)

Do not edit times just to make metrics look better. If a milestone is uncertain, describe the source and estimated range so readers can judge reliability.

## 12. Record customer impact in the Datadog record

In Overview, Datadog lets you update incident details and record customer impact with start and end timestamps. These impact data feed into incident analytics. [Describe an Incident docs](https://docs.datadoghq.com/incident_response/incident_management/investigate/describe/)

When entering impact info, describe the affected experience or workflow outcome. "A pod restarted" is a technical phenomenon; "users did not receive order placement confirmation" is closer to the impact needing coordination.

Sample record:

```text
Confirmed impact:
Part of order creation actions in region lab-a received timeouts or no confirmation.
Quantified scope: 90/600 checkout requests in window 09:05–09:10.
Impact on unique users and payment status under verification.

Start:
09:02 +07:00, re-determined from request evidence after investigation.

End:
Unconfirmed at declaration; update after recovery checks.
```

Do not pick the end time right when rollback starts or right when a monitor recovers. Require proper recovery criteria: critical requests or journeys succeed, error/latency rates stay stable over a team-accepted window, and no confirmed impact remains.

If multiple user groups or multiple impact waves exist, keep descriptions and times clear enough to tell apart. Do not sum overlapping windows into total duration or total unique users without a corresponding calculation method.

An urgent internal incident may have no external customer impact. Record accurately the difference between "confirmed no impact within checked scope" and "unknown whether there is impact."

In the create-incident API, `customer_impacted` is a required boolean; when true, `customer_impact_scope` description is needed. This boolean has no third state expressing Unknown. Integrations must have a clear convention for unknown cases, with description and update workflow; do not treat false as proof of verified non-impact. [Create an incident API docs](https://docs.datadoghq.com/api/latest/incidents/create-an-incident/)

## 13. Update severity as impact becomes clearer

A reclassification decision should note timestamp, new facts, before/after levels, and reason. Avoid changing the label without explanation, since participants need to know what changed.

Lab progression:

| Timestamp | New facts | Illustrative decision |
|---|---|---|
| 09:12 | Timeouts confirmed, scope outside region lab-a unknown | Temporary level per policy; note ongoing investigation |
| 09:16 | Confirmed relevant group's purchase flow significantly degraded | Set SEV-2 per lab policy |
| 09:20 | Discovered expanding impact and transactions needing reconciliation | Review mobilization immediately; may raise severity if criteria met |
| 09:25 | Part of functionality recovered, transactions still unverified | Keep description of remaining impact; do not conclude all impact is gone |

Levels and decisions above belong only to the fabricated scenario. Do not use elapsed time or number of people on the call as the sole condition to change severity.

Lowering severity when new info proves smaller impact can be appropriate. However, an outage cooling down after mitigation does not erase historical impact. Retain history and clarify what current policy basis severity reflects.

When editing severity, services, or teams, check notification consequences. Datadog notification rules can trigger on declaration or when updated attributes match rule conditions; not every edit sends the same way. [Incident Notification Rules docs](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/notification_rules/)

Designating one coordinator to decide classification reduces flip-flopping by multiple people. Others should still supply facts and challenge scope when new evidence emerges.

## 14. Status tracks progress, severity describes seriousness

By default Datadog has Active, Stable, and Resolved; Completed can also be enabled. Docs describe Stable as no longer impacting others while investigation is incomplete; Resolved as no longer impacting and investigation complete; Completed as all remediation completed. Read your organization's configured descriptions before transitioning status. [Status levels docs](https://docs.datadoghq.com/incident_response/incident_management/investigate/describe/#status-levels)

Do not confuse "acknowledged" with "impact ended." An acknowledged page, a person added to an incident, or an approved rollback plan do not themselves prove impact is over.

Similarly, monitor recovery is one piece of evidence to review. It might recover because the signal genuinely improved, because tracked routing changed, or because the filter stopped receiving the same data. Incident status changes should rely on the outage's recovery criteria with supporting evidence.

If checkout flow recovered while prior transactions are being verified, state the inconclusive portion explicitly. Pick status per organizational definitions; do not use a label to hide customer-impacting work that remains unclear.

Keep these facts separate: assessed seriousness, response phase, impact duration, and remaining remediation items. Readers then do not have to infer everything from one status color.

## 15. Pick meaningful services, teams, and properties

A clear description helps humans understand; structured properties help filtering, reporting, and routing per configured rules. Maintain alignment between the two.

Datadog provides default property fields like Detection Method, Summary, Root Cause, Services, and Teams. Services can use APM service names when APM is configured; Teams pull from teams in the organization. Custom fields can add classification dimensions the organization needs. [Property Fields docs](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/property_fields/)

In the lab, distinguish:

| Information | Usage |
|---|---|
| Service with symptoms | Where failed requests are confirmed, e.g. `checkout-lab` |
| Dependency under check | Technical link needing inspection, not yet asserted as impacted |
| Coordinating team | Lead hub assembling response activities |
| Participating team | Supplies needed expertise or operational permissions |
| Environment/region | Context preventing mismatched signal pairing |
| Detection method | Initial detection source, not root cause |

The table is the lesson's breakdown, not a rule that every row has its own native field. If there is only one Services list, use the summary to clarify each service's role instead of letting readers assume every listed name suffered equal impact.

Name services consistently with telemetry so responders open the right APM, logs, and dashboards. When two environments share a service name, record environment with queries or links; a service list alone may not express full scope.

A field marked "Required at Declaration" in the UI does not automatically enforce that requirement on Workflow automations or API requests. When an organization uses multiple declaration paths, verify actual data produced by each path. [Required at declaration docs](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/property_fields/#required-at-declaration)

Do not enter speculative values just to pass a required field. If the organization allows an "undetermined" value, follow that convention and assign someone to update later.

## 16. Visibility and incident type are two separate concerns

Picking an incident type can apply appropriate workflows, fields, and automations. It does not automatically create an access control boundary.

Per Datadog, an incident with organization visibility can be viewed by anyone with Incidents Read permission; private limits access to responders or those with Private Incidents Global Access. Incident type has no separate access control. Thus simply changing type to "Security" does not make an incident private. [Incident visibility docs](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/information/#private-incidents-incident-visibility)

Before recording sensitive information, verify who can view the record and where content will be copied via integrations. Incident permissions do not guarantee every linked chat, ticket, or document shares the same viewer scope.

Exercises only need fabricated data. In real response, use identifiers or links matching organizational process instead of pasting raw logs with secrets or personal data into titles. Titles typically appear in more places than detailed investigation notes.

Do not delay an urgent alert because a long description isn't finished yet. You can declare with appropriate minimal content, limit sensitive info, and add evidence via permitted channels.

## 17. Practice with properly configured Test Incidents

Putting `[TEST]` in a normal incident's title only changes text in the title. It does not automatically switch the incident to test mode or disable notification rules.

Datadog has a dedicated Test Incident feature, which must be enabled before use. By default, test incidents do not appear in search or analytics and do not run integrations or notification rules; declarers can re-enable these behaviors in options. Test incidents show a purple banner to stand out. [Using Test Incidents docs](https://docs.datadoghq.com/incident_response/incident_management/guides/test_incidents/)

If the practice environment is prepared and learners have suitable permissions:

1. Open the Incidents page.
2. In the menu next to Declare Incident, choose **Declare Test Incident**.
3. Fill in the fabricated scenario content.
4. Check test options before confirming, especially running integrations and sending notifications.
5. After creation, inspect the banner and content to confirm the right record type.

This procedure guides lab environments permitted by the organization. If the test feature is unavailable or permissions are unclear, learners can still complete the lesson on paper drafts; there is no need to create a regular incident as a substitute.

Test options only describe configured behavior. If you actively enable integrations or notifications to practice, determine recipients and participants beforehand; do not assume the word "test" makes every action purely simulated.

To evaluate lesson outcomes, check the ability to describe and classify incidents. The number of incidents created is not a measure of understanding impact.

## 18. Exercise: declaring a checkout timeout

The standalone scenario below uses 10:00 in timezone +07:00. Facts are supplied step by step so learners practice updating assessments.

### 18.1. Round one: symptom known, full impact unknown

Lab data:

```text
10:04: Monitor alerts checkout timeout rate increased.
Observed set: env:prod, region:lab-a, window 10:00–10:04.
60 timeouts / 400 recorded checkout requests.
One Synthetic order-placement run did not complete.
No unique user count or confirmation from transaction system yet.
region:lab-b not checked yet.
```

Draft title and summary. Keep explicit "15% of requests in recorded set" and "one Synthetic run did not complete"; do not write "15% of global users lost orders."

Decide if an incident is needed per lab policy: purchasing flow shows signs of impact and needs multi-source coordination to verify. Record temporary severity or Unknown if enabled and aligned with workflow; state who will re-evaluate.

The declaration must include:

- Initial symptom and scope.
- Time range, timezone, and detection source.
- Severity level and temporary rationale.
- Planned coordinator.
- Unverified parts and next update time.

### 18.2. Round two: confirming a more specific scope

Additional data at 10:08:

```text
Lab business source confirms a group of order creation actions received no confirmation.
Successful requests in region:lab-b have not shown the same symptom
in the checked window; coverage of some clients remains unclear.
Several error traces show wait time on the payment-lab call path.
```

Update impact scope: order impact in lab-a now has stronger evidence. For lab-b, record only the checked result and coverage limit; do not claim "definitely no impact to any users."

Set severity per the lab policy table. If selecting SEV-2 because an important function degraded significantly in confirmed scope, record that reasoning. Do not use a dependency name in a trace to automatically raise or lower severity.

Assign verification of the payment call path hypothesis. Root cause is still not concluded from the inspected traces alone.

### 18.3. Round three: scope shifts and preserving history

Additional data at 10:12:

```text
Discovered a mobile client group taking a different path not queried in round one.
Some timed-out actions have backend results needing reconciliation.
Team-approved mitigation started in the simulated scenario.
```

Expand the under-investigation section and review severity per known risk. Note that round one's denominator reflected only the observed path, not all of checkout.

Record when the new fact became known. If later confirmed that actual impact began before 10:00, save the start time with evidence; do not change when the fact was learned to an earlier time to create the impression it was known from the start.

Do not write "restored" just because mitigation has begun.

### 18.4. Round four: verifying recovery

Final data:

```text
10:20: Checkout monitor recovers.
10:20–10:24: Selected lab paths rechecked, requests succeed;
error and latency metrics return to exercise acceptance levels.
10:24: Completed reconciliation of transaction actions needing check in lab set.
```

Learners should explain why 10:20 is not automatically the confirmed impact end time for all issues. With these lab facts, you can record the conditions and evidence leading to recovery confirmation at 10:24, then pick status per active definitions.

If a subset of transactions remains unreconciled, state the remaining part clearly. Do not conclude all customers are impact-free just because new requests succeed.

### 18.5. Exercise deliverable

Submit a draft containing title, severity with rationale, confirmed scope, investigating scope, evidence, timestamps, and update notes. No need to create a real record.

A new reader must be able to determine: which feature failed, how far data covers, who needs mobilizing, what would change severity, and what evidence is required to conclude impact ended.

## 19. Common declaration mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Waiting to know root cause before declaring | Delayed coordination and recording | Declare based on symptoms and known impact; mark unconfirmed parts |
| Every red monitor creates an incident | Impact becomes fragmented | Check active records and relationships between signals |
| Taking severity directly from monitor priority | Can mis-size mobilization | Use organizational incident criteria and actual impact |
| Interpreting Unknown as non-severe | Delays re-evaluation | Record classifier, review time, and remaining unknown risks |
| One broken region written as global | Wrong mobilization and communications | State observation bounds; check the rest |
| Treating missing telemetry as no impact | Missed impact | Check coverage and alternative sources |
| Converting request rate into user rate | Wrong subject and denominator | Keep unit, window, and counting method |
| Calling a dependency seen in trace root cause | Investigation locks onto early hypothesis | Separate observations, hypotheses, and verification |
| Recording impact start as declaration time | Inaccurate impact duration | Keep declared, detected, and impact start separate |
| Monitor recovery equals incident impact ended | Missed lingering consequences | Verify recovery by functionality and related data |
| Treating `[TEST]` text as test mode | May fire real notifications or integrations | Use Test Incident mechanism and inspect options |
| Changing incident type to restrict viewers | View permissions may not change | Verify actual visibility and permissions |

A declaration does not need to be long to be right. It needs to separate facts, limits, and next actions.

## 20. Handoff template so a declaration can be investigated further

The template below is a readable/fillable record, not an API schema:

```text
Title:
Incident type / test mode if used:
Datadog organization/site and visibility:

Symptom:
Business function:
Service / environment / region:
Confirmed affected audience:
Quantified impact, unit, and denominator:
Data window, timezone, and coverage limits:

Current severity:
Applied policy definition:
Reason and confidence level:
Severity change timestamp / reason:

Impact start:
Basis or estimated range:
Detection time and detection source:
Declaration time:
Impact end and confirming evidence, if available:

Related signals / dashboards / logs / traces:
Hypotheses under test:
Unverified scope:
Coordinator and investigation leads:
Next update time:
Recovery verification criteria:
```

Learners complete the lesson when they can declare from incomplete info while staying accurate, pick severity by active definitions, and describe scope with clear evidence and denominators. They should be able to explain why a signal does not replace impact, Unknown does not mean no impact, and declaration time does not mean impact start time.

A useful incident record helps newcomers understand the situation fast enough to continue work. Updating impact, scope, and classification rationale with new facts keeps response aligned while investigation continues.