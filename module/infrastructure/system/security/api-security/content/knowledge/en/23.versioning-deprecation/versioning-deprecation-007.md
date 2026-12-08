# Measuring Traffic Before Shutting Down Endpoints

An endpoint marked `deprecated` or having a replacement version does not mean clients have stopped using it. Old mobile apps may still be installed on devices, a partner may call the API only at month-end, an internal job may run quarterly, or an unowned client may still be sending requests to the old endpoint. Checking only total requests over a few days before disabling a route can silently disrupt a critical business workflow.

Before shutting down an endpoint, measure traffic long enough to identify who is calling, what they use the endpoint for, whether requests still create business side effects, and whether consumers have moved to the new version. Measurement must cover every access path, distinguish real consumers from health checks/retries/bots, and maintain reliable observability data for a go/no-go decision.

In API Security, this is part of API lifecycle management. Old endpoints must remain protected until actual retirement; traffic measurement reduces accidental outages, uncovers zombie APIs, and identifies unmanaged consumers.

After this lesson, the reader will be able to:

- Define the scope of telemetry to collect before shutting down an endpoint.
- Measure request volume, unique consumers, last seen, frequency, and business impact.
- Select a measurement window suited to both frequent and rare usage cycles.
- Distinguish real client traffic from health checks, retries, scanners, and internal traffic.
- Plan deprecation notices, monitor migration, and conduct controlled shutdown rehearsals.
- Establish go/no-go criteria, rollbacks, and post-retirement verification evidence.

## 1. Why Must Traffic Be Measured Before Shutting Down Endpoints?

Traffic measurement answers a practical question: where is the endpoint still used, by whom, and for which business purpose? An endpoint may receive few requests yet still be critical. For instance, a payroll confirmation API is called only once a month; an account recovery API is called only during incidents; a partner webhook may emit events only when a rare transaction occurs.

Do not use a naive request threshold like “fewer than 100 requests/day can be turned off.” Total volume does not reflect consumer count, criticality, or timing. A single consumer could be a critical payment system; millions of requests could come merely from a misconfigured health check.

### 1.1. Risks of Shutting Down Without Adequate Measurement

- **Disrupting active clients:** legacy mobile apps or SDKs still call the endpoint.
- **Breaking partner integrations:** partners operate on independent, infrequent schedules.
- **Losing periodic workflows:** month-end batches, quarterly reports, or annual tasks never appear in a short measurement window.
- **Missing access paths:** the endpoint is called directly via load balancers, ingress, or old hosts outside the API Gateway.
- **Unidentified consumers:** traffic remains, but only IP or user-agent is visible, leaving organization/owner unknown.
- **Misjudging usage levels:** retries, bots, or health checks inflate volume artificially; log sampling undercounts volume artificially.
- **No rollback path:** discovering a critical client only after shutdown with no fast recovery mechanism.

### 1.2. Traffic Measurement Does Not Replace Inventory and Owner Confirmation

Telemetry proves requests happened, but does not always explain intent or criticality. An endpoint with zero logged traffic may suffer from missing logging; an endpoint with traffic is not necessarily a valid client. Combine inventory, owner confirmation, deployment metadata, client registries, business calendars, and runtime observation.

## 2. Identifying the Exact Endpoint to Measure

Before creating dashboards, standardize the retirement scope. Do not list only a generic path like `/v1/orders`; identify the endpoint by the combination of:

- Hostname/base URL and environment.
- API/service and version.
- HTTP method.
- Route template, e.g., `/v1/orders/{orderId}` rather than individual concrete IDs.
- Query parameters or content types significant to routing if needed.
- Gateway/ingress/load balancer/upstream handling requests.
- Region/cluster or tenant boundary if distributed.

For example, `GET /v1/orders/{id}` and `POST /v1/orders/{id}/refunds` may belong to the same version yet have different consumers, risks, and migration plans. Do not aggregate all `/v1` traffic into one number and conclude every endpoint is unused.

The inventory should link old endpoints to replacement endpoints, deprecation dates, planned sunset dates, service owners, client owners, and known consumer lists. If the API has multiple hostnames or aliases, all must be included in the measurement scope.

## 3. Collecting Telemetry from Every Access Path

No single log source guarantees visibility into all requests. Combine the following sources:

| Source | Useful Information | Blind Spots to Check |
|---|---|---|
| API Gateway/API management | Route, method, client credential ID, status, quota, host | Traffic bypassing the gateway or using another gateway |
| Ingress/reverse proxy/load balancer | Host, route, upstream, status, request time | Direct internal service calls or separate listeners |
| Service access logs | Actual route, processing outcome, latency, business result | Log sampling, log levels, or inconsistent instances |
| Service mesh/network flows | Caller service, destination, port, protocol | May not always expose HTTP routes or end consumers |
| WAF/security telemetry | Scanners, bots, blocked requests, anomalous sources | Does not represent requests reaching the application |
| Distributed tracing | Downstream chains, caller services, correlation IDs | Sampling and trace propagation can drop samples |
| Client registry/SDK analytics | App version, partner/client ID, SDK version | Unregistered clients or disabled telemetry |
| CI/CD/cloud inventory | Deployments, hostnames, ingress, and service versions | Does not prove requests are actively served |

Cross-reference sources to uncover direct access paths, DNS aliases, endpoints running on other clusters, or traffic bypassing the primary observability layer. If the system spans multiple regions, clusters, cloud accounts, or gateways, confirm all are within scope.

### 3.1. Checking Coverage Before Starting the Measurement Window

Before concluding an endpoint is no longer called, verify that:

1. All relevant hosts and routes are collected.
2. Logs/metrics are enabled across all relevant production instances and environments.
3. Logs are not sampled in ways that drop rare requests or low-activity clients.
4. System clocks are synchronized so timestamps are comparable.
5. Log retention exceeds the measurement window and allows querying back.
6. Route templates are normalized properly, neither splitting one endpoint into multiple labels nor merging distinct endpoints.
7. Successful requests, blocked requests, and pre-application failures can be distinguished.

If a telemetry source loses data during a period, mark that window as **insufficient evidence**; never treat it as a zero-traffic period.

## 4. Attributing Requests to Contactable Consumers

Counting requests by IP is insufficient to determine who uses an API. IPs can change, and multiple clients share NATs, proxies, or cloud egress; a single client may also run across multiple regions. Use more stable identifiers whenever possible.

Attributes to collect:

| Attribute | Example | Notes |
|---|---|---|
| OAuth `client_id` | `mobile-app-prod` | Usually the best client identifier when properly managed |
| API key identifier | Issued ID/key label | Store ID or fingerprint only; never store raw API keys |
| Service/workload identity | `billing-worker` | Useful for internal and service-to-service traffic |
| Partner/integration ID | `partner-042` | Links to contracts and technical contacts |
| App/SDK version | `ios-5.8.1` | Helps identify old clients needing upgrades |
| Tenant/account ID | `tenant-17` | Collect only when needed and permitted; protect identifying data |
| User-Agent family | `Android app`, `Java SDK` | Secondary signal, easily spoofed or unstable |
| Source network | IP range or ASN | Supplemental only, never sole identifier |
| Correlation/request ID | `req-abc123` | Links logs across services; not an identity |

Never use `User-Agent` or IP as sole evidence of a consumer. Prioritize authenticated client identities such as OAuth client IDs, mTLS workload identities, or API key identifiers. When no identifier exists, classify the consumer as `UNKNOWN` along with source and confidence level for triage.

### 4.1. Protecting Telemetry Data

Traffic logs may contain personal identifiers, account IDs, query strings, tokens, or business data. Collect only metadata needed to measure usage. Never record `Authorization` headers, cookies, API keys, refresh tokens, or sensitive request bodies. Identifiers can be hashed/pseudonymized to analyze unique consumers while applying appropriate log access controls and retention.

Avoid putting high-cardinality user IDs, emails, tokens, or object IDs into metric labels if doing so leaks data or drives high storage costs. Use aggregate metrics and access-controlled log queries when investigating specific consumers.

## 5. Which Metrics Should Be Measured?

A pre-retirement dashboard should show multiple dimensions, not just total requests.

### 5.1. Request Volume and Time Distribution

- Total requests per day/week/month.
- Requests by method, route, version, host, and environment.
- Peak traffic by hour and day of week.
- Rates of success, `4xx`, `5xx`, timeouts, and WAF/gateway-blocked requests.
- Retry and duplicate request rates where identifiable.

Volume reveals trends but does not prove which clients remain active. Inspect both totals and distributions by consumer.

### 5.2. Unique Consumers and Last Seen

For each consumer, record:

- First seen timestamp (`first seen`).
- Last seen timestamp (`last seen`).
- Active days and request count within the measurement window.
- Frequency and typical calling schedule.
- Endpoints/methods used.
- Status codes and success rates.
- Confirmed owner, application, version, and business purpose.
- Replacement endpoint and migration status.

A client making just one request in 90 days is still an active consumer if that request is a valid business operation. `Last seen` must be interpreted alongside business calendars and owner confirmations.

### 5.3. Business Impact

Request volume does not indicate whether requests produced successful transactions. For critical endpoints, also measure business events or processing outcomes:

- Orders created via the old endpoint.
- Payments/refunds/webhooks processed successfully.
- Exports or reports completed.
- Partner callbacks accepted.
- Background tasks initiated or completed.

Collect business metrics only in aggregate and avoid recording unnecessary sensitive data. Reconciling requests with events helps separate test traffic, health checks, and real transactions.

### 5.4. Measuring by Consumer State

Classify consumers into actionable states:

| State | Meaning | Action |
|---|---|---|
| `ACTIVE_CONFIRMED` | Recent traffic and owner confirms active use | Do not shut down; complete migration |
| `ACTIVE_UNKNOWN_OWNER` | Traffic exists but owner is unknown | Find owner; do not auto-retire |
| `MIGRATING` | Traffic seen on new API while still calling old API | Monitor both and verify cutover |
| `NO_RECENT_TRAFFIC` | No traffic seen in measured window | Check rare cycles, coverage, and owner |
| `MIGRATED_CONFIRMED` | Owner confirmed migration complete and new API works | Eligible for controlled disable phase |
| `EXEMPTED` | Approved exception with deadline | Document reason, owner, and expiration date |

Never automatically flip `NO_RECENT_TRAFFIC` to `MIGRATED_CONFIRMED`. These two states have distinct meanings.

## 6. Choosing a Measurement Window Matching Usage Cycles

Window length must be based on the longest business cycle the endpoint might serve, not merely dashboard convenience.

Examples:

- APIs called continuously by user-facing apps: a window of several weeks may show trends, but must account for release cycles and seasonal user activity.
- Partner integration APIs running monthly: observe at least one full monthly cycle, plus buffer time for partner job runs and retries.
- Quarterly reporting APIs or year-end tasks: a 30-day window is insufficient; longer historical data and owner confirmation are needed.
- Seasonal event APIs: cross-check the same season from the prior year or upcoming event calendars.
- Account recovery/emergency APIs: rare traffic does not mean unneeded; confirm replacement paths and support procedures exist.

No single day count fits all endpoints. Identify the maximum expected cycle, add buffer for delayed runs, holidays, retries, and incidents, then document the measurement window and data limitations.

### 6.1. Measurement Window Selection Example

Suppose `/v1/reports/monthly` is called on the first business day of each month. If measurement starts mid-month and ends 30 days later, the window could miss a call due to the start-of-month schedule. Measure across at least one complete execution cycle and confirm with the owner that no quarterly/annual schedules or manual jobs exist.

For partner payment endpoints, a month with zero requests might simply be a month with zero transactions. Inspect integration contracts, webhook registrations, and whether partners can emit events at any time. Callback endpoints or legacy forwarding may need to remain active longer.

### 6.2. Do Not Treat Empty Logs as Proof of Zero Traffic

Before concluding zero traffic, verify retention, sampling, log pipelines, route parsers, and data gaps. Check gateway metrics, upstream access logs, traces, and business events. If an instance stopped shipping logs or a region was uncollected, data is insufficient to make a shutdown decision.

## 7. Separating Real Consumers from Noise Traffic

Traffic can originate from sources that do not represent business clients:

- Health checks and readiness/liveness probes.
- Synthetic monitoring or uptime checks.
- WAF scanners, crawlers, and bots.
- Retries from gateways, client SDKs, or service meshes.
- Internal requests warming caches or checking compatibility.
- Test/staging traffic mistakenly sent to production.
- Experimental clients or one-off scripts.

Do not delete all such traffic from the dataset. Classify and display it separately to understand real load. For instance, health checks may need `/health` preserved but are not consumers of business endpoints; retries can inflate request counts above transaction counts; synthetic tests prove a route responds, not that business clients use it.

For each category, define identification sources and classification rules. Do not discard traffic solely because its user-agent resembles a bot; legitimate clients may use automated HTTP libraries. Keep enough raw/aggregated evidence for investigation when needed.

## 8. Reconciling Traffic with Inventory and Owners

After gathering data, build a consumer table per endpoint/version. Example:

| Consumer | Last seen | Usage Level | Owner | Migration | Decision |
|---|---|---:|---|---|---|
| `mobile-app-v4` | Yesterday | High | Mobile team | Migrating to v2 | Keep active |
| `partner-042` | 2 days ago | Low | Partner integration | Unconfirmed | Contact partner |
| `billing-worker` | 30 days ago | 1 time/month | Billing team | v2 ready, not cut over | Wait for next cycle |
| `synthetic-monitor` | 1 minute ago | Very high | SRE | Not a business consumer | Separate, update probe |
| `unknown-client` | 10 days ago | Low | Unknown | Unknown | Triage, do not shut down |

This is an illustrative example; statuses and timestamps must come from real telemetry. Every active consumer needs an owner/contact, purpose, client version, usage data, and migration plan. If no owner can be found, track it as unresolved backlog risk rather than ignoring it as anonymous traffic.

### 8.1. Contacting Consumers and Confirming Migration

For internal clients, contact the service/repository owner and verify deployments use the new endpoint. For partners, use contract/portal contacts to send deprecation dates and migration guides. For mobile apps, track active version percentages and user update timelines; never assume all devices update right after a new release.

Ask owners to confirm concrete evidence:

- Client versions have switched to the new endpoint.
- Production requests to the new endpoint are succeeding.
- Error, retry, webhook, and background flows have been migrated.
- No dependencies or fallback configs still point to the old endpoint.
- Client-side rollback plans exist if the new endpoint encounters issues.

## 9. Issuing Deprecation Notices and Monitoring Migration

Traffic measurement should begin well before the shutdown date to notify consumers and give them transition time. A plan typically includes these phases:

1. **Announce:** publish affected endpoints/versions, rationale, replacement version, guides, and timeline.
2. **Observe:** add telemetry to identify consumers, monitor old/new traffic, and verify coverage.
3. **Migrate:** support clients, track migration ratios, and resolve unknown-owner consumers.
4. **Warn:** emit deprecation and sunset signals in responses/documentation where appropriate.
5. **Rehearse:** simulate denials or shutdowns per consumer group in a safe environment.
6. **Disable:** shut down the route per approved plan with rollback and monitoring ready.
7. **Verify:** verify no unexpected routes, credentials, DNS entries, or deployments remain; update inventory.

### 9.1. Deprecation and Sunset Headers

Standard HTTP response headers can signal lifecycle state:

- `Deprecation` per RFC 9745 indicates the resource/API is deprecated; the header uses Structured Field Date format. `Link` with relation `deprecation` can point to explanatory documentation.
- `Sunset` per RFC 8594 announces when the resource is expected to become unavailable; its value uses HTTP-date format.

`Sunset` example:

```http
HTTP/1.1 200 OK
Sunset: Fri, 30 Apr 2027 00:00:00 GMT
Link: <https://developer.example.com/migrations/orders-v1>; rel="deprecation"
```

The example above illustrates `Sunset` and a documentation link. When emitting `Deprecation`, serialize a valid Structured Field Date per RFC 9745; do not invent arbitrary date strings if the library lacks support for that format. Headers are supplementary signals: notify via developer portals, registered contact emails, changelogs, and integration docs as well.

Do not substitute deprecation headers for consumer confirmation. Clients may not read or log these headers; older SDKs may ignore them.

### 9.2. Tracking Old and New Traffic in Parallel

Dashboards should display:

- Old requests by consumer and endpoint.
- New requests by consumer and corresponding endpoint.
- Consumers with new traffic that still send old traffic.
- Consumers with old traffic only.
- Consumers not seen on either version.
- Error rates and business outcomes on the new API.

A consumer calling the new API has not necessarily completed cutover. One flow may have migrated while webhooks or fallbacks still call the old API. Reconcile by use case/operation, not just overall client ID.

## 10. Testing Before Disabling

Before shutting down in production, run a controlled rehearsal:

- Verify the new route handles all use cases the old endpoint supported.
- Run contract/integration tests with supported client versions.
- Search source code/deployments for hard-coded URLs, DNS aliases, configs, and retry fallbacks.
- Disable the endpoint in staging or equivalent environments to observe client errors.
- If infrastructure supports it, use shadow decision mode to record which requests would be blocked while still processing them during rehearsal.
- Test denying a confirmed consumer group, with an allowlist rollback and close monitoring.

Never perform a “shadow disable” by faking success responses when business logic is not actually executed; doing so tricks clients into believing transactions succeeded. Observation mode must only log intended decisions, while real responses reflect actual processing results.

### 10.1. Response When an Endpoint Is Retired

After disabling, `410 Gone` can be returned to indicate the endpoint/resource is no longer available and the removal is intentional. `404 Not Found` may be appropriate if policy forbids revealing routes or if infrastructure cannot distinguish them. Keep behavior consistent and provide safe migration guidance when appropriate.

Never automatically redirect all old requests to the new endpoint if methods, bodies, authorization, or business semantics changed. Redirects can cause clients to send credentials or payloads to another host/path; for write requests, redirect behavior also depends on status codes and client handling. Returning a clear guiding error so clients migrate proactively is safer.

## 11. Go/No-Go Criteria Before Shutdown

The disable decision must be evidence-based and approved by the owner/service owner.

### Go — Proceed with Shutdown When

- Exact host, method, route, version, and environment scope are fully defined.
- Telemetry covers all access paths and the measurement window spans relevant business cycles.
- No unresolved valid consumers remain; all consumers have confirmed migration or approved exceptions.
- Remaining traffic consists only of classified traffic with handling plans, e.g., probes being moved or non-business scanners.
- The replacement endpoint is verified in production for required use cases.
- Owners, partners, and support teams have been notified as planned.
- Rollback plan, on-call responders, and monitoring dashboards are ready during shutdown.

### No-Go — Do Not Shut Down When

- Successful traffic exists from consumers with unknown owners.
- The measurement window misses relevant monthly/quarterly/annual cycles or peak seasons.
- Any region, gateway, host, or instance lacks reliable telemetry.
- New clients were released without production evidence of migration.
- The new endpoint does not yet fully support webhooks, batches, error handling, or special use cases.
- Unapproved exceptions exist or exceptions lack deadlines.
- There is no way to restore routes/credentials/configs if an incident occurs.

Do not use “zero requests in 7 days” as the sole criterion. A rarely used endpoint may still be valid; conversely, high traffic from scanners does not mean the endpoint must stay alive. Evaluate consumers and business impact.

## 12. Rollback Plan and Post-Shutdown Verification

Rollback must be prepared in advance—never wait until clients break to figure out recovery.

The plan should define:

- Who has authority to re-enable the route and within what timeframe?
- Which gateway/ingress configs, deployments, and DNS records must be restored?
- Have old credentials/client registrations been revoked; can they be safely restored or must new credentials be issued?
- Have database or schema changes made the old API incompatible?
- How will failed requests be identified and affected consumers contacted?
- What are the rollback exit criteria and re-migration plan?

During a post-disable monitoring period, watch rejected requests to the old route, `404`/`410` counts, client errors, support tickets, failed webhooks, and drops in business metrics. Do not log payloads/tokens just to identify affected clients; use client IDs, request IDs, and normalized metadata.

After confirming stability:

1. Disable associated routes and deployments.
2. Revoke unneeded API keys, OAuth client registrations, or credentials.
3. Remove related DNS/ingress/load balancer/certificate resources if unused by other assets.
4. Remove or update old docs and SDKs; keep necessary migration guides/history.
5. Update inventory to `RETIRED` with date, owner, and evidence.
6. Re-verify via discovery across gateways, cloud, DNS, source code, and runtime.

## 13. Traffic Aggregation Query Example

Suppose access logs are normalized into an `api_access_events` table. The query below illustrates aggregating by consumer and route:

```sql
SELECT
    api_version,
    http_method,
    route_template,
    client_id,
    MAX(event_time) AS last_seen,
    COUNT(*) AS request_count,
    COUNT(DISTINCT CAST(event_time AS DATE)) AS active_days,
    SUM(CASE WHEN status_code BETWEEN 200 AND 299
             THEN 1 ELSE 0 END) AS success_count,
    SUM(CASE WHEN status_code BETWEEN 400 AND 599
             THEN 1 ELSE 0 END) AS error_count
FROM api_access_events
WHERE environment = 'production'
  AND host = 'legacy-api.example.com'
  AND route_template = '/v1/orders/{orderId}'
  AND event_time >= :windowStart
  AND event_time < :windowEnd
GROUP BY api_version, http_method, route_template, client_id
ORDER BY last_seen DESC;
```

This query is illustrative; date-casting syntax and log schemas depend on the database. Filter accurately by method/version/host, exclude or group probe/test traffic separately, and map null client IDs into an `UNKNOWN` group. If logs are sampled, `COUNT(*)` is not the true total request count; use unsampled metric counters for volume and logs for consumer investigation.

Never store raw tokens, API keys, or user PII in the event table. `client_id` must be an authenticated identifier or pseudonymized per policy.

## 14. Testing Before and After Disabling

| Scenario | How to Test | Expected Outcome |
|---|---|---|
| Frequent consumer | Call endpoint from registered client | Telemetry captures accurate client, route, and method |
| Periodic consumer | Run monthly/quarterly scheduled job in test | Measurement window/owner confirmation reflects cycle |
| Consumer without ID | Call via unauthenticated path or unmapped credential | Recorded under unknown group for triage |
| Traffic bypassing gateway | Call direct ingress/host in test environment | Another telemetry source detects the request |
| Log pipeline data loss | Stop collector or inject test gap | Dashboard flags incomplete coverage, does not conclude zero traffic |
| Retry/synthetic traffic | Generate identifiable probes and retries | Grouped separately, not counted as business consumers |
| Migrated client | Call new and old APIs per use case | Confirm no critical flows still call the old API |
| Failing new endpoint | Inject controlled failure in staging | Go/no-go blocked if use cases are unmet |
| Disable canary | Block a test consumer group | Failures detected and rollback works |
| Post-retirement request | Call disabled route | Returns `410`/`404` per contract, no business processing |
| Old credentials | Test credentials after revocation | Rejected with no fallback to broad permissions |
| Post-retirement discovery | Re-scan inventory sources | No unexpected routes/deployments/aliases remain |

## 15. Pre-Shutdown Endpoint Checklist

- [ ] Exact host, environment, version, method, and route template are identified.
- [ ] Measured across gateway, ingress/load balancer, service logs, mesh, and direct paths.
- [ ] Checked telemetry coverage, sampling, retention, and data gaps.
- [ ] Consumers identified by client/workload/partner ID; never solely by IP or User-Agent.
- [ ] Measured volume, unique consumers, last seen, active days, and business outcomes.
- [ ] Classified health checks, scanners, retries, tests, and business traffic.
- [ ] Measurement window covers the longest relevant usage cycle with appropriate buffer.
- [ ] Unknown-owner consumers triaged; active consumers have owners and migration plans.
- [ ] New API verified in production for all required use cases, webhooks, and batches.
- [ ] Deprecation/sunset announced and old/new traffic tracked in parallel.
- [ ] Disable/canary rehearsed with clear go/no-go criteria.
- [ ] Rollback plan, on-call owner, dashboard, and route/credential recovery ready.
- [ ] Post-shutdown verification completed for routes, DNS, ingress, deployments, and credentials.
- [ ] Inventory updated to `RETIRED` with evidence and verification timestamp.

## Conclusion

Measuring traffic before shutting down an endpoint is the process of identifying consumers and business impact using telemetry with trustworthy coverage. Measure by host, method, route, version, and client identity; examine last seen, unique consumers, calling schedules, and business outcomes; choose a window matching usage cycles; then reconcile with inventory and owner confirmation. Disable only once migration is proven, remaining consumers are addressed, and rollback is ready. Zero traffic over a short period is not sufficient evidence to retire an API safely.
