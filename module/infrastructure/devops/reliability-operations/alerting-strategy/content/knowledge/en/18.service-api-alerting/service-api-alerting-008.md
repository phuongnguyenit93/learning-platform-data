# Alerting on Wrong Results Despite Successful Status Codes

An API can return HTTP `200 OK` or `201 Created` and still fail to complete its business function correctly. A search endpoint returns an empty list even though matching data exists; a pricing API returns the wrong total; an update returns `200` while the record stays unchanged; or a service reads stale cached data right after a user update. From an HTTP perspective, the request looks successful. From the user's perspective, the outcome is wrong.

If API health is measured solely by HTTP 5xx rates, these failures may never fire an alert. In `DEVOPS_ALERTING_STRATEGY`, both semantic correctness of business outcomes and endpoint availability must be measured. This lesson presents how to define semantic correctness signals, check invariants, use synthetic transactions and data reconciliation, design bounded-cardinality metrics, and build alerts that help on-call teams catch "false success" failures.

## 1. Distinguishing Protocol Success from Business Success

HTTP status codes describe protocol-level processing results and method/endpoint semantics. They do not automatically prove the returned payload fulfills the business requirement.

Examples:

| Response | Valid at HTTP Layer | Still Wrong at Business Layer |
|---|---|---|
| `200 OK` with valid JSON | Server processed request and returned a representation | Price, balance, or order status inside the JSON is wrong |
| `201 Created` | Resource created per endpoint contract | Resource created under the wrong owner or attributes |
| `202 Accepted` | Request accepted for asynchronous processing | Background job fails, stalls, or produces wrong results |
| `204 No Content` | Operation succeeded with no response body by design | Data was not updated as committed |
| `206 Partial Content` | Partial representation returned per range request | Chunk range or content does not match the request |

Do not assume every 2xx response must carry a body or every endpoint completes work synchronously. Cross-check against each API's contract. For example, `202` normally confirms only work acceptance; job status or final outcomes must be tracked via another signal.

Distinguish at least three outcomes:

- **Transport/protocol success:** request processed and returned a status code per the HTTP contract.
- **Contract success:** response matches schema, data types, required fields, and API compatibility rules.
- **Business success:** outcome satisfies the business invariants expected by the user.

A request truly succeeds for the user only when it meets the required conditions across all relevant layers.

## 2. Identifying What "Wrong Result" Needs to Be Detected

Before instrumenting or writing alerts, classify failures by how users and systems observe them:

| Failure Category | Examples | Observable Signal |
|---|---|---|
| Wrong value | Wrong total, tax, exchange rate, or balance | Comparison against invariants or authoritative data source |
| Missing data | Response lacks items, fields, or required records | Contract validation, expected counts, or completeness checks |
| Stale data | Cache or replica serves an outdated version | Version numbers, freshness timestamps, read-after-write checks |
| Wrong state | Order reports `paid` when payment never completed | State-transition invariants and dependency reconciliation |
| Wrong relationship | Resource bound to wrong tenant, user, or account | Authorization/ownership invariants |
| Wrong ordering or duplicates | Event processed twice or skipped an intermediate step | Idempotency keys, sequences, and reconciliation |
| Wrong computation | Incorrect fees, points, inventory, or limits | Cross-check against independent calculation or business rules |
| False completion | API returns success yet side effect never occurred | Read-after-write, job completion, or downstream confirmation |

Classification guides signal selection. Not every error should be detected by inspecting response bodies on every request. Some require database invariant checks, some require synthetic transactions, and some only surface through cross-system reconciliation.

## 3. Defining a Semantic Correctness SLI

A semantic correctness SLI measures the ratio of business operations returning accurate outcomes per defined contracts and invariants.

Example:

\[
\text{Correctness ratio} = \frac{\text{Number of operations verified correct}}{\text{Total number of verified operations}}
\]

For a catalog API, a `get_product` operation might be considered correct when:

- Response schema is valid.
- Product ID matches the request.
- Product exists and belongs to the right catalog/tenant.
- Price and currency match the authoritative source within the allowed observation lag.
- Required fields are present.

Not every request can be verified completely in real time. For asynchronous operations or eventually consistent data, define wait windows and intermediate states. For instance, `202 Accepted` is only an acceptance SLI; the business completion SLI is measured after the job finishes or the target processing deadline passes.

A well-defined SLI specifies:

1. Unit measured: request, transaction, job, record, or user journey.
2. Conditions defining correctness.
3. Authoritative source used for verification.
4. Verification timing and window.
5. Handling of unverifiable cases or missing telemetry.
6. Approved exclusions, such as test requests or validly cancelled operations.

Never define correctness simply as "response contains JSON" or "status is 2xx." Those checks verify only a small slice of the contract.

## 4. Choosing Checkable Business Invariants

An invariant is a condition that must always hold if the system works correctly. Invariants can be checked on the request path, by background validators, or by reconciliation jobs.

Invariant examples:

- Order total equals line items plus tax and fees minus discounts under published rounding rules.
- Account balance is non-negative if the product disallows overdrafts.
- A payment capture never exceeds the authorized amount.
- Returned resources must belong to the authenticated tenant.
- An order transitions to `shipped` only after fulfillment preconditions pass.
- Item counts in the response match pagination metadata and filter semantics.
- Read-after-write returns a version at least as new as the write within the committed consistency window.

Total-calculation check example:

```text
expected_total = round(
  sum(line.quantity * line.unit_price)
  + tax
  + shipping_fee
  - discount,
  currency_precision
)

assert response.total == expected_total
```

This is pseudocode; real formulas must follow product tax, currency, rounding order, and business rules. Do not treat a check as "independent" if it reuses the same buggy calculation code from the main path, because both sides can fail identically.

For each invariant, pick the right verification point. Synchronous checks catch errors early at the cost of latency; asynchronous checks avoid slowing requests at the cost of later detection. Errors risking data safety or financial accuracy often need immediate verification or side-effect blocking; post-hoc reconciliation dashboards are not enough to protect users.

## 5. Instrumenting Business Outcomes with Bounded-Cardinality Metrics

Applications can emit dedicated counters for verified operations:

```text
api_business_operations_total{
  service="catalog",
  operation="get_product",
  result="incorrect",
  reason="wrong_price"
} 1
```

Labels `service`, `operation`, `result`, and `reason` must have bounded, standardized value sets. For example, `reason` might include `schema_invalid`, `wrong_entity`, `stale_data`, `invariant_violation`, `missing_field`, and `other`.

Never put `product_id`, `user_id`, `order_id`, request IDs, actual wrong values, or free-form exception strings into metric labels. Those have high cardinality or may contain sensitive data; store them in access-controlled logs/traces.

A metric suite might include:

```text
api_requests_total{service,operation,http_status_class}
api_business_operations_total{service,operation,result,reason}
api_semantic_validation_duration_seconds_bucket{service,operation,le}
api_synthetic_transaction_success{service,journey,region}
api_data_freshness_timestamp_seconds{service,dataset,region}
```

Metric names are illustrative. Clearly define which counter increments on every operation and which increments only after verification. If `api_business_operations_total` increments only when the validator finishes, track unverified operations or stopped validators separately; otherwise, the denominator shrinks and correctness looks artificially good.

## 6. Computing Wrong-Result Rates per Operation

Assuming `api_business_operations_total` increments once per verified operation with `result` equal to `correct` or `incorrect`, the 5-minute incorrect ratio by service and operation is:

```promql
sum by (service, operation) (
  rate(api_business_operations_total{result="incorrect"}[5m])
)
/
clamp_min(
  sum by (service, operation) (
    rate(api_business_operations_total[5m])
  ),
  0.000001
)
```

The denominator must include all verified outcomes, not just correct ones. If metrics only emit errors, a separate total counter is needed to compute the ratio.

At low traffic, a single error can produce a huge ratio. Add a minimum operation-rate guard:

```promql
(
  sum by (service, operation) (
    rate(api_business_operations_total{result="incorrect"}[5m])
  )
  /
  clamp_min(
    sum by (service, operation) (
      rate(api_business_operations_total[5m])
    ),
    0.000001
  )
) > 0.005
and on (service, operation)
sum by (service, operation) (
  rate(api_business_operations_total[5m])
) > 1
```

In this example, the alert evaluates only groups with more than 1 verified operation per second and an incorrect ratio above 0.5%. These are illustrative thresholds, not universal standards. Critical low-traffic flows need synthetic transactions or dedicated absolute error count thresholds; volume guards must never suppress essential transaction signals.

## 7. Alerting When HTTP 2xx Masks Semantic Degradation

Alerts should identify the kind of wrong result and impact scope. Prometheus rule example:

```yaml
groups:
  - name: api-semantic-correctness
    rules:
      - alert: ApiSemanticIncorrectResultRateHigh
        expr: |
          (
            sum by (service, operation) (
              rate(api_business_operations_total{result="incorrect"}[5m])
            )
            /
            clamp_min(
              sum by (service, operation) (
                rate(api_business_operations_total[5m])
              ),
              0.000001
            )
          ) > 0.005
          and on (service, operation)
          sum by (service, operation) (
            rate(api_business_operations_total[5m])
          ) > 1
        for: 5m
        labels:
          severity: page
          urgency: immediate
          team: catalog
          signal_type: semantic_correctness
        annotations:
          summary: "API returning wrong business results despite possible HTTP 2xx"
          description: "Incorrect result rate for {{ $labels.service }}/{{ $labels.operation }} exceeded 0.5% for at least 5 minutes. Check invariants, source data, and deployment version."
          runbook: "/runbooks/catalog/semantic-correctness"
```

The 0.5% threshold, 1 operation/second rate, and `for: 5m` are examples only. Tune them to SLOs, severity, and baselines. If wrong outcomes risk financial loss, data leaks, or corrupted transaction states, certain invariant violations may need immediate paging even at low rates. Create dedicated alerts for high-consequence reasons rather than relying on one generic threshold.

Do not attach `http_status_class="2xx"` to every semantic error if validators inspect other responses too. To compare protocol success against business correctness, emit separate HTTP-result and semantic metrics, then correlate by service/operation. Avoid joining two metrics on request IDs in Prometheus.

## 8. Synthetic Transactions to Verify User-Perspective Outcomes

Metrics emitted by the application itself can suffer from the same logic bug. Synthetic transactions provide an independent perspective by running a representative journey against controlled test data.

Catalog journey example:

1. Send a request to fetch a known product fixture.
2. Verify response status and schema.
3. Compare product ID, currency, price, and status against expected fixture values.
4. Verify data is no older than the freshness limit.
5. Record the result into gauge `api_synthetic_transaction_success` with bounded labels such as `service`, `journey`, and `region`.

Metric example:

```text
api_synthetic_transaction_success{
  service="catalog",
  journey="product_lookup",
  region="ap-southeast-1"
} 0
```

Alert rule:

```yaml
groups:
  - name: api-synthetic-checks
    rules:
      - alert: ApiSyntheticResultIncorrect
        expr: api_synthetic_transaction_success == 0
        for: 2m
        labels:
          severity: page
          team: catalog
          signal_type: synthetic_correctness
        annotations:
          summary: "Synthetic transaction received incorrect result from API"
          description: "Journey {{ $labels.journey }} in {{ $labels.region }} mismatched expected result. Verify fixture data, API, and dependencies."
          runbook: "/runbooks/catalog/synthetic-result-check"
```

The gauge metric must update periodically and have a separate alert if probes stop reporting or scraping fails. `for: 2m` is only an example; if a single incorrect response has severe consequences, verify via independent probes or consecutive runs per policy.

Synthetic tests must not use sensitive production data or cause real side effects. Use dedicated test tenants, accounts, and resources; clean up data per policy and restrict probe permissions.

## 9. Checking Stale Data and Read-After-Write

An API may return `200 OK` while reading from a stale cache or lagging replica. If the contract promises read-your-writes within a time bound, measure the lag from successful write to when the new version becomes readable.

Timestamp metrics can record the latest verified update time:

```text
api_data_freshness_timestamp_seconds{
  service="orders",
  dataset="order_status",
  region="ap-southeast-1"
} 1796120671
```

Time elapsed since the last update:

```promql
time() - api_data_freshness_timestamp_seconds
```

Alert if freshness exceeds committed bounds:

```yaml
- alert: ApiDataFreshnessTooOld
  expr: time() - api_data_freshness_timestamp_seconds > 300
  for: 2m
  labels:
    severity: warning
    team: orders
  annotations:
    summary: "API data has not been updated within allowed time"
```

The timestamp metric must reflect when source data was confirmed updated, not the scrape time. Configure a separate alert for missing series or stopped exporters; freshness expressions cannot detect a completely absent series. For read-after-write, record the elapsed time from write commit to first read seeing that version using a histogram, without putting record IDs in labels.

If the system allows eventual consistency, set thresholds from product commitments and normal lag distributions. Do not page simply because a replica lags a few seconds if the contract allows longer propagation delays.

## 10. Asynchronous Reconciliation and Final Outcome Checks

A `202 Accepted` endpoint normally confirms job acceptance, not completion. Separate two SLIs:

- **Acceptance:** request validly accepted and assigned an operation/job ID.
- **Completion correctness:** job finishes within deadline and produces accurate results.

Example for payment processing:

1. API accepts the request and returns `202` with an operation reference.
2. Worker executes the job.
3. Final outcome is persisted to the transaction ledger.
4. Reconciliation checks amount, status, and linkage to authorization/capture.
5. Metrics record complete/correct only after the outcome is verified.

If jobs stall, fail, or produce wrong outcomes, emit dedicated metrics such as `job_completion_total`, `job_age_seconds`, or `business_reconciliation_mismatch_total`. Never count acceptance as business success.

Reconciliation may detect errors after the request already returned success. Classify severity by business impact and allowed detection lag. Errors affecting balances or financial transactions may require emergency workflows and halting further processing; minor reporting mismatches may generate a tracked ticket.

## 11. Selecting Thresholds by Business Risk

Do not apply the same semantic error threshold to every operation. Weigh:

- Consequence if a user acts on a wrong result.
- Number of operations and users affected.
- Ability to catch errors via independent checks.
- Time needed to fix data or reverse side effects.
- SLOs and product commitments.
- Baseline noise rates of validators, probes, and data sources.

Examples:

| Operation | Wrong Result | Reference Response |
|---|---|---|
| Serving recommendations | Suboptimal suggestion order | Monitor or ticket if exceeding threshold |
| Product search | Missing subset of results or stale data | High-priority ticket, or page if widespread |
| Price/tax calculation | Incorrect total amount | Page per financial policy; potentially block transactions |
| Recording payment | Wrong status/capture | Page immediately and trigger transaction-control workflow |
| Reading balance | Inconsistent balance returned | Page by risk level and impact scope |

These are directional examples, not substitutes for risk analysis and product policy. A rare defect with severe consequences may demand an immediate page even at low rates; a minor display flaw may fit a ticket.

## 12. Avoiding Noisy Alerts from Validators

Validators themselves can fail, time out, or use stale expected data. Monitor validator quality:

- Are probes running on schedule and being scraped?
- Are fixtures updated in lockstep with contract/API versions?
- Is the expected-value source independent from the code path under test?
- Are API errors distinguished from test-environment or dependency failures?
- Do multiple independent probes confirm non-critical anomalies before paging?
- Are skipped or unverifiable checks tracked in metrics?

Never interpret "zero mismatches" as "correct" when validators aren't running. Maintain distinct states for `pass`, `fail`, and `unknown/unverified`. Alerts for missing probes or validator failures must route to the test system's owner.

If using sampling on production requests, document sampling rate and statistical error bounds. Sampling works well for spotting trends, not catching every rare defect. For critical transactions, perform full checks or dedicated reconciliation as business risk dictates.

## 13. Logs and Traces for Investigation Without Cardinality Growth

Metrics should answer "which service/operation has rising wrong results?" Logs and traces answer "which specific request was wrong and why?"

Structured logs might contain:

```json
{
  "timestamp": "2026-12-01T10:24:31.842Z",
  "service": "catalog",
  "operation": "get_product",
  "result": "incorrect",
  "reason": "wrong_price",
  "request_id": "req-12345",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "expected_version": 42,
  "observed_version": 39
}
```

This is sample data. Avoid logging full responses or personal info unless necessary; mask sensitive fields and restrict access. `request_id`, `trace_id`, entity IDs, and expected/observed values belong in access-controlled logs/traces, not metric labels.

Alert annotations should link to dashboards and log queries pre-filtered by service, operation, region, and time range. When specific IDs are needed, responders retrieve them from logs with proper authorization.

## 14. Distinguishing Correctness Failures from Availability Failures

Track both SLI types side by side:

| Availability | Semantic Correctness |
|---|---|
| Does the API respond per contract on status and latency? | Does the outcome satisfy business requirements? |
| Tracks timeouts, connection errors, 5xx, and latency | Tracks invariant violations, mismatches, stale data, and completion correctness |
| Can be healthy while serving wrong data | Can fail even when every request returns 2xx |
| Alerts usually rely on error ratios, latency, and burn rate | Alerts rely on correctness ratios, synthetic checks, and reconciliation |

Never replace availability alerts with correctness alerts or vice versa. One dependency might return 500 making the API unavailable; another might return schema-valid payloads with wrong numbers. Both need distinct signals.

If you want a combined user-experience SLO, define clearly what counts as a good event. For example, a request is good only when status is valid, latency is within budget, and business outcome is verified correct. Only combine dimensions when telemetry can verify all of them without double counting.

## 15. Testing Alerts Against "2xx but Wrong" Failures

Before shipping, create deliberate test scenarios:

1. **200 with valid response:** validator records `correct`; semantic alert does not fire.
2. **200 with wrong value:** validator records `incorrect` with accurate `reason`; alert escalates per threshold.
3. **200 missing a required field:** contract validator catches the schema violation.
4. **201 creating resource with wrong owner:** ownership invariant catches the wrong relationship.
5. **202 job accepted but never completes:** acceptance passes while completion alert catches the overdue job.
6. **Stale data:** read-after-write or freshness check catches version lagging beyond commitment.
7. **Single failure on low traffic:** volume guard suppresses noisy ratio, while synthetic check still catches critical-flow failure.
8. **Sustained errors:** correctness ratio and alert `for` duration behave properly.
9. **Validator telemetry loss:** separate alert catches `unknown/unverified` state.
10. **Bad expected fixture:** test harness reports fixture error or independent check flags unreliable oracle.
11. **Log/trace correlation:** alert links to queries that locate specific requests without putting IDs in metric labels.
12. **Resolution:** once data/logic is fixed, metrics recover and resolved notifications reach the owner.

Use staging or controlled fixtures; never create real financial transactions or mutate customer data to test alerts. For side-effecting tests, use isolated test tenants and approved cleanup workflows.

## 16. Measuring Semantic Alert Quality

Useful evaluation metrics:

| Metric | Meaning |
|---|---|
| Incorrect-result ratio | Fraction of verified operations producing wrong outcomes |
| Semantic validation coverage | Fraction of critical operations covered by correctness checks |
| Unverified-operation rate | Fraction of operations not verified by validators |
| Synthetic journey success | Fraction of synthetic journeys matching expected results |
| Data freshness lag | Delay from source update to API visibility |
| Reconciliation mismatch count | Discrepancies caught during reconciliation |
| Time to detect semantic error | Time from error onset to alert firing |
| Time to correct/reconcile | Time until data or outcomes are repaired |

Do not optimize correctness ratio only within the verified subset. If coverage drops or validators stop running, the ratio can improve artificially. Always evaluate correctness alongside coverage and unverified rates.

## 17. Common Mistakes

- **Treating all 2xx as business success:** status codes do not prove accurate payloads.
- **Checking schema only:** structurally valid JSON can still contain wrong values, owners, or states.
- **Using the same code path for expected results:** validators may repeat the exact API logic bug.
- **Measuring acceptance as completion:** `202 Accepted` does not guarantee jobs finished.
- **Ignoring eventual consistency:** paging when replicas lag within allowed bounds.
- **Not monitoring validators:** stopped probes produce zero mismatches and false confidence.
- **Using dynamic IDs as metric labels:** bloats cardinality and risks leaking data.
- **Relying solely on volume guards:** can miss low-traffic critical flows; add independent synthetic checks.
- **Using one threshold for all operations:** wrong prices carry very different stakes from suboptimal recommendations.
- **Lacking a reconciliation runbook:** responders know results are wrong but not how to verify or repair data.

## 18. Pre-Release Checklist

For each critical API operation, confirm:

- Are HTTP success, contract success, and business success clearly distinguished?
- Are checkable business invariants defined with an independent expected-value source?
- Does the correctness SLI define unit, denominator, window, and unverified state?
- Are metric labels bounded in cardinality and free of IDs or sensitive payloads?
- Do separate alerts exist for semantic mismatch, synthetic failure, freshness, and validator outages?
- Do thresholds, volume guards, and `for` durations fit traffic and business risk?
- Do critical low-traffic flows have independent synthetic checks?
- Do asynchronous APIs separate acceptance from completion?
- Do logs/traces provide correlation for investigation without inflating metric cardinality?
- Does the runbook cover verification, halting side effects, data repair/reconciliation, and recovery checks?
- Have wrong-2xx, stale, missing-data, and resolution scenarios been tested end-to-end?
- Are coverage and unverified-operation rates tracked to prevent artificially high correctness ratios?

Alerting on wrong results despite successful status codes lets operations teams catch defects that HTTP availability misses. When semantic correctness is grounded in explicit invariants, verified via independent metrics and synthetic transactions, and distinguishes acceptance from completion as well as valid schemas from accurate data, teams detect "false successes" before silent errors corrupt user trust or business records.
