# High error rate: monitoring elevated error rates to detect anomalies and investigate injection risks

> **Chapter:** Monitoring  
> **Lesson:** High error rate  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — covers injection flaws where untrusted data is interpreted as commands, queries, or executable syntax; spans SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection, and controls such as parameterization, output encoding, testing, access controls, and context-aware defense.

## Learning objectives

After this lesson, readers will be able to:

1. Explain that a **high error rate** is an observable signal potentially tied to misconfigurations, service failures, abnormal load, or injection probing, **not proof of an attack on its own**.
2. Distinguish **error count, error rate, error ratio, latency, request volume, rejection ratio, retry ratio**, and SLO/error-budget burn rate.
3. Classify HTTP 4xx/5xx, validation failures, authentication/authorization denials, DB syntax/permission errors, query builder failures, parser errors, and WAF blocks **by cause and source trustworthiness**.
4. Use structured logs, metrics, distributed traces, and database audits to link **request → validation → service → DB/interpreter → outcome** without logging raw payloads or secrets.
5. Write PromQL queries that avoid mismatched denominators, division by zero, high label cardinality, overly short lookback windows, biased sampling, and low-traffic noise.
6. Design **multi-window, minimum-volume, severity, and burn-rate** alerts suited for both availability faults and security signals.
7. Cross-reference rate spikes against deployments, traffic spikes, WAF rule rollouts, client behavior, bot scans, DB changes, dependency failures, and policy changes.
8. Understand the relationship between **safely blocked errors** (e.g., 400/403/422), **server errors** (5xx), and **successful injection that may produce zero errors**.
9. Establish alert triage, runbooks, deduplication, escalation, redaction, privacy, and safe responses without mistakenly locking out valid users.
10. Self-test using safe request fixtures, synthetic signals, and bounded chaos tests in sandboxes—verifying metric accuracy, error classification, and absence of unauthorized side effects.

## 1. What is a high error rate?

A **high error rate** indicates a system experiencing an unusually high frequency or proportion of errors relative to baselines, SLOs, or policy thresholds over a period of time.

Examples:

- Pre-deploy: roughly 0.2% of requests returned HTTP 5xx.
- Post-deploy: 7% of requests return HTTP 5xx on the same route group.
- On one endpoint: schema-rejection counts jump multiples above baseline.
- For one DB role: permission-denied events spike abruptly.
- On an import API: parser exceptions climb after receiving unexpected documents.

These scenarios **differ fundamentally**:

- Rising 5xx may indicate an **availability incident**.
- Rising 400/422 may reflect **client compatibility**, bot scanning, or attempts to send out-of-grammar data.
- Rising 403 may mean **authorization is working properly**, a bad policy rollout, or resource probing.
- Rising DB syntax errors may relate to SQL injection **or a buggy query in a release**.
- Returning 200 can still accompany successful exploitation if injection throws no exceptions.

Measure **the exact error class and scope** rather than drawing conclusions from a single error-rate number.

## 2. Role in Injection Prevention

High error rate is a **detective signal**, not a direct injection-prevention control.

```text
Untrusted input
      |
      v
Parser + validation + authorization
      |
      v
Parameterized queries / safe builders / output encoding
      |
      v
Database / template / shell / other interpreter
      |
      +---------------------------+
      |                           |
      v                           v
Expected rejects            Unexpected failures
400 / 401 / 403 / 422        500 / driver / parser error
      |                           |
      +---------------------------+
                  |
                  v
      Metrics + traces + structured events
                  |
                  v
         Baselines + alert policy
                  |
                  v
    Triage + root cause + safe remediation
```

An injection attempt may generate **zero errors** when data is properly parameterized. Conversely, persistent SQL parser errors can stem from buggy concatenated SQL or missing migration columns rather than an attack.

**Monitoring tells you something unusual is happening; tracing source → interpreter → behavior and authorization reveals the real risk.**

## 3. Define “error” clearly before measuring

An API has multiple perspectives:

| Concept | Question | Example |
|---|---|---|
| HTTP status error | Which response class? | 5xx, 4xx |
| Business rejection | Input violates business rule? | Expired promo code |
| Security rejection | Guard blocked operation? | Invalid token, tenant mismatch |
| Interpreter error | Parser/engine failed? | SQLSTATE syntax error, template compile error |
| Dependency failure | Downstream service failed? | DB unavailable, policy timeout |
| Timeout | Deadline exceeded? | Export worker timeout |
| Retry/fallback | Client/server retried? | Multiple attempts for one logical operation |
| Partial failure | Subset of batch failed? | 3/100 records rejected |

Bind taxonomies to **event sources**:

- HTTP middleware observes response classes.
- Application validation observes field/schema rejections.
- Auth middleware observes token verification outcomes.
- Policy engines observe Permit/Deny/Indeterminate.
- Database audits/logs observe statement/action/permission events per configured scope.
- Workers observe job attempts, retries, and DLQs.
- Browsers/clients observe network parse/render errors.
- Security detectors emit **signals**, not conclusive proof of exploits.

**Never collapse everything into `error=true` when different teams need to respond differently.**

## 4. Error count, rate, and ratio are distinct

Suppose a service processes 10,000 requests in 5 minutes, with 150 returning 5xx:

- **Error count**: 150.
- **Request count**: 10,000.
- **Error ratio**: 150 / 10,000 = 0.015 = **1.5%**.
- **Average errors per second**: 150 / 300 = **0.5 errors/s**.
- **Average requests per second**: 10,000 / 300 ≈ **33.33 requests/s**.

Formulas:

\[
\text{Error ratio}(W) =
\frac{\text{Errored requests in window }W}
{\text{Total in-scope requests in window }W}
\]

\[
\text{Error rate}(W) =
\frac{\text{Error count in window }W}{\text{Seconds in }W}
\]

Many dashboards say “error rate” when showing a **ratio**; always check units. `0.015` as a ratio is 1.5%, whereas `0.015 errors/s` carries an entirely different meaning.

## 5. Wrong denominators distort alerts

Suppose one route sees 100 requests and 10 errors in 5 minutes → 10%. The whole system handles 100,000 requests with those 10 errors → 0.01%.

Using **service-wide traffic** as the denominator for a sensitive route's errors “dilutes” the route's error ratio.

Ensure numerator and denominator match on:

- Service and environment.
- Logical route or endpoint class.
- Traffic class (external/internal/batch).
- Operation type for operation-level metrics.
- Time window and scrape population.
- Region/cluster where separation matters.
- Success/error semantics.
- Sampling/measurement source.

**A critical bug on a role-change endpoint must not be drowned out by millions of passing health checks.** Conversely, a low-traffic route can hit a 50% error ratio from just two requests.

## 6. Low traffic and tiny samples

An admin endpoint gets 2 requests in 10 minutes and 1 fails: 50% ratio. Worth inspecting, yet it does not mean “the system is collapsing”.

The **small denominator** problem:

```text
1 error / 2 requests       = 50%
100 errors / 200 requests  = 50%
```

Both share the same ratio while differing sharply in certainty and impact.

For sensible alerts:

1. Pair **ratio with minimum request volume** on availability alerts.
2. For privileged actions, alert on **single events** if the event class is always critical (e.g., an app role unexpectedly attempting DDL).
3. Use multiple windows to cut noise.
4. Note that `rate()` over counter scrapes gets noisy on sparse workloads.
5. Never judge percentages without checking absolute counts, unique actors, and success/failure correlation.
6. Set tailored thresholds for low-traffic routes rather than one value across all APIs.

**A high percentage is not enough to declare a high-impact incident; yet a sensitive single event must not be missed simply because it stayed below a volume floor.**

## 7. HTTP 5xx: availability and security implications

HTTP 5xx normally reflects the server/gateway failing to complete processing.

Common cases:

- 500: unexpected handler/serialization exception.
- 502: bad gateway/upstream response per proxy.
- 503: service unavailable or policy dependency outage.
- 504: upstream timeout.
- 507 or service-specific codes: storage/capacity exhaustion.

Possible injection correlations:

- Malformed input slipping into unsafe SQL construction triggers SQL syntax exceptions → 500.
- A validator regex suffering ReDoS spikes latency → 504.
- Template engines compiling user-controlled source throw → 500.
- OS command wrappers mishandling stderr emit → 500.
- DB permission errors become 500 if mapped improperly by the app.

Yet 5xx spikes also stem from **release bugs, DB outages, network partitions, full disks, or schema migrations**. Never assert injection without evidence from request shapes, code, and sink behavior.

## 8. HTTP 4xx: “errors” can mean controls are working

HTTP 4xx usually denotes requests failing contracts or authorization:

| Status | Common case | Interpretation |
|---|---|---|
| `400` | Malformed JSON, invalid syntax | Parser/validation rejection |
| `401` | Unauthenticated/invalid token | Authn rejection |
| `403` | Unauthorized | Authz rejection |
| `404` | Not found/hidden resource | May be existence-hiding policy |
| `405` | Unsupported method | Router/contract rejection |
| `413` | Payload exceeds size limit | Resource guard |
| `415` | Unsupported media type | Protocol guard |
| `422` | Semantic validation failure per framework | Input schema rejection |
| `429` | Rate limit | Overload/abuse guard |

A jump in `400/422` may indicate client bugs or probing; however, if the system **rejected inputs before the DB**, it signals *defenses functioning*, not a successful exploit.

A jump in `403` can reflect valid users hit by a faulty policy rollout or actors probing unauthorized resources.

**Never create a blanket “4xx = server error” alert.** Availability/SLO alerts and abuse signals require separate policies.

## 9. 401/403/404 and separating users from bots

Possible enumeration signals:

- One actor/session trying numerous unauthorized resource IDs.
- 404 climbing on routes carrying predictable IDs.
- 403 climbing across multiple tenant contexts.
- 401 climbing across repeated auth attempts.
- One IP/network generating high invalid-request traffic.

Still, **an IP is not a guaranteed identity** (NAT, proxies, mobile carriers), and 404 spikes can stem from broken links, crawlers, or client bugs.

Before acting:

1. Validate logs via trusted proxy/auth layers.
2. Prefer principal/session/service identities where available.
3. Avoid logging raw tokens or full PII-bearing paths.
4. Separate 401 from invalid credentials vs 503 from identity-provider outages.
5. Never auto-lock accounts solely because one IP generates errors.
6. Apply bounded rate limits/step-up auth per risk and policy.
7. Compare behavior across releases, client versions, and traffic sources.

**Never let monitoring become a weapon allowing attackers to mass-lock user accounts with spoofed error traffic.**

## 10. Validation rejection rate

At the input boundary, track:

- JSON syntax failures.
- JSON schema/type mismatches.
- Missing required fields.
- Unknown object properties/NoSQL operator keys.
- URL/path format rejections.
- Oversized bodies/depth limit hits.
- Header/control-character rejections.
- Unsafe filename/path patterns.
- Unsupported content types.

Normalized event example:

```json
{
  "eventType": "input.validation.rejected",
  "service": "orders-api",
  "routeId": "orders.search",
  "reasonCode": "UNEXPECTED_QUERY_FIELD",
  "severity": "info",
  "stage": "request_validation",
  "enforcement": "blocked"
}
```

Never log `req.body` or raw query filters directly as metric labels. Group by **finite error codes**.

When computing rejection ratios, the denominator is **requests actually reaching that validation gate**, not total service traffic if an upstream gateway already blocked many requests.

## 11. Authentication and authorization error rates

Track separately:

- `authn_invalid_token` / malformed token / invalid signature.
- `authn_expired_token`.
- `authn_identity_provider_unavailable`.
- `authz_denied`.
- `authz_indeterminate` from policy timeouts.
- `authz_mis_scoped_decision` (decision mismatches action/resource).
- `authz_guard_not_invoked` via canary/test coverage.

A spike in authz Deny while users update roles points to a **policy bug**; an Indeterminate spike with 503 is a **dependency incident**; an invalid-token spike across sources may be an **abuse signal**.

Investigations must distinguish:

```text
Deny (expected security enforcement)
     vs
Indeterminate (cannot decide; fail closed)
     vs
Unauthorized action actually executed (security failure)
```

**Never count Indeterminate as Deny, since they require different remediation**, even though both halt the protected action.

## 12. SQL parser/syntax error rate

SQL injection often involves raw input interpreted as SQL syntax. Observable signals include:

- SQL syntax errors from driver/DB.
- Permission denied.
- Unexpected query fingerprints.
- Query class/object mismatches.
- Stored procedure execution errors.
- Excessive DB queries/latency.
- Unexpected DDL/GRANT/REVOKE from service roles.

For example, PostgreSQL SQLSTATE classes:

- Class `42` covers **syntax error or access rule violation**.
- `42601` is syntax error.
- `42501` is insufficient privilege.
- Class `08` covers connection exceptions.
- Class `40` covers transaction rollback/retryable conflicts per code.
- `23505` is unique violation, typically a business conflict rather than injection.

Note that a **SQLSTATE class** does not mean “attack”. A `42601` after deployment may be a bad ORM migration. SQL syntax error counts alone **do not prove user values entered SQL structure**.

Other drivers/databases use distinct error codes; adapters should map to **bounded semantic `reasonCode`s** while retaining raw codes only under appropriate access controls.

## 13. NoSQL operator injection and query errors

A NoSQL application may encounter:

- Unsupported operator errors.
- Invalid query selectors/types.
- Unauthorized collection access.
- Unexpected query shapes or field usage.
- Query timeouts/heavy scan volumes.
- Validation failures on nested JSON operators.
- Complex aggregation pipeline errors.

These indicators can point to **NoSQL operator injection**, or simply application bugs.

Proper defenses:

1. Parse JSON with byte/depth limits.
2. Strict schemas for filter DSLs.
3. Server-constructed keys/operators.
4. Tenant scoping/authorization.
5. Query limits and least privilege.
6. On query errors, never fall back to raw request filters.
7. Metrics record query family + safe error code, never raw nested filters.

**High error rates cannot replace blocking untrusted operator keys.** A syntactically valid injected query can return HTTP 200 with zero error events.

## 14. OS command/argument injection and process errors

Signals:

- Spikes in nonzero subprocess exit codes.
- Invalid option/argument usage.
- Timeouts or resource-limit hits.
- Unexpected executable invocations.
- Filesystem permission denials.
- Command stderr containing parser errors.
- Abnormal process creation rates.

Never use **raw stderr** as a metric label or public log; it can contain untrusted inputs, paths, and credentials.

Safe design:

- Fixed executable and argv array.
- User values act strictly as grammar-validated operands, never shell code.
- Allowlisted flags/paths/options.
- Minimal-privilege OS user.
- Timeouts/bounded output.
- Fail closed if operand validation or process policies fail.
- Audit process/executable identity where required.

**Exit code 0 does not prove arguments stayed within authorized bounds; nor does exit code 2 prove command injection.**

## 15. LDAP/XPath/query-expression errors

In LDAP or XPath/XQuery, rising malformed filter/expression errors can indicate:

- Data concatenated into filter source.
- Broken escaping/binding.
- Schema/namespace shifts.
- Malformed client inputs.
- Directory/XML service timeouts.
- Query-builder compatibility regressions.

Monitor:

- Bounded filter-build errors.
- Directory protocol result categories.
- Invalid/unknown attributes.
- Permission denials.
- Backend latency and timeouts.
- Policy source, route, and operation ID.

Avoid broadly logging raw user-controlled LDAP filters/XPath sources if they carry PII or sensitive data. Stick to application-controlled query template IDs.

**Separating data from expressions** via query builders/variable binding remains the primary defense; high error rates merely guide code review.

## 16. Template/SSTI and HTML/XSS: distinct error signals

Template engine compile/render errors can rise if:

- Code deploys a broken template.
- Template source is built dynamically from user input.
- Data types violate template contracts.
- Sanitizer/escaping helpers fail.
- Template/cache dependencies fail.

However, **successful XSS may produce zero server errors**: the server returns 200 and the browser executes unintended content.

Combine:

- Template compile/render exception monitoring.
- Security reviews on data/source separation.
- CSP violation reports **where configured** with clear policies/retention.
- Client-side errors/DOM telemetry with privacy controls.
- Unit tests on HTML/attribute/JS output encoding.
- Browser integration tests/Trusted Types where supported.

**CSP violations do not automatically prove XSS**; extensions, browser quirks, and CSP rules generate noise. Never use CSP reports as an arbitrary pipeline collecting raw user HTML.

## 17. Prompt injection and tool-error signals

An agent may ingest documents/web content holding instructions against policy. Related symptoms:

- Rising tool policy Deny counts.
- Tool calls rejected for lacking permissions.
- Destination allowlist rejections.
- Schema-invalid tool arguments.
- Unexpected tool-chain depth/tokens.
- Prompt/tool budget exceedances.
- Retrieval-source policy mismatches.
- Model/tool retry loops.

Monitoring should separate:

- `tool_proposal_rejected`: tool action blocked.
- `tool_execution_error`: tool invoked, tool failed.
- `tool_execution_succeeded`: action completed (does not prove authorization).
- `policy_indeterminate`: unable to verify permission.
- `unsafe_source_instruction_detected`: heuristic signal prone to false positives.

**LLM output is not an authorization authority.** Tool guards must enforce Permit/Deny by verified user, action, resource, and destination. Tool error rates serve as supplementary indicators of policy/UX friction.

## 18. Never merge availability alerts and abuse alerts

Two dashboards may both say “errors” while answering different questions:

| Availability | Security/abuse |
|---|---|
| Is the 5xx SLO budget burning fast? | Are input rejects/denies anomalous? |
| Where are latency and timeouts rising? | How are sources/actions/query-shapes shifting? |
| How many valid users are impacted? | Is there out-of-policy query/resource access? |
| Which release/DB dependency failed? | Is there a parser differential or exploit path? |
| How do we restore service safely? | How do we contain and preserve evidence? |

An alert `5xx > 5%` belongs to availability on-call. An alert `APP DB role executed out-of-policy DDL` may require security on-call even when HTTP 5xx = 0.

**Error ratio is just one observation dimension**, requiring explicit scope and operational purpose.

## 19. Correlation: logs, metrics, traces, and audits

```mermaid
flowchart TD
  A[HTTP request] --> B[Gateway/Router]
  B --> C[Validation + Authn/Authz]
  C --> D[App handler]
  D --> E[DB/NoSQL/Template/CLI/Tool]
  B --> M[Metrics counters]
  C --> M
  D --> M
  E --> M
  B --> L[Structured logs]
  C --> L
  D --> L
  E --> U[DB/Tool audit]
  B --> T[Distributed trace]
  C --> T
  D --> T
  M --> X[Dashboard/alerts]
  L --> X
  T --> X
  U --> X
```

Each source has trade-offs:

- **Metrics:** fast aggregates, bounded labels; lack per-request details.
- **Structured logs:** context/state/error source; carry privacy and cost risks.
- **Traces:** span relationships/latency; sampling drops many requests.
- **Database audits:** observe DB roles/objects/statements per config; often blind to end-user actors.
- **Security events:** policy decisions and source trust; must be protected against forgery.

**A request ID helps correlate without proving identity** if callers can set it arbitrarily. Prefer server-generated IDs with explicit provenance.

## 20. A structured error event schema

Illustrative internal organization-defined schema:

```json
{
  "eventType": "request.error",
  "eventVersion": 1,
  "occurredAt": "2026-11-30T08:00:00Z",
  "service": "orders-api",
  "environment": "production",
  "routeId": "orders.search",
  "requestId": "srv-generated-opaque-id",
  "traceId": "server-generated-trace-id",
  "stage": "query_execution",
  "errorClass": "database_syntax",
  "reasonCode": "SQL_SYNTAX_ERROR",
  "httpStatus": 500,
  "enforcement": "blocked",
  "retryable": false,
  "source": "service-instrumentation"
}
```

This is a **normalized schema example**, not a default OpenTelemetry or DB schema.

Clarifications:

- Record `enforcement: "blocked"` only when verified **no protected side effect occurred**. If a network timeout happens after commit, status may be `unknown`.
- `stage` marks where detection occurred, not automatically the root cause.
- `reasonCode` comes from a **bounded allowlist**, never raw exception text.
- `requestId`/`traceId` must not become high-cardinality metric labels.
- `routeId` is a template/ID like `orders.detail`, never raw paths holding user IDs.
- If logs contain user/tenant identifiers, enforce dedicated privacy/redaction policies.
- Time fields face clock skew; ordering also benefits from source sequence/transaction metadata.

## 21. Never log raw payloads as default telemetry

A SQL error could contain:

- Raw SQL literals/bind values.
- Emails, phone numbers, tokens, passwords.
- File paths/hostnames.
- User inputs submitted via HTML forms.
- Query filters/nested JSON objects.
- SQLSTATE/driver stack traces.
- Template sources.
- LLM retrieved content.

Turning on full logging “to find injection” turns log stores into **new data-leakage hazards**.

Recommendations:

1. Structured allowlisted fields.
2. Stable error codes and query/template identifiers.
3. Length caps and log-safe escaping against CRLF/log forging.
4. Redact secrets **prior to the log pipeline**.
5. Keep raw evidence strictly under approved investigation workflows, restricted access, and bounded retention.
6. Separate security audits from operational debug logs.
7. Never feed free-text input into metric labels.
8. Enforce per-event/per-route log budgets.
9. Apply access controls, encryption, and retention to all logs/traces.
10. Test that fake secret strings never appear in exported logs.

**Monitoring must protect data as rigorously as the systems it monitors.**

## 22. Metric labels and cardinality explosion

A Prometheus counter can safely use labels:

```text
service, route, method, status_class, error_class
```

but must avoid:

```text
raw_url, query_text, user_id, email, token,
filename, error_message, request_id, SQL_statement
```

Each distinct value spawns a new time series. With free-form input, series grow unboundedly, causing:

- RAM/storage exhaustion in the monitoring stack.
- Spiking query/alert latency.
- Dropped events from ingestion caps.
- PII/secrets spilling into labels/indices.
- Attackers weaponizing metric cardinality for DoS.

Use only:

```text
http_requests_total{
  service="orders-api",
  route="orders.search",
  method="POST",
  status_class="4xx"
}
```

**`route` must be a template/route ID**, never raw `/orders/ORDER-123`. Map DB error codes to a finite set; never place raw exception messages into label values.

## 23. Counter, histogram, and gauge: choosing the right type

| Metric | Typical type | Example |
|---|---|---|
| Total HTTP requests | Counter | `http_requests_total` |
| Total failed requests | Counter or derived from status | `http_requests_total{status_class="5xx"}` |
| Validation rejects | Counter | `security_validation_rejections_total` |
| DB syntax errors | Counter | `db_errors_total{category="syntax"}` |
| Policy indeterminate | Counter | `authz_decisions_total{decision="indeterminate"}` |
| Request duration | Histogram | `http_request_duration_seconds_bucket` |
| Worker queue depth | Gauge | `queue_depth` |
| Outstanding requests | Gauge | `inflight_requests` |
| Last event ingest timestamp | Gauge | `audit_last_ingest_timestamp_seconds` |
| Log/drop count | Counter | `telemetry_dropped_events_total` |

**Counters** increase monotonically between resets; use `rate`/`increase` rather than naive subtraction across process restarts.

**Histograms** capture latency/size distributions (given well-chosen buckets). **Gauges** track current levels that go up and down.

When metric scrapes drop or gap, **an empty metric does not equal 0 errors**. Monitor pipeline health and target `up` status.

## 24. Baselines: what makes an error rate “high”?

An alert based solely on:

```text
Error count > 100
```

breaks when traffic jumps from 10,000 to 10 million requests.

Conversely:

```text
Error ratio > 1%
```

is noisy at low traffic or normal on endpoints handling frequent invalid user inputs.

Build baselines by:

- Error class and route/action.
- Business cycles, time of day/week, rollouts.
- Client versions.
- Region/cluster where applicable.
- Traffic volume and sample size.
- Expected validation/authorization reject rates.
- Availability SLOs/error budgets.
- Known bots/crawlers and test traffic.
- Security-critical event taxonomy.

Never learn baselines blindly over unlabeled incident history; a prolonged attack would become “normal” if thresholds auto-adapt to raw history.

**Absolute rules + baseline shifts + corroborating signals** outperform any single universal threshold.

## 25. Prometheus: HTTP 5xx error ratio

Suppose a service exports counter:

```text
http_requests_total{
  service="orders-api",
  route="orders.search",
  method="POST",
  status_class="5xx"
}
```

Service-wide **5xx error ratio** over 5 minutes:

```promql
sum(rate(http_requests_total{
  service="orders-api",
  status_class="5xx"
}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{
    service="orders-api"
  }[5m])),
  1e-9
)
```

Key details:

- `rate(counter[5m])` estimates per-second rates and handles counter resets.
- Numerator and denominator query **the exact same metric/source/service**.
- `clamp_min` avoids arithmetic division by zero; it **does not turn no-traffic/no-data into “0% rate” or “all healthy”**.
- Never use this ratio for validation attacks when alerts need to separate 4xx.
- Counters can lose series/scrapes; monitor `up` and metric liveness.
- If the metric carries route, method, and status_class labels, `sum` aggregates them intentionally as a service-wide summary.

**PromQL here is illustrative**; adapt metric names and labels to your actual app and pipeline.

## 26. Prometheus: error ratio by route

To avoid hiding failures on a single endpoint:

```promql
sum by (route) (
  rate(http_requests_total{
    service="orders-api",
    status_class="5xx"
  }[5m])
)
/
clamp_min(
  sum by (route) (
    rate(http_requests_total{
      service="orders-api"
    }[5m])
  ),
  1e-9
)
```

This query returns ratios per `route` **only for routes that already have a matching `5xx` series**. Routes that never emitted a `5xx` series may not show “0” in dashboards—that is Prometheus series-matching behavior, not necessarily missing telemetry.

For alert design:

- Use low-cardinality route templates/IDs.
- Handle low-traffic routes separately.
- Enforce a minimum request count.
- Separate external API routes from health endpoints.
- If also grouping by `method`, both numerator and denominator must use `sum by (route, method)`.
- Never group by raw paths or user IDs.
- Measure exact HTTP classes consistently rather than mixing incompatible counter sources.

## 27. Minimum volume gate

A ratio-only alert triggers when 1 out of 2 requests fails. Combine with volume:

```promql
(
  sum(rate(http_requests_total{
    service="orders-api",
    status_class="5xx"
  }[5m]))
  /
  clamp_min(
    sum(rate(http_requests_total{
      service="orders-api"
    }[5m])),
    1e-9
  )
) > 0.02
and on()
(
  sum(increase(http_requests_total{
    service="orders-api"
  }[5m])) > 100
)
```

Example notes:

- `0.02` represents 2% over 5 minutes.
- The gate requires more than 100 requests in that window.
- `and on()` joins **scalar-like aggregate instant vectors** here.
- Thresholds are not universal defaults; choose them per SLO and error budget.
- High-impact low-traffic routes need dedicated event-type alerts.
- `increase` over scraped counters yields **floating-point estimates** via extrapolation, not always exact integers.
- If target metrics vanish, this returns empty; add liveness alerts.

**Never gate every security alert behind minimum volume**, as one severe unauthorized event matters even at low traffic.

## 28. Short and long window alerting

A 30-second spike might be a deployment or scanner burst. A 1-hour climb suggests a persistent regression.

To reduce noisy alerts, combine:

- **Short window:** catch rapid shifts.
- **Longer window:** confirm sustained degradation.
- **Minimum volume:** curb small-sample noise.
- **Severity:** warning for localized bumps, critical for widespread user-impacting faults.
- **Multi-source corroboration:** 5xx + DB errors, or validation rejects + WAF blocks.

Conceptual logic example:

```text
5-minute 5xx ratio > 3%
AND
30-minute 5xx ratio > 1%
AND
5-minute request count > 100
    -> page service on-call
```

**This is not the only valid formula.** With SLO burn-rate alerting, thresholds and windows derive from error budgets rather than copied magic numbers.

Incidents on low-traffic, high-privilege routes still require independent **high-sensitivity event alerts**.

## 29. Error budgets and burn rate

Suppose an API has a **99.9%** availability SLO over a period, meaning an error budget ratio of:

\[
1 - 0.999 = 0.001 = 0.1\%
\]

If the current error ratio is **1%** over a window, the proportional burn rate is approximately:

\[
\text{Burn rate} =
\frac{0.01}{0.001} = 10
\]

This means errors in the window are burning budget **10x faster than the sustainable average for the SLO period**, not that “10x the entire budget expired in one hour” without considering period length, traffic, and SLO definition.

Requirements:

- Define the **SLI**: user-perceived request success, not blindly counting every HTTP 5xx if abuse protections intentionally fail requests.
- Define the SLO period and error budget.
- Distinguish request-based vs time-based SLIs.
- Use multi-window, multi-burn alerts for balanced sensitivity and stability.
- Account for traffic mix, high-value operations, and low-traffic periods.
- Avoid counting expected 4xx validation rejections as SLO failures unless your SLI explicitly defines them so.

**Burn rate measures service quality budget consumption**, not injection attempts or security posture directly.

## 30. PromQL: illustrative burn rate using HTTP 5xx as SLI

Assuming a 99.9% SLO where `5xx` are the **only bad events** (a simplification to document explicitly):

```promql
(
  sum(rate(http_requests_total{
    service="orders-api",
    status_class="5xx"
  }[1h]))
  /
  clamp_min(
    sum(rate(http_requests_total{
      service="orders-api"
    }[1h])), 1e-9
  )
) / 0.001
```

A result of 14 means the observed bad-event ratio is 14x the budget fraction.

Do not apply this mechanically if:

- The API returns 200 for user-impacting business errors.
- HTTP 429 from overload counts as bad under your SLO policy.
- WAF blocks/400s are expected rejections.
- User-perceived errors happen upstream/outside server metrics.
- Synthetic, bot/internal, or health traffic skews baselines.
- Traffic and bad-event counters use differing sampling sources.

**SLIs must reflect the user experience promised by the SLO**, not just whichever metric is easiest to query.

## 31. Detection rules that do not rely solely on 5xx

A safer signal set for SQL injection suspicion requires:

1. `input.validation.rejected` rising on the same route/action.
2. `db_errors_total{category="syntax"}` rising under the same service role.
3. New query fingerprints outside a migration window.
4. Authz denied or RLS/tenant mismatch signals.
5. Unusual result-volume or export-job activity.
6. Change-window/release/config correlation.
7. Absence of matching approved features/test campaigns.

Examples:

```text
Validation rejects spike + DB syntax errors
  -> Review input-to-query construction immediately

New DB object access by API role
  -> Escalate as security anomaly even with 0 HTTP errors

Only 4xx spike with no DB queries/side effects
  -> Could indicate functioning defense; triage source/cause
```

**A rule saying “`UNION SELECT` in logs = injection” brings heavy false positives and privacy risks.** Favor semantic categories and baselines of authorized queries/actions.

## 32. Detecting ratio shifts against baselines

Illustrative heuristic:

```text
current validation reject ratio = 12%
baseline reject ratio = 1.5%
traffic volume sufficient
baseline built from comparable route/client/time
recent release absent
     |
     v
Investigation signal
```

An 8x ratio jump deserves inspection, yet could come from:

- A new client version sending wrong schemas.
- A bot/crawler scanning the API.
- A new WAF rule blocking previously permitted traffic.
- Gateway URL-decoding changes.
- Test automation accidentally hitting production.
- Uncoordinated API contract changes.
- Real users hitting a form validation bug.
- Injection probing.

Inspect **raw counts, affected users/clients, error reason mix, deployments, and sink access**. Time-of-day/seasonal baselines must account for cyclical shifts.

## 33. Baseline shifts from deploys and client rollouts

Before declaring a security incident, check:

- Commit/image/release SHA.
- Feature flag/policy bundle versions.
- API schema versions.
- Client SDK/app versions.
- Proxy/WAF rule versions.
- DB migration/ORM versions.
- Certificate/credential rotations.
- New endpoints/route matchers.
- New default status mappings.
- Metric naming/label instrumentation changes.

Example:

```text
15:00 rollout new form validation
15:05 422 ratio jumps from 1% to 15%
15:08 5xx remains stable
15:10 mobile client v1 sends deprecated field
```

This points to a **compatibility regression**. Still, never hastily disable security checks just to drop 422s; fix contract compatibility/versioning safely.

**Errors coinciding with a deploy are a clue, not final proof of root cause.**

## 34. Error amplification via retries and backoff

Clients often retry on failure:

```text
1 logical request
    |
    v
attempt #1 -> 503
    |
    v
attempt #2 -> 503
    |
    v
attempt #3 -> success
```

Counting every HTTP attempt shows a 2/3 attempt error ratio even though the user operation succeeded. Both measurements matter for different reasons.

Track:

- Attempt-level error metrics.
- Logical operation outcome metrics (where reliable correlation exists).
- Retry counts and reasons.
- Max retries/backoff/jitter.
- Request deadlines and cancellation.
- Idempotency keys for side-effecting actions.
- Separating client retry storms from fresh requests.

**Do not treat every 503 burst as injection probing** when retry storms amplify one underlying failure.

## 35. Batches, GraphQL, and HTTP 200 carrying business errors

A GraphQL response can return HTTP 200 with:

```json
{
  "data": null,
  "errors": [
    {"message": "Operation not allowed"}
  ]
}
```

Batch endpoints can return 207 or 200 while individual items fail.

Counting only 5xx **misses these completely** even as users suffer failures.

Recommendations:

- Measure per-operation/per-field failures with bounded labels.
- Never put raw GraphQL queries in labels.
- Client-supplied GraphQL operation names are untrusted; normalize to **server-known operation IDs** or capped allowlists.
- Separate validation denies/authorization rejects from server failures.
- For batches, track total items, succeeded/failed counts, and partial side effects.
- Define SLIs around logical operation contracts.

**Monitoring must sit at the layer matching user-observed outcomes**, not HTTP transport alone.

## 36. OpenTelemetry: spans, attributes, and sampling

Distributed tracing helps answer:

- Which requests drove the error spike?
- Did errors occur at validation, authorization, DB, or template layers?
- Where is dependency latency concentrated?
- Did retries or circuit breakers trigger?
- Did a request hit the DB after failing validation?
- Which deployment/region did the trace run on?

Principles:

1. Attach low-cardinality service/route/operation attributes.
2. Use standardized error-type/class fields where available.
3. Exclude raw request bodies, secret-bearing headers, SQL bind values, and user text.
4. Trace context (`traceparent`) may cross client boundaries; **never treat trace IDs as identity authority**.
5. Sampling can omit important traces; metric counters must reflect full traffic or document sampling models explicitly.
6. Exemplars link selected metric observations to traces, which still require privacy safeguards.
7. Separate `SpanStatus`/error conventions from HTTP status; HTTP 4xx is not automatically a server span ERROR across all semantic conventions.

**Traces explain individual requests; metrics measure aggregate rates.** Never treat sampled trace counts as the system-wide denominator.

## 37. Trace sampling and security signals

A tracing setup keeping 1% of traffic cannot deliver exact raw error counts without adjustment.

Example:

```text
1000 requests
  20 validation rejects
  10 server failures

1% random trace sample:
  might capture 0 or 1 failure by chance
```

Therefore:

- Instrument **counters** at the source before sampling whenever accuracy is needed.
- Apply head/tail sampling tailored to high-value error traces within privacy/cost caps.
- When traces are sampled, document estimation methods clearly.
- Store query/error identifiers in logs/events instead of raw inputs.
- Tail sampling carries latency and ingest overhead; do not enable it unboundedly.
- Sensitive operations require dedicated compliance audits, not sampled traces.

## 38. Node.js/Express: HTTP request counter with bounded labels

Example using `prom-client` (verify package/API details against your runtime version):

```javascript
const express = require("express");
const client = require("prom-client");

const app = express();

const requests = new client.Counter({
  name: "http_requests_total",
  help: "HTTP requests by bounded route and status class",
  labelNames: ["service", "route", "method", "status_class"]
});

app.use((req, res, next) => {
  res.on("finish", () => {
    // req.route may be undefined on unmatched routes.
    // Use route template only, never req.originalUrl.
    const routeTemplate = req.route?.path || "unmatched";
    const method = new Set(["GET", "POST", "PUT", "PATCH", "DELETE"])
      .has(req.method) ? req.method : "OTHER";

    requests.inc({
      service: "orders-api",
      route: routeTemplate,
      method,
      status_class: Math.floor(res.statusCode / 100) + "xx"
    });
  });

  next();
});
```

This is **illustrative**; if routers mount sub-paths or dynamic route templates, verify `routeTemplate` is normalized with bounded cardinality (no arbitrary custom-router strings). Mapping unmatched paths to constant `"unmatched"` bounds cardinality.

Caveats:

- `finish` fires when responses complete; early client disconnects can be tracked separately via `close`/request-abort metrics.
- Exceptions thrown before status is set may misreport if central error handlers fail to respond properly.
- Order instrumentation middleware carefully so desired routes are covered without double counting.
- Protect default `http_requests_total` scrape endpoints per policy; never expose sensitive metrics publicly.
- For security rejections, instrument **at the guard** rather than inferring solely from 4xx status.

## 39. FastAPI: middleware and error-boundary metrics

Sketch using Python `prometheus_client`:

```python
from fastapi import FastAPI, Request
from prometheus_client import Counter

app = FastAPI()

http_requests = Counter(
    "http_requests_total",
    "Requests grouped by bounded operation and status class",
    ["service", "route", "method", "status_class"]
)

@app.middleware("http")
async def count_http_requests(request: Request, call_next):
    status_code = 500

    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        route = request.scope.get("route")
        route_name = getattr(route, "name", None) or "unmatched"

        allowed_methods = {"GET", "POST", "PUT", "PATCH", "DELETE"}
        method = request.method if request.method in allowed_methods else "OTHER"

        # route_name must be a server-owned route ID/name,
        # never turning user-provided paths into labels.
        http_requests.labels(
            "orders-api",
            route_name,
            method,
            f"{status_code // 100}xx"
        ).inc()
```

Caveats:

- Some middleware patterns may not populate `scope["route"]` as expected across every framework/version; test the `unmatched` fallback.
- When `call_next` raises an exception, defaulting `status_code` to 500 counts an **operational error attempt**, though outer middleware may alter the final HTTP response; test the full stack.
- Disconnect/streaming failures need dedicated metrics; returning a response object does not mean all body bytes transmitted.
- If also enabling built-in Prometheus ASGI middleware, avoid double counting.
- Secure the metrics endpoint and configure worker/multiprocess registries properly so counters aren't lost or skewed.

**This illustrates bounded-label instrumentation**, not complete setup for every ASGI deployment.

## 40. Micrometer/Spring Boot: counters and route templates

In Spring Boot, Micrometer + Observation/Actuator usually supplies HTTP server request metrics depending on configuration and version.

Review:

- Which route/method/status/outcome attributes are active?
- Are dynamic URI labels collapsed into route templates?
- Are raw `/orders/{actualId}` or query strings ever recorded as labels?
- Are validation failures and `AccessDeniedException`s mapped to accurate statuses?
- Do GraphQL/batch logical outcomes have separate metrics?
- Do SQL driver exceptions carry bounded `errorCode` tags?
- Do custom metrics double-count framework metrics?
- Are Actuator/Prometheus endpoints access-controlled?
- Are PII/trace attributes filtered out?

A custom counter with restricted labels:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class ValidationMetrics {
    private final MeterRegistry registry;

    public ValidationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void rejected(String routeId, String reasonCode) {
        // Callers must guarantee both come from server-owned allowlists.
        Counter.builder("security.validation.rejections")
            .tag("route", routeId)
            .tag("reason", reasonCode)
            .register(registry)
            .increment();
    }
}
```

Never call this with raw `request.getRequestURI()` or `exception.getMessage()`.

## 41. Go net/http: status-observing wrapper

In Go, an HTTP handler wrapper can capture status:

```go
package main

import "net/http"

type statusWriter struct {
    http.ResponseWriter
    status int
}

func (w *statusWriter) WriteHeader(code int) {
    if w.status == 0 {
        w.status = code
    }
    w.ResponseWriter.WriteHeader(code)
}

func (w *statusWriter) Write(p []byte) (int, error) {
    if w.status == 0 {
        w.status = http.StatusOK
    }
    return w.ResponseWriter.Write(p)
}

func instrument(next http.Handler) http.Handler {
    return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
        wrapper := &statusWriter{ResponseWriter: w}
        next.ServeHTTP(wrapper, r)

        status := wrapper.status
        if status == 0 {
            status = http.StatusOK
        }

        // Increment a counter with SERVER-OWNED route ID and
        // status class; never use r.URL.String() as a label.
        _ = status
    })
}
```

This is a **simple illustration, not drop-in production middleware**:

- Wrapping `ResponseWriter` hides optional interfaces like `http.Flusher`, `http.Hijacker`, `http.Pusher`, or `io.ReaderFrom` unless preserved.
- Panics, closed connections, and streaming require special handling.
- Route IDs should come from router metadata or code constants, never raw paths.
- Before writing headers, Go implies 200 on first `Write`, yet header/body timing needs distinction.
- Prefer well-tested instrumentation libraries to avoid breaking HTTP transport semantics.

## 42. Metrics at the security guard instead of HTTP status alone

An endpoint may return `404` for out-of-tenant resources to hinder enumeration. You cannot tell from HTTP 404 alone that it was an authorization deny.

Instrument at the policy layer:

```javascript
function recordPolicyOutcome({ routeId, actionId, result }) {
  // routeId/actionId come from server-owned allowlists.
  // result is a normalized trusted policy outcome.
  const decision = ["permit", "deny", "indeterminate"]
    .includes(result.decision)
      ? result.decision
      : "indeterminate";

  authzDecisionsTotal.inc({
    route: routeId,
    action: actionId,
    decision
  });
}
```

This is a **sketch**: `authzDecisionsTotal` is an app-defined counter whose label names must match.

Cross-check sources:

- HTTP 404/403 route request counts.
- App policy decision counts.
- DB query invocation counts.
- Business resource counts.
- Audit events with provenance.
- Per-resource authorization test coverage.

**A guard Deny with zero DB side effects is a protective success**, even though “4xx error” charts climb.

## 43. Query fingerprints instead of raw SQL text

Query fingerprints help detect **out-of-baseline query structures**.

Examples:

```text
orders.list_by_tenant
orders.detail
orders.update_status
```

Record:

- Server-owned query family ID.
- DB role/service.
- Operation type.
- Bounded error class.
- Latency/timeout.
- Relation/collection category per audit scope.

Never use SQL text containing user values as metric labels. When storing hashed fingerprints, assess cardinality and privacy; hashing every distinct query still yields high cardinality and impedes review.

Some DBs auto-group queries by shape using differing algorithms; a new shape may simply be a valid release. **Fingerprints prove neither query safety nor successful injection**—pair them with privileges and dataflow analysis.

## 44. WAF/edge anomalies: blocked does not mean compromised

A WAF might emit:

```text
action=block
rule_id=known-bounded-rule
route_class=api
source_category=unknown
```

Rising WAF blocks can come from:

- Automated scans.
- Valid user inputs containing SQL/HTML-looking prose.
- Newly enabled overly strict rules.
- CDN/proxy encoding mismatches.
- Crawlers/search bots.
- Malformed client SDKs.
- Genuine injection probing.

Distinguish:

- Edge-blocked requests **never reached the backend**.
- Validation 4xx requests **entered the app**.
- DB error events **usually imply a query was sent**, though possibly an app bug.
- Out-of-policy successful DB operations can be far worse than thousands of WAF blocks.

**Never add edge WAF blocks into backend request denominators** unless SLI/traffic semantics explicitly account for them; mixing sources causes double-counting and skewed ratios.

## 45. Per-principal 401/403 detection: protecting privacy and preventing backfire

An actor accumulating denials is not automatically an attacker. Possible factors:

- User in another tenant hitting a UI navigation bug.
- API client holding a cached expired token.
- Service account undergoing credential rotation.
- Bots probing unknown resource IDs.
- Corporate NAT shared across thousands of users.
- Invalid requests sent by synthetic monitors.

If setting per-principal thresholds:

- Use **trusted identities** post-authn.
- For unauthenticated callers, use bounded network grouping/rate-limit features under privacy policies.
- Never put raw user IDs, emails, or IPs into Prometheus labels.
- Query access-controlled security event stores with appropriate aggregation/tokens.
- Favor progressive mitigation: challenges, throttling, step-up auth, and triage.
- Never mass-lock accounts because attackers can deliberately trigger 401/403 bursts.
- Support time-bounded allowlists/exceptions for testing/maintenance without disabling authorization.

## 46. Alert routing and severity by consequence

Routing suggestions:

| Signal | Primary owner | Suggested priority |
|---|---|---|
| Widespread 5xx burn-rate breaching SLO | Service on-call/SRE | High |
| DB syntax errors spiking post-deploy | App+DB owners | Medium–High |
| Validation rejects spiking on new route | API owner + security review | Medium |
| WAF blocks spiking with zero backend impact | Edge/security operations | Context-dependent |
| App role executing out-of-policy DDL | Security/DB on-call | High |
| Cross-tenant authz deny spike | Product/security | Medium–High |
| Audit pipeline loses coverage | Security operations | High if forensics mandatory |
| Prompt/tool policy rejects climbing | AI/tool/security owners | Medium, action-dependent |
| Public docs bot 404 spike | Ops, track trends | Low |
| Error telemetry leaking tokens/PII | Security/privacy incident process | High per scope |

Prioritize not merely by `error_rate` magnitude, but by **asset, privilege, scope, confidence, consequence, and urgency**.

## 47. Alert anti-noise: dedup, grouping, and inhibition

A DB outage cascades into many alerts:

```text
DB connection errors
  -> API 5xx
  -> GraphQL failures
  -> queue retries
  -> export job errors
```

Paging four teams into the same incident without context slows recovery.

Design:

- Group by environment/service/failure domain and time.
- Raise one top-level availability incident.
- Inhibit downstream symptom pages once the parent incident is confirmed (per policy).
- **Never inhibit security-critical alerts** like privilege escalations or audit tampering merely because a DB outage is active.
- Curb notification storms while retaining underlying event evidence.
- Include runbook links, current ratios/counts, target SLOs, and impacted routes/regions.
- Never attach raw customer payloads or SQL statements to broad notifications.
- Define escalation when on-call fails to acknowledge.

## 48. Illustrative Prometheus alerting rule

Example Prometheus Alerting Rules YAML:

```yaml
groups:
  - name: orders-api-availability
    rules:
      - alert: OrdersApiHigh5xxRatio
        expr: |
          (
            sum(rate(http_requests_total{
              service="orders-api",
              status_class="5xx"
            }[5m]))
            /
            clamp_min(
              sum(rate(http_requests_total{
                service="orders-api"
              }[5m])),
              1e-9
            )
          ) > 0.03
          and on()
          (
            sum(increase(http_requests_total{
              service="orders-api"
            }[5m])) > 100
          )
        for: 5m
        labels:
          severity: warning
          team: orders
        annotations:
          summary: "Orders API has high 5xx ratio"
          description: "Review SLO, recent deploy and dependencies"
```

Explanation:

- `expr` requires ratio > 3% AND at least 100 requests in a **rolling 5-minute window**.
- `for: 5m` requires the condition to stay true across 5 minutes of evaluations, not necessarily 5 exact continuous minutes of failures under every scrape interval.
- Thresholds/scopes are **illustrative**, not standardized across systems.
- This rule catches neither 4xx abuse nor successful out-of-policy DB reads.
- If the service metrics vanish, the rule goes silent; pair with separate `absent`/`up`/ingestion-health alerts.
- When testing rules, verify series label matching, Prometheus evaluation intervals, counters, and restarts.

**Never copy rules straight to production without verifying metric labels, route filters, and SLO policies.**

## 49. When telemetry vanishes: no data is not no errors

One of the most dangerous monitoring failures:

```text
Metric stopped arriving
        |
        v
Dashboard shows "No data"
        |
        v
Operator interprets as 0% errors
```

If an agent dies, an exporter misconfigures, or a new route lacks instrumentation, an error-ratio expression produces **no series**—that is not zero.

Add dedicated health alerts:

- Exporter/scrape target `up == 0` on expected targets.
- `absent(...)` on metrics guaranteed to exist per policy.
- `last_over_time` / time since last sample where metric type fits.
- Ingest lag/dropped-series on remote-write and collectors.
- Metric registry cardinality limits/dropped samples.
- Releases suddenly losing route/label metrics.
- Canary synthetic requests verifying end-to-end event creation.
- DB audit sources losing logs or read permissions.

Note that `absent` evaluates against a **specific series/filter**; if a route genuinely receives zero traffic, missing request counters do not prove exporter failure. Use independent heartbeat/health signals.

**Monitor the monitoring pipeline itself, or systems look “healthy” simply because they stopped seeing sickness.**

## 50. Error rates across multiple regions/replicas

Suppose a service runs across replicas/regions:

```text
Region A: 1,000 req, 0 error
Region B:    50 req, 25 errors
```

System-wide: 25 / 1,050 ≈ 2.38% errors. Region B alone: 50%.

Aggregating across all instances upfront hides local outages; paging on every low-traffic pod creates noise.

Design:

1. Maintain a service-wide summary.
2. Add region/cluster segmentation for incident localization.
3. Track deployment versions to isolate canary failures.
4. Apply minimum volume and multi-window gates on local alerts.
5. Suppress duplicate per-pod pages sharing one root cause.
6. Compute weighted totals when aggregating, **never an unweighted arithmetic average of replica ratios**.
7. Avoid unbounded request/user labels.

**Total ratio equals total errors divided by total requests**, never the average of group ratios with unequal traffic.

## 51. Client-side errors and faults without HTTP 5xx

An API can return 200 while users still suffer failures if:

- The browser parses JSON that violates client contracts.
- DOM rendering fails.
- CSP blocks a valid script post-rollout.
- A JavaScript exception halts the workflow.
- Requests fail offline/network-side before reaching servers.
- Missing schema fields break UI logic.
- API returns 200 with `{"ok":false}` representing failure.
- CORS/network failures block browser response reads.

Security angles:

- Browser CSP reports may tie to XSS mitigations.
- Unexpected DOM markup from untrusted content can expose an XSS sink despite HTTP 200.
- Client error spikes can follow HTML encoding changes or template rollouts.
- Never capture full user inputs, DOM snapshots, or session tokens for debugging.

Define **user-perceived SLIs** where appropriate and link via safe request/trace IDs. Do not treat every browser exception as injection; extensions, browser quirks, and network glitches generate noise.

## 52. Database permission errors do not always become HTTP 403

A database `permission denied` is often mapped by apps to 500/503. An API `403` typically triggers **before querying the database**. Both events carry distinct origins.

Example:

```text
API authz Deny
   -> 403
   -> DB not called

DB role insufficient privilege
   -> SQLSTATE 42501
   -> application maps 500/503
```

To verify fail-closed behavior:

1. Inspect API defense: authn/authz decisions.
2. Inspect DB role/object actions.
3. Confirm whether reads/side effects occurred.
4. Inspect error-mapping code.
5. Never count DB-denied queries as “user denied” if the source lacks end-user context.
6. Never let error handlers retry using an admin DB role to lower error counts.

**Monitoring must never incentivize restoring 200 rates by dropping permission checks.**

## 53. High error rates from policy rollouts: security vs availability

A faulty role/tenant policy update can spike `403`s sharply. Handling:

- Compare authz outcomes across policy versions and affected routes.
- Check deploy/feature-flag history.
- Test authorized principals/resources using synthetic fixtures.
- Never jump from Deny to global Permit-all.
- Roll back to a **last-known-good trusted policy** via controlled, versioned procedures.
- Verify whether any revoked permissions remain intentionally revoked.
- Protect audit trails of policy changes.
- Communicate user impact clearly without disclosing other users' resources.

**Fixing a 403 regression by opening permissions turns an availability issue into a security incident.** Maintain scoped, time-bounded rollback/exception runbooks.

## 54. False positives and false negatives in injection detection

A signal classifier may mark activity “suspicious” due to:

- Repeated errors on a route.
- Spiking SQL parser exceptions.
- WAF rule matches.
- Unusual input rejection reasons.
- New query fingerprints.
- Abnormal export volumes.

**False positive:** valid traffic/bugs flagged as attacks (e.g., users searching for `'` in product names).

**False negative:** injection succeeds returning HTTP 200; attacker uses expected query shapes; or DB sink telemetry is absent.

Reducing errors:

1. Maintain ground-truth fixtures for code paths and regression tests.
2. Combine multiple independent sources.
3. Minimize reliance on raw payload strings.
4. Enforce scoped/TTL-bound audited suppressions.
5. Review detections after incidents and release changes.
6. Never permanently denylist actors solely over a 5xx.
7. Measure precision/recall on labeled test sets where feasible rather than inventing accuracy percentages from unverified production alerts.
8. Keep monitoring capable of spotting out-of-policy successful operations.

**No error-rate-only detector can prove zero injection remains.**

## 55. Detecting saturation/resource DoS alongside error rates

Injection or resource abuse can trigger:

- Prolonged regex backtracking.
- Deep JSON/XML parsing.
- Template recursion/work explosions.
- Heavy NoSQL aggregations or full-table SQL scans.
- Command execution timeouts.
- Excessive LLM/tool call loops.
- Queue retry storms.

Often **latency/saturation climbs before 5xx spikes**.

Measure:

- P95/P99 request durations per route.
- Parser/validator durations.
- DB query latency/timeouts.
- CPU/memory/inflight requests.
- Worker queue depth/age.
- Thread/connection pool saturation.
- Retry counts/drops.
- Request body sizes (bounded histograms).
- Tool-call durations/budgets.

**Zero error rate does not prove resource safety** while the system grinds to a halt. Watch latency and saturation alongside error metrics.

## 56. Case study 1: 500s spike after a query-builder deployment

### 56.1. Background

An order search API:

```text
GET /api/orders?sort=created_newest
```

The service uses a server-owned sort allowlist and bound values for tenant/filters. After a release, a new code path passes an unmapped sort field, and the SQL parser rejects the statement.

Telemetry:

```text
15:00 deploy version R
15:05 5xx ratio orders.search: 0.2% -> 9%
15:06 db_errors_total{category="syntax"} rises
15:07 query fingerprint family differs from baseline
15:08 4xx validation rejects stable
```

### 56.2. Symptoms do not prove injection

A 9% error rate and rising SQL syntax errors **do not mean users controlled SQL syntax**. Verify:

- Where did the new code path get `sort`?
- Is a server-owned allowlist enforced?
- Is SQL text built from constant fragments or raw input?
- Does the DB role hold out-of-scope privileges?
- Did any out-of-policy query shapes succeed?
- Did client inputs/schemas change?
- Did DB migrations deploy in order?

### 56.3. Response actions

1. Preserve deploy/metrics/DB audit slices.
2. Roll back or fix the query builder if regression is confirmed.
3. Never replace prepared statements with a raw SQL fallback.
4. Never drop tenant filters to cut errors.
5. Verify DB permissions and scoped queries.
6. Add regression tests for all allowed and unknown sort keys.
7. Watch 5xx, SQLSTATE categories, and query fingerprints return to baseline.
8. Write a postmortem covering code review, release gating, and error mapping.

**Lesson:** high error rates expose risky bugs before exploitation, yet inspecting query construction is what separates bugs from injection.

## 57. Case study 2: validation rejects spike while guards hold firm

### 57.1. Background

A JSON endpoint expects typed filters:

```json
{
  "status": "paid",
  "sort": "created_newest"
}
```

The backend rejects unknown JSON keys and schema type mismatches prior to the DB.

Observations:

```text
400/422 ratio: 2% -> 28%
WAF blocks: rising
DB query calls: steady
DB syntax errors: flat
Protected data access: no anomalies observed
```

### 57.2. Hypotheses

- Automated API probing.
- Mobile SDK rollout sending a deprecated field.
- New WAF rule causing false positives.
- Client sending wrong content type.
- A/B experiment mismatch.
- Bot probing out-of-DSL filter structures.

### 57.3. Verification

- Compare server-owned `reasonCode` values.
- Inspect client versions/deployments.
- Check traffic volume, unique trusted actors, and regions.
- Verify via instrumentation/tests that rejected requests stopped **before DB side effects**.
- Inspect bounded security logs and audits without printing raw JSON filters.
- If a legitimate client issue, deploy versioned schema compatibility cleanly.
- If probing is suspected, raise monitoring/rate-limiting per policy.

**Lesson:** rising 4xx can reflect **defenses rejecting invalid inputs**. Never loosen schemas to “accept arbitrary operators” just to flatten error charts.

## 58. Case study 3: 503 errors from policy engine timeout

An endpoint serving sensitive data requires a policy Permit. When the policy backend times out:

```text
authz_decisions_total{decision="indeterminate"} increases
http_requests_total{status_class="5xx"} increases
db_query_calls for protected route stays low/zero
```

Behavior is **sound for security**: never leak data without a Permit. Behavior **needs fixing for availability**: restore the policy dependency.

Runbook:

1. Check aligned 503 and Indeterminate spikes.
2. Confirm protected queries did not execute out of scope.
3. Inspect policy engine health, credentials, network, and cache expiry.
4. Never enable global allow-all.
5. If a trusted last-known-good policy exists, activate it strictly within pre-approved policy/version/TTL bounds.
6. Keep public functions independent where designed so.
7. Reconcile operations with unknown outcomes.
8. Post-recovery, verify cache revocation and metrics.

**A high 5xx rate can accompany proper fail-closed security**, while remaining a severe availability incident.

## 59. Case study 4: scanner spikes 404s without reaching sinks

A reverse proxy blocks bursts of requests for non-existent paths. Edge 404s climb while backend requests and DB syntax errors stay flat.

Checks:

- Do edge logs carry authentic source/proxy provenance?
- Which rules/routes generated the 404s?
- Did traffic actually reach application interpreters?
- Was any site/tenant availability impacted?
- Are rate limits/edge protections working properly?
- Did path-rewrite changes cause false positives?
- Are edge metrics accidentally mixed into backend request denominators?
- Is there request-target log forging or raw high-cardinality labels?

Without backend effects, this looks like **blocked edge scanning**, not evidence of database compromise.

**Never inflate severity solely from big counts**, yet watch edge resource load and control effectiveness.

## 60. High error rate triage runbook

Practical sequence:

1. **Confirm telemetry quality:** `up`, samples, counter resets, ingest lag, label shifts.
2. **Scope the anomaly:** service, route, method, region, version, client.
3. **Compute together:** error count, request volume, ratio, time windows, latency.
4. **Classify:** expected 4xx rejects, 5xx, authn/authz, DB, parser, dependency.
5. **Determine impact:** user transactions, data access, exports, write operations.
6. **Correlate change events:** deploys, schemas, WAF, policies, API versions, credentials.
7. **Correlate traces/logs/audits:** use request/query family IDs, never raw secrets.
8. **Find root cause:** code path, parser boundary, authorization, sink behavior.
9. **Check injection controls:** parameter binding, output encoding, strict DSLs, argv, RLS.
10. **Contain safely:** route limits, release rollback, privilege reduction, job isolation, patching unsafe code.
11. **Never fail open:** never disable validation/authz or fall back to admin privileges.
12. **Monitor recovery:** ratios, absolute counts, saturation, affected users, data safety.
13. **Preserve evidence:** timestamps, sources, provenance, and retention.
14. **Postmortem:** missing signals, untested gaps, and noisy alerts.

**Triage aims to protect data and availability—not merely turn charts green.**

## 61. Evidence-based containment decisions

During abnormal 5xx/validation-reject spikes, valid actions include:

- Tightening rate limits via **bounded, fair policies**.
- Tripping circuit breakers on failing dependencies per risk.
- Enabling tested strict typed validation if input checks were missing.
- Pausing risky exports/background jobs.
- Rolling back a release causing query errors.
- Narrowing overly broad DB privileges.
- Hardening authz/gateway policies against bypasses.
- Keeping static/public routes serving while private paths fail closed.
- Investigating account/network sources per authorization and legal rules.

Avoid:

- Auto-banning everyone behind a shared NAT IP.
- Disabling authorization to reduce 403/503s.
- Putting raw request bodies onto public dashboards.
- Enabling SQL concatenation fallbacks to lower parser errors.
- Killing all jobs without state/compensation plans.
- Asserting “definite attack” solely from a ratio.
- Replacing real evidence with a lone chart screenshot.

## 62. Unit test: counter increments accurate status classes

Example using a test-specific fake counter:

```javascript
const assert = require("node:assert/strict");

function statusClass(statusCode) {
  if (!Number.isInteger(statusCode) ||
      statusCode < 100 || statusCode > 599) {
    return "unknown";
  }

  return Math.floor(statusCode / 100) + "xx";
}

assert.equal(statusClass(200), "2xx");
assert.equal(statusClass(401), "4xx");
assert.equal(statusClass(422), "4xx");
assert.equal(statusClass(500), "5xx");
assert.equal(statusClass(503), "5xx");
assert.equal(statusClass(0), "unknown");
```

In production, verify:

- **One completed request** is counted once.
- Unmatched 404 routes map to a finite label.
- Timeouts/disconnects emit dedicated signals rather than fake 200s.
- Middleware avoids double-counting internal retries.
- Actual framework statuses match metric outcomes.
- Exception guards never swallow errors to return `200`.
- Labels contain no raw paths or user IDs.

**Testing `statusClass` alone does not verify middleware/request lifecycles; integration tests are required.**

## 63. PromQL regression tests with synthetic counters

Before shipping alerts, test scenarios:

1. Route with 1,000 requests/5m, 0 errors.
2. Route with 200 requests/5m, 20 errors.
3. Route with only 2 requests, 1 error.
4. Instance restarting and resetting counters mid-window.
5. Target vanishing for 10 minutes.
6. Router renaming a route label with unchanged semantics.
7. Bot triggering 10,000 edge 404s without reaching backend.
8. DB/policy engine 503 hitting a private route.
9. One request retrying three attempts for one successful operation.
10. Sample series delayed by a scrape gap.

Assertions:

- Service-wide ratio is a **weighted ratio**, not an average of route ratios.
- Route 20/200 yields 10%.
- Route 1/2 does not page availability under the minimum volume gate, though dashboards can show it.
- Counter resets produce zero negative error rates.
- Missing telemetry fires health alerts rather than fake 0%.
- Edge 404s never pollute backend 5xx SLIs.
- Policy Indeterminate keeps a distinct alert class.
- Query vector labels match accurately.

Use `promtool test rules` or a compatible CI test harness during deployment; lessons do not need live production shells to verify formulas.

## 64. Integration test: security rejects never touch the database

Mock-oriented Python example:

```python
from unittest.mock import AsyncMock
import pytest

@pytest.mark.asyncio
async def test_invalid_filter_rejects_before_database(
    api_client,
    scoped_order_repo
):
    scoped_order_repo.search = AsyncMock()

    response = await api_client.post(
        "/api/orders/search",
        json={"filter": {"unexpected": "field"}}
    )

    assert response.status_code in (400, 422)
    scoped_order_repo.search.assert_not_awaited()
```

`api_client` and `scoped_order_repo` are fixtures defined by the real app. Tests should also assert:

- `validation_rejections_total` increments once with the exact `reasonCode`.
- HTTP metrics record the accurate status class.
- Zero DB reads/writes or job enqueues occur.
- Error responses never echo raw nested filters.
- Logs contain no tokens/PII.
- Trace attributes exclude filter contents.
- Authorization never falls back open when policy dependencies fail.

**A properly counted 422 only adds security value if it truly blocked out-of-grammar input from downstream use.**

## 65. Testing DB error codes and no unsafe SQL fallbacks

Combined test logic:

```text
Given:
  safe SQL builder or driver returns a syntax/permission error

Expect:
  database_error_total{category=known-bounded-code} increments
  request ends with bounded server error
  no dynamic SQL string-concatenation fallback
  no privileged connection retry
  transaction rolls back when required
  no raw SQL bind values in logs/metrics

Separate:
  client bad input rejected before SQL builder
```

Test cases:

- Query parser errors from a new release.
- DB role permission denials.
- Connection unavailable.
- Transaction conflict/retryable codes.
- Unknown vendor error codes.
- Long/secret-bearing exception messages.
- DB audit event outputs and correlation.

**Never map every database exception to “SQL injection attempt”.** Capture codes from trusted drivers and classify sensibly.

## 66. Chaos testing: simultaneous dependency failures

In an authorized staging environment:

- Policy service timeout → private route returns 503, zero DB queries.
- DB unavailable → 5xx rises, bounded retries, no admin fallback.
- New WAF rule causes false positives → edge blocks rise; check client impact.
- Metrics exporter down → telemetry health alert fires.
- Log collector down → bounded buffers/drop metrics engage.
- Parser overload/oversized document corpus → body/depth limits block, no infinite hangs.
- Worker retry storm → queue/backoff limits and operation idempotency hold.
- Client disconnects → side effects accurately tracked with separate metrics.
- Upstream returns malformed JSON → generic error response, no raw body leak.
- Concurrent deploys/counter resets → rules do not fire false 5xx spikes.

Assertions: side effects and security gates remain accurate, alerts fire per policy, false positives stay bounded, zero secret-bearing logs leak, and load remains within quotas.

**Chaos testing requires rate/size/time caps in isolated test environments**; never fire hazardous payloads at shared production infrastructure.

## 67. Measuring detector quality and post-incident improvement

Evaluate detectors on:

- **Alert coverage:** does it catch known targeted scenarios?
- **Precision:** among verified alerts, what share are true positives?
- **Recall:** among labeled incidents/tests, what share were detected?
- **Time to detect/triage:** from event occurrence to response.
- **False positive burden:** unactionable alerts or noisy on-call pages.
- **False negative analysis:** which incidents produced no error-rate spike?
- **Operational cost:** series cardinality, storage, on-call load.
- **Privacy risk:** log leaks, PII/credential exposure.
- **Adversarial robustness:** can attackers drown real events in noise or lock out other users?

Production recall cannot be known precisely because undetected incidents are unknown. Estimate using **labeled test scenarios and confirmed incidents**, explicitly noting dataset limits.

Schedule reviews after rule edits and framework upgrades; indefinite suppressions breed blind spots.

## 68. Practice exercise: classifying an error-rate table

**Hypothetical** data from a 5-minute window:

| Route | Requests | 5xx | 4xx | Notes |
|---|---:|---:|---:|---|
| `orders.search` | 2,000 | 100 | 80 | SQLSTATE syntax error post-release |
| `documents.download` | 800 | 0 | 160 | Many out-of-scope ID requests |
| `auth.login` | 5,000 | 10 | 1,000 | Invalid tokens and rate limits |
| `public.docs` | 20,000 | 20 | 600 | Crawler traffic |
| `admin.roles` | 10 | 1 | 2 | Policy engine flaky |

Questions:

1. Which route has the highest **5xx ratio**, and where is impact largest?
2. Does the 4xx ratio on `documents.download` mean the guard is broken?
3. Should `admin.roles` be monitored differently given low volume yet high privilege?
4. Which additional sources determine whether SQL syntax errors came from injection or a deploy bug?
5. Can all 4xx and 5xx be merged into one shared alert?
6. Is counting invalid-token login errors an availability error or an abuse signal?
7. If one region's metrics exporter drops offline, can you assume error count = 0?

Guiding answers:

- `orders.search` has 100/2,000 = **5%** 5xx; inspect the query builder/release immediately.
- `admin.roles` has 1/10 = **10%** 5xx on a tiny sample; availability alerts use volume gates, while privilege-control faults need dedicated security-impact alerts.
- `documents.download` 4xx = 20%; could be probing or caller/link bugs; check authorization outcomes, sources, resource scopes, and DB access.
- High 4xx on `auth.login` can be expected rejections; inspect 401/429 split and user impact.
- `public.docs` errors likely stem from crawlers/invalid paths; keep them from hiding private routes.
- SQLSTATE/DB audits, code changes, fingerprints, auth decisions, and safe request correlation distinguish causes—error ratios alone do not.
- Telemetry loss is **unknown/no data**, never “0 errors”.

## 69. High error rate monitoring code review workflow

1. **Clarify goals:** availability SLOs, security rejects, injection detection, or audit coverage.
2. **Inventory entry points:** HTTP, GraphQL, queues, WebSockets, webhooks, workers, and DB.
3. **Inventory sources:** gateway, app, policy engine, DB, WAF, browser, tracing, logging.
4. **Classify errors:** 4xx, 5xx, expected rejects, parsers, auth, queries, dependencies, timeouts.
5. **Check numerators/denominators:** matching scope, window, source, status semantics.
6. **Check time-series labels:** route IDs and bounded error classes; zero raw inputs.
7. **Check counters/histograms/gauges:** rates/increases, resets, scrape gaps.
8. **Check no-data handling:** `up`, heartbeats, exporter/collector health.
9. **Check low traffic:** minimum volume gates and security-event exceptions.
10. **Check SLO math:** bad-event definitions, budget fractions, burn-rate windows.
11. **Check client/batch semantics:** GraphQL 200-errors, retries, partial results.
12. **Check tracing:** source identity, sampling policy, privacy, span statuses.
13. **Check DB audits/query fingerprints:** syntax/permission errors by role and object.
14. **Check false positives:** release/client/WAF changes, time-of-day, synthetic traffic.
15. **Check false negatives:** zero-error successful injections, collector gaps.
16. **Check alert routing:** service vs security, severity, dedup, inhibition.
17. **Check remediation paths:** never disable validation/authz or open SQL/NoSQL fallbacks.
18. **Check response privacy:** logs free of PII, tokens, raw SQL/payloads.
19. **Check regression tests:** metric counters, PromQL, sampling, guard side effects.
20. **Check operational ownership:** dashboards, on-call, runbooks, review cadence.

## 70. High error rate implementation checklist

- [ ] High error rates are defined as counts, per-second rates, or ratios with explicit units.
- [ ] HTTP 4xx and 5xx are tracked separately; expected rejects are not merged arbitrarily.
- [ ] Taxonomies exist for validation/authn/authz/DB/parser/template/WAF/tool errors by source.
- [ ] Denominators match numerators in scope, source, and time window.
- [ ] Monitoring covers both service-wide and sensitive routes/actions.
- [ ] Low-traffic endpoints have dedicated thresholds/logic.
- [ ] Minimum volume gates guard ratio alerts needing adequate sample sizes.
- [ ] Critical standalone security events are not suppressed by minimum volume floors.
- [ ] SLOs/error budgets and “bad events” align with real user experience.
- [ ] Burn-rate alerts specify windows, severity, and threshold review rules.
- [ ] Metrics use counters/histograms/gauges accurately across restarts/resets.
- [ ] Absent series are never interpreted as zero errors.
- [ ] Exporter/collector `up`, ingest lag, and drop metrics are monitored.
- [ ] Route labels use templates/IDs, never raw paths/queries/user text.
- [ ] Metric labels contain zero raw tokens, SQL text, filenames, or user IDs.
- [ ] SQLSTATE/query errors map to bounded semantic categories.
- [ ] Query fingerprints pair with baselines/releases rather than serving as exploit proof.
- [ ] Validation rejects and policy denials specify sources and enforcement outcomes.
- [ ] Authz Indeterminate is separated from Deny.
- [ ] Evidence confirms zero DB queries follow validation rejects.
- [ ] Edge WAF-blocked traffic is not double-counted in backend denominators.
- [ ] Client-side/GraphQL/batch logical errors are measured where SLIs require.
- [ ] Retry attempts and logical operation outcomes are separated.
- [ ] Sampled traces are never used as total request denominators without correction models.
- [ ] Logs are structured, redacted, bounded, and retention-controlled.
- [ ] Error telemetry never exposes PII, secrets, or raw payloads.
- [ ] DB audits and app security events correlate with verified provenance.
- [ ] Alert routing assigns service/security owners and runbooks.
- [ ] Grouping/dedup/inhibition operate safely without masking security-critical alerts.
- [ ] Dashboards show traffic volume, 4xx/5xx, latency, saturation, and deploy markers.
- [ ] Regression tests cover 2xx/4xx/5xx instrumentation.
- [ ] Counter resets, no-data, low traffic, and multi-region aggregation are tested.
- [ ] PromQL alert expressions are tested with synthetic counters.
- [ ] Negative tests verify invalid JSON/filter/URL inputs never call DBs/tools.
- [ ] Authz timeout tests verify zero protected side effects occur.
- [ ] Resource-bounded chaos tests run in staging.
- [ ] Alerts guard the monitoring pipeline itself.
- [ ] Processes exist to verify successful exploitation even when error rates stay flat.
- [ ] Postmortems evaluate false positives and false negatives after incidents.
- [ ] Handling alerts never weakens prepared statements, schema validation, or authorization.

## 71. Connections to injection families

| Family | What high error rate can signal | What to verify beyond error counts |
|---|---|---|
| **SQL injection** | Syntax/permission errors, query shape anomalies | Parameter binding, dynamic identifier allowlists, DB roles |
| **NoSQL injection** | Selector/operator/type failures | Server-built DSL, nested schemas, tenant authorization |
| **OS command/argument injection** | Invalid argv, nonzero exits, timeouts | Fixed executable/argv, operand policies, process audits |
| **LDAP/XPath injection** | Malformed query/filter errors | Variable binding and query grammar separation |
| **SSTI/template injection** | Template compile/render failures | Trusted template sources, data binding |
| **XSS/HTML injection** | CSP violations, browser errors | Contextual output encoding, DOM tests, 200 responses |
| **CSS/URL/SSRF** | Invalid URLs, egress denials, timeout spikes | URL parsers, DNS/IP/hop policies, network egress |
| **CRLF/header injection** | Header syntax rejections | Structured header APIs, control-character validation |
| **CSV formula injection** | Export validator rejections | Formula-safe export rules; may throw zero errors |
| **Deserialization/XML/XXE** | Parse/depth/DTD errors | Bounded parsers, disabled unsafe objects/XXE resolution |
| **Regex ReDoS** | Timeouts, high CPU, 5xx/504 | Safe regex engines/patterns and input budgets |
| **BOLA/mass assignment** | 403/404, invalid fields | Per-resource authorization, zero unauthorized DB effects |
| **Prompt injection** | Tool policy denials, malformed tool args | Tool authorization, instruction/data separation |
| **Database audit** | Permission/role/query anomalies | DB role/object activity and evidence integrity |

**High error rates are only a possible symptom.** Successful exploits can run below normal error noise or produce zero errors; preventive controls, audits, and boundary testing always come first.

## 72. Summary

A **High error rate** is an important operational and security signal when accurately defined, measured, and cross-referenced against proper sources. It surfaces regressions, saturation, parser/query bugs, policy-dependency outages, and potential injection indicators. Yet **you cannot infer “many errors = exploited by injection”**, nor **“few errors = zero vulnerabilities”**.

Six core principles:

1. **Measure ratios accurately.** Divide errors by requests sharing scope, time, and source; track absolute counts, low traffic, and counter resets.
2. **Classify errors accurately.** 4xx from validation/authorization can reflect successful defense; 5xx indicates availability; SQL/NoSQL/template errors require root-cause checks.
3. **Measure across dimensions.** Pair logs/metrics/traces/audits with latency/saturation, policy outcomes, and deploy markers.
4. **Protect telemetry.** Never put raw inputs, SQL, or PII into metric labels or default logs; monitor the pipeline itself.
5. **Alert in context.** Use minimum volumes, multi-window rules, SLO burn rates, and asset/capability-aware severity while catching high-impact standalone events.
6. **Respond safely.** Never lower error rates by turning off validation/authz, falling back to unsafe queries, dropping tenant filters, or letting tools run when policies fail.

A practical workflow: **define error taxonomy → instrument bounded events → compute ratios/volumes accurately → compare against baselines/SLOs → correlate audits/traces/deploys → verify trust boundaries and side effects → remediate without failing open → regression test**.

Monitoring's goal is not keeping dashboards perpetually green, but **knowing when and why the system deviates from intended secure behavior**, holding sufficient safe evidence to act, and never turning error reduction into a new injection hole.
