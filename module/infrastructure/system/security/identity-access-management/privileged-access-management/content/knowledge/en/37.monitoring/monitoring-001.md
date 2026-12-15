# Privileged access dashboard

## 1. What decisions is a privileged access dashboard used to make?

A privileged access dashboard is a console that aggregates the status of privileged entitlements, usage activity, and the health of PAM controls. A useful dashboard helps operators answer quickly: who holds or is using elevated privileges, on which resources, for what purpose, through which mechanism, and whether anything requires immediate action.

Within the scope of PAM, the monitored subjects are not limited to human administrator accounts. They should include service accounts, workloads, SSH keys, application credentials, cloud identities, and access paths that can grant or use elevated privileges. The exact list depends on the organization's inventory and deployment scope.

A dashboard is not a replacement for the vault, entitlement granting system, session recording mechanism, or audit records. It is an observation layer and a guide pointing to the evidence in those systems. A tile displaying "MFA passed" is meaningful only when viewers know whether it refers to a configured policy, an actual authentication event, or all access paths that have been verified.

An opening example:

> The SOC sees three active privileged sessions in the production environment. Two sessions have approved requests and valid expiration times. The remaining session uses an emergency account, lacks an incident ID, and the target log source has stopped sending data. The dashboard must highlight both the privilege usage issue and the lack of sufficient data to conclude how that session unfolded.

If it only displays "3 active sessions" or turns everything green because there are no new alerts, the dashboard does not yet help operators make the right decisions.

After this lesson, learners should be able to:

- Identify dashboard users and the decisions each group needs to make.
- Design display areas for inventory, least privilege, JIT/JEA, vault, credentials, sessions, and alerts.
- Define metrics with clear denominators, time windows, scopes, and data sources.
- Distinguish proven secure state from missing-data conditions.
- Design controlled drill-downs and links to evidence.
- Use an operational scenario to test a dashboard from detection through remediation verification.

## 2. Start from viewers and the decisions they must make

Do not put every metric on the same screen and ask everyone to figure out its meaning on their own. Different groups have different questions and viewing permissions.

| Viewer | Key question | Priority information | Next action |
| --- | --- | --- | --- |
| SOC or operations on-call | Is there privileged activity requiring immediate action? | Risky sessions, break-glass, out-of-band access, interrupted data | Open investigation, cross-check request, contact responsible person |
| PAM team | Which controls are broken or lacking coverage? | Failed rotations, overdue credentials, failing connectors, failed privilege revocations | Fix integrations, clear backlog, re-verify |
| System owner | Do my resources have excess privileges or unresolved exceptions? | Standing privileges, missing owners, expiring exceptions | Review and request privilege reduction |
| Security management | How are risk and control quality changing? | Trends with denominators, uncovered critical resources, backlog age | Prioritize resources and track commitments |
| Auditor | What evidence supports a compliance conclusion? | Scope, point in time, policy version, approval chain, evidence source | Retrieve records by granted entitlement |

These views may use the same data model without necessarily displaying the same level of detail. For example, management needs to know the percentage of sessions with valid recording evidence; that does not mean they need permission to play back all session recordings.

An initial design can separate three view modes:

1. **Live monitoring:** prioritizes sessions, active entitlement grants, alerts, and data source health.
2. **Control posture:** prioritizes PAM coverage, long-lived standing privileges, rotation, owners, and exceptions.
3. **Periodic evidence:** prioritizes snapshots, reporting period scope, traceability, and metric reproducibility.

It must be clearly stated which views update near real time and which are snapshot-based. Never place figures from two different points in time side by side without timestamps.

## 3. Scope boundaries and mandatory filters

A dashboard needs a clear scope right at the top of the page. A metric like "98% managed" has no value without knowing which environments or identity types it includes.

The basic set of filters includes:

- Environment: production, staging, development.
- Owning unit, application, service, or resource group.
- Principal type: human, service account, workload.
- Resource criticality level.
- Access channel: gateway-brokered session, SSH, API, cloud mechanism, or other inventoried channels.
- Privilege type: standing privilege, time-bound granted privilege, emergency privilege.
- Time window and display time zone.

Filters must apply consistently to metric cards, charts, detail tables, and exports. If a component is unaffected by a filter, state that explicitly on the component itself. When drilling down from a chart to details, preserve the filter context so viewers do not investigate the wrong environment.

Two scopes must be distinguished:

**Observed scope** is the set of objects that have data present in the analytics system.

**Expected scope** is the set of objects that must be managed or monitored according to inventory and policy.

These two sets can differ. If the inventory contains only 80 out of 100 actual privileged accounts, fully managing all 80 known accounts does not prove all 100 accounts are covered. Therefore, the dashboard needs to show the inventory reconciliation date, discovery source, and count of unclassified objects.

## 4. Dashboard layout in action order

A layout can start from data trustworthiness, then move from actionable situations to long-term trends.

```text
+---------------------------------------------------------------------+
| Scope: Production / Payment Group | Time | Timezone                 |
| Data: degraded | Vault until 09:58 | SSH target until 09:43 | Srcs  |
+---------------------------------------------------------------------+
| Action needed: 1 break-glass missing record | 2 unconfirmed revokes |
+---------------------------------------------------------------------+
| Open sessions | Active JIT grants | Overdue rotation | Exposed res. |
|       3       |         8         |        4         |      5       |
+----------------------------------+----------------------------------+
| Sessions & grants to investigate | Control coverage by resource     |
+----------------------------------+----------------------------------+
| Standing / unused privileges     | Vault & credential lifecycle     |
+----------------------------------+----------------------------------+
| Exceptions, owners, due dates    | Trends & periodic evidence       |
+---------------------------------------------------------------------+
```

Key points to note in this layout:

- Data status is placed in a prominent location, not hidden in a configuration page.
- The action-needed area shows impact severity, assignee, and issue age.
- Open session counts include confirmation timestamps, not just raw counts.
- Ratios link to their denominators and lists of non-compliant objects.
- Trends are accompanied by information on scope changes or policy changes.

Do not rely on color alone to convey meaning. Labels such as "Missing data", "Violation", "Valid exception", and "Compliant" help viewers distinguish conditions with different meanings.

## 5. Core information groups

### 5.1. Inventory and PAM coverage

This group answers: does the organization know which principals, accounts, and resources have elevated privileges, and how many in-scope objects have been brought under appropriate controls?

Useful fields include discovered accounts, accounts with owners, objects evaluated as in scope, managed objects, unmanaged objects, and objects with undetermined status.

Do not equate "has a record in the vault" with "fully protected." An account may have its credentials stored in the vault yet still be used directly, have broken rotation, or have another unobserved access path on the target account.

Coverage should be broken down by individual control, such as:

- Credential management.
- Policy-based entitlement granting.
- Confirmed privilege revocation.
- Activity or session recording.
- Valid owner and exception record.
- Fresh enough data for evaluation.

### 5.2. Least privilege and standing privileges

Display the number of principals with standing administrative privileges, privileges with no evidence of use for a long time, privileges without owners, and privileges exceeding approved profiles.

"No usage observed" is only a signal for review. If telemetry sources do not cover all access channels or the observation window is too short, the dashboard must indicate that limitation. Do not automatically infer that a privilege can be safely deleted.

A review list should include principal, resource, entitlement, grant source, grant date, most recent observed usage, data coverage, and the owner responsible for deciding.

### 5.3. JIT/JEA and privilege validity

For temporary grants, both the workflow and the enforcement outcome must be observed:

- Request approved but not yet granted.
- Privilege granted and still within validity period.
- Privilege expired without confirmation of successful revocation.
- Actual scope differs from approved scope.
- Session or activity cannot be linked to a grant.

JIT focuses on when and how long a privilege is held. JEA focuses on the scope of allowed operations. A dashboard may show that a privilege is time-bound, yet still require other data to confirm the user can perform only the approved set of operations.

### 5.4. Vault and credential lifecycle

Track credential checkout or issuance status, upcoming rotations, failed rotations, last verified credential check, and discrepancies between vault state and target system state.

Distinguish between:

- A rotation was initiated.
- A rotation was reported as successful.
- The new credential was verified on the target system per procedure.
- Dependent applications successfully used the credential after the change.

Depending on architecture, not every step has telemetry. The dashboard must state the available evidence explicitly instead of collapsing everything into a single "rotation OK" label.

### 5.5. Sessions, activity, and evidence

Track active sessions, duration, actual initiator, account used, target resource, access channel, associated request, and evidence completeness.

For workloads using APIs or short-lived secrets, an "interactive session" may not exist. In such cases, model credential issuances, API calls, or privilege validity intervals appropriately. Do not force every access pattern into an SSH/RDP session table.

Session recording metrics need to distinguish "recording required by config", "recording-started event received", "artifact exists", and "artifact retrievable per permissions". These states are not interchangeable.

### 5.6. Break-glass and exceptions

Display emergency account usages, reasons, responsible persons, affected resources, post-use review deadlines, and credential rotation or privilege revocation status if required by procedure.

An approved exception does not eliminate exposure. The dashboard should display separately:

- Control meets requirements.
- Active approved exception exists.
- Exception expired or missing documentation.
- Insufficient data to evaluate.

This prevents viewers from mistaking a large set of accepted exceptions for a state where controls are fully implemented.

## 6. Metric definition contract

Every key metric needs an auditable and reproducible definition. A short metric name on the dashboard can expand to show its detailed description.

A metric contract should contain:

| Attribute | Content to define |
| --- | --- |
| Code and purpose | Which decision the metric supports |
| Counting unit | Principal, account, resource, session, or execution |
| Numerator | Specific condition to count as compliant |
| Denominator | Set of objects subject to evaluation |
| Time | Point-in-time snapshot or activity within a window |
| Exclusion rules | Out-of-scope objects and rationale |
| Unknown handling | Whether missing data counts as compliant or not |
| Source data | Which source proves each condition |
| Freshness | Freshness criteria for sources and evaluation timestamp |
| Version | Version of the definition, policy, and scope set |

Examples of metrics that can be used:

| Metric | Illustrative definition | What to avoid |
| --- | --- | --- |
| Credential management coverage | Eligible accounts confirmed as managed / total eligible accounts | Using total accounts visible in the vault as the denominator |
| Owner coverage | Objects with a valid owner / total objects requiring an owner | Counting non-empty owner fields that are no longer valid |
| Timely privilege revocation | Due grants confirmed revoked on time / total grants due in the period | Counting revocation requests as revocation outcomes |
| Complete session evidence | Ended sessions requiring recording with evidence meeting criteria / total ended sessions requiring recording in the period | Including open sessions whose artifacts are not yet due for completion |
| Timely rotation | Due objects with compliant result per policy / total due objects in the period | Confusing retry counts with processed objects |
| Backlog age | Time from when an issue was confirmed until now or until resolved | Showing only counts while omitting age and impact severity |

The definitions in the table are design templates. Implementation teams must confirm compliance conditions, deadlines, and evidence sources according to actual policy.

### 6.1. Example of ratios with undetermined status

Suppose a snapshot at 10:00 has 100 accounts in scope for credential management:

- 80 accounts confirmed compliant.
- 12 accounts confirmed non-compliant.
- 8 accounts cannot be evaluated due to lack of sufficiently fresh data.

The dashboard can display:

```text
Confirmed compliant: 80/100 = 80%
Non-compliant:       12/100 = 12%
Undetermined:         8/100 = 8%
Compliance rate among evaluated set: 80/92 ≈ 87.0%
```

The 87.0% rate describes only the evaluated set. Using it as the headline number while hiding the 8 undetermined objects can cause viewers to overestimate actual coverage.

When the denominator is 0, display "No objects in scope" or "N/A" per definition. Do not display 100% because the calculation had no objects to evaluate.

### 6.2. Snapshots vs. windowed metrics

"Administrative privileges existing at 10:00" is a snapshot. "Number of privilege grants in 24 hours" is an event stream. One person granted privileges five times in a day may still be just one principal in the current snapshot.

Name the units accurately, for example:

- "Principals currently holding elevated privileges."
- "Privileged accounts."
- "JIT privilege grants."
- "Ended sessions."
- "In-scope resources."

Do not add these numbers together into a meaningless "privileged access" total.

## 7. Required data and relationships

A PAM dashboard typically needs to combine data from inventory, authentication, approval, entitlement granting, vault, access targets, and incident management. Correlation must rely on stable identifiers, not merely display-name strings.

A minimal model can include:

| Entity | Identifier example | Role |
| --- | --- | --- |
| Principal | principal_id | Human or workload actually initiating activity |
| Account used | account_id | Admin account, service account, or target identity |
| Resource | resource_id | Server, database, tenant, or sensitive resource |
| Entitlement | entitlement_id | Permission group, role, or granted operation set |
| Request | request_id | Purpose, approver, scope, and duration |
| Grant | grant_id | Grant outcome along with validity period |
| Session or activity | session_id or activity_id | Actual privilege usage |
| Event | source_id + event_id | Source record requiring deduplication |
| Evidence | evidence_ref | Reference to access-controlled records |

For shared accounts, keep both the actual principal and the account used. If logs show only the `admin` account, the dashboard must not automatically attribute actions to a human simply because that person has an open request.

An illustrative normalized event:

```json
{
  "source_id": "pam-gateway-prod-a",
  "event_id": "evt-00821",
  "event_type": "privileged_session_started",
  "occurred_at": "2026-01-15T09:52:00Z",
  "ingested_at": "2026-01-15T09:52:04Z",
  "principal_id": "person-024",
  "account_id": "account-db-admin-07",
  "resource_id": "db-payment-prod-02",
  "request_id": "request-017",
  "grant_id": "grant-091",
  "session_id": "session-044",
  "access_channel": "brokered_database",
  "policy_version": "pam-policy-v7",
  "evidence_ref": "evidence/session-044/start"
}
```

This is an illustrative schema for the analytics model, not an API contract for a specific product. Do not include passwords, private keys, tokens, or secret values in events.

A desirable linkage chain is:

```mermaid
flowchart LR
    R[Request and approval] --> G[Grant]
    P[Actual principal] --> G
    G --> S[Session or activity]
    A[Target account and resource] --> S
    S --> E[Source evidence]
    E --> D[Role-scoped dashboard]
    H[Data health and coverage] --> D
```

When linkage fails, preserve the "unlinked" state for investigation. Do not fabricate high-confidence matches based solely on two events occurring close together in time.

## 8. Pipeline from source data to display tiles

An analytics pipeline can be divided into steps:

1. Ingest events and snapshots from identified sources.
2. Normalize timestamps, result codes, principal types, and resource identifiers.
3. Deduplicate by source key; retain enough metadata to trace back to the raw record.
4. Enrich with owner, environment, criticality, and active policy.
5. Correlate requests, grants, sessions, and evidence.
6. Compute point-in-time states or aggregate over windows.
7. Publish metrics along with data timestamps and quality status.

Raw data, normalized data, and aggregated results serve different purposes. Aggregation helps dashboards load quickly; investigative evidence must still trace back to source data per retention policy.

### 8.1. Occurrence time vs. ingestion time

`occurred_at` describes when the event happened at the source. `ingested_at` describes when the pipeline received the event. Differences between the two can be caused by network paths, queues, or source clock skew.

If a session ended at 09:55 but the session-close event arrives at 10:10, a dashboard at 10:00 may still show the session as open. There must be a mechanism to recompute results when late events arrive and explicitly display data freshness. Do not simply subtract session-close events from session-open events within the same short window: a session may have started before that window.

For active states, reconstruct the lifecycle by session identifier and reconcile against snapshots or appropriate heartbeats. If target status is not received, use the label "unconfirmed active" instead of concluding with certainty that the session is still open.

### 8.2. Duplicate, out-of-order, and missing data

Connectors may re-send the same event. A rotation retry can generate multiple events for the same object. Therefore:

- Received event count is not business activity count.
- Attempt count is not count of successfully processed objects.
- A later-arriving event does not always describe a newer state.
- Absence of failure events does not prove a control is working.

Deduplication rules must be defined per source. Use `event_id` alone only if that ID is unique within a known scope; if it is unique only per connector, combine it with `source_id`.

### 8.3. Historical state

Owners, criticality, and entitlements can change. To reproduce a prior period's report, you need the attributes that were effective at evaluation time.

For example, an account changing owners today does not mean all activities last month were the responsibility of the new owner. Dashboards for historical investigation should clearly show the owner at the time of activity and the current owner if both are useful.

## 9. Example metric calculation from a normalized snapshot

Suppose the analytics system has a `pam_account_snapshot` table, with one row per account in a completed snapshot. Fields include:

```text
snapshot_id
account_id
environment
in_scope
management_state     -- managed | unmanaged | unknown
owner_state          -- valid | missing | unknown
credential_state     -- within_policy | overdue | unknown
```

The SQL query below illustrates keeping unknown separate. The `:snapshot_id` parameter is passed by the application using a binding mechanism appropriate for the platform.

```sql
SELECT
    COUNT(*) AS in_scope_accounts,
    SUM(CASE WHEN management_state = 'managed' THEN 1 ELSE 0 END)
        AS confirmed_managed,
    SUM(CASE WHEN management_state = 'unmanaged' THEN 1 ELSE 0 END)
        AS confirmed_unmanaged,
    SUM(CASE WHEN management_state = 'unknown' THEN 1 ELSE 0 END)
        AS unknown_accounts,
    100.0 * SUM(
        CASE WHEN management_state = 'managed' THEN 1 ELSE 0 END
    ) / NULLIF(COUNT(*), 0) AS confirmed_managed_pct
FROM pam_account_snapshot
WHERE snapshot_id = :snapshot_id
  AND environment = 'production'
  AND in_scope = TRUE;
```

This example assumes the table has only three valid status values and a uniqueness constraint on `(snapshot_id, account_id)`. If those cannot be guaranteed, address data quality before trusting the counts.

Do not join the accounts table directly with all session events and run `COUNT(*)` to count accounts. An account with ten sessions will produce ten rows after the join and inflate the denominator. Aggregate at the account unit first, use distinct identifier sets, or choose an appropriate query model.

Similarly, to find expired grants without confirmed revocation, the analytics model needs reconciled lifecycle state, not just an expiration event:

```text
grant_id: grant-091
expires_at: 10:00
revocation_requested_at: 10:00
revocation_confirmed_at: null
target_observation_state: stale
evaluation: revocation unconfirmed; target reconciliation required
```

This data is insufficient to prove the privilege definitely remains on the target, yet it is sufficient to show the organization lacks evidence that the revocation control completed.

## 10. Data health is part of security posture

A PAM dashboard must indicate when it lacks visibility itself.

Information to track per source includes:

- Most recent data arrival and processing watermark.
- Lag from occurrence to ingestion.
- Connector status and most recent snapshot sync.
- Count of events rejected, quarantined, or failing normalization.
- Rate of unmapped principals, accounts, or resources.
- Count of events unlinked to a request, grant, or session.
- Scope of resources covered by that source.

Do not infer a lost connection solely from the absence of new business events. An idle system can be completely normal. Liveness signals should rely on heartbeats, polls, or appropriate checks, while also verifying that the data ingestion process is actually making progress.

A status model can be:

| Status | Display meaning |
| --- | --- |
| Sufficient data per criteria | Source and scope meet metric calculation criteria |
| Degraded | Part of data is delayed, failing, or missing; results have limitations |
| Insufficient usable data | Cannot yet evaluate controls in this scope |
| Out of scope | Object does not fall within published evaluation criteria |

The freshness threshold for considering data usable must be set per source type and operational need. Live session management figures require different freshness than daily inventory reports.

When a source is delayed, a reasonable design can retain the latest value while tagging its timestamp and degraded status. Do not hold an old number and display it as newly confirmed.

## 11. From dashboard to investigation and remediation

Each notable row should let authorized viewers move from overview to specific context.

A drill-down flow can be:

```text
Card: 2 unconfirmed revocations
  → List of grants matching the exact scope and timestamp
  → Grant details: request, principal, resource, privilege deadline
  → Timeline: approval → grant → usage → revocation request → response
  → Evidence references and remediation record
  → Post-remediation verification result
```

Detail pages need to distinguish source facts from analytics rule conclusions. For example:

- Fact: target has not responded with revocation confirmation.
- Fact: target connector is delayed by ten minutes.
- Conclusion: no evidence yet that the privilege has been revoked.
- Investigative action: reconcile privilege state via an authorized channel.

Do not change the conclusion to "compromised account" without corresponding evidence.

A dashboard may integrate ticket creation or runbook links. If it includes functions to terminate sessions, lock accounts, or revoke privileges, those are system-modifying operations and must go through a separate control plane with authentication, authorization, policy conditions, result verification, and audit. Permission to view the dashboard does not automatically grant permission to perform these actions.

An "acknowledged" status only indicates that an assignee has taken ownership. A "closed alert" status does not by itself prove the issue on the target has been remediated. Remediation ticket state and technical control state must be stored separately.

## 12. Illustrative scenario: break-glass session and delayed log source

Suppose the scope is production payment resources. At 10:00, the dashboard shows:

| Signal | Value |
| --- | --- |
| Recorded interactive sessions | 3 |
| Sessions using an emergency account | 1 |
| Incident record linked to emergency usage | None yet |
| Gateway source | Updated through 09:59 |
| Audit source from target database | Updated through 09:43 |
| Emergency session recording status | Start event present; final artifact not yet due for check |

The appropriate reading is:

1. There is gateway evidence recording emergency account usage.
2. There is no linked incident record per monitoring criteria yet.
3. Target audit data since 09:43 is insufficient to conclude all actions taken.
4. The session has not ended, so do not flag the final artifact as missing merely because it has not appeared yet.
5. Both emergency usage verification and visibility restoration need action.

The on-call operator opens the details and sees the principal, resource, start time, session ID, applicable break-glass procedure, and owner. After checking with the responsible person, a valid incident record is linked. The dashboard retains the history "missing link at 10:00" and records the timestamp when it was added; it does not rewrite history as if the record had always been present.

When the connector recovers, late-arriving events are linked into the timeline. If an action outside the permitted remediation scope is discovered, that is a signal for further investigation. If all operations are appropriate, the review outcome can be recorded while still keeping the data freshness outage in operational records.

After the session ends, post-session review confirms the evidence, privilege revocation, and credential rotation if required by policy. The dashboard transitions each control to compliant only when corresponding supporting data arrives.

This scenario shows that a single metric is not enough. Identity, purpose, privilege validity, activity, evidence, and data quality must be combined.

## 13. Access control and protecting information on the dashboard

A dashboard concentrates sensitive information: admin accounts, critical resources, access patterns, and activity evidence. It must itself be protected.

Design principles include:

- Role- and resource-scope-based authorization, enforced at the data service layer.
- Re-checking authorization when retrieving details, exports, or evidence; not just hiding UI buttons.
- Using identifiers or masking information when full names are unnecessary for decisions.
- Keeping secrets out of logs, caches, URLs, exports, and tooltip contents.
- Separating permission to view session metadata from permission to view session recordings.
- Auditing access to sensitive data and control operations.
- Controlling expiration, scope, and download permissions of exported reports.

A unit filter on the UI is not an authorization boundary. Users must not be able to modify API parameters to view another team's data. Caching must also avoid sharing results containing sensitive data across viewer scopes.

Evidence links should point to a service that checks current permissions, rather than embedding long-lived access URLs that can be shared. Retention policies must cover raw evidence as well as aggregated data, exports, and caches.

Do not assume that someone with dashboard platform administration rights should have permission to delete or modify audit records. Appropriate separation of duties reduces the risk of a single actor both using elevated privileges and hiding traces of their own activity.

## 14. Common design mistakes

### 14.1. Using activity counts as proof of good control

Many sessions brokered through PAM show usage of that channel, but do not prove no other access paths remain. Compare against target data or appropriate reconciliation measures to identify out-of-band activity.

### 14.2. Turning green when there are no alerts

Zero alerts may mean no violations, uncovered rules, or broken data sources. The dashboard must display control status and data status simultaneously.

### 14.3. Omitting denominators and scope changes

Increasing from 80 to 90 managed accounts may be progress, yet if the inventory grew from 100 to 150, coverage dropped from 80% to 60%. Trend charts must show absolute counts, ratios, and scope changes.

### 14.4. Equating events with outcomes

Having an entitlement request does not mean the privilege was granted. Having a revocation request does not mean the target revoked it. Having a rotation job does not mean the new credential was verified. Metrics must track concrete states and evidence.

### 14.5. Turning exceptions into "compliant"

A documented exception is a form of risk treatment, not evidence that a control is implemented. Display exception counts, impact severity, owners, and expiration dates separately.

### 14.6. Charts only, with no remediation path

A nice chart where objects cannot be located, owners are missing, and evidence is unreachable slows down remediation. Each major finding group needs a detail list and a path to the responsible workflow.

### 14.7. Creating an unexplainable risk score

If using a composite score, publish its contributing factors and allow viewing each factor. Never let an average score hide a critical resource lacking controls or a lost data source.

## 15. Dashboard design practice

Use synthetic data; do not put real credentials or sensitive production records into the exercise.

### Step 1: Lock in viewers and scope

Choose a dashboard for the PAM team managing production. List shift decisions: prioritizing revocation failures, overdue rotations, break-glass usage, and uncovered resources.

### Step 2: Create an illustrative snapshot

Suppose there are 120 in-scope accounts:

- 96 accounts confirmed managed.
- 14 accounts unmanaged.
- 10 accounts undetermined because data has not been reconciled.
- Out of the 120 accounts, 9 objects lack a valid owner.
- 6 objects were due for rotation in the period; 4 met completion criteria, 1 failed, and 1 has no result yet.

The last two sets of figures are different perspectives on the same dataset, not mutually exclusive groups. Do not add the 9 objects missing owners to the 14 unmanaged objects to derive a total number of failing objects.

### Step 3: Calculate and label accurately

Illustrative results:

```text
Confirmed managed:               96/120 = 80%
Unmanaged:                       14/120 ≈ 11.7%
Undetermined management:         10/120 ≈ 8.3%
Missing valid owner:              9/120 = 7.5%
Compliant rotation among due:       4/6 ≈ 66.7%
Rotation without result yet:        1/6 ≈ 16.7%
```

"Compliant rotation 66.7%" must include the evaluation window and completion criteria. Do not change the denominator to all 120 accounts, because only 6 objects were due during the period in the synthetic data.

### Step 4: Add an observation failure

Simulate a delayed connector for one resource group. Identify which cards shift to degraded, which values are held only as last-known data, and which conclusions must become undetermined.

Also test the case where a system has no activity yet heartbeats remain healthy, to avoid false source-loss alerts.

### Step 5: Test drill-down

Select a failed rotation. Ensure authorized viewers can trace the account, resource, owner, deadline, execution attempt, result code, evidence reference, and ticket.

Out-of-scope users must be denied at the detail query and export service, even if they know the object identifier.

### Step 6: Test a change over time

Add 20 new accounts to the inventory without evaluating them yet. The dashboard must reflect the changed denominator and increased unknown count; charts must not depict this change as 20 confirmed control failures.

Exercise outputs should include a layout, metric definitions, minimal data schema, an investigation timeline, and a screen mockup under degraded data.

## 16. Self-check criteria

Before adopting a dashboard design, learners can verify against:

- Does every metric card have a counting unit, scope, timestamp, and definition?
- Is the denominator taken from the managed-scope inventory or only from sources visible to PAM?
- Are compliant, non-compliant, exception, and undetermined states distinguished?
- Is the actual principal identified when shared accounts are used?
- Are expired privileges evaluated by revocation outcome rather than revocation request alone?
- Can late-arriving or duplicate data distort session and object counts?
- Can trend charts explain changes in inventory, policy, and scope?
- Does the dashboard clearly indicate where telemetry is interrupted?
- Can one navigate from a finding to the object, owner, evidence, and remediation result?
- Is authorization enforced on detail queries, evidence, and exports?

The goal of a privileged access dashboard is to help an organization see the status of elevated privileges in proper context and turn items needing attention into work with clear ownership. Its value comes from unambiguous metric definitions, traceable data, and honest representation of observation limits.
