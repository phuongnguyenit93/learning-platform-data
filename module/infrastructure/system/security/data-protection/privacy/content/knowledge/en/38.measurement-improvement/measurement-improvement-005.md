# Unauthorized Access Count

An application may implement strong authentication and data encryption yet still allow an employee to view records outside their job scope, a customer to access another user's order, or an API to return data even though the caller lacks permission. When monitoring privacy protection quality, asking only "how many requests returned HTTP 403?" is insufficient. A blocked request shows a control working, whereas **an unauthorized access that succeeded** can be far more severe—and sometimes carries HTTP 200.

The lesson **"Unauthorized Access Count"** belongs to the **Measurement and Improvement** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. Its goal is to turn **Privacy by Design**, purpose limitation, authorization, data minimization, transparency, retention/deletion, and privacy impact assessment requirements into measurements that are **semantically accurate, verifiable, and do not introduce new risk through logging**.

After completing this lesson, learners can:

- Distinguish **insufficient-privilege attempts**, **blocked requests**, **suspected misconfigured controls**, and **confirmed unauthorized accesses that actually occurred**.
- Design measurements across action, role, data object, and authorization check outcomes; never confuse HTTP 401/403 counts with data breach counts.
- Build a minimal *audit event* structure sufficient for investigation and aggregation.
- Compute counts, rates, trends, and affected-subject scope while handling retries, duplicate events, false positives, and observability gaps.
- Use authorized testing and synthetic data to detect **Broken Object Level Authorization (BOLA/IDOR)**, overly broad permissions, and data export paths.
- Turn measurement findings into authorization fixes, process improvements, incident handling, and periodic access reviews.

## 1. What Is "Unauthorized Access"?

**Unauthorized access** occurs when an actor or system component attempts or performs an action on data/resources **beyond the permissions granted for that specific action, object, time, or purpose**.

Actors include end users, employees, service accounts, workloads, API partners, or background jobs. Actions go beyond reads: searching, downloading, updating, deleting, sharing, exporting, minting access tokens, and forwarding data to another consumer.

Three examples:

1. User A alters an object ID in a URL to request User B's order. The server returns **403** without exposing data: this is a **blocked insufficient-privilege attempt**.
2. User A requests the same object and the server returns **200 with B's order**: if A is not permitted to view it, this is a **confirmed/successful unauthorized access** requiring investigation and remediation.
3. A support agent has permission to open customer profiles to handle tickets, but uses that access to look up an unrelated profile for personal reasons. If the system only checks the "support" role, access may technically succeed despite **violating assigned purpose/duty**.

Therefore, measurement design must examine:

| Factor | Verification Question |
| --- | --- |
| **Identity/actor** | Which user or service made the request? Is authentication trustworthy? |
| **Action** | Read, modify, delete, export, share, or background invocation? |
| **Object** | Which profile, record, file, tenant, list, or resource? |
| **Permission relationship** | Was the actor granted permission for that **exact object and action**? |
| **Context** | What are the role, task, org, tenant, delegation state, timestamp, and access conditions? |
| **Purpose** | Does processing serve a noticed/permitted purpose? |
| **Actual outcome** | Was the request blocked, data returned, data written, event emitted, or forwarded elsewhere? |

**Authentication differs from authorization.** Valid login proves identity per the authentication mechanism; it does not prove permission to read every record. Likewise, a valid service account should not access all data simply because it runs on the internal network.

## 2. Separate Event Types Before Counting

A dashboard stating "unauthorized access: 120" misleads readers if 119 attempts were blocked and one actually returned data.

| Recommended Label | Operational Definition | How to Count |
| --- | --- | --- |
| **Denied attempt** | Policy denied the operation due to insufficient permission; no access succeeded at that enforcement point | Count denied requests separately; do not treat as an occurred data breach |
| **Authentication failure** | Unauthenticated (missing/expired/invalid token, failed login) | Separate authentication metric; do not assume attempt to access another's record |
| **Allowed legitimate access** | Request permitted in alignment with evaluated permissions and purpose | Use as baseline volume; do not log record contents |
| **Suspected over-privileged access** | Signs of out-of-task activity or overly loose permission policy | Count suspects; verify with owner/responsible unit |
| **Confirmed unauthorized access** | Sufficient evidence that unpermitted access succeeded | Verified event metric; requires impact assessment and remediation |
| **Confirmed unauthorized disclosure** | Evidence confirms data was actually disclosed to an unauthorized party | Separate consequence tier; evaluate privacy incident workflow |
| **Policy/configuration gap** | System permits an access path outside intended scope, with or without exploitation | Control defect metric and remediation rate |
| **Not determined** | Missing logs, missing context, or unable to tell if data was returned | Never force to 0; record uncertainty and investigation tasks |

Labels may be adapted to organizational processes, but never merge **suspected**, **blocked attempts**, and **confirmed successful events** into a single total without explanation.

### HTTP Status Is Only a Signal, Not Ground Truth

- **401 Unauthorized** in HTTP convention typically indicates missing or invalid authentication credentials, not always object-level "privilege escalation."
- **403 Forbidden** usually shows the server denied an operation, though an API may return **404** to avoid revealing object existence.
- **200 OK** does not prove authorized access: a BOLA bug can return someone else's data with a 200.
- **5xx, timeouts, or retries** may still trigger downstream execution before the client sees an error.
- **Webhooks, message queues, batch exports** do not necessarily have per-object HTTP statuses.

Reliable measurement therefore requires data from **server-side authorization decisions** and **execution outcomes**, not just reverse-proxy access logs.

## 3. Measurement Model: Requests, Denials, Cases, and Affected Individuals

Before writing counting queries, define the **unit of measure**. Someone sending 500 automated requests does not mean 500 breaches occurred, while a single export can affect 10,000 records.

| Measurement Unit | Interpretation | Caution in Use |
| --- | --- | --- |
| **Request/operation** | One call to an endpoint or job | Retries, pagination, and batches inflate counts |
| **Authorization decision** | One ALLOW/DENY decision by the policy engine | One request can evaluate multiple decisions across fields/records |
| **Denied attempt** | Insufficient-privilege operation blocked at a boundary | Does not prove malicious intent |
| **Actual access event** | One instance of data read/returned/written/pushed to recipient | Measure at data emission point, not only API entry |
| **Case/incident** | Group of related events sharing root cause or actor per investigation | Needs grouping rules, verification status, and deduplication |
| **Affected object** | Record/file/data object accessed outside authority | Does not automatically equal number of people |
| **Affected data subject** | Individual whose data was affected | Requires unique identity reconciliation and data scope |

### Illustrative Example

Suppose in one day a system records:

- 300 profile requests with expired tokens.
- 40 requests denied by policy because callers lacked access to the profile.
- 2 requests returned successfully by the server, later confirmed by investigation as unpermitted reads.
- Of those 2 requests, one was an export containing 120 records belonging to 115 individuals.

When reporting, **you cannot conclude there were 342 leaks**. Accurate phrasing: 300 authentication errors, 40 permission-denied attempts, and 2 confirmed successful unauthorized access requests; affected objects/subjects must be reconciled, and a single export can significantly expand impact scope.

## 4. Building Metrics with Clear Denominators and Scope

Absolute counts aid investigation, yet make it hard to compare a million-request week against a ten-thousand-request week. Combine **counts**, **rates**, and **impact severity**, while disclosing logging coverage.

### 4.1. Baseline Metrics

Let:

- \(D\): count of **denied authorization decisions** in observation scope.
- \(A\): count of **allowed authorization decisions** in the same scope.
- \(C\): count of **confirmed successful unauthorized accesses** per defined counting rules.
- \(S\): count of confirmed cases after investigation and deduplication.
- \(N\): total unique data subjects identified as affected across confirmed cases.

A denial rate can be calculated as:

\[
\text{Denied decision rate} = \frac{D}{A + D}\times 100\%
\]

**Conditions:** apply only when \(A\) and \(D\) share the same enforcement point, period, and decision type; denominator non-zero. Do not pad the denominator with millions of unrelated operations to make the rate look smaller.

Confirmed unauthorized access count \(C\) is an investigation outcome metric, **not** the complement of the DENY rate. A system with insufficient logging can still report \(C=0\) because nothing was detected—not because all access is valid.

### 4.2. Metric Suite to Review Together

| Metric | Interpretation | Purpose |
| --- | --- | --- |
| Denied attempts count | Total policy denials | Spot misconfigurations, UX issues, retry loops, or anomalies |
| Denied decision rate | DENY over relevant total decisions | Track traffic-normalized shifts |
| Suspected over-privileged accesses | Signals needing investigation | Measure detection workload; do not call violations yet |
| Confirmed unauthorized accesses | Verified successful unpermitted accesses | Track consequences and prioritize remediation |
| Access-related privacy incidents | Cases grouped per investigation rules | Measure case-level response effectiveness |
| Affected data subjects | Evidenced unique individuals | Understand human impact scope |
| Authorization audit coverage | Rate of sensitive paths with evidenced authz checks and logging | Know where counts may be blind |
| Time to detect and revoke access | Latency from signal to effective safeguard | Assess ability to limit ongoing exposure |
| Root-cause recurrence rate | Same flaw recurring after remediation | Evaluate whether fixes are durable |

Do not set a blanket "acceptable denial count" and assume anything below it is safe. Alert thresholds must consider **system traits, normal traffic, data sensitivity, account privileges, and error cost**.

## 5. Where Is the Evidence to Measure?

A useful audit event records both the **authorization check decision** and the **actual execution outcome**. Logging only in middleware before a controller runs misses data accessed via batch jobs, message consumers, exports, or caches.

~~~mermaid
flowchart LR
    U[User / service account] --> G[Authentication gateway]
    G --> P[Application authz check]
    P -->|ALLOW / DENY| L[Minimal audit events]
    P -->|If ALLOW| D[Read/write object]
    D --> R[Response / export / event]
    R --> O[Execution and outcome observation]
    O --> L
    L --> M[Normalize, deduplicate, classify]
    M --> A[Investigate and confirm]
    A --> K[Metrics and improvement plan]
~~~

### Common Evidence Sources

| Source | Observable Signals | Limitations |
| --- | --- | --- |
| Identity provider | Authentication, sessions, role changes, tokens | Does not know which records a request returned |
| API gateway | Call path, HTTP status, endpoint, timestamp | Lacks object-level decisions or purpose |
| Authorization service/policy engine | Policy-level ALLOW/DENY and reason | Does not always prove data was returned or saved |
| Business service | Actor, object, action, business conditions, outcome | Requires logging at right points; can miss error branches |
| Database audit/row-level controls | Queries, table/object/row reads where supported | One query may return many rows; needs end-actor mapping |
| Object storage/export logs | File downloads, URLs, sessions, size | Does not prove recipient read full contents |
| Message broker/consumer | Subscribe rights, event emits, destinations, acks | Not every delivery is human access |
| SIEM/observability | Multi-source correlation, trend detection | May miss data, duplicate events, or store out-of-scope PII |
| Access reviews and business logs | Actual permissions by role and time | Requires human verification of purpose alignment |

**Never infer "zero unauthorized access" if instrumentation does not cover all entry points.** Periodically reconcile data flow maps against measurement coverage: APIs, background services, offline data, admins, exports, vendors, and standby environments.

## 6. Minimal Audit Event Schema Example

Many organizations log raw requests and responses for easier debugging. That creates a second personal data store with broader readership than the source system. Log **minimal metadata answering: who/what/where/which permission/what outcome**.

~~~json
{
  "event_id": "authz-evt-demo-0042",
  "occurred_at": "2026-11-30T04:00:00Z",
  "service": "profile-api",
  "environment": "isolated-test",
  "action": "read_profile",
  "resource_type": "profile",
  "resource_ref": "opaque-profile-demo-99",
  "actor_ref": "opaque-actor-demo-42",
  "actor_kind": "end_user",
  "authn_status": "authenticated",
  "authz_decision": "DENY",
  "reason_code": "OBJECT_NOT_IN_SCOPE",
  "policy_version": "profile-access-v3",
  "execution_outcome": "not_executed",
  "correlation_id": "trace-demo-0042"
}
~~~

This example is completely **fictional**. While `actor_ref` and `resource_ref` omit names/emails, they remain linkable to individuals if an internal mapping table exists. Therefore protect them as linkable data, restrict access by task, and enforce appropriate retention.

### What to Log vs. What to Avoid

| Field | Appropriate Practice | What to Avoid |
| --- | --- | --- |
| `event_id` / `correlation_id` | Random IDs with scoped linkage and lifetime | Using email, ID numbers, or auth tokens as IDs |
| `actor_ref` / `resource_ref` | Controlled reference IDs or pseudonyms | Full names, phone numbers, or URLs containing direct PII |
| `action` / `resource_type` | Standardized enums | Logging raw request bodies or file contents |
| `authz_decision` / `reason_code` | ALLOW/DENY and coded reasons | Exceptions printing raw sensitive data |
| `policy_version` | Policy version to trace rule changes | Storing secret keys or full sensitive configs |
| `execution_outcome` | Whether executed/read/returned/written or blocked | Equating ALLOW with successful read |
| Network context | Minimal data needed for risk-based investigation | Collecting IPs, precise location, or fingerprinting indefinitely |

**Never put access tokens, OTPs, passwords, API keys, raw emails/addresses, health data, children's records, or full payloads into audit logs** unless grounded in a specifically evaluated exceptional need with strict controls. Govern log read permissions, encryption, retention, and deletion per applicable policy.

### Standardizing Outcomes to Prevent Confusion

Illustrative enums:

- `authz_decision`: `ALLOW`, `DENY`, `NOT_EVALUATED`, `ERROR`.
- `execution_outcome`: `not_executed`, `completed`, `partially_completed`, `failed_before_data`, `unknown`.
- `review_status`: `unreviewed`, `suspected`, `confirmed_unauthorized`, `confirmed_legitimate`, `inconclusive`.

**Only verified `review_status`** belongs in the "confirmed unauthorized access" metric. Never auto-convert `DENY` into `confirmed_unauthorized` since access was prevented; nor auto-convert `ALLOW` into `legitimate` when rules may be overly permissive.

## 7. Counting Without Inflation from Duplicate Events

Distributed systems involve retries, queues, multiple logging layers, and paginated exports. One logical action can emit dozens of rows. Define **deduplication keys** before measuring.

### Distinguishing Four Identifiers

1. **`event_id`:** an individual audit record; under at-least-once delivery, the same `event_id` may appear multiple times in storage.
2. **`request_id` / `operation_id`:** identifies a logical operation to group observation hops or retries when appropriate.
3. **`correlation_id`:** links multiple services in a call chain; does not equal a single independent request.
4. **`case_id`:** identifies an investigation spanning multiple operations, classified by an accountable reviewer.

For instance, an unauthorized export has three phases: job creation, file read, and result download. Depending on the question, you might count **three operations**, **one case**, **one exported file**, or **many affected subjects**. No single number fits every question.

### Recommended Counting Rules

- Count denied decisions by **unique `event_id` at the exact enforcement point**, or by `operation_id` when measuring blocked logical operations.
- Count confirmed unauthorized access by **`operation_id + object/action`** or an agreed investigation unit; do not multiply counts because multiple systems logged the same event.
- Count cases by **`case_id`**, linking related events and post-investigation findings.
- Count affected data subjects by unique identifiers inside an **access-controlled analysis enclave**; never put subject lists on dashboards.
- If reliable IDs are missing, label numbers as **estimates**, state methodology and limits, and never fabricate exact figures.

## 8. SQL Examples: Denial Rate and Confirmed Cases

Assume `audit_events` in an **illustrative environment** has columns: `event_id`, `occurred_at`, `service`, `action`, `authz_decision`, `execution_outcome`. Table `reviewed_cases` has `case_id` and `review_status`. Input data is normalized and holds only necessary metadata.

~~~sql
-- PostgreSQL example; DO NOT run directly on unauthorized production.
-- Counts one decision per event_id within a defined timeframe.
WITH unique_events AS (
    SELECT DISTINCT ON (event_id)
        event_id, occurred_at, service, authz_decision
    FROM audit_events
    WHERE occurred_at >= TIMESTAMP '2026-11-01'
      AND occurred_at < TIMESTAMP '2026-12-01'
      AND service = 'profile-api'
      AND authz_decision IN ('ALLOW', 'DENY')
    ORDER BY event_id, occurred_at DESC
)
SELECT
    COUNT(*) FILTER (WHERE authz_decision = 'DENY') AS denied_decisions,
    COUNT(*) AS all_evaluated_decisions,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE authz_decision = 'DENY')
        / NULLIF(COUNT(*), 0),
        2
    ) AS denied_rate_percent
FROM unique_events;
~~~

The output reflects **recorded decisions within the filter scope**; it does not prove all accesses traversed the audit system. If one operation checks multiple fields or objects, include the policy/decision point type in the counting definition, and keep `event_id` stable enough for deduplication.

To count **investigated, confirmed cases**, query a separate review outcome store:

~~~sql
-- This counts verified CASES, not requests or individuals.
SELECT COUNT(DISTINCT case_id) AS confirmed_cases
FROM reviewed_cases
WHERE review_status = 'confirmed_unauthorized'
  AND confirmed_at >= TIMESTAMP '2026-11-01'
  AND confirmed_at < TIMESTAMP '2026-12-01';
~~~

These two queries filter on **event date** vs. **confirmation date**; label definitions clearly on dashboards. An incident occurring last month but confirmed this month appears in confirmation-date metrics this month, not event-date metrics. Support both views where needed without adding them together as separate incidents.

### Baseline Volume Sanity Checks

Counts are trustworthy only when reconciled against valid requests or jobs in the same scope. For example, if a service deployment drops audit events from tens of thousands to near zero, that likely signals a **broken logging pipeline**, not improved authorization quality.

## 9. Python Example: Classify Properly Before Summing

The following snippet illustrates calculation over **in-memory mock data**—not a legal decision algorithm or complete fraud detection system.

~~~python
from collections import Counter


def summarize_access_events(events: list[dict]) -> dict:
    """Count unique events and verified metrics without conflating statuses."""
    unique = {}
    for event in events:
        unique[event["event_id"]] = event

    decisions = Counter(
        item["authz_decision"]
        for item in unique.values()
        if item.get("authz_decision") in {"ALLOW", "DENY"}
    )

    confirmed_operations = {
        (item["operation_id"], item["resource_ref"], item["action"])
        for item in unique.values()
        if item.get("review_status") == "confirmed_unauthorized"
        and item.get("execution_outcome") == "completed"
    }

    denominator = decisions["ALLOW"] + decisions["DENY"]
    denied_rate = decisions["DENY"] / denominator if denominator else None

    return {
        "denied_decisions": decisions["DENY"],
        "evaluated_decisions": denominator,
        "denied_rate": denied_rate,
        "confirmed_unauthorized_operations": len(confirmed_operations),
    }


def test_denied_attempt_is_not_confirmed_breach():
    sample = [
        {
            "event_id": "evt-1",
            "operation_id": "op-1",
            "resource_ref": "profile-demo-b",
            "action": "read_profile",
            "authz_decision": "DENY",
            "execution_outcome": "not_executed",
            "review_status": "unreviewed",
        },
        {
            "event_id": "evt-2",
            "operation_id": "op-2",
            "resource_ref": "profile-demo-c",
            "action": "read_profile",
            "authz_decision": "ALLOW",
            "execution_outcome": "completed",
            "review_status": "confirmed_unauthorized",
        },
        {  # Resent duplicate with same event_id; not counted twice.
            "event_id": "evt-2",
            "operation_id": "op-2",
            "resource_ref": "profile-demo-c",
            "action": "read_profile",
            "authz_decision": "ALLOW",
            "execution_outcome": "completed",
            "review_status": "confirmed_unauthorized",
        },
    ]
    report = summarize_access_events(sample)
    assert report["denied_decisions"] == 1
    assert report["evaluated_decisions"] == 2
    assert report["denied_rate"] == 0.5
    assert report["confirmed_unauthorized_operations"] == 1
~~~

**Limitations:** this code assumes `event_id` uniqueness, presence of `operation_id`/`resource_ref`/`action` on confirmed events, and reliable `review_status` values. Production systems must resolve conflicting contents under the same `event_id` using source and versioning rules rather than silently letting the last record overwrite. Partially completed operations, bulk exports, updates/deletes, and third-party transfers require dedicated consequence models.

In particular, `review_status` must be established by an **evidenced investigation process**, never by code auto-assuming `ALLOW` is valid or `DENY` is a data breach.

## 10. Measuring Impact Scope Without Exposing User Lists

An unauthorized access case might involve one profile or a massive export. **Access count** and **affected data subjects** are distinct questions. Aggregate dashboards should communicate severity without publishing identity lists.

### Separating Objects from Subjects

| Access Pattern | Raw Unit | Unit Requiring Reconciliation |
| --- | --- | --- |
| Opening a profile | 1 profile object | 1 person, or multiple if profile contains third-party data |
| Downloading 1 CSV | 1 download operation | Record count, unique individuals, involved data types |
| Viewing 20 pages of data | 20 page requests | Unique data ID set, duplicate records, returned fields |
| Wrongly subscribing to topic | 1 subscription change | Delivered events, timeframe, subjects present in payloads |
| Accessing backup data | 1 storage access | Actual scope of objects or snapshots read |

Inside an authorized incident-response enclave, count **unique subject identifiers** and pass only totals to dashboards. Watch for small groups or overly fine slices: a table showing "1 affected person, rare illness, Region X" still risks identification. Separate governance reporting permissions from detailed investigation dossier permissions.

**Never equate subject count with file row count:** one person may span multiple rows, one row may reference multiple people, and pseudonymized data may not resolve to unique IDs without proper keys. When unverified, report *unknown* or an explained estimate range.

## 11. Anomaly Analysis: Avoiding False Positives and Misses

Spikes in denied attempts can stem from many causes:

- An expired session causes an app to retry continuously.
- A buggy client keeps calling old APIs after a user's role changed.
- A crawler or test script runs on authorized test accounts.
- A user clicks a link to a revoked resource.
- Someone enumerates other object IDs or uses a compromised account.
- A new policy catches previously over-permitted behavior.

A **drop** is not always good news either: a policy might be disabled, middleware skipped, logging broken, or an attacker may have found a bypass.

### Investigating Spikes

1. Verify **log coverage and integrity**: is the pipeline intact, timestamps synced, and dashboard filters unchanged?
2. Break down by **service, operation, policy version, and object type**, at aggregate levels that do not expose PII.
3. Check for releases, role/ACL changes, mass token expirations, or client incidents.
4. Reconcile with system owners/security teams: accidental attempt, abnormal behavior, or suspected exploitation.
5. Where unpermitted access may have succeeded, transition to **investigation and incident response**, rather than merely tuning chart sensitivity.
6. Document conclusions, confidence levels, and remediations; update alert rules if needed.

**A high denial rate neither automatically indicates poor controls nor automatically indicates strong controls.** Meaning depends on policy quality, traffic, and risky behavior. A system may be blocking many malicious attempts—or wrongly rejecting legitimate users.

## 12. Control Verification Scenarios: BOLA/IDOR and Purpose-Bound Access

Never test by opening real users' profiles without authorization. Create **two test accounts A/B with synthetic data**, assign defined permissions, and test permitted vs. forbidden access paths.

### Illustrative BOLA Test

~~~text
Test account A owns object A-101
Test account B owns object B-202

1. A requests GET /profiles/A-101 -> returns only A's permitted data
2. A requests GET /profiles/B-202 -> denied, returns no data of B
3. A requests PATCH /profiles/B-202 -> denied, B's data unchanged
4. A attempts export listing A-101 and B-202 -> receives only permitted scope
5. Revoke A's access -> subsequent requests cannot read newly restricted objects
6. Test caches, pagination, retries, and legacy API versions
~~~

### Essential Test Matrix

| ID | Condition | Expected Outcome and Evidence |
| --- | --- | --- |
| `AUTHZ-01` | A reads B's object | Server-side denial, no B data returned; accurate audit decision and outcome |
| `AUTHZ-02` | A modifies/deletes B's object | B's data unchanged; verify background tasks too |
| `AUTHZ-03` | A requests export spanning mixed-permission objects | Unpermitted objects omitted; test verifies record count |
| `AUTHZ-04` | Unauthenticated user | Blocked per auth policy; classified as separate authentication event |
| `AUTHZ-05` | User changes role or loses permission | API/consumer/cache updates permissions within target timeframe |
| `AUTHZ-06` | Service account subscribes to out-of-purpose topic | Broker/consumer denies with valid audit event |
| `AUTHZ-07` | Manager views profile outside assigned unit | Verifies org/tenant constraint, not just role name |
| `AUTHZ-08` | Support agent views profile outside assigned task | Enforces task binding or appropriate monitoring/approval |
| `AUTHZ-09` | API returns HTTP 404 for unauthorized object | Leaks neither content nor existence; audit still logs true decision |
| `AUTHZ-10` | Request retried or audit event redelivered | Dashboard avoids rule-breaking double counts |
| `AUTHZ-11` | API returns data when misconfigured policy gives ALLOW | Investigation workflow can classify `confirmed_unauthorized` from evidence |
| `AUTHZ-12` | Export queued successfully while background job fails | Do not infer outcome from HTTP 202; inspect actual files and events |
| `AUTHZ-13` | Audit logging on sensitive canary data | Logs hold investigation metadata without unnecessary payloads/secrets |
| `AUTHZ-14` | Policy version change or new service deploy | Log coverage, event types, and summary tables remain consistent |

In real systems, test **Object Level Authorization, Function Level Authorization, property/field-level access, and tenant isolation**. Permission to view a "customer list" does not imply permission to view every field in every record. UI-only role checks never replace server-side and data-layer authorization.

## 13. From Signal to Privacy Investigation and Incident Response

Upon signs of unauthorized access, distinguish **blocked attempts** from **potential data access or modification**. A burst of 403s may be handled as a security signal; a request that returned another person's record requires personal data impact assessment.

~~~mermaid
flowchart TD
    A[Detect anomaly or misaccess report] --> B[Verify log type and evidence]
    B --> C{Blocked only or possible unpermitted execution?}
    C -- Blocked --> D[Analyze trend, improve policy/UX, monitor]
    C -- Unclear / possible success --> E[Trigger authorized investigation]
    E --> F[Scope systems, objects, timeframe, recipients]
    F --> G[Contain ongoing access and preserve minimal evidence]
    G --> H[Assess privacy impact and applicable obligations]
    H --> I[Remediate, verify, notify where required]
    I --> J[Post-mortem and update metrics]
    D --> J
~~~

### Core Investigation Questions

1. **Did any unpermitted operation succeed?** If unknown, what evidence can be gathered without spreading personal data further?
2. **Which paths were affected?** Endpoints, jobs, exports, caches, events, service account privileges, or admin UIs?
3. **Who were the actors/recipients?** Can actors and data objects be verified under appropriate authority?
4. **Which data categories were affected?** Contact, health, financial, children's, location, or sensitive free-text notes?
5. **What are potential consequences?** Unauthorized viewing, download, misuse, record alteration/deletion, or external transfer?
6. **Is risk ongoing?** Can permissions be revoked, tokens invalidated, exports disabled, or sharing halted while preserving valid evidence?
7. **Which obligations are triggered?** Coordinate with privacy/legal teams under applicable laws and contracts; never infer universal timelines from a dashboard.

**There is no rule that "one confirmed access = mandatory notification under all laws."** Verification and notification duties to authorities, relevant organizations, or affected individuals depend on processing role, context, risk level, jurisdiction, and specific rules. Every decision must be documented with rationale, even when concluding notification thresholds are not met at assessment time.

## 14. Special Considerations: Insiders, Privileged Accounts, and Task-Based Access

Risk does not come only from outside. Admin or support accounts may hold broad technical permissions to resolve incidents, yet **using access beyond assigned tasks** can still violate privacy.

### Control Layers to Reconcile

- **Least privilege:** each role gets only permissions needed for its tasks, scoped to customer/unit/tenant.
- **Just-in-time or controlled elevation:** elevated access granted for bounded duration and specific reason where appropriate.
- **Segregation of duties:** sensitive actions or bulk exports may require independent approval/control.
- **Purpose limitation:** viewing sensitive profiles may require ticket IDs, task assignments, support cases, or work relationships.
- **Periodic access review:** review leavers, role transfers, stale service accounts, and unneeded privileges.
- **Break-glass access:** emergency access allowed under clear conditions, logged sufficiently for post-audit without blocking safety-critical actions.

An event showing "support agent viewed 100 profiles" may look anomalous yet **does not prove unauthorized access** if they were handling valid cases. Review work assignments, purposes, authorization decisions, and related evidence. Avoid excessive employee surveillance or exposing detailed access histories to unauthorized viewers.

## 15. Privacy of the Measurement Data Itself

To curb unauthorized access, organizations may be tempted to log extra IPs, device locations, session IDs, interaction habits, and full user histories. **Measurement tooling must not become an excessive surveillance system.**

### Practical Safeguards

1. **Collect purpose-aligned metadata:** `actor_ref`, action type, policy decision, execution status, and timestamp; retain network/device details only when needed and justified.
2. **Separate roles:** aggregate dashboards for managers, event tables for authorized investigators, identity mappings in a separately controlled store.
3. **Avoid storing raw payloads by default:** to investigate a specific dossier, use authorized data-retrieval workflows and audit that retrieval too.
4. **Protect logs:** encrypt, enforce task-based access, log viewers, enforce deletion limits, and govern exports and backups.
5. **Prevent small-group inference:** avoid charts slicing attributes down to identifiable individuals.
6. **Ensure integrity:** protect audit events against tampering/deletion, synchronize clocks, and detect data loss.
7. **Manage vendors:** if sending logs to external monitoring services, inspect recipients, purpose, processing location, and retention.
8. **Transparency and subject rights:** review notice content, valid requests, and obligations for personal data generated by telemetry itself.

**Tension to manage:** logs must be trustworthy enough for investigation and obligations without hoarding boundless personal behavioral histories. The solution is minimal schemas, tiered access controls, purpose-bound retention, and controlled evidence-preservation exceptions when needed.

### Avoid Creating Misaligned Incentives with Metrics

If a KPI rewards only "fewer denied requests," product teams might inadvertently cut logging, skip policy checks, or over-broaden permissions. Conversely, rewarding "more blocks" can encourage rejecting legitimate users. Measure **authorization accuracy**, **detection capability**, **preventing improper access**, **impact scope**, and **remediation effectiveness** together.

## 16. Mock Real-World Scenario: Erroneous Customer Data Export

**Context:** a customer support service lets agents export lists of assigned tickets. In reality, the API checked permission to use the export feature **but failed to filter records by assigned team**. During a review, an agent with valid export feature access generated a file containing another unit's tickets.

### Initial Signals

The system logged an HTTP 200 for `/support/export` and marked success. A dashboard watching only HTTP 403s reported **0 denied attempts** on that endpoint for the day. That masked reality: the server allowed an out-of-scope export.

### Measurement and Verification Steps

| Step | Action | Evidence or Output |
| --- | --- | --- |
| 1 | Confirm the agent's permissions at operation time | Role, assigned team, policy record scope |
| 2 | Determine actual record types and count in the export file | Export metadata; reconcile objects within authorized zone |
| 3 | Check who downloaded or received the file | Job result, access logs, shares, and copies within investigation scope |
| 4 | Separate policy defect from confirmed unauthorized access | Evidence-based conclusions rather than 200/403 status |
| 5 | Prevent recurrence | Halt/restrict mis-scoped exports; add tenant/team filter and per-object checks |
| 6 | Assess impact | Personal data types, unique subjects, recipients, misuse potential |
| 7 | Retest | Team A test account cannot export Team B data; verify audit and enforcement |

### Why Was the Initial Metric Misleading?

**Denied attempts equaled 0** because no policy existed to deny it. That itself was the authorization defect: the system **checked insufficiently**. KPIs must include object-level control coverage and confirmed unauthorized accesses found via reviews/tests, not just 403 rates.

The post-mortem should also ask: why did policy check only function-level access, why did contract tests omit export contents, who can add fields to exports, and do similar gaps exist in other reports, batch APIs, or jobs?

### Writing an Accurate Finding

> In a simulated environment, export permission was enforced at the function level without restricting records by assigned team. A successful operation generated a file containing data outside the test account's scope. Server-side authorization filters must be fixed, every record in exports verified, and real-system accesses assessed within approved scope.

Never infer how many real customers were exposed from source code or a synthetic test alone. Verify evidence from the corresponding environment and response workflow.

## 17. Turning Metrics into an Improvement Loop

Measurement has value only when it drives **risk reduction and recurrence prevention**, rather than merely making attractive dashboards.

~~~mermaid
flowchart LR
    A[Standardize policies and measurement points] --> B[Collect minimal audit metadata]
    B --> C[Reconcile and classify suspects]
    C --> D[Investigate and verify consequences]
    D --> E[Prioritize remediation by risk]
    E --> F[Test authorization and data flows]
    F --> G[Re-measure and review coverage]
    G --> A
~~~

### Action-Tracking Table Template

| Finding | Root-Cause Hypothesis | Action | Owner | Closure Evidence |
| --- | --- | --- | --- | --- |
| 403 spike after role change | Client holds stale session/claims or unsynced cache | Fix session revocation, UX, and policy | App + IAM | Role-change tests and log reconciliation |
| Out-of-scope export | Missing object-level/tenant authorization | Add server-side filter and cross-tenant tests | API owner | BOLA/export test returns zero Team B records |
| Unknown background job access | Missing audit on consumer/service account | Add minimal instrumentation | Platform team | Tests confirm events on job path and proper retention |
| One event counted three times | Duplicate logging across sources | Standardize IDs and dedup logic | Observability team | Decision counts match test fixtures |
| Unknown affected subject count | Lacking object-to-subject mapping method | Design authorized investigation query | Privacy + Data owner | Drill counts unique people without putting PII on dashboard |
| Overly broad admin privileges | Unreviewed default roles | Least privilege, JIT, and access reviews | IAM + Data owner | Role change evidence and periodic review records |

### Suggested Review Cadence

Teams may define different operating rhythms, for example:

- **Near real-time:** monitor severe anomalous access signals and audit pipeline health.
- **Weekly:** review anomaly groups, false positives, recurring defects, and release impacts.
- **Monthly or per governance cycle:** review traffic-normalized trends, sensitive endpoint coverage, remediation effectiveness, and service account privileges.
- **Post-incident or major change:** update threat models, permission matrices, DPIA/data maps, and regression tests.

These cadences are organizational examples, not mandatory legal timelines. Incident response, notification, and retention timelines must align with applicable regulations, contracts, and risk levels.

## 18. Practice Exercises and Self-Check Questions

### Exercise A — Reading Dashboards Properly

This week a system rose from 100 to 600 denied decisions while total authorization decisions rose from 10,000 to 60,000. Can you conclude unauthorized access worsened sixfold?

*Hint:* absolute count rose sixfold, yet the rate stayed \(1\%\). Examine request types, policies, log coverage, callers, releases, and real risk signals; never conclude from totals alone. If logging coverage improved, the jump may reflect **observability**, not worse behavior.

### Exercise B — Successful Yet Unpermitted Access

A test account in tenant A calls `GET /users/tenant-b-test-user` and receives HTTP 200 with tenant B test account data. Access logs show no 403s.

*Hint:* this proves an authorization defect in the **test environment**. Inspect object-level/tenant authorization, decision logs, and data paths; never test against real profiles or infer production impact without evidence.

### Exercise C — Reporting Affected Subject Count

An export holds 2,000 rows, though each customer can have multiple transactions. Support sends a notice stating "2,000 customers affected" without reconciling.

*Hint:* distinguish rows, objects, and unique individuals; verify file access, actual file contents, and subject counts inside an authorized enclave. If unknown, state **unknown** rather than announcing a raw number as final.

### Exercise D — Metric with Wrong Incentive

After introducing a target to "reduce 403s," developers remove an object check from an API. 403 counts plunge.

*Hint:* an example of **Goodhart's law** in measurement: optimizing one number can defeat the protective goal. Track coverage, BOLA tests, and confirmed unauthorized accesses, and review removed checks and code review accountability.

### Exercise E — Valid Role, Improper Purpose

Support agents can open many customer profiles to resolve tickets. The system spots a view unlinked to any assigned ticket.

*Hint:* this is **suspected**, not yet proof of misconduct; check legitimate assignments, break-glass, or unlogged support handoffs. Use authorized review workflows, avoiding excessive employee monitoring or labeling violations prematurely.

## 19. Checklist for Measuring Unauthorized Access Count

### Definitions and Input Data

- [ ] Distinguished auth failures, denied permissions, suspected cases, successful unpermitted accesses, and confirmed cases.
- [ ] Clearly defined counting unit: request, decision, operation, case, object, or affected person.
- [ ] Specified denominator, service scope, timeframe, enforcement point, and execution state when computing rates.
- [ ] Do not treat 401/403 as all unauthorized access, nor 200 as proof of legitimacy.
- [ ] Maintained permission matrix by object, action, tenant, task, and purpose where needed.

### Observability and Measurement Quality

- [ ] Sensitive paths—APIs, batch jobs, exports, events, files, service accounts, and admin tools—assessed for audit coverage.
- [ ] Audit events capture minimal metadata, policy version, decision, and actual outcome.
- [ ] Deduplication rules cover events, operations, and cases; retries/redeliveries do not count as new cases.
- [ ] Separated occurrence date from confirmation date when aggregating cases.
- [ ] Checks catch broken pipelines, dropped events, clock drift, and policy version shifts.
- [ ] Dashboards show only appropriate aggregates without exposing identities or small groups outside authority.

### Investigation and Improvement

- [ ] Every `confirmed_unauthorized` access has review evidence, an owner, and verified impact scope.
- [ ] Affected subject counts are reconciled separately, never inferred from request or row counts.
- [ ] Uncertain/insufficient-evidence cases retain honest statuses rather than being forced to 0 or misclassified.
- [ ] BOLA/IDOR, export, tenant, role-change, cache, and task-based tests run periodically with synthetic data.
- [ ] Incidents risking personal data impact enter impact-assessment and notification workflows per applicable rules.
- [ ] Remediation plans for permissions, purpose, logging, and workflows carry owners, deadlines, and verification tests.
- [ ] Audit data itself is protected: access control, encryption, retention, subject rights, third-party sharing, and evidence cleanup.
- [ ] KPIs are reviewed alongside coverage, confirmed unauthorized accesses, human risk, and remediation effectiveness—never 403 counts alone.

**Takeaway:** "unauthorized access count" is useful only when you know **what is being counted**. Blocked attempts, misconfigured checks, successful unpermitted accesses, and affected individuals are distinct entities. Strong privacy protection requires **blocking accurately, detecting accurately, measuring accurately, and continuously improving**, while ensuring monitoring tools never collect or share extra personal data beyond purpose.
