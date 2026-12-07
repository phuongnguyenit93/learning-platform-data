# Searching Text, Attributes, Tags, and Boolean Syntax

During incident investigation, a broad query helps find clues, whereas a query with explicit attributes and tags helps verify hypotheses. Searching for the word "timeout" in a message differs from searching for an exact error code in `error.code`; filtering `env:prod` differs from finding the string `prod` appearing somewhere in the content.

This lesson explains how to choose text search scope, query attributes and tags, combine AND/OR/exclusions, and verify results against a small log set. Names and data are lab examples, not built-in metrics or logs in every account.

## 1. A search combines both time and expression

Log Explorer results depend on multiple factors:

```text
Organization and access permissions
  + log set/index being viewed
  + time range
  + search expression
  = result scope
```

A valid expression can still return empty results if the official timestamp falls outside the viewing range or the log is not in the dataset being queried.

Before writing a long filter:

1. Select the right organization and data source.
2. Select a time range covering the incident.
3. Start with a service or a known ID.
4. Open a sample log to inspect actual fields and tags.
5. Add conditions step by step.

Log Explorer combines the time range with the search query; the time selected in the UI is not automatically included in every query snippet you copy. [Search Logs](https://docs.datadoghq.com/logs/explorer/search/).

When sharing investigation results, keep both the expression and the absolute time range with timezone.

## 2. Four common search methods

| Search method | Example | Scope |
|---|---|---|
| Free text | `timeout` | Default text fields such as `message` |
| Full-text | `*:timeout` | Searches across log attributes, including `message` |
| Attribute search | `@error.code:PAYMENT_TIMEOUT` | A specific attribute |
| Tags or reserved attributes | `env:prod service:checkout-api status:error` | Corresponding assigned context |

Free text does not scan every attribute. Datadog documentation notes it searches `message` and certain text fields like `title`, `error.message`, `error.stack`; full-text uses the `*:` prefix to expand scope across attributes. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/).

Points to remember:

- Having the word `ERROR` in `message` does not guarantee official `status` is `error`.
- Having the string `prod` in `message` does not guarantee the log has the tag `env:prod`.
- Having a custom JSON key named `service_name` does not guarantee official `service` was remapped.
- Full-text helps discover unknown fields; attribute search targets exact meaning once the schema is known.

## 3. Sample log set for self-testing

Assume the following six logs are all within the selected time range. `env` is a tag, `service`/`status` are official fields, and `error.code` and `http.status_code` are parsed attributes.

| ID | env | service | status | message | error.code | http.status_code |
|---|---|---|---|---|---|---:|
| L1 | prod | checkout-api | error | Payment timeout | PAYMENT_TIMEOUT | 504 |
| L2 | prod | checkout-api | warning | Retry scheduled | UPSTREAM_RETRY | 503 |
| L3 | prod | payment-api | error | Provider timeout | PROVIDER_TIMEOUT | 504 |
| L4 | staging | checkout-api | error | Payment timeout | PAYMENT_TIMEOUT | 504 |
| L5 | prod | checkout-api | info | Checkout accepted | none | 202 |
| L6 | prod | checkout-api | error | Provider rejected | PAYMENT_DECLINED | none |

There is no extra text field containing error codes in this model. This clearly separates searching `message` from searching `error.code`.

IDs L1–L6 are only for explaining results, not a special Datadog syntax. In lab exercises, use `record_id` or an equivalent attribute to cross-check.

## 4. Free text for finding clues in content

Query:

```text
timeout
```

With the sample table, the results are L1, L3, and L4.

Adding context:

```text
service:checkout-api env:prod timeout
```

The result narrows to L1. `service` selects the application, `env` selects the environment, and `timeout` selects the content.

Two words placed side by side combine with AND by default:

```text
Payment timeout
```

The intent is to select logs containing both words within the text search scope, not an OR operation.

Free text works by tokens and word-splitting rules; it is not an arbitrary byte-string search across the entire payload. Punctuation and tokenization can affect results. If you need to match a code with delimiters or an ID precisely, parsing it into an attribute and searching by attribute is usually clearer.

Do not conclude an error does not exist just because your guessed keyword is missing. The message might use "deadline exceeded" instead of "timeout", or the error might sit in `error.code` without the same word in `message`.

## 5. Full-text when you do not know which field holds the data

Example:

```text
*:PAYMENT_TIMEOUT
```

In the sample set, full-text finds L1 and L4 because the code sits in `error.code`. Free text `PAYMENT_TIMEOUT` does not necessarily find these two logs when the code only exists in that attribute.

Narrowing down:

```text
env:prod service:checkout-api *:PAYMENT_TIMEOUT
```

The result is L1.

Full-text is useful when starting from a code or snippet without knowing the schema. After opening a log and identifying `error.code`, switch to:

```text
env:prod service:checkout-api @error.code:PAYMENT_TIMEOUT
```

This expression explicitly states the error code must be in the `error.code` field, not merely appearing in an unrelated attribute.

A full-text sequence can be written with straight double quotes, for example:

```text
*:"Payment timeout"
```

Text matching rules still involve tokenization. Do not treat quotes as proof of raw-byte matching including every punctuation mark.

Full-text `*:` is not supported everywhere log filters are used. Current documentation limits it to applicable Log Management contexts and does not allow that exact syntax in some configuration filters or Live Tail. When moving a query to a pipeline/index, verify support rather than pasting blindly.

## 6. Attribute search: selecting a specific field

Custom attributes use the `@` prefix:

```text
@error.code:PAYMENT_TIMEOUT
```

Nested fields use dot paths:

```text
@http.status_code:504
```

Example JSON log:

```json
{
  "message": "Payment timeout",
  "error": {
    "code": "PAYMENT_TIMEOUT"
  },
  "http": {
    "status_code": 504
  },
  "request_id": "req-001",
  "operation": "submit"
}
```

These fields must be parsed before becoming schema-searchable attributes. A `message` containing a raw JSON-like string that has not been parsed is not equivalent to having `@error.code`.

Attribute searches are case-sensitive according to the documentation. If a source emits both `PAYMENT_TIMEOUT` and `payment_timeout`, check actual values or normalize in the pipeline; do not assume the two values match automatically.

Field names must also be exact. `@error.code`, `@error_code`, and `@exception.code` are different paths unless proper normalization/aliasing is configured.

## 7. Reserved attributes and tags do not use @ the same way

Common reserved fields:

```text
service:checkout-api
source:checkout
status:error
host:worker-01
trace_id:<actual_ID>
```

Key:value tags are also used directly:

```text
env:prod
team:commerce
region:ap-southeast-1
version:1.4.0
```

Do not add `@` to every key out of habit. `env:prod` filters the `env` tag; `@deployment_env:prod` targets a custom attribute `deployment_env`. Inspect the event structure to see how the information is stored.

If a label is not in `key:value` format, a corresponding tag search syntax such as `tags:<tag_value>` exists. However, for new designs, using `key:value` tag conventions makes filters clearer. [Using Tags](https://docs.datadoghq.com/getting_started/tagging/using_tags/).

A log can inherit tags from the workload, Agent, host, or integration. Matching one tag does not prove every log from the service carries that tag. When results are missing, compare a few specific events.

## 8. AND: conditions must all be true on a single event

These two expressions have the same intent:

```text
env:prod service:checkout-api status:error
```

```text
env:prod AND service:checkout-api AND status:error
```

Based on the sample table, the results are L1 and L6.

Conditions are evaluated per log. Having one checkout log in `prod` and another in `staging` does not make a single event satisfy both environments.

For example:

```text
env:prod AND env:staging
```

does not express "prod or staging". For events that only have one `env` like our sample set, the query returns no results.

If a real event happens to carry two `env` values due to conflicting tags, it can yield unexpected results. That does not turn AND into OR; fix or understand the event's tag set.

## 9. OR and parentheses to preserve exact scope

Selecting errors in either of two services:

```text
env:prod AND (service:checkout-api OR service:payment-api) AND status:error
```

Results from the table are L1, L3, and L6.

Selecting two environments for checkout:

```text
service:checkout-api AND env:(prod OR staging)
```

Results include L1, L2, L4, L5, and L6.

Can be written explicitly:

```text
service:checkout-api AND (env:prod OR env:staging)
```

When OR sits inside a longer condition, use parentheses to make the scope unambiguous. Compare two intents:

```text
env:prod AND (service:checkout-api OR service:payment-api)
```

```text
(env:prod AND service:checkout-api) OR (env:staging AND service:payment-api)
```

The first query retrieves both services in production. The second selects two different service/environment combinations.

Use uppercase operators like `AND` and `OR`. Lowercase words in the search bar may be interpreted as content keywords instead of operators depending on the grammar.

## 10. Exclusion with the minus sign

Example keeping production checkout but excluding info:

```text
service:checkout-api env:prod -status:info
```

The results are L1, L2, and L6.

Selecting errors while dropping a known code:

```text
service:checkout-api env:prod status:error -@error.code:PAYMENT_DECLINED
```

The result narrows to L1.

Exclusion does not replace positive conditions for defining scope. A query with only:

```text
-status:info
```

can match many log types unrelated to the incident. Start with meaningful `service`/`env` or source filters, then add exclusions.

Also distinguish "does not have this value" from "has the field with a different value". When the question requires the field to exist, add an existence condition explicitly.

## 11. Searching for existing or missing fields

Has attribute `error.code`:

```text
@error.code:*
```

Missing attribute `error.code`:

```text
-@error.code:*
```

In the sample set, the second query selects L5.

Has HTTP code and is not 504:

```text
@http.status_code:* -@http.status_code:504
```

The results are L2 and L5.

If you only exclude 504 without requiring the field to exist, L6 could be included despite lacking the field. Adding the existence condition clarifies intent and avoids treating logs without HTTP context as successful HTTP requests.

A missing field, a field that failed to parse, and a field not applicable to that event type are three different situations. Open a sample log to distinguish them before creating data-quality monitors.

## 12. Values with spaces or special characters

For an attribute with value `checkout:submit`:

```text
@operation_key:"checkout:submit"
```

Or escape the colon:

```text
@operation_key:checkout\:submit
```

For a request ID with delimiters, use quotes for clarity:

```text
@request_id:"req-001"
```

For a route template:

```text
@http.route:"/orders/{id}"
```

Use straight double quotes `"`, not curly word-processor quotes. The colon separating key/value in the query differs from a colon inside the value itself.

Some characters have syntax control meanings, such as parentheses, comparison signs, or wildcard characters. Escape them when searching for attribute values containing those characters.

For raw messages, many punctuation marks act as token separators and are not searched as raw punctuation. If a symbol sequence matters for investigation, extract it into a field and search by field rather than guessing escape variants.

## 13. Scoped wildcards

Example selecting services in the same family:

```text
service:checkout*
```

Example error codes by prefix:

```text
env:prod service:checkout-api @error.code:PAYMENT_*
```

In the sample table, the latter query selects L1 and L6.

Wildcards can broaden scope when new services or error codes appear. If you want two exact values, explicit OR is easier to control.

Quotes and wildcards have different meanings; do not wrap a wildcard expression in quotes and assume the pattern still behaves the same. When combining wildcards with special characters, verify escaping against real values.

Free-text wildcards also follow tokenization rules, not full-line regex. Choosing `service`/`env` filters before broad wildcard searches keeps results explainable and limits the search space.

## 14. Numeric comparisons and value ranges

When `http.status_code` is numeric with an appropriate numeric facet configuration, you can search for 5xx:

```text
service:checkout-api env:prod @http.status_code:[500 TO 599]
```

Results from the sample set are L1 and L2. L6 has no HTTP code so it is excluded even though its official status is `error`.

With `duration_ms` having numeric type and appropriate range filtering capability:

```text
service:checkout-api env:prod @duration_ms:>100
```

The threshold `100` here uses the field's contracted unit, such as milliseconds. Do not infer `100` means seconds purely from how a widget renders it.

Basic attribute value searches do not require creating facets for every field. However, range filtering and quantitative analytics require checking the appropriate facet/measure type; a string field containing `"100"` is not equivalent to a numeric field. [Log Facets](https://docs.datadoghq.com/logs/explorer/facets/).

Do not use `status:[500 TO 599]` to search HTTP 5xx: `status` is official severity, whereas the HTTP code lives in its respective business field.

## 15. Boolean filters individual events, not across multiple events

Suppose request `req-001` has two logs:

```text
Log A: operation=submit, result=failed
Log B: operation=retry, result=success
```

A query requiring both `result:failed` and `result:success` on a single event does not mean "the request failed then succeeded". Standard boolean search filters individual logs; it does not automatically join event sequences by `request_id`.

The first step is to search by `request_id`:

```text
@request_id:"req-001"
```

Then read the order, timestamps, and result fields. If you need to find requests that do or do not have another event type, you need dedicated analysis/correlation methods rather than ANDing two values on one log.

This is an important boundary when moving from basic search to business-flow investigation. A query returning 0 events does not prove no request ever satisfied those conditions across separate steps.

## 16. Investigation workflow from broad to narrow

Example investigating a checkout timeout in production:

```text
service:checkout-api env:prod
```

Search for content clues:

```text
service:checkout-api env:prod timeout
```

Once the schema is identified, switch to the specific code:

```text
service:checkout-api env:prod @error.code:PAYMENT_TIMEOUT
```

Open an event to grab `request_id`, `trace_id`, or related attributes, then inspect context:

```text
env:prod @request_id:"req-001"
```

At this step, you might intentionally drop the `status:error` filter to see logs before and after the failure. Keeping the error filter on too long can make you miss necessary retry or recovery logs.

With each new condition, note briefly what it selects. When a query unexpectedly turns empty, remove the recently added condition one by one to find where the scope shifted, instead of rewriting the whole expression.

## 17. When no logs are found

| Symptom | Check |
|---|---|
| Free-text search for ID finds nothing | The ID may only sit in an attribute; try the exact field or appropriate full-text |
| `@field` returns no results | Is the field parsed, with the exact path and casing? |
| `service` matches but `env` wipes out everything | Does the `env` tag exist on those same events? |
| OR pulls in too many logs | Do parentheses apply scope to both branches? |
| Exclusions still leave unrelated logs | Missing positive conditions or missing field |
| Wildcard inside quotes behaves unexpectedly | Pattern is interpreted differently; check escaping |
| Logs in Live Tail but missing in history | Indexing, exclusion, retention, timestamp, and index scope |
| Query works in Log Explorer but pipeline rejects it | Syntax may not be supported in configuration contexts |
| Error status present without HTTP code | Event is not HTTP or parser missed the field |
| Results differ between two people | Organization, permissions, time range, index, and effective query |

Live Tail shows flowing logs, including both indexed and non-indexed; at high volumes, the UI may sample for readability. Do not count visible Live Tail rows as the exact total of all incoming logs. [Live Tail](https://docs.datadoghq.com/logs/live_tail/).

Metrics syntax and logs syntax are not interchangeable. A metric expression with `avg:...{...}` is not a Log Explorer query. [Getting Started with Search](https://docs.datadoghq.com/getting_started/search/).

## 18. Practice exercises

Use the six sample logs or create a lab batch with distinct `record_id` values and a similar schema.

| Requirement | Suggested query | Expected results from table |
|---|---|---|
| Production checkout errors | `env:prod service:checkout-api status:error` | L1, L6 |
| Production checkout excluding info | `env:prod service:checkout-api -status:info` | L1, L2, L6 |
| Text timeout in production | `env:prod timeout` | L1, L3 |
| Payment error codes by prefix in checkout prod | `env:prod service:checkout-api @error.code:PAYMENT_*` | L1, L6 |
| Logs without `error.code` | `-@error.code:*` | L5 |
| Has HTTP code but not 504 | `@http.status_code:* -@http.status_code:504` | L2, L5 |
| Checkout in prod or staging | `service:checkout-api env:(prod OR staging)` | L1, L2, L4, L5, L6 |

After each query, translate it into one sentence and open the resulting logs to confirm. Try an unintended query like `env:prod env:staging` and explain why it differs from OR.

Self-check questions:

- How do free text and full-text differ in scope?
- Why might a code in `error.code` not be found by free text?
- Which fields use `@`, and which reserved fields do not?
- What does a space between conditions mean by default?
- Why are parentheses important when combining AND and OR?
- Does excluding a value require that the field exists?
- When should you use quotes, and when do you need wildcards?
- What data type and configuration should you check for HTTP code ranges?
- Why does ANDing two result types not automatically find requests that experienced both events?
- Besides the query, what information must be kept so others can reproduce the results?

A reliable query selects the exact event set and makes each condition's meaning explicit. Use text to find clues, use fields/tags to verify, and always include time and data scope in your conclusions.