# Investigating Missing Logs Even When the Agent Reports Sent

The Agent reports logs sent, yet a record you need does not appear in search. If you immediately restart the Agent, rotate the API key, or resend the entire file, you may generate more data while still not knowing where the issue lies.

Clarify at what level "Agent sent" is actually evidenced, then trace site, organization, timestamp, post-pipeline fields, index routing, and search permissions. Sometimes the data arrived but the query does not match; other times the send counter only reflects other sources.

This lesson builds an evidence-based investigation workflow with a small test probe. The goal is to find the record or identify the last confirmed stage, rather than forcing every empty search to look like a collection failure.

## 1. Learning objectives

After this lesson, you can:

- Distinguish global Agent send counters from evidence of a specific record.
- Verify the right organization, site, and logs pipeline.
- Spot post-processed timestamps, `service`, or `status` causing query mismatches.
- Separate ingestion, indexing, retention, permissions, and result sets.
- Use a marked lab probe to verify each stage.
- Pick remediation matching the confirmed cause.
- Document findings and limits without claiming historical recovery beyond evidence.

You should understand the data path from source to Agent, pipeline, and index. No production edits or new permissions are required to perform read checks within your assigned scope.

## 2. "Agent sent" may not refer to the record you are looking for

| Available evidence | What does it support? | What is still unproven? |
| --- | --- | --- |
| Agent service is running | Process is alive | Target file/container is being read |
| Processed-logs counter increased | Data passed through an Agent processing scope | Target record was part of that traffic |
| Send counter or connectivity looks good | Sending activity within measured scope | Record is indexed where you are searching |
| Another source appears in Datadog | At least one data path works | Target source's pipeline is also working |
| Marked record appears | Evidence that specific record reached observation stage | All records or all replicas are complete |

First, record the exact level of evidence. Never use a cumulative counter since Agent startup to confirm a single newly created record.

### Counters also have a time scope

If the Agent recently restarted, counters may have reset. If an error ended earlier, old error totals may linger. Inspect changes within the investigation window and new errors, not just an absolute number.

## 3. Choose an identifiable record

Use a known source record or an authorized lab probe. Know:

```text
Identifiable content or marker.
Source file/container/pod.
Source write timestamp and timezone.
Expected service, env, and source.
Expected policy to retain or drop the record.
```

Putting a marker in `message` alongside a lab attribute helps search across different representations. Do not use tokens or personal data as markers.

If the target record contains sensitive data, use a reference ID and redacted fixtures for testing. Never copy real payloads into every diagnostic tool.

### Expectations for the record must match policy

If an index retains only one category of data, a probe outside that category may intentionally not be indexed. Establish expectations before judging.

Do not change severity to `error` in production just to force a probe past a filter. Pick a lab source and appropriately configured scope.

## 4. Confirm source and collector before diving into queries

Check whether the record actually exists in the file or stdout/stderr assigned to the Agent.

Common possibilities:

- Application writes to a different path than configured.
- Host file is not mounted into the Agent container.
- Pod moved nodes while the investigator checks a different Agent.
- Source is excluded or a collector rule drops the record.
- File rotated or read-state offset differs from assumptions.
- Final line lacks a newline or multi-line buffering is waiting to flush.

Even if send counters keep rising from other sources, any of the above can still be happening.

### Check the logs section specifically

On a suitable deployment:

```bash
sudo datadog-agent status
```

In containers or Kubernetes, run the corresponding command on the right Agent. Look for log sources, read permissions, collection activity, and forwarding errors per the version's output.

Do not treat a passing CPU check as proof the logs pipeline collected the record. Different streams have separate responsibilities.

## 5. Check site, organization, and destination

An Agent may send to a different site or organization than the UI screen you are viewing. A valid key does not automatically belong to your project's organization.

Verify:

- Target organization assigned to receive data.
- That organization's site.
- Reference of the API key actually used by the Agent.
- Effective configuration of the logs pipeline.
- Any endpoint overrides, proxies, or forwarding hops.

A single key-validity check may miss picking a secret belonging to a different organization on the same site. Manage key provisioning and verify where data actually lands.

### Do not infer logs from metrics

Metrics may arrive while logs have separate configuration or endpoints. Check the missing pipeline specifically, not just a `site` setting in one file.

Do not print keys to compare them or test sending a key to multiple hostnames. Use secret references, non-secret metadata, and verified destinations.

## 6. Strip query conditions in purposeful order

Stay within the data scope you are authorized to read, then start searching for the marker with minimal uncertain filters.

Example searching message:

```text
"missing-log-probe-001"
```

If the field is already parsed:

```text
@lab_event_id:"missing-log-probe-001"
```

Do not immediately include `service`, `env`, and `status` if those exact fields are suspected of mis-remapping.

Once the record is found, open it fully to read actual values, then add conditions back one by one:

```text
service:checkout-api

env:production

status:error
```

The lines above illustrate individual dimensions to verify, not a mandatory query for every probe source.

### Change one dimension at a time

If you drop multiple filters and widen time at once, you may find the record yet not know which condition previously excluded it.

Record the query before, query after, and actual values on the found record. That confirms root cause with evidence instead of a lucky guess.

## 7. Timestamp is a common culprit

A newly sent record might carry an old timestamp from its payload. A date remapper might select a different field than you expect. Source clocks or timezones might also be wrong.

Check:

```text
Source timestamp.
Parsed time field.
Record's canonical timestamp.
Absolute range being searched.
UI timezone.
Receive or send time if evidence exists.
```

For instance, 16:00 Vietnam time corresponds to 09:00 UTC. Entering 16:00 into a selector interpreted as UTC searches a completely different time.

### Delayed data differs from wrong timestamps

Delayed data arrives later yet still carries the true event time. A wrong timestamp places the record in an inaccurate window.

Widen time based on a grounded hypothesis. Do not search an entire month before checking a seven-hour offset or an epoch field using the wrong unit.

Do not assume all late logs are accepted or that old records can be reprocessed after fixing a parser. Check the actual stream's limits.

## 8. Service, env, and status may have changed in the pipeline

An input record with `app=checkout` may end up with `service:checkout-api` after remapping. A source using `env:prod` clashes with a query using `env:production`. A `level=ERROR` field might not be mapped to `status:error`.

Such mismatches cause narrow queries to return empty even when the record is present.

| Dimension | What to compare |
| --- | --- |
| `service` | Canonical post-pipeline value, legacy names, and change timestamps |
| `env` | Tag vs. custom attribute, actual value |
| `status` | Canonical severity vs. `level` field left in payload |
| Request/trace ID | Format, type, and preservation across processors |
| `message` | Was it remapped, masked, or altered? |

If a marker inside `message` was altered, try a lab attribute designed to stay intact. If neither remains, inspect pipeline previews with fixtures and processing scope.

### Check the contract before editing

The query might be using an old name, or the pipeline might be transforming it wrong. Finding a mismatch alone does not tell which side needs fixing. Cross-check the service contract and deployment history.

## 9. Index routing and exclusions determine the searchable set

Ingested logs may not be kept in the index you are searching. In standard log routing models, index order and the first matching filter matter.

Check:

- Does the post-pipeline record match the expected index?
- Does a broader preceding index capture the record first?
- Does the target index have an applicable exclusion filter?
- Are there relevant quotas or indexing stop conditions?
- Does the retention window still cover the record?

Do not assume a record dropped by an exclusion filter in one index falls through to a subsequent index.

### Not indexed differs from not ingested

A record may have passed processing and still feed other configured paths, such as a real-time view, archive, or log-based metrics.

However, do not assert an archive or metric exists just because a record was ingested. You need configuration and data evidence for each path.

Changing exclusions to retain more logs affects cost and volume. First verify whether current policy matches intent; never toggle "keep everything" just to hunt down an unclear issue.

## 10. Viewer permissions and scope

Two people can run the exact same query and see different datasets due to organization, index, permissions, or UI state.

Check:

- Is the viewer in the right organization?
- Which data scopes are selected?
- Do they have read access to the required indexes or sources?
- Are local filters or group selections active outside the query string?
- Is a column hidden or does the record truly lack the field?

Open full records when inspecting content. A field absent from default columns is not a missing field.

If permission help is needed, provide exact scope and needs to the administrator. Never treat shared links as auto-granting permissions, and do not widen permissions broadly just to make everyone's screen match.

## 11. Use a real-time view to narrow down when supported

An appropriate real-time observation view can verify new records entering the stream, even while index questions remain unresolved.

Before using it as evidence, know:

- Which dataset does it show?
- Are limits or sampling active?
- Which filters and permissions apply?
- Can you reliably recognize the probe?

Seeing the probe in real time supports that the record reached that stage. It does not prove the record was retained for long-term search.

Missing the probe on a capped screen is also not enough to conclude non-ingestion. Combine with collector status and evidence from other stages.

## 12. Create a small probe in a configured lab source

If an authorized lab file source exists and is expected to be retained, the following PowerShell example appends one new record. Update the path to match the actual lab source; never use production files.

```powershell
$labLogPath = 'C:\lab\logs\app.log'
if (-not (Test-Path -LiteralPath $labLogPath)) {
    throw 'Must select a lab file configured for the Agent.'
}

$probe = [ordered]@{
    timestamp = (Get-Date).ToUniversalTime().ToString('o')
    level = 'info'
    message = 'missing-log-probe-001 collection verification'
    lab_event_id = 'missing-log-probe-001'
}
$line = $probe | ConvertTo-Json -Compress

[System.IO.File]::AppendAllText(
    $labLogPath,
    $line + [Environment]::NewLine,
    [System.Text.UTF8Encoding]::new($false)
)
```

The probe contains no secrets. The marker appears in both `message` and an attribute to easily inspect processing layers.

### What to know before evaluating

- Can the Agent see that host path per configuration?
- Is the source ready to read new records?
- How does the pipeline preserve or transform the marker?
- Does this lab `info` record match the intended index policy?
- What expected latency covers collection, flush, forwarding, and querying?

If policy drops this record, not finding it may be by design. Pick a matching test or record that conclusion; do not assume every probe passes every index.

## 13. Record evidence at each stage of the probe

| Stage | Evidence wanted | If missing |
| --- | --- | --- |
| Source | Line with marker, timestamp, and newline | Check write method and path |
| Agent read | Active source, no related errors, scoped read activity | Check permissions, filters, rotation, or multi-line |
| Forwarding | No new errors in window, matching send evidence | Check network, key, site, and queue |
| Processing | Fixture or record showing post-pipeline fields | Check parser, remapper, and shifted timestamps |
| Index | Matching routing and retention policy | Check order, exclusions, quotas, and retention |
| Search | Probe found with explicit query and time | Check permissions, scope, and UI state |

Some steps only offer indirect evidence in your environment. Note that clearly rather than presenting them as direct observation of every record at every stage.

Do not spam thousands of probes to compensate for missing evidence. One record with a clear marker and timestamp usually suffices to pick the next check.

## 14. Three different outcomes requiring different actions

### Found after removing the service filter

The record was remapped to a new `service`. Check whether the rename was intentional, then update the query or fix the pipeline per contract.

No need to resend files just to fix an outdated query.

### Ingestion evidence exists, but index drops it per policy

This may be intended behavior. If investigations require keeping that record type, review retention scope with owners along with data and cost impact.

Do not call non-indexing an Agent bug when evidence shows the send path works.

### Agent has not read the target record

Global Agent send counters reflect other sources. Focus on the target source's path, permissions, filters, node, or file state.

Do not edit indexes to solve a record that never reached ingestion.

## 15. Avoid actions that erase tracks

Before having a clear hypothesis, avoid changes that hinder reconciliation:

- Repeatedly restarting without preserving current timestamps and errors.
- Clearing read state or offsets to retry.
- Resending an entire large file.
- Changing collector, pipeline, and index layers simultaneously.
- Enabling "retain all logs" or disabling broad policies just to find one record.

Such actions can create duplicates, inflate costs, reset counters, or make history hard to explain.

When making a fix, record scope, reason, and verification criteria. Then use new data to validate while documenting which historical gap may remain.

## 16. Verify recovery and old-data boundaries

After fixing, check:

- New records from the exact source are read.
- `service`, `env`, `status`, and timestamp are accurate.
- Expected query finds them under proper permissions.
- Index and retention policy match design.
- New errors or backlogs do not persist in the monitored window.

A new probe arriving does not prove old records were backfilled. Data dropped at source, exceeding buffer limits, or never archived may no longer exist to recover downstream.

Editing parsers or filters does not rewrite all history automatically. If re-reading is requested, check source retention, supported features, and impact before acting per procedure.

## 17. Prepare an evidence package for support

A report can include:

```text
Question and target record:
Expected service / env / source:
File, container, or pod origin:
Agent and version:
Site / organization:

Source timestamp and timezone:
Absolute query range:
Query and data scope:

Evidence record exists at source:
Evidence Agent read and sent, with counter scope:
New errors in window:
Post-pipeline fields or representative fixture:
Index routing / exclusion / retention checked:
Viewer permissions and UI state:

Last confirmed stage:
Unknowns remaining:
Changes tried and outcomes:
Whether a new probe arrived:
Old data range that may be missing:
```

Do not send API keys, tokens, or sensitive payloads. If redacting a fixture, preserve enough structure and character types to reproduce parsing issues, and state clearly what was replaced with dummy values.

State the next question to confirm. "Have not confirmed whether index retains this record" is far more actionable than a blanket claim that "Datadog lost logs."

## 18. Thought exercise

An Agent's total logs-sent counter is rising. The target record belongs to a Pod that just moved nodes. The query uses the old `service`, `status:error`, and last 15 minutes. The payload carries a timestamp from two hours earlier. The organization also has index exclusions for certain record types.

Order the checks:

1. What does the total logs-sent evidence still fail to prove about the target record?
2. How do you pick the right Agent and source after the Pod moved nodes?
3. With which conditions should you start searching for the marker?
4. How should you check timestamp and timezone?
5. If the record is found under a new `service`, what must you verify before editing the query or pipeline?
6. When do you check index exclusions and permissions?
7. Why should you not immediately resend the entire file?
8. What does a successful new probe let you conclude about the present, and what does it not conclude about history?

Your answer meets expectations when it verifies stage by stage, avoids using global counters as 1-to-1 proof, and separates query mismatches from uncollected data.

## 19. Self-check

1. How must "Agent sent" be tied to scope and time?
2. Why does a valid key not prove data went to the right organization?
3. How can post-pipeline fields cause an old query to miss?
4. How does delayed data differ from a misinterpreted timestamp?
5. How do index exclusions differ from collector drops in searchability and recovery?
6. How can permissions and UI state make two people see different results?
7. What conditions does a probe need for meaningful results?
8. Which changes can erase investigative tracks mid-troubleshooting?
9. What evidence confirms the current path recovered without overclaiming about old data?

Answer with a target record, an absolute query, and the last stage with evidence. Investigation works best when you know exactly where a record lost its trail or which condition kept it outside the active view.