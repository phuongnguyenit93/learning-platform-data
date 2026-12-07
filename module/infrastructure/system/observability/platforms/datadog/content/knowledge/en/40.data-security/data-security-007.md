# Sensitive Data Scanner and Data Processing Locations

A log containing a customer identifier that appears masked in Log Explorer does not prove the original value never left your system. To understand where data traveled, you need to know which component processed it, whether processing happened before or after the outbound boundary, and which copies were created prior to that point.

Sensitive Data Scanner, abbreviated SDS, helps detect sensitive data patterns and apply configured actions. This lesson focuses on telemetry in Datadog, especially logs: choosing processing locations, designing clearly scoped rules, and verifying with mock data. The goal is preserving signals needed to investigate errors, latency, and operations while reducing unneeded collection.

The running example is the `checkout-api` service. Values starting with `DEMO-CUSTOMER-` in this lesson are completely synthetic and solely for testing rules; they are not real customer data or credentials.

## 1. First, Identify the Boundary to Protect

These two requirements differ:

- Sensitive values must not be sent out of a defined environment.
- Sensitive values must not be displayed or stored in raw form in a specific processing destination.

The first requirement demands processing before the exit point of that environment. The second also requires identifying which destination, which storage type, and who can access it. A UI filter at the viewing layer does not fully answer either requirement.

### 1.1. Where Does Cloud SDS Sit?

With cloud SDS, telemetry is sent to the Datadog backend before being scanned/processed; data has already left the source environment. For logs, processing happens before indexing. Therefore, choosing cloud SDS alone does not satisfy "raw values never leave the source environment." [Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/).

This is a question of data flow. Transport encryption protects data in transit but does not make the receiving side a place that never received the original value.

### 1.2. A Diagram to Read the Architecture Accurately

```mermaid
flowchart LR
    subgraph E["Environment defined by operations team"]
        A["Application creates event"] --> B["stdout / file / collector"]
        B --> C["Pre-egress processing if present"]
    end
    C -->|"Data transmission boundary"| D["Datadog intake"]
    D --> F["Cloud SDS if configured"]
    F --> G["Storage / query / further use"]
    B -. "Another export branch may exist" .-> H["Other destination in architecture"]
```

This diagram is a simplified model for inventorying. It does not claim every system passes through a single Agent or a single Worker. Substitute each box with actual components, explicitly marking which branches have processing and which might bypass it.

For example, an application sends APM spans directly along another path while logs traverse a Worker. Processing logs in the Worker does not prove similar fields in spans were processed. Similarly, a log copy shipped to a second destination before data masking is unprotected by changes on the first branch.

## 2. Compare Processing Locations

| Chosen Location | Design Question to Answer | Evidence to Collect |
| --- | --- | --- |
| Inside application or SDK before emission | Which fields can be omitted entirely or logged solely with operational detail? | Generated events satisfy design |
| Agent/collector at source | Which sources traverse this config, and which send via other paths? | Loaded config and output of test source |
| Observability Pipelines in infrastructure | Does the Worker sit upstream of every egress branch needing protection? | Routing path, pipeline version, output of each destination |
| SDS at Datadog backend | Which telemetry scopes/rules are enabled and what actions are saved? | Scanner config and post-processing test events |

These rows are architectural options; you do not need to deploy all four just to complete a checklist. Choose based on data requirements, ability to modify applications, source scope, and collection pipeline operational capacity.

Observability Pipelines Worker runs inside your infrastructure to collect, process, and route data to destinations. When using this location for pre-egress control, deployment topology must genuinely place it on the data paths needing control. [Observability Pipelines](https://docs.datadoghq.com/observability_pipelines/).

### 2.1. Prioritize Data Reduction Where Data Is Created

For `checkout-api`, before designing regexes, the application team should answer why an event needs a direct identifier. To investigate payment errors, a technical request ID, outcome, and error type may suffice. A field never created will not appear in temporary files or an exporter accidentally lacking scanner config.

This is a decision about application log schemas, not an SDS setting. Keep information with clear operational purposes and standardize field names so investigators know what remains usable after processing.

### 2.2. Inspect Copies Upstream of Scanner

If the application writes raw events to a file and the Agent replaces strings when sending, the source file remains a location requiring governance. If a Worker buffers data or the system produces debug dumps, determine what content may exist there and corresponding access controls. Do not infer buffer characteristics from a masked event in Datadog.

Records should state the exact verification point: "collector output replaced the string" differs from "no component on the source host ever held the raw event." Record only conclusions supported by available evidence.

## 3. Distinguish Detection, Transformation, and Access Control

These three activities answer different questions:

| Activity | Question Answered | Does Not Prove by Itself |
| --- | --- | --- |
| Detection or tagging | Did any pattern match a rule within scanned scope? | Raw value was replaced |
| Data replacement | What remains after processing? | All export branches and old copies were processed |
| Access restriction | Which identities can view data at destination? | Raw data was never sent to destination |

An event carrying a `sensitive_data` tag still requires reading the action configuration. Do not conclude data was redacted simply upon seeing a finding or alert label.

### 3.1. Actions on Rule Match

Observability Pipelines' SDS processor supports redact, partially redact, and hash. Redact replaces the entire match; partial redact replaces a portion; hash replaces with an identifier. These operations cannot be reversed via an unmask action. [Sensitive Data Scanner Processor](https://docs.datadoghq.com/observability_pipelines/processors/sensitive_data_scanner/).

| Design Option | Illustrative Result | Investigation Trade-off |
| --- | --- | --- |
| Full redact | `DEMO-CUSTOMER-0042` becomes `[customer_removed]` | Can no longer distinguish two raw values from that field |
| Partial redact | Keep a predetermined portion | Still exposes retained portion, needs usage justification |
| Hash | Use a replacement value generated by hash mechanism | May preserve linkability; evaluate whether needed |
| Detection only | Event unchanged per observation design | Must manage access permissions and source data appropriately |

Outputs in the table are design targets, not simulations of Datadog's hashing algorithm. Do not invent a mock digest and treat it as a product test result.

Hashing does not mean data becomes anonymous in every context. If identical values generate identical identifiers within the active scope, recipients can continue correlating activity. Data with small guessable value spaces also needs separate assessment. Choose hashing for a defined analytical need, not to keep full linkability while skipping access control questions.

### 3.2. Reversible Masking Differs from Redaction

With SDS's Mask action, users holding `Data Scanner Unmask` permission can view data back through supported unmasking in Datadog. Current documentation describes this for indexed logs, APM spans, and RUM events; do not extrapolate to every product or access path. [Manage Sensitive Logs Data Access — Mask action](https://docs.datadoghq.com/logs/guide/manage-sensitive-logs-data-access/#mask-action).

Therefore, "looks masked" is insufficient evidence to assert the value can never be viewed again. For real credentials leaked into telemetry, address credential lifecycle and exposure scope; masking display does not invalidate the key.

The Agent's `mask_sequences` name is used for string-replacement rules during log collection. Do not equate that name with cloud SDS's unmaskable Mask action. Read the actual mechanism and output, not just the word "mask."

## 4. Design Scanning Scope Before Choosing Regexes

A rule may work on test samples yet fail to protect a data path because the group selects the wrong events, the product is not enabled, or sensitive fields sit outside scanned attributes.

With cloud SDS for telemetry, scanning groups select data via query and product; scanning rules define patterns and actions. Newly created groups are disabled by default. When using data sampling mode, obfuscation actions cannot be selected; to transform matches, you must scan all data matching the group's query. [Set Up Sensitive Data Scanner for Telemetry Data](https://docs.datadoghq.com/security/sensitive_data_scanner/setup/telemetry_data/).

### 4.1. Illustrative Rule Record

```text
Design name: redact-demo-customer-ref
Test environment: lab
Test service: checkout-api
Data path: logs from sources listed in exercise
Pattern type: mock identifier DEMO-CUSTOMER- and four digits
Expected action: replace entire match with [customer_removed]
Enforcement point: must explicitly state cloud or pre-egress
Owner: team managing test collection path
Evidence: input/output with case ID, scanned scope, result
```

Do not put real sensitive strings into rule names, replacement text, or tags. A label used for statistics only needs to describe the data category, not carry the detected value.

### 4.2. One Event Can Hold Multiple Copies

Mock example before processing:

```json
{
  "service": "checkout-api",
  "env": "lab",
  "request_id": "demo-req-017",
  "message": "checkout failed for DEMO-CUSTOMER-0042",
  "customer": {
    "ref": "DEMO-CUSTOMER-0042",
    "segment": "trial"
  },
  "request_path": "/checkout?customer_ref=DEMO-CUSTOMER-0042",
  "error_type": "payment_timeout"
}
```

If you replace only `message`, `customer.ref` and `request_path` still carry copies. If you scan only structured fields, the string in `message` may remain intact. List all locations instead of treating one masked cell in Explorer as the result for the entire event.

In the test environment, the goal may be removing all three occurrences of the mock identifier while keeping `request_id`, `error_type`, and `service` for investigation. This gives a concrete verification criterion: you can compare input/output and record which fields were intentionally preserved.

### 4.3. Data Types Are Also Part of Scope

Cloud SDS documentation notes it does not scan integer, float, or double values; numeric strings are scanned. For APM, scanned targets are span attribute values; for RUM/events, they are event attribute values. Cross-check each product's exact data types rather than treating log scanning config as protection for all payloads. [Telemetry data overview](https://docs.datadoghq.com/security/sensitive_data_scanner/setup/telemetry_data/#overview).

Thus, a test using only strings cannot establish conclusions about a similarly named field logged numerically by another application. For fields not needing collection, removing them from the application schema should be considered instead of merely changing types so a scanner can read them.

### 4.4. Do Not Turn a Narrow Scope into an Unnoticed Gap

The illustrative query `env:lab service:checkout-api` helps test on a defined flow. When applying to other scopes, list every service/env/source needing protection and check events with missing tags, wrong tags, or new services.

A rule ignoring events outside its query behaves as configured; that can still represent a design gap. Distinguish "scanner found no pattern" from "event was not scanned."

## 5. Choose Library Rules and Build Custom Rules with Clear Limits

Datadog's library includes rules detecting common patterns and suggested keywords. Check the supported data sources column for each rule rather than assuming a rule present in one product works across all others. [Sensitive Data Scanner Library Rules](https://docs.datadoghq.com/security/sensitive_data_scanner/scanning_rules/library_rules/).

Start from data requirements: which identifier types may appear, what representations exist, and what information must remain. Then choose matching library rules or write custom rules for proprietary formats.

### 5.1. A Regex Serving Only the Mock Example

Pattern:

```regex
\bDEMO-CUSTOMER-[0-9]{4}\b
```

It aims to match a fixed prefix with exactly four digits in the lesson's test dataset. It is not a general-purpose customer identifier detector.

SDS custom rules support a subset of PCRE2 syntax. Test regexes in the testing tool of the exact runtime environment rather than inferring from another regex library's results. [Sensitive Data Scanner Custom Rules](https://docs.datadoghq.com/security/sensitive_data_scanner/scanning_rules/custom_rules/).

| Test Case | Mock Input | Expectation for Example Rule |
| --- | --- | --- |
| Standalone value | `DEMO-CUSTOMER-0042` | Matches and replaces whole string |
| Value inside message | `failed: DEMO-CUSTOMER-0042` | Matches identifier portion |
| Two occurrences | `DEMO-CUSTOMER-0042 DEMO-CUSTOMER-0101` | Both occurrences processed |
| Too few digits | `DEMO-CUSTOMER-042` | Does not match example format |
| Different casing | `demo-customer-0042` | Does not match rule as written |
| Different prefix | `DEMO-ORDER-0042` | Does not match |
| Field without identifier | `payment_timeout` | Untouched |

If real systems use lowercase, longer numbers, or Unicode characters, do not treat those "no match" cases above as data protection success. They indicate rule limitations—inputs to revise requirements or fix at the source.

### 5.2. False Positives and False Negatives

A false positive is a match your goal did not want processed; a false negative is data needing processing that was missed. An overly broad regex can erase error codes or investigation details. An overly narrow regex can miss new representations of the same data type.

Adding keywords or exclusions changes detection conditions. After every change, re-run both must-match and must-preserve cases. Do not reduce finding counts and conclude quality improved without knowing whether protected data is being missed.

Do not use live active credentials to "test detectors." Use a synthetic dataset with known expectations, or sanitized samples handled per organizational procedure; avoid creating additional exposure via test screens, screenshots, and tickets.

## 6. Example Masking Strings at the Agent Before Sending Logs

The Agent supports `log_processing_rules` of type `mask_sequences` to replace matching strings with `replace_placeholder`. Agent regex syntax follows Go regexp; it differs from choosing actions in cloud SDS. Multiple Agent processing rules apply sequentially to prior results. [Advanced Log Collection Configurations](https://docs.datadoghq.com/agent/logs/advanced_log_collection/).

Illustrative YAML snippet for a file source in a Linux test environment after log collection is set up:

```yaml
logs:
  - type: file
    path: /var/log/checkout/demo.log
    service: checkout-api
    source: app
    log_processing_rules:
      - type: mask_sequences
        name: remove_demo_customer_ref
        pattern: '\bDEMO-CUSTOMER-[0-9]{4}\b'
        replace_placeholder: '[customer_removed]'
```

This is an example config for a specified source, not an instruction to paste onto live operational machines. Place it in the exact integration/collection config file, confirm Agent support, and verify it loaded in a test environment.

Mock input in file:

```text
level=error request_id=demo-req-017 customer_ref=DEMO-CUSTOMER-0042 error_type=payment_timeout
```

Expected output along the outbound path after the rule:

```text
level=error request_id=demo-req-017 customer_ref=[customer_removed] error_type=payment_timeout
```

That result does not prove the source file was modified. The application creates the file before collection; if the goal forbids raw events from existing in the file, you must change how the application logs or place controls upstream of that point.

When packaging config into JSON annotations/labels, escape according to the JSON formatting layer; do not copy raw YAML strings assuming both formats match. Also confirm the actual container/file source uses this rule to avoid editing a config the Agent does not read.

## 7. Example Placing SDS in Observability Pipelines

Use a Worker upstream of the outbound boundary when logs must be processed in infrastructure. Map actual paths of each source and destination, then place the processor where all flows needing protection traverse.

```mermaid
flowchart LR
    A["Inventoried log sources"] --> B["Required parsing"]
    B --> C["SDS: process defined fields"]
    C --> D["Route to destinations"]
    D --> E["Datadog"]
    D --> F["Other storage destination"]
```

This is a design topology for the example, not a statement about default ordering in every pipeline. If any branch splits before C, that branch needs separate control.

Processor groups execute top-to-bottom, and filters decide which events a processor handles. Ordering matters because later steps see earlier results. [Observability Pipelines Processors](https://docs.datadoghq.com/observability_pipelines/processors/).

With the SDS processor, events not matching the filter still pass to the next step; the processor filter does not automatically drop those events. When selecting excluded attributes, there is also specific behavior: if a matching value in an excluded attribute also appears in a scanned attribute within the same event, the match may be ignored by false-positive logic. Test the exact case or use Specific Attributes when appropriate. [Sensitive Data Scanner Processor](https://docs.datadoghq.com/observability_pipelines/processors/sensitive_data_scanner/).

In the three-copy `DEMO-CUSTOMER-0042` example, do not exclude `customer.ref` and look only at `message`. Build a test case reproducing the exact selected fields config, read full event output, and confirm every copy meets expectations.

A pipeline showing an SDS icon is not sufficient to conclude all output is clean. Evidence must tie to source, filter, fields, rule, action, order, and destination.

## 8. Verify Results on the Real Data Path

A regex tester in the UI checks match conditions. Sending mock events through a real source additionally checks loaded config, routing, scan location, and output. The two tests complement each other.

### 8.1. Separate Rule Testing from Path Testing

Suggested procedure for an isolated environment:

1. Map sources, collectors/Workers, egress points, and all destinations.
2. Select processing location matching documented requirements.
3. Test rules using mock must-match and must-preserve cases.
4. Deploy config to a test consumer and confirm active effective config.
5. Send events with distinct case IDs through that exact source.
6. Read events post-processing and at every destination in verification scope.
7. Cross-check replaced fields, preserved fields, and out-of-scope events.

Do not use old event results to evaluate a new rule. Record send timestamps and case IDs to separate pre/post-change data, and check exact time ranges and filters when querying.

### 8.2. Expected Output for the Multi-Copy Example

With the goal of replacing all three occurrences in the earlier example, post-processing events should resemble:

```json
{
  "service": "checkout-api",
  "env": "lab",
  "request_id": "demo-req-017",
  "message": "checkout failed for [customer_removed]",
  "customer": {
    "ref": "[customer_removed]",
    "segment": "trial"
  },
  "request_path": "/checkout?customer_ref=[customer_removed]",
  "error_type": "payment_timeout"
}
```

This is an expected outcome for the exercise, not proof any system has already executed it. Practitioners must compare received events against criteria themselves.

Preserving `request_id` helps correlate logs with investigation signals per application design. It must also be chosen not to carry sensitive identifiers just removed from other fields. If a request ID is built from an email or account number, renaming the field does not eliminate the data issue.

### 8.3. Minimal Matrix to Avoid Overly Broad Conclusions

| Check Dimension | Required Mock Case | What to Confirm |
| --- | --- | --- |
| Event scope | Exact env/service and one out-of-scope event | Which events actually enter scanner |
| Field scope | Message, nested attribute, URL/path | Each copy processed properly |
| Data type | String, number, null, or missing field | Do not infer from one type to another |
| Representation | Casing, multiple occurrences, varying lengths | Regex limits documented clearly |
| Routing | Each in-scope source/destination | No branch bypassing control step |
| Timing | Events before and after config takes effect | Do not mistake historical data for new rule |
| Access permissions | Normal viewer and special-role viewer if using Mask | Review behavior accepted |
| Investigation value | Request ID, error type, service, and needed details | Required diagnostic ability preserved |

You do not need real sensitive data to build the matrix. Each case can use synthetic samples paired with expected descriptions. Save evidence by case ID and controlled output; avoid putting raw real events into test docs.

## 9. Manage Permissions and Alert Operations

Permissions to view results, edit scanner config, and unmask are distinct: `data_scanner_read`, `data_scanner_write`, `data_scanner_unmask`. Someone triaging findings does not thereby need permission to alter rules or unmask all masked values. [Recommended Secure Configuration](https://docs.datadoghq.com/account_management/guide/secure-configuration/).

Operational records should note who is accountable for the emitting source, who fixes collection paths, and who receives findings. Teams owning log schemas need to know why a rule fired so they can fix the source rather than letting the scanner carry a permanent logging bug.

### 9.1. Alerts Tied to Remediation Actions

For log findings, Datadog currently recommends security notification rules from Findings explorer or the finding panel. For APM/RUM, documentation guides monitoring on SDS-added tags. Notifications for log findings include context and a link to the finding, without log samples. [Create Alerts for Sensitive Data](https://docs.datadoghq.com/security/sensitive_data_scanner/guide/create-alerts-for-sensitive-data/).

An operations team notification design could include:

```text
Data finding requiring action within registered scope.
Service / environment / rule / time range: taken from finding context.
Owner: team accountable for the corresponding source and collection path.
First action: confirm real data vs. test sample, locate source,
check scanner action, and assess places that already received data.
Communication evidence: finding link and ID; do not copy sensitive values.
```

Do not manually add raw samples into broadly readable channels just to make notifications more prominent. Investigation access should come through links and appropriate permissions.

### 9.2. Zero Findings Does Not Prove Coverage

Zero matches may result from sources not emitting patterns, ill-fitting rules, wrong queries, disabled groups, data paths bypassing scanner, or search filters excluding findings. To distinguish these, know how much data enters scope and whether mock cases passed through the control step.

Track schema changes, service/env changes, new sending sources, and config versions. A once-working rule can still miss data when an app version moves an identifier from `message` into a new attribute.

If monitoring scan path liveness is required, design synthetic check events on a managed schedule with a signal received at destination. That verifies only chosen paths/cases, not that all real data is fully classified.

## 10. Data Sent Before Adding Rules Needs Separate Handling

Adding a rule for new streams does not prove existing data in other systems was replaced. Datadog guidance requires identifying scope, fixing upstream sources, and handling already-sent data; places to check can include indexes, archives, and notifications containing log samples. [Manage Sensitive Logs Data Access](https://docs.datadoghq.com/logs/guide/manage-sensitive-logs-data-access/).

A handling record should capture:

- Event time range and app version that began emitting the data.
- Service/env/source and query defining scope, without secrets in shared queries.
- Collection paths, export branches, and likely copy locations.
- Changes preventing new data and evidence they took effect.
- Measures for each historical data location, owner, and handling status.

Do not treat "no longer visible in Explorer with this account" as proof of deletion everywhere. Restricting access, modifying streaming data, deleting data, and revoking credential validity are distinct outcomes; verify the exact required outcome.

If old data holds active API keys or tokens, handle credentials via incident response. Simultaneously fix the source logging that value, otherwise new keys may reappear in the same stream.

### Do Not Confuse Telemetry Scanner with Storage Repository Scanning

SDS has separate setup procedures for telemetry, cloud storage, code repositories, and other supported sources. Configuring one source does not automatically enable the rest. [Sensitive Data Scanner Setup](https://docs.datadoghq.com/security/sensitive_data_scanner/setup/).

Therefore, enabling scanner for new logs is not a full scan of historical archive buckets. If inspecting archived data is needed, verify deployment mode, data read location, and result types provided by the product separately.

## 11. Track Volume, Performance, and Changes

Scan scope must be a documented decision. Expanding to all services can raise processed volume; narrowing fields can miss copies. Every change must carry rationale and an appropriate verification suite.

Datadog provides the estimated metric `datadog.estimated_usage.sds.scanned_bytes` to track bytes scanned by SDS for Logs, APM, RUM, and Events. Use it as a usage signal per product description, rather than substituting finding counts for byte counts or calculating bills from one metric alone. [Estimated Usage Metrics](https://docs.datadoghq.com/account_management/billing/usage_metrics/estimated_usage_metrics/).

A before/after observation approach:

| Signal Group | Question to Answer |
| --- | --- |
| Volume entering scope | Are there new sources, query changes, or larger events? |
| Matches by rule/service | Is there a new data type or a source emitting bad schemas? |
| Output and collection latency | Is there backlog, data loss, or changed arrival time at destinations? |
| Worker/collector resources if self-operated | Does new config overload processing components? |
| Investigation value post-change | Do fields required for debugging still work? |

For actual usage and billing, check usage/billing screens alongside organization terms. Do not pick a sampling rate just to reduce usage and continue describing the design as a full redaction layer for protected data.

### Plan for When Processing Components Fail

For pre-egress controls, drill scenarios in an isolated environment: Worker down, invalid rule config, queue growth, and sources failing over to fallback paths. Verify actual output: queued, dropped, retried, or routed elsewhere depending on design and components used.

Do not assume a failure blocks raw data. Nor should you build bypass paths to restore traffic without checking data requirements. Choose failure behavior before deploying and observe it using mock data.

When rolling back a rule to restore diagnostic information, verify whether raw data is replayed. A technical rollback can change data protection outcomes; change records must reflect both.

## 12. Practice Exercise: Pick the Right Processing Point for checkout-api

### Scenario A — Cloud Processing Only

Use mock data and a known test source. Design a scanning group/rule for test scope, choose redact action, and verify new events after config takes effect. State clearly that conclusions apply only to verified events/cases.

Then answer: at the moment scanner processed, which boundary had data already crossed? What can be proven about output in Datadog, and what remains unproven about paths prior to intake? Answers must include a diagram, not only a screenshot showing a placeholder.

### Scenario B — Pre-Egress Processing Requirement

Choose an Agent or Worker fitting the test architecture. Place the processing step upstream of outbound transmission and verify no listed branch bypasses it. Send the same mock case suite and confirm output at each destination.

Also record where raw events may exist prior to scanner. If goals include not writing values to source files, propose an application schema change and re-test from event creation.

### Scenario C — A New Sending Branch Appears

Suppose an application version adds an exporter or a source sends directly, bypassing the active Worker. Update the diagram and pinpoint the gap. Choose needed changes, owner, and verification tests to prove the new path meets the same requirement.

Do not mark the new path passing merely because the Worker's overall dashboard still shows matches from old sources. Evidence must tie to the new source and destination.

### Exercise Completion Record

Records include data requirements, boundary diagram, source/destination list, processing location, rule/filter/action, test suite, and per-case results. Include owner, config version, verification timestamp, and unverified scope.

When a finding arises, operations teams need to know which source emitted the data, where values are processed, and where copies may still exist. That provides the basis to both investigate errors effectively and apply the right fix to the collection path rather than merely masking one visible field.
