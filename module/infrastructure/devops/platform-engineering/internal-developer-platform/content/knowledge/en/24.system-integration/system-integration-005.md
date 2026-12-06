# Handling Pagination, Rate Limits, and Transient Provider Errors

An **Internal Developer Platform (IDP)** does more than call a single API to create a service. It must sync thousands of repositories into the service catalog, read pipeline statuses, list cloud resources, watch Kubernetes, and provision databases through providers with their own limits. A single API call may return only a few dozen records; an onboarding sweep may require thousands of pages; a provider may return HTTP 429 during peak hours; a resource creation call may time out even though the side effect already occurred.

Handling these situations with an unbounded API-calling loop can cause **retry storms**, exhaust other tenants' quotas, skip records during pagination, create duplicate resources after timeouts, or grow worker backlogs out of control. A seemingly simple self-service operation can end up impacting multiple teams and shared systems.

This lesson belongs to the **System Integration** chapter, module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`. The goal is to design an IDP **as an internal product**: service catalog, templates, self-service API, policy guardrails, platform operations, and developer experience metrics. Adapters must know how to read paginated data, respect rate limits, classify transient errors, retry within budget, and persist progress reliably across restarts.

**Core principle:** pagination controls how much data is read per request; rate limiting controls speed and contention; retries handle recoverable errors. All three mechanisms must be designed together based on **real provider quotas, operation safety, and workflow deadlines**.

## 1. Why Are Pagination, Rate Limits, and Transient Errors Interconnected?

Suppose an IDP needs to sync 12,000 repositories from a Git provider:
- The API returns at most 100 repositories per page.
- The provider limits an installation to 600 requests/minute.
- Several pages return 429 when other workflows also call the API.
- The connection times out on page 37.
- Repositories are created or deleted mid-scan.
- The worker restarts after reading a page but before saving its checkpoint.

If the code merely loops until `nextPageToken` runs out, retries immediately on error, and saves only at the end, the system can:
- Send excessive requests and prolong an outage.
- Read duplicate or miss repositories as data shifts between pages.
- Restart from page 1 after a reboot, wasting quota.
- Save a checkpoint before writing data, losing a page.
- Update the catalog with an inconsistent snapshot.

| Mechanism | Question Solved | What It Does Not Guarantee Alone |
| --- | --- | --- |
| Pagination | How to read large datasets in chunks? | Does not ensure snapshot consistency or zero skips |
| Rate limiting | How many requests to send over a time window? | Does not ensure request success or data completeness |
| Retries | When a request fails, should we retry and when? | Does not make side effects idempotent |
| Checkpoint/resume | Where to resume without losing progress? | Does not fix logic bugs or sources lacking snapshots |
| Reconciliation | Did we miss or drift from the real source? | Does not grant permission to modify/delete resources |

Proper design coordinates **page size, request rate, concurrency, retry budget, deadlines, checkpoints, and authoritative sources** within the same workflow.

## 2. Distinguishing Types of Provider Limits

Not all limits are simply "requests per minute." Providers enforce multiple tiers:

| Limit Type | Example | How to Manage |
| --- | --- | --- |
| Per user/principal | Each user has a distinct quota | Keyed by subject/credential scope |
| Per application/client | One OAuth app shares a global limit | Token bucket per client |
| Per installation/organization | Git installation or organization | Bucket per installation/org |
| Per account/project | Cloud account/project quota | Bucket and concurrency per account |
| Per endpoint/operation | Create DB has a different quota than Describe DB | Bucket per operation class |
| Per resource | A single repo/database has update limits | Serialize or per-resource lock |
| Concurrent requests | Max N in-flight operations | Semaphore/bulkhead |
| Weighted quota | Heavy queries consume more quota points | Token cost by request weight |
| Daily/monthly quota | Total consumption per period | Budget ledger/admission control |
| Data transfer/page cap | Max records or bytes | Page size and payload caps |

A single integration may simultaneously face app, tenant, provider account, and endpoint quotas. Never use one global `requests/second` variable for everything.

### Distinguishing Rate Limit, Quota, and Concurrency

- **Rate limit:** cap on request count or weight within a time window.
- **Quota:** total daily/monthly budget, resource count, or usage cap.
- **Concurrency limit:** max number of active in-flight requests/operations.
- **Page-size limit:** max data volume in a single response.
- **Deadline:** maximum time a workflow is allowed to wait.

A request can stay below the rate limit yet exceed concurrency; a provisioning call can stay below concurrency yet exceed resource quota. Adapters/schedulers must know **which limit was hit** to return accurate errors and choose the right action.

## 3. Pagination: Never Assume One API Call Returns the Full Dataset

A list API usually returns partial data:

~~~json
{
  "items": [
    {"id":"repo-101","name":"orders-api"},
    {"id":"repo-102","name":"billing-api"}
  ],
  "nextPageToken": "opaque-token-2"
}
~~~

The next page is fetched using the token:

~~~http
GET /v1/repositories?pageSize=100&pageToken=opaque-token-2
Authorization: Bearer <token>
~~~

The final response may omit `nextPageToken` or return an empty token per the provider's contract. Adapters must follow the documented termination format rather than guessing based on item count when the API uses tokens.

### Fundamental Principles

1. Use only page tokens/next links returned by the provider; never compute tokens from page numbers unless explicitly permitted by the contract.
2. Keep filters, sorting, and scope identical across pages.
3. Validate next links/hosts before sending credentials to the next URL.
4. Save checkpoints only after page data is durably persisted.
5. Handle empty responses that still return a next token if the contract allows them.
6. Never assume the last page always contains fewer items than `pageSize`.
7. Bound total pages, total records, total bytes, and scan deadlines.
8. Record snapshot/cursor/version metadata if supported by the provider.
9. Deduplicate using stable resource IDs, never display names.
10. Run resync/reconciliation to catch changes made mid-scan.

## 4. Offset, Page Number, Cursor, and Keyset Pagination

| Type | Example | Pros | Cons |
| --- | --- | --- | --- |
| Page number | `page=4, size=100` | Easy to understand, jump to pages | Inserts/deletes can shift pages |
| Offset/limit | `offset=300, limit=100` | Simple for small datasets | Large offsets are slow; skips/duplicates on mutations |
| Cursor/page token | `pageToken=opaque` | Provider controls traversal | Cannot jump randomly; tokens can expire |
| Keyset/seek | `afterId=repo-300` | Great for large ordered scans | Requires stable, unique sort key |
| Snapshot cursor | Token tied to snapshot/revision | Reads consistent dataset | Requires provider support and has TTL |

### Page Number and Offset

Suppose page 1 fetches 100 records ordered by `createdAt` descending. Mid-scan, a new record is inserted at the top. Page 2 uses offset 100, so an old record can appear twice; conversely, if a record is deleted, a record can be skipped.

Offset suits small/rarely changing datasets or APIs guaranteeing snapshot semantics. For large-scale catalog syncs, check whether the provider offers cursors or snapshots.

### Cursor/Page Tokens

Cursors are usually opaque tokens: clients must not decode, alter, or increment them. A token may be bound to:
- Current filter/sort.
- Tenant/account/project.
- Snapshot revision.
- Page size.
- Token expiration.

Never reuse a token across different queries or credential scopes. If the provider returns `INVALID_PAGE_TOKEN` or cursor expired, follow the contract: restart the scan from a fresh snapshot or fallback checkpoint; never try random tokens.

### Keyset Pagination

If the API supports `updatedAt` and `id` as a stable ordering, the next query can pass that `(updatedAt, id)` pair. The secondary `id` key breaks ties across identical timestamps. Still, if a record's `updatedAt` changes mid-scan, a snapshot or overlap window is needed to avoid skips.

## 5. Pagination When Source Data Changes Mid-Read

A multi-page list loop is not automatically a point-in-time snapshot. For instance:
- Page 1 reads repositories A/B/C.
- A new repository D is created.
- Repository B is deleted.
- Repository C changes owner.
- Page 2 reads the mutated dataset.

Results can miss records, duplicate records, or mix values from different points in time.

| Guarantee Level | Meaning | How to Use |
| --- | --- | --- |
| Snapshot consistent | Every page belongs to the same snapshot/revision | Best for full inventory scans |
| Cursor consistent yet eventual | Cursor stays stable within provider bounds | Save revision and run resync |
| Best-effort list | Pages reflect point-in-time state independently | Dedup, overlap scans, reconciliation |
| Change feed | Read changes after checkpoint | Update incremental projections |
| No ordering guarantee | No ordering/completeness promised across pages | Unique IDs and full resync |

If the provider offers `snapshotId` or `asOfRevision`, persist it with the scan. Otherwise, use an overlap window (re-read recent updates), deduplicate by resource ID/version, and run periodic full reconciliation. Never claim the catalog is strictly consistent just because `nextPageToken` reached the end.

## 6. Committing Checkpoints in the Right Order for Safe Resumption

Suppose page 37 was received successfully. Two operations occur:
1. Write page 37's records to the projection/inventory.
2. Save page 38's `nextPageToken`.

If the checkpoint is saved before committing the data, a worker restart resumes at page 38 and **loses all of page 37**. Therefore, page data and checkpoints must commit atomically or rely on safe idempotent replay.

~~~mermaid
sequenceDiagram
    participant W as Sync worker
    participant P as Provider API
    participant DB as Projection + checkpoint

    W->>DB: Read current checkpoint
    DB-->>W: pageToken-37
    W->>P: GET page 37
    P-->>W: items + nextPageToken-38
    W->>DB: Transaction: upsert items + checkpoint 38
    DB-->>W: Commit
    Note over W,DB: Crash before commit re-reads page 37
    Note over W,DB: Crash after commit continues at page 38
~~~

A page may be re-read after a crash; that is normal if upserts are idempotent. Do not try to guarantee "every page is read exactly once" across networks and databases lacking a shared transaction. Design for **at-least-once page processing + idempotent writes**.

### What Should a Checkpoint Contain?

- Integration/tenant/account scope.
- Filter/sort/page size and contract version.
- Cursor/next token or last key.
- Snapshot ID/revision if available.
- Scan ID, start time, and deadline.
- Pages, items, and bytes read so far.
- Last committed resource key/revision.
- Scan status: running, completed, expired, failed.
- Checkpoint version/lease/fencing token.
- Last error and retry timestamp.

Never log tokens if they contain sensitive data; store them encrypted or via safe references. Never share Tenant A's checkpoint with Tenant B.

## 7. Bounded Pagination Loop Example

Pseudocode:

~~~typescript
async function syncRepositories(scope: Scope, scanId: string) {
  let checkpoint = await store.loadCheckpoint(scanId);

  while (!checkpoint.completed) {
    await limiter.acquire({
      provider: "git-main",
      account: scope.installationId,
      operation: "list-repositories",
      weight: 1,
      deadline: checkpoint.deadlineAt
    });

    const page = await adapter.listRepositories({
      scope,
      pageSize: 100,
      pageToken: checkpoint.nextPageToken
    });

    await store.transaction(async tx => {
      for (const repo of page.items) {
        await tx.upsertRepository({
          tenantId: scope.tenantId,
          providerResourceId: repo.id,
          observedRevision: repo.revision,
          value: normalize(repo)
        });
      }

      await tx.saveCheckpoint({
        scanId,
        nextPageToken: page.nextPageToken ?? null,
        completed: !page.nextPageToken,
        pagesRead: checkpoint.pagesRead + 1
      });
    });

    checkpoint = await store.loadCheckpoint(scanId);
  }
}
~~~

This is **pseudocode**; production needs timeouts, token validation, retry policies, cancellation, scan leases, and total item/byte bounds. The limiter issues a permit before every request; projection and checkpoint commit together.

### Detecting Stalled Pagination

If a provider returns the exact same `nextPageToken` repeatedly, the loop can spin on one page forever. Store hashes of recent tokens or verify cursor/key progress; enforce `maxPages` and deadlines. When a token repeats, halt the scan with `PAGINATION_STALLED`, retain the checkpoint for investigation, and never mark it complete.

## 8. Page Size: Choosing Based on Provider, Payload, and Stability

Larger page sizes reduce request counts but increase response payloads, parse times, memory usage, timeout risk, and retry cost on failure. Smaller page sizes increase request counts, quota burn, HTTP overhead, and scan duration.

| Condition | Selection Guidance |
| --- | --- |
| API supports configurable page size | Pick within provider's documented min/max |
| Responses contain heavy payloads | Shrink page size or use field projections |
| Low rate limits with stable latency | Can raise page size within safe bounds |
| Provider frequently times out on big pages | Lower page size, cap payloads, and tighten retries |
| Data changes continuously | Prefer cursors/snapshots over larger pages |
| Scan has a strict deadline | Estimate `pages × latency + retry budget` |
| Multiple tenants sync concurrently | Cap aggregate page throughput and enforce fairness |

Never send `pageSize=100000` just because the API doesn't reject it. The provider might silently cap to 100 or return a response big enough to OOM the worker. Log both requested page size and effective page size if returned by the API.

## 9. Multi-Level Pagination and Fan-Out

An IDP may list organizations, then repositories in each organization, then branches/environments per repo. With 200 organizations × 1,000 repos, fan-out grows massive.

Requirements:
- Paginate each level per its own contract.
- Never spawn thousands of workers immediately upon reading organizations.
- Use bounded queues and worker pools.
- Enforce per-organization/account concurrency caps.
- Checkpoint per aggregate for localized resumption.
- Use fair scheduling so one huge organization cannot starve everyone's quota.
- Set per-scan budgets: max pages, items, bytes, and duration.
- When a child scope returns 403, record partial results and classify the permission issue; never treat the scan as complete.

### Full Scan vs. Incremental Scan

| Scan Type | When to Use | How to Ensure Correctness |
| --- | --- | --- |
| Full scan | Bootstrap, audit, recovery after lost cursor | Snapshot if available, checkpoints, inventory reconciliation |
| Incremental scan | Routine synchronization | `updatedSince`/change cursor, overlap windows, dedup |
| Targeted refresh | Single service/resource recently changed | Stable ID, owner/version verification |
| Repair scan | Drift or event gaps detected | Read authority, conditionally repair projection |

Incremental scans cannot replace full scans permanently if change feeds have retention limits or cursor expirations. Schedule periodic full reconciliations to catch missed records.

## 10. Rate Limiting: Respecting Provider Quotas and Sharing Fairly

Rate limiters control request velocity. Common algorithms:

| Algorithm | Characteristics | Trade-Offs |
| --- | --- | --- |
| Fixed window | Counts per window | Easy to implement; boundary bursts |
| Sliding window | Counts across rolling window | More accurate; higher state cost |
| Token bucket | Refills tokens at rate, bounded burst | Flexible; needs atomic state |
| Leaky bucket | Smooths output at steady rate | Flattens bursts; can raise queue delay |
| Semaphore | Limits concurrent requests | Does not replace a rate limiter |
| Weighted limiter | Heavy requests spend more tokens | Requires knowing quota costs |

### Illustrative Token Bucket

Suppose a provider allows 10 requests/second on average, max burst 20. The bucket refills 10 tokens/second up to 20. Normal requests cost 1 token; heavy queries cost 5 tokens if the provider bills quota by weight.

~~~text
Capacity: 20 tokens
Refill: 10 tokens/second
Normal request: 1 token
Heavy query: 5 tokens

If tokens are insufficient:
- Wait for tokens if deadline allows;
- Or return WAITING_CAPACITY so scheduler reschedules;
- Never bypass the limiter.
~~~

These are illustrative numbers, not universal quotas for Git/cloud providers.

### Rate Limit Keys Must Reflect Real Quota Dimensions

A key might combine `provider + credential/app + installation/account + endpoint class`. Git list repositories and Git create repository might share an app quota while carrying distinct endpoint costs. Cloud `DescribeDatabase` and `CreateDatabase` may have separate quotas and concurrency caps. Key limiters by the provider's published **quota dimensions**, plus tenant fairness at the IDP layer.

## 11. Distributed Rate Limiting: Multiple Workers Sharing One Budget

If each worker keeps a token bucket in RAM, 20 workers each thinking they get 10 req/s will blast 200 req/s against a 10 req/s quota. With horizontal scaling, use distributed limiters or a central scheduler:
- Redis/DB atomic token bucket with TTL.
- Central rate-limit service.
- Partitioned queues per provider/account with bounded worker counts.
- Distributed semaphores/leases with fencing.
- Database quota reservations for tasks with aggregate budgets.

Refilling/deducting tokens must be atomic: read tokens/time, refill, deduct, and write timestamp in a single transaction or script. Never let two workers read the same token balance and both issue permits. Use server time or a consistent clock strategy rather than relying on individual container clocks.

If the limiter service goes down, behavior depends on risk:
- Strict provider quotas: **fail closed/defer** to avoid breaching limits.
- Internal APIs may use conservative local fallbacks if total worker caps are accounted for.
- Never silently switch to unlimited when the limiter is unavailable.

## 12. Fairness: Large Tenants Must Not Starve Other Tenants

An IDP serves many teams. If Team A's full catalog sync burns the shared Git quota, Team B might be unable to deploy. Separate:
- **Global provider budget:** protects overall quota.
- **Per-tenant budget:** prevents one tenant from monopolizing.
- **Per-operation priority:** interactive deploys can prioritize over background inventory scans.
- **Background budget:** scans/reconciliations stay within their allocated slice.
- **Reserved capacity:** reserve headroom for critical operations if provider quotas allow.

Schedulers can use weighted fair queuing or weighted round-robin. Never starve background scans forever either; projections still need progress so inventory doesn't stay permanently stale.

Priority decides **when** a request runs, never **whether** it is allowed to run. Authorization, approvals, resource scopes, and quotas must still be checked.

## 13. Reading Rate-Limit Headers and Retry-After

Providers may return:
- `Retry-After`: delay or timestamp before retrying.
- `RateLimit-Limit`, `RateLimit-Remaining`, `RateLimit-Reset`, or equivalent headers.
- Provider-specific `X-RateLimit-*` headers.
- JSON bodies with quota scope, policy, or reset windows.

Never assume all providers use the same header names or units. Adapters normalize them into an internal structure:

~~~typescript
type RateLimitObservation = {
  scopeKey: string;
  limit?: number;
  remaining?: number;
  resetAt?: string;
  retryAfterSeconds?: number;
  quotaKind?: "RATE" | "CONCURRENCY" | "DAILY" | "UNKNOWN";
  sourceHeaderNames?: string[];
};
~~~

### Retry-After Can Be Seconds or an HTTP-Date

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
~~~

Or:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 01 Dec 2026 10:15:00 GMT
~~~

Parsers must handle supported formats, compute non-negative delays, cap with a policy upper bound, and handle clock skew. If the retry timestamp exceeds the operation's deadline, do not retry early to "try to finish"; transition to `WAITING_CAPACITY/DEADLINE_EXCEEDED` per contract.

**Never ignore `Retry-After` just because local backoff is shorter.** The provider is explicitly telling you when not to resend; the scheduler must honor it unless the contract specifies otherwise.

## 14. Error Classification: Retryable Does Not Mean Every 5xx

Error mappers must inspect **HTTP status + provider error code + operation type + side-effect risk**.

| Signal | Likely Cause | Action |
| --- | --- | --- |
| 400/422 | Invalid input/schema | Do not retry; return actionable error |
| 401 | Expired token/invalid credential | Refresh if policy allows; halt if still failing |
| 403 | Policy denial or missing worker permissions | Never blindly retry; separate business denial from platform defect |
| 404 | Nonexistent resource or eventual consistency | Depends on operation/read context; never assume immediately after create |
| 409 | Conflict/version/name collision | Re-read and handle owner/version; never unconditionally retry writes |
| 408 | Request timeout | Reads can retry; writes need unknown-outcome verification |
| 425 | Too early or provider-specific transient | Follow contract; never invent semantics |
| 429 | Rate/quota limit | `Retry-After`, limiter, and budget |
| 500 | Provider internal error | Possibly transient; inspect provider code and side effects |
| 502/503/504 | Gateway/unavailable/timeout | Bounded retry; writes need idempotency/observe |
| TLS/certificate/hostname error | Trust/configuration issue | Do not retry continuously or disable verification |
| DNS/connect reset | Possibly transient network issue | Bounded retry and circuit breaker |
| Parse/schema error | Contract drift or corrupt payload | Quarantine/alert; do not retry indefinitely |
| Local validation error | Platform defect/invalid input | Do not call provider or retry |

An HTTP 403 because a user lacks production Deploy rights is `POLICY_DENIED`; a 403 because a worker role lacks designed permissions is `PLATFORM_DEFECT`. The two errors must not be surfaced identically to developers.

### Classifying by Operation

| Operation | On Retry | Protection Needed |
| --- | --- | --- |
| GET/list page | Usually no side effect | Preserve token/filter/snapshot |
| Create resource | Side effect may have occurred | `UNKNOWN_OUTCOME` → observe first |
| Update resource | Partial or stale write possible | ETag/CAS, observe and compare |
| Delete resource | Deletion may have started | `DELETING` → verify UID/finalizer |
| Publish event | May have published without ACK | Stable event ID/outbox + consumer dedup |
| Rotate secret | Sensitive side effect | Operation tracking; never blindly retry |

## 15. Exponential Backoff and Jitter: Mitigating Retry Storms

Retry loops without delays can crush an already struggling provider. Exponential backoff widens intervals between attempts:

~~~text
delay_n = min(cap, base × 2^n)
~~~

Yet if all workers retry at 1, 2, 4, 8 seconds, they synchronize into spikes. **Jitter** adds randomness to spread load out.

### Full Jitter

~~~text
delay_n = random(0, min(cap, base × 2^n))
~~~

Example with `base=1s, cap=30s`:
- Attempt 1: random 0–1s.
- Attempt 2: 0–2s.
- Attempt 3: 0–4s.
- Attempt 4: 0–8s.
- Subsequent attempts capped at 30s.

Illustrative numbers; policies should reflect latency, quotas, `Retry-After`, and deadlines.

### Combining Retry-After with Backoff

When a provider returns `Retry-After`, the delay must never be shorter than that instruction. You can add positive jitter past the allowed timestamp so clients don't all wake up simultaneously:

~~~text
effectiveDelay = retryAfter + jitter(0, spread)
~~~

When the provider omits the header, use bounded exponential backoff + jitter. Never apply negative jitter that fires earlier than `Retry-After`.

### Bounding Attempts and Elapsed Time

Every operation needs:
- `maxAttempts`.
- `maxElapsedTime` or `deadline`.
- `maxRetryBudget` per provider/account/tenant.
- `perAttemptTimeout`.
- `Retry-After` upper bound/validity policy.
- Allowed retryable error categories.
- Escalation rules when budget runs out.

When the deadline expires, the job can transition to `DEADLINE_EXCEEDED` or `NEEDS_ATTENTION`, retaining resource/operation evidence for investigation. Never auto-delete resources just because a retry budget ran out.

## 16. Multi-Layer Retry Budgets: Avoiding Attempt Multiplication

A common pitfall:
- Workflow retries 3 times.
- Adapter retries 3 times.
- HTTP client retries 3 times.
- Proxy/service mesh retries 2 times.

Total requests can reach 54 for a single logical call, amplifying provider load.

**Designate one primary retry policy owner.**
- Workflow/scheduler owns durable retries tied to deadlines, operation states, and quotas.
- Adapter normalizes errors and returns `retryAfter`, `retryable`, provider request IDs, and evidence.
- HTTP client performs only tightly bounded safe connection retries counted toward the shared budget.
- Proxy/service mesh must not uncontrollably retry side-effecting requests.

Record both `attemptId` and actual `providerCallCount`; never count only workflow runs.

Example 10-minute workflow deadline:
- Provider call timeout max 5 seconds.
- Total retry budget for list/read is 8 attempts.
- Create sends one logical command; retries after timeout must pass through verification.
- If the rate limiter requires a 60-second wait, that wait also consumes the deadline.

Illustrative budget. Retries, waiting-for-capacity, and verification all draw from the same operation deadline.

## 17. Idempotency and Unknown Outcomes: Prerequisites for Safe Write Retries

Retrying reads is usually easy; retrying writes (create/update/delete) requires answering:
- Does the provider support idempotency tokens?
- What is the token's scope and TTL?
- What error returns if the same token is sent with a different payload?
- Does the resource have a stable logical key and unique constraint?
- Is there an API to query operation/request IDs?
- Can resources be read by owner, tenant, tags, UID, and version?

A write contract should distinguish:

~~~typescript
type Submission =
  | { kind: "APPLIED"; resourceRef: ResourceRef }
  | { kind: "ACCEPTED"; providerRequestId: string }
  | { kind: "UNKNOWN_OUTCOME"; operationKey: string }
  | { kind: "REJECTED"; code: string; retryable: false };
~~~

If Create times out:
1. Persist `UNKNOWN_OUTCOME` and the stable operation key.
2. Query the provider operation/resource by request ID or logical key.
3. Verify tenant, account, owner, resource UID, and effective configuration.
4. If the right resource was already created, record evidence.
5. If confirmed uncreated and safe to retry per contract, retry with the exact same key.
6. If owner/resource is unclear or the API hasn't converged, continue verifying or escalate manually.

**Never rename and recreate to dodge conflicts.** That creates duplicate DBs, higher costs, and orphaned resources.

## 18. Concurrency Control: Rate Limits Do Not Replace Semaphores

Suppose an API permits 10 requests/second, yet each request takes 30 seconds. Without concurrency caps, hundreds of open requests pile up, exhausting sockets, memory, and outstanding quotas.

Combine:
- Rate limiter: how fast requests start.
- Semaphore: max concurrent in-flight requests.
- Per-resource lock: prevents two conflicting mutations on one resource.
- Per-account/tenant pool: isolates blast radius.
- Queue: buffers tasks awaiting permits.
- Deadline: prevents tasks from waiting indefinitely.

~~~mermaid
flowchart TD
    Q["Provider operation queue"] --> F["Fair scheduler"]
    F --> P{"Policy/quota valid?"}
    P -->|No| D["BLOCKED / WAITING_POLICY"]
    P -->|Yes| R{"Rate token available?"}
    R -->|No| W["WAITING_RATE"]
    R -->|Yes| C{"Concurrency permit available?"}
    C -->|No| W2["WAITING_CAPACITY"]
    C -->|Yes| CALL["Call provider"]
    CALL --> RESULT{"Outcome"}
    RESULT -->|Success| DONE["Persist result"]
    RESULT -->|429| RL["Honor Retry-After"]
    RESULT -->|Transient| RETRY["Bounded backoff"]
    RESULT -->|Unknown write| VERIFY["Verify side effect"]
    RL --> W
    RETRY --> W
    VERIFY --> DONE
~~~

Limiter permits must be released when requests finish, even on errors. When a worker dies, leases/semaphores must auto-expire or use fencing so permits never leak permanently.

## 19. Circuit Breakers, Bulkheads, and Adaptive Concurrency

### Circuit Breakers

A circuit breaker temporarily pauses requests to a provider when errors exceed a threshold:

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Errors exceed threshold
    OPEN --> HALF_OPEN: Cooldown elapsed
    HALF_OPEN --> CLOSED: Probe succeeds
    HALF_OPEN --> OPEN: Probe fails
~~~

- **Closed:** requests flow through the limiter.
- **Open:** reject or reschedule at the scheduler; stop hammering the failing provider.
- **Half-open:** allow only a limited number of probes to test recovery.

Never trip circuits on `POLICY_DENIED` or `INVALID_INPUT`; those are not outages. Track errors per provider/operation class so one broken endpoint doesn't trip circuits for unrelated healthy APIs.

### Bulkheads

Separate pools for Git list scans, cloud creates, and Kubernetes observations so one workload cannot exhaust threads/connections for others. Isolate by provider/account or operation where blast radius demands it.

### Adaptive Concurrency

You can lower concurrency when p95/p99 latency climbs or the provider returns `429/503`, and gradually raise it when stable. Define explicit min/max bounds and quota caps to avoid oscillation. This is an enhancement; hard safe limits and backpressure are still required.

## 20. Partial Failures and Batch Operations

A list page returns 100 records; 98 upsert cleanly while 2 fail schema validation. A batch API may return partial success. Do not:
- Drop the whole page if 98 records committed while checkpoint state is unclear.
- Mark the scan complete while 2 records remain unprocessed.
- Retry the entire batch causing duplicate side effects if the provider isn't idempotent.

Handle per contract:
- Atomic batch: all succeed or roll back.
- Partial batch: response reports per-item statuses.
- Best-effort import: save successes, quarantine failed records; scan cannot be marked fully verified.
- Dead-letter items: preserve ID, error, source revision, and retry policy.

Checkpoints can persist the page token alongside per-item error states in a transaction; the scan finishes as `COMPLETED_WITH_ERRORS` rather than `COMPLETED`. Repair jobs reprocess failed items within budget. Never pretend full success from the initial scan.

## 21. API Pagination Combined with 429 and Transient Retries

A scan can hit 429 on page 15. Retries must keep the exact same page token and query scope. Never jump back to page 1 unless the token expired or the provider mandates restarting.

~~~typescript
async function fetchPageWithPolicy(scope: Scope, pageToken: string | undefined, deadline: Date) {
  let attempt = 0;
  while (true) {
    await limiter.acquire({
      provider: scope.provider,
      quotaKey: scope.quotaKey,
      operation: "list",
      weight: 1,
      deadline
    });

    try {
      return await provider.list({ scope, pageSize: 100, pageToken, timeoutMs: 5000 });
    } catch (error) {
      const normalized = classifyProviderError(error, {
        operation: "READ",
        hasSideEffect: false
      });

      if (!normalized.retryable || attempt >= 6) throw normalized;

      const delay = computeBackoff({
        attempt,
        retryAfter: normalized.retryAfter,
        baseMs: 500,
        capMs: 30000
      });

      if (Date.now() + delay >= deadline.getTime()) throw new DeadlineExceeded();

      await durableScheduler.deferCurrentStep(delay);
      attempt += 1;
    }
  }
}
~~~

Pseudocode; limiter, provider client, and scheduler are illustrative. Production workflows should not sleep long inside workers; persist `nextAttemptAt/nextVerifyAt` durably. Every retry preserves the same filter, cursor, and scope. Timeouts and deadlines must use a consistent clock source.

### When a Page Token Expires Mid-Retry

A provider might return `INVALID_CURSOR` or `410 Gone`. Handling:
1. Verify whether the token genuinely expired per contract.
2. If a snapshot/change cursor exists, recover from the supported snapshot/checkpoint.
3. Otherwise, start a new scan generation and run a controlled full resync.
4. Deduplicate by stable resource ID/revision.
5. Mark the old scan `EXPIRED/INCOMPLETE`; never stitch pages from two snapshots without tracking generation.
6. Preserve audit trails and projection freshness.

## 22. Retrying Pagination Differs from Retrying Side Effects

| Operation | On Retry | Protection Needed |
| --- | --- | --- |
| GET page with valid cursor | Usually safe to retry | Keep token/filter/snapshot |
| GET page with expired cursor | Do not retry token infinitely | Generation-tracked restart/resync |
| Upsert projection by resource ID | Safe to repeat if idempotent | Source revision/CAS |
| Publish page-completed event | May emit twice | Stable event ID/outbox |
| Create cloud resource | Never blindly retry | Idempotency key + observe |
| Update resource | May be stale | ETag/resourceVersion + compare |
| Delete resource | Deletion may have started | `DELETING` + verify UID/retention |

**Retryability ties to operation semantics**, not HTTP status alone. For the same HTTP 504: GET list can retry; Create database demands unknown-outcome verification.

## 23. Admission Control: Do Not Accept Work Beyond Processing Capacity

When a provider is rate-limiting, an IDP could still keep accepting jobs until queues blow up. Admission control must check:
- Does the provider/account still have budget?
- Does the tenant still have active quota?
- Has queue age/size breached SLOs?
- Is the operation deadline feasible?
- Are expected capacity and concurrency permits available?
- Is this a foreground developer request or a background full scan?
- Should we return `429/503` or `202 WAITING_CAPACITY` per contract?

**`202 Accepted`** is valid only when the job is durably persisted and the system has a realistic plan to run it. If queues are overloaded, reject early with `429/503` and retry guidance rather than accepting work for developers to wait indefinitely.

Per-worker caps multiply by replica count. For example, 10 workers × 5 concurrent requests = 50 outstanding calls. If the provider allows only 20, a local cap of 5 fails when scaled out. Distributed quotas/schedulers must budget across the total per provider/account.

## 24. Rate-Limit Headers and Feedback Loops

When a provider returns `remaining=0`, `resetAt`, or quota headers, adapters can update limiter state if the data is trustworthy. Watch out:
- Headers may apply to an app token rather than an account.
- One endpoint may share a bucket with another endpoint.
- Headers may be missing or inaccurate; never rely solely on them.
- Never sum `remaining` across responses as if each response were an independent bucket.
- `resetAt` can be epoch seconds, HTTP dates, or custom units; adapters normalize.
- Never store headers containing credentials or sensitive data.

Feedback loop: observe response → normalize quota scope/reset → update limiter → scheduler lowers concurrency/defers tasks → metrics track → reconcile as provider recovers.

## 25. Observability: Measuring Pagination, Quotas, Retries, and Outcome Quality

| Metric | Question |
| --- | --- |
| `provider_requests_total{provider,operation,result}` | How many requests succeeded/failed? |
| `provider_request_duration_seconds{provider,operation}` | What is p95/p99 latency? |
| `provider_rate_limited_total{provider,scope,operation}` | Which bucket is hitting 429? |
| `provider_retry_attempts_total{provider,reason}` | Why are retries firing, and how fast are they growing? |
| `provider_retry_delay_seconds{provider,reason}` | How long do retries wait? |
| `provider_concurrency_inflight{provider,operation}` | How many concurrent requests are active? |
| `provider_circuit_state{provider,operation}` | Is any circuit open/half-open? |
| `pagination_pages_total{provider,resource_type}` | How many pages have been read? |
| `pagination_items_total{provider,resource_type}` | How many records were processed? |
| `pagination_scan_duration_seconds{provider}` | How long do full scans take? |
| `pagination_checkpoint_age_seconds{provider}` | Are checkpoints stalling? |
| `pagination_cursor_expired_total{provider}` | Are cursor expirations spiking? |
| `pagination_stalled_total{provider}` | Are tokens/pages failing to advance? |
| `sync_records_failed_total{provider,reason}` | How many items entered quarantine? |
| `unknown_write_outcomes_total{provider,operation}` | How many unverified side effects remain? |
| `idp_time_to_verified_ready_seconds{template}` | How long do developers wait for usable results? |

Metric labels must stay low-cardinality; never put raw cursors, repository IDs, emails, operation IDs, or resource UIDs into labels. Access-controlled logs/traces can include correlation IDs, page numbers, cursor hashes, scan IDs, provider request IDs, and redacted quota scopes.

### Never Measure Only Request Success Rate

A scan can achieve 99.9% request success while missing 20% of records due to offset pagination. Track:
- Items read vs. inventory/reconciliation totals.
- `COMPLETED` vs. `COMPLETED_WITH_ERRORS` scans.
- Cursor expirations and restart counts.
- Duplicate/owner mismatches.
- Queue age, retry amplification, and time-to-ready.
- Background scan quota vs. foreground operations.

## 26. Runbook: Provider Returns Sustained 429s

1. Identify provider, endpoint, quota scope (app/account/tenant/installation), and start time.
2. Inspect `Retry-After`/rate-limit headers and error bodies; never assume one global bucket.
3. Audit request rates, concurrency, page sizes, SDK retries, and service mesh retries for amplification.
4. Throttle concurrency/admission for the affected scope; preserve critical capacity via priority/fairness.
5. Schedule jobs via durable `nextAttemptAt`; never sleep workers for minutes.
6. Separate reads/lists from creates/deletes; prioritize read-only verification if side effects need checking.
7. Watch queue age, deadlines, reset windows, and tenant fairness.
8. Once the provider recovers, open circuits via half-open probes; ramp load gradually.
9. Reconcile interrupted scans, expired cursors, and unknown-outcome operations.
10. Document root cause: wrong quota mapping, oversized pages, fan-out bursts, or retry storms; update budgets/tests.

Never rotate tokens/credentials repeatedly to "dodge" rate limits; that can violate app/account quotas and complicate incident investigation.

## 27. Runbook: Pagination Scan Stalled or Missing Records

1. Identify scan ID, provider scope, filter/sort, page size, cursor hash, and checkpoint revision.
2. Check for repeating or expired page tokens, or tokens tied to a different filter/scope.
3. Verify checkpoints commit atomically with page data; check record counts per page and transaction failures.
4. Compare resource IDs/revisions in the projection against the authoritative source/inventory.
5. If snapshot/cursor remains valid, resume from the exact checkpoint.
6. If the token expired, open a new scan generation; never stitch old pages with a new snapshot unmarked.
7. Dedup/upsert using provider resource ID + source revision; never dedup by display name alone.
8. Quarantine records with owner/tenant ambiguity; never auto-assign teams.
9. Once the full scan finishes, run reconciliation for missing/extra resources.
10. Publish `lastVerifiedAt`, scan generation, and partial/complete status to consumers.

A `COMPLETED_WITH_ERRORS` scan must never be surfaced as "catalog fully synced."

## 28. Scenario Exercises

### Exercise 1 — Offset Pagination Misses Records

An API returns 100 records per page via offset. Between reading page 1 and page 2, a record at the start of the list is deleted. What can happen?

**Hint:** offsets shift, causing records to be skipped or duplicated. Prefer cursors/snapshots or keyset pagination; otherwise deduplicate by ID, use overlap windows, and run periodic full reconciliation.

### Exercise 2 — 429 After Page 15

A scan has read 14 pages; page 15 returns 429 with `Retry-After: 45` seconds. What does the worker do?

**Hint:** keep the exact page token/filter/scope, reschedule at least 45 seconds out within the deadline, through the limiter and retry budget. Never restart at page 1 or ignore `Retry-After`.

### Exercise 3 — Worker Dies After Saving Checkpoint

A worker receives page 37, writes page 38's checkpoint before upserting records, then crashes. Consequence?

**Hint:** page 37 can be lost permanently. Commit page data and checkpoint in the same transaction, or use idempotent replay from the prior checkpoint.

### Exercise 4 — 20 Workers with Local Limiters

Each worker is configured for 10 req/s against a 50 req/s provider quota. What happens when scaling to 20 workers?

**Hint:** potential aggregate rate of 200 req/s. Needs a shared distributed limiter/scheduler, accurately scoped quota keys, and concurrency caps.

### Exercise 5 — POST Create Times Out, Provider Returns 504

Can `CreateDatabase` be retried immediately under a different name?

**Hint:** no. Keep `UNKNOWN_OUTCOME`, query request ID/stable resource key, verify owner/account/UID before retrying.

### Exercise 6 — 403 While Listing Repositories

One organization returns 403 while all other organizations succeed. Should the entire scan fail?

**Hint:** depends on completeness contracts. You can record a partial scan, quarantine the 403 scope, and report clearly—never mark complete. Distinguish user permissions from adapter config defects.

### Exercise 7 — Cursor Expires After 10 Hours

The provider returns `INVALID_PAGE_TOKEN`; checkpoint sits at page 800. How to recover?

**Hint:** inspect snapshot/change cursor and provider semantics. If expired, start a new scan generation/full resync; deduplicate by ID/revision and mark the old scan incomplete.

### Exercise 8 — Stacked Retry Layers

Workflow retries 3 times, adapter retries 3 times, SDK retries 4 times. Maximum provider requests if every retry fires?

**Hint:** 36 (3 × 3 × 4). Designate one primary retry owner, audit SDK/proxy retries, and log provider call counts.

### Exercise 9 — Circuit Breaker Opens on 403s

A circuit breaker counts every 4xx as a provider failure, opening when many users hit policy denials.

**Hint:** business errors differ from dependency health. 403 policy denials must not open circuits; count only appropriate provider/network failures.

### Exercise 10 — Background Scan Exhausts Quota

A full inventory scan consumes the entire Git API quota, blocking developers from creating repositories.

**Hint:** global budgets, reserved foreground capacity, tenant fairness, background concurrency caps, adaptive scans, and priority that respects policy.

## 29. Checklist for Building Adapters Resilient to Pagination and Provider Failures

1. Identify all quota dimensions: app, installation, account, endpoint, tenant, operation, and concurrency.
2. Pick pagination strategy per contract: offset, cursor, keyset, snapshot, or change feed.
3. Keep filters, sorting, and scope stable across pages.
4. Bound page size, total pages, records, bytes, and scan deadlines.
5. Handle snapshots/revisions, cursor expiry, duplicates, and mid-scan mutations.
6. Commit page data and checkpoints atomically or use idempotent replay.
7. Detect repeated/stalled cursors and incomplete scans.
8. Separate full scans, incremental scans, targeted refreshes, and repair scans.
9. Use distributed rate limiters whenever multiple workers share a quota.
10. Combine rate token buckets with concurrency semaphores; neither replaces the other.
11. Partition global/provider/account/tenant budgets and preserve fairness for foreground traffic.
12. Parse `Retry-After` and rate headers per each provider's semantics.
13. Classify errors by status, provider code, read/write semantics, and side-effect ambiguity.
14. Exponential backoff with jitter, caps, max attempts, elapsed-time budgets, and deadlines.
15. Pick one primary retry owner; count SDK/proxy retries inside the budget.
16. On write timeouts, transition `UNKNOWN_OUTCOME` → observe before retrying.
17. Enforce stable idempotency keys, resource UIDs, owners, and expected versions.
18. Apply circuit breakers, bulkheads, backpressure, and admission control.
19. Durable schedulers store `nextAttemptAt/nextVerifyAt`; never sleep long in workers.
20. Explicitly record partial failures; never mark partially failed scans complete.
21. Track metrics for requests, 429s, retry delays, concurrency, page progress, cursor expiry, checkpoint age, and time-to-ready.
22. Maintain runbooks to resume scans, handle 429s, and reconcile unknown outcomes.
23. Test crashes/restarts, token expiry, offset shifts, 429, 503, 403, 504, duplicates, and concurrency.
24. Surface freshness and completeness transparently to portal/catalog consumers.

## Key Takeaways

**Pagination, rate limiting, and retries form a single unified load and reliability control system.** Pagination splits huge datasets into manageable chunks; rate limiters and concurrency controls protect providers, quotas, and neighboring tenants; classified retries with backoff, jitter, and deadlines weather transient failures without sparking request storms. Durable checkpoints, idempotency, and reconciliation ensure progress resumes without losing data or duplicating side effects.

For an Internal Developer Platform, **read via appropriate cursors/snapshots → commit data and checkpoints safely → acquire quota/concurrency permits → classify errors by read/write semantics → retry within budget → verify unclear side effects → reconcile inventory and publish freshness**. When these mechanisms work together, service catalogs and golden paths stay reliable even when Git, CI, Kubernetes, or cloud providers slow down, rate-limit, or suffer transient outages.
