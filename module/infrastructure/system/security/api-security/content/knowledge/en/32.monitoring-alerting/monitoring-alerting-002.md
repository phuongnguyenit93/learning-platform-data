# Detecting Abnormal 401, 403, 404, and 429 Activity

## 1. Why Detect Anomalies by HTTP Status?

HTTP status codes 401, 403, 404, and 429 appear routinely during normal API operation. A user mistyping a password, a client sending an expired token, a user opening a deleted resource, or an application exceeding its quota all generate these responses.

However, sudden shifts in the volume, ratio, or distribution of these status codes can be early indicators of an attack or misconfiguration:

- Many 401s in a short window may indicate credential stuffing, password spraying, token replay, or a client using an outdated secret.
- Many 403s concentrated on a single tenant or set of objects may indicate permission probing, BOLA/IDOR probing, or a misconfigured policy.
- Many 404s on nonexistent routes may indicate endpoint scanning; many 404s on valid object paths may indicate enumeration or a stale client.
- Many 429s may indicate abuse, bot traffic, a retry storm, or rate limits set too low for legitimate traffic.

Counting total status codes alone is insufficient. An API serving millions of requests per minute may see thousands of 401s normally; a low-traffic API may be under attack with just a few dozen requests. You need to evaluate baselines, ratios, rate of change, caller identity, route, tenant, IP/network context, authentication outcome, timing, and business impact.

Within **SECURITY_API_SECURITY**, monitoring must connect authentication and authorization decisions to endpoints, objects, and business flows. The goal is to capture meaningful signals, reduce false positives, protect sensitive data in telemetry, and enable evidence-based operational response.

After completing this lesson, learners will be able to:

1. Correctly interpret the security meaning of 401, 403, 404, and 429.
2. Build baselines by route, principal type, tenant, and traffic pattern.
3. Design metrics, logs, and traces that support detection without leaking secrets.
4. Detect credential abuse, permission probing, resource enumeration, and rate-limit abuse.
5. Combine rate, ratio, cardinality, sequence, and context to reduce false alerts.
6. Author alerts with clear severity, owner, runbook, and actions.
7. Investigate, contain, and verify an anomaly after an alert fires.

## 2. Security Meaning of the Four Status Codes

These status codes represent distinct states. Do not lump them into a single “failed requests” bucket because each reflects a different point along the trust boundary.

| Status | HTTP meaning | Signals to watch |
|---|---|---|
| 401 | Request lacks valid credentials or credentials were rejected | Invalid, expired, or missing token/key; login failure; issuer/audience mismatch |
| 403 | Server understands the request but refuses to authorize it | Authenticated principal lacks permission, scope, tenant access, or policy approval |
| 404 | Resource not found or server intentionally conceals resource existence | Route scanning, object enumeration, stale client, hidden-resource behavior |
| 429 | Caller sent too many requests within a policy window | Quota exhaustion, brute force, bots, retry storms, or rate-limit misconfiguration |

### 2.1. 401 Does Not Always Mean a Wrong Password

A 401 response can occur when:

- The Authorization header is missing on an endpoint requiring authentication.
- A Bearer token has an invalid signature or falls outside the trust chain.
- A token is expired or not yet valid.
- The issuer, audience, or token type does not match.
- An API key does not exist, has been revoked, or belongs to the wrong environment.
- An mTLS client certificate is invalid or identity mapping fails.
- A session cookie is missing or expired.
- The client sends credentials in a malformed format.

If a login endpoint returns 401 for invalid credentials, telemetry must distinguish login failures from API token validation failures. Those two cases require different investigations and responses.

### 2.2. 403 Reflects an Authorization Decision

A 403 typically means the caller was authenticated or the request reached policy evaluation but lacks permission to perform the action. Causes include:

- Missing role, scope, or permission.
- Tenant context mismatch.
- Lack of object ownership or permitted relationship.
- Resource state does not allow the operation.
- Policy engine denial.
- Workload identity lacks permission to call the service.
- Endpoint is restricted to admins or internal clients.

Not every 403 is an attack. Users repeatedly clicking features they cannot access may indicate a UX issue or faulty role mapping. However, a single principal probing many objects, tenants, or sensitive actions may be conducting permission probing.

### 2.3. 404 Can Conceal Forbidden Resources

Some APIs intentionally return 404 instead of 403 to avoid disclosing whether a resource exists. For example, user A requesting user B's document may receive a 404.

While this can be sound security practice, it complicates monitoring: a 404 may represent a typo, a deleted resource, enumeration, or access concealment. Log specific internal outcomes such as `RESOURCE_NOT_FOUND` or `RESOURCE_HIDDEN_BY_POLICY`, without exposing those internal reasons to the caller.

### 2.4. 429 Can Indicate Active Protection

A 429 shows that a rate limit or quota was enforced. A spike in 429s may confirm guardrails are shedding load, or it may indicate:

- A caller is abusing the API.
- A newly deployed client has a retry loop.
- A slow dependency is triggering aggressive retries.
- Quotas are configured below legitimate demand.
- Multiple legitimate users share the same IP and hit an IP-based limit.
- A bot or compromised credential is being abused.

Track the count of limited requests, 429 ratio, affected keys/tenants/routes, and system capacity. Neither treat every 429 as a security incident nor ignore them simply because “the rate limiter blocked it.”

## 3. Define the Detection Objective Before Creating an Alert

Every alert should answer a specific security or operational question. For example:

- Is a single source trying many different credentials?
- Is a principal attempting to access many objects outside its authority?
- Is a scanner probing nonexistent routes?
- Is a client retrying too aggressively after receiving 429?
- Did a tenant experience a sudden spike in authorization denials after a policy change?
- Is a widespread 401 spike tied to an issuer/JWKS change or secret rotation?
- Is an endpoint experiencing unusual 404/403 activity following a deployment or route migration?

Avoid alerts named simply “401 spike” without context. A well-designed alert defines:

1. Target scope: service, route, principal type, tenant tier, or client.
2. Trigger condition: count, rate, ratio, deviation, or sequence.
3. Time window and baseline comparison method.
4. Severity and confidence level.
5. Owner and runbook.
6. Safe verification actions.

### 3.1. Distinguish Security Signals from Service Health Signals

A 401 spike can be caused by an attacker, or by an identity provider outage or botched signing key rotation. A 404 spike can be caused by misrouted deployments. A 429 spike can stem from capacity limits or quota configuration.

Alerts should help differentiate:

- Security signal: concentrated on a principal, IP, credential identifier, object/tenant probing, or suspicious sequence.
- Service health signal: affects many users/tenants simultaneously, correlated with a dependency or deployment.
- Product/contract signal: outdated clients calling changed routes/versions or sending tokens in a legacy format.

You can maintain separate alerts for security and reliability while drawing from the same normalized telemetry.

## 4. Building Context-Aware Baselines

A baseline describes normal system behavior under specific traffic and business conditions. Do not apply a single global threshold across all routes.

Factors influencing baselines include:

- Endpoint and HTTP method.
- Time of day, day of week, billing cycle, or batch windows.
- Principal type: human user, service account, API key, anonymous.
- Tenant tier and tenant size.
- Client/app version.
- Authentication mechanism.
- Public vs. internal route.
- Traffic volume and seasonality.
- Valid resource volume and deletion rate.
- Recent changes in gateways, identity providers, or policies.

For example, a login endpoint naturally has higher 401 rates than a profile read endpoint; a search endpoint may normally generate 404s when users look up stale IDs; batch integration APIs often surge at month-end.

### 4.1. Baselines by Route Template

Use route templates like `/v1/orders/{orderId}` rather than raw paths containing object IDs. This enables consistent per-operation comparisons and avoids high-cardinality metric labels.

Do not group all routes together. Login, export, admin, object read, and health endpoints each have distinct status profiles.

### 4.2. Baselines by Principal Type

A service account calling an endpoint 10,000 times a day may be normal; a human user calling the same endpoint at that rate is likely anomalous. Group by verified principal type and client rather than relying on self-asserted caller headers.

### 4.3. Baselines by Tenant

Large and small tenants have different traffic volumes. Track by tenant tier or appropriate cohort. When investigating a specific tenant, query controlled logs/events rather than putting raw tenant IDs into every metric label.

### 4.4. Baselines Must Adapt Safely

Rolling averages, medians, percentiles, EWMA, or seasonal baselines help detect shifts. However, do not allow models to learn an ongoing attack as normal traffic:

- Derive baselines from periods verified to be clean.
- Enforce a minimum traffic threshold.
- Limit how quickly the baseline updates.
- Annotate maintenance, load test, and deployment windows.
- Review drift periodically.
- Maintain absolute thresholds for high-risk events.

## 5. Telemetry: Metrics, Logs, and Traces

These three telemetry types complement each other:

| Type | Use for | Do not use for |
|---|---|---|
| Metrics | Trends, rates, ratios, alerts, and capacity | Storing raw user IDs, tokens, or object IDs as labels |
| Logs/events | Investigating individual decisions and specific principals | Storing raw secrets, sensitive payloads, or unnecessary data |
| Traces | Connecting gateway, auth, policy, service, and dependencies | Acting as the sole source of truth, since sampling may drop requests |

### 5.1. Event Schema for Security Decisions

An event might contain:

```json
{
  "timestamp": "2026-11-18T10:15:30Z",
  "service": "orders-api",
  "environment": "production",
  "route_template": "/v1/orders/{orderId}",
  "method": "GET",
  "http_status": 403,
  "outcome": "AUTHORIZATION_DENIED",
  "principal_type": "user",
  "principal_ref": "pseudonymous-ref",
  "tenant_ref": "pseudonymous-tenant",
  "authn_method": "oauth2_bearer",
  "policy_id": "order-read-v4",
  "reason_code": "OBJECT_SCOPE_MISMATCH",
  "client_id": "web-portal",
  "source_network": "trusted-edge",
  "request_id": "req-7f31",
  "trace_id": "trace-a91d"
}
```

This is an illustrative schema. `principal_ref` and `tenant_ref` should be pseudonymous identifiers or controlled references; never log access tokens, API keys, cookies, raw Authorization headers, or resource contents.

### 5.2. Standardize Outcomes

Do not rely solely on HTTP status codes. A 404 could be `ROUTE_NOT_FOUND`, `RESOURCE_NOT_FOUND`, or `RESOURCE_HIDDEN_BY_POLICY`. A 401 could be `TOKEN_EXPIRED`, `API_KEY_REVOKED`, `MISSING_CREDENTIAL`, or `LOGIN_INVALID`.

Use stable reason codes in internal telemetry, while avoiding overly detailed public responses that could help attackers distinguish credential or resource states.

### 5.3. Record Both Requests and Decisions

You need to know:

- Did the request reach the gateway or the application?
- Did authentication execute?
- Which principal was verified?
- Which authorization policy was evaluated?
- Was the decision allow or deny?
- Did any business side effects occur?
- Was the final response generated by the application, gateway, or WAF?

If the gateway returns 429 before reaching the application, application logs will not see the request. If auth middleware returns 401 before the controller, controller logs are insufficient. Collect telemetry at the actual enforcement points with an end-to-end correlation ID.

## 6. Designing Metrics with Controlled Cardinality

Metrics should use labels with bounded or managed value sets.

Suitable labels include:

- `service`
- `environment`
- `route_template`
- `method`
- `status_class` or `status_code`
- `principal_type`
- `authn_method`
- `outcome`
- `reason_code`
- `client_tier`
- `region`

Exercise caution with:

- Raw user IDs.
- Raw tenant IDs.
- API keys.
- Unbounded token subjects.
- Raw paths containing object IDs.
- IP addresses as labels.
- Full User-Agent strings.
- Arbitrary query parameters.

High-cardinality fields belong in security events/logs with dedicated access control and retention.

### 6.1. Core Counters and Histograms

Example Prometheus metrics:

```text
api_http_responses_total{
  service="orders-api",
  route="/v1/orders/{orderId}",
  method="GET",
  status="403",
  outcome="AUTHORIZATION_DENIED"
}

api_authentication_failures_total{
  service="orders-api",
  authn_method="oauth2_bearer",
  reason="TOKEN_EXPIRED"
}

api_authorization_decisions_total{
  service="orders-api",
  action="order.read",
  decision="DENY"
}

api_rate_limit_rejections_total{
  service="orders-api",
  policy="per-client"
}
```

Use counters for occurrence counts, histograms for latency or payload sizes, and gauges for active uploads, sessions, or connections. Keep naming and labels consistent across services.

### 6.2. Count Statuses at a Single Canonical Point

If both the gateway and the application emit response counters, a single request may be double-counted. Pick a canonical source for HTTP response metrics, or explicitly separate `edge_response` and `application_response`.

When analyzing 429s, determine whether the status came from the WAF, gateway, application rate limiter, or a downstream service. Each layer has a different owner and meaning.

## 7. Detecting Abnormal 401 Activity

Concentrated 401s can indicate credential abuse or an identity integration failure.

Patterns to monitor:

- Many usernames/accounts attempted from one source.
- One account attempted from many sources.
- One client ID or API key ID generating many invalid tokens.
- A service account starting to send expired credentials.
- Increasing issuer/audience mismatches across multiple routes.
- Synchronized 401 spikes after key rotation or IdP/JWKS changes.
- High refresh token failure counts.
- Rising 401s preceding an unusual login success sequence.

### 7.1. Credential Stuffing

Credential stuffing uses username/password pairs leaked elsewhere to attempt logins. Indicators include:

- Many distinct accounts attempted with few passwords or consistent source patterns.
- Some accounts succeeding after numerous failures.
- Traffic distributed across proxies or botnets.
- Repeated User-Agent strings or client fingerprints.
- Elevated failure rates on login/token endpoints.

Do not group solely by IP; attackers often distribute across IPs. Correlate accounts, clients, device/risk signals, and success-after-failure sequences.

### 7.2. Password Spraying

Password spraying tries one or a few common passwords across many accounts to evade per-account lockouts. Track the number of distinct accounts attempted per source/client in a time window alongside the 401 ratio on login endpoints.

Alerts need volume and ratio thresholds; an enterprise SSO rollout or password expiry campaign can generate legitimate failure bursts.

### 7.3. Token and Key Misuse

For API tokens, detect:

- Unusual token expirations caused by clients failing to refresh.
- Increasing invalid token signatures for a specific client.
- Tokens with the same subject appearing from unusual locations, ASNs, or devices.
- Revoked API key IDs continuing to be attempted.
- Audience/scope mismatches across multiple resource servers.
- A principal sending tokens to routes it has not previously accessed.

Never log raw tokens for fingerprinting. Use a token ID or a securely designed one-way fingerprint if needed and permitted by policy.

### 7.4. IdP or Key Rotation Incidents

If multiple services report 401s simultaneously, inspect:

- IdP availability and issuer metadata.
- JWKS refresh and caching.
- Signing key rotation and key overlap windows.
- Clock skew.
- Audience configuration.
- Secret rollout across deployments.
- Certificates and trust bundles.

A security alert should not automatically lock out all users when the root cause is an IdP outage or a bad deployment.

## 8. Detecting Abnormal 403 Activity

Rising 403s can signal permission probing, privilege escalation attempts, or a policy regression.

Notable patterns:

- A principal accessing many objects belonging to other owners or tenants.
- A user attempting multiple admin or write actions.
- A client cycling through resource IDs while repeatedly receiving denials.
- A service account calling operations outside its scope.
- Repeated denials from the same token after a role is revoked.
- Sudden 403 spikes following an RBAC/ABAC policy change.
- Multiple legitimate users denied on the same route or tenant.

### 8.1. BOLA/IDOR Probing

A caller may iterate through object IDs or tenant IDs to find unauthorized resources. Indicators:

- Large number of distinct object IDs in a short window.
- High 403/404 ratio on an object-scoped route.
- One principal probing multiple owner/tenant contexts.
- Request sequences showing sequential IDs or enumeration patterns.
- Multiple denials following a valid request to the caller's own object.

Do not use raw object IDs as metric labels. Emit events containing a controlled principal reference, route template, reason code, and object classification/owner mismatch indicator.

### 8.2. Privilege Probing

A regular user attempting admin endpoints, role management, exports, or policy configuration may be probing privileges. Track sensitive actions and the number of distinct permission families denied per principal.

Distinguish users clicking a mistakenly visible UI control from scripted requests. User-Agent alone does not prove intent; use context and request sequences.

### 8.3. Authorization Regressions

If 403s surge across users right after a deployment, policy mapping, role claims, or tenant context resolution may be broken. Compare by release version, policy ID, and route. Reliability alerts should fire when many users or tenants are impacted; security alerts can prioritize cases where a single principal exhibits object-probing patterns.

### 8.4. Do Not Over-Disclose Details to Callers

A 403 response should carry enough of an error code for the client to handle, without returning policy expressions, internal roles, object owners, or other users' permissions. Investigation details belong in controlled security events.

## 9. Detecting Abnormal 404 Activity

404s fall into two broad categories:

1. Route does not exist.
2. Resource does not exist or is intentionally hidden.

Telemetry must separate these two to detect endpoint scanning versus object enumeration.

### 9.1. Route Scanning

Indicators:

- One source probing many nonexistent route templates.
- Many paths containing common admin, debug, backup, or config names.
- Unusual HTTP methods on existing routes.
- High 404 rates on a new hostname or service.
- High traffic targeting retired legacy endpoints.
- One client scanning multiple services in the same environment.

A WAF may catch some patterns, but only the application/gateway inventory knows which routes are valid. Compare normalized paths against the route registry.

### 9.2. Object Enumeration

A caller testing many IDs against a valid route generates repeated 404s. If the system hides unauthorized objects behind 404s, use internal reason codes to distinguish `RESOURCE_NOT_FOUND` from `RESOURCE_HIDDEN_BY_POLICY`.

Track distinct objects, tenant/owner mismatches, and request sequences. Avoid logging resource contents or sensitive IDs unnecessarily.

### 9.3. Stale Clients and Migrations

Post-release 404 spikes may stem from frontends calling removed routes, outdated mobile apps, or SDK mismatches. Analyze by client version, route version, and release window before concluding scanning is underway.

If an API is deprecated, 404/410 responses may be expected. Use lifecycle status and known client migration windows to suppress false positives, while still monitoring old credentials hitting sunset routes.

## 10. Detecting Abnormal 429 Activity

429s can reflect a properly functioning rate limiter or a client generating abnormal load.

Patterns to review:

- A principal or API key hitting limits continuously.
- A large IP/NAT generating 429s across many users.
- One tenant consuming most of a shared quota.
- A client caught in a retry loop after receiving 429.
- Multiple routes throttled simultaneously by a shared quota.
- 429s increasing after lowering thresholds or changing quotas.
- High request rates with unusually low 429s because the limiter is bypassed.
- Rate limiter failing to isolate tenants/principals and causing noisy-neighbor impact.

### 10.1. Monitor `Retry-After` and Retry Behavior

When the server returns `Retry-After`, clients should honor it and apply backoff with jitter. Immediate retries create a loop:

1. Request exceeds limit.
2. Server returns 429.
3. Client retries immediately.
4. Retries continue exceeding the limit.
5. Traffic rises while no operations succeed.

Track requests following 429s by client/principal and correlation ID. Do not treat retries as unrelated new traffic.

### 10.2. Distinguish Rate Limits from Capacity Limits

429 typically indicates policy rate limiting; 503 typically indicates a service is temporarily unable to handle load. Some systems use 429 for quotas and 503 for overload. Keep the contract consistent.

Check the limiter dimension: per-IP, per-user, per-token, per-tenant, per-route, or global. If a proxy or NAT serves many users, per-IP-only limits can unfairly block legitimate traffic.

### 10.3. Abuse vs. Legitimate Bursts

Batch jobs, imports, report generation, and mobile reconnects can create legitimate bursts. Set quotas according to business plans, endpoint cost, and principal types; use concurrency limits or queuing where appropriate rather than endlessly raising thresholds.

## 11. Combining Rate, Ratio, and Absolute Count

A robust alert usually combines multiple signals.

### 11.1. Absolute Count

Counts 401/403/404/429 responses within a time window. Easy to understand, though dependent on overall traffic volume.

### 11.2. Error Ratio

Proportion of a status over total requests for the same route or operation:

\[
\text{ratio}_{401} =
\frac{\text{401 responses}}{\text{all responses}}
\]

A high ratio over a tiny sample size can be meaningless. Enforce a minimum request volume before alerting on ratios.

### 11.3. Rate of Change

Compare the current rate against the baseline for the same hour/day or a rolling window. A 5x jump can be notable, though if the baseline is near zero, relative multipliers are unstable; add an absolute threshold.

### 11.4. Distinct Identities and Targets

For 401s, inspect the count of distinct accounts/clients attempted. For 403/404s, inspect distinct objects/tenants accessed. For 429s, inspect affected principals and concentration by tenant/client.

Compute distinct counts in a controlled analytics/log query system rather than creating metric labels for every identity or object.

### 11.5. Sequence and Correlation

A sequence is often far more suspicious than individual status codes:

- Many 401s followed by a login success from the same client/source.
- One 200 on a valid object followed by many 403/404s on other objects.
- Many 404 route scans followed by a call to a sensitive endpoint.
- Many 429s followed by a retry storm.
- A revoked credential continuing to probe multiple endpoints.

Correlate using request IDs, principal references, client IDs, and time windows. Never correlate events solely by IP, as NATs, proxies, and shared egress points group multiple users together.

## 12. PromQL Monitoring Examples

The queries below illustrate how to build Prometheus alerts. Metric and label names must match your actual instrumentation.

### 12.1. 401 Ratio by Route

```promql
sum by (service, route) (
  rate(api_http_responses_total{status="401"}[5m])
)
/
clamp_min(
  sum by (service, route) (
    rate(api_http_responses_total[5m])
  ),
  0.001
)
```

This yields the 401 ratio per service and route. Production alerts should include a minimum request volume condition and per-route baselines.

### 12.2. 403 Spikes

```promql
sum by (service, route) (
  increase(api_http_responses_total{status="403"}[10m])
)
```

Counts 403s over 10 minutes. Pair with a baseline or absolute threshold; do not apply one global threshold across every endpoint.

### 12.3. 404 Route Scanning

```promql
sum by (service, route) (
  rate(api_http_responses_total{
    status="404",
    outcome="ROUTE_NOT_FOUND"
  }[5m])
)
```

Usable only if route-not-found is classified separately and labels remain low-cardinality. Never put raw paths into labels.

### 12.4. 429 by Policy

```promql
sum by (service, route, policy) (
  rate(api_rate_limit_rejections_total[5m])
)
```

Track the `policy` dimension to identify which limiter is rejecting traffic. Cross-reference with total request rate, client retries, and capacity.

### 12.5. Guard Against Division with Zero Traffic

If the denominator is 0 or the sample is tiny, ratios become meaningless. Use `clamp_min`, minimum volume gates, and appropriate `for` durations. Do not let a single request trigger a sustained 100% ratio alert.

## 13. Designing Alert Rules and Severity

Alerts should reflect risk, confidence, and blast radius.

Example severity tiers:

| Severity | Example | Action |
|---|---|---|
| Critical | Multiple accounts targeted with credential attempts followed by unusual login success; revoked key actively hitting multiple resources | Immediate incident response, containment per runbook |
| High | One principal probing multiple objects/tenants or sensitive routes | Urgent security triage, consider targeted revocation/blocking |
| Medium | Clear 401/403/404/429 increase without evidence of compromise | Investigate during business hours or per SLA |
| Low/Info | Stale client or expected quota burst with confirmed owner | Monitor, fix client/policy, do not page on-call |

### 13.1. Example Alert Conditions

A rule might trigger when all of the following hold:

- 401 ratio exceeds the per-route baseline.
- Absolute count exceeds a minimum threshold.
- Distinct principals/accounts exceed a threshold.
- Condition persists for a `for` duration.
- Does not coincide with known maintenance or an active IdP incident.

A BOLA probing alert might require:

- Same principal reference.
- An object-sensitive route.
- Multiple owner/tenant mismatches.
- Multiple distinct objects within a window.
- High 403/404 ratio.
- Caller is not a registered batch service account.

Exact numbers must be calibrated to traffic and risk appetite; numbers in these examples are not production defaults.

### 13.2. Alert Deduplication and Grouping

If 10,000 requests from one attack generate 10,000 alerts, on-call responders will be overwhelmed. Group by service, route, principal reference, or campaign as appropriate; preserve event counts and sample evidence for investigation.

Do not merge unrelated tenants into one alert if they require separate containment. Likewise, do not group solely by IP when many legitimate users share a NAT.

### 13.3. Every Alert Needs an Owner and Runbook

Each rule should include:

- Service or security owner.
- Severity.
- Description stating the question to answer.
- Dashboard link.
- Runbook.
- Query and evidence.
- Resolution criteria.
- Escalation path.
- Review and tuning schedule.

## 14. Reducing False Positives

False positives occur when legitimate traffic is flagged as an attack. Overly sensitive alerts get ignored or muted.

Common sources of false positives:

- Login rollouts, password expirations, or SSO outages.
- Post-deploy token refresh bugs.
- Older mobile clients calling changed endpoints.
- Users opening bookmarks to deleted resources.
- Search workflows intentionally querying nonexistent IDs.
- New tenants importing large datasets.
- Scheduled batch jobs.
- Shared NATs making multiple users look like one source.
- Changes to rate limit thresholds.
- WAF/gateway starting to log previously uninstrumented statuses.

Mitigation techniques:

1. Maintain separate baselines by route and principal type.
2. Combine absolute counts with ratios.
3. Require a minimum sample size.
4. Use `for` durations to filter brief spikes.
5. Correlate with deployments, IdP, gateway, and policy changes.
6. Use expiring allowlists for verified automation.
7. Separate alerts for service health versus security behavior.
8. Review false positives periodically.

Never broadly allowlist IPs or User-Agents just to keep dashboards clean. Exceptions must specify an owner, scope, reason, and expiration date.

## 15. Security Operations Dashboards

Dashboards should help responders answer: “What changed, where, who is affected, and what is the impact?”

Recommended panels:

- Total requests and 2xx/4xx/5xx ratios.
- 401 rate/ratio by service and route.
- 401 breakdown by authentication method and reason.
- 403 breakdown by action, policy, and reason code.
- 404 breakdown distinguishing route-not-found from resource-not-found/hidden.
- 429 breakdown by limiter policy, route, and client tier.
- Top principal references with elevated denials/failures in an access-controlled log view.
- Distinct accounts, objects, and tenants within the time window.
- Login successes following multiple failures.
- Retries following 429s.
- Deployment, IdP, JWKS, gateway, and policy change timelines.
- Latency and dependency health to rule out outages.

### 15.1. Do Not Display Secrets in Dashboards

Dashboards must avoid raw tokens, API keys, cookies, full email addresses, or payloads. Use pseudonymous identifiers and access-controlled drill-downs. Do not display sensitive object IDs on public panels.

### 15.2. Dashboards Do Not Replace Alerts

Dashboards support human exploration; alerts notify the right responder at the right time. A panel showing red numbers without an owner or defined action is not a complete detection workflow.

## 16. Correlating Gateway, WAF, Identity Provider, and Application

A request may be rejected at several layers. You need to know where the final response originated.

For example:

- WAF returns 403 due to a blocking rule.
- API gateway returns 429 due to quota.
- Authentication middleware returns 401.
- Authorization service returns 403.
- Application returns 404 for a nonexistent object.
- Reverse proxy returns 404 because a route is unconfigured.

If everything is logged simply as `http_status=403`, detection cannot tell a WAF block from a business authorization denial.

Standardize additional fields:

- `response_origin`: `waf`, `gateway`, `auth_middleware`, `application`, `upstream`.
- `decision_stage`: `routing`, `authentication`, `authorization`, `business`, `rate_limit`.
- `outcome` and `reason_code`.
- `policy_id` / `rule_id`.
- `deployment_version`.

Never trust client-supplied headers to determine source or principal. Forwarded headers should only be trusted from proxies within a trusted proxy chain.

## 17. Investigating 401/403/404/429 Alerts

A triage workflow should move systematically from scope to evidence:

1. Confirm the alert is not a duplicate or metric instrumentation bug.
2. Identify the service, route template, method, and response origin.
3. Check start time, duration, volume, and baseline.
4. Inspect recent deployments, config changes, IdP, gateway, WAF, and policy changes.
5. Identify affected principals, clients, and tenants using controlled references.
6. Analyze source networks, client versions, and request sequences.
7. Inspect reason codes and decision stages.
8. Check whether any requests succeeded or triggered business side effects after failures.
9. Assess the scope of data or objects that may have been probed or accessed.
10. Choose the narrowest appropriate containment and preserve evidence.

### 17.1. Questions for 401

- Is this a login failure or an API token validation failure?
- Which credential ID was used?
- Are multiple accounts/clients being attempted?
- Were there successes after a sequence of failures?
- Is there an IdP, JWKS, or clock skew error?
- Was a secret or key recently rotated or revoked?

### 17.2. Questions for 403

- Was the principal authenticated?
- Which policy denied the request and why?
- Is there an object or tenant mismatch?
- Were multiple objects or sensitive actions attempted?
- Was there a deployment or policy regression?
- Did the request cause any side effects despite being denied? If so, treat this as a critical finding requiring urgent investigation.

### 17.3. Questions for 404

- Is the route missing, or is the object missing/hidden?
- Was the path normalized and matched against the route registry?
- Are many distinct routes being scanned?
- Is there ID enumeration on a single object route?
- Which client version is making the calls?
- Was an old endpoint recently sunset or migrated?

### 17.4. Questions for 429

- Which limiter returned 429?
- Is the dimension per-IP, per-principal, per-client, per-tenant, per-route, or global?
- Is there a retry loop ignoring `Retry-After`?
- Is one tenant exhausting quota shared with others?
- Is there a capacity bottleneck or slow dependency?
- Is the rate limit protecting the system or mistakenly blocking valid traffic?

## 18. Response and Containment

Actions must match confidence and blast radius. Never auto-lock accounts or block IPs solely on a raw status spike.

Measures to consider:

- Revoke specific API keys/tokens confirmed to be compromised.
- Revoke refresh token families or active sessions.
- Temporarily reduce scopes or disable a client integration.
- Trigger step-up authentication or require re-authentication.
- Apply targeted rate limit protections per principal or route.
- Block source networks only with evidence and after evaluating NAT/shared-client impact.
- Disable an endpoint or feature flag if active exploitation is occurring.
- Temporarily pause object exports or sensitive operations.
- Roll back policies or deployments causing authorization regressions.
- Fix client retry/backoff behavior causing a 429 storm.

Every action requires an owner, timestamp, rationale, audit event, and rollback criteria. Retain necessary evidence per retention and incident policies.

### 18.1. Do Not Let Alerts Cause Self-Inflicted Denial of Service

Faulty auto-blocking can lock out legitimate users or block an entire organization's NAT gateway. If automating containment, start with reversible, narrow-scope actions: throttling rates, revoking a specific credential, or issuing additional challenges. High-impact actions require high confidence and approval per the incident runbook.

### 18.2. Post-Containment Verification

After taking action:

- Did failure/denial rates return to baseline?
- Are revoked credentials still accepted anywhere?
- Were there suspicious successful requests prior to containment?
- Were there any unintended side effects or data exposures?
- Have legitimate clients recovered?
- Is the rate limiter causing collateral damage?
- Are rotations, patches, policy fixes, or notifications required?

## 19. Telemetry Privacy, Retention, and Integrity

Security monitoring requires sufficient investigative data while creating a sensitive data store that must be protected.

Principles:

- Never log raw passwords, access tokens, refresh tokens, API keys, cookies, or private keys.
- Never log entire request bodies solely to analyze status codes.
- Pseudonymize principal, tenant, and object references whenever possible.
- Restrict access to logs and dashboards.
- Encrypt telemetry in transit and at rest.
- Set retention periods aligned with operational, regulatory, and incident needs.
- Audit reads and exports of telemetry.
- Prevent log injection by escaping or stripping control characters.
- Synchronize clocks and preserve accurate timestamps.
- Protect the log pipeline against data loss, tampering, or silent event drops.

### 19.1. Do Not Use IP as the Sole Identity

IP addresses change and are shared across NATs, proxies, VPNs, and mobile carriers. Combine IP/network context with authenticated principals, client IDs, device/session references, and behavioral patterns. Never attribute activity to a single user solely from an IP.

### 19.2. Purposeful Sampling

Trace or debug log sampling can lose evidence of low-volume attacks. Retain 100% of security decision events using a compact schema while selectively sampling full traces or payloads. Never log sensitive payloads to compensate for sampling.

### 19.3. Ensure Log Failures Do Not Break Decisions

If security events are mandatory for auditing, design durable queues, outboxes, or appropriate fallbacks. Never let a logging outage cause request authorization to fail open. Allow/deny decisions must remain independent of dashboard availability, though high-sensitivity operations may enforce audit durability by policy.

## 20. Java Event Structure Example

An internal record can standardize decision events:

```java
public record ApiSecurityEvent(
        Instant timestamp,
        String service,
        String routeTemplate,
        String method,
        int httpStatus,
        String responseOrigin,
        String decisionStage,
        String outcome,
        String reasonCode,
        String principalRef,
        String tenantRef,
        String clientId,
        String policyId,
        String requestId,
        String traceId
) {}
```

Construct the event after obtaining verified principal and decision details. Do not pull `principalRef` from caller-supplied headers. `routeTemplate` must be the matched route, not a raw path containing IDs.

Metrics can be derived from the same event schema by extracting only low-cardinality dimensions. Full events are routed to security logs/analytics with dedicated retention and access policies.

## 21. Common Design Mistakes

1. **Alerting on global counts.** Ignores route, traffic volume, and principal type.
2. **Alerting solely on ratios.** One failed request out of one creates a meaningless 100% rate.
3. **No minimum volume gate.** Tiny samples produce false positives.
4. **Failing to separate login 401s from token 401s.** Makes distinguishing credential stuffing from IdP issues difficult.
5. **Lumping all 403s together.** Mixes WAF blocks, policy denials, and role misconfigurations.
6. **Lumping all 404s together.** Prevents distinguishing route scans from missing resources.
7. **Treating every 429 as an attack.** Quota bursts and retry bugs also produce 429s.
8. **Grouping solely by IP.** NATs and proxies merge unrelated legitimate callers.
9. **Using user/object IDs as metric labels.** Explodes cardinality and leaks data.
10. **Not correlating with deploy/IdP changes.** Configuration incidents get mistaken for attacks.
11. **Omitting response origin.** Leaves responders unsure whether the WAF, gateway, or application returned the status.
12. **Omitting internal reason codes.** Forces investigators to guess from public responses.
13. **Relying only on sampled traces.** Critical security events may be dropped.
14. **Alerts without owners/runbooks.** On-call engineers lack clear next steps.
15. **Overly broad auto-blocking.** Can cause denial of service for legitimate users.
16. **Ignoring successes after failures.** Misses indicators of credential compromise.
17. **Ignoring business side effects.** Data access may still occur despite a deny status.
18. **Not reviewing false positives.** Alert fatigue undermines detection effectiveness.
19. **Leaving telemetry unprotected.** Logs become a repository of tokens, PII, and object references.
20. **Ignoring rate limiter dimensions.** Shared IPs or shared quotas cause collateral damage.

## 22. Monitoring and Alerting Design Checklist

Before deploying detections to production, verify:

- [ ] 401, 403, 404, and 429 are clearly defined in the API contract.
- [ ] Login failures are separated from API credential failures.
- [ ] Route-not-found, resource-not-found, and hidden-by-policy are separated in telemetry.
- [ ] Rate-limit policy, quota, and capacity response origins are clearly distinguished.
- [ ] Baselines are segmented by route, principal type, and traffic context.
- [ ] Detections combine absolute counts, rates, ratios, and minimum volume gates.
- [ ] Detections cover distinct identities, objects, tenants, and suspicious sequences.
- [ ] Alerts correlate with deployment, IdP, JWKS, gateway, WAF, and policy changes.
- [ ] Metric label cardinality is strictly bounded.
- [ ] Security events include verified principal/client references and reason codes.
- [ ] Passwords, tokens, keys, cookies, and sensitive payloads are never logged.
- [ ] Gateway and application do not double-count responses.
- [ ] Alerts define severity, owner, runbook, dashboard link, and resolution criteria.
- [ ] Deduplication/grouping is configured to prevent alert storms.
- [ ] False-positive exceptions have owners, scopes, and expiration dates.
- [ ] Triage verifies successes after failures and business side effects.
- [ ] Containment procedures use narrow scope, auditing, and rollback plans.
- [ ] Log/event pipelines enforce retention, access control, integrity, and drop monitoring.
- [ ] Tests cover credential stuffing, password spraying, BOLA probing, route scanning, and retry storms.
- [ ] Dashboards and alerts are reviewed after deployments, traffic shifts, and incidents.

## 23. Conclusion

401, 403, 404, and 429 are valuable signals when interpreted at the right stage of request processing. 401 typically reflects authentication failure; 403 reflects authorization denial; 404 requires separating route versus resource behavior; 429 shows rate limiting or quota enforcement. Each status occurs during normal operation and does not prove an attack on its own.

Effective detection requires baselines segmented by route, principal type, tenant, and time; combining absolute counts, rates, ratios, distinct identities/targets, and request sequences. Keep metric labels low-cardinality while storing controlled references, decision stages, and reason codes in logs and security events without recording secrets or sensitive payloads.

Alerts must specify owners, severities, runbooks, and ways to distinguish security threats from IdP, deployment, gateway, or client failures. During triage, inspect successes after failures, object/tenant scope, and business side effects before taking containment actions. This approach catches credential abuse, permission probing, resource enumeration, and rate-limit abuse early while minimizing alert fatigue and collateral impact on legitimate users.
