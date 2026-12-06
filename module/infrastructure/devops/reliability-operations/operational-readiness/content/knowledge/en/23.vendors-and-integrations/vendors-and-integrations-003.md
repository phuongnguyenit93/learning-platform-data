# Verifying Rate Limits, Quotas, and Throttling Behavior

A production service typically depends on vendor APIs, SaaS platforms, cloud services, or data platforms. An integration may work properly during testing yet fail when traffic rises, a batch job runs concurrently, a monthly quota nears exhaustion, or the vendor changes its limit policies. If clients retry every error immediately, a temporary limit can escalate into a retry storm, driving up costs and prolonging outages.

Before promoting an integration to production, teams must verify **rate limits, quotas, concurrency limits, burst allowances, reset windows, and rejection behavior**. Teams need to know at what scope limits apply, how the provider signals them, which requests are safe to retry, how long to wait, which data counts toward quotas, and how to operate when limits are hit. This information must be verified against contract/API documentation, account configurations, and controlled testing.

In an Operational Readiness Review (ORR), evidence must demonstrate that the system can operate within known limits, detect quota exhaustion risk early, shed load upon throttling responses, protect critical requests, and recover in a controlled manner once limit windows reset.

## 1. Distinguishing rate limits, quotas, and concurrency limits

Providers often enforce multiple distinct limit types. Do not collapse everything into a single "requests per second" figure.

| Limit type | Meaning | Example |
|---|---|---|
| Rate limit | Number of requests accepted within a time window | 100 requests per second |
| Burst limit | Short-term spike of requests accepted beyond steady rate | Allows a burst of 200 requests before the token bucket drains |
| Quota | Total volume of resources or operations permitted in a period | 2 million API calls per month |
| Concurrency limit | Number of simultaneously active requests or jobs | Maximum 20 active export jobs |
| Throughput limit | Volume of data or processing units within a time window | 50 MB per second or 10,000 records per minute |
| Payload/size limit | Maximum size of a request, response, or object | 10 MB per request |
| Daily/monthly spend cap | Maximum expenditure or spend alert threshold | Monthly API budget |

Rate limits typically govern speed; quotas govern total consumption over a period; concurrency limits cap active work in flight. A client may stay below its rate limit yet exhaust its monthly quota. Conversely, plenty of overall quota may remain while excessive simultaneous requests still trigger rejections.

Providers may layer multiple limits simultaneously—by IP, API key, user, project, tenant, endpoint, region, or the entire organization. Identify the scope of each limit to predict impact when multiple services share credentials.

## 2. Verifying the source and scope of limits

Do not rely on examples in public documentation if your contract or service tier carries different limits. Gather data from:

- Official API documentation and quota reference pages.
- Contracts, support tiers, and terms of service.
- Tenant/project/account administration consoles.
- API key, subscription, or plan configurations.
- Confirmations from account representatives or provider support.
- Actual headers and responses observed in test environments.
- Historical usage, billing, and integration incident logs.

For each limit, document:

- Limit name and unit of measurement.
- Current value and maximum requestable level.
- Scope: account, project, credential, endpoint, resource, or tenant.
- Window: second, minute, hour, day, month, or rolling window.
- Reset or refill semantics.
- Whether burst allowance exists.
- How failed requests, retries, and rejected requests are counted.
- Behavior when limits are exceeded.
- How to view usage and data refresh latency.
- Quota increase request process and turnaround time.

If a provider does not publish specific limits, log this as an assumption or unknown, request confirmation via support, and configure conservative internal limits. Never assume "no published quota" means "unlimited."

## 3. Understanding shared quota scopes

Quotas may be shared across multiple applications or environments. For example, sharing an API key across production, staging, and batch reporting allows a test run to consume the quota of live business transactions.

Teams must verify:

- Do production and non-production share a project or credentials?
- Do multiple microservices share a rate bucket?
- Are quotas calculated per customer tenant or across the entire organization?
- Do different endpoints share a global quota pool?
- Do batch jobs and interactive requests compete for resources?
- Do retries from multiple replicas draw from the same bucket?
- Are there separate quotas per region or model/resource?

Prefer isolating credentials, projects, or quota pools by environment and workload where supported by the provider. Where isolation is impossible, enforce internal admission control to allocate quotas and protect critical flows.

Do not assume each replica gets its own quota. If all replicas share an API key, the provider likely counts them together. Horizontally scaling clients without a distributed limiter can push aggregate traffic past the limit even when every individual replica stays under its local threshold.

## 4. Time windows and reset semantics

Rate limits may use fixed windows, sliding windows, token buckets, or leaky buckets. The algorithm dictates when clients can safely resume sending requests.

| Mechanism | How it works | Operational consequence |
|---|---|---|
| Fixed window | Counts requests in fixed intervals then resets | Bursts can occur at boundaries between two windows |
| Sliding window | Counts requests in a rolling window | Reflects recent load more smoothly |
| Token bucket | Tokens replenish at a fixed rate; requests consume tokens | Permits bursts up to bucket capacity |
| Leaky bucket | Requests drain/process at a steady rate | Smooths bursts but can increase queueing delay |

Daily or monthly quotas may reset in UTC, the account's local timezone, signup anniversary date, or billing cycle. Some limits use a rolling 24-hour window rather than midnight resets.

Runbooks must specify exact timezones and reset semantics. Do not instruct operators to "wait until the next day" without knowing the actual reset time. Nor assume a monthly quota reset automatically resumes throttled requests; queues and workflows require explicit resumption mechanisms.

## 5. Distinguishing soft limits and hard limits

Some platforms warn when approaching quotas while allowing traffic to continue; others reject requests immediately upon hitting the threshold.

- **Soft limit:** warning or initial throttling threshold where traffic may continue under certain conditions.
- **Hard limit:** maximum ceiling beyond which subsequent requests are rejected or resources are denied.
- **Budget alert:** spending notification that does not necessarily block requests.
- **Billing cap:** spending limit that may block or degrade service when reached.

Do not confuse budget alerts with technical quotas. An account may have remaining API quota yet hit a billing cap, or have remaining budget yet hit a concurrency limit.

For each threshold, define alerts at 50%, 70%, 85%, or levels calibrated to consumption velocity and quota increase lead time. These percentages are illustrative only. A batch job can drain quota rapidly and require earlier alerts.

## 6. Interpreting provider throttling responses

HTTP 429 Too Many Requests typically signals that a client has sent too many requests within a given window. However, some APIs use custom error codes or response bodies to distinguish rate limits, quota exhaustion, concurrency limits, and billing restrictions.

Clients must parse:

- HTTP status code.
- Error code or error type in the response body.
- `Retry-After` if provided.
- Rate-limit headers such as limit, remaining, and reset if present.
- Provider request ID/correlation ID.
- Scope or name of the tripped quota if returned by the API.

Specific header names vary across providers. Do not hardcode one provider's header names across all integrations. Adapters should normalize signals into an internal model while retaining necessary raw responses for troubleshooting.

Illustrative response example:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 8
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 0
X-RateLimit-Reset: 1796127600
Content-Type: application/json
~~~

~~~json
{
  "error": {
    "code": "rate_limit_exceeded",
    "message": "Request rate is above the allowed limit",
    "request_id": "req-8f31"
  }
}
~~~

This is a generic example, not a guarantee of any specific provider's headers or schema. `Retry-After` may specify seconds or an HTTP date per applicable standards; clients must parse both formats correctly.

## 7. Distinguishing rate limiting from other errors

Not every HTTP 429 requires the same handling, and not every transient error is throttling.

| Response | Possible meaning | Handling approach |
|---|---|---|
| 429 | Rate limit or request burst | Respect `Retry-After`, slow down, and retry under control |
| 403 with quota code | Quota exhausted, disallowed plan, or missing entitlement | Check quota/plan; do not retry continuously |
| 402 or billing error | Payment issue or billing cap | Escalate to billing/account owner |
| 409 or concurrency error | Conflict or active job limit reached | Check operation status and reduce concurrency |
| 413 | Payload exceeds allowed size | Split payload or reduce size |
| 5xx | Provider server error | Bounded retry based on idempotency and backoff |
| 401 | Invalid/expired credential | Check auth and rotation; do not retry as throttling |
| 400/422 | Invalid request or schema violation | Fix request; do not retry unchanged |

Status codes tell only part of the story. Use error codes and provider documentation for accurate classification. If the tripped limit type cannot be identified, log an `unknown` state and escalate instead of retrying infinitely.

## 8. Designing retries with backoff and jitter

When throttled, immediate retries usually worsen the condition. Many clients retrying simultaneously create a secondary burst the instant quota refills.

A standard strategy:

1. Prioritize the wait duration returned by the provider.
2. Otherwise, use exponential backoff.
3. Add jitter to spread requests across clients.
4. Cap retry attempts and total wait duration.
5. Respect business deadlines.
6. Stop retrying when errors indicate a hard quota or invalid request.
7. Enqueue or defer work if it cannot complete immediately.

Example formula:

\[
delay_n = \min(maxDelay,\ baseDelay \times 2^n) + jitter
\]

Jitter can be randomized over an appropriate range so clients do not synchronize retries. If the provider returns `Retry-After`, do not retry before that timestamp; positive jitter may be added to avoid simultaneous re-sends.

Illustrative pseudocode:

~~~text
for attempt in 1..maxAttempts:
    response = call_provider(request)
    if response.success:
        return response

    if response.is_permanent_error:
        fail_without_retry()

    if response.is_rate_limited:
        delay = response.retry_after
                 or exponential_backoff_with_jitter(attempt)
        defer_until(delay)
        continue

    if response.is_retryable and request.is_idempotent:
        defer_until(exponential_backoff_with_jitter(attempt))
        continue

    fail_or_manual_review()
~~~

This is pseudocode, not a drop-in implementation. Apply deadlines, cancellation, retry budgets, and idempotency per business workflow.

## 9. Never blindly retry requests with side effects

A request timeout or 429 does not always prove an operation did not execute. Proxies, gateways, or client libraries can obscure true state.

For requests that create payments, place orders, send emails, or write data:

- Use a stable idempotency key tied to the same business intent.
- Persist the operation ID and provider request ID.
- Query operation status before resending if outcomes are uncertain.
- Distinguish retrying the same operation from creating a new operation.
- Reconcile requests left in pending/unknown states.

If a provider guarantees that 429 responses are returned before request processing, document that guarantee from official documentation and test it. Without a guarantee, never infer execution state from status codes alone.

## 10. Client-side rate shaping

Do not wait for provider rejections before reducing load. Clients should shape requests before sending:

- Token bucket or leaky bucket in the adapter.
- Semaphores to bound concurrency.
- Queues to smooth bursts.
- Admission control to reject or defer low-priority work.
- Per-tenant fairness so one customer cannot exhaust shared quota.
- Centralized/distributed limiters when multiple replicas share a quota.

Internal limits should sit safely below provider quotas to leave headroom for other traffic, variance, and measurement lag. Headroom margins should reflect real traffic, quota feedback delay, and credential sharing scope.

Local per-replica limiters cannot keep aggregate system load under quota. With 10 replicas each allowing 80 requests/second, total load can hit 800 requests/second against a shared quota of 100. Use a distributed limiter, quota allocation, or shared egress gateway.

## 11. Managing concurrency and long-running jobs

Some APIs limit concurrent jobs rather than requests/second—for instance, export jobs taking 10 minutes with a cap of 5 active jobs.

For this limit type:

- Use semaphores or worker pools to bound active operations.
- Track job status and poll at permitted intervals.
- Use callbacks/webhooks if supported by the provider.
- Do not start a new job while the prior operation's status is unknown.
- Implement timeouts, cancellation, and cleanup for stalled jobs.
- Allocate slots by tenant or priority.

Excessive polling can consume rate limits on its own. If job status endpoints have separate quotas, configure polling cadences and exponential backoff when statuses remain unchanged.

## 12. Managing periodic consumption quotas

Daily and monthly quotas require forecasting and usage trend tracking rather than reacting only to rejections.

Track:

- Current usage and maximum quota.
- Hourly/daily burn rates.
- Forecasted time to threshold.
- Usage by service, tenant, endpoint, and workload.
- Projected spend and billing caps.
- Success, throttled, and rejected request rates.
- Upcoming batch jobs and expected demand.

Alert on both percentage consumed and remaining time in the window. If 80% of a monthly quota is consumed within the first 5 days, a burn-rate alert is far more useful than waiting until the final day.

If a provider's usage API has reporting lag, document that lag. Never assume near-real-time accuracy when the console updates only every few hours.

## 13. Prioritizing workloads when quota is scarce

When approaching quota, not all requests hold equal value. Predefine allocation policies:

| Workload class | Example | Applicable policy |
|---|---|---|
| Critical transactions | Payment confirmation, order status updates | Reserve capacity and assign high priority |
| Customer-facing reads | Status lookups, display data | Cache or rate-limit per tenant |
| Background processing | Periodic sync, enrichment | Throttle or defer |
| Batch/reporting | Large reports, backfills | Schedule off-peak or pause |
| Non-production | Testing | Use isolated quota or strict caps |

Policies must honor customer obligations and business owner decisions. Never arbitrarily drop small tenants or contracted requests to favor large tenants without explicit policy.

Fairness prevents one tenant or batch job from monopolizing shared quota. Consider weighted fair queueing, per-tenant token buckets, or reservations for critical workloads.

## 14. Behavior upon quota exhaustion

Once a hard quota is exhausted, continuous retries are futile and can increase cost or load. Runbooks must distinguish:

- Short-window resets: defer until reset time.
- Daily/monthly quotas: assess demand, billing, and quota increase feasibility.
- Purchasable quota: engage account/billing owner per procedure.
- Concurrency limits: wait for active operations to complete or shed active jobs.
- Billing caps: check payment methods, budget approvals, and policies.
- Quotas cannot be raised immediately: activate approved degraded modes or fallback providers.

Never spin up extra API keys to bypass quotas if provider terms prohibit it or if quotas are enforced at the organization level. Splitting credentials adds no real capacity and may violate contracts.

## 15. Fallbacks and degraded modes

When a provider cannot accept additional requests, the application can:

- Serve cached data if staleness is acceptable.
- Fail over to a tested backup provider.
- Enqueue work for deferred processing.
- Temporarily disable non-essential features.
- Return clear degraded responses.
- Use controlled manual workflows.
- Fail fast on new requests instead of hanging until timeout.

Fallbacks require checking consistency and equivalence. Two providers may differ in schema, semantics, pricing, regions, data residency, or idempotency behavior. Do not route traffic to a backup provider solely because its endpoint responds.

When queueing, enforce backlog limits, retention, retry schedules, and handling if quotas do not reset in time. Never accept unbounded work without storage capacity or business deadlines.

## 16. Circuit breakers and bulkheads

Circuit breakers stop clients from calling providers that are persistently rejecting or failing requests:

- **Closed:** requests flow normally.
- **Open:** requests are blocked or routed to fallback during cooldown.
- **Half-open:** limited probe requests test whether the provider has recovered.

429 throttling may require shaping by quota scope rather than tripping a circuit breaker across the entire integration. If one endpoint is rate-limited while others stay healthy, a provider-wide breaker causes unnecessary disruption.

Bulkheads isolate resources by provider, tenant, or workload class so one slow integration cannot exhaust all service threads, connections, or workers.

Breaker thresholds, cooldowns, and half-open probes must match latency, error types, and retry policies. Do not group validation or authentication errors with provider overload when semantics differ.

## 17. Controlling polling, webhooks, and data synchronization

Integrations often generate auxiliary traffic beyond core business requests:

- Polling operation status.
- Syncing lists or metadata.
- Provider health check endpoints.
- Webhook retries when callbacks go unacknowledged.
- Reconciliation jobs.
- Token refreshes or credential validation.

These calls can consume quota as well. Allocate dedicated budgets or include them in total quota calculations.

For webhooks, verify retry policies, timeouts, signatures, event IDs, and delivery ordering. Consumers must be idempotent because providers may redeliver events. If your webhook receiver throttles incoming events, the provider may retry on its own schedule and cause a burst upon recovery.

## 18. Protecting critical requests via quota reservation

If the provider supports multiple credentials or quota pools, dedicate a pool to critical flows. With only a shared quota, an internal gateway can reserve capacity for priority workloads.

Reference allocation model:

| Pool | Purpose | Rule |
|---|---|---|
| Critical reserve | Core transactions | Restricted to defined request types |
| Interactive | User requests | Rate-limited by tenant and priority |
| Background | Sync and enrichment | Deferrable under high load |
| Batch | Backfills and reporting | Scheduled; paused when quota runs low |
| Non-production | Testing | Isolated quota or strict caps |

Internal reservations do not create additional provider quota. They only partition existing quota and must account for aggregate traffic across all applications sharing the account.

## 19. Controlled limit testing

Do not wait for production to hit quota for the first time to discover how clients behave. Testing should cover:

1. Baseline load below rate limits.
2. Ramping load to throttling thresholds in sandboxes or authorized environments.
3. Verifying actual status codes, error codes, and headers.
4. Verifying clients honor `Retry-After`.
5. Verifying exponential backoff and jitter spread retries.
6. Verifying permanent errors (invalid requests, bad credentials) are not retried.
7. Testing idempotency when responses drop or time out.
8. Testing concurrency limits and job polling.
9. Simulating hard quota exhaustion via mocks/sandboxes.
10. Verifying usage, forecast, and quota threshold alerts.
11. Testing degraded modes, queues, and resumption after reset.
12. Confirming logs do not expose tokens, secrets, or sensitive payloads.

Never generate load exceeding limits against production accounts without explicit provider and organizational authorization. Use sandboxes, mock servers, or dedicated test quotas. Load tests must define scope, duration, and stop conditions.

## 20. Monitoring quotas and throttling in production

Dashboards should display:

- Request rate and concurrency by provider/endpoint.
- 429 rates and quota errors by error code.
- Remaining quota and reset timestamps if provided.
- Daily/monthly usage and forecasts.
- Retry counts, retry delays, and retry exhaustion.
- Queue depth, age, and deferred job counts.
- Circuit breaker state and fallback rates.
- Provider latency, timeouts, and 5xx rates.
- Actual spend and projected spend.

Metric labels must have bounded cardinality. Avoid raw API keys, request IDs, or customer IDs as labels if they risk time-series explosion. Record IDs in access-controlled logs/traces instead.

Useful alerts include:

- 429 rate exceeding baseline.
- Remaining quota dropping below thresholds.
- Forecast projecting quota exhaustion before reset.
- Retry backlogs or queue age exceeding targets.
- Sustained concurrency saturation.
- Provider latency rising alongside throttling.
- Fallback active longer than permitted.

Route alerts to integration owners and service on-call, not just cloud account administrators.

## 21. Runbook for 429 or quota errors

Upon detecting throttling:

1. Identify the provider, endpoint, credential/project, and workload.
2. Inspect status codes, error codes, `Retry-After`, and quota headers.
3. Determine whether a rate limit, concurrency limit, daily/monthly quota, or billing cap was hit.
4. Check request rates, retry rates, and which workloads are consuming quota.
5. Reduce concurrency or request rates on the client/gateway side.
6. Honor `Retry-After`; apply backoff and jitter.
7. Protect critical requests and defer low-priority workloads.
8. If hard quota is exhausted, check reset times or open a quota increase request.
9. Activate approved degraded modes/fallbacks if required.
10. Monitor queue age, pending operations, and idempotency to prevent duplicates.
11. Upon quota recovery, ramp traffic gradually while watching 429 rates.
12. Log incident/change records, provider request IDs, and decisions.

Never increase retry concurrency to "see if some requests sneak through." If responses lack reset times, check documentation or portals and contact the provider. Never use multiple credentials to bypass limits without authorization.

## 22. Requesting quota increases from providers

Quota increases often require review time and may require plan upgrades, contract amendments, or provider capacity checks.

Requests should include:

- Account/project/tenant and specific quota to increase.
- Current usage, peak rates, and forecasts.
- Business justification and target effective date.
- Expected traffic profile, bursts, and concurrency.
- Regions, endpoints, and workloads.
- Load control plans to avoid waste.
- SLA/support tier requirements and cost implications.
- Budget approver and integration owner.

Do not treat a submitted quota increase request as an active limit. Update client configurations only after verifying the new limit is active in the console or confirmed officially.

## 23. Managing provider limit changes

Providers may alter plans, policies, endpoints, or usage accounting. Establish monitoring for:

- Release notes and API change notices.
- Contract renewals and support tier changes.
- Quota/usage dashboards.
- Limit reduction or sunset announcements.
- Response header and error code changes.
- Billing or request accounting changes.

Assess every change for impact on rate limiters, retry policies, forecasts, alerts, and RTO. If a provider lowers a quota while clients maintain old concurrency settings, production can hit throttling the moment the change takes effect.

## 24. Security and access control for quotas

Quota details often tie closely to accounts, API keys, and billing. Protect them:

- Never log API keys or bearer tokens.
- Restrict who can view billing and modify plans.
- Separate permissions to view usage from permissions to raise quotas or change billing methods.
- Audit changes to limits, credentials, projects, and quota allocations.
- Store credentials in a secret manager.
- Rotate credentials per policy and confirm old clients stop using them.
- Never share credentials via tickets or chat.

Any actor able to modify quotas or billing caps can disrupt the entire integration. Those permissions require explicit owners, approvals, and change alerts.

## 25. Example: notification API rate limiting

A notification provider permits 60 requests per second per account and a monthly quota of 500,000 messages. A marketing batch runs concurrently with order confirmation emails. As the batch ramps up, the API returns 429s and transactional requests slow down.

Remediation:

1. Confirm quota scope is account-wide and shared.
2. Halt or throttle the marketing batch.
3. Reserve internal capacity for transactional notifications.
4. Honor `Retry-After` and spread retries with jitter.
5. Enqueue lower-priority notifications with deadlines and retention.
6. Monitor 429 rates, queue age, and monthly usage forecasts.
7. Work with the provider to separate pools or raise rate limits if sustained demand requires it.
8. When resuming the batch, ramp slowly and verify zero duplicate notifications.

If the provider counts message quota by recipient count rather than API request count, base forecasts on recipient count. Verify billing units in the contract and usage console.

## 26. Example: monthly quota on a data service

An integration reading SaaS data has a quota of 2 million API calls per month. A full-scan sync job runs hourly and retries on timeouts. Early in the month, quota burns faster than projected.

The team must:

- Break down requests by endpoint and job.
- Identify whether pagination, polling, and retries generate redundant calls.
- Switch to incremental sync or webhooks where supported by the provider.
- Cache infrequently changing metadata.
- Reduce full-scan frequency and pause backfills.
- Set forecast alerts ahead of hard quota exhaustion.
- Request a quota increase or plan upgrade per procedure.
- Verify data completeness after lowering sync frequency.

Reducing call frequency can increase data staleness. The business owner must confirm freshness objectives and acceptable sync intervals.

## 27. Common mistakes

- **Checking only rate limits:** overlooking monthly quotas, concurrency, and billing caps.
- **Not knowing quota scope:** staging or batch jobs exhaust production quota.
- **Retrying immediately on 429:** triggers retry storms.
- **Ignoring `Retry-After`:** clients retry before the provider permits.
- **Backoff without jitter:** multiple replicas retry in lockstep.
- **Retrying non-idempotent requests:** creates duplicate transactions or notifications.
- **Local-only limiters:** aggregate load across replicas exceeds shared quota.
- **Not tracking usage trends:** discovering quota exhaustion only after rejections start.
- **Confusing budget alerts with rate limits:** failing to distinguish billing caps from technical limits.
- **Polling jobs too aggressively:** status polling exhausts quota itself.
- **Unbounded queues:** backlogs exceed retention or storage limits.
- **Creating extra API keys to evade limits:** violates policy or fails to bypass org-level quotas.
- **Assuming midnight resets:** wrong timezone or rolling window semantics.
- **Not retesting after provider policy updates:** new limits and responses break client handling.

## 28. Incorporating quotas and rate limiting into ORR

ORR must confirm that the team understands provider limits and that the system operates controllably when throttled or out of quota.

| Review domain | Questions to answer | Suitable evidence |
|---|---|---|
| Limit inventory | Are rate, burst, quota, concurrency, size, and spend caps cataloged? | Provider limit register and contracts |
| Scope | Do limits apply per account, project, credential, or endpoint? | Provider documentation/console and tests |
| Window/reset | Which timezone or rolling window governs resets? | Provider docs and observed resets |
| Response behavior | How are 429s, `Retry-After`, and quota errors classified? | Sample responses, adapter mappings, and tests |
| Retry | Are backoff, jitter, retry budgets, and idempotency enforced? | Client policies and fault tests |
| Client shaping | Are limiters, queues, concurrency controls, and fairness configured? | Gateway/worker configs and load tests |
| Forecast | Are usage, forecasts, and early alerts monitored? | Usage dashboards and alerts |
| Exhaustion | When hard quota runs out, which workloads stop or degrade? | Runbooks, priority policies, and business approvals |
| Fallback | Do backup providers/caches/queues have compatible semantics? | Fallback tests and reconciliation plans |
| Operations | Who handles quota incidents and requests increases? | Integration owner, billing owner, and escalation contacts |
| Change management | Are policy and plan changes tracked? | Provider notifications, review processes, and config history |
| Security | Are credentials, billing, and quota changes controlled? | RBAC, secret manager, and audit trails |

Before the review, the Integration Owner should prepare the limit inventory, contracts or provider documentation links, controlled console/usage screenshots, sample 429 responses, retry policies, dashboards, runbooks, and test results. Demonstrate that critical requests stay protected while background workloads consume quota.

If the provider does not disclose clear limits or reset semantics, record `unknown`, contact support, and apply safety margins. Never declare an integration ready based solely on a single happy-path API call succeeding.

## 29. Pre-production checklist

1. Distinguished rate limits, bursts, quotas, concurrency, throughput, payloads, and billing caps.
2. Verified values, scopes, and billing units from authoritative provider sources.
3. Identified reset windows, timezones, and refill semantics.
4. Mapped throttling status/error codes and headers.
5. Client parses `Retry-After` and does not retry before allowed times.
6. Retries include backoff, jitter, attempt caps, deadlines, and retry budgets.
7. Side-effect requests enforce idempotency and query state when outcomes are unknown.
8. Limiters account for aggregate load across all replicas sharing a quota.
9. Concurrency, polling, webhooks, and background jobs stay within budget.
10. Critical workloads have quota reservations or priority policies.
11. Dashboards track usage, forecasts, 429s, retries, queues, and projected spend.
12. Early alerts exist and route to designated owners.
13. Runbooks cover hitting rate limits, hard quotas, and billing caps.
14. Approved degraded modes, fallbacks, or queue policies are in place.
15. Processes exist to request quota increases and verify activation.
16. Throttling tested in sandboxes, mocks, or authorized environments.
17. Impact assessed for provider policy changes.
18. Credentials, billing permissions, and quota changes protected by RBAC/auditing.
19. Integration Owner, Billing Owner, and escalation contacts assigned.
20. ORR records unknowns, residual risks, and risk acceptors.

Verifying limits and throttling behavior enables integrations to maintain steady throughput and protect critical business workflows. By knowing where quotas are counted, over which windows they reset, how clients handle throttling, and which workloads take priority, teams prevent retry storms, forecast exhaustion, and sustain service within provider bounds.
