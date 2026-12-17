# Aggregating Multiple Services and Determining Complete, Partial, or Failed Outcomes

An order overview screen needs data from three systems: **Order API** provides paginated orders, **Inventory API** provides stock levels, and **Payment API** provides payment capture status. Querying Order API returns two pages successfully and times out on the third page; Inventory returns `200 OK` with an empty list; Payment returns `503 Service Unavailable`. If the aggregator simply concatenates the received arrays and returns `200` with 17 records, users can mistakenly assume **that is the entire list** and make wrong business decisions.

The **Pagination and Aggregation** chapter belongs to the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module, where we design reliable HTTP clients from URIs, headers, methods, responses, and authentication to timeouts, retries, connection management, and testing abnormal networks. This lesson answers the question: **when aggregating data from multiple HTTP services, what evidence justifies marking the outcome complete, partial, or failed?** From there, we design contracts, service degradation policies, pagination loops, synchronous/reactive orchestration, bounded retries, and test suites for abnormal network scenarios.

> **Rule:** "Received some data" does not mean "received complete data"; "no data" does not mean "unknown whether data exists"; and HTTP `206 Partial Content` is not a generic status code for incomplete multi-service aggregation results.

In the examples, `*.example` domains, data, deadlines, and API names are hypothetical. Page limits, concurrency, and timeouts must follow the actual SLAs and contracts of each provider.

## 1. How Do Three Business-Layer States Differ from HTTP Statuses?

An aggregator may call three downstream dependencies yet return **a single HTTP response** to the caller. You must distinguish the state of each attempt, each data source, and the final overall outcome.

| Level | Example State | Interpretation |
| --- | --- | --- |
| HTTP attempt | `200`, `404`, `429`, `503`, timeout, TCP reset | What happened on **one** request to downstream |
| Page fetch | Valid page, malformed page, invalid cursor, page timeout | Whether one step in a pagination chain was verified |
| Source outcome | `COMPLETE`, `PARTIAL`, `FAILED` | Whether an individual source provided its entire required scope |
| Aggregate outcome | `COMPLETE`, `PARTIAL`, `FAILED` | Whether the result contract promised to the caller is satisfied |
| Data quality | Fresh, stale, inconsistent, unknown, duplicate/conflicted | Reliability of the data; **does not automatically mean** complete |

**Collecting all HTTP 200s is not enough to declare COMPLETE:** an API can return 200 on page 1 with 20 pages still remaining; a page can lack `nextCursor` or contain schema errors. Conversely, a source returning 200 with an empty list and an explicit end-of-pages signal is **COMPLETE with 0 records**, not FAILED.

### Definitions Used Throughout This Lesson

- **COMPLETE**: Every source/scope *promised* in the response was collected through a verified termination point, passed schema/identity/consistency checks, and has no undeclared gaps.
- **PARTIAL**: A **valid, contract-usable subset** of the result is present, while one or more promised sources, pages, or enrichments are missing. Gaps must be declared explicitly, and the caller must have agreed to consume partial results.
- **FAILED**: Unable to produce a result meeting the **mandatory minimum**, or integrity/authorization/consistency was violated; never turn scattered retrieved items into a successful result.

A request can have `0 records` and still be COMPLETE (genuinely empty valid list). A request can have `500 records` and still be FAILED (500 records from a set required for financial settlement while a critical source is missing).

## 2. "Completeness" Requires a Pre-Defined Scope

Without defining **the target collection scope**, you cannot know whether received data is sufficient. A business operation may have a contract such as:

```text
Operation: GET /v1/order-overview?shop=42&from=...&to=...
Sources in scope:
  Order       REQUIRED : all pages of the selected snapshot
  Inventory   OPTIONAL : current stock enrichment for each returned SKU
  Payment     REQUIRED : settled payment status for every returned order
Output is usable only if:
  - Order page chain terminates validly
  - Payment data is complete and matches Order IDs
  - No mandatory inconsistency/security error
  - Optional Inventory gaps are surfaced explicitly
Partial response allowed:
  - Yes, ONLY when Inventory is missing and core order/payment is valid
```

This is **an illustrative policy**. For an informational dashboard, Payment might be optional. For a financial settlement report, Payment might be required and partial results forbidden.

### Five Dimensions of Completeness

| Dimension | Question to Answer | Example Insufficiency |
| --- | --- | --- |
| Source coverage | Did every required source yield a valid result? | Payment timed out |
| Page coverage | Were all pages within the scope/snapshot traversed? | Orders stopped at page 1/3 |
| Entity coverage | Were all IDs needing join/enrichment checked? | 50 orders but payments received for only 48 |
| Point-in-time / version (consistency) | Do data share a snapshot or stay within allowed skew? | Yesterday's prices mixed with today's stock |
| Quality / authorization (validity) | Are parser, schema, identity, ACL, and record relations valid? | Returned record belongs to another tenant |

Total counts from response headers or payloads are **supporting evidence**, not a sole sufficient condition: total counts can be stale, shift between pages, or count under a different filter/timestamp. Nor does "traversed all pages" equate to "enriched all IDs."

### Empty Success and Unknown Outcome Must Be Distinct

```json
{
  "source": "inventory",
  "state": "COMPLETE",
  "items": [],
  "pagination": {"hasMore": false},
  "error": null
}
```

Completely different from:

```json
{
  "source": "inventory",
  "state": "FAILED",
  "items": [],
  "pagination": {"hasMore": null},
  "error": {"code": "UPSTREAM_TIMEOUT"}
}
```

**Never** replace `null/UNKNOWN` with `false` when `hasMore` is missing, or turn a source read failure into `List.of()`. Fake empties destroy the ability to detect missing data.

## 3. Designing Policies for REQUIRED, OPTIONAL, and Allowing PARTIAL

Not every dependency plays the same role. Declare roles **before making requests** in the operation config, rather than guessing after an upstream fails.

| Source | Example Role | If Source COMPLETE | If Source PARTIAL/FAILED |
| --- | --- | --- | --- |
| Order pages | REQUIRED | Establishes root ID set | Aggregate FAILED, because full order set is unknown |
| Payment statuses | REQUIRED | Joins payment status | Aggregate FAILED; never conclude "unpaid" |
| Inventory enrichment | OPTIONAL, in response contract | Provides SKU stock | Aggregate PARTIAL if core Order+Payment valid |
| Marketing recommendations | Best effort, **outside** completeness contract | May display | May be COMPLETE with `degraded=true` if policy places recommendations outside promised scope |

**One status axis is not enough for every product.** You can keep `outcome=COMPLETE|PARTIAL|FAILED` for the declared scope and add `degraded=true` or `freshness=STALE` independently. If Marketing is outside the promised scope, its failure need not make `outcome=PARTIAL`; however, ensure callers do not mistake missing recommendations for zero recommendations.

### Sample Decision Matrix

Assume `Order` and `Payment` are REQUIRED; `Inventory` is OPTIONAL yet declared in the response; partial is allowed.

| Order | Payment | Inventory | Aggregate | Reason |
| --- | --- | --- | --- | --- |
| COMPLETE | COMPLETE | COMPLETE | **COMPLETE** | Full promised data/coverage |
| COMPLETE (0 orders) | COMPLETE (0 matching payments) | COMPLETE | **COMPLETE** | Evidenced empty |
| COMPLETE | COMPLETE | FAILED | **PARTIAL** | Core complete, stock missing and declarable |
| COMPLETE | COMPLETE | PARTIAL | **PARTIAL** | Stock complete only for some SKUs |
| PARTIAL | COMPLETE | COMPLETE | **FAILED** | Required Order pages incomplete |
| COMPLETE | FAILED | COMPLETE | **FAILED** | Required payment data missing |
| FAILED | FAILED | COMPLETE | **FAILED** | No usable core |
| COMPLETE | COMPLETE | FAILED | **FAILED if partial forbidden** | Operation policy disallows degradation |
| COMPLETE | COMPLETE | COMPLETE but cross-tenant | **FAILED** | Security violation despite HTTP 200 |

A case where Order/Payment both complete with 0 items can be COMPLETE. A case where all sources time out and items are empty is FAILED. An optional source returning 404 may mean a legitimately non-existent resource, or API masking for security; **never automatically classify 404 as empty** unless defined in the contract.

### Operation-Level State Machine

```mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> COLLECTING: validate caller + dependency plan
    COLLECTING --> EVALUATING: all sources finished / budgets expired
    EVALUATING --> COMPLETE: all promised coverage verified
    EVALUATING --> PARTIAL: required scope valid; gaps declared; partial allowed
    EVALUATING --> FAILED: mandatory gap / invalid consistency / policy rejects partial
    COMPLETE --> [*]
    PARTIAL --> [*]
    FAILED --> [*]
```

Never "promote" a FAILED outcome to PARTIAL simply because a few records sit in memory; nor mark COMPLETE just because every `CompletableFuture` finished—some may have completed exceptionally.

## 4. Pagination Determines Per-Source Completeness

An HTTP API typically paginates using **offset/limit**, **cursor/token**, or sometimes next-links. Each proves end-of-data differently.

| Type | Example | Common Termination Condition | Risk |
| --- | --- | --- | --- |
| Offset/limit | `?offset=100&limit=50` | `hasMore=false` or contract-backed total/count | Inserts/deletes during traversal cause duplicates/skips |
| Page number | `?page=3&size=50` | `last=true` or verified total pages | New pages created mid-flight; total changes |
| Cursor/keyset | `?cursor=eyJ...` | `nextCursor=null` **with contract terminal signal** | Repeating/expired cursor or snapshot change |
| Link-based | `Link: <...>; rel="next"` | No remaining next link | SSRF if following absolute URL without host check |
| Snapshot token | `snapshotId=rev-...` | All pages share snapshot and valid EOF | Token expires or backend drops snapshot |
| Fan-out batch API | `POST /batch statuses` | All requested IDs have result/terminal status | Missing ID treated by client as "no data" |

**A page returning HTTP 200 does not mean the source is COMPLETE.** Verify schema, body, record counts, `nextCursor`, and expected coverage. If page 3 times out after two valid pages, the source is typically PARTIAL, not COMPLETE. The aggregate may be FAILED if that source is REQUIRED.

### Distinguishing Empty Pages from End of Pages

Some APIs allow `items=[]` with `hasMore=true` due to filtering, with data appearing on subsequent pages. With such providers, **do not** stop solely because a page is empty. Conversely, if the contract states an empty page is terminal, follow the contract.

Conditions to check:

- `hasMore=false` while `nextCursor` is still present: treat as protocol inconsistency unless permitted by contract.
- `hasMore=true` while `nextCursor=null`: cannot continue → PARTIAL/FAILED.
- `nextCursor` repeats or loops back to an older cursor: block **cursor loops**.
- `items=null` when the contract requires an array: schema error; **do not** treat as an empty array.
- Reached `maxPages` / `maxItems` while upstream still reports more pages: **truncated by policy**, not COMPLETE.
- Server returns records outside the requested account/filter: INVALID/FAILED, even if pagination metadata looks valid.
- Final page returns `hasMore=false` while `totalCount` differs from record count: understand `totalCount` semantics and snapshot rules before declaring a conflict.

### Cursor Loop Invariants

```text
pageSize within [1, configuredMax]
requestedCursor occurs only once in seenCursors
pagesRead <= maxPages
itemsRead <= maxItems
each page: successful HTTP + valid schema + correct account/filter
all pages: same snapshot if contract requires
terminal: explicit end-of-pages signal
on any uncertainty: preserve partial coverage/reason; never silently COMPLETE
```

With offset pagination on mutating data, a chain can terminate "cleanly" yet **not represent a consistent snapshot**. Choose an appropriate consistency criterion instead of assuming `hasMore=false` proves zero omissions.

## 5. Snapshot Consistency, Duplicates, and Multi-Source Joins

When Order, Payment, and Inventory update independently, results can exhibit different consistency levels:

- **Strong snapshot**: shared revision/snapshot ID maintained by the provider; coverage can be proven against the snapshot.
- **Bounded staleness**: each source has an `asOf` timestamp, and skew stays within an agreed business threshold.
- **Best-effort live view**: each source fetched at different times; suitable only for informational dashboards and **must be disclosed** as not a consistent reconciliation report.
- **Unknown time**: source lacks timestamps/versions; never claim "all as of 10:00" just because the aggregator started at 10:00.

```text
Order snapshot:    2026-12-11T09:00:00Z (orders 101,102)
Payment snapshot:  2026-12-11T08:58:00Z (payments for 101 only)
Inventory live:    2026-12-11T09:02:00Z (stock changed)
```

If an operation requires ledger-grade consistency, missing payment for 102 can have several causes: genuinely unpaid, source lag, incomplete batch lookup, or API timeout. Never fill in `"paymentStatus":"UNPAID"` to hide an **UNKNOWN** value.

### Joins and Record Coverage

Suppose Order API returns 50 order IDs, and you call Payment batch API with those 50 IDs:

| Payment Response | Safe Conclusion |
| --- | --- |
| Returns 50 results, each ID valid and matching account | Batch coverage complete |
| Returns 48 results, 2 IDs missing with no status | Incomplete/UNKNOWN for those 2 IDs |
| Returns 48 results + 2 IDs with explicit `NOT_FOUND` per contract | Complete *lookup*, if `NOT_FOUND` is allowed and well-defined |
| Returns 50 results but duplicates ID 42, missing ID 43 | Incomplete/invalid; do not just count 50 |
| Returns 51 results including unrequested ID from another tenant | Security/protocol violation; FAILED |
| Returns 200 with invalid JSON schema | FAILED or invalid source; not COMPLETE |
| Returns 202 async job still running | PENDING; do not treat as final data |

**ID-level coverage** requires a `Set<ID>` to compare expected IDs against actually resolved IDs, not just comparing counts. Duplicate handling must also follow contract: it may be an idempotent event duplicate or a data error; never silently overwrite.

### Ordering/Sorting During Merge

- For ordered pagination, pick a **stable sort key and tie-breaker** (e.g., `createdAt DESC, orderId DESC`), or use provider-issued cursors.
- Deduplicate by ID only if IDs truly have the declared global/account scope; ID 100 from CRM A is not ID 100 from CRM B.
- When merging records across sources, use **namespaced keys** `(provider, account, entityType, entityId)` and explicit conflict rules.
- Never let HTTP future completion order dictate output order; sort/merge deterministically.
- Under eventual consistency, records can differ across points in time; true snapshots require provider-supported mechanisms, not just retrying until arrays "look full."

A plausible count does not replace proof of coverage or a snapshot. If the business does not require strong consistency, explicitly return `consistency="BEST_EFFORT"` and per-source `asOf` timestamps so callers know the certainty level.

## 6. API Contract: Representing COMPLETE, PARTIAL, and FAILED Without Ambiguity

Do not make an `items` array the sole field and hope clients guess completeness. An aggregation contract needs an **explicit outcome**, per-source provenance/coverage, reasons for missing parts, and usability criteria.

### COMPLETE Example

```json
{
  "operationId": "overview-42-20261211-001",
  "outcome": "COMPLETE",
  "usable": true,
  "consistency": {
    "mode": "BOUNDED_STALENESS",
    "maxLagSeconds": 120
  },
  "items": [
    {
      "orderId": "ORD-101",
      "payment": {"state": "SETTLED"},
      "inventory": {"state": "AVAILABLE", "quantity": 12}
    }
  ],
  "coverage": {
    "requiredSourcesComplete": true,
    "sources": [
      {
        "name": "orders",
        "state": "COMPLETE",
        "pagesFetched": 3,
        "terminalReached": true,
        "snapshotId": "orders-r41"
      },
      {
        "name": "payments",
        "state": "COMPLETE",
        "requestedIds": 1,
        "resolvedIds": 1
      },
      {
        "name": "inventory",
        "state": "COMPLETE",
        "requestedIds": 1,
        "resolvedIds": 1
      }
    ],
    "missing": []
  }
}
```

If all sources finish and there are no orders, `items=[]` with `outcome=COMPLETE` is valid. What matters is proof that **no objects matched the filter**, not an empty list caused by failed requests.

### PARTIAL Example

```json
{
  "operationId": "overview-42-20261211-002",
  "outcome": "PARTIAL",
  "usable": true,
  "items": [
    {
      "orderId": "ORD-101",
      "payment": {"state": "SETTLED"},
      "inventory": {"state": "UNKNOWN", "quantity": null}
    }
  ],
  "coverage": {
    "requiredSourcesComplete": true,
    "sources": [
      {"name": "orders", "state": "COMPLETE", "pagesFetched": 3},
      {"name": "payments", "state": "COMPLETE", "resolvedIds": 1},
      {
        "name": "inventory",
        "state": "FAILED",
        "resolvedIds": 0,
        "errorCode": "UPSTREAM_TIMEOUT",
        "retryable": true
      }
    ],
    "missing": [
      {
        "source": "inventory",
        "kind": "ENRICHMENT",
        "reason": "UPSTREAM_TIMEOUT"
      }
    ]
  }
}
```

`UNKNOWN` is **an intentional state**, not `IN_STOCK=false` or `quantity=0`. For some clients, the `outcome` and `coverage` fields are mandatory; legacy consumers that do not understand partial responses **must not** be silently served partial data as complete.

### FAILED Example

If Order API cannot verify full page reads or Payment API fails (both REQUIRED), the contract can return an HTTP error formatted as Problem Details:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json
Cache-Control: no-store
```

```json
{
  "type": "https://errors.example/problems/aggregation-unavailable",
  "title": "Required upstream data could not be completed",
  "status": 504,
  "detail": "The order overview could not be completed within its deadline.",
  "instance": "/operations/overview-42-20261211-003",
  "outcome": "FAILED",
  "failureCode": "REQUIRED_SOURCE_TIMEOUT",
  "failedSources": ["orders"],
  "retryable": true
}
```

RFC 9457 allows extension members such as `outcome`, `failureCode`, and `failedSources`; these are **application contract fields**, not built-in RFC defaults. Never leak upstream response bodies, tokens, private URLs, or stack traces in `detail`.

If you want to expose diagnostic data collected even in a FAILED outcome, separate it from business decision fields: a failure payload should not present "balance 0" or "zero orders" as an unproven fact.

### Required Metadata When Pages Are Missing

For paginated sources, record:

```json
{
  "name": "orders",
  "state": "PARTIAL",
  "pagesFetched": 2,
  "recordsValidated": 100,
  "terminalReached": false,
  "missing": {
    "kind": "REMAINING_PAGES_UNKNOWN",
    "reason": "PAGE_TIMEOUT",
    "pageNumber": 3
  }
}
```

Do not expose raw cursors if they act as opaque credentials or contain tenant IDs. Keep cursors internally in encrypted storage with TTL, while exposing only error codes, protected cursor references, or an operation ID to callers.

## 7. Choosing the Right HTTP Status: `206` Is Not "Partial Aggregation"

HTTP status codes have **protocol-bound meanings**; do not pick whichever status name sounds closest to your business case.

| HTTP Status | Standard HTTP Meaning | Use in an Aggregator |
| --- | --- | --- |
| `200 OK` | Request succeeded | COMPLETE; optionally PARTIAL **if explicitly allowed by contract**, with body stating outcome and missing parts |
| `206 Partial Content` | **HTTP Range** partially fulfilled for a selected representation | **Do not use** just because one downstream service is missing |
| `207 Multi-Status` | Defined in WebDAV for multiple response statuses | Not a default code for every fan-out; use only if explicitly defined by API contract and supported by clients |
| `202 Accepted` | Request accepted for processing, not yet finished | When aggregation runs asynchronously with a status/operation URL; **PENDING**, not final PARTIAL |
| `400/422` | Invalid/unprocessable caller request | Caller params/filters/budgets violate contract, not downstream timeout |
| `401/403` | Caller authentication/authorization failure | Do not mask auth failures with cache or incomplete lists |
| `502 Bad Gateway` | Gateway received an invalid response from upstream | Downstream payload/protocol error prevents fulfilling contract |
| `503 Service Unavailable` | Service temporarily unable to handle request | Aggregate unavailable due to overload/bulkhead/dependency policy |
| `504 Gateway Timeout` | Gateway/proxy did not receive timely response from required upstream | Required upstream exceeded deadline when gateway role applies |
| `500 Internal Server Error` | Unexpected error in the aggregator itself | Internal bug/invariant violation, not simply "fewer numbers" |

Per RFC 9110, `206` indicates fulfilling a **Range request** with `Content-Range`/partial representation semantics, not "2 out of 3 microservices succeeded." `207` comes from WebDAV (RFC 4918); if a custom API chooses it, document its semantics clearly rather than assuming generic HTTP clients understand it.

### Should HTTP 200 Be Returned for PARTIAL?

Yes, **if the API contract and callers are explicitly designed to consume degraded data**, such as an informational dashboard. In that case:

- `outcome="PARTIAL"` must be mandatory, not optional.
- `coverage.missing` must explain which sources, pages, or fields are UNKNOWN.
- `usable=true` only when the business threshold is met.
- Include `generatedAt`, `asOf`, consistency level, and error codes.
- Consider `Cache-Control: no-store` or a dedicated caching policy for partial responses.
- Callers must display warnings and never convert PARTIAL into COMPLETE in another adapter layer.

If the caller requires **all-or-nothing** (payments, settlement, authorization grants), a failed required source must return an appropriate error HTTP status instead of 200 partial. Choosing the HTTP status for an aggregation failure is a **gateway/domain policy**, not mechanically derived solely from a downstream status.

### Pending Is Not Partial

For long-running work, you can return:

```http
HTTP/1.1 202 Accepted
Location: /v1/aggregation-jobs/agg-42
Retry-After: 5
```

The caller polls job status afterward. `202` does not guarantee the job will eventually succeed, nor is it a way to disguise a timeout as "partial results."

## 8. Deadlines, Fan-Out, Bulkheads, and Retry Budgets

An aggregation calls N services; if each retries 5 times with a 10-second timeout, a caller request can stall indefinitely or trigger a traffic burst. Establish **a logical operation budget** upfront.

Example:

```text
End-to-end SLA from ingress to response: 5.0 s
  - Authorization + input validation: 0.2 s
  - Max usable HTTP fan-out window:   4.3 s
  - Merge/validate/serialize budget:  0.5 s

Per-dependency attempt budgets (running in parallel, not summed sequentially):
  - Order:     max 3.2 s total (including pages + retries)
  - Payment:   max 2.5 s total
  - Inventory: max 1.8 s total (optional)
No source may exceed remaining global deadline.
```

Deadlines here are illustrative and must reflect real SLOs and latencies. Total wall-clock time is not the sum of parallel dependencies, yet time must still be reserved for merging and serialization.

### Layered Timeout Contract

| Budget | What It Bounds |
| --- | --- |
| Pool acquire timeout | Infinite waiting for a connection slot |
| Connect/TLS timeout | Hung TCP/SSL handshake |
| Response headers/first byte | Unresponsive upstream |
| Read-progress/idle | Stalled response body stream |
| Body-size/decode cap | Huge payloads / decompression bombs |
| Per-attempt timeout | Single HTTP attempt exceeding budget |
| Source deadline | Total pages, retries, and backoff for one source |
| **Global operation deadline** | Entire fan-out, merge, and response serialization |
| Concurrency/bulkhead | Too many concurrent HTTP calls/threads/buffers |

All retries and backoff must use **remaining time**, never resetting the deadline per page. In Java, use `System.nanoTime()` for monotonic elapsed tracking in orchestration (do not serialize `nanoTime` as a wall-clock timestamp), and `Instant` for response metadata. Never let an optional Inventory timeout drag a request whose core Order+Payment is ready past the SLA.

### Bounded Fan-Out, Not Unbounded Fire-and-Forget

```mermaid
flowchart TD
    A["Input validation + tenant authorization"] --> B["Build immutable aggregation plan"]
    B --> C["Global deadline + concurrency limiter"]
    C --> D["Order pages (required)"]
    C --> E["Payment lookup (required)"]
    C --> F["Inventory enrichment (optional)"]
    D --> G["Source reports: coverage, errors, snapshots"]
    E --> G
    F --> G
    G --> H["Check business invariants + reduce outcome"]
    H --> I{"COMPLETE / PARTIAL / FAILED"}
    I --> J["Serialize stable API contract"]
```

This diagram simplifies dependency order: in practice, Payment lookup may **depend on IDs returned by Order**, so Payment cannot fan out until IDs are known. You can run Inventory and Payment **in parallel once Order IDs are obtained**, or batch per validated page if allowed by business rules.

### Situational Retries

- Bounded retries can usually apply to transient transport errors and `429`/`502`/`503`/`504` **if** allowed by dependency contract and deadline.
- Do not blindly retry `400`, `401`, `403`, `invalid_scope`, invalid JSON schemas, or cursor loops.
- If a page fails, retry **the exact same page/cursor of the same snapshot**, never skipping ahead to another page just to "get more records."
- Pure-read GET requests are typically HTTP-idempotent, though queries can still incur logs/costs; enforce an attempt budget.
- If aggregation invokes a side-effecting POST to create an export or charge, **never** blindly retry on lost responses; use idempotency keys or operation lookup first.
- If an optional source exhausts its budget, record `UPSTREAM_TIMEOUT` and transition to PARTIAL policy when eligible—**do not** leave background futures running indefinitely.

**Cancelling** a publisher/future must actually release response bodies, pooled buffers, and HTTP connections. If a required source fails fast, policy may cancel remaining sources to save resources, or wait briefly for diagnostics—never exceeding the global budget.

## 9. Evidence-Based Outcome Decision Workflow

A strict workflow passes through these steps:

1. **Preflight:** authorize tenant/provider/account, validate filter/page size/sort, select REQUIRED/OPTIONAL policies and required consistency.
2. **Plan:** define in-scope sources, per-source snapshot/cursor strategy, data contract, `maxPages`/`maxItems`/`maxBytes`, and deadline.
3. **Fetch:** invoke each source with isolated timeout, retry, bulkhead, and auth context; retain page-level metadata instead of only collecting `List<T>`.
4. **Validate:** verify HTTP status, schema, account scope, records, cursor, snapshot, and expected ID coverage.
5. **Record outcomes:** every source must produce a final state, verified page count, terminal evidence, missing reason, and retryable flag.
6. **Join:** merge deterministically by domain key, detecting duplicate/conflicting records; never hide UNKNOWN behind default values.
7. **Reduce:** apply required/optional policies and minimum useful coverage rules.
8. **Respond:** return COMPLETE/PARTIAL/FAILED with corresponding metadata, without leaking raw upstream bodies/tokens/cursors.
9. **Observe:** emit metrics, trace spans, retry counters, quality flags, and contract revision.
10. **Cleanup:** cancel timeout tasks, close responses, release buffers/permits, and finalize checkpoints/temporary state.

```text
IF any authorization/tenant/integrity violation:
    FAILED
ELSE IF any REQUIRED source lacks verified complete coverage:
    FAILED
ELSE IF fewer sources than minimum successful coverage:
    FAILED
ELSE IF all promised sources completed and consistency policy passed:
    COMPLETE
ELSE IF partial permitted AND gaps explicitly accounted for:
    PARTIAL
ELSE:
    FAILED
```

### Error Classification by Recovery Capability

| Failure Kind | Retryable? | Eligible for Partial? |
| --- | --- | --- |
| Optional inventory timeout | Yes, bounded | Yes if required core is complete |
| Required payment timeout | Yes, bounded | **No** under the example policy |
| Optional source cursor loop | No blind retries | Possibly PARTIAL if isolated and received data is trustworthy |
| Invalid JSON schema | Usually no | Only per optional-source policy; discard corrupt records |
| Tenant ID mismatch | No | **No**; security failure for whole operation |
| 200 with empty list and valid EOF | No retry needed | COMPLETE for that source |
| 404 on optional lookup | Per contract | Possibly COMPLETE if valid explicit `NOT_FOUND`; do not guess |
| Total count changes across pages | Per consistency model | Cannot be COMPLETE if snapshot invariant broken |
| Global deadline expires before required sources finish | No time left | FAILED |
| All required sources complete, optional data stale past budget | Refreshable | PARTIAL/FAILED per pre-defined freshness policy |

## 10. Pure Java Outcome Classifier: Decoupled from HTTP Status

To avoid scattering logic across HTTP callbacks, normalize into a **SourceReport** and pass into a policy reducer. The Java 17+ example below decouples **completeness** from record counts.

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

enum Outcome { COMPLETE, PARTIAL, FAILED }

record SourcePolicy(String id, boolean required) {}

record SourceReport(
        String id,
        Outcome state,
        boolean completionProven,
        boolean securityOrIntegrityViolation,
        int completedPages,
        List<String> missingReasonCodes) {

    SourceReport {
        Objects.requireNonNull(id);
        Objects.requireNonNull(state);
        missingReasonCodes = List.copyOf(missingReasonCodes);
        if (completedPages < 0) {
            throw new IllegalArgumentException("Negative page count");
        }
    }
}

record AggregateDecision(
        Outcome outcome,
        List<SourceReport> evidence) {}

final class AggregationReducer {
    static AggregateDecision decide(
            Map<String, SourcePolicy> planned,
            List<SourceReport> reports,
            boolean partialAllowed,
            int minimumCompleteSources) {

        if (planned.isEmpty() || minimumCompleteSources < 1
                || minimumCompleteSources > planned.size()) {
            throw new IllegalArgumentException("Invalid aggregation plan");
        }

        Map<String, SourceReport> observed = new HashMap<>();
        for (SourceReport report : reports) {
            if (!planned.containsKey(report.id())
                    || observed.putIfAbsent(report.id(), report) != null) {
                // Unknown/duplicate source = inconsistent evidence.
                return new AggregateDecision(Outcome.FAILED,
                        List.copyOf(reports));
            }
        }

        if (observed.size() != planned.size()) {
            // In practice, record FAILED reports for uncalled sources.
            return new AggregateDecision(Outcome.FAILED,
                    List.copyOf(reports));
        }

        int complete = 0;
        boolean anyIncomplete = false;

        for (SourcePolicy policy : planned.values()) {
            SourceReport report = observed.get(policy.id());

            if (report.securityOrIntegrityViolation()) {
                return new AggregateDecision(
                        Outcome.FAILED, List.copyOf(reports));
            }

            boolean sourceComplete = report.state() == Outcome.COMPLETE
                    && report.completionProven();

            if (report.state() == Outcome.COMPLETE
                    && !report.completionProven()) {
                // Record claims COMPLETE without terminal proof.
                return new AggregateDecision(
                        Outcome.FAILED, List.copyOf(reports));
            }

            if (sourceComplete) {
                complete++;
            } else {
                anyIncomplete = true;
                if (policy.required()) {
                    return new AggregateDecision(
                            Outcome.FAILED, List.copyOf(reports));
                }
            }
        }

        if (complete < minimumCompleteSources) {
            return new AggregateDecision(
                    Outcome.FAILED, List.copyOf(reports));
        }
        if (!anyIncomplete) {
            return new AggregateDecision(
                    Outcome.COMPLETE, List.copyOf(reports));
        }
        return new AggregateDecision(
                partialAllowed ? Outcome.PARTIAL : Outcome.FAILED,
                List.copyOf(reports));
    }
}
```

Usage:

```java
var policy = Map.of(
        "orders", new SourcePolicy("orders", true),
        "payments", new SourcePolicy("payments", true),
        "inventory", new SourcePolicy("inventory", false));

var evidence = List.of(
        new SourceReport("orders", Outcome.COMPLETE,
                true, false, 3, List.of()),
        new SourceReport("payments", Outcome.COMPLETE,
                true, false, 1, List.of()),
        new SourceReport("inventory", Outcome.FAILED,
                false, false, 0, List.of("UPSTREAM_TIMEOUT")));

AggregateDecision result =
        AggregationReducer.decide(policy, evidence, true, 2);

// result.outcome() == Outcome.PARTIAL
```

**Sample limitations:** `completionProven` is produced by the fetch/validation layer, not a boolean arbitrarily set by an HTTP client after a 200 response. The sample reducer does not yet check snapshot lag, requested ID coverage, duplicate domain keys, or whether data is truly usable; those conditions must be **validated beforehand** and translated into appropriate FAILED/violation reports. `minimumCompleteSources` is an operation policy (2 here), not an arbitrary "majority" threshold.

In real data, `SourceReport` should include typed error codes, a safe trace reference, `pagesFetched`, expected/covered IDs, snapshot/`asOf`, `nextCursorStoredInternally`, and consumed budget. Never log full cursors if they contain sensitive data.

## 11. JDK `HttpClient`: Bounded Page Reads, Never Treating `200` as Enough

With Java 17+, `HttpClient` handles transport, TLS, HTTP/2, request timeouts, and connection reuse; **checking schema, cursors, and completeness** remains the application's responsibility. Example uses Jackson 2.x (requires a dependency and version supporting Java records).

```java
import java.util.List;

record OrderDto(String id, String accountId) {}

record OrdersPage(
        List<OrderDto> items,
        Boolean hasMore,
        String nextCursor,
        String snapshotId) {}
```

Create a shared client per approved provider origin rather than a new client/connection pool per page:

```java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient transport = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
```

A page fetcher with a **byte cap before materializing JSON**:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Locale;

final class JdkOrdersPageFetcher {
    private static final int MAX_JSON_BYTES = 1024 * 1024;
    private final HttpClient http;
    private final ObjectMapper json;

    JdkOrdersPageFetcher(HttpClient http, ObjectMapper json) {
        this.http = http;
        this.json = json;
    }

    OrdersPage fetch(String cursor, int pageSize)
            throws IOException, InterruptedException {

        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("Unsafe page size");
        }

        // Fixed host/path approved by the application.
        // Opaque cursor is placed only in an encoded query parameter.
        String query = "limit=" + pageSize +
                (cursor == null ? "" : "&cursor=" + URLEncoder.encode(
                        cursor, StandardCharsets.UTF_8));
        URI uri = URI.create(
                "https://orders.partner.example/v1/orders?" + query);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .GET()
                .header("Accept", "application/json")
                .header("Accept-Encoding", "identity")
                .timeout(Duration.ofSeconds(3))
                .build();

        HttpResponse<InputStream> response = http.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                throw new IOException("Upstream page status: "
                        + response.statusCode());
            }

            String contentType = response.headers()
                    .firstValue("Content-Type").orElse("")
                    .toLowerCase(Locale.ROOT);
            if (!contentType.startsWith("application/json")) {
                throw new IOException("Unexpected page content type");
            }

            String coding = response.headers()
                    .firstValue("Content-Encoding")
                    .orElse("identity");
            if (!coding.equalsIgnoreCase("identity")) {
                throw new IOException("Unsupported content encoding");
            }

            long announced = response.headers()
                    .firstValueAsLong("Content-Length").orElse(-1L);
            if (announced > MAX_JSON_BYTES) {
                throw new IOException("Page Content-Length too large");
            }

            byte[] boundedBody = readLimited(body, MAX_JSON_BYTES);
            OrdersPage page =
                    json.readValue(boundedBody, OrdersPage.class);

            if (page == null || page.items() == null
                    || page.hasMore() == null) {
                throw new IOException("Invalid pagination schema");
            }
            if (page.hasMore() &&
                    (page.nextCursor() == null
                     || page.nextCursor().isBlank())) {
                throw new IOException("Missing next cursor");
            }
            return page;
        }
    }

    private static byte[] readLimited(InputStream input, int maxBytes)
            throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buffer = new byte[8192];
        int n;
        while ((n = input.read(buffer)) != -1) {
            if (n > maxBytes - out.size()) {
                throw new IOException("Page body exceeds byte quota");
            }
            out.write(buffer, 0, n);
        }
        return out.toByteArray();
    }
}
```

**This is only one page fetch step**, not a COMPLETE source. The layer above must keep calling while `hasMore=true`, check cursor loops/snapshots/accounts, and finally verify termination. A JSON page failing schema or account-mismatch checks must not be turned into an "empty page."

Timeout scope: `HttpRequest.timeout` with `BodyHandlers.ofInputStream()` must not be treated as an absolute deadline covering all application time spent reading `InputStream`; the orchestration layer needs a deadline/source budget and tested cancel/close handling. Furthermore, `Content-Length` only allows early rejection; `readLimited` counts actual bytes. A proxy or transport may decompress transparently, so verify whether the counter measures encoded or decoded bytes.

### Separating Status, Transport, and Protocol Errors

An `IOException` from flaky networking can be retried short-term; an `IOException` from invalid JSON/schema should not be retried like a connection error. The snippet uses `IOException` for brevity, while production should use distinct error types: `UPSTREAM_TRANSPORT`, `UPSTREAM_RATE_LIMITED`, `UPSTREAM_SCHEMA_INVALID`, `PAGINATION_CURSOR_INVALID`, and `SOURCE_AUTHORIZATION_DENIED`. Never build policies solely on exception message strings.

## 12. Spring `RestClient`: Collecting the Full Page Chain and Recording Gaps

With Spring Framework 6.1+ `RestClient`, you can separate **fetch page** from **collect pages**. The example below catches only transient transport and server errors to produce PARTIAL/FAILED at the source level; account/snapshot/cursor errors remain **protocol/security failures** and must force the aggregate to FAILED.

```java
import java.util.List;

record OrdersCollection(
        Outcome state,
        List<OrderDto> verifiedOrders,
        int verifiedPages,
        boolean terminalReached,
        String snapshotId,
        String missingReason) {

    OrdersCollection {
        verifiedOrders = List.copyOf(verifiedOrders);
    }
}
```

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;

final class SpringOrdersCollector {
    private static final int PAGE_SIZE = 100;
    private static final int MAX_PAGES = 10;
    private static final int MAX_ITEMS = 900;

    private final RestClient ordersClient;

    SpringOrdersCollector(RestClient ordersClient) {
        // RestClient has fixed baseUrl, TLS, timeouts, pool, and token
        // bound to the right provider/account. Never accept arbitrary absolute URLs.
        this.ordersClient = ordersClient;
    }

    OrdersCollection collect(String approvedAccountId) {
        List<OrderDto> verified = new ArrayList<>();
        Set<String> ids = new HashSet<>();
        Set<String> requestedCursors = new HashSet<>();
        String cursor = null;
        String snapshot = null;
        int pages = 0;

        for (int i = 0; i < MAX_PAGES; i++) {
            String requestCursor = cursor;

            if (requestCursor != null
                    && !requestedCursors.add(requestCursor)) {
                throw new IllegalStateException(
                        "Pagination cursor loop detected");
            }

            OrdersPage page;
            try {
                page = ordersClient.get()
                        .uri(builder -> {
                            var b = builder.path("/v1/orders")
                                    .queryParam("limit", PAGE_SIZE)
                                    .queryParam("account",
                                            approvedAccountId);
                            if (requestCursor != null) {
                                b.queryParam("cursor", requestCursor);
                            }
                            return b.build();
                        })
                        .retrieve()
                        .body(OrdersPage.class);
            } catch (ResourceAccessException
                    | HttpServerErrorException transientFailure) {

                return new OrdersCollection(
                        pages > 0 ? Outcome.PARTIAL : Outcome.FAILED,
                        verified, pages, false, snapshot,
                        "UPSTREAM_TRANSIENT_ERROR");
            }

            if (page == null || page.items() == null
                    || page.hasMore() == null
                    || page.snapshotId() == null) {
                throw new IllegalStateException(
                        "Invalid upstream page schema");
            }

            if (snapshot == null) {
                snapshot = page.snapshotId();
            } else if (!snapshot.equals(page.snapshotId())) {
                throw new IllegalStateException(
                        "Snapshot changed during pagination");
            }

            if (page.items().size() > MAX_ITEMS - verified.size()) {
                return new OrdersCollection(Outcome.PARTIAL,
                        verified, pages, false, snapshot,
                        "ITEM_BUDGET_EXCEEDED");
            }

            for (OrderDto order : page.items()) {
                if (order == null || order.id() == null
                        || !approvedAccountId.equals(order.accountId())) {
                    throw new SecurityException(
                            "Unexpected account in upstream record");
                }
                if (!ids.add(order.id())) {
                    throw new IllegalStateException(
                            "Duplicate order ID across pages");
                }
                verified.add(order);
            }

            pages++;

            if (!page.hasMore()) {
                if (page.nextCursor() != null
                        && !page.nextCursor().isBlank()) {
                    throw new IllegalStateException(
                            "Contradictory terminal cursor");
                }
                return new OrdersCollection(
                        Outcome.COMPLETE, verified, pages, true,
                        snapshot, null);
            }

            if (page.nextCursor() == null
                    || page.nextCursor().isBlank()) {
                throw new IllegalStateException(
                        "Missing cursor despite hasMore=true");
            }
            cursor = page.nextCursor();
        }

        return new OrdersCollection(
                Outcome.PARTIAL, verified, pages, false, snapshot,
                "PAGE_BUDGET_EXCEEDED");
    }
}
```

**Reading the result:** `OrdersCollection.state()==PARTIAL` when at least one valid page arrived before a network failure or hitting `maxPages`; if Order is REQUIRED, the reducer in Section 10 will **reject the entire aggregation**, rather than presenting the already-fetched rows as all orders.

The example also includes an important production safeguard: **`maxItems` must be checked before/while adding records** in case the API returns a page exceeding the cap. Here it returns PARTIAL before adding the page that would exceed the budget. If the API still has data on the next page, never assume the source is COMPLETE simply because `maxPages` was reached.

### Never Catch Every Exception to "Return Whatever Data Was Gathered"

The code catches only `ResourceAccessException` and `HttpServerErrorException` to capture transient failures. `401/403`, invalid schemas, tenant mismatches, duplicate IDs, cursor loops, or snapshot inconsistencies **must never be silently downgraded** to PARTIAL. Providers may treat `429` as retryable, which should be caught and classified separately per policy and `Retry-After`; the snippet does not attempt to cover the full status taxonomy.

Only after collecting Order IDs should you call the Payment batch API. If Payment misses any required ID without an explicit contract-defined terminal state, the `Payment SourceReport` must be INCOMPLETE/FAILED—never fill in `UNPAID`.

### Timeouts and Connection Reuse in Spring

`RestClient` should use an appropriate request factory with JDK/Apache HttpClient transport, configured with connect/read/pool timeouts and an **absolute source/global deadline**. Reading pages sequentially means 10 requests × 3 seconds can exceed caller SLA unless total time is bounded; the snippet focuses on the loop/validator and must be wrapped with budgets, cancellation, and retry strategies in production. Reuse clients/pools per dependency; never create a `RestClient` per page.

## 13. Spring `WebClient`: Converting Each Source to an Outcome Before Merging

With Reactor, `Mono.zip(a, b, c)` **does not natively support partial results**: if one source errors, zip typically errors and cancels the other sources; if one source completes empty (`Mono.empty()`), zip can also complete empty. `Mono.zipDelayError` defers errors, yet ultimately terminates with an error instead of returning an `AggregateDecision` with coverage.

The safe way to support a PARTIAL aggregation contract is to **materialize each source into a non-empty `Mono<SourceReport>` without turning expected errors into pipeline fatals**, and then zip/merge. Abnormal security/integrity errors must be classified as **FAILED for the whole operation**, never swallowed into defaults.

### Fan-Out Code Sample with Budgets

```java
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeoutException;

import org.springframework.web.reactive.function.client.WebClientRequestException;
import reactor.core.publisher.Mono;

interface SourceService {
    Mono<SourceReport> orders();     // Includes full page verification.
    Mono<SourceReport> payments();   // Includes ID-level coverage.
    Mono<SourceReport> inventory();  // Optional enrichment.
}

final class ReactiveAggregator {
    private final SourceService sources;

    ReactiveAggregator(SourceService sources) {
        this.sources = sources;
    }

    static SourceReport timedOut(String name) {
        return new SourceReport(name, Outcome.FAILED,
                false, false, 0, List.of("UPSTREAM_TIMEOUT"));
    }

    static SourceReport transportFailed(String name) {
        return new SourceReport(name, Outcome.FAILED,
                false, false, 0, List.of("UPSTREAM_TRANSPORT"));
    }

    Mono<AggregateDecision> aggregate() {
        // Budgets smaller than global deadline to reserve time for merge.
        Mono<SourceReport> order = sources.orders()
                .timeout(Duration.ofMillis(2800))
                .onErrorResume(TimeoutException.class,
                        ex -> Mono.just(timedOut("orders")))
                .onErrorResume(WebClientRequestException.class,
                        ex -> Mono.just(transportFailed("orders")))
                .defaultIfEmpty(transportFailed("orders"));

        Mono<SourceReport> payment = sources.payments()
                .timeout(Duration.ofMillis(2400))
                .onErrorResume(TimeoutException.class,
                        ex -> Mono.just(timedOut("payments")))
                .onErrorResume(WebClientRequestException.class,
                        ex -> Mono.just(transportFailed("payments")))
                .defaultIfEmpty(transportFailed("payments"));

        Mono<SourceReport> stock = sources.inventory()
                .timeout(Duration.ofMillis(1800))
                .onErrorResume(TimeoutException.class,
                        ex -> Mono.just(timedOut("inventory")))
                .onErrorResume(WebClientRequestException.class,
                        ex -> Mono.just(transportFailed("inventory")))
                .defaultIfEmpty(transportFailed("inventory"));

        Map<String, SourcePolicy> plan = Map.of(
                "orders", new SourcePolicy("orders", true),
                "payments", new SourcePolicy("payments", true),
                "inventory", new SourcePolicy("inventory", false));

        return Mono.zip(order, payment, stock)
                .map(tuple -> AggregationReducer.decide(plan,
                        List.of(tuple.getT1(), tuple.getT2(),
                                tuple.getT3()),
                        true, 2))
                // Final guard; if global timeout fires before all
                // SourceReports finish, never fabricate PARTIAL.
                .timeout(Duration.ofSeconds(4));
    }
}
```

**Dependency-order warning:** The sample only illustrates coordinating three **independent** publishers. If Payments/Inventory need Order IDs, never call them concurrently before knowing the IDs. Instead:

```java
// Reactive pseudocode: Order completeness must be proven first.
ordersService.fetchComplete()
    .flatMap(orders ->
        Mono.zip(
            paymentService.lookupAll(orders.orderIds()),
            inventoryService.lookupAll(orders.skuIds())
        )
        .map(pair -> evaluateCoverageAndJoin(orders, pair))
    );
```

The second snippet is **pseudocode**, not fully declared Java. The idea is fanning out **after** obtaining the authoritative key set for coverage checks. If Order FAILS, do not dispatch Payment/Inventory calls with untrusted IDs.

### Common Reactor Pitfalls

1. If a source actually emits `Mono.empty()` because downstream returned 204/empty, **do not** silently treat the source as COMPLETE with an empty list. Convert it to a meaningful contract outcome, or FAILED when a body is required.
2. If a source itself returns `SourceReport.PARTIAL` (e.g., fetched 2/3 pages), preserve the validated prefix and missing reason; do not overwrite it with a generic timeout report unless distinguishable.
3. `401/403`, invalid schemas, or tenant mismatches must never be downgraded to an optional timeout. Unmatched exceptions in the sample continue failing `Mono.zip`, requiring a boundary error mapper to emit a safe FAILED response.
4. If the global `timeout` fires, Reactor cancels subscribers; by default **insufficient reports exist** to invent PARTIAL. Returning PARTIAL on deadline requires collecting completed source outcomes under a deadline-aware coordinator and verifying minimum coverage, not merely adding `onErrorReturn(PARTIAL)`.
5. `zipDelayError` only collects late errors; it does not produce a value when a source is empty. Modeling **typed per-source outcomes** makes preserving evidence simpler.
6. For a list of N endpoints, use `Flux.fromIterable(sources).flatMap(fetcher, concurrency)` or `concatMap` per policy; bound concurrency, max items, and memory instead of passing tens of thousands of requests to `Mono.zip`.
7. Never call `block()` on the event loop; never deserialize or merge huge JSON payloads directly on Netty threads.
8. Configure timeouts for pool acquire, connect, TLS, read, and an absolute pipeline deadline; an outer `Mono.timeout` alone cannot interrupt an unbounded synchronous CPU-bound parser.

Inside the source service, if using `WebClient.retrieve().bodyToMono(Page.class)`, classify `WebClientResponseException` and `WebClientRequestException`; read error bodies with a byte cap and never log raw Authorization headers or bodies. `exchangeToMono` is useful when distinct handling is required for `200`, valid `404`, `429`, and headers/cursors. The rest of the aggregator consumes only **verified typed reports**, decoupled from transport.

### State and Data Must Travel Together in Reactive Code

A dangerous code path:

```java
// WRONG: turns HTTP failure into an empty collection, then zips as success.
Mono<List<OrderDto>> orders = callOrders()
        .onErrorReturn(List.of());
```

If upstream fails to return data, the result is UNKNOWN, not a source with 0 orders. Emit `SourceReport(FAILED, reason=UPSTREAM_TIMEOUT)` or propagate the failure, and let the reducer decide.

## 14. Never Let Aggregation Break Security, Caching, or Observability Boundaries

An aggregator typically holds multiple credentials: each downstream has its own access token, API key, client certificate, or cookie. The aggregated dataset is also more sensitive because it combines records from multiple systems.

### Identity and Access Control Must Bind to Each Source

| Risk | Defense |
| --- | --- |
| Caller supplies an unauthorized `tenantId`/`accountId` | Verify authorization **before** building the aggregation plan |
| Payment token sent to Inventory host | Use provider-specific HTTP clients/registrations; no global Bearer interceptor |
| Following absolute `next` links to arbitrary hosts | Allow only approved origins/routes; check redirects, DNS/SSRF |
| Cursor embeds internal IDs/credentials | Store internally with TTL/encryption per policy; redact from logs/metrics |
| Aggregation joins IDs across different accounts | Key by provider/account/entityType/entityId and verify response identity |
| Caching PARTIAL results under COMPLETE keys | Key separately by outcome, coverage, snapshot, and policy, or use `no-store` |
| PARTIAL response sent to client unaware of coverage | API versioning/feature negotiation; fail closed when caller expects strict |
| Upstream error body leaks tokens/PII | Cap body size, sanitize error codes, and redact logs |
| One tenant triggers thousands of fan-out calls | Rate limits, bulkheads, `maxPages`, `maxItems`, and concurrency quotas |

**Never share aggregation caches** keyed solely by URI and query when responses contain tenant/user-specific data. PARTIAL results add another rule: they must never satisfy a subsequent request that requires **COMPLETE**, even if ETag or TTL has not expired. For settlement snapshot reports, you may choose `Cache-Control: no-store` for both COMPLETE and PARTIAL per business policy.

### Stale Data Is a Separate Axis from Missing Data

```json
{
  "outcome": "COMPLETE",
  "freshness": "STALE",
  "asOf": "2026-12-11T08:00:00Z",
  "consistency": "BEST_EFFORT"
}
```

For example, this may have **collected all items** from yesterday's snapshot, yet not reflect "current" state. Conversely:

```json
{
  "outcome": "PARTIAL",
  "freshness": "FRESH",
  "consistency": "BOUNDED_STALENESS",
  "coverage": {"missingSources": ["inventory"]}
}
```

This is fresh but missing Inventory. A response that is both incomplete and stale must surface **both**. Never use `updatedAt` or `fresh=true` to imply completeness.

### Observability Focused on Completeness Evidence

| Metric/Span Attribute | Purpose |
| --- | --- |
| `aggregation.outcome` | COMPLETE/PARTIAL/FAILED |
| `aggregation.partial_accepted` | Whether caller permitted partial |
| `aggregation.required_source_missing` | Why a mandatory result could not be served |
| `aggregation.source.state` | State of each dependency |
| `aggregation.source.pages_fetched` | Pages confirmed successful |
| `aggregation.source.terminal_verified` | Whether pagination EOF was seen/verified |
| `aggregation.source.records_validated` | Validated record count |
| `aggregation.source.records_missing` | Coverage against expected IDs |
| `aggregation.source.snapshot_mismatch` | Detect mixed versions |
| `aggregation.source.cursor_loop` | Detect repeating tokens |
| `aggregation.deadline_exceeded` | Global/per-source budget exhausted |
| `aggregation.retry_attempts` | Retry amplification |
| `aggregation.fanout_inflight` | Concurrency/pool pressure |
| `aggregation.merge_conflict` | Duplicate/conflicting IDs |

These are **illustrative names** for internal instrumentation, not automatic Spring built-in metrics. Use low-cardinality labels: dependency name, operation template, outcome, error category. Never put raw cursors, emails, access tokens, sensitive IDs, or signed URLs into metric labels. Traces carry a correlation ID per logical aggregation and spans per source/page; capture timeout root causes without printing raw request bodies.

### A Common Gateway Caching Bug

If the aggregator returns `HTTP 200` with `outcome=PARTIAL` and an upstream CDN caches it as COMPLETE, another caller may treat missing data as complete. For tenant-scoped data or partial outputs, **disable shared caching**, or enforce strict cache keys, authorization, `Vary`, and freshness rules in the contract. `HTTP 200` only states that HTTP fulfilled the request per contract; it does not automatically give PARTIAL safe caching semantics.

## 15. Fault Injection Testing: A Failed Page Must Never Become "End of Data"

Aggregator tests must verify **status, data, coverage metadata, HTTP contract, and cleanup**, not just record counts. MockWebServer 4.x can serve sequential pages and simulate HTTP failures.

### Test Two-Page Chain Terminating Validly

Java 17+, JUnit Jupiter, Spring RestClient, and MockWebServer example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class OrdersPaginationTest {
    @Test
    void completesOnlyAfterVerifiedTerminalPage()
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("""
                            {
                              "items":[{"id":"ORD-101",
                                        "accountId":"account-A"}],
                              "hasMore":true,
                              "nextCursor":"c2",
                              "snapshotId":"orders-r41"
                            }
                            """));

            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("""
                            {
                              "items":[],
                              "hasMore":false,
                              "nextCursor":null,
                              "snapshotId":"orders-r41"
                            }
                            """));
            server.start();

            var rest = RestClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            OrdersCollection result =
                    new SpringOrdersCollector(rest).collect("account-A");

            assertEquals(Outcome.COMPLETE, result.state());
            assertTrue(result.terminalReached());
            assertEquals(2, result.verifiedPages());
            assertEquals(1, result.verifiedOrders().size());
            var request1 = server.takeRequest();
            var request2 = server.takeRequest();
            assertNull(request1.getRequestUrl()
                    .queryParameter("cursor"));
            assertEquals("c2", request2.getRequestUrl()
                    .queryParameter("cursor"));
        }
    }
}
```

**Testing note:** Each `takeRequest()` call dequeues one request from the queue. Save each request into a variable before asserting headers/queries; never call `takeRequest()` again just to inspect another attribute of an already-fetched request.

Receiving page 2 with an empty list and `hasMore=false` **still produces COMPLETE**, because it is a valid termination. Never confuse an empty source page with a timeout or missing data.

### Test Next Page Returning 503

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class IncompleteOrdersTest {
    @Test
    void thirdPageFailureMeansIncompleteSource()
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("""
                            {
                              "items":[{"id":"ORD-101",
                                        "accountId":"account-A"}],
                              "hasMore":true,
                              "nextCursor":"c2",
                              "snapshotId":"orders-r41"
                            }
                            """));

            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("""
                            {
                              "items":[{"id":"ORD-102",
                                        "accountId":"account-A"}],
                              "hasMore":true,
                              "nextCursor":"c3",
                              "snapshotId":"orders-r41"
                            }
                            """));

            server.enqueue(new MockResponse()
                    .setResponseCode(503)
                    .addHeader("Retry-After", "1"));
            server.start();

            var rest = RestClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();
            OrdersCollection result =
                    new SpringOrdersCollector(rest).collect("account-A");

            assertEquals(Outcome.PARTIAL, result.state());
            assertEquals(2, result.verifiedPages());
            assertEquals(2, result.verifiedOrders().size());

            // Since Order is REQUIRED, the reducer must decide FAILED
            // for the whole aggregate, not output two orders as complete.
        }
    }
}
```

The second test verifies source-level PARTIAL; add a reducer test confirming **Aggregate FAILED** when Order is required. If a "preview" operation allows missing pages, define a separate policy allowing PARTIAL with warning `remainingPagesUnknown=true` and omitting an exact total count.

### Test Reducer: Optional Source Fails While Core Is Complete

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class AggregationReducerTest {
    @Test
    void optionalFailureCanBePartial() {
        var plan = Map.of(
                "orders", new SourcePolicy("orders", true),
                "payments", new SourcePolicy("payments", true),
                "inventory", new SourcePolicy("inventory", false));
        var reports = List.of(
                new SourceReport("orders", Outcome.COMPLETE,
                        true, false, 2, List.of()),
                new SourceReport("payments", Outcome.COMPLETE,
                        true, false, 1, List.of()),
                new SourceReport("inventory", Outcome.FAILED,
                        false, false, 0, List.of("UPSTREAM_TIMEOUT")));

        var decision = AggregationReducer.decide(plan, reports, true, 2);

        assertEquals(Outcome.PARTIAL, decision.outcome());
        assertEquals(Outcome.FAILED,
                AggregationReducer.decide(plan, reports, false, 2)
                        .outcome());
    }
}
```

### Mandatory Matrix to Prevent False COMPLETE

| Scenario | Test Outcome to Prove |
| --- | --- |
| Two pages succeed, page 2 is terminal | Source COMPLETE |
| First page valid with `hasMore=true` and next page times out | Source PARTIAL; aggregate depends on REQUIRED/OPTIONAL |
| Returns `hasMore=false`, `items=[]` validly | COMPLETE empty |
| Page lacks required `hasMore` per schema | Invalid/FAILED, never default to false |
| `nextCursor` repeats | Detect cursor loop; do not call forever |
| `hasMore=true` while `nextCursor` missing | Do not mark COMPLETE |
| Hit `maxPages`/`maxItems` with pages remaining | Truncated/partial, not COMPLETE |
| Snapshot ID changes on page 2 | FAILED/integrity violation |
| Same order ID duplicated across pages | Reject or domain-approved dedup; do not inflate counts |
| Returns 200 for another user/account | Security failure, never return partial |
| Payment returns 200 missing 2 of 50 IDs | Unknown IDs; core failed if Payment required |
| Payment returns explicit `NOT_FOUND` per contract | Valid coverage; outcome per business meaning |
| Optional Inventory times out, core complete | PARTIAL if allowed by contract |
| Required Payment times out, Inventory healthy | FAILED |
| Zero records because all HTTP calls timed out | FAILED, never COMPLETE empty |
| Required sources complete with 0 orders | COMPLETE empty if domain coverage valid |
| 401/403 for caller or upstream | Never return success via cache/blind partial |
| 429/503 and `Retry-After` | Bounded backoff within source/global deadline |
| Slow trickle response body | Total deadline cancels, releases pool resources |
| HTTP response body exceeds cap / malformed JSON | Do not use records from that page |
| Many fan-out requests exceed quota | Bulkhead, bounded pending/acquire, no memory leak |
| App shuts down between page 2 and page 3 | Resume with exact snapshot/cursor or restart cleanly |
| Two async calls finish out of order | Deterministic merge, preserving sort policy |
| `Mono.empty` source in Reactor zip | Never produce an empty aggregate treated as success |
| Global timeout with some source reports ready | Never fabricate COMPLETE for remaining reports |
| Partial HTTP 200 cached by intermediary | Never served as COMPLETE; proper cache policy |
| Missing source report from scheduling failure | Reducer FAILED, never ignore source |

### Testing Timing, Concurrency, and Resources

Use fake clocks/virtual time where appropriate; for HTTP network tests, use MockWebServer throttling/delays and small deterministic timeouts instead of long sleeps. Monitor active connections/pending acquires, buffer memory, thread counts, and lingering futures/subscriptions after cancel. Every fault test should finish with one healthy request to prove the connection pool is not wedged.

## 16. Practical Scenario: Dashboards and Settlement Reports Have Different Policies

A retail system fetches 10,000 orders by cursor (100 items/page), payment statuses in batches, and inventory by SKU. During a shift:

- Order API returns `200` for the first 40 pages then times out on page 41.
- Payment API returned statuses for the 4,000 order IDs known at that time.
- Inventory API returns `503` in the second region.
- One dashboard wants **preliminary figures**; a settlement system wants total daily revenue.

### If the Business Is Settlement

Order lacks terminal evidence, and Payment only covers the 4,000 known IDs (not proven to be all orders). The aggregate must be **FAILED** or transitioned to a PENDING background job; never publish "4,000 orders/day" or final revenue.

Record explicitly:

```json
{
  "outcome": "FAILED",
  "failureCode": "REQUIRED_PAGE_CHAIN_INCOMPLETE",
  "sources": {
    "orders": {"state": "PARTIAL", "pagesFetched": 40},
    "payments": {"state": "PARTIAL", "coveredKnownIds": 4000},
    "inventory": {"state": "FAILED"}
  }
}
```

This JSON represents **illustrative internal diagnostics**, not necessarily exposed verbatim in a 5xx response. The key rule is never using those 4,000 records to assert total order count or final revenue.

### If the Business Is a Dashboard Accepting Preliminary Data

Design **a separate contract** `GET /v1/order-preview` with PARTIAL outcome allowed when Order pages are interrupted, provided a validated prefix exists and it explicitly exposes:

- `countObserved=4000` (never name it `totalOrders=4000`).
- `hasMore=UNKNOWN` or `remainingPagesUnknown=true`.
- `aggregateRevenue=null` when insufficient basis exists.
- `paymentCoverage="KNOWN_PREFIX_ONLY"`.
- `missingSources=["inventory"]`.
- `asOf`/`snapshotId` and when the attempt ended.
- Display **"Preliminary data; incomplete pages"**, and never feed the output to settlement systems.

**Do not** simply flip `required=false` at runtime while keeping the old API name; version or define a clear preview contract so callers never accidentally receive changed semantics.

### Post-Incident Actions

1. Determine whether the Order source still has a valid snapshot/cursor to resume; if the cursor expired, restart per snapshot policy.
2. Classify timeouts/503s by network, rate limiting, or server error; do not restart all pages from scratch when one page fails.
3. Protect quotas: `maxPages`/`maxItems`/`maxBytes`, concurrency, and retry budgets; bound job duration.
4. Verify Payment lookups ran against **the exact** confirmed order IDs, without mixing IDs across versions.
5. For final settlement data, use an immutable provider-supported export/snapshot job rather than scanning inconsistent live pages.
6. Monitor page coverage, missing IDs, cursor errors, retries, timeouts, and partial/failed counts; retain audit evidence.
7. Separate dashboard policy (bounded preview) from settlement policy (strict all-or-nothing).

### Applied Exercise

Suppose a dashboard has one required source Orders and one optional source Recommendations. Orders returns complete-empty (0 records, `hasMore=false`), and Recommendations times out. If the contract permits partial and Recommendations was promised in the response, **the result is PARTIAL with 0 items**, not FAILED. Because the critical source proved validly empty, there is no missing-orders issue; the missing recommendations part must be declared explicitly. If Recommendations was outside completeness scope, it can be COMPLETE with `degraded=true`, depending on the pre-declared contract.

## 17. Self-Check Questions

1. Why do three HTTP 200s from three services not automatically prove an aggregate is COMPLETE?
2. Is an API returning valid `items=[]`, `hasMore=false` EMPTY COMPLETE or FAILED?
3. If page 1 succeeds and page 2 times out, may the page 1 list be returned as complete?
4. How do the statuses of an HTTP attempt, a page, and an entire source differ?
5. What minimum coverage dimensions are needed when aggregating order, payment, and inventory?
6. When Payment API omits 2 out of 50 requested IDs, may you default those 2 orders to `UNPAID`?
7. Why don't 50 response items prove all 50 IDs were covered?
8. If a cursor repeats, why can't you continue until `maxPages` and mark complete?
9. How can offset pagination on mutating data cause gaps or duplicates?
10. Does a snapshot ID changing between two pages still prove the same dataset?
11. What outcome results from optional Inventory failing when Order+Payment are complete and partial is allowed?
12. What outcome results from required Payment timing out under a settlement policy?
13. Why is HTTP `206 Partial Content` inappropriate for describing 2 of 3 services succeeding?
14. If an API contract returns HTTP `200` with `outcome=PARTIAL`, what must callers do?
15. How does `202 Accepted` differ from a completed PARTIAL response?
16. Why doesn't `Mono.zip` automatically return full reports when one source is `Mono.empty()` or errors?
17. How do you represent a timed-out source in a reactive flow without replacing it with an empty array?
18. If a global timeout occurs before all sources report, may you assume remaining sources are COMPLETE?
19. When should you choose a snapshot job/export instead of live pagination?
20. Why shouldn't a PARTIAL result be cached under the same key as COMPLETE?
21. Why are `freshness=STALE` and `outcome=PARTIAL` two separate attributes?
22. Why shouldn't a source's cursor, ETag, or token become a high-cardinality metric label?
23. When a GET page is retried, which values must stay fixed?
24. If a response contains an `accountId` from another authorized tenant, may it degrade to partial?
25. Beyond HTTP status, what must be tested to verify connections/futures do not leak after cancellation?

**Answer hints:** (1) Full page traversal or join coverage is not yet proven. (2) COMPLETE empty. (3) No, unless a preview contract explicitly allows PARTIAL. (4) Attempt describes one request, page verifies one segment, source verifies the whole scope. (5) Source, pages, IDs, snapshot, and validity. (6) No, UNKNOWN. (7) May duplicate one ID and omit another. (8) Cursor loop is a protocol error. (9) Inserts/deletes between pages shift offset positions. (10) No. (11) PARTIAL if within promised coverage. (12) FAILED. (13) 206 is for HTTP Range requests. (14) Respect coverage/missing fields; never treat as complete. (15) Pending work still in progress. (16) Zip requires values; errors/cancellation do not produce automatic outcomes. (17) `SourceReport` FAILED with typed reason. (18) No. (19) When strong snapshot/consistency is needed or datasets are very large. (20) Missing data could be mistaken for complete data. (21) Age and completeness are independent. (22) Data leakage / cardinality explosion. (23) Identity, cursor/snapshot, filter, deadline budget. (24) No, security FAILED. (25) Verify pool slots, active streams, thread/buffer/file cleanup, and a healthy follow-up request after errors.

## 18. Implementation Checklist and References

### Pre-Release Aggregator Checklist

- [ ] Clearly publish **scope**: required sources, pages to traverse, entity IDs to join, and consistency mode.
- [ ] Give every source its own `COMPLETE/PARTIAL/FAILED` status; never return raw List/items alone.
- [ ] Distinguish `COMPLETE empty` from `FAILED unknown`; never turn timeouts into `List.of()`.
- [ ] Choose REQUIRED/OPTIONAL, minimum usable coverage, and partial policy **before making HTTP calls**.
- [ ] Source COMPLETE requires valid terminal pagination / ID coverage proof; never infer from HTTP 200.
- [ ] For cursor pagination, block loops, missing next, inconsistent `hasMore`, `maxPages`/`maxItems`, and snapshot mismatches.
- [ ] For offset pagination, assess skip/duplicate risk on mutating datasets.
- [ ] Define sort/dedup/join keys and detect missing/extra/duplicate IDs per provider/account.
- [ ] Never replace UNKNOWN payment/stock with 0 or false; never mask errors with defaults.
- [ ] Verify tenant/authorization/response identity before merging; security violation → FAILED.
- [ ] Include outcome, source coverage, missing reasons, consistency, and freshness metadata in the response contract.
- [ ] Return HTTP 200 for PARTIAL only when callers support the contract; **do not misuse 206**.
- [ ] For FAILED, pick 502/503/504/4xx by semantics; RFC 9457 Problem Details is a good fit.
- [ ] Never treat 202 as job completion; provide an operation/status URL for background work.
- [ ] Enforce a global deadline with budgets per source/page/attempt/retry/backoff, leaving merge time.
- [ ] Enforce connection pool limits, bulkheads, bounded fan-out, max items/bytes, and cancellation cleanup.
- [ ] Never retry data/auth/cursor-loop errors like transient network failures; keep snapshot/cursor fixed on retries.
- [ ] Separate per-source HTTP adapters with source-report validation before running the policy reducer.
- [ ] In Reactor, materialize expected errors into typed outcomes **before zipping**; handle `Mono.empty` and unexpected fatals.
- [ ] Never cache PARTIAL as COMPLETE; protect auth/cookies, quotas, and tenant-partitioned caches.
- [ ] Instrument outcomes, source timeouts, pages completed, missing IDs, version mismatches, and pool usage without leaking tokens/cursors.
- [ ] Test empty-vs-unknown, required-vs-optional, cursor loops, last page, `maxPages`, 401/403, 429/503, snapshots, duplicate IDs, and partial contracts.
- [ ] Verify cancel/timeout releases HTTP connections, DataBuffers, futures, and resource permits.
- [ ] Separate preview policies (partial allowed) from settlement/all-or-nothing policies (must complete).

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — GET, 200/202/206, 502/503/504, and HTTP request semantics.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — machine-readable error responses and extension members.
- [RFC 4918 — HTTP Extensions for Web Distributed Authoring and Versioning](https://www.rfc-editor.org/rfc/rfc4918) — original context of HTTP 207 Multi-Status.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — cache validation, reuse, and shared/private response constraints.
- [Java SE — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — HTTP/2, timeouts, connection reuse, request execution.
- [Java SE — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — bounded streaming and response body lifetimes.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient, error handling, and request factories.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive HTTP responses, status mapping, body decoding.
- [Reactor Core — Mono API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html) — `zip`, `zipDelayError`, `timeout`, `onErrorResume`, and `Mono.empty`.
- [Reactor Core — FAQ](https://projectreactor.io/docs/core/release/reference/faq.html) — how zip handles empty sources and common pitfalls.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — timeouts, pooling, and concurrency limits.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/#mockwebserver) — simulating HTTP errors, slow responses, and mock pages for testing.
- [OWASP — Server-Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — restricting followed URLs/cursors and controlling outbound destinations.
