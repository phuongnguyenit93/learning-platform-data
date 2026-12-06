# Tracking Legacy Version Usage, Quotas, and Low-Activity Integrations

> **Chapter:** API Observability and Operations  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning Objectives

A learning platform published API v2 for partners. Dashboards show most traffic uses v2, while v1 accounts for a tiny percentage. Operations plans to shut down v1 because "hardly anyone calls it anymore." At the same time, another partner keeps receiving `429 Too Many Requests` after running data synchronization, and one integration shows "integration lost" after 20 days with zero requests. Yet the first partner runs a **month-end batch**, and the second integration is a **disaster-recovery (DR) standby environment** used only when needed. Decisions based on instantaneous RPS can cause business disruptions.

Three operational questions must be answered separately:
1. **Who still depends on the legacy API version**, via which endpoints, at what cadence, and is there a migration plan?
2. **Who is consuming how much quota**, which limit is blocking them, how much budget remains, and when might it run out?
3. **Which integrations are low-activity or abnormally silent**, and is that silence expected behavior or an outage?

This lesson belongs to the `INTEGRATION_API_FUNDAMENTALS` module, where APIs are treated as **communication contracts between systems** covering request–response, data, HTTP, errors, versioning/compatibility, security, reliability, and performance. Usage tracking is not just for drawing charts; it must support decisions that **do not cut off active clients by mistake, leak data, or equate attempts with successful business outcomes**.

**Convention:** all `example.test` domains, client IDs, tenant IDs, versions, quota thresholds, business schedules, and sample data are **hypothetical for learning**, not any real provider's configuration. Policy thresholds must be set according to contracts, telemetry, and risks of the live system.

After this lesson, you will be able to:
1. Distinguish **API version**, SDK version, server deployment version, and resource validators/ETags.
2. Build an **integration inventory** with owner, environment, version, auth method, expected cadence, and criticality.
3. Design **metrics, logs, traces, and audit events** to identify served versions, request types, errors, quotas, and activity history.
4. Track v1/v2 by **consumer cohort**, not just overall traffic percentage.
5. Understand and distinguish **rate limit**, usage quota, concurrency limit, budgets, and asynchronous work.
6. Calculate **quota remaining, burn rate, and projected exhaustion time** with explicit assumptions.
7. Classify integrations as **active, low-activity, expected-idle, suspected-broken, retired, or unknown** based on evidence.
8. Design alerts, runbooks, partner communications, and **deprecation/sunset** workflows without relying on a single dashboard.
9. Control **cardinality, privacy, tenant isolation, log retention, and telemetry skew**.
10. Write acceptance tests and operational checklists for APIs used by many integrated systems.

## 1. Observability Must Serve Actionable Decisions

A number like "v1 is down to 2% RPS" fails to answer:
- Does that 2% come from **one critical partner** or several test clients?
- How many **registered applications** are still permitted to call v1 even if they sent zero requests during the observation window?
- Are requests **successful business operations**, failed retries, or unauthenticated bots?
- Is v1 serving **side-effecting POSTs** rather than just GETs?
- Are there month-end batches, quarterly runs, webhooks, disaster recovery systems, or offline devices?
- Does the caller have an owner and a committed migration date?
- Did collectors capture complete data during the measurement period?

Therefore, operational reports should drive **concrete decisions**: which owner to contact, which quota to adjust, which outage to investigate, and which version can be retired through process.

### 1.1. Different Types of Decisions

| Question | Required data | Action |
| --- | --- | --- |
| Is v1 still used? | Resolved API version, distinct consumers, endpoints, last seen. | Build migration cohort. |
| Is a tenant running out of quota? | Limit, used, remaining, reset time, burn rate. | Alert/pace traffic or grant additional quota per policy. |
| Did a month-end batch fail to run? | Expected schedule, last success, completion evidence. | Check job/credentials/owner; do not mistake "idle" for retired. |
| Did 429s spike suddenly? | Rate limit dimension, burst, attempts, retries, tenant. | Stop retry storms, align client with contract. |
| Can v1 be sunset? | Long-term usage, owner acknowledgments, contract deadlines, rollback plan. | Approve controlled sunset. |
| Was telemetry lost? | Pipeline health, ingest lag, dropped events, clock skew. | Restore monitoring before concluding a consumer disappeared. |

**Do not treat a downward-sloping dashboard chart as proof that a system can be turned off.**

## 2. Distinguishing Four Types of Versions

| Type | Example | Role |
| --- | --- | --- |
| **API contract version** | `/v1/courses`, `Api-Version: 2`, `Accept: application/vnd.learning.v2+json` | Request/response rules the client uses. |
| **SDK/client application version** | `partner-sdk/3.4.1`, mobile app release 8.2 | Caller library/application version. |
| **Server deployment/build version** | `api-service build 2026.11.27.3` | Backend binary/configuration serving requests. |
| **Resource/representation version** | `ETag: "cert-repr-9"` | Validator for conditional requests, does not select API contract. |

A newly released SDK may still call API v1. A newly deployed server may simultaneously serve v1 and v2. A new ETag does not mean the caller upgraded its API version.

### 2.1. Observing the **Actually Selected Version**

Depending on design:
- URL: `/v1/...`, `/v2/...`.
- Header: `Api-Version: 2` defined by the API.
- Media type: `Accept: application/vnd.learning.course.v2+json`.
- Registration/default: the API may assign a default version per policy.

**Do not rely solely on raw strings from the caller.** Gateways/servers must apply contract parsing/routing and record **`resolved_api_version` after selection**, along with `version_selection_method` and resolution outcome. If a request asks for v9 and is rejected, never record that the server "served v9."

## 3. Inventory Data Model per Integration

An **integration inventory** links technical identity, ownership, and operational expectations. This is what HTTP metrics alone cannot replace.

| Field | Meaning |
| --- | --- |
| `integration_id` | Stable identifier of a registered integration/application, never an access token. |
| `consumer_owner` | Accountable point of contact and approved communication channel. |
| `organization/tenant_scope` | Organizational scope and permissions, with data protection. |
| `environment` | Sandbox/production; never mix metrics. |
| `auth_registration` | Client/app registration, OAuth flow/API key metadata; **never store secrets**. |
| `allowed_versions` | API versions permitted per policy. |
| `observed_versions` | Versions actually used within the chosen window. |
| `critical_workflows` | E.g., certificate sync, webhook intake, course lookup. |
| `expected_schedule` | Continuous, every 5 min, daily, month-end, quarterly, standby. |
| `expected_signal` | API call, job completion, webhook ack, or defined heartbeat. |
| `last_request_at` | Latest observed request, not synonymous with success. |
| `last_success_at` | Latest time business success criteria were met. |
| `last_business_completion_at` | Most recent business completion of a job/sync. |
| `contract_status` | Active/deprecated/migration-committed/sunset/retired. |
| `lifecycle_note` | Migration plan, approved exceptions, contact milestones. |

### 3.1. Registered Does Not Mean Traffic Exists

An app may:
- Have never activated after onboarding;
- Have stopped due to expired tokens;
- Only be used during DR;
- Use push webhooks **without calling REST endpoints**;
- Run infrequent batches;
- Have an owner who left the organization;
- Have had permissions revoked while keeping historical records.

Therefore, maintain both a **registration inventory** and **observed activity**, never substituting one for the other.

### 3.2. Never Treat User-Agent as Trusted Identity

`User-Agent` can be missing or spoofed; IPs can be shared NATs/proxies; paths/token prefixes can change. Prefer **verified `client_id` or `integration_id` from authentication/gateway**, mapped to tenant/owner via a protected registry. Label unauthenticated requests `unknown/unattributed`; never guess tenants from IP alone.

## 4. Standardizing Observability Events at Gateway and Service

A request can flow through:

```mermaid
flowchart LR
    C[Partner Client] --> G[Gateway / Auth / Version Router]
    G --> A[API Service]
    A --> D[(Database)]
    A --> Q[Async Queue / Worker]
    G --> M[Metrics Aggregation]
    G --> L[Structured Request Events]
    A --> T[Traces + Outcome]
    Q --> O[Job Completion Events]
    L --> W[Usage Warehouse]
    O --> W
    W --> I[Integration Inventory Join]
    I --> R[Version / Quota / Dormancy Reports]
```

Suggested responsibilities:
- **Gateway**: route, resolved version, auth result, quota decision, status, request duration.
- **API service**: business outcome, resource-level authorization, retries, dependencies.
- **Worker**: accepted/running/terminal job state, delivery failures.
- **Registry**: owner, expected schedule, contract version, and lifecycle.
- **Analytics**: controlled aggregation, alerts, and operational decisions.

**An event should be counted once under a defined rule**; do not add gateway request logs and application logs as two separate HTTP calls.

## 5. Minimized Structured Request Event Example

```json
{
  "observedAt": "2026-11-27T08:30:00Z",
  "requestId": "req_demo_9101",
  "environment": "production",
  "routeTemplate": "GET /courses/{courseId}",
  "httpMethod": "GET",
  "requestedVersion": "1",
  "resolvedApiVersion": "1",
  "versionSelectionMethod": "URL",
  "authResult": "AUTHENTICATED",
  "integrationId": "int_demo_legacy_a",
  "tenantClass": "partner-business",
  "responseStatus": 200,
  "durationMs": 142,
  "quotaPolicyId": "partner-read-minute",
  "quotaDecision": "ALLOW",
  "businessOutcome": "READ_SUCCEEDED"
}
```

**This is a suggested schema, not a mandatory logging standard.** Key principles:
- `routeTemplate` replaces real paths with arbitrary IDs.
- `integrationId` is a verified identifier, not a credential or PII.
- `requestedVersion` differs from `resolvedApiVersion`; it may be `null` if no selector was given.
- `quotaPolicyId` identifies the enforced rule without exposing internal keys.
- `businessOutcome` is set only with system evidence; `202` is not yet terminal success.
- Never log Authorization headers, API keys, session cookies, private keys, raw payloads with learner data, or sensitive response bodies.
- Log access permissions, retention periods, and deletion workflows must follow security/data policies.

### 5.1. What About Unauthenticated Requests?

A `401` request may lack a trustworthy `integrationId`. Do not attribute it to a partner based on an unverified client ID. Store an **unattributed failed request** by route/requested version without attaching identity until trustworthy data exists. If the auth server knows a specific client registration supplied a wrong secret, linking it in the inventory must follow secure audit policies and authoritative sources.

## 6. Metrics, Logs, Traces, and Audits Answer Four Different Questions

| Source | Where it excels | Example | Limitations |
| --- | --- | --- | --- |
| **Metrics** | Trends, alerts, fast aggregation. | v1/v2 RPS; 429 rate; quota burn. | High-cardinality labels are costly. |
| **Structured logs/events** | Investigating a request and building per-integration statistics. | Request ID, selected version, quota policy. | Retention, ingest loss, sensitive data. |
| **Distributed traces** | Why a request/job is slow, path across services. | 429 at gateway or retry downstream? | Sampling; never use traces for total traffic counts. |
| **Audit/config events** | Who granted/changed/revoked quotas/versions/credentials. | Raising quota from 100k to 150k. | Does not replace actual usage numbers. |

When deciding to sunset v1, combine **long-term aggregations + registry owners + business usage evidence + telemetry health**. A trace span cannot tell how many clients used v1 over 90 days.

### 6.1. Designing Low-Cardinality Labels

**Suitable for metrics:**
- `api_version`: v1/v2/unknown;
- `route_template` or normalized operation class;
- `environment`;
- `status_class` 2xx/4xx/5xx or bounded error groups;
- `quota_policy` from a managed set;
- `client_tier` or finite consumer cohort.

**Evaluate carefully before making a label:**
- `integration_id` if counts are large;
- `tenant_id`;
- `user_id`;
- `request_id`, `operation_id`;
- Raw URL/path with UUIDs/IDs;
- Token/IP/credential hashes.

Prometheus-style metrics with a separate label per request can explode time series counts. Keep fine details in access-restricted log/event stores and aggregate into cardinality-controlled cohorts.

## 7. Counting Traffic Accurately When Analyzing Legacy Versions

A "v1 requests" metric must specify:
- **Incoming requests** before or after authentication?
- Only requests with **resolved version v1** or all with path text containing `v1`?
- Counting gateway attempts, application executions, or business completions?
- Does it include `401`, `403`, `404`, `429`, `5xx`?
- Are retried requests distinguished?
- Are synthetic tests/health checks included?
- Time aligned to UTC, minute/day/month, and which region?

### 7.1. Separating Attempt, Accepted, and Success

```mermaid
flowchart TD
    A[HTTP attempt received at edge] --> B{Authentication and routing?}
    B -->|Fail| C[401 / 404 / invalid version]
    B -->|Pass| D{Quota/authorization?}
    D -->|Reject| E[429 / 403]
    D -->|Allow| F{Sync or async?}
    F -->|Sync| G[2xx / 4xx / 5xx per execution]
    F -->|Async| H[202 accepted]
    H --> I[Pending / Running]
    I --> J[Terminal success / failure]
```

Quantities:
- `attempts`: HTTP requests observed at the edge.
- `authenticated_requests`: requests bound to a trusted identity.
- `admitted_requests`: requests passing rate/quota gates and processed per contract.
- `http_success_responses`: 2xx status (though 202 is not yet job completion).
- `business_success`: business confirmed completed; one workflow may comprise multiple HTTP attempts.
- `quota_rejected`: requests rejected by quota/rate policies.
- `timeouts/transport_failures`: requests without valid responses.

**Do not sum all retry attempts to infer issued certificates**, and do not treat 202 as an issued certificate.

### 7.2. Count "Legacy Version Rejected" Too

Once v1 is deprecated/sunset, requests to `/v1/...` may still arrive and return 404/410 or version errors. They are **not v1 served successes**, yet they show callers still trying to use old clients. Migration dashboards should separate:
1. **Legacy served successfully**;
2. **Legacy attempted but rejected**;
3. **Unknown/unsupported version requested**.

Watching only 2xx on v1 after sunset creates a zeroed chart that falsely implies "nobody is using it anymore."

## 8. Counting Distinct Consumers Is Not Simply Counting RPS

One partner issuing 1 million GET v1 calls/day can make v1 look like 90% of traffic, while 50 other partners call only once a month. Conversely, v1 can be 0.1% of RPS yet consist of 10 high-value transactions per month.

Maintain two views:
- **Volume view:** attempts/successes/bytes/cost/RPS by version.
- **Population view:** count of authenticated integrations making at least one call by version and window.

### 8.1. Comparison Example

| Consumer group | Integrations | v1 requests/30 days | Meaning |
| --- | ---: | ---: | --- |
| Legacy mobile clients | 420 | 40,000 | Many small clients, hard to upgrade simultaneously. |
| Backend partner A | 1 | 950,000 | Single integration drives most load. |
| Finance/audit batch | 3 | 24 | Few requests yet potentially critical. |
| Disaster recovery | 2 | 0 | May still be required to remain usable. |

This is **hypothetical data**, not platform statistics. Grouping needs an identity and permission basis, not IP or User-Agent as primary identifiers.

### 8.2. Set Sufficiently Long Windows

- 1 hour: useful for detecting bursts/outages.
- 1 day: useful for continuous/daily integrations.
- 7 days: weekly cycles.
- 30–45 days: month-end batches and holidays depending on policy.
- 90 days or longer: quarterly/DR workflows; may still miss annual-only processes.

**There is no universal 30/90-day threshold for every organization.** The window must cover **business cycles + holiday shifts + data lag + notice period**.

## 9. What Should a v1/v2 Tracking Dashboard Answer?

Suggested layout:

| Area | Metrics | Decision supported |
| --- | --- | --- |
| **Version adoption** | Requests and distinct active integrations by version. | Prioritize migration cohorts. |
| **Legacy dependency** | V1 successful, failed/attempted, critical workflow usage. | Do not sunset while dependencies remain. |
| **Top consumers** | Integration/owner (in authorized reports), routes, `last_seen`. | Contact the right partner. |
| **Quota** | Used/limit/remaining/reset, 429 rate, denied units. | Prevent quota exhaustion. |
| **Activity health** | Expected next run, last business success, missed run. | Spot broken integrations. |
| **Error / latency** | 401/403/429/5xx, p95/p99 by API version. | Distinguish auth/quota/provider incidents. |
| **Data quality** | Ingestion lag, sampling, missing attribution, dropped logs. | Know whether the dashboard can be trusted. |

Filter by **environment, operation group, API version, and time window**. Mixing sandbox into production charts creates illusory rises or drops in legacy usage.

### 9.1. Do Not Show Only Adoption Percentages

If 99% of RPS uses v2 yet the remaining 1% covers a critical payment/certificate sync workflow, cutting off v1 may be unacceptable. Dashboards need **business criticality** and **count of consumers still under support commitments**, not percentages alone.

## 10. "Last Activity" Must Be Defined Precisely

Timestamps are not equivalent:
- `last_request_at`: last HTTP attempt, including 401/429.
- `last_authenticated_request_at`: last request authenticating the caller.
- `last_successful_http_at`: valid response per HTTP/contract.
- `last_business_completion_at`: workflow completed as promised.
- `last_webhook_ack_at`: receiver acknowledged webhook; may not have finished processing if ACKed early.
- `last_heartbeat_at`: liveness signal under an agreed heartbeat protocol.
- `last_contact_at`: date the owner confirmed usage plans.

### 10.1. Example of False Alerts from Choosing the Wrong Timestamp

A service sends a GET heartbeat every minute, while the certificate sync batch fails with 403 for three straight days. `last_request_at` stays "fresh," yet `last_business_completion_at` is stale. Watching only last request **misses the business outage**.

Conversely, a DR integration making zero requests for 90 days may be **behaving as expected**. Pair timestamps with **expected schedule** and signal type.

## 11. Actionable Classification of Integration States

Suggested state machine, not a mandatory standard:

| State | Example condition | Action |
| --- | --- | --- |
| **ACTIVE** | Signals arrive on schedule and business outcomes succeed. | Monitor normally. |
| **LOW_ACTIVITY** | Fewer requests than baseline without violating schedule/SLO. | Review trends and forecasts. |
| **EXPECTED_IDLE** | Monthly/quarterly batch or DR within waiting period. | Do not alert as outage; retain re-check schedule. |
| **MISSED_EXPECTED_RUN** | Past expected window with no completion seen. | Notify owner, check token/job/webhook. |
| **DEGRADED** | Requests arrive yet errors/429/timeouts rise, business success falls. | Investigate promptly by criticality. |
| **NEVER_ACTIVATED** | Registered yet never completed first-use verification. | Onboarding follow-up. |
| **RETIRED** | Owner and policy confirmed end of use. | Revoke permissions/credentials per process. |
| **UNKNOWN** | Missing metadata/untrustworthy telemetry. | Investigate data; **do not auto-sunset**. |

### 11.1. "Inactive" Requires Context

An integration calling zero times in 20 days is:
- **Alarming** if scheduled every 5 minutes;
- **Normal** if running only on month-end;
- **Insufficiently known** if no expected schedule is recorded;
- **Potentially critical** if a DR plan;
- **Possibly retired** if the owner signed off a retirement record.

**Never write a blanket rule "30 days without logs → delete client registration."**

## 12. Modeling Expected Schedules Instead of Hard Day Thresholds

One can record:

```yaml
integration:
  id: int_demo_monthly
  owner_group: partner-operations
  environment: production
  expected_activity:
    kind: scheduled_batch
    timezone: Asia/Ho_Chi_Minh
    schedule_description: last-business-day-of-month
    allowed_delay_hours: 12
    expected_signal: terminal-sync-success
  lifecycle:
    api_contract: v1
    migration_status: planned
```

**`schedule_description` is a descriptive label**, not a cron expression automatically understood by systems. A "last business day of the month" schedule requires a real **business calendar**, holidays, timezone, and day-roll rules. Without them, schedulers fire false alerts.

### 12.1. Sparse-Activity Cases

- **Monthly/quarterly batches:** measure per run slot and completion deadline.
- **Mobile/offline:** installed clients may remain without continuous requests.
- **DR systems:** zero traffic is normal; rely on approved periodic drills.
- **Webhook-only integrations:** consumers primarily **receive** requests; do not treat `"outbound GET=0"` as inactive.
- **Manual partner tools:** API called only when staff handle an exception.
- **IoT/weak-network devices:** may stay offline long periods while still supported.

Choose distinct **`expected_signal` and observation cadences** for each type.

## 13. Distinguishing Reduced Usage from Broken Integrations

An integration dropping from 10,000 requests/day to 1,000 could reflect:
- Migrating part of its workload from v1 to v2;
- Better caching or efficient batching;
- Seasonality/fewer users;
- Changed business requirements;
- Revoked tokens reducing authenticated successes;
- Quota/rate limit blocking;
- Provider returning 5xx;
- Broken collector or changed routing;
- Partner moving to another environment/region.

### 13.1. Diagnostic Workflow

1. Check **telemetry pipeline health** and environment scope.
2. Compare `attempts`, `authenticated`, `2xx`, `429`, `401`, `403`, `5xx`, and timeouts.
3. Check `resolved_api_version`: did traffic genuinely shift from v1 to v2?
4. Check **business completion** rather than HTTP success alone.
5. Compare against **expected schedule, holidays, and seasonality**.
6. Check quotas and token rotation/expiry.
7. Cross-check event logs, traces, and runbooks within access limits.
8. Contact the owner when uncertain; do not guess from IP/traffic alone.

## 14. A "Near-Zero v1" Percentage Can Cause Bad Decisions

Suppose in a month there are:
- 999,000 v2 GETs from a portal;
- 800 v1 GETs from three mobile clients;
- 200 v1 POSTs issuing certificates from one partner running only at month-end.

v1 share is only:

\[
\frac{800 + 200}{999000 + 800 + 200} = 0.1\%
\]

**0.1% of requests** does not mean 0.1% importance. One v1 POST may issue legal certificates; an old mobile client may be installed on devices hard to upgrade.

Include **business criticality, distinct integrations, last successful use, and migration status**. When sunsetting, "0 RPS at viewing time" is only one signal among many.

## 15. Managing Legacy Versions as a Migration Program

A migration inventory can group into:
- **v1 ACTIVE, owner known:** actively used with a contact channel.
- **v1 LOW_ACTIVITY, owner known:** sparse schedule/demand remains.
- **v1 EXPECTED_IDLE:** DR or batch not yet due.
- **v1 UNKNOWN OWNER:** in use without an official point of contact.
- **v1 MIGRATED:** verified moved to v2 with no v1 dependency over the defined cycle.
- **v1 RETIRED:** confirmed decommissioned; credentials/permissions revoked per policy.

An internal operational table might look like:

```text
Integration          Owner         v1 last success   Expected cadence    Migration
int_demo_mobile      Mobile Team   2026-11-26        interactive         pilot v2
int_demo_partner_a   Partner Ops   2026-11-27        daily               planned
int_demo_monthly     Batch Team    2026-10-31        month-end           waiting test
int_demo_dr          Infra Ops     none recent       DR-only             scheduled drill
```

Names and dates are **hypothetical**. `none recent` does not mean `retired` when expected cadence is DR-only.

### 15.1. Upgrading Versions Is More Than Editing URLs

A consumer may need to change:
- JSON fields/enums/nullability;
- OAuth scopes or issuer/audience;
- Default pagination/filtering/sorting;
- Error/status/retry semantics;
- Async 202 operation handling;
- ETag/`If-Match`;
- Webhook event schemas;
- SDKs/code generation;
- Rate/quota policies.

**Tracking v2 adoption must verify v2 business success**, not merely mark "migrated" upon seeing one test request hit v2.

## 16. Quota Is Not Synonymous with Rate Limit

Both quotas and rate limits restrict usage, yet they answer two different questions:

- **Usage quota:** "Over a billing/usage period, how many units may the caller consume?" E.g., 120,000 API calls per month, 50,000 certificates processed per period, or a data volume cap.
- **Rate limit:** "Over a short interval, how fast may the caller send requests?" E.g., 50 requests/second, burst 200, token bucket refill.
- **Concurrency limit:** "How many simultaneous in-flight requests/jobs are permitted?" E.g., at most 10 active uploads.
- **Cost/billing budget:** "Are charges or resource consumption within spend limits?" Not necessarily equal to request count.
- **Fair-use/abuse controls:** Protects infrastructure from abnormal traffic; may apply independently of entitlements.

### 16.1. Example of Simultaneous Limits

A consumer has:
- 100,000 **read calls/month**;
- Max 50 **requests/second** for GET;
- 10 **POST issue requests/second**;
- Max 5 **concurrent certificate jobs processing**;
- A limit of **2 GiB export data/day**.

The consumer can still have 30,000 read calls left yet hit `429` by sending 500 GETs in one second. Or still have monthly call quota left yet hit the 5-concurrent-job cap. **Never conclude "quota remains so 429 is a bug"** when contracts define multiple limits.

### 16.2. Distinguishing Units of Measure

| Limit | Unit | Measurement |
| --- | --- | --- |
| GET rate | Requests/second or tokens/second. | Arrival attempts counted per policy. |
| Monthly API quota | Requests/period. | Reconciled usage ledger. |
| Job concurrency | Active jobs. | Non-terminal jobs per real state. |
| Export volume | Bytes/hour/day/month. | Contract-specified bytes (raw/compressed/egress). |
| Webhook deliveries | Delivery attempts or emitted events. | Separate retry deliveries from unique events. |
| Business credits | Successful or accepted operations/certificates. | Clear definition of "chargeable unit" required. |

You cannot add "20 jobs" and "300 requests" into one total usage figure without an official conversion/charging policy.

## 17. Quota Contracts Must Specify Scope and Windows

A quota is meaningful only when specifying:
- **Subject:** API key, OAuth client, app registration, tenant, organization, or user?
- **Resource group:** whole API, per endpoint, read vs. write, expensive exports?
- **Unit:** HTTP attempt, accepted request, successful call, job, bytes, or cost?
- **Window:** fixed calendar month, rolling 30 days, sliding window, token bucket?
- **Timezone/reset:** UTC boundary or specific business timezone; DST/holiday rules if any.
- **Tier/policy:** granted limits and whether temporary overrides exist?
- **Outcome:** status, error code, retry guidance, and when callers can resume upon exceeding?
- **Concurrency:** is there an independent concurrency limit?
- **Change policy:** when quota increases take effect, auditing, and expiration?

### 17.1. "Month" Is Not Self-Explanatory

Possibilities:
- 00:00 UTC first day of month until prior to first day of next month;
- 00:00 in the contract timezone;
- Rolling 30-day window;
- Billing cycle starting on the 15th;
- Contractual usage cycle.

For example, `quotaRemaining=100` is insufficient without knowing **policy, unit, and reset timestamp**.

### 17.2. Never Mix Sandbox into Production Quota

A caller may have two registrations/tiers. Sandbox usage must not count against production unless the contract explicitly says so. When aggregating, always group by `environment` and keep authoritative usage sources.

## 18. Defining "Used" Consistently Across Gateway and Service

A request can:
1. Be blocked by the gateway for rate limiting;
2. Pass the gateway yet receive 500 from the application;
3. Be accepted by the application with 202 for later job processing;
4. Be retried by the client with the same idempotency key;
5. Traverse two gateways due to failover/routing.

Quotas may count differently by type.

### 18.1. Suggested Principles Table

| Case | Count HTTP attempts? | Count business completions? | Charge quota? |
| --- | --- | --- | --- |
| GET 200 | Yes. | Use-case dependent. | Per charge policy. |
| GET 401 | Yes at edge if captured. | No. | Per policy; usually distinguish auth failures. |
| GET 403 | Yes. | No. | Per policy; not free by default. |
| GET 429 | Yes at edge. | No. | Usually not business success; charging policy must be published. |
| POST 202 | Yes. | **Not yet** completed. | May charge on accepted request or terminal result; must decide. |
| POST retry same key | Multiple attempts. | Usually one intent. | Per quota policy; never infer unique jobs from attempts. |
| Worker succeeds | Has business event. | Yes. | If business quota charges on completion, use appropriate ledger. |
| Webhook retry | Multiple delivery attempts. | Possibly one event. | Distinguish attempts vs. unique deliveries. |

**Counting valid requests and counting billing/business units are two separate problems.** Never replace `usage counter` with `SUM(http_response_2xx)` without checking semantics.

### 18.2. Accurate Counting in Distributed Systems

With multiple gateways:
- Choose an **authoritative usage collection point** or idempotent aggregation mechanism.
- Record unique request/event IDs and exact time windows.
- Distinguish events re-sent by collectors from actual HTTP requests.
- Reconcile counters against source-of-truth/usage ledgers.
- Monitor ingest lag and duplicate events.
- If hard quotas need consistent enforcement, design atomic/distributed quota allocation matching infrastructure.

Do not expect an eventually ingested counter metric alone to **strictly enforce** very tight limits across multiple regions simultaneously. Enforcement and reporting can have different latencies; publish tolerances/consistency policies where needed.

## 19. Rate Limits and HTTP 429 Need Clear Contracts

An illustrative response:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 4
Cache-Control: no-store
X-Request-Id: req_demo_limit_1

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMITED",
  "requestId": "req_demo_limit_1"
}
```

Explanation:
- `429` states the request was rejected for too many requests per policy.
- `Retry-After: 4` expresses a suggested wait in the example; it does not guarantee every request after 4 seconds will be accepted.
- `code` is an application taxonomy field, not a mandatory HTTP field.
- `X-Request-Id` aids investigation support.
- `Cache-Control: no-store` suits caller-specific error responses in the example, though real APIs need clear caching policies.

### 19.1. 429 Differs from 403 and 503

- `401`: caller not yet authenticated.
- `403`: not permitted to perform the action.
- `429`: rate/quota limited per policy.
- `503`: service unavailable/overloaded; may also carry `Retry-After`.
- A **monthly plan quota exhausted** condition may be represented by 429 or another error code depending on contract. Never assume every 429 means "monthly quota exhausted."

To diagnose accurately, include `quota_policy_id` or `limit_scope` (in logs/published headers) and classify errors by policy; avoid leaking other tenants' information.

### 19.2. Rate Limit Headers Are Not the Sole Source of Truth

Providers may publish `RateLimit-*` fields or custom headers. Field names, semantics of `remaining`/`reset`, and accuracy vary by protocol/policy. Clients must **read the provider's documentation and exact syntax**; do not assume all APIs share the same header set or that headers represent final billing figures.

## 20. Computing Remaining Quota and Forecasting Exhaustion

Suppose an integration is granted:
- **Period quota:** 120,000 read calls;
- **Used:** 96,000 chargeable read calls;
- **Remaining:** 24,000 calls;
- **Recent average rate:** 4,000 calls/day;
- **9 days remaining** until period reset.

Quota remaining:

\[
Q_{\mathrm{remaining}} = \max(0, Q_{\mathrm{limit}}-Q_{\mathrm{used}})
= 120000-96000=24000
\]

If consumption stays at 4,000 calls/day:

\[
T_{\mathrm{exhaust}}=\frac{24000}{4000}=6\ \text{days}
\]

Since reset is 9 days away, consumption under these assumptions will **exhaust quota roughly 3 days before reset**. This is a **forecast**, not a guarantee: demand may surge at month-end or drop over holidays.

### 20.1. Burn Rate and Percent Used

\[
\mathrm{UsedPercent}=\frac{Q_{\mathrm{used}}}{Q_{\mathrm{limit}}}\times100\%
=\frac{96000}{120000}\times100\%=80\%
\]

An "80% used" signal must pair with **time until reset** and **consumption rate**. With 1 day left, it may be fine. With 20 days left, it warrants investigation.

### 20.2. Good Forecasting Needs Appropriate Models

Do not rely solely on a simple mean:
- Distinguish weekdays/weekends, month-end, exam periods, enrollment seasons;
- Use both short and long windows, watching outliers;
- Account for planned imports/large batches;
- Separate test traffic and retries;
- Check quota policy changes;
- Express uncertainty/ranges and trigger appropriate alerts.

If current usage is 0, **never divide by 0** and report "infinitely safe"; the integration might be broken or simply waiting for its scheduled batch.

## 21. Quota Dashboards Across Operational Dimensions

Monitor together:
- `used`, `limit`, `remaining`, `reset_at`;
- `usage_window_start/end`;
- `usage_unit` and `policy_id`;
- 1h/24h/7d `burn_rate` (fitting quota type);
- Forecast `exhaustion_at` and confidence level;
- `429_count`/`rejection_rate`;
- `allowed_rate`/`concurrent_jobs`;
- `status_class`, route, API version;
- `integration tier` and environment;
- `quota configuration changes` with owners.

### 21.1. Charts Can Mislead Without a Denominator

"100 requests got 429" means very different things out of:
- 1 million total requests (0.01%);
- 200 total requests (50%).

Quota rejection ratio:

\[
\mathrm{QuotaRejectionRate} =
\frac{\mathrm{quota\_rejected\_attempts}}
{\mathrm{eligible\_attempts}}
\]

Define whether `eligible_attempts` includes unauthenticated traffic, which policy types apply, and the window, then use the **exact same definition** when comparing trends. Never divide one tenant's quota rejections by platform-wide total requests.

### 21.2. Quota Usage and Billing Need Reconciliation

If quotas drive billing/credits:
- Maintain an authoritative charging ledger/audit source;
- Support corrections/adjustments;
- Enforce permission controls on customer data;
- Never rely on sampled logs for billing figures;
- Maintain consistency under retries/idempotency;
- Track delayed jobs/retroactive adjustments.

Metrics are operational signals; **they are not automatically billing ledgers**.

## 22. Quota Policies Must Handle Noisy Neighbors

One tenant sending heavy load can exhaust:
- Worker slots;
- DB connection pools;
- Shared caches;
- Downstream provider quotas;
- Queue capacity;
- Network egress;
- A "shared quota" used across multiple partners.

A design can apply:
- Per-client/per-tenant quotas;
- Weighted costs for expensive endpoints;
- Global safety limits;
- Concurrent job limits;
- Priority/queue fairness;
- Backpressure and early rejection per contract.

**Quota is not authorization.** A tenant with spare quota still cannot read another tenant's data. A client throttled with 429 does not prove its permissions were revoked; conversely, a valid token does not imply unlimited quota.

### 22.1. Avoiding Cross-Tenant Leakage in Telemetry

A dashboard for Partner A must never reveal:
- Partner B's quota/costs;
- Other client IDs/tenant IDs;
- Paths containing PII;
- Sensitive activity timestamps;
- Internal rate-limit bypass/rule details.

Providers can display the active caller's `remaining` quota, yet must verify identity and account scope before returning figures.

## 23. Designing State-Based Alerts Instead of Static Thresholds Alone

An illustrative alert set:

| Signal | Example condition | Who receives it? | Response |
| --- | --- | --- | --- |
| **Quota >80% used** | Many days before reset, high burn rate. | Integration owner and quota admin. | Forecast, cut polling/retries, or request quota increase. |
| **Projected early exhaustion** | Exhaustion before reset with sufficient confidence. | Owner + operations. | Check batch schedules and budgets. |
| **Abnormal 429 spike** | Error ratio climbs per client/policy. | Client owner + on-call if severe. | Check retry storms/quota policy. |
| **Missed scheduled success** | Past expected run deadline. | Batch owner. | Check tokens, jobs, queues, and results. |
| **Legacy version active near sunset** | v1 successes continue past migration milestone. | Migration owner + partner. | Contact, test SDK/adapter. |
| **Unknown owner using v1** | Authenticated v1 traffic with no owner in inventory. | Platform governance. | Trace registry via trusted source. |
| **Collector lag/missing data** | Event ingest delayed or dropped. | Observability on-call. | Do not make sunset decisions from such data. |

**80% is only an example.** Real thresholds must match quota type, cycle length, traffic variance, criticality, and actionability. Reaching "80% quota" right at the end of a period can be completely normal.

### 23.1. Avoiding Alert Fatigue

Never send the same 429 alert every second to hundreds of people:
- Deduplicate/group by integration-policy-incident;
- Use hysteresis/cooldowns and severity;
- Tier owners/on-call/escalation;
- Attach runbooks and actionable details;
- Resolve alerts only when the condition clears, not merely because requests paused briefly;
- Ensure alerts contain no secrets/PII.

### 23.2. v1 Alerts Need Migration Context

A notification can include: environment, selected version, route group, owner, last successful use, deadline, v2 guide, and support contact. Never include raw `Authorization` headers, signed links, or user contents in emails/chat.

## 24. Runbook When an Integration Hits 429 or Exhausts Quota

**Goal:** identify which policy was triggered and protect correctness, not merely make the error disappear.

1. **Confirm identity:** verified integration/client/tenant and right environment.
2. **Identify the limit:** per-second, per-minute, monthly calls, job concurrency, or upstream global protection.
3. **Find root cause:** spike, retry storm, backfill batch, changed SDK polling, cache misses, or one shared client ID used in multiple places.
4. **Read evidence:** limit/used/remaining/reset, rejected counts, status, request ID, policy version.
5. **Distinguish transient vs. sustained:** backoff/jitter/`Retry-After` resolves bursts; exhausted period quotas require adjusting demand/entitlements per policy.
6. **Shed load safely:** reasonable pagination, permitted batching, caching, longer polling intervals, client-side queuing.
7. **Reconcile side effects:** on POST timeouts/retries, keep the idempotency key so duplicate certificates are not issued.
8. **Approve quota increases formally:** verify capacity, cost, fairness, security, and expiration.
9. **Record audit:** who changed limits, before/after values, effective time, reason, expiration.
10. **Monitor recovery:** goodput, 429 ratio, business completions, queue depth, p95/p99.

### 24.1. Never Remove Limiters to "Fix" 429s

Removing limiters lets one partner monopolize shared resources, congesting the DB and returning `503` to all tenants. Find the true cause and adjust via **approved policy**. Never return fake `200`s for rejected requests just to keep dashboards "green."

### 24.2. Expired Tokens Are Not Quota Exhaustion

If `401` rises and successful calls drop, raising quotas usually **helps nothing**. Check credential rotation, issuer/audience, token lifetimes, and auth flows; never grant unconditional admin tokens.

## 25. Quota Changes Are Operational Contract Changes

Lowering quotas, changing reset policies, or adding concurrency limits can **cause previously working consumers to be rejected** even with unchanged request schemas. It can constitute a behavioral/operational breaking change.

A change record should capture:

```json
{
  "changeId": "quota_change_demo_410",
  "integrationId": "int_demo_partner_a",
  "environment": "production",
  "policyId": "partner-read-monthly",
  "unit": "chargeable-read-requests",
  "oldLimit": 100000,
  "newLimit": 150000,
  "effectiveAt": "2026-12-01T00:00:00Z",
  "expiresAt": "2027-01-01T00:00:00Z",
  "approvedByRole": "quota-administrator",
  "reasonCode": "approved-month-end-backfill"
}
```

Synthetic data. Real systems also need audit trails, access controls, policy versioning, and notices per agreements.

### 25.1. Do Not Let Callers Self-Assign Quotas

Self-declared headers like `X-Quota-Tier: premium`, query parameters, or JSON body fields cannot grant entitlements unless verified server-side against contracts/registrations. Rate-limiting layers must rely on **authenticated identity and entitlements**, not arbitrary client claims.

## 26. Tracking Success of Low-Activity Systems

An integration may send zero HTTP requests because:
- Its job is not yet due;
- Its worker is stopped;
- Credentials expired;
- Upstream had no new data so it did not call;
- It receives webhooks rather than polling GETs;
- A DR system sits in standby;
- The collector failed.

To know **whether an integration still operates properly**, pick an **outcome signal**:
- Sync systems: `sync_completed`, record counts, checkpoints, watermarks;
- Webhook consumers: delivery attempts, acknowledgments, and downstream reconciliation where available;
- DR: periodic drill results and still-valid access permissions;
- Mobile: supported cohorts, app/SDK versions, active duration during user sessions;
- Import batches: scheduled run ID and terminal status;
- Manual integrations: owner confirms usage plan, tested on agreed cadence.

### 26.1. Do Not Treat Heartbeats as Business Success

A `200` heartbeat does not guarantee sync jobs succeeded. A `200/202` webhook response does not guarantee the receiver saved final data if it ACKed before processing. For critical business flows, use **status/outcome markers or business data reconciliation** under authorized workflows.

### 26.2. Never Auto-Disable a Client for Missing Heartbeats

If the contract defines no heartbeat, its absence is not an error. If a heartbeat exists yet the collector failed, missing signals are still insufficient proof the client stopped operating.

## 27. Assigning Ownership for Low-Usage Integrations

An evaluation workflow:

1. **Inventory check:** does it have an owner, environment, schedule, and criticality?
2. **Telemetry check:** is the collector healthy and attribution accurate?
3. **Last known valid use:** when was the last authorized 2xx or business success?
4. **Schedule check:** has it passed its expected run window?
5. **Version check:** did it move to v2, or did only v1 requests disappear?
6. **Quota check:** were there 401/403/429s before going silent?
7. **Owner outreach:** confirm usage, migration intent, next scheduled run.
8. **Decision:** Active/Expected Idle/Degraded/Unknown/Retired, with evidence and approver.
9. **Follow-up:** schedule re-evaluation or migration testing.
10. **Revocation:** only after owner/policy confirms retirement, ensuring no business breakage.

### 27.1. "Retired" Must Be a Confirmed State

Do not apply the `retired` label solely from missing logs. Require sources such as owner acknowledgment, ended contracts, permissions revoked via process, and retention/audit records. For clients still under support contracts, disabling credentials is an impactful change requiring change management.

## 28. Separating Migration Reminders from Incident Alerts

- **Migration reminder:** "v1 is nearing sunset; telemetry shows you still send v1 requests—here is the upgrade guide and target date."
- **Operational incident:** "The 02:00 batch has not completed; 401 errors are spiking."
- **Quota warning:** "12,000 chargeable calls remaining; at recent burn rate this will exhaust before reset."
- **Security incident:** "Signs of credential abuse or cross-tenant access; immediate security action required."

Messages must differ in **recipients, urgency, evidence, and action**. Never send "your integration is dead" simply because it made zero calls in 14 days.

## 29. Evidence-Driven Deprecation and Sunset Roadmap

A suggested flow:

```mermaid
flowchart TD
    A[Publish v2 and migration guide] --> B[Inventory v1 + owners + expected cadences]
    B --> C[Run in parallel and measure resolved version]
    C --> D[Announce deprecation and sunset plan]
    D --> E[Consumers migrate + verify business success]
    E --> F{Legacy dependencies or unknown owners left?}
    F -->|Yes| G[Outreach, exceptions, extend window/adapters per policy]
    G --> E
    F -->|No| H[Pre-sunset review + telemetry health]
    H --> I{Approved change window?}
    I -->|No| G
    I -->|Yes| J[Controlled sunset]
    J --> K[Monitor failed legacy attempts + rollback contingency]
```

### 29.1. Minimum Evidence Before Locking a Sunset Date

- List of **registered integrations still under support contracts**;
- Last v1 request/success over a sufficiently long cycle;
- Monthly/quarterly/DR/offline cases verified;
- Client owners contacted per plan;
- Migration guides, SDKs, test environments, and support ready;
- Verified **v2 business success**, not just endpoint smoke tests;
- Security and compatibility tests for both v1/v2 during parallel run;
- Telemetry quality evaluated;
- Approved exceptions with expiration dates;
- Cutover/rollback/contingency plans for data and side effects.

### 29.2. Lifecycle Headers Are Only One Channel

Providers can emit `Deprecation`/`Sunset` headers in compliant HTTP syntax alongside changelogs/emails/portals. Infrequently run batch clients may **not see headers** for a long time; critical notices need multiple channels and owner mapping.

### 29.3. Keep Monitoring Attempts After Sunset

Once v1 URLs stop serving, new requests may receive published 4xx errors (e.g., 404/410 in suitable designs). Do not treat `v1 successful responses=0` as the end of all dependencies. **Attempts hitting old endpoints post-sunset** signal remaining stragglers needing support.

## 30. Migration Readiness Reports Must Separate GO from UNKNOWN

A release decision can be:
- **GO**: critical consumers migrated or hold approved exceptions, telemetry healthy, batch/DR cycles checked, support/rollback ready.
- **NO-GO**: mandatory v1 consumers remain, compatibility lacking, or data risks exist.
- **UNKNOWN / INVESTIGATE**: telemetry lacks sufficient reliability, missing owners, or unknown activity schedules.

"No evidence of usage" differs from "evidence of no longer depending." **UNKNOWN must never turn into GO** merely because a dashboard looks empty.

## 31. Sample Integration Tracking Report

An aggregated report snapshot might look like:

```json
{
  "reportTime": "2026-11-27T10:00:00Z",
  "environment": "production",
  "window": {
    "from": "2026-08-29T00:00:00Z",
    "to": "2026-11-27T00:00:00Z"
  },
  "telemetryHealth": "COMPLETE_WITH_DOCUMENTED_LAG",
  "apiVersionUsage": {
    "v1": {
      "authenticatedAttempts": 2300,
      "distinctObservedIntegrations": 4,
      "successfulBusinessOperations": 60
    },
    "v2": {
      "authenticatedAttempts": 250000,
      "distinctObservedIntegrations": 110,
      "successfulBusinessOperations": 5900
    }
  },
  "legacyCohorts": {
    "activeWithOwner": 2,
    "expectedIdle": 1,
    "unknownOwner": 1,
    "retiredConfirmed": 0
  },
  "warnings": [
    "An expected monthly batch has not yet run in the current window.",
    "One integration has usage but no confirmed owner."
  ]
}
```

**All data is hypothetical.** `distinctObservedIntegrations` is only the count **observed in the window**, not all registrations. `successfulBusinessOperations` needs dedicated business/reconciliation definitions, never automatically taken from HTTP 2xx counts. The window above is illustrative; dates and reporting periods must be computed accurately per organizational rules.

### 31.1. Consumer-Level Reports Require Access Controls

A detail table visible to authorized operations:

| Integration | Version actually used | Last request | Last business success | Expected schedule | Quota status | Decision |
| --- | --- | --- | --- | --- | --- | --- |
| `int_mobile_legacy` | v1 | Yesterday | Yesterday | Interactive | Normal | Guide SDK upgrade. |
| `int_partner_daily` | v1 | This morning | 2 days ago | Daily | 429 rising | Investigate retries/quota. |
| `int_batch_monthly` | v1 | End of last month | End of last month | Month-end | Normal | Expected idle, await next cycle. |
| `int_dr_backup` | Not seen in window | None recent | Per last drill | DR-only | Insufficient data | Confirm drill/schedule. |
| `int_portal_current` | v2 | Today | Today | Continuous | Normal | Operating steadily. |

Timestamps are illustrative data, not confirming any real system's state. Operational reports must show **exact timestamps and timezones**; phrases like "yesterday" and "end of last month" here are solely for readability.

## 32. Example SQL Query to Identify Active v1 Usage

Suppose an event warehouse has a **hypothetical** table `api_request_events` with columns:
- `observed_at` UTC;
- `environment`;
- verified `integration_id` or NULL;
- `requested_version`;
- `resolved_api_version`;
- `response_status`;
- `business_outcome`;
- `auth_result`.

Illustrative PostgreSQL query:

```sql
-- Not an out-of-the-box production table/query.
-- Window has explicit start and end bounds.
SELECT
    integration_id,
    COUNT(*) AS observed_attempts,
    COUNT(*) FILTER (
        WHERE resolved_api_version = '1'
    ) AS v1_served_attempts,
    COUNT(*) FILTER (
        WHERE requested_version = '1'
          AND resolved_api_version IS DISTINCT FROM '1'
    ) AS legacy_requested_not_served,
    MAX(observed_at) AS last_observed_request_at,
    MAX(observed_at) FILTER (
        WHERE auth_result = 'AUTHENTICATED'
    ) AS last_authenticated_request_at,
    MAX(observed_at) FILTER (
        WHERE business_outcome = 'READ_SUCCEEDED'
    ) AS last_read_success_at
FROM api_request_events
WHERE environment = 'production'
  AND observed_at >= TIMESTAMPTZ '2026-08-01 00:00:00+00'
  AND observed_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
  AND integration_id IS NOT NULL
GROUP BY integration_id
ORDER BY v1_served_attempts DESC;
```

### 32.1. Limitations That Must Be Explained

1. Results cover only **the `WHERE`-selected window**, not full history.
2. `last_read_success_at` checks only one business outcome type; POST/async requires different criteria.
3. `integration_id IS NOT NULL` excludes unattributed traffic; **do not conclude there were zero anonymous/failed legacy attempts**.
4. `requested_version='1'` must be tagged via validated parser policy, not untrusted substrings.
5. With **log sampling, dropped events, or collector lag**, `COUNT(*)` is not a billing/usage source of truth.
6. The query does not return `expected_schedule` or owners; **join the registry** using valid keys with permission checks.
7. If one HTTP request emits multiple events due to retries/dual export, deduplicate per definition before counting.
8. `IS DISTINCT FROM` is PostgreSQL syntax; other dialects may need adjustments.

Never use this query to **automatically revoke credentials** without policy/owner confirmation.

### 32.2. Identifying Integrations with "Zero Requests" Must Start from the Registry

Querying only `api_request_events` **cannot return rows for integrations that never sent a request**. Spotting "never activated" or "expected idle" requires:
- A registry table of **all registered integrations**;
- `LEFT JOIN` against request/operation aggregates;
- Expected schedules;
- Activation dates;
- Observation window / collector health periods;
- Reviewed classification rules.

Missing rows in an events table never prove an integration does not exist.

## 33. Example Metrics and Alerts in PromQL

Suppose the provider has **hypothetical metrics**:
- `api_http_requests_total{environment,api_version,route,status_class}`;
- `api_quota_decisions_total{environment,quota_policy,decision}`.

In Prometheus, production v1 requests/second:

```promql
sum(
  rate(api_http_requests_total{
    environment="production",
    api_version="1"
  }[5m])
)
```

Share of v1 traffic relative to v1 + v2 across supported versions:

```promql
sum(rate(api_http_requests_total{
  environment="production",
  api_version="1"
}[5m]))
/
clamp_min(
  sum(rate(api_http_requests_total{
    environment="production",
    api_version=~"1|2"
  }[5m])),
  0.000001
)
```

Quota denial ratio by **policy group**:

```promql
sum by (quota_policy) (
  rate(api_quota_decisions_total{
    environment="production",
    decision="deny"
  }[5m])
)
/
clamp_min(
  sum by (quota_policy) (
    rate(api_quota_decisions_total{
      environment="production"
    }[5m])
  ),
  0.000001
)
```

### 33.1. Warnings When Reading Queries

- Metrics above are **hypothetical names**, not built-in metrics in any system.
- `api_version` should record **resolved version**; invalid requested versions belong in a separate bucket if tracking attempts.
- **Absent time series** are not always equivalent to 0.
- `clamp_min` prevents division by zero, yet **does not turn missing data into a meaningful ratio**; dashboards must show a no-data state.
- The ratio above is **rate-based traffic share**, not percentage of migrated clients.
- If `api_quota_decisions_total` records only `deny` and omits `allow`, the denominator is wrong; metric schemas must be documented.
- Never attach `request_id`/`user_id`/raw paths as labels.
- PromQL over request counters does not replace **billing quota ledgers** and does not prove business completion.

### 33.2. Checking Version Migration Along Two Paths

A good dashboard compares:
1. **v1 attempts/successes** over time; and
2. **v2 business completions for the same consumers**.

If v1 drops and v2 rises while business completions fall sharply, migration may be **failing** rather than succeeding.

## 34. Telemetry Fails Too: Data Quality Is an SLI

An organization can trigger false alerts when:
- Collectors go down, dropping logs;
- Ingestion lags by hours;
- Sampling changes;
- A new gateway renames version labels;
- Node clocks drift;
- Events duplicate after retries;
- A region/cluster is missing from dashboards;
- Usage ledger write paths clog;
- Auth metadata mappings are missing;
- Quota reset times use UTC on the server yet local time in the UI.

### 34.1. Monitoring the Observability Pipeline Itself

| Data quality signal | Question |
| --- | --- |
| Ingestion lag | Have latest events reached the warehouse? |
| Dropped event count | Is any portion of traffic uncollected? |
| Schema validation errors | Are new events missing version/consumer fields? |
| Duplicate rate | Are export retries double-counting? |
| Attribution coverage | What share of authenticated requests carry valid integration IDs? |
| Region/source coverage | Did any source lose data? |
| Clock skew | Are timestamps normalized and how far do they drift? |
| Sampling policy | Which events are complete vs. sampled? |
| Ledger reconciliation | Do quota counts match the charging source of truth? |

When data quality fails, dashboards should display **incomplete/unknown** instead of presenting 0 as fact. Sunsets, client revocations, and billing require **trustworthy evidence**.

### 34.2. Log Retention Affects Sunset Decisions

If raw logs keep only 7 days while batches run every 90 days, raw-log dashboards **miss required history**. Long-term aggregates/usage records may be needed with appropriate retention and data protection. Not everything should be kept forever: balance observability, cost, privacy, and retention obligations.

## 35. Security and Privacy in Integration Monitoring

**Having observability does not mean collecting everything.**

### 35.1. Data Minimization Principles

- Store `route_template`, not raw paths containing IDs/PII.
- Store verified `integration_id`, not access tokens/API keys.
- Store only body metadata like size/type/schema version if needed, never raw learner/certificate payloads.
- Restrict `client_id`/tenant identities by access permission and purpose.
- Cap high-cardinality metrics and cost.
- Exclude IPs/UAs/raw queries from broad partner reports.
- Never let error `detail` expose secrets or another user's private data.
- Enforce log retention, encryption, access audits, and deletion workflows.
- Use cohorts/aggregations on general dashboards; detail mappings only for authorized operations.

### 35.2. Usage Data Is Also Sensitive Information

A table showing when Partner A calls the API, how often, remaining quota, and which tenants are growing can leak business intelligence. Never return Tenant B's API usage to Tenant A. When offering self-service dashboards, enforce authorization on **tables, filters, and exports**, not just UI views.

### 35.3. Anonymization and Hashing Are Not Licenses to Log Everything

Hashed user IDs can still link activity over time and carry re-identification risk. Collect identifiers only per purpose/retention policies, enforce access controls, and minimize scope whenever possible.

## 36. Case Study: Decisions on v1, Quotas, and an Absent Batch

**Hypothetical context:** A certificate platform already supports API v2. The platform team wants to sunset v1 early next year. There are four integrations:

| Integration | Observed signs | Expected schedule | Quota | Unknowns |
| --- | --- | --- | --- | --- |
| **A — Legacy web portal** | Calls v1 daily, mostly successful GETs. | Continuous. | Spare quota. | When can the client upgrade? |
| **B — Month-end sync** | Zero calls for 22 days; last run succeeded. | Last business day of month. | Spare quota. | Does the next batch have a v2 adapter ready? |
| **C — Partner import** | Rising 429s, many POST retries, falling business completion. | Daily. | 80% monthly used, hitting rate limit. | Burst vs. period quota? |
| **D — Disaster recovery** | Zero requests for 100 days. | Only during failover/drills. | Insufficient usage. | Last drill and owner? |

### 36.1. Accurate Assessments

- **A:** clear v1 dependency remains; needs a migration plan, do not sunset immediately.
- **B:** 22 days with zero calls **does not mean retired**. Check month-end schedule, owner, and test v2 during the cycle.
- **C:** integration is **active yet degraded**; investigate 429 policies, retry storms, accepted vs. business success. Do not conclude 429 means monthly quota exhausted solely from 80% usage.
- **D:** expected idle or unknown depending on registry; confirm DR drills rather than auto-revoking credentials.
- **Overall decision:** **NO-GO** for sunset until dependencies/unknowns are resolved. This conclusion applies to the hypothetical data, not any specific live system.

### 36.2. When Can It Flip to GO?

After:
1. A runs v2 successfully across key journeys;
2. B completes at least a representative batch cycle on v2 or holds an approved exception/adapter;
3. C stabilizes quotas/rates and business outcomes without duplicate jobs;
4. D has a confirmed owner, DR plan, and signed-off compatibility approach;
5. Telemetry is complete and policy notices are delivered;
6. Runbooks and rollback/contingency plans are ready;
7. Security, contract, and data-consistency tests pass.

### 36.3. Sample Operational Decision Record

```yaml
review:
  subject: api-v1-sunset-readiness
  environment: production
  review_date: 2026-11-27
  decision: NO_GO
  blockers:
    - integration_A_uses_v1_daily
    - integration_B_month_end_dependency_unverified
    - integration_C_quota_and_retries_need_stabilization
    - integration_D_DR_ownership_unconfirmed
  data_quality:
    ingestion_coverage: needs_validation
    observed_window: 90_days_illustrative
  owner_actions:
    - contact_migration_owners
    - verify_next_month_end_batch
    - inspect_rate_limit_policy_and_attempts
    - schedule_approved_DR_drill
  notes:
    - Synthetic example; not an actual release decision.
```

Never use a manually typed admin flag `migration_status=COMPLETE` as sole proof. Verify **served request versions and real business completions** over a representative period.

## 37. Practice Exercise: Building an Integration Operations Screen

**Simulated data:** You manage a Learning API with 200 registered integrations: 160 use v2, 12 show v1 activity this month, 18 show zero activity in the window, and 10 are rarely used DR/batch jobs. These groups **are not guaranteed mutually exclusive**; overlaps may exist. To build reports, define distinct registrations and cohort priorities.

### 37.1. Tasks

1. Define a trustworthy **`integration ID`** and how to map from client registration to owner/tenant.
2. Distinguish API contract version, SDK version, server build, and ETag.
3. Write a request event schema carrying resolved version, status, quota decision, and request ID without secrets.
4. Pick low-cardinality metric labels; pick which fields belong only in logs.
5. Build a 7/30/90-day report of **attempts, successful business operations, and distinct integrations** by version.
6. Explain why seeing 12 integrations call v1 **does not** prove only 12 depend on v1.
7. Design a registry for the 18 inactive-in-window integrations, including expected cadence and owner.
8. Build rules distinguishing `ACTIVE`, `EXPECTED_IDLE`, `DEGRADED`, `MISSED_EXPECTED_RUN`, `RETIRED`, and `UNKNOWN`.
9. Propose how to monitor a month-end batch and a DR-only integration.
10. Evaluate usage quota 120,000/month, used 96,000, burn 4,000/day, 9 days to reset; compute remaining, percent used, and exhaustion forecast.
11. Distinguish 429 from a 50 RPS rate limit vs. monthly quota exhausted.
12. For POST 202, show how to count attempts, accepted jobs, and terminal successes separately.
13. Propose quota alerts based on forecasts and criticality rather than only an 80% threshold.
14. Write a runbook if 429 rises alongside rising 401; separate the two causes.
15. Design a dashboard covering adoption, legacy usage, quotas, dormancy, and telemetry health.
16. Write hypothetical SQL for last request/last success, explaining limits from windows/sampling.
17. Explain how to detect **unknown version attempted** post-sunset.
18. Write a migration GO/NO-GO report with owners, exceptions, and evidence.
19. State three privacy risks of exposing tenant-level activity to all partners.
20. Set test criteria for when collectors drop data; never infer idle clients from blank dashboards.

### 37.2. Calculation Results

With the hypothetical quota:
- `remaining = 120,000 − 96,000 = 24,000 calls`;
- `used percent = 96,000 / 120,000 = 80%`;
- `time to exhaust = 24,000 / 4,000 = 6 days`;
- With 9 days until reset, projected **exhaustion occurs 3 days early** if traffic holds steady.

A good alert states **confidence level and traffic assumptions**. If month-end schedules include an import spike, average-based forecasts can be overly optimistic; incorporate planned workloads.

### 37.3. Expected Operational Conclusions

- Never sunset v1 solely because v1 RPS is low.
- Never blindly raise quotas when clients hit 429 due to bursts/retry storms.
- Never call a month-end batch "dead" after 20 days of zero requests.
- Never count 202 as a completed business operation.
- Never conclude "zero traffic" when collectors are broken.
- Always maintain **owners, timelines, sufficient evidence criteria, and safe stop mechanisms**.

## 38. Acceptance Criteria in Given–When–Then Format

### AC-01 — Identifying the Actually Served API Version

```gherkin
Given the gateway supports v1 and v2 per policy
When a client requests a valid version
Then telemetry records resolvedApiVersion per the routed version
And does not infer API version from SDK release or ETag
```

### AC-02 — Distinguishing Requested and Resolved Version

```gherkin
Given a client requests an unsupported version
When the gateway rejects the request
Then the event records the requested version and rejected outcome
And does not record that the server served a non-existent version
```

### AC-03 — Distinct Integrations Are Not Request Counts

```gherkin
Given one integration sends 1000 requests and another sends 1 request
When counting distinct integrations using v1 in the window
Then the result is 2 verified integrations
And does not conclude there are 1001 consumers
```

### AC-04 — Traffic Share Is Insufficient for Sunset Decisions

```gherkin
Given v1 traffic is only 0.1% of total requests
And a critical certificate batch still uses v1
When evaluating readiness to retire v1
Then the system does not automatically permit sunset
And requires evaluating business criticality, owner, and migration status
```

### AC-05 — Rejected Legacy Version Calls Are Still Tracked

```gherkin
Given API v1 no longer serves successful requests
When a client keeps sending requests to /v1/certificates
Then telemetry still records legacy attempted and rejected per policy
And dashboards do not treat zero success as zero dependency
```

### AC-06 — Request IDs Are Not Used as Metric Labels

```gherkin
Given the API receives many requests per second
When producing metrics by version and route
Then labels use managed value sets with bounded cardinality
And do not attach requestId, tokens, or raw resource IDs as time-series labels
```

### AC-07 — Attribution Relies on Verified Identity

```gherkin
Given an unauthenticated request
When generating a usage event
Then integrationId is not assigned solely from User-Agent or IP
And failures are classified as unattributed per policy
```

### AC-08 — Tenant Scope Is Not Leaked in Dashboards

```gherkin
Given partner A may view its own quota and usage
When A queries the dashboard or exports
Then the API enforces authorization by tenant and registration
And never returns usage, owner, or quota of partner B
```

### AC-09 — Logs Contain No Credentials

```gherkin
Given a client sends Authorization Bearer to the API
When the gateway writes a request log
Then the log stores no raw Authorization, API key, or session cookie
And keeps only necessary, permitted metadata
```

### AC-10 — Last Request Differs from Last Business Success

```gherkin
Given an integration still sends heartbeats while certificate sync fails
When computing health status
Then lastRequestAt may be recent while lastBusinessCompletionAt stays stale
And the system can mark DEGRADED or missed run per policy
```

### AC-11 — Month-End Batch Not Falsely Marked Retired

```gherkin
Given an integration has a last-business-day-of-month batch schedule
When no requests occur for 20 days before the deadline
Then its status can be EXPECTED_IDLE
And credentials are not revoked merely for 20 days of zero traffic
```

### AC-12 — Missed Expected Run Alerts the Right Owner

```gherkin
Given a batch is expected to finish before a timezone-explicit deadline
When the deadline passes with no terminal success
Then an alert MISSED_EXPECTED_RUN is sent to the appropriate owner
And includes run/checkpoint info for investigation without leaking secrets
```

### AC-13 — DR-Only Integration Has Separate Verification

```gherkin
Given an integration used only during failover
When the API sees no requests for 90 days
Then it does not automatically conclude the integration was retired
And uses owner confirmation or approved DR drills as evidence
```

### AC-14 — Webhook-Only Integration Not Judged by REST Calls

```gherkin
Given an integration only receives webhooks and calls no REST endpoints
When evaluating activity
Then agreed delivery and acknowledgment/outcome signals are used
And it is not marked inactive solely because outbound REST requests equal 0
```

### AC-15 — Quota Units and Windows Published

```gherkin
Given a partner is granted a monthly quota
When the portal displays used and remaining
Then explicit unit, limit, policy scope, and resetAt are shown
And monthly quota is not mixed with per-second rate limits
```

### AC-16 — Remaining Computed Consistently

```gherkin
Given quota limit is 120000 chargeable calls
And the usage ledger records 96000 chargeable calls
When computing quota remaining
Then remaining is 24000 calls
And used percentage is 80%
```

### AC-17 — Quota Exhaustion Forecast States Assumptions

```gherkin
Given quota remaining is 24000 calls
And assumed burn rate is 4000 calls per day
And reset is 9 days away
When forecasting exhaustion
Then time to exhaust is approximately 6 days
And the report states traffic assumptions and uncertainty
```

### AC-18 — Burst 429 Does Not Equal Exhausted Period Quota

```gherkin
Given a caller still has 30000 calls in monthly quota
When sending a burst exceeding the per-second rate limit
Then the API may return 429 per rate policy
And support does not conclude the monthly quota is exhausted
```

### AC-19 — 401 Cannot Be Fixed by Raising Quota

```gherkin
Given an integration receives 401 due to an invalid token
When analyzing errors on the dashboard
Then it is classified as an authentication failure
And quota is not raised nor token validation disabled as a fix
```

### AC-20 — 202 Is Not Counted as Business Completion

```gherkin
Given certificate-issuing POST returns 202 with an operationId
When the pipeline computes HTTP success and business success
Then HTTP attempts/accepted requests are recorded separately
And terminal business success is recorded only with proof the operation finished
```

### AC-21 — Retries Are Not Counted as Multiple Business Intents

```gherkin
Given a POST with idempotency key K loses its response
When the client retries the same business intent and the provider deduplicates per contract
Then the system records separate HTTP attempts
And the business operation is counted per dedup/charging policy
```

### AC-22 — Collector Outage Does Not Create Fake "Zero Usage"

```gherkin
Given the collector drops events from one region
When the dashboard computes traffic or lastSeen
Then data quality is marked incomplete or unknown
And automatic sunset or revocation based on zero traffic is blocked
```

### AC-23 — Quota Counters Check Duplicates and Ingest Lag

```gherkin
Given usage events may be resent after a collector outage
When the system reconciles quota reporting
Then events are deduplicated per authoritative source and definition
And potential latency or discrepancies are disclosed
```

### AC-24 — Quota Alerts Have Accountable Owners

```gherkin
Given forecasts indicate quota will exhaust before reset
When the system creates an alert
Then the alert states policy, unit, usage level, and appropriate owner
And links a runbook to optimize client usage or request a quota change properly
```

### AC-25 — Quota Adjustments Must Be Audited

```gherkin
Given a quota admin is authorized to increase an integration's limit
When the quota policy is changed
Then before/after values, effective time, reason, and approver are recorded
And callers cannot self-grant entitlements via client-sent headers
```

### AC-26 — Rate Limits Protect Other Tenants

```gherkin
Given tenant A generates very high load
When quota/rate policies throttle A
Then the system applies fair-use or backpressure per contract
And never lets A view data or consume quota belonging to tenant B
```

### AC-27 — Integration Ownership Must Be Confirmed

```gherkin
Given a v1 client has traffic yet the registry lacks a valid owner
When evaluating the migration cohort
Then it is marked UNKNOWN_OWNER and an investigation is opened
And it is not marked RETIRED merely from missing information
```

### AC-28 — Migration Requires Verifying v2 Business Success

```gherkin
Given a v1 client begins sending test requests to v2
When the migration dashboard displays adoption
Then it marks migrated only per published operation/business success criteria
And does not treat one GET v2 smoke test as full workflow migration
```

### AC-29 — Sunset Must Check Sparse Activity Cycles

```gherkin
Given monthly batch and DR-only consumers exist
When an owner proposes retiring API v1
Then expected cadences, owner sign-offs, and proper exceptions are evaluated
And decisions are not based solely on 7-day v1 request counts
```

### AC-30 — Legacy Attempts Remain Tracked Post-Sunset

```gherkin
Given v1 was sunset per change policy
When clients still send requests to v1 routes
Then rejected attempts and consumer impact are tracked
And support can diagnose migration issues using authorized data
```

### AC-31 — Expected Schedules Must Respect Timezones

```gherkin
Given a batch runs on the last business day of the month in a published timezone
When the system computes the expected deadline
Then the proper business calendar and timezone are used
And missed runs are not reported due to incorrect UTC date conversion
```

### AC-32 — Govern Log Retention to Fit Integration Schedules

```gherkin
Given an integration calls only quarterly
When designing retention and long-term usage reporting
Then valid aggregates or evidence cover the full cycle per policy
And zero usage is not concluded merely because raw logs expire after 7 days
```

### AC-33 — Quotas Must Not Be Derived from Sampled Tracing

```gherkin
Given distributed traces are sampled at 10%
When calculating quota usage for billing or enforcement
Then reconciled usage ledgers or authoritative sources are used
And trace counts are not randomly multiplied into definitive billing numbers
```

### AC-34 — Version Telemetry Must Not Hide Differential Errors

```gherkin
Given v1 sees many 429s while v2 sees many 2xxs
When dashboards show API version adoption
Then attempted, authenticated, admitted, and business-completed events are separated
And 429 errors are never counted as successful business operations
```

### AC-35 — Release Decisions Based on Evidence

```gherkin
Given a report proposing to sunset v1
And telemetry is incomplete or batch owners have not confirmed
When the release committee reviews the decision
Then the outcome is NO_GO or INVESTIGATE per policy
And UNKNOWN is never allowed to turn into GO automatically
```

## 39. Common Misconceptions

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| "v1 has only 1% RPS, so we can turn it off." | RPS does not reflect criticality. | Inspect distinct clients, workflows, and owners. |
| "Nobody called v1 today." | Could be batch, DR, or offline. | Windows must match cadences, not just 24h. |
| "No logs means no usage." | Collector could fail or retention be short. | Check data quality and registry. |
| "SDK v3 equals API v3." | SDK may still call API v1. | Track resolved API contract version. |
| "ETag v9 is API v9." | ETag is a representation validator. | Separate resource state from contract version. |
| "Client sent version X, so X was served." | Unsupported requests may be rejected. | Requested differs from resolved version. |
| "One million requests means one million consumers." | One client can send many attempts. | Count distinct verified integration IDs. |
| "A token prefix reliably identifies users." | Tokens/secrets are sensitive and rotate. | Use authenticated identity and owner registry. |
| "Use User-Agent/IP to determine owner." | Spoofable, NAT, proxy. | Rely on auth registration and owner mapping. |
| "Recent last request means healthy integration." | Heartbeats can pass while business fails. | Track last business success. |
| "Zero GETs means no integration." | Webhook-only integrations exist. | Pick the expected signal matching the flow. |
| "Inactive 30 days means retired." | Month-end/quarterly/DR schedules exist. | Retired is a state requiring confirmation. |
| "Monthly quota and RPS are the same." | Different time scales and units. | Separate quota, rate, concurrency, and budget. |
| "Quota remains, so 429 must be a bug." | Burst limit may be exceeded. | Check all policy dimensions. |
| "429 definitely means monthly quota exhausted." | Could be short-term rate limiting. | Expose clear error code/policy. |
| "401 caused by exhausted quota." | 401 relates to authentication. | Check token issuer/audience/expiry. |
| "202 means the job succeeded." | Accepted differs from completed. | Track terminal outcomes. |
| "Retrying the same POST must charge two certificates." | May be one business intent. | Count attempts and side effects separately. |
| "Quota usage = count of 2xx statuses." | Charging policies can differ. | Follow ledger and unit semantics. |
| "Multiply trace counts for billing." | Sampling and bias. | Use complete/reconciled sources. |
| "80% quota is always dangerous." | Depends on reset time and burn rate. | Forecast + schedule + business context. |
| "Burn rate 0 means safe." | Integration may be broken/stopped. | Check expected schedule and collectors. |
| "Raising quotas cures retry storms." | Can amplify bad load. | Fix client backoff/batching. |
| "Disable limiters to fix incidents." | Causes noisy neighbors/resource exhaustion. | Check governance/fairness. |
| "Metrics must carry tenant ID for filtering." | High cardinality and data leakage. | Aggregate metrics; keep details in ACL-protected stores. |
| "Logging full tokens helps debugging." | Severe credential exposure. | Redact and use correlation IDs. |
| "Migration done once a client does one GET v2." | Workflows/async paths may not be tested. | Verify business success. |
| "Once sunset is done, stop watching v1." | Legacy requests still arrive and fail. | Monitor rejected attempts. |
| "Sending Deprecation header is enough." | Infrequent clients may miss it. | Owner outreach, docs, multi-channel notice. |
| "Quota changes are internal configs." | Can break active clients. | Contract governance and auditing. |
| "Available telemetry is always accurate." | Ingest lag, sampling, duplicates exist. | Data-quality SLIs and reconciliation. |
| "No owner means safe to delete." | Unknown is not retired. | Investigate/verify permissions and plans. |

## 40. Checklist Before Making API Operational Decisions

- [ ] Integration inventory keyed by **verified ID**, owner, and tenant scope.
- [ ] Sandbox/production environments and API versions clearly separated.
- [ ] Distinguished API contract version, SDK release, server build, and ETag.
- [ ] Record `resolved_api_version` per gateway/server policy, not only raw headers/paths.
- [ ] Monitor both legacy served and legacy attempted-but-rejected.
- [ ] Count attempts, authenticated, admitted, 2xx, errors, and business completions separately.
- [ ] Distinct integration counts are never equated with request volumes.
- [ ] Legacy consumers segmented by criticality, route, owner, and migration status.
- [ ] Measurement windows cover monthly/quarterly batches, DR, or relevant offline users.
- [ ] Expected schedules and dedicated business signals defined for low-activity integrations.
- [ ] Last request, last success, last terminal completion, and last contact distinguished.
- [ ] Silence is never treated as retired or used to auto-delete client registrations.
- [ ] `UNKNOWN` state defined when owners or telemetry are missing.
- [ ] Metric labels kept low-cardinality; logs/traces governed by access policies.
- [ ] Never log Bearer tokens, API keys, cookies, PII, or sensitive raw responses.
- [ ] Self-service usage dashboards enforce tenant-level authorization.
- [ ] Monitored ingest lag, dropped events, sampling, and duplicate events.
- [ ] Usage counters reconciled with ledgers for billing or hard quotas.
- [ ] Quotas specify subject, unit, policy, window, reset timezone, and scope clearly.
- [ ] Short-term rate limits, usage quotas, concurrency, cost, and global protections separated.
- [ ] 429 classified by policy; not confused with 401/403/503.
- [ ] Retry guidance, backoff, jitter, and budgets provided to consumers where appropriate.
- [ ] Remaining quota, used percent, and burn-rate forecasts computed accurately.
- [ ] Exhaustion forecasts incorporate reset dates, seasonality, and planned batches.
- [ ] Quota alerts routed by actionability and owner without spamming.
- [ ] Runbooks exist for 429, 401, token rotation, job failures, and collector outages.
- [ ] Quota changes have approvals, audits, effective dates, and expirations if temporary.
- [ ] Never disable limiters or authentication to turn a bad dashboard green.
- [ ] Tenant fairness and heavy-resource cost limits evaluated.
- [ ] Webhook-only, async, and DR integrations verified with the right expected signals.
- [ ] v2 migration guides and business-workflow success verification in place.
- [ ] Owners still on v1 contacted, rather than relying solely on RPS shares.
- [ ] Deprecation/sunset plans use multi-channel notifications and time-bounded exceptions.
- [ ] Evidence confirms no unresolved dependencies remain or approved contingencies exist.
- [ ] Pre-sunset reviews enforce GO/NO-GO/UNKNOWN criteria.
- [ ] Post-sunset attempts to call v1, errors, and support cases remain monitored.
- [ ] Runbooks/canaries/rollbacks cover routing, schemas, permissions, and business data.
- [ ] Do not treat local completion reports or telemetry dashboards as academic certification or released products.

**Key takeaway:** API operational governance requires simultaneously observing **the actual contract version being served, policy-based usage/quotas, and each integration's business health**. Low v1 traffic does not mean zero remaining dependencies; 429 does not necessarily mean an exhausted period quota; zero recent HTTP requests do not mean a batch, webhook receiver, or DR system has retired. Combine **owned inventories, trustworthy telemetry, expected schedules, quota ledgers, business completions, and migration evidence** before alerting, adjusting limits, or sunsetting. Good decisions preserve integration contracts, privacy, resource fairness, reliability, and compatibility.
