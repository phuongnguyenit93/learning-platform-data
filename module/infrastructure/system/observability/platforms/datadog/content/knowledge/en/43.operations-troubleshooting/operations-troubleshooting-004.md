# Investigating logs visible in Live Tail but missing from Explorer

When a record appears in Live Tail yet cannot be found in Log Explorer, the on-call engineer has valuable evidence: the log reached the streaming path. The next step is to determine why the record is absent from the current search results, rather than immediately modifying the Agent or opening up all indexing.

This lesson in the **Operations and Troubleshooting** chapter walks through investigating with a single sample log: preserving a trace, normalizing the query, checking timestamp and search source, and tracing index routing, exclusions, quotas, and permissions. The target outcome is explaining the fate of that record and proving the fix repaired the actual failing stage.

Records, service names, indexes, timestamps, and policies in the examples are hypothetical learning models. This lesson does not require changing live accounts, raising quotas, disabling filters, or replaying production data.

## 1. What does Live Tail prove?

Datadog Live Tail displays logs in near real time, including both indexed and non-indexed logs. Logs shown there have already been processed and enriched through Log Pipelines. When matching throughput is high, the view may sample events for readability; thus, displayed line counts are not an exact count of source volume. [Live Tail](https://docs.datadoghq.com/logs/live_tail/).

Separate these inferences clearly:

| Evidence | What is known | What still needs checking |
|---|---|---|
| Exact transaction ID seen in Live Tail | That record reached the viewed stream | Was it selected for indexing and retention? |
| Many logs seen for the same service | Stream has data from that service | Does the investigated record share the same structure and policy? |
| Explorer returns 0 results | No matches in the current query | Is it time range, source, filter, permissions, or policy? |
| Similar new log appears after fix | New stream produces a matching result | Were old records recovered? |

Do not conflate ingestion, indexing, and querying. During investigation, use precise wording: "observed record with ID X in Live Tail at time Y" instead of "logs arrived, so it must be searchable."

Also do not treat Live Tail as historical storage. A stream capture preserves evidence, but it does not prove a search path exists after the event scrolls off screen.

If the specific record appeared in Live Tail, treat hypotheses blaming failures upstream of that point cautiously. Restarting the sender will not directly explain why that same record failed to match a historical search query.

## 2. Model the investigation around required conditions

For a record to appear in search results, check a chain of conditions:

```text
Right organization and Datadog site
  + right time range covering the record
  + right search source or storage tier
  + record falls into the subset retained for search
  + query matches post-processed attributes
  + viewer has appropriate permissions
  + query completes within evaluable scope
= ability to find the investigated record
```

This is a diagnostic model, not a formula for counting logs.

A guiding diagram:

```mermaid
flowchart TD
    A[Sample log seen in Live Tail] --> B[Record ID and post-processed fields]
    B --> C[Check query scope]
    C --> D[Check timestamp and search source]
    D --> E[Check indexing path]
    E --> F[Check exclusions and quota]
    F --> G[Check permissions and supporting evidence]
    G --> H[Confirm root cause and apply scoped fix]
```

This workflow does not force every investigation through all steps. If a minimal query already locates the log in another index, record the scope cause and verify instead of altering unrelated policies.

Each step should yield an outcome: confirmed, ruled out, or insufficient evidence. Avoid writing "checked" without stating what was observed.

When multiple people investigate together, an outcome table prevents duplicated effort and separates facts from hypotheses. One person can inspect configuration while another verifies sample records, provided both use the same identifier and timestamp.

## 3. Start with a distinguishable record

Use a log with a specific identifier, not a generic repeated message. Example:

```json
{
  "service": "checkout-lab",
  "env": "lab",
  "status": "info",
  "timestamp": "2026-11-30T03:05:00Z",
  "probe_id": "LT-LAB-042",
  "event_type": "payment_completed",
  "message": "Lab payment workflow completed"
}
```

Custom fields like `probe_id` and `event_type` are designed for the example. A real system should use existing attributes permitted for handling.

Evidence sheet:

| Information | Reason to preserve |
|---|---|
| Log or event identifier | Ensures comparison of the exact same record |
| Time seen in Live Tail | Establishes stream observation anchor |
| Official timestamp | Selects the search window |
| Post-processed service, env, source | Builds queries from real attributes |
| Organization, site, and viewer | Compares within identical access scope |
| Queries in both views | Finds condition differences |
| Selected source/index and time range | Avoids missing conditions outside the search bar |
| Active configuration at occurrence time | Explains historical behavior |

Do not swap sample logs mid-investigation without noting it. If the first sample was dropped by policy, picking a second retained sample can lead the investigation to the wrong conclusion.

If generating a new sample in an authorized lab, use one small event with non-sensitive content. Record before/after timestamps and the identifier to verify the exact test flow.

Raw records at the application and post-pipeline records can differ structurally. Preserve enough details to explain transformations, rather than assuming source fields retain identical names or values at the destination.

## 4. Narrow the query without losing the original baseline

Log Explorer may be opened from a Saved View, dashboard, monitor, or another investigation context. Record the query and display mode before simplifying. Explorer supports list view and aggregation/analytics views; the two views answer different questions. [Log Explorer](https://docs.datadoghq.com/logs/explorer/).

With the sample record, try a single identifier filter within authorized scope:

```text
@probe_id:"LT-LAB-042"
```

Then re-add one condition at a time:

```text
service:checkout-lab @probe_id:"LT-LAB-042"
```

```text
service:checkout-lab env:lab @probe_id:"LT-LAB-042"
```

Custom attributes use `@`, whereas reserved attributes like `service` and `status` do not take that prefix. Full-text syntax has different support rules and does not behave identically everywhere, including Live Tail or index filters. Therefore, match explicitly by attribute rather than assuming identical query semantics across modes. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/).

A query test table can record:

| Attempt | Added condition | Result |
|---|---|---|
| 1 | Identifier only, verified window | Found / missing / error |
| 2 | Add actual service | Found / missing / error |
| 3 | Add actual env | Found / missing / error |
| 4 | Add filters from original query | Found / missing / error |

If the log disappears at attempt 4, focus on the newly added condition. Do not modify indexing to compensate for a faulty filter.

Searching by attribute does not require creating a facet first. Facets aid exploration and analytics; creating a facet will not make an unretained log enter an index retroactively. [Log Facets](https://docs.datadoghq.com/logs/explorer/facets/).

Inspect the time picker, index selector, and data source selector as well. The search bar does not contain every filter acting on results.

## 5. Verify time using absolute timestamps

The timestamp inside the log, the time the viewer saw it, and the time the source emitted the event are separate anchors to distinguish.

Log Date Remapper can select an attribute as the official timestamp. That post-processed official timestamp is what you must match against the search window, rather than relying only on when the operator remembers seeing the log. [Log Date Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/log_date_remapper/).

Hypothetical example:

```text
Live Tail observation: 10:05 in UTC+7
Log timestamp:         03:05 UTC
Two anchors:           same instant

Misconfigured query:   10:00–10:10 UTC
Result:                does not cover the log timestamp
```

Another case is late-arriving logs: the operator sees it at 10:05, while its official timestamp corresponds to 09:20 in the same timezone. Search around 09:20 and then investigate why delivery was delayed.

Sequence:

1. Read the sample log's official timestamp.
2. Convert timestamps to UTC or one explicitly stated timezone.
3. Use a narrow absolute window that covers the timestamp.
4. Check source clocks and pipelines if timestamps look inconsistent.
5. Record whether the issue is viewing window, late arrival, or timestamp interpretation.

Widening the time window helps test hypotheses, but does not replace explaining the true timestamp. An overly wide window also makes queries harder to read and slows investigation.

Do not overwrite timestamps to pull events into "now" when the historical event time is accurate. Fixes should preserve data semantics and be verified on fresh logs.

## 6. Check search source, retention, and display mode

The record may reside in a different index or storage tier than the operator selected. Verify actual UI selections rather than guessing storage location from service names.

Checklist table:

| Area | Question to answer |
|---|---|
| Index | Where is the record routed by active configuration? |
| Source/tier | Which data path does the query cover? |
| Retention | Is data from that time still within the retention window? |
| Mode | Are you viewing a raw event list or a grouped aggregation? |
| Historical data | If old data was rehydrated, are you looking in the destination holding it? |

An aggregated view missing a group does not always mean records do not exist. Grouping rules, missing fields, or display limits may hide it. Always test the list view for the exact identifier first.

If your organization uses multiple storage tiers, know what capabilities each tier supports. For example, Flex Logs and Standard Indexing have different purposes and feature support; current documentation notes Flex does not support monitors or Watchdog even though it supports dashboards. [Flex Logs](https://docs.datadoghq.com/logs/log_configuration/flex_logs/).

For a log just seen in Live Tail, retention checks usually center on active policy and selected source. For a record seen days ago, also confirm whether it still exists in any queryable store.

If changing only the source selector reveals the log, conclude "wrong search scope" rather than "log loss fixed" when no underlying data changed.

## 7. Trace the first matching index and effective exclusion

Datadog routes a log into the first index whose filter matches. Inside that index, only the first active exclusion filter matching the log is evaluated; the log does not fall through to subsequent exclusions regardless of whether that rule keeps or drops it. Therefore, inspect both order and filter criteria. [Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/).

Hypothetical configuration table:

| Index order | Name | Intended filter |
|---:|---|---|
| 1 | lab-general | All logs with `env:lab` |
| 2 | checkout-important | Checkout logs for troubleshooting |
| 3 | default | Everything else |

A `checkout-lab` log with `env:lab` will be evaluated starting at row 1. You cannot open `checkout-important`, see no broad exclusion, and conclude the log must have been retained there.

Next, check exclusions inside the actually matched index:

| Hypothetical exclusion order | Scope | Example behavior |
|---:|---|---|
| 1 | `info` logs in `lab` | Drops the entire group |
| 2 | Business event logs | A different rule |
| 3 | Everything else | A different rate |

The design flaw in this example is placing a broad rule before a narrow rule. The investigator must confirm which row actual data matches rather than relying on index names like "important" or "business."

Build an evidence block:

```text
Sample log:
Post-pipeline attribute values:
First matching index:
First effective exclusion:
Outcome explained by configuration:
Timestamp configuration took effect:
```

If configuration changed after the sample log arrived, current settings alone cannot prove historical behavior. Look for a timeline or reliable historical configuration record.

Do not assume a log excluded by one index automatically tries a downstream index. Read routing maps against actual platform mechanics and test with samples.

## 8. Distinguish intentional policy from overly broad filters

Logs Troubleshooting documentation notes that logs present in Live Tail but missing from Explorer can relate to index filters or overly broad exclusions, emphasizing differences between parsed attributes and text queries. That is an investigative lead, not an automatic conclusion for every record. [Logs Troubleshooting](https://docs.datadoghq.com/logs/troubleshooting/#logs-present-in-live-tail-but-missing-from-logs-explorer).

Hypotheses to test:

| Hypothesis | Comparison sample |
|---|---|
| All `info` logs treated as low value | Business event with `status:info` |
| Message-based filter catches unintended group | Two logs sharing a keyword with different intent |
| Attribute renamed after parser change | Logs before and after schema change |
| Group missing `env` falls into default path | Log with `env` vs. log without `env` |
| Exclusion samples by entity | Multiple logs with same and different entity IDs |
| Lab rule covers too many services | Checkout vs. a control service |

Samples must be evaluated through the exact rule order. Inspecting filters in isolation misses an earlier broad rule already capturing all matching data.

An example query describing a group to inspect:

```text
env:lab status:info
```

This query does not inherently mean "unimportant logs." That classification depends on whoever wrote the configuration. If a business event carries those same two attributes, it belongs to the same set.

If policy intentionally excludes that group from standard search, absence from Explorer can be expected behavior. Check whether investigation requirements changed and whether an alternative evidence path is ready.

If policy intends to keep business events yet the active filter fails to reflect that intent, apply a targeted scope fix. Do not disable all organization exclusions to recover one small data group.

## 9. Check quota by the exact index and cycle

Daily quotas limit the volume of logs indexed after exclusions. Once the quota is reached, new logs are not indexed into that index, though they can still appear in Live Tail and pass through other configured paths. Therefore, continuing to see data in Live Tail does not rule out a quota cause. [Daily Quota](https://docs.datadoghq.com/logs/log_configuration/indexes/#set-daily-quota).

Evidence to collect:

1. Which index the sample log actually belongs to.
2. Active quota and reset schedule.
3. Timestamp when warning threshold or quota limit was hit.
4. Timestamp when the sample log was observed.
5. Scope of missing logs before and after that timestamp.
6. Quota or policy edits within the same window.

Hypothetical example:

| Timestamp | Observation |
|---|---|
| 10:00 UTC | Earlier logs remain searchable |
| 10:03 UTC | Evidence shows index reached quota |
| 10:05 UTC | Sample log seen in Live Tail |
| 10:08 UTC | Query with right ID and window returns no sample log |

This sequence supports a quota hypothesis if other conditions align. Timing coincidence alone does not prove the sample was blocked; still verify the index path and supporting evidence.

Do not assume reset aligns with the on-call engineer's local calendar day. Record the configured timezone and reset hour.

Raising the quota or waiting for reset affects subsequent data processing. It does not retroactively index previously dropped records. Older data must be evaluated separately via existing archives.

If quota is confirmed as the cause, long-term remedies may include regrouping indexes, reducing noisy sources, adding early warnings, or adjusting limits with justification. No single option fits every system.

## 10. Use usage metrics as aggregate evidence

Usage metrics help scope impact, such as affected indexes or services. Datadog documentation highlights dimensions like `datadog_index` and `datadog_is_excluded`, noting `datadog_index:N/A` for data matching no index. Estimated Usage Metrics do not reflect daily quotas, so do not use them alone to claim a log was indexed after quota exhaustion. [Logs Troubleshooting](https://docs.datadoghq.com/logs/troubleshooting/#estimated-usage-metrics).

Use them to support aggregate questions:

| Aggregate question | Role as evidence |
|---|---|
| Did volume spike for a service? | Suggests new source, load surge, or debug logging |
| Did excluded share change over time? | Suggests policy or payload change |
| Is there data matching no index? | Suggests reviewing routing coverage |
| Did one index behave anomalously? | Narrows investigation scope |
| Do before/after fix trends differ? | Supplements trend verification |

One usage point does not identify the fate of a single record. Conversely, finding one log does not prove all logs from that service are kept.

To confirm per-sample behavior, combine:

```text
Sample record + relevant config + timestamp + quota state
+ properly scoped query + valid permissions
```

When reporting, state the level of certainty:

- "Observed rising exclusion trend for this service group."
- "Confirmed sample log matches an intentional rule."
- "Insufficient data to verify every record in the window."

Avoid turning an aggregate trend into an absolute claim, especially when sources use sampling or distinct policies across log groups.

## 11. Verify permissions without widening access arbitrarily

Logs RBAC involves read permissions, restriction queries, and legacy index-level mechanisms depending on org configuration. Check the effective permissions of the actual investigating user rather than just comparing role names. [Logs RBAC Permissions](https://docs.datadoghq.com/logs/guide/logs-rbac-permissions/).

The fact that the user saw the exact sample log in Live Tail is important evidence when evaluating permission hypotheses. A restriction affecting both views equally should not be treated as the sole explanation for a difference without further checks.

Controlled comparison table:

| Condition | On-call engineer | Authorized verifier |
|---|---|---|
| Org and site | Identical | Identical |
| Query and timestamp | Identical | Identical |
| Selected index/source | Recorded | Recorded |
| Effective permissions | Actual role | Authorized role |
| Sample log result | Found or missing | Found or missing |

An authorized verifier can inspect permission configs or run a scoped query within their access boundaries. Do not share accounts, export restricted data out of bounds, or grant broad admin access just to "test."

If the authorized verifier finds the log while the on-call engineer does not, inspect permission rules or scope rather than assuming an ingestion bug.

If neither sees the log while Live Tail showed the sample, return to checking indexing, quota, and time range. Do not loosen permissions without evidence that permissions caused the miss.

When a permission fix is needed, retest with the intended end user. Testing with an administrator account does not prove the on-call engineer's view is fixed.

## 12. Separate historical log recovery from fixing the live stream

Once you confirm a log was excluded from searchable retention, ask whether an existing backup copy remains.

Log Archives can store ingested data in cloud storage per configuration, including non-indexed logs. However, merely having an archive configured does not prove the sample record reached it or remains within lifecycle; verify scope, timestamps, and actual stored data. [Log Archives](https://docs.datadoghq.com/logs/log_configuration/archives/).

Status table:

| State | Next direction |
|---|---|
| Log exists in appropriate archive | Evaluate authorized access path |
| Archive exists, sample unverified | Verify before promising recovery |
| No archive or lifecycle expired | Document historical evidence limitation |
| Only fixed filters for live stream | Verify with new logs; do not claim old logs recovered |

Archive Search allows searching directly within archives; search results have specific usage limits and temporary availability. When longer retention or broader platform features are needed, review Search & Rehydration and appropriate options. [Archive Search](https://docs.datadoghq.com/logs/explorer/archive_search/).

Retrieving historical data requires a scoped request:

```text
Archive:
UTC time range:
Identifier or search criteria:
Required output:
Scan or rehydration limits:
Authorization:
Owner:
```

This lesson does not require running these operations on live data. Searching or rehydrating can incur cost and generate new indexed data, so it must remain within assigned authorization.

Do not replay logs with altered timestamps to make them look fresh. That can cause duplicates, distort timelines, and trigger downstream assets. Use proper historical access paths instead of masking historical attributes.

## 13. Choose the next step based on current evidence

Use this table to avoid fixing the wrong stage:

| Current evidence | Priority step | What not to conclude yet |
|---|---|---|
| ID query finds log after shifting time | Explain timestamp and fix window selection | That ingestion was broken |
| Found only after selecting another index | Check source, Saved View, and permissions | That logs vanished then reappeared |
| Log matches intentional exclusion | Confirm operational need and alternate storage | That the filter must be turned off |
| Active filter broader than intended | Prepare narrow scope fix with test samples | That all exclusions are wrong |
| Matching quota event in same index | Correlate timeline, volume, and policy | That old logs will appear after reset |
| No matching index | Check routing and default fallback | That the Agent needs fixing |
| Authorized user finds it, on-call does not | Check effective permissions and scope | That broad admin access is needed |
| No root cause after checks | Preserve evidence, narrow scope, escalate | That the platform lost data |

For each hypothesis, write one test capable of distinguishing it from competing hypotheses.

Example:

```text
Hypothesis:
  Saved View selects only the old index.

Test:
  Keep identifier, time range, and user fixed;
  change source scope within authorized limits.

Distinguishing result:
  Same record found in a different index.

Conclusion:
  The issue for this sample lies in search scope.
```

A test that changes query, time range, user, and configuration simultaneously makes any change in output impossible to interpret. Keep remaining variables steady.

Also accept "insufficient evidence" as a valid outcome. It is more useful than a confident conclusion lacking proof, especially when trying to reconstruct historical config.

## 14. Apply a scoped fix and verify with new data

When policy changes are required, prepare a reviewable specification beforehand:

```text
Verified root cause:
Affected log group:
Current configuration:
Proposed configuration:
Sample logs that should be kept:
Control logs that should remain excluded:
Expected usage impact:
Dashboard or monitor impact:
Rollout timestamp:
Verification method:
Test exit or adjustment plan:
```

For instance, if exclusion `env:lab status:info` drops needed business events, identify the business group explicitly using structured attributes. Do not replace it with a brittle message substring without testing parsers and logs missing fields.

Your verification set needs both sides:

| Sample | Expected behavior under proposal |
|---|---|
| In-scope business event to keep | Searchable in designated path |
| Low-value successful health check | Retains agreed exclusion policy |
| Production log outside lab scope | Unaffected by lab changes |
| Log missing classification attribute | Follows defined default path |
| Log matching multiple conditions | Produces deterministic order outcome |

After saving configuration in an authorized step, read back the effective settings. Next, emit a new log with a fresh identifier, such as `LT-LAB-043`, to test the post-change stream.

Do not rely solely on the old log `LT-LAB-042` to conclude a filter fix failed. The old record may have already been discarded; evaluate the new policy on new data.

Conversely, finding one new log does not prove every case in your verification suite works. Record what was tested and what remains unverified.

If indexed volume rises intentionally after the fix, explicitly note it as the cost of keeping needed evidence. Do not label every usage rise a bug, yet monitor to ensure the new filter does not match more broadly than intended.

## 15. Three scenarios to practice drawing conclusions

### Scenario A: filter broader than intended use

Suppose a team wants to reduce repetitive lab logs. The exclusion rule matches all `status:info`, while payment-completion events are also logged at `info`.

Evidence:

- Sample log is in Live Tail.
- Timestamp and identifier query were verified.
- Log enters the `lab` index.
- Active exclusion matches the sample log.
- No quota evidence exists during the inspected interval.

The sound conclusion is that active policy drops a set encompassing business events. Confirm whether that violates requirements, then narrow the scope if authorized.

Concluding "Agent dropped info logs" contradicts the evidence of seeing the record in Live Tail and confirming the exclusion path.

After fixing, test with a new business event and a control health check. If business events are kept while health checks follow intended policy, the test provides distinguishing evidence for both groups.

### Scenario B: search path stops after quota

Suppose an index shows logs searchable before time Q, a quota event occurs at Q, and logs after Q appear only in Live Tail.

This evidence points toward quota once the sample's index is confirmed. The fact that the sample matches no exclusion is not enough to rule out quota.

Remediation may involve adjusting limits or noisy sources per assigned ownership. However, document separately:

```text
New stream post-action:
  verify with a fresh sample.

Historical gap after Q:
  evaluate via existing archive or storage.

Cause of quota exhaustion:
  investigate to prevent recurrence.
```

Do not report full historical recovery simply because new logs are searchable again.

### Scenario C: timestamp offset relative to chosen window

Suppose a log is seen at 11:00 Vietnam time, while the operator selects history for 11:00 UTC. The identifier query returns empty.

After normalizing timezones, the exact log is found in the corresponding UTC window. No index, quota, or permission changes occurred.

The conclusion is an incorrect search time range during that lookup. Update guides or Saved Views if helpful, without increasing indexing to "fix" it.

These three scenarios show that identical initial symptoms can demand three completely different actions. Investigation quality lies in distinguishing tests, not in the sheer number of commands run.

## 16. Paper exercise: trace routing, exclusions, and quota

This exercise uses a simplified model for clarity. You do not need to create real indexes or exhaust an account quota. Order and numbers below are hypothetical, not limits of the Datadog UI.

### Model configuration

| Order | Index | Model entry condition |
|---:|---|---|
| 1 | lab | `env:lab` |
| 2 | checkout | Service belongs to exercise checkout group |
| 3 | fallback | Everything else |

Inside the `lab` index:

- First exclusion drops all `status:info` logs.
- Remaining logs are eligible to proceed.
- Model quota keeps at most two eligible logs per evaluated cycle.

To practice the logic, assume quota starts unused and logs arrive sequentially down the table. This does not simulate real platform processing timing.

### Sample set

| Order | ID | Service | Env | Status |
|---:|---|---|---|---|
| 1 | L1 | checkout-lab | lab | info |
| 2 | L2 | checkout-lab | lab | error |
| 3 | P1 | checkout-prod | prod | error |
| 4 | L3 | checkout-lab | lab | error |
| 5 | L4 | checkout-lab | lab | error |
| 6 | X1 | worker-other | prod | info |

Assume all six samples were observed in Live Tail and timestamps and view permissions are valid.

### Step 1: index selection

| ID | First matching index |
|---|---|
| L1 | lab |
| L2 | lab |
| P1 | checkout |
| L3 | lab |
| L4 | lab |
| X1 | fallback |

Having `checkout` in the service name does not let `lab` samples skip the first index to enter `checkout`.

### Step 2: apply model exclusions and quota

| ID | Outcome in model |
|---|---|
| L1 | Excluded by `lab` exclusion from indexed set |
| L2 | Eligible; consumes part of `lab` quota |
| P1 | Not subject to `lab` quota; follows `checkout` policy |
| L3 | Eligible; consumes remaining `lab` quota |
| L4 | Eligible by filter, but exceeds exhausted `lab` quota |
| X1 | Follows `fallback` policy |

Here both L1 and L4 can be absent from `lab` search results, yet for different reasons. Turning off the `info` exclusion does not solve quota exhaustion; raising the quota does not carry L1 past its exclusion.

### Step 3: design distinguishing tests

For L1, check the actually effective exclusion. For L4, check quota and timeline. For P1, if queries only select `lab`, verify index scope first.

Write a short card:

```text
Sample ID:
Predicted reason for absence:
Evidence needed to confirm:
Competing hypothesis:
Distinguishing test:
Bounded conclusion:
```

### Step 4: propose a verifiable change

Suppose L1 is a business event that must be kept, L4 is an error needing investigation, and the team still wants to reduce successful health checks.

Propose:

1. How to distinguish business events from health checks.
2. Appropriate routing and exclusion order.
3. How to protect essential data against quota risk.
4. Storage or retrieval path for non-indexed logs.
5. Fresh samples and control samples for acceptance testing.
6. Usage metrics and assets to monitor post-change.

No single quota or percentage is universally required for the answer. Your solution should justify policy using operational needs and maintain verifiability.

### Step 5: separate live stream from history

After changing the model policy, emit new IDs such as L5 or L6 to test. Old L1 and L4 must be evaluated against their historical storage.

Write separate conclusions for these two scopes. Do not cite L5 appearing as proof that L1 recovered automatically.

## 17. Closure criteria and support escalation package

An issue can close when root cause and outcome are sufficiently explained for the assigned scope, not simply because a screen started showing a log.

Verification checklist:

| Item | Evidence to record |
|---|---|
| Original sample | Identifier, timestamp, and post-processed attributes |
| Query scope | Org, site, source, query, and viewer |
| Root cause | Verified configuration or condition |
| Remediation | Values or scope modified |
| New logs | Results in Live Tail and expected search path |
| Control sample | Out-of-target group still behaves as designed |
| Usage | Impact tracked in explicit units |
| Historical logs | Retrieved, no archive available, or unverified |
| Owner | Person tracking remaining items |

If unresolved, hand off a small, targeted evidence bundle:

```text
Symptom:
Share-safe processed sample log:
Absolute timestamps:
Organization and site:
Query and selected sources:
Relevant index/exclusions at target time:
Quota status:
Verified permissions:
Tests performed and results:
Remaining unexplained items:
```

You do not need to send full application data or credentials to prove a filter issue. Pick samples sufficient for the responsible party to reproduce the reasoning.

If historical config is unavailable, state that limitation explicitly. Support should not have to assume current config matches what was active when the sample arrived.

A closing statement can read:

> New logs are searchable under the updated policy in the lab scope; control samples continue following policy. Historical records do not reappear retroactively after the change and are being evaluated via archives. There is no basis to conclude recovery of history outside the verified window.

This phrasing maintains the clear boundary between restoring a stream and recovering historical data.

## 18. Prevent recurrence through policy tests and search context

After the investigation, pick preventive actions aligned with the root cause:

| Confirmed root cause | Preventive action to consider |
|---|---|
| Saved View missing needed source | Update scope and usage documentation |
| Timezone or remapping error | Normalize timestamps and test timezone samples |
| Overly broad routing or exclusion | Test positive, negative, and overlapping samples before edits |
| Quota exhausted by noisy source | Add early alerts, regrouping, and response ownership |
| Permissions misaligned with role | Scope permissions cleanly and test with intended user |
| No path to retrieve old logs | Review retention, archive requirements, and access checks |

A policy test suite should cover:

- Logs required for troubleshooting.
- Logs intentionally reduced from search.
- Logs missing or carrying invalid attributes.
- Logs matching multiple rules.
- Logs before and after pipeline changes.
- Timestamps with explicit timezones.

These samples convert a vague goal like "keep important logs" into testable behavior. You do not need to ingest everything just to guard against a faulty filter; identify valuable data groups and express them accurately in policy.

On-call teams should also keep a reading checklist before requesting changes:

```text
Right sample log?
Right timestamp?
Right organization and site?
Right query and source?
Right index per routing?
Which exclusion is active?
Quota state at that time?
Viewer permissions?
Where is historical retention?
```

Seeing a log in Live Tail is a valuable starting point. An investigation is complete when the team can explain why a specific record appears or disappears from search results, and prove the remedy meets operational needs without masking historical data limits.