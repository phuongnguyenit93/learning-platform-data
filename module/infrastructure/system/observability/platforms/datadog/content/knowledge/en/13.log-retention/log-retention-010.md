# Verifying retention changes without inferring data still exists

Changing retention in Datadog modifies storage and queryability policies. It does not automatically produce evidence that all logs from the new time span currently exist.

For instance, after raising retention from 7 to 15 days, the UI may display 15. That confirms part of the configuration, not that data from ten days ago was preserved or restored. Conversely, failing to find a log after lowering retention does not prove every copy was deleted everywhere.

This lesson teaches verification using known records, fixed query scopes, and before/after results. The focus is separating **policy changed**, **data currently queryable**, and **data in other storage locations**.

The indexes, IDs, dates, and results below are lab examples. This lesson does not execute retention changes on a Datadog account.

## 1. Separate three verification questions

| Question | Appropriate evidence | What remains unproven |
|---|---|---|
| Did the configuration change? | Reopen configuration or read back via API | All old logs are present |
| Is a specific log set still queryable? | Search by defined ID and time range | All data of the same age is complete |
| Can the data be found elsewhere? | Check Flex, archive, or corresponding historical view | Original copy in current index still exists |

A strong report answers each question separately.

For example:

> Index `lab-apps` was read back with Standard retention at 15 days. Three verification records in the recent window were still found. Completeness of data from day 8 through day 15 has not yet been confirmed.

This phrasing is more useful than “Retention increased successfully, old data is still there” without specific searches.

### Configuration is a rule, not an inventory

A rule saying “keep up to the configured duration” does not tell you:

- Whether the application emitted the events sought.
- Whether logs reached Datadog.
- Which index logs were routed into.
- Whether exclusions or quotas prevented indexing.
- Whether data had already expired previously.
- Whether the searcher has read permissions.
- Whether an archive copy or rehydrated data exists.

Each question needs its own source of evidence. Do not use a retention number to replace the entire verification chain.

## 2. Read Standard and Flex retention accurately

Datadog allows updating retention to values supported by your account and contract. Before testing, verify actual options on the index rather than assuming every account shares identical limits. [Indexes Documentation](https://docs.datadoghq.com/logs/log_configuration/indexes/#update-log-retention)

The API describes two key fields:

| Field | Meaning |
|---|---|
| `num_retention_days` | Days in Standard Tier before transitioning to Flex or being dropped from index per configuration |
| `num_flex_logs_retention_days` | Total days across Standard and Flex before deletion from index |

Documentation also notes that changing these values affects logs already in the index and can affect cost. Do not assume new retention applies only to logs arriving after the edit. [Update an Index API Documentation](https://docs.datadoghq.com/api/latest/logs-indexes/update-an-index/)

### Total duration is not additive days

Hypothetical example supported by an account:

```json
{
  "num_retention_days": 3,
  "num_flex_logs_retention_days": 30
}
```

This is an excerpt explaining the two values, not a complete index update request.

How to read it:

```text
Standard: 3 days
Total Standard + Flex: 30 days
```

Do not read it as 3 days Standard plus 30 days Flex for a total of 33 days.

If you reduce Standard from 7 down to 3 while keeping the Flex total at 30, an older log disappearing from Standard queries is not sufficient to claim data loss. Check the appropriate Flex scope.

Flex is a separate storage and query tier in Log Management strategy; logs can stay in Standard first and continue in Flex. Usability across tiers is not identical—for instance, log monitors are not supported on Flex. [Flex Logs Documentation](https://docs.datadoghq.com/logs/log_configuration/flex_logs/)

## 3. Understand effects when increasing, decreasing, and reverting settings

| Change | What to verify | Inference to avoid |
|---|---|---|
| Increase Standard retention | New value and queryability of specific age groups | “All expired logs will reappear” |
| Decrease Standard retention without Flex | Queryability of affected groups | “Still visible right after saving means data stays forever” |
| Decrease Standard, keep Flex total | Data in each tier and dependent tools | “Missing in Standard means deleted everywhere” |
| Decrease total duration | Data near and beyond the new boundary | “Only new logs are affected” |
| Revert to old value | Reverted configuration and actual data | “Restoring config equals restoring data” |

### Increasing retention is not a historical restore operation

Suppose an index previously kept 7 days. At the time of changing to 15 days, a ten-day-old record may already be gone from the index.

Increasing the limit is not a request to read archives or recreate that record. If historical data is needed, confirm which source holds it and use the appropriate access mechanism.

If a ten-day-old record unexpectedly appears after the change, still check where it came from: another tier, a historical view, another index, or a re-ingested record. Do not use that appearance alone to conclude Datadog automatically restored all expired data.

### Decreasing retention must be evaluated as a change to existing data

Do not wait until after saving to ask which teams still need older logs. Inventory affected data, dashboards, and investigation workflows before making changes.

Documentation treats retention as a way to expire logs sooner. However, observing “not queryable” is not independent proof of the exact physical deletion time of every copy. [Check Log Retention Period Documentation](https://docs.datadoghq.com/logs/guide/delete_logs_with_sensitive_data/#check-your-log-retention-period)

### Reverting to old values is not a rescue plan for lost data

You can prepare a config rollback to handle a wrong choice. Do not treat it as a guarantee that data will be recovered after having been subject to a shorter policy.

A rollback plan must have two parts:

```text
Configuration rollback:
Return policy values to the chosen state.

Data restoration or retrieval:
Confirm sources still holding data, read permissions, and access mechanism.
```

The two parts may relate, yet they do not replace each other.

## 4. Document configuration before changes

Before verifying, record the exact resource under inspection:

```text
Organization and Datadog site
Index name
Standard retention
Total Flex duration, if used
Tier statuses
Index filter and index order
Exclusion filters, order, and states
Daily quota and reset time
Read permission scope used during verification
Related archives
Selected historical view
Timestamp recorded in UTC
```

The goal is avoiding attributing every later difference to retention.

For example, if an index filter changed simultaneously, a new ID routing to another index can look like vanishing data. If quota exhausted simultaneously, new logs failing to appear is also not proof of retention's impact.

### Check edit permissions and read permissions

The `logs_modify_indexes` permission covers modifying index retention. Config-editing permissions and data-read permissions still must be checked separately per organizational roles and scopes. [Logs RBAC Permissions Documentation](https://docs.datadoghq.com/logs/guide/logs-rbac-permissions/#logs_modify_indexes)

Someone who can edit config but cannot see all data is not a complete verifier for every log group.

In exercises, pick a defined role and stay consistent. If switching roles between two searches, note that as a changed variable.

## 5. Pick verification records known to exist

A broad query like `service:shop-api` is too weak to confirm effects on a specific data group. Use records with explicit identifiers observed before the change.

Suggested lab verification fields:

```json
{
  "service": "retention-lab",
  "env": "lab",
  "retention_probe_id": "ret-probe-b",
  "event": {
    "name": "retention_verification"
  },
  "message": "Retention verification event"
}
```

These fields are exercise examples, not default Datadog fields.

Records should be emitted and collected during normal lab activity. Do not emit a log today with a backdated ten-day timestamp and call it data stored for ten days. That does not reproduce storage history and may hit different timestamp or intake rules.

### Prepare multiple groups

| Group | Verification role | Pre-change evidence |
|---|---|---|
| A — recent | Confirm data clearly within retention scope | Specific record already opened |
| B — between the two limits | Group likely to receive primary impact | Specific record already opened |
| C — older than initial limit | Check bounds of restoration inferences | Explicitly note whether evidence of prior indexing exists |
| D — new after change | Confirm current intake path | Generated only after change timestamp |
| E — archive | Check alternate storage path | Evidence of readable corresponding object or log |

Groups do not need identical counts. Each group answers a different question.

### Avoid picking records right on the boundary

A log right at the limit edge can be hard to interpret due to time selection, timestamp precision, and check timing.

For basic verification, pick groups clearly inside and outside target windows. Boundary cases are supplemental checks when needed, not sole evidence.

## 6. Fix query, time range, and data source

A Log Explorer search consists of both query and time range. Using the same query string while shifting the time range still creates two different searches. [Search Logs Documentation](https://docs.datadoghq.com/logs/explorer/search/)

Example query:

```text
index:retention-lab env:lab service:retention-lab
@retention_probe_id:"ret-probe-b"
```

Also record:

```text
Absolute time range framing the record's timestamp
Selected tier
Selected index or historical index
User or role
Time the search was executed
Query completion or error status
```

Do not save only a screenshot showing “No logs found” with no scope context.

### Use absolute time ranges for comparison

If you pick “Past 15 days” before the change and “Past 15 days” an hour later, the two windows have shifted. Edge records can slip out of the search scope even with no retention change.

To reconcile a single ID, use a narrow absolute window around its known timestamp.

Illustrative example:

```text
Probe B has observed timestamp:
2026-11-19T02:00:00Z

Search window:
2026-11-19T01:55:00Z
to
2026-11-19T02:05:00Z
```

Do not treat displayed timestamps as the sole formula to compute exact deletion times. In verification, they identify events and search scope; conclusions about presence still rely on actual observations and platform documentation.

### Distinguish original records from reintroduced records

If replay or rehydration runs, a business ID may appear across multiple storage contexts. Record distinguishing markers such as index, tier, observation time, and relevant metadata.

Seeing the same message or order ID does not prove it is the same original record still residing in the old index.

## 7. Scenario A: reduce Standard from 15 to 7 days

Assume this is a Standard-only lab index and values are supported by the account.

Change timestamp:

```text
T0 = 2026-11-29T03:00:00Z
Standard retention before: 15 days
Standard retention after: 7 days
Flex: unused in this scenario
```

Pre-change table:

| Probe | Illustrative age group | Baseline result |
|---|---|---|
| A | Around 2 days ago | Found in lab index |
| B | Around 10 days ago | Found in lab index |
| C | Around 20 days ago | Not found in inspected scope |

Key point: B has baseline existence evidence. C was absent before the change, so C remaining absent cannot prove the new change deleted it.

### Verification workflow

1. Record config and baseline for A, B, C.
2. Apply the retention change within the chosen lab scope.
3. Read back configuration to confirm value 7.
4. Re-run the same absolute queries for A and B.
5. Record timestamp and query status.
6. Generate new D to verify the current collection path.
7. Check archive separately if part of the exercise goal.

Hypothetical result example for learning how to report:

| Probe | Before | After at check T1 | Bounded interpretation |
|---|---|---|---|
| A | Found | Found | Recent probe remains queryable |
| B | Found | Not found | Queryability of B in this scope changed |
| C | Not found | Not found | No new evidence of fresh impact |
| D | Not yet emitted | Found | Intake path for new probe works |

Do not write “all logs older than 7 days were permanently deleted” from this table. You checked specific probes and one defined scope, not an inventory of every storage location.

If B still appears on a read immediately after the change, record the observation accurately and check source, tier, timing, and current behavior. Do not invent a fixed wait time and call it a Datadog deletion SLA.

## 8. Scenario B: increase Standard from 7 to 15 days

Assume Flex is unused in this scenario.

Configuration reads back 15. Next, distinguish:

| Group | Question |
|---|---|
| Recent logs still in index | Can they still be queried after the change? |
| Logs in days 8–15 | Do they actually exist in the selected source? |
| New logs after change | Are they collected and routed properly? |
| Expired historical logs | Is there an archive or other stored copy to search? |

A hypothetical result:

```text
Configuration read back: 15 days
Recent Probe A: found
Ten-day-old Probe B: not found before or after
New Probe D: found
```

Appropriate report:

> Standard retention was updated and read back as 15 days. Recent and new probes were found. Probe B was not found within the inspected scope; increasing retention is not evidence of historical data restoration.

Do not file “retention increase bug” merely because an old log does not appear. First prove that record was still eligible for retention at change time or has a suitable restoration source.

### Ongoing observation is needed to verify the new retention length

Immediately after the change, a new probe cannot prove it will still be queryable on day 10.

To evaluate that, schedule checks at appropriate age milestones using originally observed records and keeping baseline details. At each milestone, re-verify permissions, source, and search scope.

Distinguish:

```text
Confirmed new configuration today
```

from:

```text
Observed a probe group remaining queryable past milestones of the new period
```

These are two different levels of evidence and need not be merged into one claim of “fully verified.”

## 9. Scenario C: shorter Standard while Flex continues retaining

Assumptions:

```text
Before:
Standard 7 days
Total Standard + Flex 30 days

After:
Standard 3 days
Total Standard + Flex still 30 days
```

Probe F was observed in data around 5 days ago.

Verification matrix:

| Query source | Before change | After change to verify |
|---|---|---|
| Standard | Probe may have been found | Still returned in Standard scope? |
| Flex | Record actual state | Can probe be found here? |
| Archive | Check if part of goal | Is a corresponding record stored separately? |

A result where F leaves Standard yet is found in Flex aligns with needing access through the other tier. It does not prove all 3–30 day data is complete.

### Check dependent tools

Data remaining queryable via Flex does not mean every monitor or feature using Standard continues working as before.

Inspect each dependency:

- Which source is the dashboard selecting?
- Which data do log monitors rely on?
- Do investigators have permissions for the appropriate tier?
- Did the Flex query complete or hit limits?
- Do investigation links preserve the right source selection?

Use verification results to update operational runbooks, not just configuration tables.

## 10. Verify archives as an independent source

Index retention is not the archive bucket's lifecycle policy.

To assert data is retrievable via archive, verify:

```text
Which archive receives this log type?
Since when has that config existed?
Were that date and scope written successfully?
Do objects still exist?
Are storage class and read permissions appropriate?
Can the exact probe be found via supported mechanisms?
```

Metrics `datadog.archives.logs.count` and `datadog.archives.logs.bytes` reflect successfully archived logs. They help track storage-path health, yet an increasing total does not prove a specific probe was saved. [Log Archives Documentation](https://docs.datadoghq.com/logs/log_configuration/archives/)

Example:

```text
Probe B is no longer in the current index.
An archive search locates the exact Probe B.
```

Appropriate conclusion:

> Evidence exists of reading Probe B from the selected archive.

Insufficiently supported conclusion:

> All logs aged out by retention are definitely in the archive.

### Direct search or rehydrate

Archive Search reads logs from archives without rehydrating first; Search results have their own temporary retention and scope. When historical data is needed more broadly across the platform or kept longer, rehydration may be needed. [Archive Search Documentation](https://docs.datadoghq.com/logs/explorer/archive_search/)

Rehydration creates a historical data scope with its own time range, query, and retention choices. Finding a log in a historical view afterward does not mean the original index's retention was “undone.” [Rehydrating from Archives Documentation](https://docs.datadoghq.com/logs/log_configuration/rehydrating/)

In reports, specify the source where data was found:

```text
Original Standard index
Index Flex tier
Archive Search results
Rehydrated historical view
Other identified storage source
```

Source naming tells recipients where they can query the data and for how long.

## 11. Read back configuration and record change timestamps

A change is only described as saved after reopening or reading back actual values. Do not rely on input fields before clicking save.

Configuration workflow:

1. Record pre-change snapshot.
2. Select new policy in the exact index.
3. Save and note timestamp.
4. Reopen config or read via API.
5. Reconcile retention fields.
6. Verify related fields were not unexpectedly altered.
7. Perform data verification separately.

If updating via API PUT, documentation notes it replaces the index configuration with the submitted payload. Do not send a two-field snippet as though it is always a safe full update. [Update an Index API Documentation](https://docs.datadoghq.com/api/latest/logs-indexes/update-an-index/)

### Audit Trail adds change context

When the organization has appropriate Audit Trail, events can correlate who changed retention or log policies and when. [Datadog Audit Trail Documentation](https://docs.datadoghq.com/account_management/audit_trail/)

Audit events help answer “who changed what, when.” They do not replace looking up a specific record.

A stronger evidence chain is:

```text
Prior config
    → change event or timestamp
    → read-back config
    → probe query results
    → scoped report
```

If an automated configuration workflow reverts a value later, subsequent read-backs and audit checks surface the cause, which pre-save screenshots miss.

## 12. Classify verification outcomes

Use at least three statuses in operational documentation:

| Status | When to use |
|---|---|
| Passed within stated scope | Config reads back accurately, searches completed, and defined criteria are met |
| Failed | Evidence contradicts defined verification criteria |
| Inconclusive | Missing baseline, query errors, unclear permissions, or unclear source |

Example criteria:

```text
C1: Standard retention reads back as 7 days.
C2: Index and non-retention policies match expected states.
C3: Recent Probe A remains searchable in the same scope.
C4: Query status of Probe B after change is recorded.
C5: New Probe D appears in the right index.
C6: If archive is in goal, matching probe found in selected archive.
```

C4 requires gathering evidence, not automatically defining any observed outcome as passing. Results must be interpreted against policies, sources, and current platform capabilities.

### Do not label query errors as “data loss”

These outcomes are not equivalent:

```text
Query completed, no matching records
Query incomplete
Query limited
Query errored
No read permission
Data source not selected
```

Only the first is a valid negative observation within the executed scope. Even then, it does not prove the record never existed or exists nowhere else.

### Do not generalize from a small sample

If three probes remain queryable, the conclusion is that those three probes were queryable at check time. Evaluating completeness of an entire log source requires reconciliation suited to source emission, sampling policies, and data groups.

Retention verification should not inadvertently become a claim that the entire collection pipeline drops zero events.

## 13. Discrepancies often misattributed to retention

| Symptom | Alternative hypotheses to rule out |
|---|---|
| An ID disappears after change | Wrong time range, schema change, wrong tier or index selected |
| New logs stop appearing | Quota exhausted, exclusion changed, collection path broken |
| Only one user cannot see logs | Different permissions or restriction queries |
| Old logs reappear | Historical index, Flex, replay, or widened query |
| Dashboard still shows figures | Widget uses metrics or another source |
| Count drops while probe remains | Scope or sampling changed, different dataset |
| Found a log with same message | May be a different record or a re-ingested copy |
| Reverted retention yet data does not return | Config rollback is not data restoration |
| Archive total bytes increase | Specific probe or period not yet verified |
| Screenshot shows 15 days | Does not prove current config and actual data |

### Dashboards still showing numbers do not prove raw logs remain

A widget may read log-generated metrics, another log source, or a different time window. When evaluating original record existence, open or query the exact record in the right source.

Likewise, a saved link may open a recent relative window or default index. Re-verify selections before citing results as evidence.

## 14. Lab exercise and repeatable report

### Practice plan

Use a lab index with probes collected naturally over time. Pick a change supported by your account and aligned with lab goals.

Deliverables:

1. Pre-change configuration.
2. Probe list with ID, timestamp, source, and baseline.
3. New retention value and save timestamp.
4. Read-back configuration.
5. Queries and absolute time ranges for each probe.
6. Post-change results per source.
7. Limitations and inconclusive items.
8. Lookup paths for historical data if needed.

Report template:

```text
Resource:
Index and org/site

Goal:
Change Standard retention or corresponding total duration

Before:
Config values and capture timestamp

After:
Read-back values and capture timestamp

Probes:
ID, timestamp, baseline, tier/index

Search:
Query, absolute time range, source, role

Observation:
Found / Not found / Query error / Not checked
With check timestamp and completion status

Conclusion:
State only what the above evidence supports

Unverified:
Missing sources or time groups

Next steps:
Reconcile, search archive, or evaluate restoration if needed
```

### Exercise A — config right yet no historical evidence

After changing 7 to 15 days, the UI reads back 15. You query only the last 24 hours and see normal logs. Can you report that data from ten days ago is fully preserved?

No. The search did not check that range. Report the new configuration and recent data queryability within the tested scope.

### Exercise B — missing in Standard

Reduced Standard from 7 to 3 while keeping Standard + Flex total at 30. A five-day-old probe is missing when selecting Standard only. What should you do?

Check Flex with the same ID and absolute window, and confirm permissions and query status. Do not declare all copies lost from a Standard-only result.

### Exercise C — policy rollback

Lowered retention and then realized an old log is needed. Changing back to a longer duration suffices to guarantee finding the log?

No. Check which tier or storage location still holds the data. If only in archive, use the appropriate search or rehydration path and record the recovery source.

### Exercise D — missing baseline

Probe X was not found before or after the change. Can it prove the change deleted data?

No. Evidence that X existed in the tested source before the change is missing. X only shows two searches did not find it within the recorded scopes.

### Self-check questions

1. How does configuration evidence differ from data evidence?
2. What do the two retention fields for Standard and Flex mean?
3. Why is total Flex duration not additive days?
4. How does increasing retention differ from historical data restoration?
5. Why can reducing retention affect existing logs?
6. Which baseline details does a verification log need?
7. Why use absolute time ranges when comparing?
8. What does finding a log in a historical view prove and not prove?
9. When must you record “inconclusive” rather than “no data remaining”?
10. How must a report state sources, permissions, and limits so others can re-verify?

You have mastered the topic when you can confirm a policy change, verify a specific dataset, and clearly articulate what still exists by observation versus what requires another source of evidence.