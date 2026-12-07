# Error Tracking and Stack-Based Error Grouping

## 1. Learning Objectives

An incident can generate thousands of error records, yet operations teams usually need to address only a small number of meaningful problems. Error Tracking organizes error occurrences into groups for tracking, prioritization, and investigation. Grouping quality depends on the error data and how related occurrences are identified.

In this lesson, "trace" in stack-based grouping refers primarily to the stack trace and error metadata used for identification. It differs from a distributed trace, which describes the journey of a single execution. Both complement each other: the stack helps understand the code path of the error, while the trace helps understand the context and impact of that execution.

After this lesson, you will be able to:

- Distinguish between an error event, issue, stack trace, distributed trace, and fingerprint.
- Explain the benefits and limitations of automatic error grouping.
- Prepare error data with useful exception types, messages, and stacks.
- Recognize when a single problem is split into too many groups or unrelated problems are merged.
- Use `service`, `env`, `version`, logs, and APM to inspect error groups.
- Prioritize fixes by impact, verify after fixing, and control sensitive data.

Eligible data sources, supported fields, group customization capabilities, and state representation depend on the Datadog product, runtime, and configuration in use. Verify on your actual environment rather than assuming every log record at the error level automatically becomes an issue.

## 2. From Many Error Occurrences to One Actionable Problem

Suppose a timeout error during order confirmation occurs 3,000 times. Each occurrence has a different order ID, timestamp, and request, but all pass through the same call path to inventory.

If you process each log line individually, you waste time repeating work. If you merge all timeout exceptions across every service into a single problem, you may mix inventory errors with payment or authentication errors.

Error Tracking sits between those two extremes: aggregating occurrences based on signatures similar enough to investigate and track. The goal is a group with useful operational semantics, not merely reducing the number of displayed lines.

```mermaid
flowchart LR
    A[Error in application] --> B[Telemetry with error data]
    B --> C[Collection and normalization]
    C --> D[Identification and grouping]
    D --> E[Issue for investigation]
    E --> F[Logs, traces, and impact]
    F --> G[Fix and verification]
```

The diagram illustrates the conceptual steps. Whether errors are collected from APM, logs, or another source, along with the prerequisites for creating an issue, depends on supported configurations. Do not treat this as a single processing pipeline for every type of application.

## 3. Five Concepts That Must Be Kept Distinct

| Concept | Meaning | Should Not Be Equated With |
|---|---|---|
| Error event or occurrence | A single error record captured by a collection source | A single user or a single request |
| Issue | An error group organized by the system for tracking and investigation | A proven root cause |
| Stack trace | A sequence of frames and exception details from the runtime | A distributed trace of a request |
| Distributed trace | Related spans within a single distributed execution | A fingerprint used for all similar error occurrences |
| Fingerprint/signature | A signature or key used to identify a group according to the applied mechanism | A trace ID, user ID, or order ID |

A single request can generate multiple error events: a failing dependency, multiple retries, an error span, and a log at the handler layer. An error in a background job might also have no associated HTTP request.

An issue with many occurrences does not prove that every occurrence shares the same final cause. It is a dataset grouped by rules. You still need to inspect representative samples, context, and the error path.

## 4. What Does a Stack Trace Tell You?

A Java exception can carry:

- Exception type.
- A message describing the error.
- Frames at the time the stack was captured.
- A `Caused by` cause chain.
- Additional details such as suppressed exceptions depending on the case.

Abbreviated example:

```text
InventoryUnavailableException: Cannot read inventory
    at CheckoutService.confirm(...)
    at CheckoutController.confirm(...)
Caused by: SocketTimeoutException: Read timed out
    at InventoryClient.fetch(...)
    at InventoryGateway.read(...)
```

The example only illustrates the information to preserve, not an actual stack from a specific library. Both the business-layer wrapper and the underlying cause can be useful. If you store only the string "Cannot read inventory", you lose the cause type and the call path.

A stack trace typically shows where the exception was created or captured according to runtime behavior. It does not by itself tell the entire execution history prior to the error, all local variables, or downstream state. Distributed traces, logs, and metrics help fill in those parts.

Do not assume the first frame is always the location that needs fixing. It may be a library, a wrapper, or the symptom detection point. Read the cause chain and meaningful application frames.

## 5. Automatic Grouping Is a Recognition Model

Error grouping systems may rely on error type, message, stack, code location, and other fields depending on the source and active algorithm. Do not treat a simplified formula as an exact description of Datadog's internal algorithm.

A useful mental model is:

```text
Structured error data
    → identify stable parts
    → distinguish from per-run variable parts
    → create or match an appropriate group
```

Stable parts may include the exception type, application call path, and failing operation. Variable parts may include request ID, timestamp, order ID, or input values.

If variable parts dominate identification, a single problem can be split into too many issues. If too much distinguishing information is stripped, different errors can be merged. This does not mean every variable value must be removed from all telemetry; keep appropriate context in separate fields and control the data.

## 6. Two Common Grouping Pitfalls

### Over-Splitting Into Too Many Groups

For example, the same error has messages:

```text
Cannot confirm order 10001 at 10:01:02
Cannot confirm order 10002 at 10:01:03
Cannot confirm order 10003 at 10:01:04
```

If the system does not recognize the stable part, changing values can create multiple groups. Another cause is a truncated stack or records that differ on their only remaining line.

The operational symptom is many small issues with the same call path and the same fix. On-call responders have to repeat triage while total impact is fragmented.

### Over-Merging Too Broadly

For example, every error uses the same message:

```text
Something went wrong
```

Without an error type and stack, inventory timeouts, payment data errors, and authentication errors become hard to distinguish. An overly broad custom fingerprint can create the same problem.

The symptom is a single issue containing dissimilar exceptions, endpoints, or resolutions. Fixing one part leaves errors from other paths in the same issue, making tracking confusing.

## 7. Preparing Structured Error Data

A useful error record should include at least workload identity, timestamp, error type, message, and stack when available. For a log source using an appropriate schema, the structure can be represented as follows:

```json
{
  "service": "checkout-api",
  "env": "staging",
  "version": "checkout-42",
  "status": "error",
  "message": "Inventory read failed during order confirmation",
  "error": {
    "kind": "java.net.SocketTimeoutException",
    "message": "Read timed out",
    "stack": "java.net.SocketTimeoutException: Read timed out\n    at InventoryClient.fetch(...)\n    at CheckoutService.confirm(...)"
  }
}
```

The stack in the example is abbreviated. When implementing, verify the parser, normalized fields, and Error Tracking requirements for that exact data source; having JSON similar to the example does not prove an issue will automatically appear.

Do not assume log schemas and span schemas share the same attribute names or mappings. Tracers, loggers, and pipelines may use different mechanisms. Inspect the actual received data at the source before investigating grouping behavior.

Context fields such as operation, normalized route, or dependency can aid triage, but they do not replace the stack. Avoid putting secrets, payloads, or personal data into messages just to be "detailed enough."

## 8. Preserve the Exception Instead of Logging Only the Message

In Java, logging only `exception.getMessage()` usually discards the exception type, stack, and cause chain. If the logger is configured properly, passing the exception object in the appropriate argument preserves fuller information.

Illustrative example with a logger overload accepting `Throwable`:

```java
logger.error("Inventory read failed during order confirmation", exception);
```

Verify that the logging framework, formatter, and collector actually preserve the exception as the expected data. A formatter that prints only the message can still lose information even if the code passes the `Throwable`.

When translating exceptions across business layers, preserve the cause if semantics permit:

```java
throw new InventoryUnavailableException(
    "Cannot read inventory during confirmation", cause);
```

`InventoryUnavailableException` is an application-defined business exception type and needs a constructor accepting the cause. This example does not require both logging and rethrowing at every layer.

If every layer logs the same exception and rethrows it, a single error can generate multiple nearly identical records. Decide which layer is responsible for logging the final event and preserve context at the necessary layers, avoiding multiplying occurrence counts without adding value.

## 9. Multi-Line Stacks Must Remain a Single Event

A stack trace spans multiple lines. If a collector splits each line into an independent log, the exception line and the frames may no longer belong to the same event for analysis.

Structured data with a single `stack` field usually keeps event boundaries clearer. If the application outputs multi-line text, configure collection appropriately for the format and verify the received result.

Pipeline issues to check:

- Stack truncated by size limits.
- Application frames stripped during processing.
- Error fields still trapped inside an unparsed JSON string.
- Cause chain lost after remapping.
- Status or source assigned incorrectly.
- Redaction rules unintentionally wiping out all identifying information.

Read a sample of processed data before modifying the fingerprint. If the input already lacks a stack, changing grouping rules may only mask the symptom and make new issues less accurate.

## 10. Custom Fingerprints Need a Clear Purpose

Some sources and configurations may support providing a fingerprint or customizing grouping. Use only supported capabilities and verify the exact field name, scope, and behavior in your actual environment.

Before customizing, answer:

```text
Where is automatic grouping going wrong?
Which errors should genuinely belong in the same group?
Which errors must stay separate?
Who owns the fix for the group?
Will the rule remain stable across deploys?
What data is still retained to investigate individual occurrences?
```

An illustrative policy key might be:

```text
checkout.confirm.inventory.read-timeout
```

This is an example of the semantics of a stable key, not a Datadog configuration attribute name. It makes sense only if the aggregated occurrences truly share the same investigation scope. Do not lump every timeout system-wide into this key.

Do not use trace ID, order ID, user ID, timestamp, or an entire message containing variables as a fingerprint. Those values change per occurrence, defeating the goal of identifying recurring problems.

## 11. Evaluating Grouping Rules From Both Sides

A good rule avoids both false splits and false merges. Prepare a small, intentional set of samples:

| Sample | Characteristics | Expectation to Review |
|---|---|---|
| A1 and A2 | Same inventory timeout, different order IDs | Likely should be in the same group |
| A3 | Same error, different timestamps | Should not split solely due to timestamp |
| B1 | Payment timeout on a different call path | Likely needs to be separate from A |
| C1 | Valid input validation error | Do not merge by default with infrastructure errors |
| D1 | Same business wrapper type but different cause | Check whether cause chain is preserved |
| A4 | Same error after deploy, changed line numbers | Check whether keeping the group across versions makes sense |

Expectations should follow remediation goals, not merely matching exception names. Two timeouts might stem from the same failing dependency, yet still require different ownership or fixes.

Do not claim automatic grouping always splits or always preserves groups when code line numbers change. Algorithms and data sources may normalize differently. Verify with your own real data.

If you change a rule, record when and why. Issue counts before and after the change may no longer be directly comparable; fewer issues do not automatically mean errors decreased.

## 12. Service, Env, and Version Help Interpret Groups

Error groups are only useful when you know which workload is affected. `service` identifies the logical application, `env` distinguishes environments, and `version` correlates with deployments.

Example of an issue with occurrences in both versions:

```text
checkout-41: already appeared earlier
checkout-42: continues to appear after deploy
```

That differs from an error first observed only in `checkout-42`. However, "first seen" in observational data is not necessarily the absolute first occurrence in system history. Newly enabled collection, retention, backfill, or grouping rule changes can affect interpretation.

Do not add `version` to a fingerprint out of habit if the goal is to track the same problem across releases. Doing so can create a new issue on every release even when the bug remains unfixed. Conversely, genuinely different behavioral changes should be reviewed to avoid meaningless merging.

Grouping scope across services, environments, or sources depends on product behavior. Do not infer that identical fingerprint strings guarantee an organization-wide scope; verify how the actual system applies them.

## 13. Stack Traces and Distributed Traces Complement Each Other

A stack trace helps locate the code path of the error. A distributed trace shows which operation failed, which dependency was called, whether retries occurred, and what the overall request outcome was.

An investigation sequence:

1. Open the issue and inspect several representative occurrences.
2. Confirm error type, stack, `service`, `env`, `version`, and timestamp.
3. If supported trace links exist, navigate to the corresponding span or trace.
4. Read dependencies, timeouts, retries, and execution branches around the error.
5. Cross-check logs and metrics within the relevant timeframe.
6. Check the final business outcome rather than just a single span's status.

An exception caught and handled with a fallback can mark a dependency span as errored while the final request still returns success per application policy. You need to know whether the fallback satisfies business requirements, not merely see HTTP 200.

Conversely, an error response does not always come with a useful exception stack. Errors may be generated via conditional checks returning a status. Instrumentation and application data determine what evidence is available.

## 14. One Request Can Produce Multiple Observable Errors

Suppose out of 10,000 requests, 50 encounter a failing dependency. Each of those requests retries three times and each attempt logs an error event:

```text
Affected requests: 50
Error events from attempts: 150
Affected request rate: 50 / 10,000 = 0.5%
Event-to-request ratio: 150 / 10,000 = 1.5%
```

The two ratios have different denominators and meanings. Furthermore, a single attempt may produce both an error span and an error log depending on collection. Do not assume sources automatically deduplicate every event from the same request.

Therefore, occurrence counts help show error data frequency, but do not automatically equal failed users, requests, or transactions. Measuring impact requires counting in the appropriate unit.

A background error can affect many requests without generating one occurrence per user. Conversely, one user can trigger many requests and retries. Keep units explicit when reporting impact.

## 15. Prioritize Issues by Impact

Do not sort solely by occurrence count. An infrequent error that blocks checkout may be far more critical than a frequent error in a secondary task that recovers safely.

| Perspective | Question |
|---|---|
| Business | What can users no longer do? |
| Scope | Which service, endpoint, region, version, or workload group is affected? |
| Frequency | Is the error rising, falling, or a single spike? |
| Final outcome | Is there a fallback, successful retry, or complete failure? |
| Recency | After which change was the error newly observed? |
| Resources | Is the error exhausting pools, building backlogs, or amplifying load via retries? |
| Data reliability | Is the group homogeneous and is any data missing? |

Use error rate and latency metrics to put occurrences into traffic context. An issue that doubles while traffic grows tenfold differs from an issue that doubles while traffic drops.

Assign ownership based on the actual service or business path. A stack inside a shared library does not automatically mean the library team owns the incident; the cause may be application configuration or usage.

## 16. Issue Triage Workflow

You can use a short investigation loop:

```mermaid
flowchart TD
    A[Issue to review] --> B[Inspect several occurrences]
    B --> C{Is the group homogeneous?}
    C -->|No| D[Check schema, stack, and grouping rules]
    C -->|Yes| E[Identify service, env, version, and impact]
    D --> E
    E --> F[Correlate logs, traces, metrics]
    F --> G[Hypothesize cause]
    G --> H[Change or mitigate impact]
    H --> I[Verify under appropriate traffic]
```

The first occurrence helps you get started, but does not always represent the entire group. Pick additional samples from different times, versions, and call paths if the issue has multiple variants.

Record known facts separately from assumptions. For example, "`SocketTimeoutException` in `InventoryClient`" is stack evidence. "Inventory server is overloaded" is only a hypothesis requiring downstream metrics or data to confirm; network, pool, or deadline issues may also be involved.

Closing, resolving, or changing state in the tool is a management action. It does not by itself verify that fixed code is running on every instance serving traffic.

## 17. Scenario: A Timeout Issue With Two Causes

An issue has many timeouts in the same inventory-reading client. Initially, operations assumed all were caused by a slow inventory server.

Splitting occurrences by version and time reveals:

- The older version has some timeouts coinciding with a spike in downstream latency.
- The newer version has many timeouts even when downstream is stable.
- Traces in the newer version show long pool wait times before sending requests.
- Because the wrapper stack is identical, the records were grouped together.

The error group is useful because the same business path is affected, but it is not enough to prove a single cause. You must separate the hypotheses: slow downstream at one point in time vs. client configuration/resource contention in a specific version.

Deciding whether to keep or split the issue depends on tool capabilities and tracking goals. Either way, documentation must distinguish the two conditions and two verification checks. Do not apply the same remediation to every occurrence simply because they share a group.

## 18. Scenario: Many Issues After Changing Logging

After a deployment, the number of issues spikes sharply while the failed request rate stays flat. New messages include the order ID and timestamp, and the formatter no longer preserves the exception in a stack field as before.

The check is to compare a log sample before and after:

1. Are error type and stack still parsed properly?
2. Did the message introduce variable parts?
3. Is a single stack being split into multiple logs?
4. Is the same exception being logged again across multiple layers?
5. Did the pipeline change mapping or redaction?

If the cause is a change in grouping data, fix the schema and verify new data before concluding the application introduced many bugs. Note when the logging change occurred because issue counts across the two periods no longer share the same definition.

Do not solve this by setting one global fingerprint for all errors. That may shrink the group count while hiding genuinely distinct problems.

## 19. Verification After a Fix

A fix must be confirmed on the right version, environment, and traffic. Seeing no new occurrences during a quiet traffic window is insufficient evidence.

Recommended steps:

- Verify the artifact and version have reached the required instances.
- Check whether older versions are still serving requests.
- Trigger or observe the previously failing path with appropriate data.
- Compare occurrences over time alongside request and business outcomes.
- Check retries, fallbacks, latency, and resources to catch masked or shifted errors.
- Observe long enough for trigger conditions, especially scheduled or high-load errors.

If the stack or message changes after the fix, the error may reappear under a different issue. Fewer occurrences in the old group do not guarantee the cause disappeared. Watch overall error rates, new groups, and business outcomes.

Conversely, occurrences from a still-running old version or delayed data do not prove the fix in the new version failed. Read the event's `version` and timestamp rather than only when it appeared in the UI.

## 20. Controlled Error Grouping Lab

Use a lab application and synthetic data. Prepare cases with known expected outcomes without needing heavy load:

| Case | Intentional Change | What to Verify |
|---|---|---|
| Repeated same error | Keep code path, change synthetic ID | Does the group split due to variable values? |
| Different cause | Same wrapper, different cause | Is enough of the cause chain preserved to distinguish them? |
| Different call path | Same exception type, different operation | Does grouping match investigation goals? |
| Across versions | Change version, keep logic bug | Can you track that the error persists after deploy? |
| Retry | One request with multiple attempts | Distinguish occurrences from affected requests |
| Fallback | Dependency fails, final outcome recovers | Understand technical error vs. business outcome |
| Missing stack | Record has message only | Recognize data limitations before tuning grouping |

For each case, record the input data, collection source, resulting group, and expectation. If the product or configuration does not ingest a given data type, note the missing prerequisite instead of assuming the grouping algorithm is broken.

Only test custom fingerprints after understanding automatic grouping and confirming source support. Retest both cases that should merge and cases that should remain separate.

## 21. Sensitive Data, Cardinality, and Cost

Exception messages may contain URLs, queries, user data, or connection details. Stacks can also expose code structure and libraries. Select necessary data, mask sensitive parts per policy, and inspect post-processing output.

Avoid both extremes: dumping full payloads into error messages, or stripping error types and stacks until groups become useless. Usually you should keep stable technical information and put permitted context in separate fields.

Variable identifiers like request IDs can be helpful for looking up a single execution, but should not be used as fingerprints or tags on every metric. `service`, `env`, `version`, normalized routes, and stable operation types are easier to aggregate.

Reducing issue counts by merging broadly does not mean collected data volume or cost decreased. Cost depends on the source and pricing model of the product in use. Monitor log/trace volume, retry duplication, and data value while preserving evidence needed for investigation.

Error Tracking organizes error data; it does not fully replace alerting, SLOs, logs, APM, or testing. A tracked error group still needs impact detection and an appropriate response workflow.

## 22. Issue Record Template

```text
Problem description and impact:
Service / env / version:
Error data source:
Observation window:

Identification signature:
Exception type:
Stable message:
Important call path and cause:
Custom fingerprint used?:

Group check:
Representative occurrences:
Signs of over-splitting or over-merging:
Differences by version / endpoint / time:

Impact:
Occurrences and counting unit:
Affected requests/transactions/users:
Retry / fallback / final outcome:
Supporting traces, logs, and metrics:

Cause hypothesis:
Remediation change:
Deployed version:
Verification method and observation window:
Remaining data limitations:
```

This template turns "there are many errors" into a scoped problem with clear ownership and verification criteria.

## 23. Self-Check Questions

1. Why is an issue not proof that every occurrence shares the same root cause?
2. What two different questions do a stack trace and a distributed trace answer?
3. What information is lost when logging only `exception.getMessage()`?
4. Why are order IDs or trace IDs unsuitable as fingerprints for recurring errors?
5. How do you recognize that an issue is over-merging too broadly?
6. If issue counts rise while the failed request rate stays unchanged, where would you check the data first?
7. How does a request retrying three times affect how you read occurrence counts?
8. Why can a failing dependency span coexist with a successful response?
9. When a bug spans multiple versions, what consequence can adding `version` to the fingerprint cause?
10. Is having no new occurrences for one hour sufficient to confirm a fix?
11. Why can a message or stack change after deployment make verification harder?
12. How would you prioritize a low-occurrence error blocking checkout versus a high-occurrence error safely handled by a fallback?

Use error groups as the starting point of investigation: verify data and group homogeneity, correlate back to logs and APM, measure impact in the right units, and verify outcomes after changes. A useful group reduces repetitive work while preserving the distinctions needed to find the cause.