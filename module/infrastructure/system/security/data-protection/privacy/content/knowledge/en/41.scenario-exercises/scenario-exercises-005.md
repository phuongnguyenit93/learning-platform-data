# Designing a Privacy-Respecting Analytics System

> **Chapter:** Scenario Exercises  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose specification, collection minimization, transparent notice, and data subject rights to Privacy by Design, sharing management, retention, data deletion, and privacy impact assessments.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Break down an analytics request into **specific measurement purposes**, required metrics, affected user groups, and supported product decisions.
2. Design data flows from devices to collectors, pipelines, analytics warehouses, and dashboards, clearly identifying personal data at each point.
3. Choose identifier models, event schemas, precision levels, retention periods, and aggregation techniques appropriate to the purpose.
4. Design choice and notice mechanisms aligned with processing bases, and enforce those states across SDKs, APIs, backends, vendors, and background jobs.
5. Reduce risks of re-identification, cross-service tracking, excessive access, and attribute inference from analytics datasets.
6. Plan testing, DPIA/PIA where needed, quality metrics, and evidence to verify the system post-deployment.
7. Handle edge cases such as user opt-outs, withdrawals, children, sensitive data, multi-device usage, offline behavior, vendors, and deletion requests.

## 2. Scenario: Product Wants to Understand Usage Behavior

A learning platform wants to build an analytics system to answer:

- Do learners complete lessons?
- Which step causes users to drop off most often?
- Does search help users find needed content?
- At what rate do learners return weekly?
- Which device groups or app versions experience more usability errors?

The development team's initial proposal is to install an analytics SDK, attach a stable ID to every event, capture all mouse/touch interactions, URLs, search queries, locations, exact timestamps, and device details, and send them to a third-party vendor. Data would be kept indefinitely "so we can analyze more later."

This approach creates risks exceeding the stated measurement need. The system could record study habits, topics of interest, activity schedules, and potentially sensitive info; a stable identifier also allows linking events over long periods or across multiple services.

**Design task:** build analytics sufficient to answer product questions while limiting data, purposes, accessors, recipients, and retention periods. Every decision must have a rationale and tests to prove compliance.

## 3. Start with Product Questions, Not SDKs

Before picking tools, define **which decisions will be improved by the metrics**.

| Product Question | Potentially Needed Metrics | Not Automatically Needed |
|---|---|---|
| Do learners complete lessons? | Start/completion counts per lesson, cohort completion rates | Answer contents, every screen tap |
| Which step has high drop-off? | Step start and completion events, bucketed durations | Recording all keystrokes |
| Is search effective? | Results/no-results flags, categorized query groups | Storing verbatim text of every query if unnecessary |
| Which version has more errors? | App version, error category, broad device type | Stable cross-app hardware identifiers |
| How does weekly usage change? | Weekly active counts or session counts by definition | Indefinite detailed behavioral histories |

### 3.1. Write Testable Purpose Statements

An overly broad purpose like "improve experience and business analytics" makes setting boundaries hard. A better purpose:

> Measure lesson start and completion rates by week, content type, and app version to identify steps with high drop-off rates and improve learning flows.

From this purpose, required events, aggregation levels, retention durations, and report viewers can be defined.

### 3.2. Separate Distinct Purposes

Do not bundle the following into a single purpose:

- Product operational analytics.
- Error and performance monitoring.
- Marketing or personalized advertising.
- Cross-service behavioral user tracking.
- Product research using granular data.
- Fraud detection or security.

Each purpose has distinct needs, processing bases, notices, choices, data, and lifespans. User permission for one purpose does not automatically authorize the rest.

## 4. Build a Data Inventory and Event Taxonomy

### 4.1. Map the Flow

A typical analytics system includes:

1. **Web/mobile app:** captures arising events.
2. **SDK or event adapter:** normalizes names, properties, and preference states.
3. **Collector/API gateway:** authenticates sources, enforces policies, and filters data.
4. **Stream/queue:** transfers events asynchronously.
5. **Raw zone:** stores granular events with restricted access.
6. **Processing layer:** filters, deduplicates, classifies, and aggregates.
7. **Warehouse/mart:** stores purpose-scoped analytics data.
8. **Dashboard/BI:** displays role-scoped metrics.
9. **Vendors:** may receive partial events or process infrastructure under contract.

~~~mermaid
flowchart TD
    A["Web/Mobile"] --> B["Event adapter and privacy gate"]
    B --> C["Collector/API gateway"]
    C --> D["Queue with schema version"]
    D --> E["Restricted raw zone"]
    E --> F["Filter, aggregate, deduplicate"]
    F --> G["Analytics warehouse/mart"]
    G --> H["Role-based dashboard"]
    C --> I["Approved vendor"]
    J["Purpose and preference service"] --> B
    J --> C
    J --> D
    K["Retention/deletion workflow"] --> E
    K --> G
    K --> I
~~~

The diagram shows a reference architecture. Choice enforcement should have checkpoints on both client and server; do not rely on a single UI flag.

### 4.2. Classify Data Fields

| Category | Examples | Suggested Handling |
|---|---|---|
| **Event name** | `lesson_started`, `lesson_completed` | Restricted names; no personal names or free-text content |
| **Business context** | `content_type`, `step_id` | Allow only vetted categorical values |
| **Time** | occurrence timestamp | Round or bucket when high precision is unnecessary |
| **Session reference** | random session ID | Limit lifespan and scope; avoid stable IDs if unneeded |
| **Account reference** | account ID | May be pseudonymous personal data; control linkage |
| **Device/network** | device type, IP | Do not store full IP if unneeded; separate security logs from analytics |
| **User-generated content** | questions, answers, searches | Avoid capturing raw text; prefer categories or counters |
| **Sensitive context** | health, finance, children's topics | Exclude from default analytics or assess very strictly |
| **Derived attributes** | interest groups, engagement level | Can still relate to individuals; assess inference and re-identification |

### 4.3. Enforce Schema Allowlists

Do not let clients send arbitrary objects with hundreds of properties. Create schemas with allowlists per event, data types, value domains, and purposes.

Example:

~~~json
{
  "event_name": "lesson_completed",
  "schema_version": 2,
  "event_time_bucket": "2026-11-30T10:00Z",
  "properties": {
    "content_type": "video",
    "difficulty_band": "intermediate",
    "app_version_major": "4"
  }
}
~~~

This is synthetic aggregate data. It lacks names, emails, assignment content, IPs, or stable device IDs. Even without direct identifiers, combinations of timing, rare content, and small groups can make an individual identifiable; evaluate in context.

## 5. Minimization-Driven Event Design

An event should capture **exactly what is needed to answer the product question**.

| Broad and Risky Event | More Minimal Event | Rationale |
|---|---|---|
| `every_click` with coordinates and screen text | `lesson_step_completed` | Measures step completion without logging every action |
| `search_query_raw` | `search_result_count_band`, `query_category` | Evaluates search effectiveness without storing raw text |
| `full_url_with_params` | allowlisted `screen_id` | Avoids tokens, emails, or personal data in query strings |
| `user_profile_snapshot` | Selected evaluated cohort attributes | Avoids copying entire profiles into analytics stores |
| `precise_timestamp_and_location` | Time buckets or broad region when truly needed | Limits inferring daily schedules |
| `free_text_error_context` | `error_code` and error category | Avoids logging user content or secrets |

### 5.1. Avoid Default Auto-Capture

Features that automatically record all clicks, session replays, form inputs, clipboards, or DOMs can capture passwords, payment details, personal profiles, and sensitive data.

If replay functionality is truly necessary:

- Disable by default on pages/forms containing sensitive data.
- Mask input fields and private content areas.
- Block capturing clipboards, tokens, session secrets, and unnecessary content.
- Restrict viewer groups, retention, and vendors.
- Test with synthetic data to prove masking works.
- Consider structured event measurement instead of replay.

### 5.2. Intentional Precision Reduction

Ask whether each field truly needs its current precision:

- Time by second, or by hour/day?
- Exact age, or age band?
- GPS coordinates, or country/broad region?
- Stable ID, or short-lived session reference?
- Free-text string, or an enum?
- Per-event records, or daily counters?

Reducing precision can lower identification and inference risks; however, **it does not automatically make data anonymous**.

## 6. Identification: Anonymous, Pseudonymous, and Aggregate

| Approach | Description | Limitations |
|---|---|---|
| **No person-level ID** | Store only counters or aggregate events | May not support cohort or individual journey analysis |
| **Random session ID** | Link events within a single session | Still potentially identifiable via content, timing, or IP |
| **Pseudonymous ID** | Replace direct identifiers with a reference code | Re-linkable via mapping tables/secrets or external sources |
| **Stable account ID** | Track the same account long-term | Increases historical linkage and profiling capability |
| **Aggregate data** | Figures grouped by cohorts | Tiny groups or repeated queries can disclose individuals |

### 6.1. Do Not Call Hashes Anonymous

Hashes of emails or phone numbers can be brute-forced from structured value spaces, especially without proper secrets. HMAC with a secret key mitigates certain matching risks, yet data remains pseudonymous if the organization can re-link via keys or other sources.

### 6.2. Designing Session References

If the product must analyze event sequences within one session, use a random token that expires shortly. Never reuse session IDs across multiple purposes or services; avoid putting them in public URLs or external logs if unneeded.

### 6.3. Isolate Mapping Tables

If a valid reason exists to link analytics back to accounts, store mapping tables in an isolated zone with narrow permissions and defined lifespans. Analysts should receive only pseudonymous codes or aggregate data whenever possible. Access to mapping tables must have an owner, audit trail, and clear purpose.

## 7. Choice Mechanisms, Notices, and Collection Gates

You cannot decide a single consent model for all analytics. Determine **processing bases per purpose, region, data type, and technology used**. Where processing requires consent, there must be a valid, demonstrable opt-in action; where relying on another basis, transparency obligations and corresponding rights still apply.

### 7.1. Design Requirements

- Notices describe event types, purposes, recipients, and retention in clear language.
- Analytics choices are separate from marketing and other purposes.
- Do not initialize SDKs or send optional events before appropriate conditions are met.
- Changes or withdrawals propagate to clients, collectors, queues, warehouses, and relevant vendors.
- Never treat network errors or missing preference records as implied consent.
- Users can access privacy settings and see active choices.
- Copy and choices suit user groups, including specific requirements for children if applicable.

### 7.2. Choice Flow

~~~mermaid
flowchart TD
    A["User opens feature"] --> B["Display required notice"]
    B --> C{"Valid processing condition?"}
    C -->|Unclear / required choice missing| D["Do not send optional events"]
    C -->|Yes| E["Collect events strictly within purpose"]
    D --> F["Save state and version per design"]
    E --> F
    F --> G["User changes/withdraws"]
    G --> H["Update authoritative state source"]
    H --> I["Block new events and handle queues/vendors appropriately"]
    I --> J["Verify via requests and audits"]
~~~

### 7.3. Testing Event Ordering

Capture network traffic before the page loads. A common bug is an SDK firing before the CMP/preference service finishes loading. A banner shown afterward cannot undo events already transmitted prior to choice when waiting for choice is required.

## 8. Proposed Architecture: Privacy Gate and Collector

### 8.1. Client-Side Privacy Gate

Clients can filter events before sending, but this is only a risk-reduction layer. Clients are not fully trusted sources: they can be modified, buggy, or bypassed directly.

~~~ts
type AnalyticsPurpose = "product_analytics";
type Preference = "undecided" | "granted" | "denied" | "withdrawn";

type EventName =
  | "lesson_started"
  | "lesson_completed"
  | "search_performed";

type SafeEvent = {
  eventName: EventName;
  purpose: AnalyticsPurpose;
  occurredAt: string;
  properties: Record<string, string | number | boolean>;
};

function maySendAnalytics(
  preference: Preference,
  purpose: AnalyticsPurpose
): boolean {
  return purpose === "product_analytics" && preference === "granted";
}

function buildLessonCompletedEvent(
  preference: Preference,
  contentType: "video" | "article" | "quiz",
  difficulty: "beginner" | "intermediate" | "advanced",
  now: Date
): SafeEvent | null {
  if (!maySendAnalytics(preference, "product_analytics")) return null;

  return {
    eventName: "lesson_completed",
    purpose: "product_analytics",
    occurredAt: new Date(
      Math.floor(now.getTime() / 3600000) * 3600000
    ).toISOString(),
    properties: {
      content_type: contentType,
      difficulty_band: difficulty
    }
  };
}
~~~

This is an illustrative example; production preference state must be authenticated and synchronized per design. Never rely on client code as sole proof of a processing basis.

### 8.2. Server-Side Collector

The collector must:

1. Authenticate apps/tokens and tenants.
2. Validate event names and schema versions against allowlists.
3. Verify purpose and authoritative preference state.
4. Strip disallowed fields, secrets, free text, and excess identifiers.
5. Limit payload sizes, rates, and event types.
6. Stamp server receipt time; distinguish event time from ingestion time.
7. Log errors using technical codes without logging full payloads.
8. Route events into approved retention zones and pipelines.

~~~ts
type CollectorDecision =
  | { accepted: true; normalized: SafeEvent }
  | { accepted: false; reason: "unknown_event" | "invalid_schema" | "purpose_not_allowed" };

function validateEvent(
  eventName: string,
  properties: Record<string, unknown>,
  allowedEvents: ReadonlySet<string>,
  allowedKeys: ReadonlySet<string>
): CollectorDecision {
  if (!allowedEvents.has(eventName)) {
    return { accepted: false, reason: "unknown_event" };
  }

  const keys = Object.keys(properties);
  if (keys.some((key) => !allowedKeys.has(key))) {
    return { accepted: false, reason: "invalid_schema" };
  }

  // A production collector must also validate types, value domains,
  // client identity, tenant authorization, preferences, and quotas.
  return {
    accepted: true,
    normalized: {
      eventName: eventName as EventName,
      purpose: "product_analytics",
      occurredAt: new Date().toISOString(),
      properties: properties as Record<string, string | number | boolean>
    }
  };
}
~~~

This example illustrates allowlisting only. In real implementations, never cast untrusted data to bypass runtime validation. Use schema validators, length limits, enum checks, client permissions, and anti-spoofing controls.

## 9. Inferred Data and Re-Identification Risks

Even after removing names/emails, analytics can generate inferred attributes such as:

- A learner is interested in a health or financial topic.
- Someone uses the app during highly distinctive hours.
- A user is likely located at a specific school or facility.
- A small group exhibits outlier behavior.
- A rare event sequence links to public posts or external datasets.

**Inferred data can still be personal data** if it relates to a directly or indirectly identifiable individual under applicable law.

### 9.1. Check Combinatorial Risks

Fields harmless individually can create risk in combination. For example: device type + minute of access + rare lesson + small region can point to one person. Evaluate:

- Rarity of attribute combinations.
- Smallest cell size in reports.
- Cross-referencing potential with external sources.
- Ability to chain events over time.
- Number of consecutive queries dashboard viewers can execute.

### 9.2. Risk Reduction Techniques

- Aggregate across wider time/region buckets.
- Suppress or merge small groups.
- Limit combinable breakdown dimensions.
- Control ad hoc queries, exports, and query histories.
- Apply differential privacy to statistics when appropriate.
- Test for differencing attacks across closely overlapping reports.
- Shorten raw event retention.

A minimum group threshold like \(k=10\) can serve as an **illustrative internal screening rule**, not a guarantee against re-identification or a universal legal standard.

## 10. Aggregation, Cohorts, and Differential Privacy

### 10.1. Aggregate Before Sharing

Instead of distributing person-level events to many groups, pipelines can aggregate by day, content type, and product version. Published metrics must avoid tiny groups or high dimensionality that expose individuals.

### 10.2. K-Anonymity and Limitations

K-anonymity verifies whether each combination of quasi-identifier attributes appears at least \(k\) times in a dataset. Yet it does not stop all risks:

- Groups may be homogeneous on sensitive attributes.
- External datasets can enable linkage.
- Data updates or queries can leak information.
- A \(k\) value alone does not establish anonymization.

### 10.3. Differential Privacy for Analytics Statistics

Differential privacy can bound how much one individual influences statistical outputs under a defined mechanism, adjacency definition, and privacy budget. Choose the unit of protection:

- **Event-level:** changing one event.
- **User-level:** changing one person's entire contribution within a window.
- **Household/group-level:** when a unit represents multiple individuals and the goal is protecting that group.

For behavioral analytics, **user-level DP** may fit better than event-level if one person generates many events and the goal is protecting their participation. Enforce per-user contribution bounds, budget accounting, and utility checks.

Never slap a "DP" label on data just for adding random noise. Document the mechanism, budget analysis, composition accounting, and assumptions.

## 11. Retention, Deletion, and Analytics Data Lifecycle

Each data tier should have a purpose, owner, retention period, and deletion workflow.

| Data Tier | Illustrative Reference Period | Rationale and Conditions |
|---|---|---|
| Raw events | 7–30 days | Strictly for necessary debugging/reconciliation; duration must be assessed in practice |
| Pseudonymous session data | 30–90 days | Short-term cohort analysis; requires linkage controls |
| Aggregate product metrics | Per reporting need | Not all aggregates are anonymous; evaluate small cells |
| Security logs | Per separate security policy | Never merge security purposes with product analytics |
| Exports/temporary tables | Short task-based TTL | Delete upon completion, manage copies |
| Vendor-side events | Per contract and purpose | Establish query/deletion and vendor verification mechanisms |

These intervals are design examples, not universal recommendations. Actual periods must be set according to purpose, risk, statutory obligations, and evidentiary needs.

### 11.1. Deletion Workflow

Upon a valid request or data expiration:

1. Identify the subject, account/session references, and purpose scope.
2. Build a destination manifest: raw store, warehouse, indexes, caches, exports, vendors, and backups.
3. Delete or restrict processing per basis and scope.
4. Block new events/stale queues from unintentionally recreating data.
5. Verify replicas and vendors; distinguish request receipt from verified completion.
6. Handle backups per policy, preventing resurrection upon restore.
7. Record results, valid retention exceptions, evidence, and appropriate responses.

### 11.2. Withdrawing Choice Does Not Equal Full Erasure

Turning off optional analytics must stop future activities within that choice's scope when required by the applicable mechanism. Previously collected data may need handling under erasure rights, retention rules, or other bases; do not promise full deletion merely because a toggle changed state.

## 12. Access Control and Segregation of Duties

Analytics can become a broad, attractive data repository. Enforce permissions by **role, purpose, granularity, and duration**.

| Role | Need-Based Access | Not Granted by Default |
|---|---|---|
| Product manager | Aggregate dashboards by sufficiently large features/cohorts | Raw events and account mappings |
| Data analyst | Pseudonymous/aggregate datasets in controlled workspaces | Mapping tables, source business profiles |
| Data engineer | Pipelines and schemas; data needed for operations | Indefinite queries across all sensitive fields |
| Support | Support tools scoped to assigned cases | Full-user analytics warehouse |
| Security | Investigative logs per purpose | Arbitrary use of logs for marketing |
| Vendor | Contracted data and purposes | Out-of-scope data or uncontrolled onward sharing |

### 12.1. Required Controls

- Per-tenant and per-dataset permissions.
- Restrictions on exports, downloads, and ad hoc queries.
- MFA and time-bound privileged access.
- Periodic access reviews, revocation upon role change/contract end.
- Auditing access to raw data and mapping tables.
- Separate dev/test/prod environments; use synthetic data in test.
- Restrict and fully log emergency access.
- No shared accounts or API keys.

### 12.2. Preventing Dashboard Inference

Dashboard users can deduce information through closely similar queries without ever seeing raw data. Limit dimensions/filters, minimum group sizes, exports, query rates, and query histories; for sensitive reports, evaluate differential privacy or query-auditing controls.

## 13. Analytics Vendors and Data Sharing

Before integrating a vendor, determine:

- What data is sent and for what purpose?
- Does the vendor process on instructions or have independent purposes?
- Is data used to improve proprietary models/services or combined with other customers' data?
- What are storage locations, subprocessors, and cross-border data transfers?
- Can auto-capture, IP collection, cross-device IDs, and ad features be disabled?
- What are retention, deletion, backup policies, and deletion proofs?
- Can the organization export or delete data upon request?
- Who gets alerted when the vendor changes SDKs, schemas, or policies?

### 13.1. Verify Contracts and Engineering Together

A contract containing purpose-limitation clauses does not prove an SDK isn't sending extra fields. A minimal SDK configuration also does not replace contracts, processing bases, or transfer safeguards. Inspect **contracts, data flows, configurations, and network requests**.

### 13.2. Caution with Multi-Product Vendors

A single vendor may offer analytics, advertising, crash reporting, session replay, and a data warehouse. Never use one vendor assessment to approve all of its products and features. Data scope, roles, and conditions must be reviewed specifically.

## 14. Risk Assessment and DPIA/PIA

An analytics system can create high risk depending on data types, scale, tracking capability, populations, and inference goals. Having analytics does not mandate a DPIA everywhere, nor are all analytics activities low risk.

### 14.1. Risk Scenarios

| Scenario | Potential Impact | Safeguards to Consider |
|---|---|---|
| Stable ID links multiple apps | Long-term behavioral profiling | Short-lived session IDs, purpose separation, linkage limits |
| Raw search queries contain sensitive info | Exposure of private topics or conditions | Client classification, no raw query storage, schema allowlists |
| Tiny dashboard groups | Re-identification of specific individuals | Suppression, aggregation, query controls |
| SDK fires before valid choice | Processing outside defined conditions | Privacy gate, request-ordering tests |
| Vendor combines data | Purpose/identifier creep | Contracts, configs, audits, ID restrictions |
| Warehouse retains indefinitely | Amplified breach impact | Retention schedules, deletion, owners |
| Analytics logs hold tokens/IPs | Account abuse or tracking | Redaction, retention, log segregation |
| Attribute inference models | Deducing sensitive data | Purpose limitation, query controls, inference assessment |

### 14.2. DPIA/PIA Questions

- Is person-level behavioral tracking required, or does aggregation suffice?
- Does it involve children's, health, financial, or harm-prone data?
- Is there large-scale monitoring or multi-source linkage?
- Is there automated decision-making or profiling significantly affecting individuals?
- Do users have reasonable expectations of this analysis?
- Can the purpose be achieved with less data?
- Do choice, access/deletion rights, and objection mechanisms work in practice?
- What are residual risks and consultation/approval conditions under applicable law?

## 15. Analytics and Privacy Quality Metrics

Do not optimize one side alone. Measure utility, completeness, quality, and data protection effectiveness simultaneously.

| Category | Metric | Meaning |
|---|---|---|
| **Product utility** | Event coverage, completion funnel, metric stability | Does analytics answer product questions? |
| **Data quality** | Invalid schema rate, duplicate rate, late event rate | Is data consistent and reliable? |
| **Minimization** | Fields per event, rejected field rate, raw event volume | Are we collecting more than needed? |
| **Consent/choice** | Correctly blocked events, propagation latency, mismatch rate | Are choices enforced across every point? |
| **Retention/deletion** | Raw data age, overdue deletions, verified deletion rate | Is data deleted per policy? |
| **Access** | Privileged access, export count, stale account count | Who accesses data and is it excessive? |
| **Vendor** | Data fields shared, outstanding deletion requests, config drift | Are partners receiving and keeping exact scope? |
| **Re-identification risk** | Small-cell suppression, query anomalies | Can individuals be deduced from reports? |

### 15.1. Do Not Turn Privacy Metrics into User Tracking

Measuring consent may require counting blocked events or sync latency. Storing individual behavioral details or personal content is unnecessary. Metrics are designed to observe the **system**, not open a new tracking purpose.

### 15.2. Measure Effectiveness, Not Just Configuration

"Masking enabled" is not enough; test payloads to verify. "Retention configured" is not enough; sample raw events to verify expiration. "Consent API exists" is not enough; test withdrawal and inspect queues and vendors.

## 16. Phased Deployment Plan

| Phase | Work | Gate to Advance |
|---|---|---|
| **1. Discovery** | Product questions, purposes, data inventory, vendors | Every event has an owner and rationale |
| **2. Design** | Schemas, IDs, precision, notice/choice, retention, access | Privacy/security review and DPIA if needed |
| **3. Build** | Privacy gate, collector, schema validation, aggregation | Unit/integration tests pass |
| **4. Pre-release** | Network inspection, appropriate MIA/re-id review, access tests, deletion tests | Critical issues resolved |
| **5. Rollout** | Feature flags, pilot groups, monitoring, and kill switch | Metrics stable and no condition violations |
| **6. Operations** | Access reviews, retention, vendor reviews, audits, and improvements | Owners, schedules, and evidence in place |

### 16.1. Release Gate

Do not enable production analytics simply because dashboards look right. Before release, verify:

- All events have approved purposes and schemas.
- No fields outside the allowlist are sent.
- Choice states function properly.
- No out-of-scope sensitive capture exists.
- Access and export rights match roles.
- Vendors and data transfers are approved.
- Retention/deletion mechanisms are enforceable and tested.
- Residual risks have authorized sign-off.

### 16.2. Rollout and Kill Switch

Roll out incrementally using feature flags, event caps, and a kill switch to halt collectors/SDKs if improper data transmission is detected. Test the kill switch beforehand; never assume disabling a UI switch stops all server-bound traffic.

## 17. Scenario Test Matrix

| Test ID | Scenario | Expected Result |
|---|---|---|
| ANA-01 | New user with no choice yet | Optional events not sent before conditions are met |
| ANA-02 | Deny analytics | SDK/collector/backend do not process events for denied purpose |
| ANA-03 | Withdraw after enabling | New events blocked; queues and vendors honor active state |
| ANA-04 | Event contains out-of-schema field | Collector rejects or strips per policy; raw payload not logged |
| ANA-05 | URL contains token/email in query | Full URL not passed into analytics |
| ANA-06 | Search query contains health info | Raw query not stored; handled per categorization and purpose |
| ANA-07 | Session replay on sensitive form | Verified masking/capture blocking |
| ANA-08 | Dashboard cell has only one user | Suppressed or appropriate controls applied |
| ANA-09 | Consecutive queries to infer data | Throttled and differencing detected |
| ANA-10 | User switches tenants | Events and access rights do not cross between tenants |
| ANA-11 | Vendor updates SDK/schema | Change detected; new fields not auto-permitted |
| ANA-12 | Raw events reach expiration | Deletion job verified across sources, replicas, and secondary stores |
| ANA-13 | Backup restore | Deletion tombstones/decisions reapplied before serving |
| ANA-14 | Event resent due to retry | Idempotent, no unintended metric inflation |
| ANA-15 | App offline then syncs | Latest preference checked before sending queued events |
| ANA-16 | Aggregate data has small groups | Reports do not expose individuals |
| ANA-17 | Analyst exports raw data | Denied without appropriate approval |
| ANA-18 | Vendor contract ends | Credentials/permissions revoked and verified |
| ANA-19 | Add marketing purpose | Does not inherit analytics choice |
| ANA-20 | Purpose or data type changes | Privacy/notice/DPIA review reopened as needed |

## 18. Decision Scenario: Product Team Requests Additional Fields

Once analytics is live, the PM asks to add:

- Full date of birth to "analyze by age."
- GPS location to "understand study context."
- Verbatim search keywords to "know demand."
- Stable account IDs to measure multi-month journeys.
- Per-second video viewing events to "improve content."

### 18.1. Structured Response Method

Do not answer yes/no on gut feeling. For each field:

1. Identify the concrete product question.
2. Identify the needed metric and corresponding decision.
3. Try lower-data alternatives (age bands, broad regions, categories, completion events).
4. Assess whether the data is sensitive, identifiable, or enables inference.
5. Check purpose/processing basis, transparency, and choices.
6. Define retention, recipients, access, and deletion.
7. Assess DPIA/PIA and approvals.
8. Add to schema only after owner, tests, and evidence are ready.

### 18.2. Example Decisions

| Requested Field | Lower-Data Option | Sample Decision |
|---|---|---|
| Full date of birth | Sufficiently broad age band, if truly needed | Do not ingest DOB into analytics by default |
| GPS | Broad region or omit | Exclude unless necessity is proven |
| Raw search text | Topic categories/counters | Do not store raw queries |
| Long-term stable ID | Short-lived session ID or aggregate | Use long-term ID only with justification and assessment |
| Per-second video events | Start/completion events and duration buckets | Measure at useful event level, not continuous capture |

These are illustrative decisions. Organizations must evaluate context, obligations, and specific purposes before concluding.

## 19. Practical Exercises

### Exercise A — Selecting Necessary Events

The PM needs to know where users abandon videos. The team proposes logging every click, exact timestamps, IP, account ID, and form content.

**Task:** Design minimal events, identifiers, retention periods, and verification tests.

**Hint:** Use start, completion, and optionally standardized content checkpoints; avoid capturing form text; round timestamps, use short-lived session references; test schemas, requests, retention, and dashboards.

### Exercise B — Denied Yet Events Still Arrive

The user denies analytics, yet the SDK already fired the initial event and the backend still receives queued events.

**Task:** Point out layers to check and how to determine valid processing start times.

**Hint:** Network traffic prior to SDK init; authoritative preference state; collector; retries/queues; server-side forwarding and vendors. Do not fix only the UI toggle.

### Exercise C — Dashboard Exposes One Individual

A filter shows that exactly one student accessed a special lesson during a specific time slot.

**Task:** Why can aggregate data still disclose an individual? List safeguards.

**Hint:** Small groups, auxiliary data, and repeated queries. Apply suppression, dimension/time coarsening, query/export limits, or appropriate DP.

### Exercise D — Vendor Auto-Adds Fields

A new SDK version begins collecting extra device identifiers and screen contents.

**Task:** What must be done before rollout?

**Hint:** Block unknown schemas, check release notes/configs/network, review purposes and contracts, test masking, update inventory/DPIA, and enable only upon approval.

### Exercise E — Data Deleted Yet Backups Remain

Raw events and the warehouse were deleted, while backup snapshots still contain data until the next purge cycle.

**Task:** How should status be reported and what controls are needed?

**Hint:** Separate active-systems deletion from backup purge; restrict backup access, define retention, reapply deletion decisions upon restore, and do not claim all copies are erased.

## 20. Pre-Analytics Deployment Checklist

- [ ] Purposes and product decisions specifically described with owners.
- [ ] Every event and property has a data owner, purpose, and schema.
- [ ] Unnecessary auto-capture and free-text content eliminated.
- [ ] No-ID, short-lived session ID, and aggregation evaluated before stable IDs.
- [ ] Timestamps, IPs, URLs, devices, and inferred data minimized to needed levels.
- [ ] Appropriate notices exist; processing bases and consent/choice defined per purpose.
- [ ] Preferences enforced across client, collector, queue, backend, and vendors.
- [ ] Network errors, offline behavior, retries, and changes/withdrawals tested.
- [ ] Dashboards enforce small-cell controls, query differencing limits, export restrictions, and RBAC.
- [ ] Vendor contracts, roles, subprocessors, and cross-border flows evaluated.
- [ ] Retention schedules cover raw, aggregate, logs, exports, backups, and vendors.
- [ ] Deletion workflows prevent data resurrection via queues, syncs, and restores.
- [ ] Appropriate DPIA/PIA or risk assessments completed when required.
- [ ] Re-identification and threat-model-appropriate membership/inference tests exist when data and models create risk.
- [ ] Kill switches, schema drift monitoring, and incident procedures ready.
- [ ] Evidence contains no unnecessary PII, tokens, or sensitive payloads.
- [ ] Changes to purposes, fields, vendors, and SDK versions trigger re-review.
- [ ] Utility, quality, minimization, retention, access, and privacy metrics defined.
- [ ] Residual risks, exceptions, and approvers documented.

## 21. Takeaways

A good analytics system starts from **product questions**, selects minimal events, and bounds processing scope. It does not collect everything simply because an SDK can. Stable identifiers, free text, precise locations, inferred data, small-group dashboards, and vendor copies all elevate privacy risk.

Design privacy gates, schema allowlists, validating collectors, purpose-scoped access, appropriate aggregation, and verifiable retention and deletion. Post-deployment, measure both analytics value and control effectiveness. Whenever adding new fields, purposes, vendors, or inference models, reopen assessments before expanding processing. That is how Privacy by Design operates across the analytics data lifecycle.

### Guiding References

- **GDPR — Regulation (EU) 2016/679:** Article 5 (principles), Article 6 (lawfulness), Articles 12–14 (transparency), Article 17 (erasure), Article 25 (data protection by design), Article 28 (processors), Article 35 (DPIA). https://eur-lex.europa.eu/eli/reg/2016/679/oj
- **NIST Privacy Framework:** lifecycle privacy risk governance methodology. https://www.nist.gov/privacy-framework
- **NIST Privacy Risk Assessment Methodology:** reference for describing processing events and individual impacts in risk assessments. https://www.nist.gov/privacy-framework
- **W3C — Data Privacy Vocabulary (DPV):** vocabulary describing privacy purposes, data, and processing. https://w3c.github.io/dpv/
- **IETF — Privacy Considerations for Internet Protocols (RFC 6973):** privacy principles and considerations in protocol design. https://www.rfc-editor.org/rfc/rfc6973
- **Dwork & Roth — The Algorithmic Foundations of Differential Privacy:** technical foundations and protection bounds of DP. https://doi.org/10.1561/0400000042
- **OWASP — Logging Cheat Sheet:** guidance on avoiding unnecessary logging of sensitive data and secrets. https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html

Examples, periods, and thresholds in this lesson are design illustrations, not universal legal obligations. Processing bases, notices, consent, retention periods, children's rights, data transfers, and DPIAs must be determined according to applicable laws and deployment context.
