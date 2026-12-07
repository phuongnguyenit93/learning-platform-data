# Verifying Logs Before and After Processing and Preventing Loss of Critical Fields

A pipeline can run without reporting errors yet strip leading zeros from a request ID, convert duration units wrongly, or drop part of a stack trace. The record still appears in search, so merely checking "logs exist" will not catch those changes.

Verification before and after processing must rest on a field contract: which values must be preserved, which are transformed, and which data must be intentionally removed. Results also need testing in queries, routing, and the downstream consumers that actually use them.

This lesson explains how to build fixtures, compare semantically, check each boundary, and confirm with new records. All samples are synthetic data; never use real secrets or real user payloads to test rules.

## 1. Learning Objectives

After this lesson, you will be able to:

- Categorize fields into must-preserve, transformed, optional, and must-drop.
- Compare records semantically rather than comparing raw JSON strings.
- Verify timestamps, numeric types, units, IDs, and stack traces.
- Spot fields lost due to naming conflicts or nested structures.
- Distinguish parser preview from live data that passed through all pipelines.
- Verify downstream consumers and coverage after changes.
- Document evidence boundaries and historical data handling capabilities.

You should understand that parsing, remapping, type casting, and indexing are distinct steps in the log lifecycle.

## 2. Start with a Field Contract

Not every difference is a bug. Turning `level=ERROR` into canonical status `error` is a desired change. Removing a synthetic test token is also a required outcome. Conversely, turning ID `000123` into number `123` can break correlation.

| Group | Question | Example |
| --- | --- | --- |
| Must preserve semantics | What must stay intact for investigations? | Request ID, trace context, event instant, HTTP method |
| Transformed | Which conversions are defined? | Seconds to ms, level to standard status |
| Conditionally optional | When may a field be absent? | Field present only on one event type |
| Must drop or mask | What must not remain in output? | Test tokens, passwords, or disallowed data |
| Generated metadata | Which fields come from collector or system? | Source info and observed times per mechanism |

Write the contract before editing processors. Looking only at output and deciding which fields "seem unnecessary" makes it easy to rationalize unintended data loss.

### Preserving Essentials Does Not Mean Keeping All Raw Data

A raw copy can aid verification yet also contain sensitive data. Keep or share only within permitted scope, preferring synthetic fixtures and expected value descriptions.

If a field must be masked, the success criterion is zero disallowed values left in copies within processing scope—not keeping it around for convenient debugging.

## 3. Choose Boundaries to Observe

You may need to distinguish:

```text
A. Record created by application at source.
B. Record read by collector after source steps like multiline.
C. Representative input to the pipeline or processor under test.
D. Preview output of the processor or processing chain.
E. Actual record searchable in Datadog after the processing path.
F. Other configured destinations, such as archives or log-based metrics.
```

Not every boundary provides a user-accessible snapshot. Clearly record what was directly observed, what used a representative fixture, and where evidence is still lacking.

### Why Comparing at the Right Boundary Matters

If a stack trace was split into multiple records at the collector, downstream parsers never received the full trace in one record. Comparing output against a merged fixture will not describe the live path accurately.

If a record is dropped by index exclusion, it may not appear in search even though processors handled it. That is a visibility issue at a later stage, not automatically a field loss inside the parser.

## 4. Sample Fixture with Fields Prone to Corruption

Example lab record:

```json
{
  "lab_event_id": "lp-check-001",
  "message": "Lab checkout failed",
  "event_time": "2026-11-29T16:00:00.123+07:00",
  "level": "ERROR",
  "app": "checkout-api",
  "http": {
    "method": "POST",
    "status_code": "504",
    "route": "/orders/{order_id}"
  },
  "elapsed_seconds": "1.25",
  "request_id": "000123",
  "dd": {
    "trace_id": "1234567890123456789",
    "span_id": "987654321098765432"
  },
  "error": {
    "stack": "java.lang.IllegalStateException: Lab failure\n\tat com.example.Checkout.submit(Checkout.java:42)\nCaused by: java.net.SocketTimeoutException: Lab timeout"
  },
  "authorization": "fake-test-token-001"
}
```

`authorization` contains a synthetic value to test dropping or masking policies. Never replace it with a real token.

Timestamp is an illustrative marker. For live data tests, use an appropriate time and note the timezone to search the right window.

### Outcome Contract for the Fixture

| Field or meaning | Expected outcome |
| --- | --- |
| Lab marker | Remains intact enough to locate the test record within chosen scope |
| Event time | Same instant as `09:00:00.123 UTC` on the example date |
| Service | `checkout-api` per configured remapper |
| Status | `error`, separate from HTTP status code |
| `http.status_code` | Integer `504` |
| `http.method` | Still `POST` |
| `http.route` | Still follows the defined route template |
| `duration_ms` | Number `1,250` per seconds-to-ms conversion |
| `request_id` | String `000123` |
| Trace and span ID | Preserves representation matching source format and correlation mechanism |
| Stack trace | Preserves content and order of sections needed for investigation |
| Test token value | Absent from output within scope requiring masking |

Original fields like `app` or `elapsed_seconds` are kept or removed according to the documented design. Do not treat their disappearance as an error if intentionally mapped and dropped, nor ignore it if loss was unconfirmed.

## 5. Compare Semantically Rather Than by JSON Bytes

Two JSON objects with different key orders can describe the exact same data. A timestamp can change timezone representation while denoting the exact same instant.

Conversely, two similar-looking values can have different meanings:

| Before and after | Assessment per example contract |
| --- | --- |
| Time `+07:00` to UTC same instant | Can be valid |
| `"504"` to number `504` | Valid if intentionally type-cast |
| `"1.25"` seconds to number `1,250` ms | Valid if multiplier and measurement boundary match |
| `"000123"` to number `123` | Wrong for an ID needing preservation |
| `http` object retains only status, loses method | Unintended information loss |
| Test token removed per scope | Valid per policy |

### Do Not Ignore All Order Differences

Object key order usually carries no business meaning. Frame order in a stack trace or element order in a task array can be critical.

Normalize only permitted representational differences. Do not sort every array or strip every timestamp just to make diffs easier.

### Generated Metadata Needs Separate Criteria

Ingestion time or infrastructure identifiers may be generated at runtime. You can verify types and ranges instead of requiring equality with a literal in the fixture.

However, event timestamp, environment, or routing-related sources must not be excluded from checks merely because someone calls them "metadata."

## 6. Verify Timestamp as an Instant

Confirm:

- Which format does the source field use?
- Is there an offset or timezone?
- If epoch, is the unit seconds or milliseconds?
- Which field ends up as the canonical timestamp?
- Do other processors also touch it?

In the sample, `16:00:00.123+07:00` corresponds to `09:00:00.123Z`. That is a representation change, not losing seven hours of event time.

If the timestamp is interpreted under a different default timezone, logs can fall outside the window you search. If epoch seconds are cast to a number and read as milliseconds, the resulting instant can drift dramatically.

Preview must verify the parsed field; end-to-end verification must check that the live record is found at the right instant. A custom `event_time` field still existing does not prove Date Remapper selected it.

## 7. Verify Numbers, Units, and Value Domains

For duration:

```text
Source: elapsed_seconds = "1.25".
After type casting: 1.25 seconds.
After unit conversion: duration_ms = 1,250 ms.
```

Test easy-to-verify values, both small and large. Check numeric kind, decimals, and sign.

### Errors to Catch

- Renaming to `_ms` without multiplying.
- Multiplying sources that already use ms.
- Casting decimals to integer unintentionally.
- Stripping dots or commas wrongly.
- Setting invalid values to `0`, making statistics look artificially better.
- Converting an ID to a number just because it contains digits.

A numeric field existing is not enough; it must have the right unit and represent the right processing phase.

If duration's domain requires non-negative values, test negative values as invalid samples and define handling. Do not take absolute values automatically to turn source bugs into plausible-looking numbers.

## 8. Preserve Request IDs and Trace Context

IDs used to join data must preserve the exact representation of the mechanism in use. Trace IDs, span IDs, or request IDs should not go through numeric arithmetic just to normalize.

### Precision Loss Risk

Some environments represent numbers in forms that do not preserve every large integer accurately. If a long ID is converted to a number and re-serialized, digits can change subtly without readers noticing.

Therefore, for IDs under a string contract, keep strings and inspect the full value—not just prefixes or character counts.

### Tracer Formats Can Vary

Trace IDs can use different formats and lengths depending on SDK or tracing mechanism. Do not truncate IDs, convert everything to decimal, or enforce one fixed length across all sources.

Cross-check against supported correlation formats and live tracer data. A properly preserved field does not by itself prove the corresponding trace still exists in retained data.

### Check Live Linking When in Scope

For a lab request having both logs and traces, try navigating from the record to the trace or cross-checking the same context per configured capability. If the trace is missing, separate ID bugs from sampling, retention, permissions, and APM collection paths.

Do not use "trace_id field exists" as proof that full correlation works.

## 9. Preserve Objects and Stack Traces

### Nested Structures

A processor writing to `http` can drop sibling branches if configuration does not preserve structure as expected. Check sibling fields like `method` and `route` after altering status code.

Do not verify only the field just edited. Adjacent fields are part of the contract too.

### Stack Traces

Compare full error records:

- Is the root exception still present?
- Are key frames preserved in the right order?
- Were `Caused by` or `Suppressed` sections truncated?
- Do newlines render cleanly enough for reading?
- Were multiple independent exceptions merged into one record?

Merely seeing the string `Caused by` is not enough to prove the full stack trace stayed intact. Use fixtures with easily identifiable head, middle, and tail lines.

CRLF vs. LF can be an acceptable representational difference if content and boundaries stay unchanged. Do not normalize by stripping all whitespace if that obscures structure needed for debugging.

## 10. Verify Data That Must Be Dropped or Masked

In the fixture, the fake token must disappear or be replaced according to policy. Check everywhere inside the output scope requiring protection:

- Extracted attributes.
- Retained message or raw text.
- Source field copies after remapping.
- Nested objects or parsed payload strings.
- Related other configured data destinations.

A masked field while message still holds the raw test value fails a whole-record masking requirement.

Do not store real secrets in fixtures or reports for easy comparison. Use tagged synthetic values and explicit criteria.

Masking inside one pipeline does not prove every copy prior to ingestion or outside that pipeline was handled. Document the scope boundaries of your evidence.

## 11. Build a Test Table Instead of One Happy Record

| Scenario | What to verify |
| --- | --- |
| Complete record | Standard contract |
| Missing required field | Observable path, not turned into fake normal data |
| Null or empty | Behavior distinct from zero is preserved |
| Invalid numeric value | No casting or fallback distorting meaning |
| ID with leading zeros or very long | Full string preserved |
| Source and target coexist | Precedence rules do not silently drop unauthorized data |
| Multi-branch object | Sibling fields remain intact per contract |
| Long or multiline stack trace | Full content and boundaries |
| Synthetic sensitive field | Removed across copies within scope |
| Other source | No unintended side effects |

Specify expected output for every field. A blanket PASS mark does not tell others what was actually verified.

If using a fallback parser, separate fully parsed records from records kept merely as unparsed text. Rule-match rate does not automatically equal successful normalization rate.

## 12. Test Step by Step and End-to-End

An individual processor may work yet the overall chain fails because a later step overwrites it or another pipeline interferes.

Verification sequence:

1. Confirm source attribute and real input to the step under test.
2. Test parsing with fixtures.
3. Test remapping along with source-retention or conflict options.
4. Test type casting and unit conversion.
5. Test standard attribute remappers.
6. Inspect final output of the full testable path.
7. Send a new probe through the live collector path.

If the tool only previews part of the flow, state what remains unverified. Do not treat one processor preview as a snapshot of every active pipeline.

### Separate Logic Errors from Data-Path Errors

A probe failing to arrive may stem from collector, site, index, or permissions. A probe arriving with wrong fields may stem from pipelines or live source differing from fixtures.

Locate the record by marker first, then evaluate fields. Avoid simultaneously changing network, parsers, and routing so you lose track of which action caused what change.

## 13. Check Queries and Downstream Consumers

A schema that looks right in preview must work where it is consumed.

Example after confirming numeric HTTP code:

```text
@http.status_code:[500 TO 599]
```

For request ID needing string preservation:

```text
@request_id:"000123"
```

Query using the actual processed fields. A column hidden in a table view does not mean the field is lost; open the full record before concluding.

### Downstream Assets to Check

| Consumer | Risk when fields change |
| --- | --- |
| Queries and search tables | Name or type no longer matches |
| Dashboards | Grouping or aggregations cover only a subset |
| Log-based metrics | Filter condition lost or unintended cardinality spike |
| Monitors | Silent from missing field, or false alert from fake zero |
| Index routing | Record moves to another index or gets excluded |
| APM correlation | ID or service/env no longer aligns |
| Archives or other streams | Stores differently transformed data than expected |

Do not assume creating a facet or measure fixes mistyped data across all records. Check the contract at the source, pipelines, and new data after fixes.

## 14. Reconcile Records by Logical Events

Ten physical lines are not necessarily ten logical records when multiline exists. An event may be intentionally dropped per policy. Sampling or exclusions can also make search results only a subset of ingest.

Before counting before/after, note:

```text
Is the unit lines or events?
Is any merging, filtering, or sampling applied?
How many records should each fixture become?
Is the post-check set ingest, index, or another path?
```

If exact reconciliation is needed in a lab, use a test branch with deterministic behavior and small volume within permitted scope. Do not disable all production policies just to make counting easier.

Test markers should live in appropriate log fields. Do not create a new metric tag per fixture just for reconciliation.

## 15. Monitor Quality After Changes

Signals to watch over a representative window:

- Key fields remain on the expected record set.
- Missing, type-error, or fallback rates do not spike unexpectedly.
- Source counts and volumes maintain expected coverage.
- Duration, status, and service values stay within valid domains.
- Queries and monitors continue answering the right questions.
- Volume or derived metrics do not surge abnormally.

Better averages can result from parse-failed records being excluded from aggregations. Lower error counts can result from unremapped severity rather than fewer application errors.

Read quality indicators alongside source and record counts, avoiding cosmetic dashboard improvements that hide lost evidence.

## 16. Change Management and Historical Data

Before deploying, save a rollback-ready configuration per procedure and keep allowed fixtures. Define rollback triggers if critical fields are lost.

Record the timestamp, source scope, and applied format version. During partial rollouts, new data may contain multiple schemas simultaneously.

Already processed data does not automatically regain a previously dropped field just because a pipeline is fixed. Some re-reading or reprocessing mechanisms may have specific conditions, yet should not be assumed without matching data sources and capabilities.

If historical comparisons are needed, explain periods with different contracts or separate scopes. Do not merge records into one continuous line and treat them as fully equivalent.

## 17. Verification Report Template

```text
Source / pipeline / config version:
Service and environment scope:
Fixture or new data marker:
Time range and timezone:

Fields that must be preserved:
Transformed fields and formulas:
Optional fields:
Fields that must be dropped or masked:
Generated metadata checked conditionally:

Parsing results:
Type and unit results:
Canonical timestamp results:
ID and correlation results if in scope:
Object / stack trace results:
Synthetic sensitive data results:

Queries and downstream checked:
Directly observed boundaries:
What remains unverified:
Rollout milestone / rollback criteria:
```

Record only synthetic or permitted data. Use references instead of secrets and keep sensitive payloads out of reports.

## 18. Thought Exercise

Post-processing output exhibits the following:

```text
Timestamp changed from +07:00 to UTC at the same instant.
request_id changed from "000123" to 123.
duration_ms holds 1.25 even though source was seconds.
http.status_code is numeric 504, yet http.method vanished.
error.stack keeps the first exception yet misses Caused by.
authorization was masked, while raw message still contains the test token.
```

Classify each change as valid, invalid, or needing more evidence per contract. Then state:

1. Which processor or boundary should be checked next?
2. Which fixtures must be added?
3. Which queries or monitors could return wrong results?
4. What evidence confirms the fix on new data?
5. What cannot be claimed about historical data from new results alone?

An answer meets requirements when evaluated by semantics rather than record existence or display formatting alone.

## 19. Self-Check

1. Why must fields be divided into must-preserve, transformed, and must-drop?
2. Where can byte-level JSON comparison report meaningless differences?
3. Which order or timestamp differences should not be ignored?
4. Why must long IDs or IDs with leading zeros be checked in full representation?
5. Is checking only the edited field enough to protect nested objects?
6. What evidence confirms a stack trace was not unexpectedly truncated?
7. Why does one masked field not prove the whole record lacks that value?
8. Which downstream assets are not guaranteed by a valid preview?
9. Does accurate new data automatically restore fields lost in history?

Answer with before values, after values, and the chosen contract. Verification has value when it proves data still answers critical investigative questions after every transformation is applied.
