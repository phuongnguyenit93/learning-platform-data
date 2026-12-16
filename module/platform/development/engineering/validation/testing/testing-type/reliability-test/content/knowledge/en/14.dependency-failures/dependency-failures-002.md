# Success Responses with Missing or Invalid Data

A dependency can return HTTP 200, gRPC OK, or a "success" result code while the returned data is still missing, stale, malformed, or violates business conditions. The calling application may trust the success code, continue processing, and persist an incorrect result in its own system. This is a difficult failure mode to detect because health checks remain green, protocol error rates stay low, and requests appear to complete normally.

In reliability testing, you must distinguish **transport/communication success** from **data and business success**. A response code only indicates that the dependency processed the request according to a protocol convention; it does not prove that the payload is complete, properly versioned, matches the target entity, is fresh enough, or is consistent with the source of truth.

Tests must verify that the application safely detects and handles "success but wrong content" responses: rejecting invalid data, avoiding overwriting good data with incomplete data, not marking business operations complete prematurely, applying appropriate retry/reconcile mechanisms, and capturing sufficient evidence for traceability.

## 1. Distinguishing Communication Success from Business Success

A request can pass through multiple layers:

1. Connection to the dependency succeeds.
2. The dependency receives and processes the request.
3. The protocol returns a success code.
4. The payload is parseable.
5. The payload satisfies the schema and API contract.
6. The data satisfies business invariants.
7. The data is sufficiently fresh and consistent with the request.
8. Only then can the application commit results or report completion.

Each layer must be verified separately. For example, HTTP 200 with valid JSON missing `accountId` passes protocol and syntax checks, yet violates the schema/contract. A payload with all fields present containing a negative balance outside the permitted domain may pass schema validation yet violate business invariants. A schema-compliant record from an older revision may fail freshness requirements.

Do not use a single "dependency success rate" metric as a proxy for data quality. Track separately:

- Rate of protocol-level success responses.
- Rate of parseable and schema-valid payloads.
- Rate of data satisfying business invariants.
- Rate of responses meeting freshness objectives.
- Rate of end-to-end operations completing accurately and on time.

## 2. Types of Success Responses with Problematic Data

| Response Type | Example | Risk |
| --- | --- | --- |
| Missing required field | HTTP 200 without `paymentId` | Unable to correlate result with request |
| Out-of-contract null value | `status` is null when `status` is required | Code branch may use wrong default or crash |
| Unexpected empty array | Returns empty `items` even when query has known results | Application mistakenly treats as no data |
| Truncated payload | JSON missing closing brace or truncated list | Parse error or partial processing |
| Default value masking error | Dependency replaces read error with balance 0 | Invalid data is treated as valid |
| Incompatible old/new schema | New enum not understood by client | Mis-mapped or ignored status |
| Stale data | Replica/cache returns older revision | Decisions made on outdated state |
| Wrong entity data | Valid structure but wrong tenant or ID | Data leak or wrong entity update |
| Duplicate data | List contains duplicate records or redelivered event | Double-counted totals or repeated actions |
| Partially missing data | One page of results or group of fields absent | Incomplete reports/reconciliation |
| Inconsistent relationships | Child record references nonexistent parent | Referential integrity violation |
| Wrong unit/format | Monetary amount in wrong unit or timestamp in wrong timezone | Wrong business outcome despite successful parse |

Some forms originate from dependency bugs, others from adapter or client misinterpretation, and others from ambiguous contracts between both parties. Tests must record exactly where the issue originated and where it was detected to avoid vague attribution.

## 3. Defining the Data Contract Before Testing

Before writing tests, establish the dependency's contract:

- Required vs. optional fields.
- Distinction between a missing field, `null`, empty string, `0`, and an empty array.
- Data types, value domains, and units.
- Identifier, tenant, and access-control rules.
- Schema versioning and compatibility rules.
- Ordering, pagination, and record uniqueness.
- Semantics of not found, no content, and valid empty results.
- Freshness, revision, watermark, or update timestamp.
- Meaning of success codes for each endpoint/RPC.

Do not automatically infer that an empty list is a bug. For a valid query with no matching records, an empty `items` array can be the correct response. It is abnormal only when the contract or baseline fixture dictates that results must exist. Similarly, `null` may be valid for an optional field while invalid for a required field.

### Missing Field Differs from Null

In JSON, the following cases are not necessarily equivalent:

```json
{}
{"status": null}
{"status": ""}
{"status": "ACTIVE"}
```

Clients may apply a default when a field is absent yet behave differently when the field is `null`. Some deserialization libraries merge both cases, while others preserve the distinction. Tests must verify the actual behavior of the serializer/deserializer and adapter.

Do not use default values to mask critical missing data. If a dependency omits `currency`, do not default to the environment's currency unless permitted by contract; doing so can turn missing data into an invalid transaction that looks legitimate.

## 4. Building Invariants to Validate Content

Schemas verify only data shape. Invariants verify relationships and conditions that must always hold true.

Example invariants:

- The ID in the response must match the request ID.
- The tenant in the payload must match the authenticated tenant.
- Each `itemId` appears at most once per page if the contract requires uniqueness.
- `totalCount` must be consistent with pagination and result sets per defined semantics.
- `amount` must carry a currency unit and stay within valid bounds.
- `updatedAt` must not be older than the freshness limit if the flow requires fresh data.
- Returned `revision` must not be lower than a previously confirmed revision in the same flow.
- Child references must point to valid parents.
- Final states must belong to the valid state set and obey state transitions.
- Total quantities or amounts must reconcile against the source of truth.

Invariants should be encoded as automated checks. For example:

```java
assertEquals(requestedAccountId, response.accountId());
assertNotNull(response.currency());
assertTrue(response.revision() >= lastConfirmedRevision);
assertTrue(response.updatedAt().isAfter(freshnessCutoff));
```

This is illustrative code; revision and timestamp comparisons must follow the system's contract. If clocks across components are unsynchronized, freshness should rely on a verifiable time source or watermark rather than arbitrary timestamp comparisons.

## 5. Designing Tests with Controlled Simulated Responses

A dependency stub or mock server is useful for reproducing anomalous responses that are difficult to trigger naturally:

- HTTP 200 with missing required fields.
- HTTP 200 with `null`, out-of-range values, or unsupported schema versions.
- gRPC OK with messages missing required metadata.
- Empty or page-truncated lists.
- Syntactically valid payloads with wrong tenant/ID.
- Stale revisions or timestamps exceeding freshness limits.
- Identical responses delivered multiple times.

The stub must return the exact content and headers the client actually receives. Do not simply mock objects after deserialization if the goal is to test the parser, serializer, or HTTP/gRPC adapter.

An integration test should verify all of the following:

1. The request goes to the right endpoint, identity, and parameters.
2. The dependency returns a success status with the defined defective payload.
3. The client parses and validates the response.
4. The application does not commit invalid data.
5. Fallback/retry/reconcile behavior follows policy.
6. Metrics/logs/traces record the exact data error type.
7. The final state in the source of truth still satisfies invariants.

When verifying real dependency behavior, supplement with container or integration-environment tests. Stubs prove the application handles the defined responses; they do not prove that the production dependency can actually emit all of those response shapes.

## 6. Example: HTTP 200 Missing a Required Field

Suppose an order service calls a dependency to retrieve payment details. The contract requires `paymentId`, `orderId`, `status`, and `currency`. The dependency returns:

```json
{
  "orderId": "ORD-1042",
  "status": "SETTLED",
  "currency": "VND"
}
```

The HTTP status is 200 and JSON parses cleanly, yet `paymentId` is missing. If the application still marks the order as paid, the system lacks the reference key required for reconciliation or refunds.

Test criteria:

- The adapter flags the payload as contract-invalid.
- The order does not transition to paid status based solely on an incomplete payload.
- No payment record is persisted with a fake ID or default value.
- The request enters a retry/reconcile-needed state per policy.
- Logs/metrics record the contract violation with correlation ID without exposing sensitive data.
- When the dependency later returns a valid response, reconciliation completes exactly once.

Tests must verify the final source of truth, not merely assert that an exception was thrown.

## 7. Example: Success Response with Stale Data

A service reads data from a replica or cache. The client already confirmed revision 120, yet after a new write, the dependency returns HTTP 200 with revision 117. The payload matches the schema, has the right ID, and contains plausible values, yet the data is older than known state.

If the business flow requires read-your-writes or monotonic reads, revision 117 violates the invariant. The application must behave according to defined semantics:

- Retry reading from a stronger-consistency source.
- Wait for the replica to catch up within a finite deadline.
- Return a status indicating new data is temporarily unavailable.
- Use revision/watermark checks to reject overwriting newer state with older state.

Not every system requires strong consistency. Where eventual consistency is acceptable, define the freshness window and behavior during convergence. Tests must measure both convergence delay and the rate of responses exceeding limits.

## 8. Partial Data and Pagination

A response may include a valid first page while missing subsequent pages, or return `nextCursor` that the client ignores. If the application treats the first page as the entire dataset, reports or calculations can miss records.

Scenarios:

- `items` contains data, yet `nextCursor` is missing despite remaining pages.
- Duplicate cursors cause the client to read the same page repeatedly.
- A page has a `totalCount` mismatching the results.
- The dependency returns HTTP 200 after processing only part of a batch.
- A batch response reports overall success while individual items have errors.
- A critical field appears only on a later page or in lost metadata.

Tests must cross-check unique ID counts, cursor progression, total record counts, and business outcomes. For batch APIs, distinguish whole-batch success from per-item success; do not ignore partial failures if the contract allows mixed results.

## 9. Wrong Entity or Wrong Tenant Data

A dependency may return a schema-valid payload for the wrong resource due to cache key, routing, authorization context, or mapping bugs. This is a correctness issue and potentially a security vulnerability.

Verify:

- Returned resource ID matches the requested ID.
- Tenant/account/project ID matches the authenticated principal.
- The dependency does not return another tenant's data when caches or connections are reused.
- Cache keys include all required dimensions.
- Request context is not reused across concurrent requests.
- Adapters do not trust an ID inside a payload without verifying its relationship to the request.

For example, a request asks for account A, yet the dependency returns account B's payload with HTTP 200. The client must reject it, record the mismatch, and avoid leaking B's data into the response for caller A. Tests should run multiple tenants concurrently to uncover context/cache mixing bugs.

## 10. Partial Responses in Multi-Dependency Chains

A business request may call multiple dependencies: profile, pricing, inventory, and payment. Some dependencies succeed while one returns an incomplete payload. If the application merges partial data without marking it, the final response may look complete while containing incorrect default values.

Design tests for each branch:

- All dependencies valid.
- One dependency returns an incomplete payload.
- One dependency returns stale data.
- One dependency returns schema-valid data with the wrong ID.
- Two dependencies return incompatible revisions.
- One dependency times out while others succeed.
- A dependency recovers after the request deadline has expired.

For each branch, define which fields are mandatory, which can degrade, which can be cached, and which must never be inferred. If the product permits partial responses, the payload must clearly express which parts are missing and what the user can do next.

Do not convert dependency failures into fake values such as `0`, `false`, `[]`, or default states when those values carry real business meaning. You must distinguish "no data" from "unable to retrieve data."

## 11. Policies for Handling Invalid Data

Expected behavior depends on criticality and recoverability:

| Case | Potentially Appropriate Behavior | What to Avoid |
| --- | --- | --- |
| Missing required field | Reject payload, do not commit, log contract error | Synthesizing fake values |
| Missing optional field | Apply contract-defined default | Arbitrary defaults altering meaning |
| Stale data within freshness window | May serve if contract allows | Labeling stale data as fresh |
| Stale data beyond limit | Retry appropriate source or return temporary state | Waiting indefinitely or overwriting newer revision |
| Partial batch | Persist per-item state and retry failed items | Marking entire batch successful |
| Wrong tenant/ID | Reject and record security/correctness event | Returning data to caller |
| Unparseable payload | Quarantine, alert, and do not commit | Infinitely retrying the same poison payload |

Retries are appropriate only when errors are likely transient or the dependency can return a valid result later. Persistently malformed payloads may require quarantine, dead-lettering, or manual review. Infinitely retrying a bad response can amplify load and obscure root cause.

## 12. Avoiding Overwriting Good Data with Missing or Stale Data

A common bug occurs when an adapter receives a success response and writes the entire object to the database. If the dependency omitted a field, the mapper may convert that field to `null` or a default and overwrite a previously valid value.

Safeguards to test:

- Validate the payload before starting a write transaction.
- Update only fields confirmed present per patch/update semantics.
- Use version/revision numbers or optimistic locking to prevent overwriting newer data with older data.
- Preserve the source of truth when the dependency omits required fields.
- Record data source, revision, and update timestamp.
- Distinguish full replacement `PUT` from partial update `PATCH`.

For example, if `phone` is absent from a partial update response, do not interpret that as deleting the existing phone number. If an API defines `null` as deleting a field, write separate tests for omitted fields vs. `null` fields.

## 13. Reconciliation and Handling Undetermined Outcomes

When a dependency returns an incomplete or partial payload, the application may not know how far the external operation progressed. Reconciliation must determine the true state from the authoritative source:

1. Record an operation ID/idempotency key before sending the operation.
2. Persist request metadata and response status.
3. When the response is missing or invalid, mark the result `UNKNOWN`/`PENDING_RECONCILIATION`, not successful.
4. Query status using the operation ID or business key at the authoritative endpoint/source of truth.
5. Compare state, revision, and invariants.
6. Retry the operation only if semantics are idempotent or it is verified not to have executed.
7. Commit the final state exactly once and store reconciliation evidence.

Do not generate a new operation ID on each retry if the goal is to continue the same idempotent operation. If the dependency does not support status lookup, a pre-designed manual procedure or compensating mechanism must exist.

## 14. Measuring Freshness and Consistency

To test stale or inconsistent data, you need a freshness metric:

- Source revision or sequence number.
- Event offset/watermark.
- `updatedAt` with a clear time source.
- Version/ETag.
- Confirmed commit timestamp.
- Timestamp when data appears in replica/cache/read model.

You can measure replication lag or convergence time by recording the commit marker at the source and polling the read path until the same revision appears. Polling must have a deadline and backoff; record poll count, convergence time, and non-convergence cases.

If using timestamps from multiple hosts, clocks must be synchronized and skew accounted for. Monotonic revisions/offsets are generally more reliable than timestamps for ordering changes when provided by the system.

A freshness SLI can be the percentage of reads returning revisions no older than a limit, or a percentile of convergence time. Clearly define which requests are counted, the measurement window, and which data serves as the authoritative source.

## 15. Test Matrix for Success Responses with Invalid Data

| Scenario | Dependency Response | Verification Criteria |
| --- | --- | --- |
| Missing required field | 200, missing `paymentId` | Do not commit; record contract error |
| Out-of-contract null | 200, `status` is null | Reject or handle per defined semantics |
| Unexpected empty | 200, empty `items` when fixture knows data exists | Do not conclude no data exists |
| Truncated payload | 200, incomplete JSON | Parse failure classified; do not commit |
| New schema version | 200, unsupported enum | Do not silently map to wrong status |
| Stale revision | 200, revision lower than last confirmed | Do not overwrite newer data |
| Wrong resource | 200, ID differs from request | Reject and verify isolation |
| Wrong tenant | 200, tenant differs from principal | Do not return/persist cross-tenant data |
| Duplicate item | 200, same ID repeated | Deduplicate or reject per contract |
| Partial batch | 200, some items failed | Per-item state preserved accurately |
| Wrong unit | 200, wrong amount/scale | Unit and domain invariants detect it |
| Convergence lag | 200, replica lacks new revision | Freshness policy enforced |
| Retry returns different data | First incomplete, later complete | Reconcile once without duplicate effects |

For each scenario, capture request ID, dependency response, schema version, validation result, commit status, and post-test source-of-truth data.

## 16. Example Contract Test with WireMock

WireMock can return a successful HTTP response with a missing field to test the adapter:

```java
stubFor(get(urlEqualTo("/payments/ORD-1042"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {
              "orderId": "ORD-1042",
              "status": "SETTLED",
              "currency": "VND"
            }
            """)));

var result = paymentClient.lookup("ORD-1042");

assertTrue(result.isInvalid());
assertEquals("MISSING_PAYMENT_ID", result.errorCode());
assertFalse(orderRepository.isMarkedPaid("ORD-1042"));
```

This is an illustrative example; `stubFor`, client, and repository must be configured in the project's test suite. A complete test must verify no partial write transaction occurred while also checking logs/metrics and reconciliation behavior. If the client is mocked only at the object level, tests will not cover HTTP status, headers, body, and deserialization.

## 17. Observability for Data Errors

If monitoring records only HTTP 200, data errors will go unnoticed. Dedicated signals are needed:

- `dependency_response_success_total`: protocol-level success responses.
- `dependency_payload_invalid_total`: payloads violating schema/contract.
- `dependency_data_stale_total`: data exceeding freshness limits.
- `dependency_partial_result_total`: partial results.
- `dependency_reconciliation_pending`: operations awaiting reconciliation.
- `dependency_reconciliation_age`: age of unresolved operations.
- `dependency_revision_lag`: revision/offset lag if measurable.
- Rate of business operations completing accurately and on time.

Metric names are suggestions; follow system conventions. Metric labels should have bounded cardinality such as `dependency`, `endpoint`, `error class`, and `schema version`. Do not put order IDs, user IDs, or payload values into labels.

Logs/traces must include correlation ID, operation ID, dependency name, response status, validation error code, revision, and decision path. Do not log tokens, personal data, or full sensitive payloads. Masked or hashed payloads may be stored for investigation if policy allows.

Alerts should separate protocol errors from data quality errors. For instance, high HTTP success rate paired with rising `payload_invalid_rate` or aging reconciliation tasks requires investigation.

## 18. Evaluating Impact on SLIs/SLOs

Success responses containing invalid data may not appear in HTTP error rates. If SLIs measure only status codes, dashboards will show healthy service while business logic is broken.

Choose SLIs aligned with user outcomes:

- Rate of operations completing accurately, not merely 2xx responses.
- Rate of read data satisfying schemas and invariants.
- Rate of responses meeting freshness objectives.
- Rate of reconciliations completing within deadline.
- Count of operations written incorrectly, duplicated, or irreconcilable.

Severe correctness failures can act as hard gates even at low rates. For example, a single response returning the wrong tenant or wrong monetary amount may fail the test even if the availability SLI is met. Do not offset integrity failures with good latency or throughput.

## 19. Execution and Reconciliation Workflow

A general testing workflow:

1. Identify dependency, endpoint, schema version, and source of truth.
2. Select invariants, freshness limits, and semantics for missing/null/empty.
3. Prepare fixtures with known IDs and revisions.
4. Configure the stub or dependency environment to return success status with defective data.
5. Send requests through the real adapter and business flow.
6. Collect status, body, headers, validation results, and traces.
7. Verify the application neither commits invalid data nor marks success prematurely.
8. Check fallback, retry, quarantine, or reconciliation per policy.
9. Restore valid responses and verify operations complete exactly once.
10. Reconcile source of truth, queues, audit logs, and invariants.
11. Save evidence, Run ID, configuration, and conclusions.

Also run positive tests with valid payloads to ensure validators do not falsely reject good data. For freshness tests, create a new revision at the source and drive the replica/cache to return an old revision before returning the new one. For partial batch tests, track individual items rather than checking only the overall response.

## 20. Pass/Fail Criteria

A scenario passes when:

- Success responses undergo schema and invariant validation before use.
- Missing, wrong-entity, stale, or partial data is detected per contract.
- No invalid data is committed or propagated as valid data.
- Undetermined operation states remain explicit and reconcilable.
- Retries/fallbacks are bounded and create no loops or duplicate effects.
- Valid post-recovery data is applied exactly once.
- Metrics, logs, and traces distinguish protocol errors from data errors.
- Correctness/freshness SLIs and reconciliation deadlines meet defined criteria.

A scenario fails if the application marks completion on an incomplete payload, overwrites a newer revision with stale data, returns cross-tenant data, ignores failed items in a batch, or produces duplicate business effects. A scenario is inconclusive if fixtures/source of truth or telemetry are insufficient to determine outcomes.

## 21. Common Mistakes

- Treating HTTP 2xx or gRPC OK as proof of valid data.
- Checking only that JSON parses without validating schemas/invariants.
- Merging missing, `null`, empty, and zero into one state.
- Using arbitrary defaults to mask missing required fields.
- Writing partial payloads to the database and overwriting good data.
- Skipping ID/tenant checks and accepting wrong-entity data.
- Failing to measure freshness, revisions, or replication lag.
- Assuming empty `items` is always valid or always an error.
- Checking only the response without reconciling the source of truth.
- Infinitely retrying a consistently malformed payload.
- Generating a new operation ID on retry, causing duplicate side effects.
- Monitoring only status codes and missing correctness failures.
- Failing to retain masked original responses and validation error codes for investigation.

## 22. Testing Checklist

- [ ] Contract clearly defines required/optional fields and missing/null/empty semantics.
- [ ] Schema version, data types, units, and value domains are validated.
- [ ] ID, tenant, uniqueness, relation, and state-transition invariants are verified.
- [ ] Freshness/revision/watermark has explicit limits and measurement sources.
- [ ] Tests cover HTTP/gRPC success with missing, stale, partial, and wrong-entity payloads.
- [ ] Positive tests exist with valid payloads.
- [ ] Validation occurs before committing or propagating data.
- [ ] Good data is not overwritten by incomplete or stale payloads.
- [ ] Partial batches are tracked per item.
- [ ] Retries, quarantine, and reconciliation have deadlines and idempotency.
- [ ] Source of truth is reconciled after tests.
- [ ] Metrics/logs/traces distinguish protocol success from data correctness.
- [ ] Secrets or sensitive data are excluded from evidence.
- [ ] Conclusions are evaluated against SLIs/SLOs and integrity hard gates.

A success response is only the starting point for verification, not a conclusion that the data is trustworthy. When contracts, schemas, invariants, freshness, and sources of truth are verified before commit, the application can detect incomplete or invalid payloads without turning them into valid business states. Testing must prove both the ability to reject bad data and the ability to recover, reconcile, and proceed accurately once the dependency returns valid data.
