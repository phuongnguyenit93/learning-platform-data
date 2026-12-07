# Filtering by Time, Service, Environment, and Error Level

A log search page can contain many services, environments, and event types. If you only search for the word "error", you might hit an old message saying an error was resolved while missing a record whose `status` is `error` but whose message lacks that word.

Four dimensions define a clear investigation scope: **time**, **service**, **environment**, and **error level**. In Datadog, filter on the actual normalized fields or tags while knowing which dataset you are authorized to search.

This lesson walks through scoping step by step, reading queries, and confirming that results match your question. Service names, timestamps, and records are illustrative data.

## 1. Learning objectives

After this lesson, you can:

- Choose a reproducible time range and verify timezones.
- Filter the right `service` and environment, avoiding mixing staging with production.
- Distinguish reserved attributes, tags, and custom attributes.
- Use `status` to select severity rather than only searching words in `message`.
- Separate log severity from HTTP status codes.
- Combine AND, OR, and parentheses with exact scope.
- Investigate empty queries without prematurely concluding the system has no errors.

You should know that records contain timestamps, messages, metadata, and post-pipeline attributes. No collection configuration changes are needed to follow the reading and analysis steps here.

## 2. Write the question before writing the query

A sufficiently clear question:

```text
In production, which error or critical records did checkout-api have
between 16:00 and 16:15 on 2026-11-29 Vietnam time?
```

This states:

- A time range and timezone.
- A service.
- An environment.
- A specific set of severities.

It does not yet demand a root-cause conclusion or counting failed requests. First, the goal is to isolate the right set of events to investigate.

If the question is simply "are there errors?", it is easy to widen or narrow the scope based on what appears without noting that the question changed.

## 3. Time: choose exact bounds and timezone

The window 16:00–16:15 in Vietnam corresponds to 09:00–09:15 UTC in this example.

```text
Local time:        2026-11-29 16:00 to 16:15, UTC+07:00.
Corresponding UTC: 2026-11-29 09:00 to 09:15.
```

Check both the UI timezone and record timestamps. Do not look solely at hour digits and ignore the offset.

### Relative ranges vs. absolute ranges

| Range type | Best suited when | Limitation |
| --- | --- | --- |
| Recent, e.g., last 15 minutes | Monitoring ongoing activity | Range shifts as time passes |
| Absolute start and end bounds | Incident investigation, cross-checking, or sharing evidence | Must record exact date and timezone |

When switching from monitoring to investigation, record the absolute range. A "last 15 minutes" screenshot does not let someone else reproduce the view the next day.

### Boundaries and width

If an incident was reported at 16:05, you may need to look earlier and later to see the onset and recovery. Expand intentionally and record the new scope.

For records near boundaries, inspect exact timestamps and how the tool applies bounds. Do not rely on relative chart placement alone to decide whether a record belongs inside the window.

## 4. Event time differs from data arrival time

Logs may arrive late or have their timestamps remapped by a pipeline from an application field. A newly arrived record does not necessarily sit in the near-present event window.

When suspecting delayed data:

- Check the record's normalized timestamp.
- Compare source write time and collector send time if evidence exists.
- Verify timezone and time parser settings.
- Expand the range around the known event time.

Do not assume every interface exposes an identical ingestion-time field. Note explicitly which timestamp you observed directly.

A misconfigured date remapper can yield empty searches even though data arrived. That is a separate pipeline issue to check from collection failures.

## 5. Service: pick the canonical service identity

Example filter:

```text
service:checkout-api
```

`service` should be a stable identity, not a pod or instance name that changes across rollouts. However, investigations must rely on the actual values present in logs.

If an application sends `app=checkout-api` without mapping it to canonical `service`, querying on `service` may not match what you expect.

### Inspect a representative record

Open a full record and check:

- What value does `service` currently hold?
- Is this the standard field or a custom attribute with an overlapping meaning?
- Does a pipeline rename `service`?
- Do old and new sources use the same identity?

Do not assume from a repository or Deployment name that `service` in Datadog matches verbatim.

### When multiple services are needed

To investigate a related dependency, expand intentionally:

```text
(service:checkout-api OR service:payment-api)
```

Keep the same time and environment when comparing. Widening service scope is an investigative step; it does not mean every error in the results belongs to the same request or has a causal relationship.

## 6. Environment: do not mix distinct operational sets

If environment is attached via the `env` tag, for example:

```text
env:production
```

Combine:

```text
service:checkout-api env:production
```

Both conditions narrow the result set under query syntax. You can write `AND` explicitly:

```text
service:checkout-api AND env:production
```

Staging can generate intentional faults or test data. Mixing it with production easily skews user-impact assessment.

### Environment names must follow actual data

`prod`, `production`, and `prd` should not be assumed to match one value just because operators understand them as equivalent. Use standard conventions and check for rename transition periods if any.

When viewing a transition period:

```text
service:checkout-api (env:prod OR env:production)
```

Note clearly that you are combining two labels and verify whether they truly share the same business scope.

### Tags differ from custom attributes

If environment only exists inside a JSON attribute like `environment`, the query may need:

```text
@environment:production
```

If a field named `env` remains only a custom attribute in your stream, check how it is actually accessed rather than assuming it became an `env` tag.

Select based on post-processed records. Kubernetes namespaces, hostnames, or folder paths do not automatically grant an environment tag to every log.

## 7. Severity: use normalized status

Example selecting errors:

```text
status:error
```

Combining all three dimensions:

```text
service:checkout-api env:production status:error
```

`status` reflects severity according to the pipeline. A `level="ERROR"` field in JSON does not automatically prove standard `status` was set properly across all streams.

If data is unnormalized, you may need to inspect custom fields during investigation while logging the schema issue. Do not change your query and forget that downstream logic relying on standard `status` may still be broken.

### Severities must be selected explicitly

In our example, operators want `error` or `critical`:

```text
service:checkout-api env:production (status:error OR status:critical)
```

This is a specific set of levels, not a claim that it covers every higher level across all conventions. If your organization uses other values, define that set based on normalized data and operational policy.

Do not invent numeric or string comparisons to infer severity ordering if the tool and schema do not define it that way.

## 8. Searching words in message differs from severity filtering

An `info` record might say:

```text
Previous ERROR condition was resolved.
```

It contains the word `ERROR` yet is not automatically a current `error`-severity event. Conversely, `Dependency did not respond` might carry `status:error` without containing the word `ERROR`.

Use `status` to filter severity, then use `message` or error attributes to narrow content when needed.

Example of adding a content filter after establishing scope:

```text
service:checkout-api env:production status:error "payment timed out"
```

Check string-matching mechanics and how the data is processed. Do not assume from source-code capitalization or field names that every search follows identical rules.

### Exclusion does not equal healthy

A query excluding `error` can still contain records missing proper status or having other notable severities. "Not in `status:error`" is a set condition, not a conclusion that the system is safe.

Use explicitly defined severity sets when computing statistics or alerting.

## 9. Log severity differs from HTTP status code

Two distinct dimensions:

```text
status:error
→ Severity level of the log.

@http.status_code:[500 TO 599]
→ HTTP response code in the selected numeric range.
```

They can be combined:

```text
service:checkout-api env:production status:error @http.status_code:[500 TO 599]
```

However, that query only finds the intersection of both conditions. It may omit errors without an HTTP code or 5xx records logged at a different severity.

To investigate mismatches between log level and HTTP code, ask a separate question rather than collapsing them into one field.

4xx codes also need context-specific definitions. Invalid-input responses may be expected behavior; business failures may not surface as HTTP 5xx.

## 10. Testing queries against a known record set

Suppose we have these records, all times in UTC:

| ID | Time | Service | Env | Status | Content or HTTP code |
| --- | --- | --- | --- | --- | --- |
| L1 | 09:01 | checkout-api | production | info | Request succeeded |
| L2 | 09:03 | checkout-api | production | error | HTTP 504 |
| L3 | 09:04 | payment-api | production | error | Dependency timeout |
| L4 | 09:05 | checkout-api | staging | error | Test error |
| L5 | 09:06 | checkout-api | production | info | Message mentions ERROR recovered |
| L6 | 09:07 | checkout-api | production | critical | HTTP 500 |
| L7 | 09:08 | checkout-api | production | info | HTTP 400 due to invalid lab input |
| L8 | 09:16 | checkout-api | production | error | Outside window under review |

Select the example date and range 09:00–09:15 UTC, then query:

```text
service:checkout-api env:production (status:error OR status:critical)
```

Expected results from this set are L2 and L6.

### What did each filter exclude?

- Time excluded L8.
- Service excluded L3.
- Environment excluded L4.
- Severity excluded L1, L5, and L7.

If you only searched for the word `ERROR`, you could pick up L5 or miss records whose messages omit that word. If you dropped `env`, staging errors could be mistaken for production impact.

A small sample set helps verify semantics before running a query across millions of records.

## 11. Using parentheses to preserve scope

A desired question:

```text
Checkout in production, having error or critical.
```

Should be written explicitly:

```text
service:checkout-api env:production (status:error OR status:critical)
```

When adding multiple OR conditions, do not let a branch accidentally escape `service` or `env` scope due to operator precedence.

Example with multiple services in one environment:

```text
(service:checkout-api OR service:payment-api) env:production status:error
```

Write `AND`, `OR`, `NOT` per tool syntax and check results with a few representative records. Do not rely on natural-language reading when a query has multiple branches.

### Change one dimension at a time when narrowing down

If you widen time, drop `env`, and add multiple services simultaneously, an increase in results does not tell you which condition previously hid what you needed.

Keep notes of queries before and after. Each expansion should test one specific hypothesis.

## 12. When a query is empty, check systematically

A helpful sequence:

1. Confirm the right organization and site.
2. Check date, time, timezone, and bounds.
3. Search for a recent record with a known marker if an appropriate test exists.
4. Check actual `service`, including recent renames.
5. Check whether `env` is a tag or custom field and verify actual values.
6. Check normalized `status` against `level` in the payload.
7. Check permissions, index, retention, and exclusions.
8. Check the collector and delayed data if ingestion is unconfirmed.

Expand one dimension intentionally. If dropping `status` finds records, inspect their actual status instead of leaving the query broad indefinitely.

### Finding no errors differs from having no incident

The application might not log errors on that branch, a pipeline might drop fields, logs might be filtered out, or data might still be in flight. Impact could also be high latency while requests still succeed.

Cross-check metrics and traces in the matching scope when the question concerns service health. Logs are one source of evidence, not the entire system.

## 13. Results depend on the permitted dataset

A search can be constrained by permissions, indexes, retention, data policies, or display modes. A list of records on screen is not automatically the entire event population.

Know:

- Which data scopes are being searched?
- Are there limits or sampling in the active view mode?
- Are older records still within retention?
- Is there a difference between the real-time view and the stored search set?
- Were records excluded from the index despite being ingested?

Do not call a filter or column selection data loss. Open full records when verifying fields, and verify retention policies before concluding no records exist.

## 14. From error set to detailed investigation

Once scope is right, pick a representative record and ask:

- What kind of error occurred, and on which operation?
- Is a `request_id` or trace context available?
- Do version and pod/instance share common traits?
- Were there related deployments or dependency changes in the same window?

Example searching a specific request once fields are normalized:

```text
service:checkout-api env:production @request_id:"lab-r001"
```

Do not assume every record sharing a `request_id` is retained or that the same ID carries identical semantics across every service. Verify correlation contracts and metadata.

If expanding to `payment`, keep the same time and environment, then use proper context to correlate. Two errors close in time are a clue, not proof of causality.

## 15. Counting logs does not automatically equal counting failed requests

One request can produce multiple logs. One exception can split into multiple records if multiline parsing is misconfigured. Retries can generate multiple events for the same logical task.

If a query returns 100 error records, check before calling it 100 failed requests:

- How many records can one request emit?
- Is the data complete or sampled/filtered?
- Is there duplicate collection from stdout, files, or sidecars?
- Does an ID uniquely identify the task per the used definition?

When you need service-wide request error rates, use counting data with a matching definition and denominator. Indexed logs are not automatically a complete ledger of every request.

## 16. Recording and sharing reproducible queries

A good note includes:

```text
Investigation question:
Organization / site / data scope:
Start and end date/time:
Timezone or UTC window:

Service and env:
Severity set:
Full query:
Whether fields used are reserved, tag, or custom:
Conditions tested when expanding:

Sample record or authorized reference ID:
Observed findings:
Unproven claims:
Next verification step:
```

If saving a view or sharing a link, check whether it locks an absolute range or stays on relative time. Recipients also need matching permissions; a link does not grant data access.

Do not put tokens, secrets, or unnecessary user payloads into screenshots and notes. Use lab records or references per access policies.

## 17. Common filtering mistakes

| Mistake | Consequence | How to verify |
| --- | --- | --- |
| Confusing UTC with local time | Searching wrong window | Record offset and compare record timestamps |
| Searching `message` for "error" only | Wrong severity set | Use canonical `status`; inspect `level` field |
| Omitting `env` when inspecting a service | Mixes lab or staging errors | Filter actual environment |
| Using Deployment name instead of `service` | Missing data | Inspect `service` on post-processed records |
| Using `env` when data only has another custom field | Query misses | Check structure and proper `@` syntax |
| OR without parentheses | Wider results than intended | Test with sample set and write explicit scope |
| Treating HTTP 5xx as all business failures | Missed or misunderstood impact | Define each outcome type |
| Empty query means healthy system | Ignores coverage gaps | Check ingestion, permissions, retention, and other signals |

## 18. Thought exercise

Checkout slowness is reported at 16:05 Vietnam time. The current query uses "last 15 minutes", searches for the text `ERROR` across all services and all environments. Results include many staging errors and an `info` message stating an old error was resolved.

Rewrite the workflow:

1. Pick an absolute range with an explicit timezone.
2. Filter production checkout using actual `service` and `env` values.
3. Choose the severity set the question requires checking.
4. Explain why the new query might still fail to reflect latency impact.
5. If the query returns empty, list three dimensions you will check next in order.
6. If you need to inspect `payment`, how do you expand the query without mixing staging?
7. What evidence and limitations will you record when reporting results?

Your work meets expectations when scope stays explicit, keywords are not treated as severity, and error log counts are not called failed requests without basis.

## 19. Self-check

1. Why does absolute time make investigations more reproducible than a relative range?
2. How does event timestamp differ from log arrival time?
3. How can canonical `service` differ from application name in a payload?
4. How does the `env` tag differ from a custom attribute in access syntax?
5. Which two questions do severity and HTTP status code answer?
6. What role do parentheses play when combining multiple OR branches?
7. Which policies or permissions can make search results a subset?
8. Why does a query with zero errors not prove the service has no impact?
9. What context must be recorded when sharing results?

Answer with a query, a time range, and a few records with expected outcomes. A filter is valuable when you can explain which events it keeps and what it does not yet allow you to conclude.