# Correlation Rules

A cloud document-processing SaaS has audit logs for IAM changes, secret access, API authorization, and export jobs. At 10:02, an identity is granted a temporary administrative role. At 10:08, that identity reads a sensitive secret. Each event in isolation may be legitimate: operations occasionally grants emergency access, and services read secrets to operate. However, **two events occurring in that exact sequence, close together, and tied to the same identity** are a signal worth examining—especially without a change ticket or outside a maintenance window.

A tool merely searching logs for the string `admin` cannot explain this scenario. The SOC needs a rule that combines events, verifies the same subject, checks timing and resources, evaluates context, and emits an investigable alert. That is the role of a **correlation rule**.

A **correlation rule** in **Detection engineering** is detection logic that **combines two or more events or observations within a defined time interval, identity/resource scope, and set of conditions** to identify security-significant behavior that individual events alone cannot conclusively reveal.

Not every correlation rule requires two distinct log types: a rule like "10 failed logins within 5 minutes per account" also correlates multiple records of the same event type. Rules may evaluate **ordered sequences**, **counts/aggregations**, **multiple sources**, or **an expected event that failed to occur**—the last requiring extreme caution regarding missing logs.

In the **SECURITY_SECURITY_ASSURANCE** module, a correlation rule does more than generate alerts. It is a **verifiable security control** in the chain **threat/risk → detection objective → data requirements → correlation logic → test → evidence → finding/response → assurance decision**. The ultimate question is not "did the SIEM run the query?" but "is there evidence the rule detects the scenario it commits to detecting, within available data scope, with known latency and documented limits?".

## 1. How Correlation Rules Differ from Standard Log Filters

A simple filter rule checks **a single event** meeting criteria, such as:

- A request to an admin API was denied.
- A cloud audit event modified an IAM policy.
- A workload accessed object storage.
- A successful login occurred from a new location.
- A logging policy was disabled.

These events can be notable, yet to cut noise and raise context, we often need to know **whether they relate to one another**.

### 1.1. Two Detection Levels Example

**Single-event detection:** `iam.role_granted` with `role=admin`.

**Correlation detection:** after `iam.role_granted` to principal P in account A, within 15 minutes there is a successful `secret.read` executed by that same P in A, and the secret belongs to a governed sensitive class.

The second rule requires:
- Both event types are generated and collected properly.
- The **granted** principal in the grant event matches the **actor** in the read event; do not confuse it with the administrator who issued the grant.
- Account/tenant/resource scopes are verified compatible.
- Ordering and duration are calculated from appropriate timestamps.
- Permission or field filters do not drop events.
- Output is clear enough for analysts to review without exposing secrets.

**Correlation does not automatically prove an attack.** Legitimate maintenance can also match. The rule emits an investigative signal combining change approvals, identity posture, resources, and before/after behavior.

### 1.2. Concepts That Must Be Distinguished

| Concept | Meaning | Example |
| --- | --- | --- |
| **Event** | Record of a single action/observation | `secret.read allowed` |
| **Signal** | Indication potentially tied to risk | New admin privilege granted |
| **Detection hypothesis** | Testable hypothesis | Elevated identity reading sensitive secret warrants review |
| **Correlation rule** | Logic combining events by relation/time | Grant → read within 15 minutes, same principal/account |
| **Finding / alert** | Rule output awaiting triage | Alert referencing 2 event IDs |
| **Incident** | Situation verified/investigated per process | SOC confirms unauthorized access |
| **Assurance evidence** | Proof the rule works within scope | Test fixtures, run ID, alert, and version |

An **alert** is not automatically a **confirmed incident**; nor does a silent rule automatically prove the absence of anomalous behavior.

## 2. Why Are Correlation Rules Necessary?

Attacks or policy violations frequently span multiple steps. Single events can carry high false-positive rates, whereas a tightly constrained sequence distinguishes context far better.

Typical goals:

1. **Chain multiple steps:** role grant → privilege use; repeated login failures → successful login; export created → download link used.
2. **Assess frequency:** multiple denies, API requests, or rule changes in one window.
3. **Connect cross-system activity:** identity logs + cloud audit + application logs + network telemetry.
4. **Evaluate behavior against baselines:** new sources, new destinations, or abnormal volumes.
5. **Detect contradictions:** policy requires deny, yet actual execution audit shows allow.
6. **Consolidate fragmented alerts:** multiple events rolled into one alert with timeline and rationale.
7. **Improve investigability:** analysts see actor, resource, session, job ID, and correlation evidence.
8. **Support assurance:** tests can deliberately generate synthetic events and verify the rule detects them.

However, complex rules are not inherently better than simple ones. Adding mandatory conditions can **cut false positives while increasing false negatives** if logs drop, arrive late, or schemas shift. Justify complexity through threat models and tests, not merely cleaner dashboards.

## 3. Classification of Correlation Patterns

| Pattern | General Logic | Example | Design Risk |
| --- | --- | --- | --- |
| **Threshold/count** | N events matching condition within window | 8 login failures on same account in 5 minutes | NAT/shared users, legitimate retries |
| **Distinct count/cardinality** | At least K distinct resources/subjects | One principal reading many distinct secrets | Duplicate IDs, legitimate automation |
| **Sequence/order** | A occurs before B within T | Role grant → secret read | Out-of-order event arrival |
| **Multi-source join** | A from source X joined with B from source Y | CI deploy → IAM change | Broken identity mapping |
| **State transition** | Anomalous state change | Disabled account → privileged action | Stale state snapshot |
| **Baseline/deviation** | Deviation from trusted profile | New egress destination | Cold start, seasonality |
| **Absence/missing event** | A occurs yet B is missing before deadline | Export job finished without audit record | Pipeline lag/loss skews conclusions |
| **Graph/entity relation** | Links multiple identities/devices/resources | User → role → instance → object access | Wrong join keys and ownership |

### 3.1. Thresholds Are More Than "Greater Than a Number"

A rule for "5 failed logins in 5 minutes" must specify:
- Grouped by **user ID**, IP, device, source network, or combination?
- Does 5 mean total events or 5 distinct values?
- Sliding or tumbling window?
- Are late-arriving events re-counted?
- How are test/monitoring accounts handled?
- Alert once on first threshold crossing or on every subsequent event?
- Do 5 failures across 5 different applications share the same scope?

Ambiguity here causes rules to behave unexpectedly and makes them hard to explain to the SOC.

### 3.2. Sequences Must Define "Before" by Which Clock

In distributed systems, event `A` may **occur before** yet **reach the SIEM after** event `B`. Engines must specify event-time, ingest-time, or processing-time; out-of-order and latency handling must be tested.

### 3.3. Absence Detection Is Difficult

Example: "secret read without matching authorization audit within 2 minutes." If the audit arrives 3 minutes late, the rule false-alarms. Proper interpretation demands guaranteed mandatory sources, deadlines, watermarks, pipeline health, and potentially reporting **missing evidence** rather than concluding **unauthorized access**.

## 4. Starting from Detection Hypotheses and Threat Models

A strong correlation rule starts from **the situation to detect**, not from a clever-looking query.

### 4.1. Illustrative Detection Hypothesis

> After a principal receives high administrative privileges, accessing a sensitive secret within a short window signals newly used privileges requiring inspection, unless valid evidence exists of an approved administrative task.

**Detection objective:** quickly identify behavior chains potentially indicating abnormal use of sensitive privileges.

**Related risks:** excessive permissions, credential compromise, privilege misuse, or flawed break-glass procedures.

**Assumptions:** cloud audit records both role-grant and secret-read with matching identifier types, trustworthy timestamps, and clear account scope.

**Counter-evidence:** role grant tied to a change ticket, approved maintenance, service identity operating per procedure.

**Limitations:** the rule does not know all forms of privilege misuse, misses activity preceding the grant, and misses secret access along paths that emit no required events.

### 4.2. Structure of a Detection Requirement

A record should capture:
- `DETECT-ID` and owner;
- threat scenario/risk ID and protected asset;
- description of behavior to detect;
- mandatory log sources and event contract;
- correlation keys, conditions, time windows;
- scope (accounts, regions, clusters, tenants);
- expected severity/confidence and enrichment;
- alert criteria, suppression/dedup;
- positive/negative test plan;
- handling of late, missing, or untrusted data;
- rule storage/version and review approvals;
- runbook, escalation path, and evidence.

### 4.3. Separating Detection from Investigation and Response

Rules emit **investigative signals**, never replacing human judgment on malicious intent. Runbooks may direct cross-checking change tickets, owners, maintenance windows, login locations, permissions, and impact. If automated responses like account locking exist, they require separate **authorization, confidence thresholds, rollbacks, and blast-radius limits**.

## 5. Data Contracts: Prerequisites for Accurate Correlation

Even logically sound rules fail if source events lack fields or carry mismatched semantics.

### 5.1. Minimum Event Schema

| Field | Purpose | Example and Notes |
| --- | --- | --- |
| `event_id` | Record ID/dedup | Needs stability and trusted source |
| `event_type` | Event classification | `iam.role_granted` or `secret.read` |
| `event_time` | Action timestamp at source | UTC and clear time source |
| `ingested_at` | Time received by SIEM/collector | Used to measure lag and out-of-order |
| `cloud_account_ref` | Account/project scope | Avoid arbitrary display account names |
| `environment` | Prod/staging/DR | Prevent cross-environment false correlation |
| `actor_ref` | Subject executing action | Principal verified at trust boundary |
| `target_principal_ref` | Recipient of privilege | Differs from grant event's actor |
| `resource_ref` | Affected resource | Identified secret/object/service |
| `action` | Semantically clear action | Grant, read, export, revoke |
| `outcome` | Success/denied/error | Do not treat HTTP 200 as authz decision |
| `request_id / trace_id` | Links requests/spans | Not proof of principal |
| `source_system` | Event origin | IdP/cloud/API/worker/collector |
| `schema_version` | Parser management | Detects breaking changes |
| `trust_level` | Verified source vs. user-supplied | Never join on untrusted data |

**Not every event type needs every field.** However, fields used by the rule must have verified presence, data types, and semantics.

### 5.2. Two Synthetic JSON Events

```json
{
  "event_id": "evt-grant-001",
  "event_type": "iam.role_granted",
  "event_time": "2026-01-15T10:02:00Z",
  "ingested_at": "2026-01-15T10:02:09Z",
  "cloud_account_ref": "acct-prod-01",
  "environment": "production",
  "actor_ref": "admin-test-1",
  "target_principal_ref": "svc-export-7",
  "role_ref": "privileged-secret-reader",
  "outcome": "success",
  "source_system": "cloud-identity-audit",
  "schema_version": "1.0"
}
```

```json
{
  "event_id": "evt-secret-002",
  "event_type": "secret.read",
  "event_time": "2026-01-15T10:08:00Z",
  "ingested_at": "2026-01-15T10:08:14Z",
  "cloud_account_ref": "acct-prod-01",
  "environment": "production",
  "actor_ref": "svc-export-7",
  "resource_ref": "secret-ref-sensitive-01",
  "resource_sensitivity": "high",
  "outcome": "allowed",
  "source_system": "secret-manager-data-audit",
  "schema_version": "1.0"
}
```

These two events are **sample data for learning**, not real logs. They contain no secret values, access tokens, or customer data.

**Key point:** in the grant event, `actor_ref=admin-test-1` is the granter, while `target_principal_ref=svc-export-7` is the grantee. In the secret read event, `actor_ref=svc-export-7` is the actor exercising the privilege. Joining `grant.actor` to `read.actor` by mistake will miss valid cases or alert on unrelated activity.

### 5.3. Identity Normalization Must Avoid Ambiguity

One user may appear under multiple representations:
- display email;
- internal user ID;
- cloud principal ID/ARN;
- federated session;
- role assumed by a workload;
- service account or managed identity.

Never link two events merely because emails or service names match. Identity normalization requires trusted rules accounting for account/tenant, session, and timing. Role assumption can create a **session principal** distinct from the original identity; correlation requires audit-verified lineage, not string guesswork.

### 5.4. Scoped Entity Resolution

The **join key** can be `(cloud_account_ref, target_principal_ref)` on grants and `(cloud_account_ref, actor_ref)` on reads. Multi-tenant apps may also need `tenant_ref` or `resource_owner_ref`. Never allow identical principal names across separate accounts to merge.

If a principal is renamed or migrated, maintain an effective-dated mapping table. Applying current mappings to historical logs causes false linkages.

## 6. Time Windows: Event-Time, Processing-Time, and Late Events

### 6.1. Window Types

| Window | How It Works | Suited For |
| --- | --- | --- |
| **Tumbling window** | Splits time into non-overlapping blocks | Activity statistics every 5 minutes |
| **Sliding/hopping window** | Overlapping or step-advancing windows | Bursts in any 5-minute span |
| **Session window** | Groups events separated by less than an idle gap | Anomalous operational sessions |
| **Sequence window** | B occurs within T after A in order | Role grant → secret read |
| **Calendar window** | By hour/day or business schedule | IAM changes outside maintenance windows |

Tumbling windows of 10:00–10:05 and 10:05–10:10 can miss 5 failures spanning 10:04 to 10:06 if counted per block. Sliding windows catch them yet consume more state and can emit duplicate alerts.

### 6.2. Event-Time Differs from Ingestion-Time

- **Event-time:** when the action actually happened per the emitting source.
- **Ingestion-time:** when the collector/SIEM received the event.
- **Processing-time:** when the rule engine processed the event.

With event A occurring at 10:02 and B at 10:08, B may arrive first if A's pipeline lags. An engine inspecting only arrival order may miss the sequence **A before B**, even though actual order matches.

### 6.3. Watermarks and Allowed Lateness

Streaming systems can wait an **allowed lateness** (e.g., 2 minutes) before considering a window sufficiently complete. A watermark expresses event-time progress where the engine expects most earlier data has arrived—not an absolute guarantee.

Example:
- A occurs at 10:02 yet ingests at 10:09.
- B occurs at 10:08 and ingests at 10:08:14.
- Event-time order is valid, while arrival order is inverted.
- The engine must support reprocessing state or holding appropriate watermarks; otherwise the rule suffers false negatives.

Choosing allowed lateness trades off **alert latency** against **late-data coverage**. Control-plane events with longer delivery SLAs may need larger buffers; urgent response alerts may emit early alerts plus late reconciliation.

### 6.4. Windows Do Not Replace Clock Accuracy

Event sources may suffer clock drift, log client-controlled timestamps, or emit local timezones. Normalize to UTC, separate trusted from client-supplied timestamps, monitor clock skew, and document limits when ordering cannot be guaranteed.

### 6.5. TTL and State Cleanup

A correlation engine must retain state for candidate events at least for the window plus late-event tolerance per engine semantics. Too short a TTL causes missed detections; too long increases memory, cost, and false joins. After alerting, state cleanup or retention must follow the designed dedup/suppression policy.

## 7. Components of a Reviewable Rule

A correlation rule should be structured clearly enough for peer inspection:

1. **Rule identity/version:** ID, name, owner, version, and status.
2. **Hypothesis/requirements:** threat and target condition.
3. **Required sources:** event types, schema versions, and data-health requirements.
4. **Filters:** solely relevant outcome/role/resource events.
5. **Join/group keys:** identity, account, tenant, resource, or session.
6. **Temporal semantics:** window, order, event-time, and late arrivals.
7. **Aggregation:** count, distinct count, sum, or state transition.
8. **Enrichment:** asset criticality, approved change, user risk, ownership.
9. **Exclusions/suppressions:** bounded conditions, owner, and expiry.
10. **Alert strategy:** when to emit, dedup, and alert grouping.
11. **Severity/confidence:** tied to conditions and context, not fixed arbitrarily.
12. **Evidence payload:** event IDs, timestamps, source, keys, rule version, explanation.
13. **Tests:** positive, negative, boundary, missing/late/duplicate, and performance.
14. **Response/runbook:** triage owner, verification steps, escalation, and authorized automation.
15. **Coverage/limitations:** undeployed scopes or missing logs.

### 7.1. Illustrative Rule in Hypothetical YAML DSL

```yaml
# Educational illustrative DSL: NOT syntax for Sigma, Splunk, KQL,
# Elastic, or any specific SIEM. Must be translated and tested per engine.
correlation_rule:
  id: "DET-IAM-SECRET-001"
  title: "Privileged role granted then sensitive secret read"
  version: "1.0"
  owner: "detection-engineering"
  hypothesis: "Newly granted privileged identity reads sensitive secret"
  scope:
    environments: ["production"]
    cloud_accounts: ["<approved-account-inventory>"]
  inputs:
    grant:
      event_type: "iam.role_granted"
      outcome: "success"
      role_group: "sensitive-privileged-roles"
    read:
      event_type: "secret.read"
      outcome: "allowed"
      resource_sensitivity: "high"
  correlation:
    type: "ordered_sequence"
    steps: ["grant", "read"]
    within: "15m"
    time_field: "event_time"
    allowed_lateness: "2m"
    join:
      - grant.cloud_account_ref: read.cloud_account_ref
      - grant.target_principal_ref: read.actor_ref
    require_same_environment: true
    deduplicate_by: ["grant.event_id", "read.event_id"]
  enrichment:
    - "approved_change_reference"
    - "principal_owner_and_role"
    - "resource_classification"
  alert:
    severity: "high-if-unapproved-and-sensitive"
    state: "candidate_pending_triage"
    grouping_key: ["cloud_account_ref", "principal_ref"]
    suppression: "<reviewed-time-bound-policy>"
    evidence_fields:
      - "grant_event_id"
      - "read_event_id"
      - "event_times"
      - "rule_version"
  on_required_source_unhealthy: "DEGRADED_AND_ALERT_OPERATIONS"
  tests:
    positive: ["DET-IAM-SECRET-001-P01"]
    negative: ["DET-IAM-SECRET-001-N01", "DET-IAM-SECRET-001-N02"]
    temporal: ["DET-IAM-SECRET-001-T01"]
```

This is a **logical model template**, not meant to be loaded directly into any tool as a standard schema. Engines differ in capabilities and semantics, particularly around sequences, late events, stream processing, YAML schemas, and custom enrichment. The rule explicitly encodes **source health** safety handling so missing logs are never mistaken for "no activity."

### 7.2. Distinguishing Scope, Condition, and Enrichment

- **Scope:** which accounts/clusters/tenants the rule covers.
- **Condition:** which events and relationships are mandatory to fire an alert.
- **Enrichment:** details aiding triage and priority classification.

Not every enrichment should be a mandatory filter. Suppose the change-ticket API temporarily fails: if the rule requires `ticket=unapproved` to fire, it could go silent simply because tickets are unreachable. Instead, emit an alert marked **approval unknown** for review rather than dropping the signal.

## 8. Implementation Architecture of a Correlation Pipeline

```mermaid
flowchart LR
    IAM["IAM audit"] --> COL["Collectors / sinks"]
    SEC["Secret access audit"] --> COL
    APP["Application security events"] --> COL
    NET["Network / gateway logs"] --> COL
    COL --> Q["Durable buffer"]
    Q --> N["Normalize / validate / redact"]
    N --> H["Data health + schema checks"]
    N --> E["Correlation engine / state store"]
    H -. "Coverage and lag" .-> E
    E --> EN["Context enrichment"]
    EN --> AL["Alert + evidence references"]
    AL --> SOC["SOC triage / response"]
    E --> ARC[("Rule execution / audit trail")]
    H --> MON["Pipeline-health alert"]
    MON --> SOC
```

Items to review:
- Are log sources genuinely enabled across all required accounts/projects/regions?
- Do collection filters accidentally drop `iam.role_granted` or `secret.read` events?
- Are schema versions and parsers synchronized?
- Does the state store have sufficient TTL, recovery capability, and lag monitoring?
- If a source drops, does the rule mark **DEGRADED** or go silent?
- Does the SIEM record rule version and event IDs when firing alerts?
- Are rights to edit rules, disable detectors, or delete alerts audited?
- Can test datasets be replayed to re-verify results upon engine upgrades?

### 8.1. Multi-Environment Architecture

Staging, production, and disaster recovery may use separate pipelines or destinations. Prevent **staging test events from accidentally correlating with production**. Grouping keys must include verified environment context, and data access policies must restrict visibility by environment, tenant, and purpose.

### 8.2. What Happens When the Engine Experiences an Outage?

Evaluate:
1. Does the buffer retain events, and what are its capacity limits?
2. Does the engine checkpoint state and support replay?
3. Do replayed events trigger duplicate alerts?
4. Can lost state be reconstructed from raw event logs?
5. Are rule versions during replay clearly recorded?
6. Are uninspected time intervals detected?
7. Upon recovery, who verifies the backlog was fully processed?
8. Are health dashboards and alerts sent to SOC/Platform?

**Zero alerts during an engine outage is not evidence that the system was unattacked.**

## 9. Illustrative SQL-Style Correlation Logic

Some SIEM platforms support SQL-like queries over event tables. The query below is **SQL-style pseudocode**: table names, JSON extraction, timestamp comparisons, and syntax vary by engine. It highlights **join keys and time bounds**.

```sql
-- Illustrative, NOT guaranteed to run across every SIEM.
WITH grants AS (
    SELECT
        event_id AS grant_event_id,
        event_time AS granted_at,
        cloud_account_ref,
        environment,
        target_principal_ref AS principal_ref
    FROM normalized_security_events
    WHERE event_type = 'iam.role_granted'
      AND outcome = 'success'
      AND role_ref IN ('privileged-secret-reader', 'platform-admin')
),
reads AS (
    SELECT
        event_id AS read_event_id,
        event_time AS read_at,
        cloud_account_ref,
        environment,
        actor_ref AS principal_ref,
        resource_ref
    FROM normalized_security_events
    WHERE event_type = 'secret.read'
      AND outcome = 'allowed'
      AND resource_sensitivity = 'high'
)
SELECT
    g.grant_event_id,
    r.read_event_id,
    g.cloud_account_ref,
    g.environment,
    g.principal_ref,
    r.resource_ref,
    g.granted_at,
    r.read_at
FROM grants g
JOIN reads r
  ON g.cloud_account_ref = r.cloud_account_ref
 AND g.environment = r.environment
 AND g.principal_ref = r.principal_ref
WHERE r.read_at >= g.granted_at
  AND r.read_at <= g.granted_at + INTERVAL '15' MINUTE;
```

**Meaning:** a successful grant to P joins with a read by P in the same account/environment within 15 minutes after the grant. The query does not handle late events, duplicate source records, runtime watermarks, approved change context, severity, or suppression; those belong to runtime execution and operational policy.

### 9.1. If Multiple Overlapping Grants Exist

One read may match several grants for the same principal. If each match emits an alert, analysts receive multiple alerts for one behavior. Define a grouping/dedup strategy, such as one alert per `(account, principal, secret, risk episode)`, attaching all supporting grants. Dedup must not erase genuinely distinct chains of evidence.

### 9.2. If the Role Was Revoked Before the Read

The rule above **does not verify effective privilege at read time**. A role granted and then revoked before the read can still match within the window, even if the read succeeded via a separate permission. Accurately detecting "use of newly granted privilege" requires modeling role state, revoke events, trusted effective-permission evidence, and interleaved changes. Without that data, the alert must be interpreted as a **temporal association**, not proven causality.

## 10. Offline Python Algorithm Example to Understand Sequencing

The example below is intentionally simple and **processes only a normalized test event list**. It evaluates by sorted event-time without streaming watermarks, clock-skew correction, runtime state checkpoints, or production alert routing. Never use it as a production SIEM replacement.

```python
from datetime import datetime, timedelta, timezone
from collections import defaultdict


def parse_utc(timestamp: str) -> datetime:
    dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("event_time must include timezone")
    return dt.astimezone(timezone.utc)


def correlate_grant_then_read(events: list[dict]) -> list[dict]:
    window = timedelta(minutes=15)
    grants = defaultdict(list)
    alerts = []

    # Offline replay: sort by trusted event_time, not arrival order.
    ordered = sorted(
        events,
        key=lambda ev: (parse_utc(ev["event_time"]), ev["event_id"])
    )

    seen = set()
    for ev in ordered:
        event_id = ev["event_id"]
        if event_id in seen:
            continue  # Basic duplicate delivery protection.
        seen.add(event_id)

        typ = ev["event_type"]
        t = parse_utc(ev["event_time"])
        account = ev["cloud_account_ref"]
        env = ev["environment"]

        if typ == "iam.role_granted":
            if ev.get("outcome") != "success":
                continue
            if ev.get("role_ref") not in {
                "privileged-secret-reader",
                "platform-admin",
            }:
                continue

            principal = ev["target_principal_ref"]
            grants[(account, env, principal)].append((t, event_id))

        elif typ == "secret.read":
            if ev.get("outcome") != "allowed":
                continue
            if ev.get("resource_sensitivity") != "high":
                continue

            principal = ev["actor_ref"]
            key = (account, env, principal)

            for granted_at, grant_event_id in grants.get(key, []):
                if granted_at <= t <= granted_at + window:
                    alerts.append({
                        "rule_id": "DET-IAM-SECRET-001",
                        "grant_event_id": grant_event_id,
                        "read_event_id": event_id,
                        "account": account,
                        "environment": env,
                        "principal": principal,
                        "resource_ref": ev["resource_ref"],
                    })

    return alerts
```

**Intentional limitations:** this `grants` store has no TTL/state eviction, no alert-level dedup, no revoke handling, no source/schema verification, and can emit multiple matches for the same read. It works as a **reference model for testing logic**, not for direct deployment on unbounded production log streams.

### 10.1. Small Test Fixture

```python
sample = [
    {
        "event_id": "r1",
        "event_type": "secret.read",
        "event_time": "2026-01-15T10:08:00Z",
        "cloud_account_ref": "acct-prod-01",
        "environment": "production",
        "actor_ref": "svc-export-7",
        "resource_ref": "sensitive-test-secret",
        "resource_sensitivity": "high",
        "outcome": "allowed",
    },
    {
        "event_id": "g1",
        "event_type": "iam.role_granted",
        "event_time": "2026-01-15T10:02:00Z",
        "cloud_account_ref": "acct-prod-01",
        "environment": "production",
        "target_principal_ref": "svc-export-7",
        "role_ref": "privileged-secret-reader",
        "outcome": "success",
    },
]

alerts = correlate_grant_then_read(sample)
assert len(alerts) == 1
assert alerts[0]["grant_event_id"] == "g1"
assert alerts[0]["read_event_id"] == "r1"
```

In this fixture, `r1` appears **before** `g1` in the list to illustrate arrival order diverging from event-time. The offline function sorts chronologically and emits one alert. In real streaming, define a late-arrival policy rather than assuming all events are already present to sort.

### 10.2. Negative Tests to Add

- Read occurs **before** grant → no match.
- Read occurs **more than 15 minutes** after grant → no match.
- Different account or environment → no match.
- Same principal display name, different actual ID → no match.
- Unsuccessful grant or non-privileged role → no match.
- Denied read or non-sensitive resource → no match.
- Duplicate event ID → no duplicate alerts.
- Event missing required field → validation error/degraded, not silent defaults.
- Source event not yet arrived → insufficient source coverage, not negative proof.
- Revoke occurs between events → requires state modeling if the detection claim demands active privileges.

## 11. Another Use Case: Failed Logins Followed by Success

A common correlation rule detects multiple failed logins followed by a successful login. This may indicate credential guessing or a user mistyping a password several times before succeeding.

### 11.1. Illustrative Definition

> For the same account identity, if at least 8 authentication failures occur in a 5-minute sliding window, followed by a successful login within the next 3 minutes, emit an alert with IP/device context, identity risk level, and supporting evidence.

Questions to clarify:
- Is the "8 failures" window keyed by user ID or raw username string?
- Must the success come from the same source IP, or is same identity enough?
- Does an MFA/step-up challenge count as a complete login success?
- Which events does a disabled or locked-out user emit?
- Do client/IdP retries create multiple records per attempt?
- Do shared NAT IPs distort correlation?
- Are there authorized health checks or test identities?
- Are source events shipped to the SIEM across all regions/tenants?

### 11.2. Do Not Use Source IP Alone as Identity

A company may have hundreds of users behind one NAT; attackers can also rotate IPs. Correlating solely on IP merges distinct users' behavior, creating false positives. Keying on raw usernames suffers from rename and case-normalization issues. Use a system-verified identity ID, adding source context to aid analysis.

### 11.3. Thresholds Can Be Wrongly "Optimized"

Raising thresholds until alerts almost vanish cleans dashboards while raising false negatives. Setting thresholds too low causes alert fatigue. Select thresholds from threat models, test data, normal baselines, and risk levels; review them across versions and over time.

## 12. Multi-Tenant SaaS Use Case: Denied Access, Exports, and Data Flow

Suppose a SaaS platform has:
- `tenant-a` and `tenant-b`;
- user B legitimately authenticated in B;
- `doc-a` owned by tenant A;
- a document read/download API;
- queue, export worker, and object storage;
- application authorization logs, export events, gateway logs, and cloud storage audits.

### 12.1. Detection Hypothesis

> User B repeatedly attempts to access documents outside their permissions, followed by an export job or output download referencing the same cross-tenant object. This signals the need to check for object-level authorization bypass or uncontrolled async processing flows.

A **"download allowed"** event does not prove a violation by itself. Confirming cross-tenant access requires **trusted ownership mapping** or business-layer authorization decision audit records. Resources may be legitimately shared by policy; reconcile share grants and their validity at access time.

### 12.2. An Event Flow to Correlate

```mermaid
sequenceDiagram
    participant B as User B
    participant API as Document API
    participant Q as Export Queue
    participant W as Export Worker
    participant S as Object Storage
    participant D as Detector
    participant SOC as Security Operations

    B->>API: Request doc-a (B not owner A)
    API-->>D: authz.denied + actor + doc-a
    B->>API: Request export doc-a
    API->>Q: job-id + trusted context
    API-->>D: export.requested + job-id
    Q->>W: job
    W->>S: storage access
    W-->>D: export.completed + output ref
    S-->>D: service-principal object access
    D-->>D: Correlate identity, job, object, time
    D-->>SOC: Alert with event IDs and verifiable context
```

The diagram illustrates **an observable event sequence**, not an assertion that the system is flawed. A detector should not automatically notify user B as a response unless policy dictates; rule output is evidence/alerts for authorized responders. In practice, `export.completed` might be benign because the job filtered out unauthorized documents; inspect output and decisions in a safe context.

### 12.3. Correlation Keys

| Source | Proposed Join Key | Warning |
| --- | --- | --- |
| User session/API | Trusted principal ID, tenant, request ID | Never trust client-supplied tenant headers |
| Document access | Object ID, object owner tenant, policy version | Owner mapping must be time-valid |
| Export job | Job ID, requester, approved object scope | Never trust client-crafted job payloads |
| Worker | Job ID, workload identity, processing outcome | Worker identity is not end-user identity |
| Object storage | Cloud principal, object reference, request context | Storage logs often lack end-user identity |
| Detection engine | Normalized actor/tenant/job/resource relationships | Join only when mappings are trustworthy |

### 12.4. Claim Limits

A correlation rule helps the SOC spot anomalous sequences faster; it **does not replace authorization controls and regression tests**. If an API returns data across tenant boundaries, fix the root cause. Never rely on "the SIEM will alert" to excuse unauthorized access paths as acceptable defaults.

## 13. Enrichment: Turning Isolated Events into Context

Even accurate join keys can be noisy. **Context enrichment** adds relevant details for analysis.

### 13.1. Useful Enrichment Sources

- Asset criticality and data classification.
- Human/workload owner, team, and environment.
- Privileged role sensitivity.
- Change ticket, maintenance window, or approved deployment.
- Known automation/expected service behavior with an owner.
- Account posture and IdP MFA/context within scope.
- Resource ownership, allowed sharing, and policy effective dates.
- Prior detections/incident history, where lawful and authorized.
- Source pipeline health, lag, and data quality.
- Network destination classification where meaningful.

### 13.2. Enrichment Can Be Wrong or Stale

If the CMDB lists a service account under an old team, alerts may route to the wrong owner. If the change API is down, a rule might mark all activity "unapproved" or skip checks. Specify **fallbacks**, record context version/timestamp, and separate **missing enrichment** from **evidence of maliciousness**.

### 13.3. Do Not Turn Preliminary Signals into Certain Conclusions

For example, an event from an "unfamiliar" IP only raises priority; geo-IP can be wrong, and VPN/NAT skews results. Risk scoring must explain each factor's contribution, avoiding speculative labels like `attacker=true` without evidence.

## 14. Suppression, Dedup, and Alert Grouping

An accurate rule firing 1,000 equivalent alerts can cause the SOC to miss critical cases.

### 14.1. Distinguishing Three Mechanisms

| Mechanism | Purpose | Risk |
| --- | --- | --- |
| **Deduplication** | Drop duplicate events/alerts from delivery or replay | Wrongly merging independent behaviors |
| **Alert grouping** | Bundle related matches into one incident/case | Losing sequence details if IDs are dropped |
| **Suppression/exclusion** | Reduce alerts on approved behaviors | Hiding real behaviors if too broad or expired |

### 14.2. Suppression Requires Governance

A suppression record should include:
- Rule ID/version and scope;
- exact principal/resource/role;
- rationale, requester, and risk owner;
- start/end timestamps;
- evidence of legitimate activity;
- monitoring mechanism while suppression is active;
- review date and revocation conditions.

**Never set global, indefinite suppressions solely to cut alert counts.** If a workload routinely grants and uses sensitive privileges, prefer fixing privilege design or tailoring detection to business needs.

### 14.3. Preserve Raw Evidence for Investigation

After grouping, alerts should still contain:
- Event IDs from sources;
- timestamps and ordering;
- correlation keys;
- matched conditions and window;
- rule version;
- enrichment/suppression decisions;
- access-controlled links to underlying events.

Never dump secret values, request bodies, or full customer records into alerts just to make them look complete.

## 15. False Positives, False Negatives, and Detection Quality

### 15.1. Outcome Matrix

| Reality / Rule | Alert | No Alert |
| --- | --- | --- |
| Target behavior occurred | True positive (TP) | False negative (FN) |
| Target behavior did not occur | False positive (FP) | True negative (TN) |

Distinguish **rule condition match** from **confirmed malicious behavior**. A match may be logically sound yet reflect legitimate activity. Track:
- **Precision** = TP / (TP + FP): fraction of alerts true under evaluation ground truth.
- **Recall** = TP / (TP + FN): fraction of real target scenarios detected, given sufficient ground truth.
- **False positive rate** = FP / (FP + TN): requires a negative test set.
- **Time to detect**: from behavior occurrence to alert readiness.
- **Alert volume**, distinct entities affected, and analyst workload.

### 15.2. Do Not Compute Production Recall from Alert Counts

A SIEM does not know how many undetected behaviors occurred in reality, making true production FNs hard to determine. Measure **recall on labeled test suites / authorized attack simulations**, explicitly stating it is **controlled test recall**, not the detection rate over all real-world attacks.

### 15.3. Numeric Interpretation Example

Suppose an evaluation reviews 40 triaged alerts, finding 12 valid per the detection objective and 28 false positives. Precision on that **triaged set** is 12/40 = 30%. If 5 of the 40 alerts remain unreviewed, do not assign default labels to those 5 and count them as confirmed.

Conversely, a rule yielding only 2 alerts in a month—both accurate—does not prove high recall: a log source may be uncollected or thresholds set too high.

### 15.4. False Negatives from Data Quality

Missing source logs, broken parser schemas, skewed timestamps, or bad identity mappings can cause misses despite accurate logic. Manage **detection coverage** alongside **data source health**, rather than endlessly tweaking queries.

## 16. Designing a Correlation Rule Test Suite

Every rule needs a **fixture-based test suite** and, where feasible, **end-to-end verification** in an authorized environment.

### 16.1. Test Matrix for `DET-IAM-SECRET-001`

| Test ID | Input / Condition | Expected Outcome |
| --- | --- | --- |
| `P01` | Privileged grant then sensitive read 6 minutes later, same account/principal | Alert emitted |
| `P02` | Read arrives at SIEM before grant, valid event-time within allowed lateness | Alert emitted if engine supports per design |
| `N01` | Read occurs before grant | Sequence does not match |
| `N02` | Read 16 minutes after grant | Exceeds 15-minute window; no match |
| `N03` | Different principal or different account | No match |
| `N04` | Failed grant or non-sensitive role | No match |
| `N05` | Secret read denied | Does not match "allowed read" rule |
| `N06` | Non-sensitive resource | Does not match rule |
| `D01` | Duplicate delivery with identical event IDs | No duplicate alerts |
| `D02` | One read matches multiple grants | Grouped/deduped per policy, preserving all evidence |
| `T01` | Exactly at 15-minute boundary | Matches or not per pre-defined comparison |
| `T02` | Event arrives after allowed lateness | Handled per late-event policy; gap/reconciliation logged |
| `S01` | Missing required field `target_principal_ref` | Rejected/degraded, never blindly joined |
| `S02` | New event schema version | Parser/contract test flags or fails explicitly |
| `H01` | Data-access log source lost | Source health alert; rule coverage degraded |
| `E01` | Change-ticket enrichment unavailable | Alert marked `approval_unknown`, not auto-suppressed |
| `R01` | Replay same dataset across two runs | Deterministic output without policy-violating duplicate alerts |

### 16.2. Both Positive and Negative Tests Need Preconditions

Positive tests must prove both events actually carry the required fields/actor/role/resource. Negative tests must supply enough valid data that **only one condition differs**, showing reviewers exactly what prevented the match.

For example, if `N03` changes account, principal, and role all at once, you cannot tell which condition blocked the match. Include separate cases for:
- different account, same principal;
- same account, different principal;
- different environment;
- granting actor is not the reading actor.

### 16.3. Separate Boundary and Timestamp Tests

With a 15-minute maximum window and `<=`, a read at exactly 15 minutes matches; a fraction of a second past 15 minutes does not. When porting rules across engines, verify timestamp precision (milliseconds vs. seconds) and timezones to prevent behavior shifts.

### 16.4. Replay Tests Do Not Replace End-to-End Tests

Replaying into a function or query verifies rule logic. End-to-end tests emit authorized events at the cloud/IdP source and verify collector, parser, correlation, and SOC alert routing. Both are needed when claims cover operational detection, balanced against environment availability and impact.

### 16.5. Never Test with Real Accounts or Real Secrets

Emit **test-tagged synthetic events** or use authorized test identities/sandboxes. Never create real production privilege grants just to see an alert fire unless explicitly planned and authorized. When testing secret reads, use **dummy test secrets**, avoiding exposure of sensitive data.

## 17. Rule-as-Code and CI/CD

Correlation rules should be managed like code: versioned, reviewed, tested, promoted, and rolled back.

```mermaid
flowchart TD
    A["Threat hypothesis + requirement"] --> B["Rule DSL / query change"]
    B --> C["Schema + syntax validation"]
    C --> D["Positive / negative fixture tests"]
    D --> E["Out-of-order, duplicate, performance tests"]
    E --> F{"Policy / review passed?"}
    F -->|"No"| X["Fix rule / data / assumptions"]
    X --> B
    F -->|"Yes"| G["Deploy to staging SIEM"]
    G --> H["End-to-end canary + alert routing"]
    H --> I{"Coverage and results met?"}
    I -->|"No"| X
    I -->|"Yes"| J["Promote rule version"]
    J --> K["Monitor FP/FN signals, drift, alert health"]
    K --> A
```

### 17.1. What Should Gates Check?

- Rule has ID, owner, hypothesis, source requirements, and version.
- Event schema/field names validate against the active parser.
- Positive/negative/boundary tests pass.
- Late/out-of-order behavior is documented and tested.
- Duplicates/suppressions do not mask high-risk findings.
- Mandatory sources report coverage and pipeline health.
- Engine queries stay within cost/capacity budgets.
- Severity/runbook/alert routing are reviewed.
- Test deployments neither read nor expose raw sensitive data.
- Query/rule tested on the actual target engine and data model.
- If tests or collectors fail, status becomes `INCOMPLETE` or `BLOCK` per policy—never PASS.

### 17.2. Distinguishing Rule Testing Levels

| Level | Verifies | Does Not Self-Prove |
| --- | --- | --- |
| **Static lint** | Syntax/schema/required metadata | That detection logic is accurate |
| **Fixture replay** | Rule matches labeled cases | That cloud sources actually ship logs |
| **Staging SIEM run** | Query runs on engine and data model | That production scope matches staging |
| **End-to-end canary** | Source event reaches alert | That all real-world variants are caught |
| **Production health monitoring** | Rule is running, sources have data | That zero false negatives exist |
| **Authorized adversary emulation** | A threat scenario is recognized | Coverage across all attack variants |

### 17.3. Preventing Unauthorized Rule Modification

If a contributor can delete a correlation rule or raise thresholds to bypass detection without review, program trustworthiness collapses. Enforce branch protection, least privilege on the SIEM, peer review, change audits, rollback configs, and alerts when detectors are disabled.

## 18. Performance, Scale, and Cost of Correlation

Correlation may retain large state across accounts, principals, tenants, resources, and time.

### 18.1. High-Cardinality Joins

A rule tracking state per `(tenant, principal, document)` across millions of objects can consume huge memory. Ensure:
- Choose keys aligned with the detection objective.
- Bound scope and time windows.
- Evict state via TTL matching windows and late-arrival policies.
- Partition data and monitor key skew.
- Avoid cross-product joins lacking reliable keys.
- Use pre-aggregation where semantics hold.
- Set memory/latency caps and degraded alerts.
- Load-test at high volume with authorization, without disrupting production arbitrarily.

### 18.2. Event-Counting Rules Need Duplicate Protection

When collectors retry, identical events arrive twice. If a rule counts 8 login failures, 4 retried requests could count as 8 and trigger false alerts. Use reliable event IDs/normalization or semantic dedup; do not discard distinct genuine attempts simply because message text matches.

### 18.3. Hot Keys and Skew

A shared service principal or gateway can generate massive event counts, slowing one partition and inflating late arrivals. Monitor cardinality, lag, state size, and per-rule throughput; partitioning must not break join-key correctness.

### 18.4. Cost Optimization Must Not Drop Mandatory Events

Sampling or aggregation can suit high-volume telemetry, yet if a detection objective relies on every privilege change, randomly dropping events breaks sequences. Sampling policies must state explicit limits and data source requirements.

## 19. Rule Operations: From Alert to Triage

A useful alert gives analysts enough information to investigate without reverse-engineering the entire pipeline.

### 19.1. Minimum Alert Payload

- Rule ID/version, detection hypothesis, and severity/confidence.
- Correlation key: principal/account/environment/resource.
- Timeline: events A and B with event-time and ingest-time as needed.
- Source names and protected event IDs/raw references.
- Matched window and conditions.
- Enrichment: resource criticality, change approval context.
- Data health: whether sources had full coverage/acceptable lag.
- Applied exceptions/suppressions.
- Triage guidance, owner, and escalation path.
- Evidence to preserve and remaining unknowns.

### 19.2. Sample Triage Steps

1. Inspect event IDs/timestamps and verify matching account/principal.
2. Confirm the grant actually conferred effective privileges rather than failing.
3. Verify the secret read succeeded and check resource sensitivity.
4. Reconcile change tickets and approved admin sessions.
5. Check identity posture, ownership, network context, and subsequent activity.
6. Check for data gaps or mapping errors causing false positives.
7. Assess impact, containment, and escalation per runbook.
8. Record disposition: confirmed, benign authorized, false positive, inconclusive.
9. If malicious activity occurred, assign owner and follow incident/vulnerability processes.
10. Feed new patterns back into the rule regression suite.

### 19.3. Do Not Auto-Lock Principals on Unverified Correlations

Auto-response can fit certain high-confidence cases, yet requires a risk owner, approval, rollback capability, exclusions for critical operational accounts, and audit logging. False positives on service accounts can cause system-wide outages if permissions are locked automatically.

## 20. Assurance: Claim – Argument – Evidence

In **SECURITY_SECURITY_ASSURANCE**, detection engineering supplies evidence of **ability to observe and respond to a class of behavior**, not proof that the behavior itself can never occur.

### 20.1. Scoped Claim

> **CLM-DET-CORR-01:** Across the identified cloud accounts, event sources, and environments, correlation rule `DET-IAM-SECRET-001` detects the sequence of a privileged role grant followed by sensitive secret access within the defined window under tested conditions; the rule includes data-source health monitoring, alert routing, and change governance.

This claim does **not** assert that every IAM abuse is detected or that the organization faces zero compromise risk.

### 20.2. Argument Supporting the Claim

1. Risk/hypothesis clearly documented and mapped to requirements.
2. Data source inventory has owners, account/region scope, and schemas.
3. Actor/target mapping and correlation keys are trustworthy.
4. Event-time/window/late-event semantics are defined.
5. Positive/negative/boundary/duplicate tests are executed.
6. Rule runs on the deployed SIEM, not just in code simulation.
7. End-to-end canary or source-to-alert evidence exists within scope.
8. Source/data health is monitored; missing logs never become clean findings.
9. Enrichment, suppressions, and exceptions have reviews and expirations.
10. Alerts have runbooks, routing, triage, and audit trails.
11. Findings, limitations, and residual risks are disclosed transparently.
12. Rule changes follow CI/review/regression and release verification.

### 20.3. Evidence Matrix

| Evidence ID | Artifact | Supports | Limitation |
| --- | --- | --- | --- |
| `EV-CORR-01` | Threat scenario and detection hypothesis | Why the rule is needed | Does not prove effectiveness |
| `EV-CORR-02` | Source inventory and data contract | Expected sources/fields | May diverge at runtime |
| `EV-CORR-03` | Rule-as-code commit/version/review | Governed logic | Does not prove engine executes cleanly |
| `EV-CORR-04` | Schema + normalized event samples | Join fields exist | Does not prove all sources |
| `EV-CORR-05` | Positive/negative/boundary test run | Matches specific scenarios | Not representative of all real traffic |
| `EV-CORR-06` | Late/duplicate/replay tests | Engine handles edge data conditions | Depends on actual ops/lag |
| `EV-CORR-07` | SIEM deployment and runtime config | Rule version is active | Point-in-time snapshot only |
| `EV-CORR-08` | End-to-end synthetic/canary event + alert | Source-to-SOC path operates | One canary does not prove every event |
| `EV-CORR-09` | Source-health/lag/drop monitoring | Mechanism to catch coverage loss | Blind spots may still exist |
| `EV-CORR-10` | Alert triage/runbook and response history | Alerts have a handling workflow | Triage quality depends on staff/sources |
| `EV-CORR-11` | Exceptions/suppressions, expiry, approvals | Governed noise reduction | Can still mask real signals |
| `EV-CORR-12` | Findings/remediation/retest | Improvement loop executed | Does not guarantee all findings closed |

### 20.4. Assurance Record in YAML

```yaml
detection_correlation_assurance:
  claim_id: "CLM-DET-CORR-01"
  service: "SECURITY_SECURITY_ASSURANCE"
  detection_rule:
    id: "DET-IAM-SECRET-001"
    version: "<git-tag-or-commit>"
    owner: "<detection-owner>"
    hypothesis_ref: "<risk-and-threat-id>"
  scope:
    environment: "production"
    cloud_accounts: ["<account-inventory>"]
    regions: ["<evaluated-regions>"]
    exclusions: ["<not-evaluated-scope-and-reason>"]
  event_requirements:
    source_inventory_ref: "<sources-and-owners>"
    schemas_ref: "<normalized-data-contract>"
    identity_mapping_ref: "<trusted-identity-correlation>"
    pipeline_health_ref: "<lag-and-drop-metrics>"
  correlation:
    join_keys_ref: "<reviewed-logic>"
    window: "15m"
    time_basis: "event_time"
    lateness_policy_ref: "<lateness-and-replay-policy>"
    suppression_policy_ref: "<versioned-exceptions>"
  tests:
    fixtures_version: "<fixture-version>"
    positive_results_ref: "<test-run>"
    negative_results_ref: "<test-run>"
    boundary_and_late_results_ref: "<test-run>"
    replay_and_dedup_results_ref: "<test-run>"
    end_to_end_alert_ref: "<redacted-canary-evidence>"
  deployment:
    siem_environment_ref: "<engine-instance>"
    deployed_rule_version: "<verified-version>"
    routing_test_ref: "<case-and-runbook-check>"
    effective_at: "<UTC-timestamp>"
  operations:
    runbook_ref: "<approved-runbook>"
    monitoring_ref: "<rule-health-dashboard>"
    analyst_review_ref: "<triage-evidence>"
  findings:
    open: ["<finding-id>"]
    verified_fixed: ["<finding-id>"]
    approved_exceptions: ["<exception-id>"]
  assurance_decision:
    status: "<pass|block|needs-review|conditional>"
    reviewer: "<authorized-reviewer>"
    decided_at: "<UTC-timestamp>"
    limitations: ["<remaining-unknowns>"]
    residual_risk: "<risk-description>"
```

This is an **educational record template**, not a standard SIEM format and not already-generated evidence. References must point to real artifacts with timestamps, access controls, and appropriate integrity protections.

## 21. Traceability from Risk to Detector

```mermaid
flowchart LR
    R["Risk / threat scenario"] --> D["Detection objective"]
    D --> S["Required event sources"]
    S --> C["Schema + identity contract"]
    C --> RULE["Correlation rule + window"]
    RULE --> TEST["Positive / negative / late tests"]
    TEST --> E["Runtime alerts + evidence"]
    E --> F["Triage / finding / response"]
    F --> A["Assurance claim + residual risk"]
    A --> M["Drift / change-triggered revalidation"]
    M --> S
```

Never link a rule query directly to a security requirement and declare "requirement met." Reviewers must know **what the rule detects**, that events are real, which tests ran, which paths/regions lack coverage, and whether the SOC can receive and act on alerts.

## 22. Continuous Detection Engineering: Change and Drift

### 22.1. Changes Requiring Rule Revalidation

- New cloud account, region, tenant, or service.
- Renamed event/field or new schema version.
- Changes to Identity Provider or principal normalization.
- Enabling/disabling data-access audits or altering event selectors.
- Changes to pipelines, sinks, SIEM parsers, routes, or retention.
- Cloud/Kubernetes/workload identity migrations.
- Changes to role definitions, IAM policies, or resource sensitivity.
- Ingest timing shifts from network or collector changes.
- Changes to thresholds, windows, suppressions, or enrichments.
- Detection engine upgrades and query semantic updates.
- Newly discovered false positives or false negatives.
- Incidents exhibiting patterns missed by the rule.
- Changes to approval workflows or resource owners.

### 22.2. Detector Coverage Must Be Scoped

An organization may deploy a rule in the SIEM yet lack `secret.read` sources in one account or region. Mark **degraded coverage**—never report "rule healthy" simply because the job scheduler runs every minute.

### 22.3. Owners and Responsibilities

| Role | Primary Responsibility |
| --- | --- |
| **Detection engineer** | Hypotheses, logic, tests, versioning, tuning |
| **Source owner / cloud team** | Audit categories, event selectors, source health |
| **Data engineering / SIEM owner** | Ingestion, parsers, state, scale, access, deployment |
| **IAM / asset owner** | Identity mapping, role semantics, sensitive resources |
| **SOC analyst** | Triage, feedback, runbook execution, disposition |
| **Threat intelligence / security architect** | Threat scenarios and expected behaviors |
| **Privacy/data owner** | Data minimization, access, retention, tenant isolation |
| **Risk owner** | Approving exceptions and residual risk |
| **Assurance reviewer** | Evidence verification and claim boundaries |

One person may wear multiple hats, yet rule authors must not be allowed to unilaterally remove critical rules from production and self-accept the resulting risk without review.

## 23. Metrics for Governing Correlation Rules

| Metric | Question | Interpretation Warning |
| --- | --- | --- |
| **Required-source coverage** | Which accounts/tenants/regions have required event types? | Having a pipeline does not guarantee events exist |
| **Data freshness / ingestion lag** | How late do events arrive? | Event-time differs from processing-time |
| **Schema validation failures** | Which fields are missing or changed version? | Parser bugs can create FNs |
| **Rule evaluation success** | Does the engine run without errors? | A running job does not prove accurate matching |
| **Canary detection rate** | Do mandatory test scenarios emit alerts? | Represents only tested scenarios |
| **Alert precision on triaged set** | What fraction of confirmed alerts are accurate? | Evaluation sample may be biased |
| **Controlled scenario recall** | How much of the labeled suite is detected? | Do not extrapolate to production recall |
| **Time to detect (P50/P95)** | Latency from behavior to alert? | Must control for clock skew |
| **Duplicate alert ratio** | Does one behavior generate duplicate alerts? | Aggressive dedup can mask distinct events |
| **Suppression debt** | Which exceptions are broad, expired, or ownerless? | Disabling rules is not a fix |
| **State/compute cost** | Does the rule consume excessive resources? | Optimization must not drop mandatory events |
| **Missed-detection findings** | Which incidents should the rule have caught? | Requires source-level root-cause analysis |
| **Rule change lead time** | From hypothesis/fix to deployable tested rule? | Speed does not replace review |
| **Detection coverage gaps** | Which threat paths lack checks or data? | Zero alerts does not mean zero threats |

A dashboard showing "0 alerts" can be good news or a sign of **a disabled detector**, a lost source, or over-suppression. Always inspect alongside coverage, health, canaries, and test freshness.

## 24. Common Mistakes

| Anti-Pattern | Consequence | Improvement |
| --- | --- | --- |
| Joining on display email or workload name | Confuses actors, merges distinct identities | Trusted stable IDs and scope |
| Joining `grant.actor` with `read.actor` | Confuses granter with recipient | Separate actor from target principal |
| Omitting account/environment from keys | Joins across accounts/tenants | Composite keys |
| Relying solely on ingestion order | Misses sequences from late events | Event-time, watermark/replay policy |
| Tumbling windows for boundary-spanning bursts | Drops cross-window signals | Use sliding windows where needed |
| Counting duplicate events as new attempts | False positives and alert fatigue | Stable event IDs/dedup |
| Suppressing entire admin accounts | Hides real privilege misuse | Scoped/time-bound exceptions |
| Treating missing source as clean | Unobserved false negatives | Source-health checks and DEGRADED state |
| Treating HTTP 200 as authorization allowed | Misinterprets outcomes | Trusted business security events |
| Treating trace sampling as complete audit | Drops mandatory actions | Appropriate event sources |
| Using stale CMDB to confirm approvals | False triage | Versioned contextual enrichment |
| Complex queries without tests | Logic bugs or performance regressions | Fixtures and replay tests |
| Testing only positive cases | Misses false matches | Negative, boundary, duplicate tests |
| Failing to test on the target engine | DSL runs with unexpected semantics | Staging SIEM validation |
| Ignoring timezone/clock skew | Wrong ordering/timing joins | Timestamp contracts and sync |
| Retaining state without TTL | Memory/cost bloat, bad joins | Bounded state + monitoring |
| Too short TTL | Drops late events | Window + lateness policy |
| Putting tokens/raw data in alerts | Creates new data exposures | Redaction, protected event refs |
| Auto-blocking accounts from unverified alerts | Outages and locked critical accounts | Risk-based response controls |
| Green CI treated as production protection | Sources/routes/deploys may differ | E2E canary + runtime readback |
| Signed/versioned rule without runbook | Analysts unsure how to act | Triage path, owner, escalation |
| Closing missed-detection findings by raising thresholds | Increases false negatives | Root-cause analysis and retesting |
| Not checking change-ticket service health | Noise spikes during maintenance | Enrichment with fallback |
| Labeling everything "Critical" | SOC loses prioritization | Risk-based severity/confidence |

## 25. Correlation Rule Design and Verification Checklist

- [ ] Clear threat scenario, detection hypothesis, and security requirement.
- [ ] Rule ID/version/owner and environment/account/tenant scope defined.
- [ ] Required event types and data source owners assigned.
- [ ] Source audit verified to actually emit required events.
- [ ] Schema contract, required fields, and missing-field rules documented.
- [ ] Actor/target principal/resource mappings backed by trusted sources.
- [ ] Join/group keys include dimensions preventing cross-account/tenant joins.
- [ ] Event-time vs. ingest-time and timezone semantics clearly defined.
- [ ] Windows, ordering, boundary conditions, and late-arrival policies recorded.
- [ ] Dedup, grouping, and state TTL designed.
- [ ] Enrichment, source-outage fallbacks, and context versioning described.
- [ ] Suppressions/exclusions have owners, rationale, scope, and expiry.
- [ ] Severity/confidence tied to risk and never replace confirmation.
- [ ] Alert payload contains event IDs, rule version, timeline, and match reason.
- [ ] Alerts exclude unnecessary tokens, secrets, or customer data.
- [ ] Positive tests exist with valid preconditions.
- [ ] Negative tests cover differing principal/account/resource/order/window.
- [ ] Boundary tests cover 0 minutes, 15 minutes, and expired windows.
- [ ] Duplicate delivery/replay/out-of-order events tested.
- [ ] Parser/schema version changes tested.
- [ ] Mandatory source loss or delay tested.
- [ ] Rule tested on target SIEM/engine, not only hypothetical DSL.
- [ ] End-to-end canary or equivalent verified alert routing.
- [ ] Query/state throughput and latency meet scope requirements.
- [ ] Detection rule-as-code has review, protected deployment, and rollback.
- [ ] SOC runbook, escalation, and response safeguards in place.
- [ ] `FALSE_POSITIVE`, `INCONCLUSIVE`, and `MISSING_SOURCE` states distinguished.
- [ ] Recall evaluated on labeled test suites, not overstated as production recall.
- [ ] Source health, canaries, and suppression debt monitored continuously.
- [ ] Findings have owners, remediation, and retest evidence.
- [ ] Assurance claims cite exact rule version, data, timeframe, and scope.
- [ ] Revalidation triggers defined for cloud, IAM, parser, or engine changes.

## 26. Applied Scenarios

### Scenario A — Confusing Granter and Grantee

Grant event has `actor_ref=admin-1`, `target_principal_ref=service-7`; secret read has `actor_ref=service-7`. The rule joins on `grant.actor_ref = read.actor_ref`. Why is there no alert?

**Wrong join key.** The rule must match the **granted** principal to the principal **exercising** the privilege, in the same account/environment. Include fixtures distinguishing both roles.

### Scenario B — Out-of-Order Events

Grant happens at 10:02 yet ingests at 10:09; read happens at 10:08 and ingests at 10:08:15. The rule processes by arrival order and ignores it. Can we conclude the sequence did not happen?

**No.** Requires event-time semantics, late/out-of-order handling, and late-data testing. Emit delayed alerts or run reconciliation per risk policy.

### Scenario C — Same Principal Name Across Two Cloud Accounts

Both accounts have a service identity displayed as `export-worker`; account A receives the grant, account B reads the secret. The rule joins solely on identity name and flags one sequence. What is wrong?

**False correlation.** Join on stable principal ID plus cloud-account scope, and test identical display names across distinct accounts.

### Scenario D — 5 Login Failures Spanning a Window Boundary

Three login failures occur from 10:04–10:05 and three from 10:05–10:06. A 5-minute tumbling rule misses them despite six failures in two minutes. Is this a platform bug?

**Not necessarily.** It is a consequence of window definition. If the detection objective requires catching any 5-minute rolling span, use a sliding window or equivalent logic.

### Scenario E — Collector Forwards Events Twice

Four login attempts are forwarded twice, generating eight records and crossing the threshold. Were there eight real attempts?

**Not confirmed.** Check stable event IDs/attempt IDs, retries, and dedup. Never drop all rows with identical message text since multiple real attempts can look alike.

### Scenario F — Change Ticket API Outage

A rule alerts only if enrichment returns `change_approved=false`. When the change API times out, the rule emits no alerts. Should this count as no suspicious activity?

**No.** Missing enrichment differs from an existing approval. Implement fallback/degraded states or alert with approval unknown based on risk.

### Scenario G — Rule Produces Zero Alerts in a New Account

A new cloud account lacks data-access audits enabled, while the SIEM rule scheduler runs normally. The dashboard shows `0 alerts`. Is the detector operating fully?

**No.** A mandatory source is missing, so coverage is degraded. Require asset inventory, source canaries, and per-account/region verification.

### Scenario H — Alert Has Two Event IDs Without Source Timestamps

Analysts cannot verify whether the events occurred in order within 15 minutes. Does the alert carry enough evidence?

**Insufficient.** Include event-time, ingestion context, join keys, matched conditions, and rule version for reviewability. If timestamps are untrustworthy, document the limit.

### Scenario I — Rule Alerts on Grant → Revoke → Read

An identity receives a role, the role is revoked, and then a read succeeds via another authorized identity. The rule links grant and read purely by time, misleadingly suggesting the new role was used. How to fix?

Model **permission state**, revoke/assume-role mappings, and effective permissions—or narrow the rule's claim to **temporal association** rather than proven causality. Tests must cover grant→revoke→read.

### Scenario J — 100% Unit Fixtures Pass While Production Is Silent

All logic unit tests are green, yet the production parser renamed `target_principal_ref`. Can we conclude detection readiness is met?

**No.** Unit fixtures do not prove pipeline/engine behavior. Require schema contract tests, runtime readback, and end-to-end canaries.

### Scenario K — Indefinite Suppression

Operations suppresses all actions by a service account due to noisy alerts; later, that account is used to read secrets against policy. Why did the detector miss it?

Overly broad suppression masked the signal. Scope suppressions by resource, window, owner, and expiry, and alert on anomalous baseline deviations even for privileged service accounts.

### Scenario L — Resource-Exhausting Query

A rule joins hundreds of millions of events by principal name without account scope, slowing the SIEM and dropping evaluations. Should we raise quotas indefinitely?

**No.** Optimize join keys, filtering, bounded windows/state, partitioning, pre-aggregation, and monitor query health. Failed queries constitute a coverage gap.

### Scenario M — "Missing Audit Event" Treated as Unauthorized Access

A rule alerts when a secret read lacks an authorization audit within 1 minute. However, the audit stream occasionally takes 3 minutes to arrive. Can unauthorized access be confirmed?

**No.** Only event absence within the chosen bound is confirmed—potentially due to delay. Check source health, watermarks/allowed lateness, and gather additional authorization evidence.

### Scenario N — Auto-Disabling Accounts from Detections

A correlation rule has notable false positives, yet the team proposes auto-locking every matching privileged principal. Is that safe?

**Do not automate.** Requires risk review, confidence, blast radius assessment, owner/approval, exclusions for critical operational accounts, and rollback. Triage fits better initially.

### Scenario O — Secret Read Without Secret Content in Output

A read audit event shows `outcome=allowed`. The SOC concludes exfiltration occurred. Is that conclusion supported?

**Not yet.** The event shows access or an operation succeeded per source semantics, not that data left the organization. Gather additional telemetry/dataflow evidence without capturing real secrets beyond authorization.

### Scenario P — Migrating a Rule from Engine A to Engine B

The same YAML rule is ported to another engine with different window boundaries and late-arrival semantics. Can both versions be treated as equivalent because they share a name?

**No.** Require translation verification, fixture replay, boundary/late tests, performance tests, and end-to-end validation on engine B. Rule ID/version must reflect semantic shifts.

## 27. Conclusion

A **correlation rule** links events, identities, resources, and time to detect meaningful behaviors that single logs cannot expose alone. Correlation may rely on thresholds, distinct counts, sequences, multi-source joins, state transitions, or absences; each requires **trustworthy join keys, complete source data, clear time semantics, duplicate/late-event handling, and appropriate risk context**.

An effective rule must be governed like a verifiable control: explicit detection hypothesis; owned event schemas and source inventories; rule-as-code; positive, negative, boundary, and replay tests; SIEM end-to-end canaries; evidence-backed alert payloads; expiring suppressions; SOC runbooks; and performance/data-health monitoring. When sources drop or rules fail, declare **DEGRADED/INCONCLUSIVE** openly—never treat silence as safety.

In **SECURITY_SECURITY_ASSURANCE**, correlation rules support **detection and investigation**, never replacing preventive controls like least privilege, authorization, network isolation, or secret protection. Assurance conclusions must specify exact rule versions, data sources, environments, timeframes, test suites, and residual risks.

**A trustworthy correlation rule is not the one firing the most alerts, but the one linking the right evidence, catching committed scenarios within a defined scope, and explaining both its findings and its limits as the system evolves.**
