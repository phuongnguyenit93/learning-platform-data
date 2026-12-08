# Containment Runbook Without Taking Down the Entire Service

When an API is abused, the first instinct is often to immediately block every suspicious request. Yet an overly broad block can disrupt legitimate customers, impact multiple tenants, or bring down the entire system. Conversely, waiting too long to verify allows abuse to continue exhausting resources, leaking data, or causing business damage.

A containment runbook must help operations teams **reduce the impact of abuse within the narrowest effective scope, monitor effectiveness, and broaden measures only when necessary**. The goal is to protect API confidentiality, integrity, and availability while preserving critical legitimate flows.

For example, a search endpoint is called at high speed by an API key. Turning off the entire `search-api` deprives users of every tenant of search functionality. Limiting only the misbehaving key, reducing page size, setting dedicated quotas for expensive endpoints, and routing heavy queries to a queue reduces load while continuing to serve most users.

This runbook focuses on containment during signs of abuse such as brute force, credential stuffing, enumeration, scraping, resource exhaustion, spam, business-flow abuse, or anomalous traffic. It should integrate with the organization's general incident response process.

## 1. Containment Goals and Principles

Containment is a set of temporary measures intended to stop an incident from spreading or minimize damage while the team investigates the root cause and prepares long-term remediation. Containment does not necessarily mean shutting down the entire service. A sound measure must clearly specify target, scope, duration, owner, and removal criteria.

Operational principles:

1. **Minimize scope:** target the specific credential, client, principal, tenant, route, action, or request type exhibiting abuse rather than blocking the entire service.
2. **Protect critical flows:** keep essential endpoints available for login, payments, transaction completion, health checks, and recovery in agreed priority order.
3. **Observable changes:** every measure must have metrics/logs showing whether it reduced abuse or simply shifted traffic to another path.
4. **Prefer reversible measures:** start with throttling, quotas, challenges, or feature restrictions; resort to broad blocks or disabling only when threat severity demands it.
5. **Fail safe per function:** when anti-abuse systems fail, sensitive endpoints must never bypass authentication or authorization; public read endpoints may use different fallback policies.
6. **Preserve necessary evidence:** retain request IDs, principal/client, timestamps, routes, and reason codes; avoid storing unnecessary secrets or sensitive payloads.
7. **Set duration and exit criteria:** temporary containment must have an owner, expiry/review time, and rollback criteria.

No single containment action is safe for every scenario. Blocking an IP can help when the attack origin is unambiguous, yet can harm users behind NAT, mobile networks, or shared proxies. IP-based rate limiting should supplement user/client/tenant limits, not serve as the sole dimension.

## 2. Distinguishing Abuse Incidents from Legitimate Traffic Surges

Increased traffic does not automatically mean an attack. Marketing campaigns, flash sales, scheduled syncs, client retries after an outage, or new releases can cause sharp request spikes.

Before containment, cross-check multiple signals:

- **Caller origin:** principal, API key, client ID, tenant, IP/ASN, user-agent, and geographic region if authorized for collection.
- **Request patterns:** route, method, query patterns, body size, page size, repetition cadence, distinct object IDs, and success rate.
- **System impact:** CPU, memory, database connections, queue depth, p95/p99 latency, timeout rate, external service costs, and 4xx/5xx errors.
- **Change context:** recent releases, quota adjustments, product campaigns, batch schedules, dependency outages, or client updates.
- **Security outcomes:** authentication failures, authorization denials, continued use of revoked credentials, cross-tenant access, or anomalous business-flow actions.

Common indicators:

| Indicator | May Point To | What to Verify |
|---|---|---|
| Multiple failed logins across many accounts | Credential stuffing or brute force | Distribution by account, client, IP, and user-agent; check if a buggy client is misconfigured |
| One principal probing consecutive IDs | Enumeration or BOLA probing | Whether IDs are sequential, 403/404 ratios, whether objects span multiple tenants |
| One API key spiking traffic on a route | Leaked key or buggy client | Key owner, client release/version, calling origin, and key scopes |
| Valid requests with huge page sizes/batches | Resource exhaustion | CPU/DB time, response sizes, and contractual limits |
| Surges in OTP, signup, or refund operations | Business-flow abuse | Account counts, recipients, transactions, costs, and final outcomes |
| Synchronized retry surge after timeouts | Retry storm | Which dependency failed first, client retry policy and backoff |

If evidence remains weak, enable heightened monitoring, tighten limits on a single heavy endpoint, or apply selective challenges. Avoid broad blocks based solely on a single IP or traffic graph.

## 3. Incident Severity and Response Tiers

Organizations should define severity based on real impact and trajectory, not merely request counts. For example, a small number of requests can leak sensitive data; conversely, a large traffic burst might just be client retries causing no real harm yet.

| Level | Typical Impact | Initial Response |
|---|---|---|
| SEV-3 / Low | Elevated traffic or limit errors on one client; no notable service impact | Monitor, verify origin, apply narrowly scoped quota adjustments |
| SEV-2 / Medium | One endpoint or tenant degraded; signs of repeated abuse | Assign incident lead, apply containment by client/route/tenant, post regular updates |
| SEV-1 / High | Multiple tenants affected, data exposure risk, unauthorized transactions, or widespread resource exhaustion | Incident command, urgent containment, protect critical flows, coordinate security/ops/product |

These are example classifications; use your organization's existing severity definitions if available. Whenever there is risk of data loss, unauthorized access, or financial harm, treat it as a security incident even if availability appears normal.

## 4. Roles and Decision Authority

A runbook must state who has authority to modify traffic policies, verify security impact, and decide on rollbacks. During major incidents, avoid having multiple people concurrently editing gateway, WAF, application config, or quotas without a single coordinator.

| Role | Responsibilities |
|---|---|
| Incident lead | Sets priorities, assigns tasks, approves broad changes, and coordinates updates |
| Service owner | Understands endpoints, dependencies, SLOs, and user impact |
| Security responder | Evaluates attack indicators, credentials, authorization, and affected data |
| SRE/Platform | Implements rate limits, traffic shaping, scaling, circuit breakers, and infrastructure rollbacks |
| Product/Customer operations | Identifies critical flows, affected customers/tenants, and appropriate messaging |
| Scribe | Records timeline, decisions, actors, changes, and outcomes |

For minor incidents, one person may wear multiple hats. However, decisions to block a tenant, disable payments, or alter global policies require clear accountability and documented rationale.

## 5. Containment Sequence

The sequence below helps teams respond systematically. In severe incidents, steps may run in parallel while maintaining a single coordinator and logging every change.

```mermaid
flowchart TD
    A[Abuse alert or report] --> B[Triage and confirm impact]
    B --> C[Identify principal, route, tenant, and dependencies]
    C --> D[Choose narrow, reversible measure]
    D --> E[Apply via canary or small scope]
    E --> F{Abuse drops and SLOs stable?}
    F -->|Yes| G[Maintain measure, monitor, and investigate]
    F -->|No| H[Adjust scope or measure]
    H --> E
    G --> I[Remediate root cause and verify]
    I --> J[Roll back containment per criteria]
    J --> K[Post-incident review]
```

### Step 1: Record and Scope the Incident

Record detection timestamp, alert/source, service, environment, routes, API versions, and affected metrics. Identify whether requests originate from users, client apps, API keys, workloads, or partner integrations.

Create an incident record and attach relevant request/trace IDs. Capture a pre-containment baseline if possible: traffic, latency, error rate, resource utilization, and blocked request count. This helps evaluate whether subsequent measures work.

### Step 2: Determine Blast Radius

Answer these questions:

- Is only one route or multiple endpoints affected?
- Is one client/API key, one user, one tenant, or multiple tenants affected?
- Is traffic concentrated in one region, one gateway, or system-wide?
- Are shared dependencies like databases, caches, queues, or external services overloaded?
- Are there signs of unauthorized data access, data modification, or solely availability degradation?
- Which flows must stay protected so users can still log in, complete transactions, or recover accounts?

Distinguish where traffic originates from where impact lands. A search endpoint can overload a shared database and degrade the profiles API too. Containment should limit load-generating queries at the source or specific route while protecting shared connection pools and dependencies.

### Step 3: Pick the Smallest Effective Action

Prioritize measures in this suggested order:

1. Reduce per-request cost: page size, batch size, payload size, query depth, timeout, or concurrency.
2. Limit by specific principal/client/API key/tenant and action.
3. Slow down or queue resource-intensive requests; return `429` or `503` with appropriate `Retry-After`.
4. Challenge or require additional verification for risky request groups.
5. Temporarily lock a specific credential/client when compromise or hijacking is evidenced.
6. Temporarily disable a specific feature or route when narrower measures prove insufficient.
7. Block broad traffic ranges or shut down an entire service only when severe risk leaves no effective narrow alternative.

This is not a rigid order. If active data exfiltration or unauthorized transactions are occurring, revoking credentials or disabling actions may need to happen immediately. Choices must tie directly to verified evidence and assessed impact.

### Step 4: Execute with Controls

Where supported, apply policies to one small client/tenant first, then expand based on signals. Validate configurations before publishing; confirm exact route/method/identity matching; log start time and review deadline.

With gateway or WAF changes, check rule ordering and avoid rules broader than intended. A deny rule on `/api/*` can accidentally block login, webhooks, health checks, or essential APIs.

### Step 5: Measure Effectiveness and Side Effects

Monitor concurrently:

- Traffic and throttle/block rates by principal, tenant, and route.
- p95/p99 latency, error rates, timeouts, and queue depth.
- Database connections, CPU, memory, and dependency saturation.
- Rate of legitimate requests rejected or delayed.
- Critical business flows such as login, checkout, payment status, and account recovery.
- Signs of attackers shifting to other IPs, credentials, routes, or API versions.

A measure is effective only if it reduces abuse impact without causing greater service degradation. If blocked requests rise yet database load stays high, check whether load shifted to another route or tasks are already queued.

### Step 6: Remediate and Lift Containment

Once the root cause is fixed, test with simulated or canary traffic, verify updated policies, and reopen incrementally. Remove temporary rules carrying explicit owners/expirations; retain controls promoted into permanent operational policies.

Never delete logs, audits, or incident records when lifting rules. Record who lifted them, when, why, and post-rollback results.

## 6. Containment Measures by Layer

### 6.1. Multi-Dimensional Rate Limiting

Rate limiting caps requests over a time interval. Instead of limiting solely by IP, combine multiple dimensions:

- Authenticated principal/user.
- Client ID or API key.
- Tenant or organization.
- Endpoint/action and HTTP method.
- IP/subnet/ASN as supplementary signals.
- Resource type or estimated request cost.

For example, a user may call a profile-read API 60 times/minute yet initiate only 3 OTP requests within a given interval. A tenant can have a dedicated export quota; a partner API key can have a contractual quota. Limits should reflect the cost and risk of each action.

IP-only rate limits can block legitimate users behind NAT or miss distributed botnets. Account-only rate limits can be exploited to lock out victim accounts via deliberate request floods. Combine limits, detection, and appropriate responses.

### 6.2. Quotas and Resource Budgets

Rate limits typically measure request counts; quotas can measure resource consumption or usage rights over a period. Examples:

- Number of records exported per day.
- Number of SMS/OTPs sent per user, tenant, or client.
- Total pages or bytes returned.
- Number of concurrently running report jobs.
- External service calls or estimated cost.

For resource-heavy endpoints, bound both input sizes and execution costs. Even 1 request/second can exhaust resources if each request runs an expensive query or downloads massive files.

### 6.3. Traffic Shaping and Queues

Traffic shaping regulates request arrival rates; queues absorb bursts and pace processing to actual capacity. Move exports, reports, or media processing onto queues instead of running synchronously on request threads.

Control points:

- Bound queue depth and concurrent workers.
- Set job deadlines/TTLs; drop stale jobs.
- Enforce per-principal/tenant quotas so one customer cannot monopolize workers.
- Design idempotency so retries do not create duplicate side effects.
- Prioritize jobs according to defined business priorities.
- Return job status and allow bounded client polling.

Queues do not eliminate load; they merely shift when processing occurs. Unbounded queues allow attackers to shift resource exhaustion from API threads onto queue storage or workers.

### 6.4. Challenges and Step-Up Verification

For login, registration, OTP sending, or automation-prone actions, require CAPTCHA, proof-of-work, device/risk checks, or step-up authentication for anomalous groups. Apply challenges selectively so legitimate users are not unduly burdened.

Challenges do not replace authentication or authorization. If an authenticated request lacks object access permissions, solving a CAPTCHA does not authorize it. For sensitive transactions, step-up must bind to action/transaction intent per policy.

### 6.5. Credential Containment

If an API key, token, or service credential shows signs of compromise:

1. Identify credential ID/client owner and current scopes.
2. Assess accepted requests and potentially accessed resources.
3. Revoke or temporarily disable the specific credential; never merely remove a secret from logs/repositories and consider the issue resolved.
4. Issue replacement credentials via secure channels if legitimate clients must continue operating.
5. Reduce scopes/quotas and set appropriate expirations on replacement credentials.
6. Verify requests using the old credential are rejected at both gateway and service layers.

If a credential is shared across multiple clients, evaluate impact before revoking. Post-incident, separate credentials so future compromises can be isolated per client without disrupting entire integrations.

### 6.6. Tenant/Client Isolation

If abuse is concentrated in a single tenant, reduce quotas, temporarily lock specific actions, or isolate that tenant's jobs. Verify administrative credentials were not hijacked and maintain support paths for recovery.

Avoid blocking an entire tenant because of one misbehaving user if disabling that specific principal or API key suffices. Conversely, if tenant admin credentials are compromised and multiple users are affected, partial tenant restriction may be necessary.

### 6.7. Circuit Breakers and Dependency Protection

Circuit breakers stop services from calling failing or overloaded dependencies. When error/timeout rates exceed thresholds, the circuit opens to fail fast, then probes via half-open state.

Circuit breakers protect dependencies and thread/connection pools, though dependent features become temporarily unavailable. Apply per specific dependency/operation, define proper fallbacks, and never return fake success data as if a transaction succeeded.

For retries, use exponential backoff with jitter and cap retry counts. Retry storms can turn a minor outage into a system-wide failure.

### 6.8. Temporarily Disabling Specific Features

If a feature causes heavy load or is actively exploited, disable that specific action via feature flag or gateway policy. For example, pause CSV exports while keeping paginated report viewing active; pause SMS OTP sending while preserving alternate verification channels if policy permits.

Emergency feature flags require:

- Clear scope: route/action/tenant/client/environment.
- Owner and expiration/review timestamp.
- Dependency and business-flow impact assessment.
- Auditing on toggle and metrics tracking affected requests.
- Pre-tested recovery path.

Never use one global kill switch for an entire service when the abused feature can be isolated.

## 7. Protecting Availability During Containment

Containment can create side effects if policies are overly broad or overlook dependencies. Clearly define priority flows and acceptable degraded modes.

### 7.1. Classifying Endpoints by Criticality

Example table:

| Endpoint Group | Operational Priority | Measures Under Overload |
|---|---|---|
| Authentication/session refresh | High | Limit by account/client, selective brute-force protection, keep valid login paths open |
| Payment/transaction status | High | Keep status queries open; throttle new transaction creation if needed and ensure idempotency |
| Account recovery | High but sensitive | Strict rate limits, anti-enumeration, keep safe recovery flow available |
| Search/list | Medium | Reduce page size, serve valid caches, bound query cost and concurrency |
| Bulk export/report | Deferrable | Queue, tenant quotas, pause new jobs or reduce workers |
| Auxiliary analytics/telemetry | Lower | Sample, batch, or temporarily reduce granularity |

Priorities must match the product. For instance, in a payment system, transaction status must stay available so users do not resubmit completed transactions. In other systems, priority flows might be account recovery or medical data access.

### 7.2. Intentional Degraded Mode

Degraded mode lets the system continue delivering core functionality while limiting secondary components. Examples:

- Disable large exports while allowing paginated data viewing.
- Reduce page size and concurrency instead of blocking all read requests.
- Serve cached data only when freshness and authorization permit; never serve private data from cache across tenants.
- Pause non-urgent tasks while preserving committed jobs or tasks whose cancellation would corrupt state.
- Reduce dashboard refresh frequency while preserving primary transaction flows.

Degraded modes must be designed and tested before incidents occur. Never test degraded modes for the first time while production is overloaded.

### 7.3. Preventing Anti-Abuse Controls from Becoming an Internal DoS

Controls also consume resources. For example, calling a synchronous risk-scoring service on every request can turn the risk service into a bottleneck; issuing CAPTCHA challenges to every user increases load and hurts conversion; logging full request bodies can fill storage.

Cap the cost of anti-abuse mechanisms themselves:

- Short-lived caching of policy/risk decisions where appropriate with invalidation.
- Bound log sizes, sample normal traffic, and preserve full audits for critical events.
- Enforce timeouts and circuit breakers on anti-abuse dependencies.
- Avoid multiple external service calls in synchronous request paths.
- Set quotas on queues, challenge generation, and automated investigative jobs.

## 8. Scenario-Specific Runbooks

The following scenarios are templates to adapt to your organization's architecture and policies.

### 8.1. Login Credential Stuffing or Brute Force

**Indicators:** numerous failed logins across multiple accounts, traffic concentrated on login endpoints, distributed sources or automated user-agents.

**Containment:**

1. Identify account/client/IP patterns and rule out mass login failures from a buggy client.
2. Apply calibrated per-account and per-source rate limits; avoid permanently locking accounts solely from failed attempts.
3. Apply challenges/risk checks to suspicious traffic; require MFA or step-up where policy indicates risk.
4. Protect recovery endpoints so attackers do not pivot to probing or spamming recovery channels.
5. Monitor legitimate login rejection rates, impacted account counts, and traffic shifting to other endpoints.
6. If specific credentials are confirmed leaked, reset/revoke per procedures and notify appropriately.

**Avoid:** blocking large IP ranges shared by legitimate customers; mass-locking accounts solely from failed requests.

### 8.2. Data Enumeration or Scraping

**Indicators:** a principal iterating many IDs, continuous pagination, repetitive query patterns, or large data exports.

**Containment:**

1. Inspect authorization logs, object/tenant scopes, and response sizes.
2. Restrict page sizes, page counts, query rates, and exports per principal/tenant.
3. Block or constrain abused credentials/clients; keep essential read endpoints running for legitimate clients.
4. Verify whether unauthorized data was accessed or reads stayed within valid scope.
5. Add detection for ID enumeration and response patterns; audit caches/CDNs to prevent private data leaks.

**Avoid:** merely switching IDs to UUIDs or blocking public URLs without fixing object authorization.

### 8.3. Resource Exhaustion from Valid Requests

**Indicators:** endpoints returning 200 while latency and DB time climb, large page sizes, deep queries, heavy payloads, or CPU-intensive tasks.

**Containment:**

1. Profile cost per route and parameter; trace expensive queries or dependencies.
2. Bound payload, page size, query depth, batch size, timeouts, and concurrency.
3. Offload heavy work to bounded queues; scale down workers or pause low-priority jobs.
4. Enable caching only where data and authorization scopes permit.
5. Monitor database pools, queue depth, latency, and legitimate request rejection rates.

**Avoid:** blindly scaling horizontally indefinitely when each request still imposes unbounded load on databases or metered services.

### 8.4. Compromised API Key or Token

**Indicators:** credentials used from unfamiliar clients/origins, traffic spikes, sensitive endpoint calls, or keys exposed in repositories/logs.

**Containment:**

1. Identify key ID, owner, scopes, tenant, and accepted requests.
2. Revoke compromised credentials; confirm both gateway and services reject subsequent requests.
3. Provision new keys via secret manager or secure channels if legitimate clients need continuity.
4. Narrow scopes/quotas and separate credentials if previously shared.
5. Audit accessed data or actions, preserve evidence, and notify per procedures.

**Avoid:** merely deleting keys from source code or blocking current IPs while the credential remains active.

### 8.5. Abuse Within a Single Tenant or Partner

**Indicators:** anomalous traffic, exports, OTPs, or transactions concentrated on one tenant/client.

**Containment:**

1. Verify tenant/client owner and check whether admin credentials were hijacked.
2. Limit specific actions or quotas before locking the entire tenant.
3. If isolation is needed, preserve support, transaction status, and recovery endpoints per policy.
4. Notify operations/partner contacts via approved channels; never send sensitive info over insecure channels.
5. Reopen only after the owner confirms remediation and updated policies are verified.

### 8.6. Retry Storm or Dependency Outage

**Indicators:** multiple services retrying simultaneously, growing queues, cascading timeouts, and open circuit breakers.

**Containment:**

1. Identify the first failing dependency and temporarily curb caller retries/concurrency.
2. Enable exponential backoff with jitter, retry caps, and end-to-end request deadlines.
3. Open circuit breakers on failing operations; return retryable errors with `Retry-After` where appropriate.
4. Keep endpoints independent of the failing dependency operational where possible.
5. Never replay non-idempotent transactions; verify idempotency keys and state before retrying.

**Avoid:** increasing retries or mass-restarting services without relieving pressure on the failing dependency.

## 9. Example Layered Containment Decisions

Suppose `POST /api/reports/export` jumps from 20 to 1,500 requests/minute. Database CPU spikes, the export queue fills up, and users still need to view basic reports.

A containment plan might look like:

| Scope | Action | Rationale |
|---|---|---|
| Export endpoint | Lower concurrency and cap records per job | Reduce per-request cost |
| Abnormal client/API key | Temporarily lower quota or revoke if compromised | Isolate identified traffic source |
| Tenant | Enforce per-tenant export quota aligned with contract and baseline | Prevent one tenant from starving other tenants' workers |
| Queue | Cap depth, prioritize accepted jobs, drop expired jobs | Prevent unbounded queue growth |
| Reports read API | Keep read-only active with smaller page size | Maintain core functionality |
| Database | Limit connections/concurrency for export workers | Protect shared dependency |

After applying, the team monitors queue depth, database CPU, read API latency, export success rates, and throttled request counts. If export traffic remains high across multiple clients with no signs of compromise, it may reflect genuine increased demand; scale capacity or adjust quotas as planned rather than continuing to block.

## 10. Designing Safe Containment Rules

An operational rule should clearly specify match conditions and impact scope. Illustrative configuration example:

```yaml
ruleId: temporary-export-throttle-2026-11
scope:
  service: reports-api
  route: POST /api/reports/export
  clientId: partner-client-17
action:
  type: rate-limit
  limit: 10
  window: 1m
  response: 429
  retryAfter: 30s
owner: incident-commander
reason: abnormal-export-burst
expiresAt: 2026-11-18T14:00:00Z
reviewAt: 2026-11-18T13:30:00Z
```

This is an illustrative example, not a specific gateway's schema. In practice, clearly define:

- Exact normalized route, method, and identity matched by the rule.
- Whether limits use token bucket, fixed window, sliding window, or another algorithm.
- Whether limits are shared across instances or per-instance buckets.
- Behavior when the rate-limit store or policy service is unavailable.
- Whether responses include `Retry-After` and stable error codes for client handling.
- Expiration, owner, reason, and rollback procedure.

If each gateway instance maintains local counters, total effective quota can exceed expectations during horizontal scaling. If using distributed counters, the store becomes a new dependency requiring timeouts, fallbacks, and overload protection.

## 11. Lifting Containment and Restoring Service

Emergency rules must not remain indefinitely. Once root cause is fixed or risk subsides, roll back incrementally:

1. Confirm fixes are deployed and verified on canary or narrow scope.
2. Verify related credentials, permissions, validation, quotas, or dependencies work properly.
3. Relax one limit at a time; observe traffic and SLOs before relaxing further.
4. Remove expired temporary blocks/throttles; retain reviewed long-term policies.
5. Check queued jobs, retried requests, pending transactions, and data needing reconciliation.
6. Notify service owners/tenants/partners if changes affect them.
7. Close the incident once recovery criteria are met and action items have owners.

If reopening triggers recurring abuse, revert to the prior containment state and update hypotheses. Never delete rules or make bulk changes solely to turn dashboards green.

## 12. Preserving Evidence and Protecting Data

During containment, retain enough information to determine root cause and impact scope:

- Synchronized timestamps, request IDs/trace IDs, and service/version.
- Identified principal/client/API key IDs; never log secrets.
- Route template, method, status, latency, size, and reason code.
- Authentication/authorization outcomes and quota decisions.
- Enabled/disabled rules, executor, timestamp, reason, and outcome.
- Resource utilization and dependency saturation metrics.

Never log passwords, access/refresh tokens, API keys, session cookies, private keys, or full sensitive payloads. If sample requests must be retained for investigation, mask personal data and secrets, restrict access, encrypt, and set retention periods. Evidence must be protected against tampering and shared only through authorized channels.

## 13. Containment Decision Log Template

Every action should have a concise record so the next on-call engineer understands why the rule exists and how to restore normal state:

```text
Incident: INC-2026-041
Service/Environment: reports-api / production
Observed: export request burst from partner-client-17
Impact: export queue saturated; report read latency elevated
Evidence: request IDs, trace IDs, route metrics, client ID
Containment: temporary rate limit on export route for one client
Scope: POST /api/reports/export, partner-client-17
Owner: incident commander / service owner
Applied at: 13:10 UTC
Review at: 13:30 UTC
Expiry: 14:00 UTC
Success criteria: queue depth falling; read API p95 back within SLO
Rollback: remove temporary rule after client fix and canary validation
```

Never put tokens, keys, or personal data into incident notes. This template is illustrative; use your organization's incident management system and standard timezone.

## 14. Metrics for Evaluating Containment

Containment must be evaluated by both abuse reduction and service preservation:

| Metric | Meaning |
|---|---|
| Abuse request rate | Rate of requests identified as abusive before and after containment |
| Block/throttle rate by scope | Requests limited per principal, client, tenant, or route |
| False-positive rate | Proportion of legitimate requests blocked or throttled |
| p95/p99 latency | Experience of requests still being served |
| Error rate by endpoint | Impact on features and legitimate clients |
| Dependency saturation | CPU, DB connections, queue depth, memory, and external API usage |
| Critical-flow success rate | Success rate of login, payment status, recovery, or priority flows |
| Time to contain | Elapsed time from incident confirmation to impact containment |
| Time to recover | Elapsed time to restore service to acceptable levels |

Never optimize a single metric in isolation. For instance, a high block rate may mean the rule stops abuse, or it may indicate massive false positives. Lower latency while payment success rate plunges is not a successful containment outcome.

## 15. Operational Checklist During API Abuse

- [ ] Record incident, timestamp, service, route, version, and coordinator.
- [ ] Identify abuse pattern using multiple signals; distinguish from legitimate traffic or retry storms.
- [ ] Identify affected principals/clients/API keys, tenants, IPs, and dependencies.
- [ ] Assess risks to data, transaction integrity, and availability.
- [ ] List critical flows to preserve and endpoints suitable for degradation.
- [ ] Select narrowest effective and reversible containment measures.
- [ ] Rate limit/quota across multiple dimensions; do not rely solely on IP.
- [ ] Bound request cost, payload, page size, batch, concurrency, and queues.
- [ ] Revoke specific compromised credentials; verify old credentials are actively rejected.
- [ ] Roll out rules via canary or narrow scope where incident severity permits.
- [ ] Monitor abuse rate, false positives, SLOs, critical-flow success, and dependency saturation.
- [ ] Record owner, reason, review time, expiry, and rollback for every temporary rule.
- [ ] Preserve evidence while masking secrets and sensitive data.
- [ ] Fix root cause, test, and reopen incrementally.
- [ ] Audit pending jobs/transactions and conduct a post-incident review.

## 16. Practicing the Runbook Before You Need It

A runbook is only useful if operations teams know how to execute it and the system supports the documented actions. Conduct periodic drills in staging or controlled test environments:

- Simulate a leaked API key and verify only that key is revoked.
- Generate burst traffic on a heavy route and test reducing page size/concurrency while keeping read endpoints up.
- Simulate credential stuffing and measure false positives for users behind NAT.
- Saturate queues to verify queue bounds, backpressure, and job prioritization.
- Inject dependency timeouts to verify circuit breakers, retry backoff, and idempotency.
- Toggle emergency feature flags on and off; confirm no forgotten temporary rules linger.
- Drill restoring credentials/clients/tenants after verifying root-cause remediation.

After drills, update the runbook with actual commands/configs, owners, required permissions, policy propagation delays, and dependencies. Never put production secrets or tokens into drill documentation.

## 17. Key Principles to Remember

Effective containment reduces abuse impact while preserving critical legitimate flows. Before blocking, understand traffic origin, routes, tenants, dependencies, and damage scope. Prioritize limits by principal/client/tenant/action, lower per-request costs, pace queues, and revoke specific credentials. Broaden to larger routes or services only when evidence and impact demand it.

Every temporary rule requires scope, owner, reason, tracked metrics, review time, and rollback steps. Watch both blocked abuse and false positives, latency, and critical-flow success rates. A measure that drops traffic yet locks out all legitimate customers creates a new outage.

After fixing the root cause, lift containment incrementally, reconcile pending requests/jobs/transactions, and promote necessary controls into lasting policies. Runbooks must be rehearsed so teams can act swiftly without experimenting with broad production configurations under pressure.

## References

- OWASP API Security Top 10 (2023) — API4:2023 Unrestricted Resource Consumption.
- OWASP Automated Threats to Web Applications — automation types and abuse patterns.
- OWASP REST Security Cheat Sheet — request limits, validation, and access control.
- Google SRE Workbook — Incident Response, mitigating overload, and graceful degradation.
- RFC 6585 — Additional HTTP Status Codes, including `429 Too Many Requests`.
- RFC 9110 — HTTP Semantics, including `Retry-After` and related status codes.
