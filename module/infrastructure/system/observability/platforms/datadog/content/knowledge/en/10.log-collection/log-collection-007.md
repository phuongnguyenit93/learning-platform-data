# Include/Exclude Filtering and Redacting Content Before Shipping

A log source may emit noisy repetitive lines, operationally unnecessary details, or fields that should never leave the source boundary. Include/exclude filtering selects which records continue through the collection path. Redaction (masking) keeps the record while replacing portions of its value with a placeholder.

In the Datadog Agent, supported log processing rules can perform these operations before forwarding logs along the corresponding route. To use them safely, you must know which source a rule applies to, what content it matches, and what data will be absent on the receiving side.

This lesson uses synthetic fixtures and source-level rules for hands-on practice. Values named `token` in the examples are test strings, not real secrets.

## 1. Distinguish three actions

| Action | Meaning | Outcome |
| --- | --- | --- |
| Include | Keep only records matching the condition | Remaining records are not sent per the rule |
| Exclude | Drop records matching the condition | Non-matching records continue per configuration |
| Mask | Replace matching text with a placeholder | Record remains, with part of its content altered |

Examples:

```text
Frequent repetitive successful health checks
  → consider excluding within an appropriate scope

Capture only events for a very narrow test source
  → consider include with an explicit contract

A test field should preserve structure without keeping the value
  → mask that value
```

Filtering is not random sampling. A rule dropping all records of a given type eliminates that entire category per the condition rather than producing a representative sample.

## 2. Understand the "before shipping" boundary

```mermaid
flowchart LR
    A[Application emits log] --> S[File/stdout or initial log store]
    S --> C[Agent reads source]
    C --> R[Filter or mask rules at Agent]
    R --> T[Shipping path]
    T --> D[Datadog ingestion and processing]
```

In this pipeline, Agent rules alter only the data shipped by the Agent. They do not retroactively edit original files or runtime logs existing upstream of the Agent.

Distinguish processing locations:

| Processing point | What it can affect |
| --- | --- |
| Inside the application before writing | Content generated and written to the log source |
| At the Agent/collector before intake | Data traveling from that hop to Datadog |
| In a platform-side pipeline | Data from that processing stage onward |
| Indexing/retention policies | Searchability or retention per specific policies |

A non-indexing policy does not mean data was blocked from leaving the application or being ingested. If a requirement forbids transmitting a field, enforce it at the boundary that satisfies that requirement.

Changing a rule today likewise does not redact or delete previously sent data. Historical data follows its own lifecycle and management mechanisms.

## 3. Prioritize minimal emission at the source

The easiest approach to govern is for applications to log only fields needed for observability. Never log entire headers, bodies, or environment variables hoping a regex will strip every sensitive detail later.

A clean schema design might include:

- Timestamp and severity level.
- Service, environment, and version where appropriate.
- Meaningful event name and outcome.
- Authorized correlation identifiers.
- Metrics or error categories needed for investigation.

Filtering and masking rules add a processing layer rather than replacing a logging contract. The same sensitive value might appear across multiple fields or in an alternate representation not covered by a single rule.

## 4. Prepare a synthetic fixture

Suppose a single-line JSON source emits these records:

```json
{"event_name":"health_check_success","outcome":"success","message":"Synthetic healthy response"}
{"event_name":"checkout_completed","outcome":"success","auth_token":"DEMO_ONLY_TOKEN_ABC","message":"Synthetic checkout completed"}
{"event_name":"payment_timeout","outcome":"technical_error","auth_token":"DEMO_ONLY_TOKEN_DEF","message":"Synthetic dependency timeout"}
{"event_name":"health_check_failed","outcome":"technical_error","message":"Synthetic unhealthy response"}
```

Test contract:

| Record | Expected outcome |
| --- | --- |
| Successful health check | Dropped by the lesson's exclude rule |
| Checkout completed | Kept, `auth_token` value masked |
| Payment timeout | Kept, `auth_token` value masked |
| Failed health check | Kept so failures remain observable |

The fixture uses distinct event names for success vs. failure. This avoids dropping every line containing the word `health` and accidentally discarding actionable failures.

## 5. Configure `exclude_at_match` at the source level

Assuming the Agent has logs enabled and can read the source file, a snippet might look like:

```yaml
logs:
  - type: file
    path: /var/log/learning-checkout-api/app.log
    service: learning-checkout-api
    source: nodejs
    tags:
      - env:lab
    log_processing_rules:
      - type: exclude_at_match
        name: drop_lab_successful_health_checks
        pattern: '"event_name"\s*:\s*"health_check_success"'
```

This illustrates a lab source configuration; paths and sources must fit your deployment.

### 5.1. Rules match raw content, not Explorer queries

`pattern` is a regular expression evaluated against the raw content at that stage. It is not a search query such as:

```text
@event_name:health_check_success
```

The `@...` syntax searches parsed custom attributes in the UI/query engine; never put it into an Agent regex expecting field-aware JSON parsing.

### 5.2. Why not match just the word "health"?

An overly broad pattern can match genuine errors, startup banners, or unrelated message text. The fixture targets an explicit field-name and value pair to express exact intent.

Even a targeted regex must be tested against the real schema. If the source renames a field, the rule stops matching; if message text embeds a matching substring elsewhere, unintended matches can occur.

### 5.3. Excluding drops data downstream

Records dropped at the Agent never reach Datadog log-to-metric rules on that route. If health checks previously fed a metric or investigation workflow, filtering changes those downstream results.

Originals may persist briefly at the source per local lifecycle, though you should not assume everything can always be re-read and resent. Sources may rotate or be deleted before a bad rule is noticed.

## 6. Configure `include_at_match` with clear scope

A test source might need to retain only two event types:

```yaml
log_processing_rules:
  - type: include_at_match
    name: include_selected_lab_events
    pattern: '"event_name"\s*:\s*"(checkout_completed|payment_timeout)"'
```

The intent is to keep completed checkouts or payment timeouts matching the pattern. Unlike the exclude rule above, any other events outside this allowlist do not pass the include rule.

### 6.1. Multiple include rules do not act as an arbitrary OR

Under the Agent's include mechanics, multiple include rules require records to satisfy every corresponding include pattern. Do not write one rule for checkout and a separate rule for payment assuming matching either one suffices.

If you want OR logic, express the alternatives inside one pattern as shown above, or use a supported mechanism with those exact semantics. Test with records matching each branch as well as records matching none.

### 6.2. Allowlists easily drop new events

When an application introduces a new error type and the include rule is not updated, new data is silently excluded. Therefore, `include_at_match` works best when the source and event contract are strictly controlled.

Never deploy an allowlist solely to cut unexplained volume. Know exactly which records are dropped and who maintains the rule when schemas evolve.

## 7. Redact content with `mask_sequences`

Example source rule replacing the `auth_token` field pair in the fixture:

```yaml
log_processing_rules:
  - type: mask_sequences
    name: mask_lab_auth_token
    pattern: '"auth_token"\s*:\s*"[^"]*"'
    replace_placeholder: '"auth_token":"[REDACTED]"'
```

With test input:

```json
{"event_name":"checkout_completed","auth_token":"DEMO_ONLY_TOKEN_ABC"}
```

the desired output content is:

```json
{"event_name":"checkout_completed","auth_token":"[REDACTED]"}
```

The rule replaces the matched field pair with a valid JSON string property matching the fixture structure.

### 7.1. Limitations of this regex

This example assumes the field value is a simple string without escaped quotes and with exact key casing. It is not a full JSON parser.

Watch out for edge cases such as:

- Key renames or differing capitalization.
- JSON nested inside an escaped string.
- The sensitive value repeated inside `message` or another attribute.
- Nested structures or formats differing from the fixture.
- Logs split across multiple lines before rule evaluation.

When source contracts are complex, structured scrubbing at the source or an appropriate collector is easier to verify reliably than an expanding regex list.

### 7.2. Preserve investigability after masking

Placeholders preserve visibility that the field existed without keeping its secret value. If operational categorization is still required, emit a safe classification field at the source—such as auth mechanism or error category—instead of exposing tokens.

Never copy sensitive values into a new tag to bypass a masking rule. Hashing or re-encoding also does not automatically eliminate linkability or render sensitive data safe.

## 8. Example combining `exclude` and `mask`

For this lesson's fixture, you can combine:

```yaml
logs:
  - type: file
    path: /var/log/learning-checkout-api/app.log
    service: learning-checkout-api
    source: nodejs
    tags:
      - env:lab
    log_processing_rules:
      - type: exclude_at_match
        name: drop_lab_successful_health_checks
        pattern: '"event_name"\s*:\s*"health_check_success"'
      - type: mask_sequences
        name: mask_lab_auth_token
        pattern: '"auth_token"\s*:\s*"[^"]*"'
        replace_placeholder: '"auth_token":"[REDACTED]"'
```

Intent:

1. Successful health checks are not shipped from this source.
2. Remaining records continue forward.
3. Recognized test token fields are masked before shipping.
4. Failed health checks remain available for investigation.

When scaling up, understand rule execution order and processing location within the actual Agent pipeline. Avoid building a filter that depends on text altered by an earlier step without verifying it.

Do not paste the earlier `include` example into this configuration just to showcase every rule type. Every rule should serve an actual requirement.

## 9. Regex, YAML, and configuration wrapping layers

### 9.1. Multiple escaping layers may exist

A pattern in `datadog.yaml` looks different from the same string inside a JSON label or Kubernetes annotation. JSON requires escaping backslashes per JSON rules; YAML has its own quoting rules.

In the YAML file examples, single quotes treat most regex characters as YAML literals. When placing configs in environment variables, Helm charts, or JSON strings, handle each layer's escaping accurately.

Do not add or strip backslashes blindly just because a pattern looks different across two files. Inspect the final string the Agent actually receives.

### 9.2. Use supported regex features

The Agent's rule engine supports a specific regex syntax depending on implementation. Do not assume lookarounds, backreferences, or extensions from web regex testers are supported.

Keep patterns simple and purposeful, and test them through the actual Agent processing path. A pattern valid in another language is not guaranteed valid here.

### 9.3. Record boundaries matter

If a stack trace is aggregated across multiple lines, rules may inspect content differently than individual raw lines at the source. Verify where multiline aggregation, parsing, and rules execute in your supported pipeline.

Line anchors and dot-matching modifiers must be tested on real records. Avoid inferring behavior solely from single-line fixtures and applying it blindly to all sources.

## 10. Source-level rules vs. broader-scope rules

This lesson places rules on a single source for clear scoping. Some deployments support configuring processing rules across broader scopes.

Before expanding scope, check:

| Question | Significance |
| --- | --- |
| Which sources does the rule apply to? | Avoids filtering unrelated sources |
| Do those sources share the same format? | A shared regex may match differently across formats |
| Are field names and severities consistent? | Prevents dropping errors due to schema drift |
| Do any metrics or monitors depend on them? | Pre-intake filtering changes downstream inputs |
| Who maintains it? | Ensures updates happen when apps change logs |
| How do you roll back? | Enables reverting to a verified configuration |

A fleet-wide rule can impact many services. Test in a lab or small canary with representative data following environment change processes before broad rollout.

## 11. Verify with a test data matrix

Do not test only one matching line. Test kept, dropped, masked, and non-matching cases:

| Test input | Expected outcome |
| --- | --- |
| `health_check_success` | Excluded by the specific rule |
| `health_check_failed` | Retained |
| Checkout with test token | Retained, value masked |
| Timeout with test token | Retained, value masked |
| Record without token field | Left untouched without unintended edits |
| Token-like string in another field | Verify whether covered by the rule; never assume safety |
| Schema with escaped JSON | Evaluated against contract; exposes regex limits |
| A new event type | Evaluate impact if using an include allowlist |

All fixtures should be synthetic. Never use real secrets to verify masking mechanics.

### Practice workflow

1. Save or identify the baseline source config and rollback steps.
2. Write the fixture to the lab source as valid application logs.
3. Apply rules using your deployment's supported Agent method.
4. Verify the loaded configuration and source status.
5. Emit fresh records after the rules take effect.
6. Confirm retained records arrive with proper redaction.
7. Verify excluded lines are absent within a comparable search scope.
8. Document each test outcome and uncovered edge cases.

On common Linux Agent deployments, you can run:

```bash
sudo datadog-agent configcheck
sudo datadog-agent status
```

Commands differ across OSes and containers. Config validation alone does not prove the regex behaves as intended; always inspect actual output.

## 12. Absence alone is not sufficient proof of filtering or masking

A log may fail to appear in Explorer due to wrong time ranges, services, permissions, data policies, or broken delivery. Never treat mere absence as proof that an exclude rule worked properly.

Cross-check with:

- The source contains the test records.
- Retained records from the same batch arrived.
- The right config/rules are active.
- Search windows and scopes match.
- Test retention/search policies do not hide results.

For masking, stronger evidence is seeing retained records arrive with the test value cleanly replaced. Check other fields as well to verify no unmasked copy leaked elsewhere.

When inspecting traffic leaving a boundary, use authorized observation tools with synthetic fixtures. Never enable raw logging of real full payloads just to verify a masking rule.

## 13. Impacts on metrics, investigations, and cost

### Log-based metrics

Records filtered before intake never feed downstream log-to-metric rules on that pipeline. If error rates derive from log counts, changing include/exclude rules can alter the numerator, denominator, or both.

### Incident investigation

Dropping all periodic logs reduces noise yet also removes heartbeat signals showing a source is alive. If heartbeat visibility is needed, design an explicit signal instead of relying accidentally on dropped log chatter.

Masking a field removes the ability to search by its exact value. Keep authorized correlation IDs and classification fields sufficient for troubleshooting.

### Volume and usage

Filtering before shipping reduces data from that hop onward. Masking retains the record and therefore does not reduce log counts. Billing depends on product rules and account configuration.

Evaluate changes by operational value, volume, and data quality—not strictly by dropped line count.

## 14. Change management and rollback

Manage rules as versioned configuration. Record purpose, target sources, verification fixtures, and owners.

Whenever an application or log format changes, re-run key test cases. A renamed key or an extra layer of JSON string escaping can silently break rules.

If a rule drops necessary data, halt rollout, assess scope, and roll back via standard procedures. For masking rules, rollback plans must preserve approved data policies—never accidentally re-enable shipping sensitive data just to clear a config error.

Dropped records may be unrecoverable once gone from the source. That is why fixture testing and small-scope validation before wide deployment are essential.

## 15. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using an Explorer query as an Agent regex | Rule fails to match as intended | Distinguish parsed attributes from raw source content |
| Overly broad regex like matching any `health` | Drops errors needed for debugging | Target events/conditions with explicit contracts |
| Treating multiple includes as OR | Data dropped unexpectedly | Express OR inside one pattern and test every branch |
| Masking one field while `message` retains the value | Sensitive data still shipped | Audit the full schema and trim at the source |
| Regex breaks JSON syntax | Output cannot be parsed | Validate output structure after replacement |
| Bad escaping when moving to labels/annotations | Agent receives a different pattern | Inspect the final resolved pattern after all wrapping layers |
| Treating absence as proof of filtering | Misses collection failures or search policy issues | Compare retained batch records and pipeline status |
| Expecting a new rule to scrub historical logs | Old data persists under its own lifecycle | Separate future-looking rules from historical data handling |
| Dropping logs while forgetting dependent metrics | Derived metrics change meaning | Audit downstream dependencies before changing rules |

## 16. Practice exercise and completion criteria

In an authorized lab source:

1. Define which records to keep, drop, or mask along with the rationale.
2. Prepare a synthetic fixture covering successes, failures, and non-matching cases.
3. Write source rules matching the supported Agent schema.
4. Explain quoting/escaping in the file where configuration is actually stored.
5. Apply to a small scope and verify effective configuration.
6. Confirm retained records arrive, masked fields are replaced cleanly, and JSON stays valid.
7. Test regex limitations against a schema variation.
8. Explain impacts on log-based metrics and investigation workflows.
9. Document owner, fixture, and configuration rollback steps.
10. State which upstream or historical data remains unaffected by the rule.

The lesson is complete when you prove the rules behave as intended on a specific source and articulate their limits. Purposeful filtering, verified masking, and minimizing data at the source keep Datadog collection stocked with operational evidence without transmitting unnecessary payloads.