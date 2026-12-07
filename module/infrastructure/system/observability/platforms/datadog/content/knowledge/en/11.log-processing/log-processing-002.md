# Pipeline Order and Record Selection Filters

A newly ingested log may still hold important information inside its message, carry a non-standard service name, or lack the right error severity level. Pipelines and processors turn that data into fields that can be searched, grouped, and correlated.

The outcome depends on both selection conditions and ordering. A pipeline filtering on an attribute not yet created by a parser will not see the same data as a pipeline placed after the parser. A service normalization step can also cause downstream pipelines to start matching a different group of records.

This lesson explains how to design intentional ordering in Datadog, read filters, and verify with synthetic logs. The goal is to know which record is processed by which step and why the final result looks the way it does.

## 1. Pipeline Filters and Processors Have Different Responsibilities

| Component | Responsibility | Example |
| --- | --- | --- |
| Pipeline filter | Select logs processed by the pipeline | Select the checkout application's source |
| Processor | Transform or enrich matching logs | Parse message, normalize fields, assign category |
| Pipeline order | Define the sequence of processing scopes | Parse before a later pipeline filters on the created field |
| Processor order | Define the processing sequence within a pipeline | Extract a numeric field before computing from it |

A filter does not by itself perform every transformation it refers to. Nor does a processor guarantee it applies to the right source if the pipeline filter is too broad.

### 1.1. Not Matching a Pipeline Does Not Mean the Log Is Dropped from Datadog

A log that does not match a pipeline's filter is simply not processed by that pipeline. It still follows the system's corresponding processing/retention path and can match other pipelines.

Pipeline filters must be distinguished from Agent exclusion rules, separate data-dropping/routing mechanisms, and indexing/exclusion policies. These mechanisms sit at different boundaries and have different effects.

### 1.2. Do Not Assume First-Match-Wins

A log can be processed by multiple matching pipelines in order. It does not automatically stop at the first pipeline just because it matched.

If two pipelines both apply a transformation to the same data, you must understand their interaction. A pipeline named "checkout only" does not enforce its internal conditions if its actual filter remains very broad.

## 2. Sequential Processing Model

```mermaid
flowchart TD
    L[Log in current state] --> A{Matches filter A?}
    A -->|Yes| PA[Run processors of A]
    A -->|No| B{Matches filter B?}
    PA --> B
    B -->|Yes| PB[Run processors of B]
    B -->|No| C[Continue subsequent steps]
    PB --> C
```

Downstream pipelines must be designed around the data state that earlier steps can produce. Changing an early pipeline can affect later pipelines that filter or process based on that output.

This model does not mean every processor always overwrites fields the same way. Remappers and processors have their own rules for handling, precedence, candidate sources, or behavior when a field already exists. Check the specific mechanism instead of assuming "the last step always wins."

## 3. Reading a Filter Methodically

A filter usually selects by source, service, tag, or attributes already present at that moment.

Example:

```text
source:checkout_text env:lab
```

The intent is to select the `checkout_text` source in the lab environment, assuming those contexts have been properly recognized.

A condition based on a custom attribute:

```text
service:checkout-api @event_name:request_completed
```

`event_name` must be available as an attribute usable by that query mechanism. Merely having the string `event_name=...` in the message does not prove an attribute filter will match.

### 3.1. Distinguish Standard Fields, Tags, and Attributes

Syntax for service/source or tags may differ from custom attributes using the `@` prefix. Check actual data and field types.

A log with a JSON key named service does not necessarily have the proper standard service if a pipeline/remapper has not recognized it by design. A log with the word error in its message does not automatically have standard status error either.

### 3.2. Write Condition Groups Clearly

Example expressing production for one of two services:

```text
env:prod (service:checkout-api OR service:inventory-api)
```

Use parentheses to express OR scope. Do not rely on how a reader informally interprets a chain of multiple conditions.

Boolean syntax, operators, and field types must be verified against the actual filter engine. Do not copy an Agent regex into a pipeline filter expecting it to have the same meaning.

### 3.3. Negation Conditions Only Scope Processing

A pipeline filter that excludes an event from its scope, for example via an appropriate negation condition, does not delete that record from the entire pipeline flow. It only prevents this pipeline from processing the record.

If the goal is to reduce sent data or change retention policy, use the right mechanism at that boundary. Do not treat every "exclude" condition as the same action.

## 4. Example of a Log Passing Through Multiple Steps

Suppose a log at the start of the processing path has this conceptual state:

```text
Source: checkout_text
Initial service: container-runtime
Env: lab
Message:
  INFO component=checkout-api event=request_completed status=503 duration_ms=1200
```

This is a description of received data, not a full API payload. Final goal:

```text
service = checkout-api
event_name = request_completed
http_status_code = 503
request_duration_ms = 1200
outcome = error
```

### 4.1. Pipeline A: Parse the Source

Filter:

```text
source:checkout_text env:lab
```

Processor parses the message into meaningful fields:

```text
app_service = checkout-api
event_name = request_completed
http_status_code = 503
request_duration_ms = 1200
```

The parser must determine the type of numeric fields according to the supported mechanism. The string `"1200"` and the numeric value 1200 can lead to different processing capabilities in later steps.

### 4.2. Pipeline B: Normalize Service

The pipeline has a scope appropriate for the source and uses the created `app_service` field to normalize service via the corresponding processor/remapper.

Desired result:

```text
service = checkout-api
```

Design clearly which place is responsible for assigning service. Do not add multiple service remappers and assume the last processor will definitely replace every previous value; remappers have their own precedence rules.

### 4.3. Pipeline C: Process Outcome Events

Filter:

```text
service:checkout-api @event_name:request_completed
```

At this point, service and event_name exist by design. The processor classifies outcome from parsed data and the application's error contract.

With the 503 sample:

```text
outcome = error
```

Specific classification must consider source semantics. Do not assume every non-2xx HTTP code has the same severity or every child operation failure is a final request failure.

### 4.4. Pipeline D: Enrich the Error Group

The filter might select:

```text
service:checkout-api @outcome:error
```

This pipeline only has a matching condition after outcome has been recognized by earlier design. It can append appropriate classification info, as long as it does not break original context needed elsewhere.

### 4.5. State Through Each Step

| Stage | Service | `event_name` | `outcome` | What the next step can rely on |
| --- | --- | --- | --- | --- |
| Input | `container-runtime` | Not yet parsed | Not present | Available source/env |
| After A | Unchanged | `request_completed` | Not present | `app_service`, event/numeric fields |
| After B | `checkout-api` | Present | Not present | Standard service |
| After C | `checkout-api` | Present | `error` | Outcome classification |
| After D | Per contract | Present | Present | Final metadata for querying |

## 5. What Does Changing the Order Change?

### 5.1. Placing C Before A

Filter C uses `event_name`, but parser A has not created that field yet. The record may not match C, even though the message contains the exact event text.

Moving A below does not make C automatically rerun with the new state as intended. Ordering must reflect data dependencies.

### 5.2. Placing C Before B

Service is still `container-runtime`, so the filter `service:checkout-api` does not select the record as desired. When B normalizes it afterward, the opportunity to process at C's earlier position no longer has the same state.

### 5.3. Placing D Before C

Outcome does not exist yet, so the error-specific step may not run. Looking only at the final log that already has outcome can easily make an investigator wonder why D did not add the field. You need to inspect when outcome was created.

### 5.4. Changing an Early Filter Affects Downstream

If A changes its filter and misses a new source, downstream pipelines may lack fields. The symptom appears at D, while the cause began at A.

When diagnosing, find the first step whose output differs from expectations instead of only fixing the processor where the final missing field is observed.

## 6. Design Clear Dependencies and Avoid Duplicate Processing

### 6.1. Keep One Owner for Important Standard Fields

Fields like service, timestamp, and severity have major effects on search, correlation, and monitors. Identify which source is canonical and which step is permitted to normalize.

If multiple integrations can process logs, check filter scopes so unrelated remappers are not applied. Each processor's rules matter more than its visual name or position.

### 6.2. Do Not Convert Units Multiple Times

For example, A creates:

```text
request_duration_ms = 1200
```

B computes:

```text
request_duration_seconds = request_duration_ms / 1000 = 1.2
```

If another pipeline divides the seconds field by 1000 again while still calling it the same meaning, the data can become 0.0012 seconds. Both steps may be syntactically valid yet violate the contract.

A verifiable design keeps source fields and normalized fields distinct, with one responsible step for unit conversion. Avoid mutating a field in place when later pipelines will not know its meaning changed.

### 6.3. Scope Parsers Narrowly Enough

A parser for the checkout format should not be applied to every log just because a few similar words might appear. Patterns can create wrong fields or match messages that do not share the schema.

Use source, metadata, or reliable schema markers to constrain scope. For new sources, verify the format before adding them to a shared scope.

### 6.4. Use Idempotent Processing Intentionally

Some steps can be designed to rerun without unintended outcome changes. For instance, deriving a standard field from an immutable source field is easier to reason about than repeatedly transforming the previous step's output.

Do not assume every processor has that property. Check string concatenation, attribute appending, unit conversion, or remapping operations that can alter results when multiple pipelines apply.

## 7. Nested Pipelines and Inherited Scope

When using nested pipelines per supported capability, you can organize:

```text
Checkout source pipeline
├─ Common parsing
├─ Request outcome branch
│  └─ Outcome classification
└─ Background job event branch
   └─ Dedicated field normalization
```

The key meaning to preserve is that the outer filter has already constrained the input set. Inner filters select further from that set, rather than expanding to all logs in the organization.

Do not use nesting just to reduce displayed lines. Group by schema, dependencies, and responsibilities so readers know which fields exist before a step runs.

If another team wants to reuse a sub-pipeline, they must understand the input fields it depends on from the outer layer.

## 8. Pipeline Filters Are Not Access Policies

A pipeline that only processes `env:lab` does not by itself prevent users from viewing production elsewhere. Processing scope and permission scope have different mechanisms.

However, changing service, env, or attributes can affect downstream configurations that use them, including queries, monitors, reports, or supported access restriction mechanisms.

Therefore, changing a remapper or filter is not merely a UI tweak. You need to know who consumes the output and verify scope after changes.

## 9. Test Datasets Need Both Matches and Non-Matches

A pipeline tested only with one clean log easily misses interactions. You can use a matrix:

| Sample | Expectation |
| --- | --- |
| Checkout request completed, error status | Parse, normalize service, outcome error, and error enrichment |
| Checkout request completed, success status | Parse/normalize, do not enter unintended error branch |
| Same source but background event | Only appropriately scoped steps run |
| Different source with similar message | Not processed by checkout parser if out of scope |
| Missing field or bad format | Recognized behavior, no fake fields created |
| Numeric field as non-contract string | Detect type issue before calculation |
| Log already containing an identically named field | Check keep/overwrite rules per processor |
| New schema | Confirm recognition conditions and dependencies |

Each sample should be synthetic data, needing no real user information or application secrets.

### Check at Every Boundary

For each sample, record:

```text
State before pipeline
Does the filter match?
Which processors have sufficient inputs?
Which fields are created/normalized?
State after pipeline
```

Use pipeline/processor sample testing capabilities when available, then verify with new logs in the live path. A test of a single processor alone does not prove the entire pipeline order is right.

## 10. Applying Changes in a Controlled Way

### Before Changing

Record the current order, filters, key processors, and fields used downstream. Identify the canonical configuration source if managed via code or a centralized mechanism.

### During the Change

Test in a lab scope or a small source group. Change one dependency purposefully instead of simultaneously changing multiple filters, field names, and orders without checkpoints.

### After the Change

Generate new logs with clear timestamps, then inspect the final state and dependent objects. Old data in Explorer may have been processed under the prior configuration.

Do not assume editing a pipeline rewrites all historical logs. Data reprocessing capabilities, if any, must be verified separately by tool and data path.

### When Errors Occur

Find the first step that fails expectations, halt rollout, and restore the appropriate configuration per procedure. Keep the fixtures that uncovered the bug for testing the next fix.

## 11. Diagnosing When a Pipeline Does Not Produce Expected Results

### Scenario A: Parsed Fields Are Missing

Check in order:

1. Have new logs arrived at the right organization and search scope?
2. Does pre-parser metadata match the pipeline filter?
3. Does the source share the same format as the pattern?
4. Is the parser reading the right input field or parsing the wrong message layer?
5. Is there a later pipeline altering, deleting, or overwriting fields via some mechanism?

### Scenario B: Final Log Has the Right Service, but the Service Branch Did Not Run

Check where service is normalized. If the branch filter is evaluated before the remapper, the data at that moment may not yet look like the final data.

### Scenario C: Duration Figures Are Off by a Factor

Check unit conversion steps, source/target field names, and overlapping pipelines. Do not just change display labels to make the numbers look reasonable.

### Scenario D: Another Source Is Classified as an Error

Check overly broad filters or an attribute sent by the source itself that accidentally matches a branch meant for another schema. Distinguish source fields from normalized fields, with a clear reliability contract.

### Scenario E: Log Monitors Change After Reordering

Monitors can use status, service, or attributes created by pipelines. Compare new data before and after the change, not only the monitor query. A change in matching set may be a consequence of metadata processing.

## 12. Impact on Metrics, Retention, and Investigation

### Metrics from Logs

A metric creation rule may depend on `event_name`, outcome, or numeric values produced by a pipeline. A missing parser or wrong unit will change the metric's input set or values.

### Search and Grouping

Changing service or standard fields can prevent old filters from seeing new logs. A record is still ingested, yet users searching by the old name may think logs are missing.

### Downstream Policies

Indexing, retention, routing, or permission policies configured on attributes must be examined in relation to the stage that creates those attributes. Do not assume every mechanism reads the same state or has the same semantics.

### Content Masking

If a step copies or enriches from a field that needs masking, ordering matters: a copy made earlier may retain content that another rule has not handled. Design data reduction from the source and inspect the entire output, not only one final field.

## 13. Managing Pipelines as a Data Contract

You can maintain a table:

| Pipeline | Filter relies on | Creates/normalizes | Dependencies | Owner |
| --- | --- | --- | --- | --- |
| Parse checkout text | Available source/env | App service, event, status code, duration | Source schema | Checkout/platform team |
| Normalize service | Source and app_service | Standard service | Preceding parser | Platform team |
| Request outcome | Service/event | Outcome per contract | Parser and standard service | Checkout team |
| Error enrichment | Outcome | Classification fields aiding investigation | Outcome branch | Team owning the source |

The table helps editors know which changes can propagate downstream. Combined with fixtures and configuration versioning, it helps avoid sorting pipelines merely by visual preference.

When a source is decommissioned, review pipelines and dependent objects. An old catch-all can unintentionally continue matching new sources if its lifecycle is not managed.

## 14. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Filtering on an unparsed field | Pipeline does not match | Place the field-creating dependency earlier or adjust scope accurately |
| Assuming first matching pipeline stops all processing | Misses interactions with later pipelines | Inspect the entire set of pipelines that can match |
| Treating non-match as deletion | Misdiagnoses log loss | Distinguish processing selection from data dropping |
| Multiple steps assigning service/status/date | Counterintuitive results | Understand remappers and choose a canonical source |
| Duplicate unit conversion | Figures skewed by a factor | Separate source/canonical fields with a single processing owner |
| Overly broad parser | Other sources generate wrong attributes | Filter by appropriate schema/source |
| Testing only an individual processor | Misses order and filters | Test the entire pipeline chain with fixtures |
| Reordering without checking downstream | Queries/metrics/monitors change meaning | Build a dependency list |
| Using old logs to conclude on new config | Results do not yet reflect changes | Generate and search logs after the cutover mark |

## 15. Ordering and Filter Practice Lab

In an allowed environment or testing tool:

1. Choose a synthetic log schema with information still inside the message.
2. List initially available fields and fields to be created.
3. Design parsing, normalization, and classification pipelines with explicit dependencies.
4. Write filters for each step based on the data state at that moment.
5. Use a matrix with matching, non-matching, and schema-error records.
6. Record state before and after each pipeline.
7. Simulate swapping a pair of orders and explain the differing results.
8. Check one risk of duplicate processing or overlapping remappers.
9. Verify with new logs and related downstream objects.
10. Document the owner, fixtures, and configuration rollback procedure.

The outcome meets requirements when the learner can trace a final field back to the step that created it and explain why each filter matched or did not match. Intentional pipeline ordering keeps logs in Datadog semantically stable as sources, schemas, and investigation needs expand.
