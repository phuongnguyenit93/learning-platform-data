# Pagination, Rate Limits, Retries, and Error Handling

## 1. Goal: Completing the Job Accurately When the API Does Not Always Return Results Immediately

Datadog automation may need to read many pages of logs, list resources, or update dashboards and monitors via Terraform. A successful request does not guarantee the entire task is finished; a timed-out request also does not guarantee a write operation did not occur.

This lesson in the **API and Terraform** chapter guides you through designing API calls around four interconnected parts:

- **Pagination**: fetching the full dataset according to the endpoint contract.
- **Rate limiting**: throttling requests that share API resources.
- **Retries**: retrying eligible errors within bounded time and attempt limits.
- **Error handling**: distinguishing input errors, permission errors, incomplete data, and ambiguous write outcomes.

After this lesson, you should be able to describe the stop condition, checkpoint, retry budget, and completion evidence for a job. For Terraform, you should know how provider retries differ from concurrent operations, and how to evaluate a failed apply after partial changes have occurred.

Examples, cursors, headers, IDs, and numbers in this lesson are **mock data**. Field names and features were cross-checked against documentation on 2026-11-29; verify actual endpoint, SDK, and provider versions before applying. This lesson does not require running API or Terraform calls against a real account.

## 2. Read the Contract of the Exact Endpoint

Do not start with a generic retry loop for every API. First record the contract of the operation to perform:

| Item | What must be confirmed |
| --- | --- |
| Site and base URL | Right organization/site and API host |
| Method and path | Read, query, or resource-mutating endpoint |
| Authentication | Appropriate identity, credential, and scope |
| Pagination | Cursor or page/offset, field names, and end condition |
| Response | Data, metadata, warnings, and operational status |
| Rate limit | Headers, bucket, and scope of enforcement |
| Retry | Which errors can be retried, whether repeating is safe |
| Job limits | Deadline, max pages, max records, data volume |
| Output | Where to store it and how to prevent duplicate processing |

Logs API v2 provides a POST search endpoint at `/api/v2/logs/events/search`; the query uses `filter`, `sort`, and `page`. The corresponding read permission is `logs_read_data`. [Search logs (POST)](https://docs.datadoghq.com/api/latest/logs/search-logs-post/)

POST in this example is used for querying. Do not infer from the word POST that every operation creates a resource, nor infer that every POST can be retried like this query.

If using an SDK or provider, check the version and built-in behaviors. A wrapper unaware that the SDK already retries can inadvertently multiply the number of calls.

## 3. Pagination Is Part of Correctness

Common styles:

| Style | How to continue | Key caveats |
| --- | --- | --- |
| Cursor | Use the token returned by the server | Never decode or fabricate cursors yourself |
| Page number | Increment page number per contract | Confirm starting page and end condition |
| Offset | Shift read position per contract | Changing datasets can affect results |
| Next link | Follow the returned URL | Check origin and handle authentication properly |
| Time partition | Split query windows | Do not replace pagination if an endpoint still has limits |

Field names are not uniform across products. Logs v2 uses `meta.page.after` to send back as `page.cursor`; Metrics inventory has an endpoint using `meta.pagination.next_cursor`. [Logs pagination](https://docs.datadoghq.com/logs/guide/collect-multiple-logs-with-pagination/), [Metrics inventory API](https://docs.datadoghq.com/api/latest/metrics/list-all-metrics-with-volumes-and-query-activity/)

Therefore, you should have an adapter per endpoint rather than a single function hardcoding `next_cursor` on every response.

A page with fewer records than the page size is not automatically the end condition for every API. If the contract still provides a next cursor, process that cursor. Conversely, a full page without continuation info does not mean the client may compute a new cursor itself.

In the job ledger, record separately:

```text
Endpoint:
Filter:
Time from–to:
Sort:
Page size:
Most recently processed cursor:
Successful page count:
Saved record count:
Status (complete or incomplete):
```

## 4. Logs API v2 Example with a Fixed Time Window

Use a mock query for a checkout investigation:

```http
POST /api/v2/logs/events/search
Content-Type: application/json
```

First body:

```json
{
  "filter": {
    "from": "2026-11-27T09:00:00Z",
    "to": "2026-11-27T09:15:00Z",
    "query": "service:checkout-api env:lab"
  },
  "sort": "timestamp",
  "page": {
    "limit": 100
  }
}
```

Page size 100 is an illustrative choice, not a claim about the default or ceiling of every endpoint.

Abbreviated mock response:

```json
{
  "data": [
    {"id": "LOG-LAB-001", "type": "log"},
    {"id": "LOG-LAB-002", "type": "log"}
  ],
  "meta": {
    "page": {"after": "CURSOR-LAB-NEXT"},
    "request_id": "REQUEST-LAB-001",
    "status": "done"
  }
}
```

The next request keeps filter and sort, and adds the cursor:

```json
{
  "filter": {
    "from": "2026-11-27T09:00:00Z",
    "to": "2026-11-27T09:15:00Z",
    "query": "service:checkout-api env:lab"
  },
  "sort": "timestamp",
  "page": {
    "limit": 100,
    "cursor": "CURSOR-LAB-NEXT"
  }
}
```

Datadog documents taking the cursor from the previous result and sending it back to continue reading. Using absolute timestamps helps control a single scan instead of letting a `now` window shift between pages. [Collect multiple logs with Pagination](https://docs.datadoghq.com/logs/guide/collect-multiple-logs-with-pagination/)

A fixed window still does not guarantee an immutable snapshot of data. Late-arriving logs, permissions, indexes, or storage changes can affect the read set. Record the run time and handle late arrivals as needed.

The HTTP samples above contain no credentials. In real use, configure the right API host and authentication mechanism supported by the endpoint; avoid writing secrets into diagnostic logs.

## 5. Pagination Loop and Checkpointing

Illustrative algorithm for a read query:

```text
cursor = valid checkpoint or none
seen_cursors = empty set

loop:
    if deadline reached or page limit exceeded:
        finish in incomplete state

    response = read page with same filter/sort and cursor
               with bounded retry

    verify HTTP, schema, status, and warnings
    if page does not meet completeness policy:
        stop or transition to incomplete-data handling

    store records by stable key, preventing duplicate processing
    only after page storage succeeds:
        save checkpoint corresponding to the committed page

    next_cursor = adapter reads next cursor
    if no next_cursor per contract:
        mark scan complete
        finish

    if next_cursor repeats or makes no progress:
        report pagination error, keep committed checkpoint

    add next_cursor to seen_cursors
    cursor = next_cursor
```

This is an algorithm proposed by the lesson, not a Datadog SDK implementation.

Save order matters. If the checkpoint advances before records are durably stored, the job can drop a page on restart. If records are stored but the checkpoint is not yet saved, the job can re-read the page; the output must tolerate that replay.

In real systems, a transaction can commit records together with the checkpoint if the data store supports it. Otherwise, design writes so replaying the same record does not cause unwanted duplicate effects.

A checkpoint should be tied to:

| Field | Purpose |
| --- | --- |
| Job and query fingerprint | Avoid using a cursor from a different query |
| Site and relevant identity/scope | Avoid resuming into a different dataset |
| Window, sort, page size | Preserve the read contract |
| Next cursor after committed page | Know where to resume |
| Saved record and page counts | Support reconciliation |
| Timestamp and adapter version | Diagnose after changes |
| Status | Incomplete, complete, or needs investigation |

Do not treat a cursor as a credential, but there is no need to broadcast full cursors in public channels either. It may contain or reference query context; log according to the organization's data policy.

## 6. HTTP Success Does Not Guarantee Complete Data

A logs search response has `meta.status` such as `done` or `timeout`, plus `meta.warnings`; warnings can accompany partial results. There is a `request_id` for request correlation. [Logs response model](https://docs.datadoghq.com/api/latest/logs/search-logs-post/)

Design a clear policy:

| Situation | Illustrative handling |
| --- | --- |
| HTTP success, valid schema, no warnings affecting completeness | Continue reading and commit per contract |
| HTTP success but status timeout | Do not mark complete automatically |
| Warning about an index or source | Record missing scope, do not assume every source was read |
| Malformed body or unparseable schema | Protocol/contract error, do not advance checkpoint |
| Empty page with a next cursor | Check contract and progress; do not infer completion from record count alone |
| Repeated cursor | Stop to prevent infinite loops and load |

If a job uses data for reconciliation, incomplete data may need to fail the job in a controlled way. If used for reference reporting, results can be emitted with a limitation label. This decision belongs to the task requirements, not just the HTTP client.

Splitting into smaller time windows can help some queries, but boundary rules must be kept. Do not assume every endpoint uses `[from, to)`; check semantics and deduplicate by ID when reading adjacent or overlapping windows.

Do not endlessly re-read the entire window just hoping for certainty. There must be attempt limits, a stop milestone, and a way to report missing portions.

## 7. Reading Rate-Limit Headers and Throttling Requests

Datadog returns HTTP 429 when applicable limits are exceeded. Endpoints may use separate or shared buckets; there is no single request threshold across all APIs. Headers to recognize: [Rate Limits](https://docs.datadoghq.com/api/latest/rate-limits/)

| Header | Meaning |
| --- | --- |
| `X-RateLimit-Limit` | Requests allowed per period |
| `X-RateLimit-Period` | Period length in seconds |
| `X-RateLimit-Remaining` | Remaining requests in period |
| `X-RateLimit-Reset` | Seconds until next reset |
| `X-RateLimit-Name` | Limit name for correlation |

Mock response:

```http
HTTP/1.1 429 Too Many Requests
X-RateLimit-Limit: 300
X-RateLimit-Period: 60
X-RateLimit-Remaining: 0
X-RateLimit-Reset: 12
X-RateLimit-Name: lab-query-bucket
```

In this example, Reset is the seconds to wait until reset, not a Unix timestamp. There is no need to wait the full 60 seconds if the contract and header indicate 12 seconds remain; nor should Period=60 be misread as 60 requests per second.

Suppose a bucket has 300 requests in 60 seconds:

```text
Equivalent average rate = 300 / 60 = 5 requests/second
```

This is an illustrative calculation. It does not mean a client may send 300 requests concurrently, or that 5 requests/second always avoids 429 when multiple jobs share the bucket.

Design must account for all consumers: Terraform, inventory jobs, reports, and user scripts. Even if each job stays small on its own, combined traffic can exceed the limit.

A shared queue and rate limiter keyed by the identified bucket can be used. Slowing down before Remaining hits zero helps avoid every worker getting 429 and waking up together.

## 8. Retrying with Backoff, Jitter, and Deadlines

Retries add load to a failing system. Backoff increases spacing between attempts; jitter spreads retry timing so clients do not return simultaneously. Avoid retrying across multiple layers without knowing total attempt counts. [Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)

An illustrative formula chosen by this lesson:

```text
k = 0 for the first retry
local_cap(k) = min(cap, base × 2^k)
local_wait(k) = random_uniform(0, local_cap(k))
wait = max(server_min_wait, local_wait(k))
```

For example, `base=1 second`, `cap=8 seconds` produces jitter ranges of 0–1, 0–2, 0–4, 0–8, and 0–8 seconds respectively. These numbers are exercise parameters, not Datadog defaults.

If the server requires at least 12 seconds while the local cap is 8, still honor 12 seconds. Local backoff cap must never be used to shorten a server-requested wait. If insufficient deadline remains to wait, finish in a controlled manner.

Per HTTP, `Retry-After` can be a number of seconds or an HTTP-date. Do not assume every Datadog endpoint returns this header; use it when present and aligned with the contract. [RFC 9110: Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3)

Time-handling principles:

| Time type | Usage |
| --- | --- |
| Per-attempt timeout | Limits a single call |
| Job deadline | Limits the entire task, including waits and retries |
| Server wait | Wait guidance from response |
| Retry budget | Allowed retry count or volume |
| Clock for deadlines | Use a monotonic clock in implementation |
| HTTP-date | Parse per standard and convert to an appropriate wait duration |

Validate missing, malformed, negative, or excessively large headers. Never let a parse error create a tight retry loop. If server wait exceeds the remaining budget, report a resumable state rather than sleeping indefinitely.

## 9. Classifying Errors Before Deciding to Retry

| Situation | Default handling in illustrative design |
| --- | --- |
| 400 or invalid schema/query | Fix input; do not repeat the same request |
| 401 | Check authentication and credentials |
| 403 | Check permissions, scopes, and access conditions |
| 404 | Check path, site, ID, and resource state |
| 409 or conflict error | Read contract and state; do not assume every conflict is transient |
| 429 | Wait per valid hints, throttle, and retry within budget if operation fits |
| 500/502/503/504 | Consider bounded retry per operation semantics |
| Connection loss or timeout | Distinguish reads from writes; a write may already have happened |
| HTTP 2xx with incomplete data | Handle completeness, do not mark complete from HTTP code alone |
| Malformed response schema | Contract/protocol error, preserve safe checkpoint |

This table is a design policy to tune per endpoint. Not every 4xx has the same cause, and not every 5xx is safe to repeat write operations on.

For permission errors, retrying the same credential will not fix roles or scopes by itself. Continue only after identifying and fixing access conditions or following an appropriate sync rule.

For error responses, log enough diagnostic details:

```text
operation_id
endpoint_family
method
attempt_number
http_status
error_class
request_id if present
elapsed_ms
retry_wait_ms
decision: retry / stop / reconcile / incomplete
```

Never log full Authorization headers, API/application keys, or sensitive log contents. Error bodies can also contain data context; handle them under organizational policy.

## 10. Retrying Write Operations and Uncertain Outcomes

HTTP distinguishes idempotent semantics from operations that cannot safely be assumed repeatable. RFC 9110 does not recommend clients automatically retry non-idempotent operations unless actual semantics are safe or the client knows the prior request was not applied. [RFC 9110: Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2)

Comparison:

| Operation | On timeout |
| --- | --- |
| Read-only log query | Can re-read within budget, then deduplicate output |
| Create a new monitor | Server may have created it while response was lost |
| Update a resource | May already be applied; need state reconciliation |
| Delete a resource | Check endpoint semantics and whether resource still exists |
| Send notification or external action | May cause duplicate side effects if repeated |

Mock scenario:

```text
T0: Client sends a request to create a monitor.
T1: Server creates MONITOR-LAB-42.
T2: Connection drops before client receives the response.
T3: Client observes a timeout.
```

T3 does not prove the monitor was not created. Resending the create request can create an extra resource if the endpoint lacks an appropriate idempotency mechanism.

Design approach:

1. Define a task operation ID for tracking.
2. Use an idempotency key only if the endpoint truly supports it per contract.
3. Persist resource IDs immediately upon receipt.
4. When a write outcome is unclear, transition to a reconciliation-needed state.
5. Read remote state and inspect traces/records before recreating.
6. Verify one resource matches the job, not just one successful response.

An internal operation ID does not make an API idempotent on its own. Reusing the same name also does not prove uniqueness. When resource identification is needed, choose a method supported by the endpoint and management workflow.

Idempotency describes the intended effect on repetition; it does not guarantee identical responses or zero additional logs/audit entries.

## 11. Bounding Retries in One Understandable Place

A job may pass through layers:

```text
CI runner → wrapper script → SDK/provider → HTTP transport → API
```

If the SDK makes up to 4 calls per logical request and a wrapper retries 3 times, the total can reach 12 calls. If the wrapper retries an entire multi-page job, already-successful pages can also be re-read or reprocessed.

In the design, record:

| Limit | Illustrative example |
| --- | --- |
| Total attempts per page | 4, including the initial attempt |
| Job deadline | A value determined by task requirements |
| Total job requests | Capped, including retries |
| Page limit | Stop with checkpoint instead of running forever |
| Record/bytes limit | Avoid pulling unexpectedly huge datasets |
| Concurrency | Coordinate with other consumers |
| Stop states | Complete, incomplete, permanent error, write needs reconciliation |

Clearly distinguish `max_retries` from `max_attempts`. In this lesson's convention, 3 retries after the first attempt equals at most 4 attempts; real libraries must be checked in their own documentation.

Do not treat "retried many times" as a success criterion. When budget runs out, report how far the job got, which checkpoint is durable, and whether resuming is allowed.

A job repeatedly hitting 429 needs throttling or rescheduling. Increasing retries can prolong failures and consume quota needed by other tasks.

## 12. Terraform: Provider Retries, Parallelism, and Failed Applies

The Datadog provider currently offers options like `http_client_retry_enabled`, `http_client_retry_max_retries`, `http_client_retry_jitter`, and retry timeout. The docs describe retrying on 429 and 5xx; check the schema of the provider version chosen by the project. [Datadog provider](https://registry.terraform.io/providers/DataDog/datadog/latest/docs)

Illustrative configuration example, not a parameter set suitable for every project:

```hcl
provider "datadog" {
  api_url = var.datadog_api_url

  http_client_retry_enabled     = "true"
  http_client_retry_max_retries = 3
  http_client_retry_jitter      = 1
}
```

Credentials must be supplied via a project-managed mechanism. Never hardcode secrets into examples or guess schema fields.

Terraform has `-parallelism` to limit concurrent operations while walking the graph. It is not a Datadog requests-per-second rate limiter. `plan` also reads remote state to compute diffs and therefore generates API traffic too. [Terraform plan](https://developer.hashicorp.com/terraform/cli/commands/plan)

Example for discussion in a configured environment:

```text
terraform plan -parallelism=2
```

A value of 2 only illustrates lowering concurrency. A single resource can make multiple API calls, and multiple workspaces can consume the same bucket. Lowering parallelism must be weighed against runtime and total load.

When apply errors occur, Terraform records changes already made into state and does not automatically roll back a partially completed apply. [Errors during an apply operation](https://developer.hashicorp.com/terraform/cli/commands/apply#errors-during-an-apply-operation)

Handling sequence:

1. Preserve logs and identify which request/resource failed.
2. Reconcile state with remote resources, especially creations whose response was lost.
3. Fix the root cause such as quota, permissions, configuration, or data source.
4. Generate a new plan and review the remaining changes.
5. Proceed per the project's apply workflow.

Do not wrap apply in an infinite retry loop. Do not delete state or drop locks just to make the command continue; those are different mechanisms from handling 429. A plan or state can contain sensitive data and must be managed as a job artifact.

## 13. Observing the API-Calling Automation Itself

An API-calling client is itself a component that needs observability. When someone only sees "job failed", on-call cannot easily tell whether the fault was permissions, quota, incomplete data, or an uncertain write.

Self-proposed metrics:

| Measurement | Purpose |
| --- | --- |
| Request attempts | Know true load, including retries |
| Logical operations | Separate work units from call counts |
| 429 count and wait time | Track quota pressure |
| Latency per attempt | Detect slowness on a specific endpoint |
| Full job duration | Includes waits, pagination, and persistence |
| Pages committed | Track durable progress |
| Records read and records written | Detect output discrepancies |
| Partial/warning count | Avoid hiding incomplete data |
| Retry budget exhausted | Know the job stopped due to budget |
| Cursor loop detected | Detect non-advancing client |
| Unknown write outcome | Force write reconciliation |

If creating custom metrics, names are chosen by the team; do not confuse them with built-in Datadog metrics. Pick stable tags like endpoint family, operation, and error class; avoid using cursors, request IDs, or secrets as metric tags.

Datadog provides API rate-limit visibility metrics in the `datadog.apis.rate_limit.usage.*` namespace along with a dashboard to inspect consumption and blocked requests within supported scope. [API usage metrics](https://docs.datadoghq.com/api/latest/rate-limits/)

Self-authored diagnostic log:

```json
{
  "job_id": "JOB-LAB-17",
  "operation": "logs_search",
  "page_number": 3,
  "attempt_number": 2,
  "http_status": 429,
  "error_class": "rate_limited",
  "wait_ms": 12000,
  "checkpoint_state": "previous_page_committed",
  "decision": "wait_within_deadline"
}
```

Do not log raw log bodies just to debug a retry loop. For exported data, apply permissions, retention, and storage appropriate like any telemetry source.

A useful alert should state impact: "job failed to finish reading 09:00–09:15 window" is more actionable than "saw a 429". A single recovered 429 does not have the same impact as a job hitting its deadline with missing data.

## 14. Mock Scenario: Reading Multi-Page Logs While Quota Changes

Suppose a job uses the window and query from Section 4. The following events are constructed for the exercise:

| Step | Observation |
| --- | --- |
| 1 | First page returns successfully, is saved, and checkpoint is committed |
| 2 | Next page returns 429 with Reset of 12 seconds |
| 3 | Job has 40 seconds of deadline left so it can wait per policy |
| 4 | Retry reads the same cursor; page returns successfully |
| 5 | Page records are saved, but process stops before updating checkpoint |
| 6 | Job restarts from old checkpoint and re-reads the page |
| 7 | Output store handles records by log ID so no logical duplicates are created |
| 8 | Subsequent page returns HTTP 200, but warning indicates a missing source |
| 9 | Job stops with incomplete data status, keeping committed portions |

Evaluation:

**Steps 2–4:** retry the exact page without altering filter or skipping the cursor. Wait time must count toward the deadline.

**Steps 5–7:** checkpointing cannot eliminate every possibility of re-reading. The output needs safe write behavior when the same ID appears again.

**Steps 8–9:** HTTP 200 is not enough for reconciliation reports requiring completeness. Keep the request ID and warning to investigate rather than reporting the full window complete.

Deadline variant:

```text
Server wait: 12 seconds
Remaining job time: 9 seconds

Decision:
Do not shorten server wait to 8 or 9 seconds to keep calling.
Stop with checkpoint and incomplete status per policy.
```

Write variant:

```text
A dashboard creation request times out.
Unknown whether the server created it.

Decision:
Transition to resource/state reconciliation.
Do not use the logs-query retry mechanism to recreate immediately.
```

A scenario completion record should state output results, committed window portions, missing sources, and next steps. "Reached page 4" is progress, not evidence of complete data.

## 15. Design Test Suite

The cases below use a fake transport, canned responses, and a mock datastore when implementing the client. This lesson describes expectations only and has not run tests against a real API or environment.

| Case | Mock input | Expected result |
| --- | --- | --- |
| P1 | One page, no next cursor | Store once, complete if metadata passes |
| P2 | Multiple pages with cursors | Preserve filter/sort, walk entire chain |
| P3 | Page with few records but has cursor | Do not stop just because records are few |
| P4 | Repeated cursor | Stop with error, no infinite loop |
| P5 | Crash after storing records before checkpoint | Resume creates no duplicate effects |
| R1 | 429 then success | Valid wait, retry same page |
| R2 | Reset exceeds remaining deadline | Controlled stop, no early call |
| R3 | Malformed header | Bounded fallback or error per policy, no tight loop |
| E1 | 400/403 | Do not futilely retry the same request |
| E2 | 503 on read query | Retry within budget if policy permits |
| E3 | HTTP 200 with warning affecting completeness | Do not report complete automatically |
| E4 | Unparseable body | Do not advance checkpoint |
| W1 | Timeout after resource creation | Mark as needing reconciliation |
| B1 | Both SDK and wrapper retry | Check actual total attempts |
| T1 | Terraform apply fails after partial changes | Reconcile state/remote and build new plan |

When implementing, inject clock, random, and sleep into the retry layer to test without waiting real wall time. Count attempts at the transport layer instead of only counting high-level function calls.

Invariants to verify:

```text
- Never advance checkpoint before the page is committed.
- Never exceed total request budget.
- Never sleep shorter than valid server minimum.
- Never start a new attempt after the deadline.
- Never auto-retry a write operation with an uncertain outcome.
- Never report complete when policy flags partial.
- Never write credentials into error logs.
```

These checks evaluate job behavior under failure, not merely whether a backoff formula returns a number.

## 16. Reference Algorithm for a Read-Only Client

The following pseudocode ties the pieces together. It is an illustrative design, not SDK code, and is not suitable to reuse verbatim for write operations.

```text
function run_read_job(contract, query, checkpoint, budgets):
    verify checkpoint belongs to query and contract
    cursor = checkpoint.next_cursor
    committed_pages = checkpoint.committed_pages
    seen_cursors = checkpoint.cursor_history_if_available

    while true:
        ensure job deadline and page/request budgets remain

        request = contract.build_page(query, cursor)
        response = read_with_retry(request, contract, budgets)

        page = contract.parse_and_validate(response)
        if page.completeness_not_acceptable:
            return INCOMPLETE with checkpoint and safe diagnostics

        output.commit_idempotently(page.records)
        checkpoint = persist_next_position_after_commit(page)

        committed_pages += 1
        next_cursor = contract.next_cursor(page)

        if contract.pagination_finished(page, next_cursor):
            return COMPLETE with counts and scope

        if next_cursor does not advance or is in seen_cursors:
            return PAGINATION_ERROR with checkpoint

        seen_cursors.add(next_cursor)
        cursor = next_cursor
```

Retry portion of the read query:

```text
function read_with_retry(request, contract, budgets):
    for attempt in 1..max_attempts:
        ensure total deadline and total request budget remain
        timeout = min(per_attempt_timeout, remaining_deadline)

        outcome = send request with timeout
        count this transport attempt

        if outcome is acceptable HTTP response:
            return outcome
            # metadata completeness is checked at the page layer

        decision = contract.classify(outcome)

        if decision is permanent or protocol_error:
            raise classified failure

        if decision is not retryable_for_read:
            raise classified failure

        if attempt is last or retry budget exhausted:
            raise retry_exhausted

        server_wait = parse applicable valid wait hints
        local_wait = jittered_backoff(attempt)
        wait = max(server_wait, local_wait)

        if wait leaves no time for another allowed attempt:
            raise deadline_exhausted

        wait without exceeding job cancellation/deadline policy
```

Details still to be finalized by the implementation:

| Detail | Why not skip it |
| --- | --- |
| Cancellation | Operators may need to stop the job |
| Commit failure | Do not advance checkpoint when output store fails |
| Expired cursor | Need contract-compliant resume, not fabricated tokens |
| Late arrival | Fixed scan does not prove all logs have arrived |
| Duplicate data | Re-reading pages or windows can repeat records |
| Permission changes | Visible dataset may change between runs |
| Diagnostics | Must not leak secrets or raw data into errors |
| Schema changes | Adapter needs to detect contract shifts |
| Memory limits | Do not buffer entire log sets if streaming is possible |

If requirements demand an immutable or complete point-in-time snapshot, verify the API supports that capability. Do not call a cursor loop a snapshot mechanism on your own.

## 17. Exercises and Handover When a Job Stops

### Exercise A: Pagination

Construct three mock responses: a page with a cursor, a page with few records that still has a cursor, and a final page with no cursor. Write the request order and when the checkpoint commits. Add a repeated-cursor response and state how to stop.

### Exercise B: Computing Wait Time

Suppose local jitter yields 3 seconds, and a valid Reset is 12 seconds:

- If 40 seconds remain before deadline, state the minimum wait time.
- If 9 seconds remain before deadline, state the stop status.
- If the header is unparseable, describe a bounded fallback policy.

Do not use the 8-second local backoff cap to trim the 12-second server wait.

### Exercise C: Retries and Duplicate Writes

Analyze a timeout after a monitor creation call. State what data to keep for reconciliation, how to identify the remote resource, and under what condition retrying is allowed. Explain why an internal operation ID alone does not make an endpoint idempotent.

### Exercise D: Terraform

An apply fails after two resources were updated and one request returned 429. Write a plan covering provider retry checks, total consumers sharing the bucket, state/remote reconciliation, parallelism, and a new plan. Do not propose deleting state or infinitely looping apply.

### Handover Template

```text
JOB
Goal, endpoint, site, execution identity

SCOPE
Query, absolute window, sort, page size

BUDGET
Deadline, attempts, total requests, pages, concurrency

DURABLE PROGRESS
Checkpoint, committed pages/records

ERRORS
HTTP/error class, request ID, warnings, server wait

DECISION
Complete / incomplete / permanent error / write needs reconciliation

DATA AND RESOURCES
Possibly missing sources, created output, related remote resources

NEXT STEPS
Resume, fix permissions/query, reconcile write, throttle, or replan

OWNER
Job owner and person handling remaining work
```

A recipient needs to know how much the job finished and whether continuing could create duplicate data or resources.

## 18. Reference Documentation

Official sources to verify contracts and behavior:

- [Datadog Rate Limits](https://docs.datadoghq.com/api/latest/rate-limits/): headers, buckets, and visibility.
- [Search logs (POST)](https://docs.datadoghq.com/api/latest/logs/search-logs-post/): requests, metadata, and errors.
- [Collect multiple logs with Pagination](https://docs.datadoghq.com/logs/guide/collect-multiple-logs-with-pagination/): cursors and log reading flow.
- [Metrics inventory API](https://docs.datadoghq.com/api/latest/metrics/list-all-metrics-with-volumes-and-query-activity/): example of a different pagination contract.
- [Datadog Terraform provider](https://registry.terraform.io/providers/DataDog/datadog/latest/docs): version-specific retry settings.
- [Terraform plan](https://developer.hashicorp.com/terraform/cli/commands/plan): reading remote state and parallelism.
- [Terraform apply](https://developer.hashicorp.com/terraform/cli/commands/apply): error handling and partial changes.
- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): retry semantics, idempotency, and Retry-After.
- [AWS: Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/): retry design and avoiding load amplification.

Save the contract, checkpoint, budget, and result evidence for the job. Mark complete only after confirming the target data scope or resource state; when incomplete, return a clear status so it can resume safely.