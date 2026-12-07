# Exception Replay and Error-Time State Data

A stack trace shows a code path related to an error, yet rarely answers what values variables held or why execution entered that branch. Exception Replay adds execution context and variable snapshots for supported exceptions, giving investigators richer evidence directly inside Error Tracking.

The name "Replay" does not mean Datadog automatically resends requests, replays transactions, or rolls an entire process back in time. In this workflow, operators inspect data captured around a single exception occurrence and use it to form hypotheses and build appropriate reproduction cases.

## 1. What Does Exception Replay Add to Error Tracking?

| Source | Question Typically Answered |
| --- | --- |
| Error Tracking issue | Which errors are grouped together and what is their impact? |
| APM trace | How did the request flow across services/dependencies? |
| Stack trace | Which frames were involved in the reported error? |
| Exception Replay snapshot | Which state values were captured at relevant frames/locations? |
| Business logs | Events and outcomes actively logged by the application |

Per current Datadog documentation, Exception Replay supports APM exceptions for listed runtimes; it does not apply directly to all Logs or RUM error sources. An issue having a stack trace does not prove it has replay data. [Exception Replay in Error Tracking Documentation](https://docs.datadoghq.com/error_tracking/backend/exception_replay/).

The goal is closing the gap between "we know an error occurred" and "we know the exact conditions of an occurrence." A snapshot remains bounded observational evidence, not a complete root cause conclusion.

## 2. Understanding "State at the Time of Error" Properly

Data may include local variables, parameters, and frame details captured per runtime mechanics. Read them together with capture location and timestamp.

Do not assume a snapshot is:

- An atomic freeze-frame of every thread in the process.
- The entire heap or all fields of every object.
- The full request body and dependency responses.
- Exact database state at that instant.
- A mutation history of every variable prior to the exception.

For example, seeing `itemCount` equal to `0` in a captured frame is evidence at that frame and capture instant. It does not show where it became `0`, whether another thread modified it, or whether every occurrence in the issue holds the same value.

Across multiple frames or samples, never stitch values from different occurrences into an imaginary state of one request. Keep sample IDs, related trace/span IDs, `version`, and timestamps explicit during investigation.

## 3. Prerequisites to Check Before Use

Key factors:

| Area | What to Verify |
| --- | --- |
| Error source | Exception comes from APM and a supported instrumentation path |
| Runtime/SDK | Language, SDK version, and runtime limitations |
| Agent/site | Agent and Datadog site support the feature |
| Enablement | `env`/`service` actually has it enabled via the right config path |
| Remote Configuration | Required for corresponding in-app enablement/management paths |
| Identity | `service`, `env`, `version` match the running artifact |
| Snapshot data | Log ingest/index pipeline and read permissions meet requirements |

Default, UI-based, and environment-variable enablement paths can have different version requirements. Never apply one enablement path's minimum version blindly to all others. Check the setup matrix for your exact SDK/Agent pair.

A manual enablement setting might be:

```text
DD_EXCEPTION_REPLAY_ENABLED=true
```

This is an illustrative snippet, not a substitute for APM, Agent, identity, and support prerequisites. If runtime config requires a restart/rollout to take effect, editing a manifest will not update old running processes. Also check which config source takes precedence rather than relying solely on a UI toggle.

## 4. Understanding the Snapshot Data Path

Picture it as:

```text
Exception occurs on a supported APM path
    ↓
SDK selects/captures context per mechanics and limits
    ↓
Redaction and data limits applied at collection path
    ↓
Snapshot shipped as log data linked to APM
    ↓
Ingest / index / retention per configuration
    ↓
Error Tracking displays sample with replay context
```

Because snapshots and spans follow related yet distinct storage/search paths, a trace can remain while the snapshot expires, or a snapshot may be captured yet hidden by current permissions, timeframes, or index filters.

Exception Replay snapshots use `source:dd_debugger` per Datadog documentation. Inspect that log route rather than checking only application business log files. Index configuration must retain expected records without an earlier catch-all or filter dropping them unintentionally.

Logs enter the first matching index; exclusion filters can drop logs from indexing. An index placed after a catch-all cannot rescue logs already routed earlier. [Logs Indexes Documentation](https://docs.datadoghq.com/logs/log_configuration/indexes/).

Do not extend retention broadly for all logs just to fix a snapshot gap. Identify the exact source, scope, and storage requirements first.

## 5. Start Investigating From an Issue and a Specific Occurrence

When reviewing an error:

1. Select the right `service`, environment, and time range.
2. Open the issue and read error type/message and samples.
3. Identify samples carrying Exception Replay data.
4. Record `version`, timestamp, process, and related trace/span.
5. Open provided stacks/frames and variable data.
6. Compare against source code of the matching artifact.

The Datadog-documented query to find errors with captured debug data is:

```text
@error.debug_info_captured:true
```

Use it in the appropriate Error Tracking Explorer combined with `service`/`env` scope and timeframe. Confirm exact field syntax and UI behavior in your active source rather than turning it into an arbitrary log query expecting identical results.

An issue can span samples across multiple versions. Pick the exact occurrence you want to explain, especially during rolling deployments. The latest sample in an issue does not automatically represent every request on the new release.

## 6. Linking Stacks to Exact-Version Source Code

Source Code Integration renders code previews and captured values in relevant source context. Reliability depends not only on filenames, but on matching the commit/build of the running artifact.

Example error path:

```text
UnitPriceCalculator.calculate
OrderPricingService.quote
OrderController.create
```

If source preview points to a branch newer than production, lines or local variables may have shifted. Cross-check `version`/deployment against repository references before interpreting.

Reported stacks also follow tracer semantics. Datadog notes that the stack on an error span may capture where the error was handled rather than always the exact throw site across every language/version. Never ignore cause chains or assume the top displayed frame created the root cause. [Stack Traces in Error Tracking Documentation](https://docs.datadoghq.com/tracing/error_tracking/stack_traces/).

Read from meaningful application frames upward to callers to trace where inputs came from. A framework frame recording the exception is often an observation boundary, not the code needing edits.

## 7. Reading Null, Redacted, and Missing Data Differently

| Display / State | Correct Interpretation |
| --- | --- |
| Explicit `null` captured | Variable/field actually held `null` at capture point |
| Redacted | Value was masked; real value is unknown |
| Truncated / limited | Partial value per capture/serialization limits |
| Variable missing | Possibly out of scope, unselected/uncaptured, or missing runtime info |
| Capture / evaluation error | Error reading or representing the value |
| No snapshot for occurrence | No state evidence via Exception Replay for that occurrence |

Do not turn "redacted" into an empty string in a reproduction case, nor fill `null` for every missing variable. Those choices fabricate inputs unsupported by the snapshot.

If a collection displays partially, never treat it as the entire collection. If a count/size was captured, read that too—still verifying its meaning against tool limits.

Variables can mutate across processing steps. Compare values only when you know which frame/location and occurrence they belong to. "Same variable name" across two methods does not make them the same object.

## 8. Redaction Is Part of the Evidence

Exception Replay enforces data scrubbing, including modes and identifier/type rules per runtime capabilities. Strict and Targeted modes differ in what they collect/mask; field names, data types, and sensitive patterns affect what appears.

Use scrubbing documentation to understand policies and verify with test data; never weaken modes or relax identifier rules simply because a field appeared masked during investigation. Often the question can be answered with numbers, Booleans, or classification labels instead of raw text. [Sensitive Data Scrubbing Documentation](https://docs.datadoghq.com/tracing/live_debugger/sensitive-data-scrubbing/).

For example:

| Question | Data Usually Sufficient to Start |
| --- | --- |
| Did division by zero happen? | Captured divisor or count value |
| Was fallback taken? | Boolean or branch outcome |
| Did a list exceed a threshold? | Appropriate count/size |
| Which exact token was used? | Usually unnecessary to start; check auth status and safe metadata |

Snapshots are application data requiring proper access control and retention. When writing reports or tests, extract only needed properties or craft synthetic inputs preserving failure characteristics rather than copying raw production context elsewhere.

## 9. Example: Exception Caused by Violating a Data Invariant

Illustrative Java code:

```java
BigDecimal calculateUnitPrice(BigDecimal total, int itemCount) {
    return total.divide(
            BigDecimal.valueOf(itemCount),
            2,
            RoundingMode.HALF_UP);
}
```

Suppose the team sees an `ArithmeticException` sample whose snapshot records:

```yaml
service: orders-api
env: staging
version: 2.7.1
frame: UnitPriceCalculator.calculateUnitPrice
observed_variables:
  itemCount: 0
  total: REDACTED
  fallbackUsed_in_related_frame: false
```

This is an illustrative note template, not an actual Datadog snapshot schema. `fallbackUsed` in a related frame should only be used once confirmed to belong to the same occurrence with matching semantics.

You can narrowly conclude that the divisor `itemCount` was `0` in this observed execution, consistent with division by zero. You cannot yet conclude every error in the issue shares this cause or what specific value `total` held.

Follow-up questions:

- Does `calculateUnitPrice`'s contract permit empty orders?
- Was caller validation bypassed along some branch?
- Is `itemCount` raw input, post-filter count, or post-error-removal count?
- Did a code/config change in this version alter count handling?
- Could concurrency or state updates alter count unexpectedly?

Never "fix" this by silently turning `0` into `1` just to make the exception vanish. Implement proper business behavior—either rejecting invalid inputs or handling empty orders per explicit contract.

## 10. From Snapshot to a Safe Reproduction Case

A capture may reveal one crucial condition while omitting most of the environment. Build a minimal test from the known invariant:

```text
Synthetic input:
  itemCount = 0
  total = a valid synthetic amount for testing

Execution path:
  invoke the same method/caller per the contract under test

Pre-fix expectation:
  reproduce the matching failure or confirm missing conditions

Post-fix expectation:
  empty-order behavior follows contract without invalid division
```

If it fails to reproduce, do not guess extra values into the snapshot just to force an exception and call it the same bug. Document what is missing: config, dependency state, transformed data, concurrency, or lifecycle.

For concurrency bugs, a single snapshot may not reveal event ordering across threads. Gather additional evidence such as log timelines, trace relationships, lock states, or targeted concurrency tests.

For external service failures, use synthetic data and stubs/test environments to reproduce response types or timeouts. Never replay real production transaction requests merely because the feature name includes "Replay."

## 11. Do Not Confuse New Captures With Historical Recovery

If the feature was off when an older bug occurred, enabling it today will not recover variables from yesterday's finished requests. It enables capturing future eligible occurrences per SDK mechanics.

Some runtimes must observe an exception first before capturing on subsequent occurrences. Additionally, rate limits, frame types, and capture caps can prevent a snapshot on the very first attempt.

When verifying:

```text
Enablement / config effective timestamp
    ↓
Controlled new exception occurrence
    ↓
Capture conditions actually satisfied
    ↓
New snapshot ingested / indexed
```

Never cite an older stack-only sample to claim enablement failed. Conversely, a stored historical snapshot does not prove a newly deployed process is still capturing after config changes.

## 12. Rate Limits Make Snapshots Differ From Error Counters

Exception Replay enforces capture limits to control overhead. SDKs also expose settings for capture intervals, frame counts, or analysis limits depending on language and version. Read docs for your exact runtime instead of copying settings from another SDK. [Java SDK Configuration Reference](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/).

Consequently:

- An issue with thousands of occurrences may hold only a handful of snapshots.
- Snapshot count is neither error count nor failed-request count.
- Visible snapshots are not automatically a random sample representing all input variants.
- A frame lacking variables may reflect capture limits, not that the frame never executed.

For example, 10,000 errors and 2 snapshots do not justify concluding "only 2 requests had unusual variable values." You can only state two captures were observed under current limits.

Use Error Tracking/traffic metrics to measure impact and snapshots to explain concrete cases. If coverage is missing for a specific hypothesis, consider a targeted logpoint/probe in supported environments rather than dropping all capture limits globally.

## 13. Workflow When Replay Data Is Missing

| Symptom | What to Check |
| --- | --- |
| Issue comes only from Logs or RUM | Those sources do not automatically fall within APM Exception Replay scope |
| APM errors exist without snapshots | Enablement, support, new occurrences, and capture limits |
| Snapshots on old version, missing on new | Rollout, differing SDK/runtime, identity, and config effective time |
| Some frames lack variables | Scope/symbols, frame exclusions, and capture limits |
| Variables appear masked | Redaction modes/identifier/type rules and test inputs |
| Debug capture metadata exists but won't open | Permissions, time range, index/retention, and data linking |
| `source:dd_debugger` logs missing in search | Ingest/index route, exclusion filters, quotas, and timeframe |
| Capture does not arrive on first hit | Runtime may wait for next occurrence plus rate limiting |
| Only certain instances capture | SDK, Agent, config, and artifact differences per group |

Never change every component at once. Isolate step by step: supported source → effective config → capture → upload → indexing → permissions/search. Each step needs its own piece of evidence.

When checking diagnostic logs, keep scope and duration minimal. Never paste full startup environments or snapshots into public reports just to debug a config flag.

## 14. Combining With Logpoints, Traces, and Profiling

Each tool has different strengths:

| Tool | When to Use |
| --- | --- |
| Exception Replay | Need context from supported exceptions |
| Live Debugger logpoint | Need to observe a condition/branch that doesn't necessarily throw |
| Dynamic span/tag | Need added timing boundaries or classification inside traces |
| APM trace | Need service/dependency call path and request impact |
| Continuous Profile | Need code consuming CPU, allocations, or waiting on resources per supported profile |

Live Debugger lets you place conditional observation points with Debug Session lifecycles. It does not become a full record of every error; manage rate limits, locations, capture size, and data carefully. [Live Debugger Documentation](https://docs.datadoghq.com/tracing/live_debugger/).

For instance, seeing `itemCount=0` does not show which step set it to `0`. You can add a logpoint logging only the count and branch label at an earlier processing boundary within a controlled scope—no need to capture the whole order at every line.

If a snapshot only shows a thread waiting, use traces/profiles/runtime evidence to identify wait durations, dependencies, or locks. Local variables are not timing measurements or proof of cross-thread scheduling.

## 15. Verifying the Fix With Data and Behavior

After confirming the cause:

1. Write verification tests from known invariants/paths using synthetic data.
2. Fix logic per business contract.
3. Test normal, boundary, and related failure cases.
4. Deploy through managed rollout, noting `version` and timestamp.
5. Compare error rates/occurrences under appropriate workload.
6. Verify new requests traverse the fixed branch.
7. Confirm failures were not silently converted into wrong business outcomes or different bugs.

In the empty-order example, the fix may be explicit validation or supporting empty orders by design. Post-fix checks must validate HTTP status/outcomes, appropriate messages, and execution paths—not merely confirm `ArithmeticException` disappeared.

Having no new snapshots after a fix does not prove the bug is gone, because capture can be rate-limited. Rely on error metrics and traffic independent of snapshot counts, alongside the previously failing reproduction case.

For rare or batch-triggered errors, note the required observation window. Resolving an issue must rest on deployment and team verification evidence—not just an empty Variables panel.

## 16. Managing Data, Permissions, and Configuration Lifecycle

Collection state and storage state are separate concerns:

```text
Stop new captures
    ≠
Delete stored snapshot data
```

When changing settings or disabling capture, confirm it took effect on the exact `service`/`env`/process. Old visible records may reflect retention; missing new records may reflect rate limits. Use timestamps to tell them apart.

For an incident, the investigation record should contain:

| Item | Purpose |
| --- | --- |
| Issue/sample/trace links | Keep evidence traceable |
| `service`/`env`/`version`/timestamp | Avoid mixing distinct occurrences |
| Key frames and values | State observed conditions |
| Redacted/missing fields | Bound conclusions |
| Hypothesis and reproduction case | Connect evidence to action |
| Fix and deployed version | Verify outcome |
| Owner and config review date | Govern ongoing data collection |

Do not copy raw snapshots into every ticket or message. Use permissioned links and minimal summaries; keep diagnostic artifacts compliant with active data policies.

## 17. Common Premature Conclusions

| Premature Conclusion | Correction |
| --- | --- |
| Replay automatically re-executes failed requests | It is a workflow for inspecting captured context, not re-running transactions |
| Enabling today recovers locals from yesterday's errors | Data exists only if captured for eligible occurrences |
| Having a stack guarantees replay data | Source, support, and capture rules must all be met |
| Snapshot captures the whole process atomically | It is a bounded capture of selected context |
| Missing field means null | May be redacted, out of scope, missing, or capped |
| Every sample in an issue shares identical state | Inspect individual occurrences and grouping |
| One snapshot proves every error shares the same cause | It directly proves only the captured case |
| Snapshot count equals failed request count | Rate limits and capture policies decouple the two units |
| No new snapshots means the fix succeeded | Verify traffic/error metrics and reproduction cases |
| Relaxing redaction is the first step to debug | Prefer numbers/Booleans/categories sufficient for the goal |
| If trace exists, snapshot must exist | Retention, indexing, and permissions can differ |
| Changing divisor 0 to 1 fixes the bug | Must preserve the actual business contract |

## 18. Hands-On Exercise

In a supported test environment, use an APM error that can be triggered controllably with synthetic data.

Steps:

1. Record runtime/SDK/Agent, `service`/`env`/`version`, and how Exception Replay is enabled.
2. Verify the snapshot log pipeline, retention, and needed read permissions.
3. Trigger a suitable new occurrence, checking runtime capture limits before expecting data.
4. Locate a sample with replay, recording timestamp, `version`, and related trace/span.
5. Inspect a frame with key variables, distinguishing true values from redacted/missing/truncated.
6. Compare against source from the deployed artifact—never use another branch to explain line numbers.
7. State a hypothesis from narrow evidence and build a minimal synthetic reproduction case.
8. Fix per contract and test normal plus relevant edge cases.
9. Verify post-deploy results via traffic/errors rather than snapshot count alone.
10. Document confirmed facts, missing data, and ongoing collection config governance.

The exercise succeeds when you can use a snapshot to explain a concrete failure condition, articulate the limits of captured state, and turn that evidence into a verification test and contract-accurate fix.