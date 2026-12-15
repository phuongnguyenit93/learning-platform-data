# Safety impact: Impact on human safety when processing data

> **Chapter:** Security Impact  
> **Topic:** Assessing the degree to which collecting, using, disclosing, modifying, or being unable to use data can affect **human safety**, then translating assessment results into enforceable data classification and minimization policies.

## Learning objectives

After this lesson, learners will be able to:

1. Explain **safety impact** in the context of data protection and distinguish it from confidentiality, integrity, availability, privacy, and purely business losses.
2. Trace the chain **data → deviation event → exploitability/consequence → harm to people**, even when an individual field appears non-sensitive in isolation.
3. Evaluate impact by severity, scope of affected people, recoverability, timing, and vulnerable context; avoid relying on record count as the sole measure.
4. Link assessment outcomes to **classification labels**, usage purposes, granularity limits, recipients, masking, conditional access, and data lifecycle.
5. Design controls for addresses, locations, schedules, health information, children's data, and situations where data leakage or corruption can cause real-world danger.
6. Balance **minimization** with the need to retain sufficient information to operate services safely, handle emergencies, and meet applicable obligations.
7. Build risk matrices, test scenarios, and evidence to detect safety impacts across APIs, events, logs, caches, backups, and test environments.

## 1. What is safety impact?

**Safety impact** is the potential impact on **human safety, health, and ability to avoid harm** when data or data processing mechanisms are disclosed, modified, unavailable, misused, or unexpectedly combined.

Examples:

- Publicly exposing home addresses and travel schedules can increase the risk of stalking or unwanted physical contact.
- Information about protected individuals, children, or people in shelters shared with the wrong recipient can cause severe consequences even if the record count is tiny.
- Corrupted allergy info, medical alerts, or safety-critical system operational states can lead responsible parties to make dangerous decisions.
- Inability to access minimum necessary data during urgent work can also create danger; not every protective decision means **deleting data as early as possible**.

Safety impact must be assessed through **an explainable harm scenario**, not merely a “sensitive” tag. Labels and field counts are important signals, yet actual consequences depend on whom the data describes, who views it, at what exact time, and what actions it drives.

### 1.1. How safety differs from security

| Aspect | Core question | Example |
| --- | --- | --- |
| **Security impact** | What happens when confidentiality, integrity, or availability of information/systems is compromised? | Account takeover, tampered records, service outage |
| **Privacy impact** | Does processing cause loss of personal information control or violate expectations/privacy? | Personal data tracked and profiled outside intended purpose |
| **Safety impact** | Could the event lead to harm to human safety, health, or physical danger? | Exposing a protected person's location increases risk of physical approach; safety alert tampered |
| **Business impact** | To what extent does the organization suffer operational, financial, or reputational loss? | Lost revenue, remediation cost, operational disruption |

These dimensions **overlap but are not identical**. A single data leak can simultaneously impact security, privacy, safety, and reputation. Conversely, a serious business security incident does not necessarily cause direct harm to people; meanwhile, exposing the location of a single high-risk individual can create massive safety impact despite negligible financial loss.

### 1.2. Do not infer automatically from data type

City-level information is normally less granular than a street address, yet combined with shift schedules, travel routes, or identifiers, it can reveal an individual's whereabouts. A pseudonym can also be reverse-linked via mapping tables or public datasets. Therefore, **impact-based classification** must evaluate context, granularity, and combinability—not just scan for field names like `address`, `phone`, or `health_record`.

## 2. Pathway from data deviation to safety harm

A structured way to reason is describing the causal chain:

```mermaid
flowchart LR
    A[Data and context] --> B[Event: leak / tamper / unavailable / misuse]
    B --> C[Recipient or system takes action]
    C --> D[Exposure to hazard]
    D --> E[Harm to people]
    E --> F[Severity rating and controls]
```

Example with a child pickup management service:

1. **Data:** guardian full name, pickup point, pickup time, and list of authorized pickup persons.
2. **Event:** an API route returns records for all families to an unauthorized user.
3. **Harm mechanism:** an unauthorized party learns exact times and locations; the information can be exploited to make unwanted contact.
4. **Consequence:** heightened safety risk to children and guardians.
5. **Controls:** filter records by authorization, supply reduced granularity to roles without a need-to-know, prohibit bulk schedule exports, protect logs and copies.

You do not need to wait for a real incident to describe a risk scenario. Still, **exploitability** and **confidence level** at each link must be recorded; never assert certain harm when only a hypothesis exists.

## 3. Categories of safety harm to consider

Safety impact is not limited to confidentiality breaches:

| Harm category | Illustrative scenario | Points to evaluate |
| --- | --- | --- |
| **Risk of physical approach or tracking** | Exposure of addresses, schedules, live location | Data accuracy and freshness, linkability to individuals |
| **Risk to protected individuals** | Exposure of safe shelter location, confidential contact info | Vulnerability context and source protection capability |
| **Wrong decisions affecting health** | Corrupted allergy, medication, or safety alert data | Trustworthiness, integrity, write permissions, and verification |
| **Disruption of critical safety functions** | Needed data unavailable during emergency coordination | Availability, fallback procedures, and mandatory minimum data |
| **Impersonation or privilege abuse** | Exposure of identity and account-recovery details | Usability for takeover, impact on the individual |
| **Severe psychological or social harm** | Exposing private records that could make a person targeted | Sensitivity level, recipients, and context |
| **Discrimination leading to safety consequences** | Sensitive data fed into inappropriate decision-making | Relevance, purpose controls, explainability, and human oversight |
| **Consequences from stale data** | Outdated instructions or alert states treated as current | Validity window, sync, versioning, and reliability indicators |

These scenarios are **examples for learning analysis methods**, not assertions that all data of a given type poses the same risk. Assessments must be calibrated to the real system, mission, and potentially affected people.

## 4. Impact analysis across confidentiality, integrity, and availability

In a safety model, all three information properties can lead to human consequences.

### 4.1. Confidentiality: information exposed

A `current_location` field may be needed briefly for assistance dispatch. If forwarded unnecessarily to analytics or shown on broad dashboards, location and timing can leak. The solution is restricting recipients, granularity, and lifetime—not blindly deleting the field from the live service handling active requests.

### 4.2. Integrity: information altered or forged

In safety-relevant workflows, modifying the authorized pickup list, safe meeting point, allergy alert, or authorization state can cause harm even if no data is leaked.

Relevant controls can include:

- authenticating and authorizing **who may modify**, not just who may view;
- input validation and two-step approval workflows for sensitive edits where appropriate;
- auditable change history avoiding excessive raw data logging;
- version control and concurrent-update conflict detection;
- alerting on anomalous changes to critical attributes.

### 4.3. Availability: data missing when needed

A system cutting retention, TTL, or access scope too aggressively can accidentally strip data needed by an active safety function. Define the **sufficient minimum** for both fields and **timely accessibility**.

For example, instead of keeping full location history forever, a dispatch system might need **current location with an age limit**, update status, and offline fallback mechanisms. Concrete requirements are validated by business owners and relevant safety specialists.

## 5. Classifying safety impact in context

A qualitative scale helps communicate risk. Levels below are **internal guidance only**, not legal standards or universal formulas across domains.

| Impact level | Reference interpretation | Hypothetical example |
| --- | --- | --- |
| **Low** | Unlikely to create a safety risk in the defined context | Aggregated usage counts preventing inference of individuals |
| **Moderate** | Could cause concern or create indirect impact situations requiring remediation | Exposure of a contact detail without accompanying schedules or sensitive context |
| **High** | Credible scenario increasing risk of unwanted approach, threat, or bad decisions | Exposure of detailed address plus schedule for someone needing protection |
| **Very high / critical** | Likely to result in severe or direct harm to people if the event occurs | Tampering with critical safety data or publishing the location of someone in danger |

Assessing a specific case requires separating:

- **Severity:** How grave could the harm be?
- **Likelihood/exposure:** Under what conditions could data be exploited or deviate?
- **Population/context:** Are vulnerable individuals, sensitive timing, or critical safety dependencies involved?
- **Detectability:** Can we tell the event happened and limit ongoing continuation?
- **Reversibility:** Can information be recalled, secrets rotated, meeting points changed, or consequences undone?
- **Uncertainty:** Which hypotheses lack evidence and require further evaluation?

Do not multiply two qualitative tags into `risk = likelihood × severity` and pretend to have numerical precision. An agreed organizational risk matrix can help **prioritize reviews**, while keeping scenario descriptions and rationale behind each rating.

### 5.1. What should a risk scenario record contain?

```yaml
# Illustrative analysis metadata, not a mandatory policy standard.
scenario_id: SAFETY-DEMO-017
asset: school_pickup_schedule
affected_group: authorized_guardians_and_children
data_elements:
  - pickup_location
  - pickup_time
  - authorized_pickup_contacts
event: unauthorized_bulk_export
safety_concern: unwanted_disclosure_of_time_and_location
severity: high
likelihood: requires_assessment
classification_review: required
owner: safety_and_data_protection_owners
candidate_controls:
  - record_level_authorization
  - field_minimization
  - export_restrictions
  - restricted_operational_logging
review_state: pending_confirmation
```

Use synthetic values and asset identifiers rather than putting real children's names or addresses into risk registers. Risk registers themselves are controlled assets because they can describe weaknesses and sensitive data paths.

## 6. Relationship to classification level

An asset with high safety impact is typically a signal to consider a **strict protective classification level**. Yet the actual level depends on the organization's defined taxonomy.

For example, an internal model with `Public`, `Internal`, `Confidential`, `Restricted`:

| Data and context | Assumed safety impact | Classification evaluation direction |
| --- | --- | --- |
| Published map of public areas | Low for normal purposes | Potentially Public |
| Shift roster for an ordinary team | Context-dependent | Evaluate Internal/Confidential based on accompanying fields |
| Location and schedule list of protected individuals | High | Candidate for Restricted or equivalent tier |
| Allergy status field used in care decisions | High if corrupted or unavailable | Strict integrity/availability controls; label tier per organization |
| Identifier data combined with travel routes and exact times | May exceed individual fields | Evaluate derived dataset and linkability |
| Aggregated counts with sufficiently large groups | May be lower than source | Downgrade only after inference risk assessment |

**Do not treat the `Restricted` label as the entire safety policy.** For data driving safety decisions, ensuring **integrity and availability** is sometimes equally critical as confidentiality. Design distinct controls for each harm pathway.

### 6.1. Safety impact does not automatically establish processing basis

A service aiming to protect safety is not inherently allowed to collect everything. Purpose, lawful/valid processing conditions, permitted scope, and sufficient data selection must still be established. In emergencies, data usage may fall under specific conditions under applicable regulations, yet **a broad legal exemption must never be inferred** solely from a `safety_critical` tag.

## 7. Safety impact and data minimization principles

Minimization must answer two questions simultaneously:

1. **What is the minimum data required to perform the safety duty reliably?**
2. **Which details can we avoid collecting, copying, sharing, or keeping without weakening that duty?**

Example of a ride dispatch service:

| Activity | Data potentially needed | Data that should NOT travel by default |
| --- | --- | --- |
| Estimating arrival at pickup point | Pickup point or zone and trip info | Full personal profile, complete multi-trip history |
| Dispatching an active trip | Current location/status at needed precision and freshness | Long-term location history when unrelated to dispatch |
| Sharing status with authorized person | Status and ETA | Exact coordinates if “on the way” suffices |
| Incident support | Trip ref, necessary contacts/alerts within authorized scope | All account data or unrelated sensitive details |
| Quality statistics | Aggregated metrics by period and zone | Detailed per-person movement maps |
| Troubleshooting | Correlation ID, error type, service status | Raw location history or entire request body |

This is an analytical example, not a mandatory field list for every service. A special safety-assistance trip might require additional data, yet must have **clear activation conditions and recipients**. Conversely, omitting a genuinely needed safety alert merely to cut field count can cause severe harm.

### 7.1. Progressive disclosure and appropriate granularity

Depending on the workflow, consider:

- Requesting or displaying exact location only during the active dispatch step; reporting screens use zone codes.
- Forwarding relevant medical info only to authorized roles on a specific task, avoiding broadcasting full profiles in general notifications.
- Returning `verified=true/false` or completion status when the receiver does not need original documents.
- Bounding location freshness, sharing session duration, and history lookback.
- Reducing precision, masking, aggregating, or delaying data when doing so still satisfies purpose and safety.

There is no single location-blurring radius or TTL that is universally safe for everyone in every situation. Design must be evaluated against function, consequences, and real needs.

## 8. Key safety scenarios requiring threat modeling

Threat modeling looks beyond “attacker steals the database” to analyze **who can use data to affect whom**, including internal mistakes, misconfigured permissions, stale data, and unexpected business flows.

| Scenario | Actor/event | Potential harm | Priority controls |
| --- | --- | --- | --- |
| Cross-account access | API missing row-level authorization | Exposure of someone else's schedule or address | Resource/tenant-scoped authorization checks |
| Bulk export | Staff or job with overly broad privileges | Large-scale leak of locations/protected people | Export limits, purpose approvals, anomaly detection |
| Wrong recipient | Event/email sent to wrong address or consumer | Personal info reaches unauthorized person | Destination verification, permission bindings, per-consumer DTOs |
| Tampered data | Altering authorized pickup person or alert state | Wrong decisions or missed safety checks | Write authorization, verification, change history, and alerts |
| Stale data | Old location or instruction shown as current | Misdispatch or delayed response | Timestamps, TTLs, freshness states, fallbacks |
| Debug logs | Middleware logging request/response bodies | Location/identity leaked via log store | Log allowlists and source filtering |
| Test environments | Production snapshots copied over | Sensitive data in weaker environments | Synthetic data, prohibit unassessed copies |
| Loss of availability | Service or datastore unresponsive | Safety info inaccessible when needed | Fallback plans, recovery testing, and monitoring |

Where people may suffer significant harm, reviews should involve business owners and relevant safety specialists; engineering alone cannot identify every human consequence.

## 9. Analysis across each data boundary

```mermaid
flowchart TD
    U[User or device] --> I[Ingress: authN, purpose, validation]
    I --> S[Authorized processing service]
    S --> DB[(Classified datastore)]
    S --> R[Role-minimized output]
    R --> P[Authorized recipient]
    S --> E[Events and workers]
    S --> L[Redacted logs / tracing / metrics]
    DB --> B[Backups and recovery workflow]
    DB --> T[Test environment: synthetic data]
```

At every arrow, ask:

- Which data crosses it, at what **granularity** and **lifetime**?
- Does the recipient have a valid **purpose** and **permission** for the exact record?
- If data is wrong, missing, expired, or viewed without authorization, is there a safety harm scenario?
- Are copies created in logs, caches, message brokers, export files, temp tables, indexes, backups, or test systems?
- If a critical step fails, does the system have a **safe fallback behavior**?

A technical boundary “inside the internal network” is not automatically a trust boundary for high safety-impact data.

## 10. Collecting and processing safety-related data

### 10.1. Purpose-scoped input contracts

For example, a temporary location-sharing request for an active trip might look like:

```json
{
  "tripRef": "TRIP-DEMO-024",
  "location": {
    "regionCode": "REGION-DEMO-A",
    "observedAt": "2026-01-01T09:00:00Z"
  },
  "sharingMode": "ACTIVE_TRIP_ONLY"
}
```

This is a dummy payload for illustration; **do not assume a region code suffices** for every safety task. A service requiring high-precision dispatch may need coordinates when the real task justifies it. Never also collect travel history, relationship profiles, or home addresses merely because an API is permitted to receive a temporary location.

At ingress:

1. Authenticate the sender and the permitted sharing target.
2. Verify purpose and active task status from trusted sources; do not trust all client-asserted values.
3. Enforce field scope and granularity limits per use case.
4. Limit record counts, duration, and bulk submission capability.
5. Never echo addresses, locations, health records, or tokens in error messages.
6. Design behavior for missing/stale/invalid data so users are not led into dangerous decisions.

### 10.2. Do not abuse a “safety” flag to bypass permissions

A client sending `reason=safety` does not by itself prove an emergency or permission to view another person's location. Decisions must rely on task assignment, permissions, context, and trusted sources.

Special safety-support privileges must be **pre-defined and pre-tested**. Never allow a free-text reason field to bypass authorization checks across the system.

## 11. Access privileges and conditional disclosure

Apply **need-to-know** and least privilege, while factoring in timely access requirements in safety-related functions.

| Role/usage path | Needed info may differ | Controls |
| --- | --- | --- |
| Self-service user viewing own data | Status and details of own resource | Authentication and record-level authorization |
| Authorized actor on an active task | Details needed for the task, time-bounded | Task scope, time limits, and audit |
| Standard support agent | Case ID and processing status | Masking or projections, no raw data unless needed |
| Specialist team in safety workflow | Elevated data per approved workflow | Privilege review, conditions, monitoring, and privilege expiry |
| Analytics team | Aggregated/reduced-granularity data | Small-group and inference checks |
| External partner | Only fields serving defined obligations/tasks | Data contract, transit protection, recipient reconciliation |

**Emergency (break-glass) access**, if needed, must be task-bound with authorized principals, justification, scope, expiration, audit, alerting, and post-event review. It is not a shared account or a shortcut for all staff.

An overly restrictive design can hinder safety operations, whereas unlocking all permissions under an emergency label creates new harm. Balance requires explicit criteria and empirical evidence.

## 12. Ensuring data integrity and freshness

In safety-related functions, **wrong data** is sometimes more dangerous than missing data. Define authoritative sources and verification states.

Minimum metadata can be stored or transmitted:

```json
{
  "eventType": "SafetyStatusUpdated",
  "caseRef": "CASE-DEMO-017",
  "status": "REVIEW_REQUIRED",
  "observedAt": "2026-01-01T09:00:00Z",
  "sourceType": "AUTHORIZED_OPERATOR"
}
```

This is not absolute proof of data truth. Production systems must authenticate senders, validate state transitions, track versions or sequences, handle duplicate/out-of-order arrivals, enforce validity windows, and surface when data goes stale.

### 12.1. Uncertain states

Avoid displaying stale data as currently confirmed information. In safety workflows, states like `UNKNOWN`, `STALE`, `UNVERIFIED`, and `CONFIRMED` may be needed instead of just `true/false`. When evidence is lacking, design task-appropriate fallback behavior rather than silently guessing state.

### 12.2. Limiting derived data that drives wrong decisions

If a system uses model predictions or automated rules to assist safety, document purpose, reliability, applicability limits, and when a responsible human must review. Never treat a predicted score as ground truth or allow an inferred sensitive attribute to drive decisions beyond approved purpose.

## 13. Logs, traces, metrics, and operational copies

Logs aid incident investigation, yet recording granular details can expose addresses, locations, or protected individuals.

Example of a minimized log when location access is denied:

```json
{
  "event": "location.read.denied",
  "resourceRef": "CASE-DEMO-017",
  "actorRole": "standard_support",
  "reasonCode": "NOT_ASSIGNED",
  "correlationId": "CORR-DEMO-033"
}
```

When auditing real logging, inspect HTTP proxies, SDKs, middleware, tracing baggage, exception handlers, APM tools, alert notifications, and third-party logs.

| Secondary store | Potentially leaked data | Appropriate controls |
| --- | --- | --- |
| HTTP access logs | URLs, query strings, occasionally headers with IDs/locations | Avoid sensitive data in URLs; filter before writing |
| Request/response debug | Location payloads, child/health data | Disable body capture by default; use allowlists |
| Distributed tracing | `userId`, location, or routes in span attributes | Never use PII as tags; keep only needed metadata |
| Metrics | Emails or personal IDs as label dimensions | Use status/action buckets instead of granular identifiers |
| Caches/sessions | Full objects and long-lived copies | Cache only sufficient projections with proper TTL and scope |
| Events/retries/DLQs | Payloads replicated on failure | Minimal schemas, TTLs, replay controls |
| Crash dumps | Memory snapshots holding decrypted values | Control generation, permissions, retention, and deletion |
| File exports/screenshots | Manually copied datasets | Restrict exports, handle securely, set expiry schedules |

**Masking in the log viewer UI is insufficient** if raw values already reached the collector. Better to **never emit logs containing unnecessary values**, using structured log schemas and filtering at origin.

Audits for privileged access may need enough detail to justify decisions, yet should still record action code, role, scope, and timestamp rather than copying full personal records into audit stores.

## 14. Partner data, backups, and test environments

### 14.1. External sharing

A partner performing a safety task may need exact data briefly. Define the **exact recipient, activation condition, granularity, channel, onward-sharing restrictions, and termination condition**. Merely being a “contracted partner” does not justify receiving all high safety-impact data.

Also inspect **responses** and data the partner may persist, not only outbound payloads.

### 14.2. Backups and recovery

Backups may be essential for availability and restoring safety-related functions. Yet backups also hold sensitive data requiring encryption, separate permissions and retention, and controlled restore verification.

Deleting a record in the primary store does not erase it immediately from immutable backups. Policies must clarify copy lifecycles and how **not to reactivate data whose usage rights ended or expired** upon restore.

### 14.3. Test data

To test status handling, location permissions, or pickup rules, prefer **synthetic/fake data** covering normal, error, and edge cases. Do not use real data of children, vulnerable people, or sensitive schedules for demos/tests when synthetic data suffices.

If an exceptional case requires production-derived data, enforce a formal purpose and approval workflow, reduce identifiability, restrict access, bound retention, scrub logs, and protect CI artifacts; never assume swapping names for fake names achieves anonymization.

## 15. Retention and erasure from a safety perspective

Minimization shrinks the **exposure window**: the more copies and longer data persists, the larger the surface for misuse. Yet for safety tasks, keeping data **too briefly** or deleting required fields prematurely can also cause harm.

Distinguish:

1. **Active phase:** data needed for the ongoing task, with matching time limits and permissions.
2. **Completion phase:** drop transient location/instant details no longer needed; keep records carrying distinct purposes or obligations.
3. **Investigation and disputes:** if a valid retention need exists, define the exact subset, permissions, and end milestone.
4. **Secondary copies:** caches, events, logs, exports, warehouses, backups, and tests have different schedules and deletion capabilities.
5. **System recovery:** procedures must prevent old data from returning to out-of-purpose use after restores.

Illustrative lifecycle metadata example:

```yaml
purpose_id: ACTIVE_TRIP_COORDINATION
active_window: while_trip_is_active
data_requirements:
  - trip_reference
  - current_location_when_necessary
  - status_and_freshness
on_end:
  - stop_active_location_sharing
  - invalidate_unneeded_cache_entries
  - process_secondary_copies_per_approved_policy
exceptions:
  reviewed_by: responsible_owner
  require_scope_and_expiration: true
```

No single TTL or day count fits every application. Retention durations must be derived from task needs, risks, regulations, and real conditions; **a `safety` tag does not license indefinite retention**.

## 16. Change review and drills

Safety impact can shift when a new feature or consumer appears, even if the source table stays unchanged:

- Adding real-time location sharing or history display.
- Expanding notification recipients, support teams, or partners.
- Introducing bulk exports or dashboards of sensitive data.
- Enabling APM, debug logging, or new event analytics.
- Changing TTL policies, reducing redundancy, or altering recovery methods.
- Joining columns/sources that enable inferring identity, schedules, or health states.
- Using real data to test or train predictive systems.
- Adding fields affecting authorization, pickup lists, or safety alerts.

Reviews should check: **purpose**, **sensitivity**, **harm scenarios**, **destinations**, **sufficiency/accuracy**, **lifecycle**, **planned controls**, and **post-deployment evidence**.

### 16.1. Limits of automated checks

Scanners/classifiers can flag `precise_location`, `medical_alert`, or `child_contact` and suggest safety impact reviews, yet keyword detection does not prove consequences. Owners must confirm context, linkability, and reliability.

If data from a sensitive column undergoes transformation, derived outputs must also be evaluated. **Hashing, tokenization, or masking does not automatically render data anonymous**, and absence from lineage does not mean the data was never copied.

## 17. Safety control matrix by stage

| Stage | Primary hazard | Controls and verification |
| --- | --- | --- |
| **Purpose design** | Over-collection under a safety pretext | Specific purpose statement, needed-fields matrix, owner approval |
| **Collection** | Capturing excess fields/precision | Schema allowlists, validation, conditional collection |
| **Labeling** | Context-blind or stale assessments | Taxonomy + safety risk scenario + review on flow changes |
| **Processing** | Service reads wrong person/record, uses stale data | Record-level authorization, timestamps, integrity checks |
| **Display** | Unauthorized people see addresses/schedules | Role-based projections, masking, precision limits |
| **Transmission/sharing** | Wrong consumer, partner, or field set | Contracts, field allowlists, authorization, egress checks |
| **Operations** | Leaks via logs, traces, DLQs, caches | No raw payload logging configs, TTLs, audit metadata |
| **Non-production** | Real data copies create exposure risk | Synthetic data, artifact scans, and purge schedules |
| **Storage/recovery** | Loss of needed data or over-retention | Purpose-based retention, backup/restore, access controls |
| **Termination** | Data keeps sharing after task ends | Invalidation, stop sharing, copy checks |
| **Incident** | Harm continues due to slow response | Detection, containment, owned response playbook |

Prioritize testing **error paths, expirations, permission changes, state transitions, and restores**, as many safety issues appear only outside the normal happy path.

## 18. Testing criteria and metrics

An illustrative test suite for a schedule-sharing system:

```text
Given:
  - a record containing high-granularity location and schedule
  - a user without authorization for that record
When:
  - the user calls the detail API or requests an export
Then:
  - the request is denied per policy
  - no location/schedule fields are returned in the response or error
  - logs/traces contain no sensitive values
  - no new event/export contains unauthorized data

Given:
  - an authorized user needing only status
When:
  - they request task status
Then:
  - response contains only status, timestamp, and sufficient reference ID
  - full location history is not returned by default

Given:
  - the task has ended
When:
  - the task-closure workflow runs
Then:
  - real-time sharing stops
  - secondary cache/event data is processed per approved schedule
  - data kept under separate obligations is protected within proper scope
```

Additional criteria should include:

| Case | Expected outcome |
| --- | --- |
| Stale location data past validity threshold | Not displayed as current location; explicit status shown |
| Authorized user has privileges revoked | Cannot view or export data once privileges end |
| Staff uses break-glass access | Only under valid conditions, scoped and audited |
| New event consumer registers | Must undergo purpose, field, and impact review before receiving data |
| Logging system enables debug mode | Does not capture high safety-impact personal data |
| Production copy into test | Blocked or routed through dedicated review and safeguards |
| Backup is restored | Re-evaluates expired/restricted data and permissions |
| Critical data modified | Change history preserved and anomalous behavior detected |
| Service supporting safety task is disrupted | Approved fallback mechanism exists per real operational need |

### 18.1. Useful metrics

- Percentage of high safety-impact data flows with an assigned owner and scenario review.
- Count of endpoints/consumers allowing out-of-scope access or exports exceeding field allowlists.
- Count of location/schedule fields found in logs, traces, DLQs, test files, and unapproved copies.
- Time to revoke access after task completion; count of expired active location-sharing sessions.
- Count of stale-data cases detected before driving wrong decisions.
- Fallback/restore drill results for availability-critical functions.
- Count of open high safety-impact findings and time to close after verification.

A metric saying “100% of data is labeled” is insufficient: **verify that labels are accurate and permissions and data flows are actually enforced**.

## 19. Response workflow when a safety-impacting incident is detected

When location data or sensitive safety info is exposed or tampered with, procedures must prioritize **reducing ongoing danger** while preserving appropriate investigability.

1. **Verify and classify:** Identify the data, estimated affected individuals, context, leak/tamper channel, and evidence reliability.
2. **Contain:** Block ongoing export paths, revoke related permissions or tokens, restrict copy access where possible.
3. **Assess safety of affected people:** Coordinate with responsible domain teams; if an active threat exists, prioritize human-protection workflows rather than solely system fixes.
4. **Fix the source:** Repair authorization, serializers, loggers, mappings, events, export configs, or integrity controls.
5. **Audit copies:** Inspect logs, caches, files, DLQs, APM, backups, and test environments; apply suitable remediation per location.
6. **Verify:** Reproduce using synthetic data to prove the flaw is fixed; never use real sensitive records to demonstrate the incident.
7. **Accountability:** Record decision trails and assess notification/response duties under applicable conditions; never assert generic notification deadlines before identifying the legal framework.

Avoid broadcasting incident details (especially locations or identities of at-risk individuals) in public channels or broad-access tickets; **incident reports themselves need data minimization**.

## 20. Guided case-study exercise

A student-pickup transport platform stores `learner_id`, `guardian_contact`, `pickup_point`, `pickup_time`, `authorized_pickup_person`, `live_vehicle_location`, and `health_alert` (when specifically needed). Developers build `GET /trips/{tripId}` returning all fields to any authenticated account. Support dashboards retain detailed schedules for 6 months “for easy lookup.” Logs record raw JSON responses; `TripStatusChanged` events carry the full trip object; staging restores production snapshots. Attempting to minimize data, an engineer proposes deleting critical alerts altogether and storing no state while a trip is running.

**Task:** Assess safety impact and redesign classification/minimization policies while ensuring safety duties still have sufficient information.

### 20.1. Scenario and classification analysis

| Design point | Risk | Remediation direction |
| --- | --- | --- |
| Any logged-in account views all trips | Exposes pickup points, schedules, authorized recipients | Authorization by relationship/authorized person and exact trip |
| Dashboard keeps detailed history long-term by default | Increases tracking and copy exposure | Justify retention window and granularity; prefer summary status |
| Raw JSON in logs | Replicates safety info to log collector | Log minimal event/error codes, filter at source |
| Event contains full trip | Unrelated consumers receive sensitive details | Status event with reference ID; auth-checked API lookup for extras |
| Staging uses production | Test environment multiplies child data stores | Synthetic data; handle real copies under dedicated approval only if mandatory |
| Unconditionally deleting safety alerts | Loses info needed during active task | Keep/display needed alerts only to tasked roles; set end milestone |
| Retaining no state during trip | Impairs dispatch and incident response | Keep minimal state/freshness fitting the task and fallback plan |

Assess safety impact for `pickup_point + pickup_time + learner_id` as a **combined set**, not isolated columns. `health_alert` may require strict protection, yet its presence in data must rest on genuine need, permissions, and applicable conditions.

### 20.2. Redesigning responses by purpose

For an authorized guardian checking a relevant trip, the response can be minimized:

```json
{
  "tripRef": "TRIP-DEMO-024",
  "status": "IN_PROGRESS",
  "updatedAt": "2026-01-01T09:00:00Z",
  "estimatedArrival": "2026-01-01T09:20:00Z"
}
```

A dedicated dispatch view might need pickup points or finer location while the trip is active, subject to authorization and expiration. Safety alert fields, if genuinely needed, must go only to the right person on the right task and never appear by default in every response. Sample JSON is illustrative and does not replace real business analysis.

### 20.3. Remediation plan

1. Inventory fields, sources, destinations, copies, viewers, and current policies.
2. Write distinct purpose statements for dispatch, guardian status checks, support, logging, and statistical reporting.
3. Assess confidentiality, integrity, and availability harms; assign classification levels per approved taxonomy.
4. Separate DTOs/APIs by task and enforce record-level authorization, not just login authentication.
5. Minimize events, logs, caches, and dashboards; block out-of-purpose copying.
6. Design retention across trip phases and valid exceptions; govern backups/staging and restore processes.
7. Add tests for cross-account access, state transitions, stale data, logs, DLQs, task end, and disconnects.
8. Verify with synthetic data; retain control evidence using minimal metadata.

### Self-check questions

1. Why can exposing one sensitive schedule be more dangerous than exposing many low-impact records?
2. How can safety impact arise from data being **modified** or **unavailable**?
3. When a service only needs an `approved` flag, why should the full original verification file not be forwarded?
4. When can overly aggressive retention reduction weaken a safety mission?
5. Does tokenization or partial masking of location always make data anonymous?
6. Why is simple role-based access control insufficient for location data spanning multiple families?
7. If an API disables raw response logging while APM still captures bodies, is a risk-reduction claim accurate?
8. What bounds and evidence must an emergency-access feature accessing sensitive safety data have?

## 21. Key takeaways

**Safety impact** focuses on **consequences to human beings**, not merely technical or financial losses when data leaks. A sound assessment describes the data, context, deviation event, harm pathway, severity, and uncertainty.

To translate assessment into design, **define purpose → select data sufficient for safe operations → classify impact → restrict recipients and lifetime → protect integrity/availability → control logs, events, copies, test data → verify and prepare incident response**. Responsible minimization means **eliminating unnecessary information without stripping information truly needed for safety functions**.
