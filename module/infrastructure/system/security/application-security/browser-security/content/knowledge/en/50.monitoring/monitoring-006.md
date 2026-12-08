# Unusual origin

In web applications, an origin specifies the scheme, host, and port from which a document or application is served. Origins form the foundation for browsers to enforce the Same-Origin Policy (SOP), CORS, and various isolation mechanisms. During system monitoring, origins appearing in requests, security reports, or communication flows provide signals about normal operations, misconfigurations, or suspicious behavior.

An unusual origin is an origin differing from what the application expects or deviating from normal patterns for a route, tenant, or user group. An unfamiliar origin may appear when users access the app from a new integration page, a payment redirect, a newly deployed portal, or a newly added legitimate subdomain. It can also indicate overly permissive CORS configurations, spoofed requests, phishing pages, subdomain takeover, or an attempt to read cross-origin data.

Monitoring unusual origins requires context. Seeing an `Origin` different from the API host alone does not prove an attack. You must evaluate the endpoint, method, authentication state, cookies/credentials, CORS and CSRF decisions, Fetch Metadata, historical valid origins, and request impact. In particular, the `Origin` header is client-supplied data; it is a signal for analysis, not proof of identity authentication.

This lesson sits within web application security operations: analyzing boundaries across the browser, origin, cookies, and application to understand SOP, CORS, and isolation mechanisms. The focus is on collecting telemetry, establishing baselines, detecting anomalies, handling alerts, and storing evidence safely.

## Objectives

After this lesson, you will be able to:

- Identify telemetry sources containing origin information and the limitations of each source.
- Normalize origins by scheme, host, and port prior to analysis.
- Establish baselines by application, route, tenant, and request type.
- Detect new origins, disallowed origins, `null` origins, unusual schemes/ports, and signs of CORS reflection.
- Correlate origins with cookies, Fetch Metadata, CSRF, authentication, and access behavior.
- Design dashboards, alerts, and triage workflows with controlled false positives.
- Protect logs and reports to prevent monitoring systems from becoming data leak sources.

## Origin and signals to monitor

A standard web origin consists of three components: scheme, host, and port. For example, `https://portal.example.test` is an origin; path, query, and fragment are not part of the origin. `https://portal.example.test:8443` and `http://portal.example.test` are distinct origins from the default HTTPS address.

In HTTP requests, the `Origin` header is typically sent by browsers in cross-origin situations and certain state-changing requests. This header can contain a specific origin or the value `null` in certain opaque origin contexts. The header may be absent on some requests. Non-browser clients can also set this header arbitrarily, so never use it as the sole basis for granting access.

Additional signals:

| Signal | Meaning | Monitoring limitations |
|---|---|---|
| `Origin` | Origin declared by the client for the request | May be missing, `null`, or spoofed by non-browser clients |
| `Referer` | URL of the referring page per Referrer Policy | May be stripped or reduced to origin; can contain sensitive data if full URLs are stored |
| `Sec-Fetch-Site` | Relationship `same-origin`, `same-site`, `cross-site`, or `none` | Not sent by all clients; arbitrary clients can spoof headers |
| `Sec-Fetch-Mode` | Fetch context such as `cors`, `no-cors`, `navigate` | Must be interpreted alongside destination and route |
| `Sec-Fetch-Dest` | Destination type such as `document`, `iframe`, `script`, `image` | Request classification signal only |
| CORS decision | Whether server permits origin to read response | Must record actual decision at middleware/server |
| CSRF decision | Whether token or request origin check passed | Should not store only a generic HTTP status |
| CSP report | Policy violation, `blocked-uri`, directive, and related document | Reports contain client-sent data, may repeat heavily, or be spoofed |
| Authentication context | Session, tenant, client type, and principal privileges | Never log cookies, tokens, or raw authentication credentials |

`Host` and `:authority` identify the request target at the HTTP layer; they are not the source origin. `X-Forwarded-Host` or `Forwarded` may be added by proxies, but are trustworthy only when traffic traverses trusted configured proxies and the application accepts those headers solely from those proxies. Never build an allowed origin list from arbitrary client-supplied values.

## Telemetry sources

Effective monitoring stitches events across multiple layers. Each source observes only part of the request flow.

### Reverse proxy, gateway, and WAF

Edge proxies can record timestamps, target addresses, methods, routes, statuses, selected source headers, and WAF decisions. This is an ideal vantage point to see requests before application processing, though logging must be configured intentionally to avoid storing all headers or sensitive query strings.

Logging origins at the edge helps spot new traffic, while CORS/CSRF decisions typically reside in the application. If a proxy logs only response status, distinguishing rejections by WAF, CORS middleware, CSRF middleware, or business logic becomes difficult.

### Application middleware

Application middleware knows the route, tenant, authentication state, CORS decision, and CSRF decision. It is usually the richest context source for determining whether a request was permitted.

Emit events at the decision point: classified origin, applied policy, allow/deny reason, and correlation ID. Avoid logging tokens or entire session objects. Across multiple API gateways or services, standardize field names and normalization rules so queries span systems seamlessly.

### Browser security reports

The CSP Reporting API or violation report endpoints can reveal that a document attempted to load scripts, styles, images, frames, or connect to a source violating policy. Reports help surface unexpected origins appearing in bundles or unauthorized scripts.

CSP reports do not equate to successful exploitation. A report may result from legitimate features, browser extensions, test content, browser compatibility, or incomplete policies. Report-receiving endpoints must enforce size limits, rate limits, schema validation, and treat all fields as untrusted data. Never render raw report contents directly into dashboards as unescaped HTML.

### Client-side telemetry

Applications can log CORS errors, rejected `postMessage` calls, iframe load failures, or `crossOriginIsolated` status. Client telemetry helps uncover user-facing issues, but does not replace server logs. Scripts running in a compromised origin can alter or suppress telemetry; client data can also be spoofed.

Transmit only the minimal required fields. Do not collect full URLs, DOM snapshots, cookies, localStorage, or form contents merely to investigate unusual origins.

## Normalizing and classifying origins

Before comparing, normalize origins into a tuple of scheme, hostname, and effective port. Hostnames should follow URL/IDN rules, and default ports must be canonicalized. Never use substring checks like `includes("example.test")` or `endsWith("example.test")` to decide whether an origin is trusted.

A classification pipeline can use the following buckets:

| Category | Example | Handling |
|---|---|---|
| Known allowed | Origin approved for the app/route | Monitor frequency and configuration changes |
| Known partner | Registered portal, payment provider, or identity provider | Match against integration catalog and approval expiration |
| New observed | Origin not yet in baseline | Record, correlate with releases/integrations, and track scope |
| Explicitly denied | Origin on deny list or disallowed by policy | Log denial reason and escalate alert level by impact |
| Opaque/null | `Origin: null` header or origin serialized as `null` | Keep in separate group; identify sandbox/data/file context and never auto-trust |
| Missing | Request lacks origin header | Evaluate by method, client type, and endpoint policy |
| Malformed | Unparseable value or invalid format | Log safely, prevent parser crashes, and never allowlist |
| Unsupported scheme | Parseable origin using a non-web scheme unsupported by endpoint | Log separately and verify against endpoint contract; never auto-allowlist |

Illustrative server-side JavaScript normalization example:

```js
function normalizeOrigin(value) {
  if (typeof value !== "string") return { kind: "missing" };
  if (value === "null") return { kind: "opaque" };

  try {
    const url = new URL(value);
    if (url.origin === "null") return { kind: "opaque" };
    if (url.protocol !== "http:" && url.protocol !== "https:") {
      return { kind: "unsupported_scheme", scheme: url.protocol };
    }

    // Standard Origin header represents only origin, with no path/query/fragment.
    if (url.origin !== value) return { kind: "malformed" };

    return {
      kind: "origin",
      scheme: url.protocol.slice(0, -1),
      host: url.hostname.toLowerCase(),
      port: url.port || (url.protocol === "https:" ? "443" : "80"),
      canonical: url.origin
    };
  } catch {
    return { kind: "malformed" };
  }
}
```

This illustrates handling standard `Origin` headers in server-side JavaScript. If your framework already parses headers, use its standard parser and verify how it handles multiple values, IPv6, IDN, and default ports. Never accept URL strings containing paths as valid origins. Values that are `null`, missing, or malformed must remain distinct telemetry states.

Allowed origin lists should be governed per environment, tenant, and feature. When onboarding a partner, record the approver, purpose, permitted routes, credential types, start date, and expiration date. Never automatically promote a new origin into an allowlist simply because it appears frequently in logs.

## Building behavioral baselines

Baselines describe normal origin sources and usage patterns. Baselines should be segmented by application, environment, route, tenant, method, and client type; a single global list is usually too coarse.

For example, an application might have:

- Admin pages accessible only from the primary origin and internal portal.
- Public APIs readable by specific partner websites via credential-less CORS.
- Account APIs requiring session cookies, CSRF tokens, and accepting requests strictly along registered application flows.
- Login callbacks arriving from configured identity providers.
- Server-to-server webhooks that do not rely on browser origins for authentication.

For each route, document expected origins, methods, authentication types, credential requirements, CORS policies, CSRF policies, and expected Fetch Metadata. Distinguish browser endpoints from server-to-server endpoints. Do not require `Origin` on every API request since some valid clients omit it.

### Baseline metrics

- Unique origins per route and per tenant over a time interval.
- Ratio of requests from known, new, denied, `null`, missing, and malformed origins.
- CORS allow/deny rates and `OPTIONS` preflight counts.
- CSRF validation failure rates by route and session type.
- Distribution of `Sec-Fetch-Site`, `Sec-Fetch-Mode`, and `Sec-Fetch-Dest`.
- CSP report counts by directive and normalized `blocked-uri`.
- Count of credentialed requests from origins outside approved lists.
- Frequency of new origins over time, by tenant, and by user-agent family.

Baselines must be updated under change control when products add portals, CDNs, identity providers, or payment providers. Every change requires an owner and test evidence. If baselines are auto-learned without review, attackers can poison the baseline through sustained anomalous traffic.

## Unusual origin indicators to monitor

### New origin on sensitive endpoints

A previously unseen origin sending requests to account, admin, personal data, or state-changing APIs warrants review. Severity increases if the request carries session cookies, credentials, sensitive data, or is accepted by CORS policy.

A new origin on read-only public endpoints might be a valid integration or a bot. Inspect response contents and CORS policies before escalating alerts.

### Out-of-allowlist origins or CORS reflection

Indicators to investigate:

- Server echoes arbitrary `Origin` values into `Access-Control-Allow-Origin` without allowlist validation.
- Responses include `Access-Control-Allow-Credentials: true` for unapproved origins.
- A new origin is permitted to read responses from session-authenticated endpoints.
- Allowlists use wildcards or substring matching that accept lookalike hosts.
- CORS configuration changes abruptly after a deployment or gateway update.

A CORS-rejected request may still have reached the server and executed if the endpoint has side effects or the request required no preflight. Therefore, inspect application logs and business state rather than inferring solely from browser Console CORS errors.

### `null` origin or missing origin in unusual contexts

`Origin: null` can arise from opaque origins, sandboxed documents, `data:` URLs, or special contexts. It is not automatically malicious, but requires separate classification. If a sensitive endpoint receives a cookie-bearing request with `Origin: null` and mutates state, inspect tokens, Fetch Metadata, and server policies.

A missing `Origin` header is also not automatically suspicious. Certain navigations, GETs, or valid API clients omit it. Focus on endpoints and request types where policy requires origin validation.

### Unusual scheme, host, or port

Patterns to monitor include:

- Requests from `http` to an application requiring HTTPS.
- Origins using ports outside the deployment inventory.
- Hostnames resembling the primary domain, confusing Unicode/punycode characters, or newly appearing subdomains.
- Origins pointing to staging/dev environments while carrying production sessions.
- Origins shifting rapidly within a single session or tenant.

Do not rely on a fixed list of common ports to declare maliciousness. Enterprise apps may use custom ports. Compare against approved deployment configurations and consider proxies, reverse proxies, and actual public URLs.

### Conflicts between origin and Fetch Metadata

A request declaring an unfamiliar origin alongside `Sec-Fetch-Site: same-origin` may indicate a parser, proxy, or telemetry bug recording wrong context; it may also be a non-browser client spoofing headers. Similarly, requests from same-site subdomains can carry `Sec-Fetch-Site: same-site` despite differing origins.

Inspect scheme/host/port, target URL, route, redirects, and concurrent headers. Do not expect `Origin`, `Referer`, and Fetch Metadata to always be present or match identically; each header follows its own emission rules.

### Spikes and scanning behavior

A new origin sending bursts of requests across many routes, tenants, or resource IDs in a short time can indicate scanning or automation. Spikes in CORS denials, CSRF failures, preflights, or CSP violations can also reflect a misconfigured release.

Combine volume with verified session identities, rates, route distributions, statuses, user-agent families, and business outcomes. Avoid alerting solely because one IP exhibits multiple origins; NATs, corporate proxies, and privacy relays frequently share network addresses across many users.

## Designing origin event logs

A useful event provides enough context for investigation without storing secrets. Example schema:

```json
{
  "timestamp": "2026-11-22T09:00:00Z",
  "event": "origin_policy_decision",
  "request_id": "req-test-001",
  "service": "account-api",
  "environment": "production",
  "route": "/api/account/email",
  "method": "PATCH",
  "status": 403,
  "origin_kind": "origin",
  "origin": "https://portal.example.test",
  "origin_class": "new_observed",
  "fetch_site": "cross-site",
  "cors_decision": "deny",
  "csrf_decision": "missing_token",
  "auth_state": "authenticated",
  "tenant_ref": "tenant-pseudonymous-17"
}
```

Values in the example are mock data. `request_id` should be generated or validated per internal rules; `tenant_ref` should be a pseudonymous identifier where possible. Never log `Cookie`, `Authorization`, CSRF tokens, request bodies, emails, usernames, or full query strings in this event.

Record separately:

- `origin_kind`: `origin`, `opaque`, `missing`, `malformed`, or `unsupported_scheme`.
- `origin_class`: `known_allowed`, `known_partner`, `new_observed`, `explicitly_denied`.
- `cors_decision` and `csrf_decision`: actual decisions with controlled reason codes.
- `fetch_site`, `fetch_mode`, `fetch_dest`: header values if present.
- `route`: route template rather than URLs containing IDs or user data.
- `auth_state`: high-level authentication state, never credentials.
- `request_id`/trace ID: used to correlate events between proxy and application.

Limit lengths of origin, route, and headers; sanitize control characters to prevent log injection. If storing Referer is necessary, usually its origin suffices; avoid storing paths/queries unless an approved investigative need exists. Apply access controls, encryption, retention, and auditing to logging systems.

## Detection and alerting

Alerts should combine multiple conditions, route sensitivity, and actual outcomes. Avoid firing severe alerts for every new origin, which generates excessive false positives.

### Example detection rules

| Rule | Suggested condition | Initial priority |
|---|---|---|
| New origin on sensitive route | Unknown origin accessing account/admin routes or sensitive data | High |
| Unapproved credentialed CORS | Unapproved origin receives credentialed CORS response exposing data | Critical |
| Origin null on state change | `Origin: null` on state-changing request with session cookie, missing token, or anomalous policy | High |
| CORS reflection | `Access-Control-Allow-Origin` arbitrarily matches request origin instead of allowlist | Critical if sensitive data/credentials exposed |
| Scheme/port drift | New origin using HTTP or unconfigured port | Medium to high depending on endpoint |
| Fetch Metadata mismatch | Combination of origin and `Sec-Fetch-Site` conflicts with known route/client | Medium; requires verification |
| Origin burst | Rapid increase of a new origin across multiple routes or tenants | Medium to high |
| CSP source spike | Many new reports from hosts absent from policy or release | Medium; escalate if coinciding with unusual script execution |

Initial priorities are starting points. If a CORS misconfiguration is detected on a response containing no sensitive data and no credentials, impact may be lower. Conversely, if an unfamiliar origin can read responses containing session-scoped data, treat it as a security incident.

### Illustrative detection query

Query assumes the log system has an `origin_events` table matching the example schema:

```sql
SELECT
  service,
  route,
  origin,
  COUNT(*) AS request_count,
  COUNT(DISTINCT request_id) AS distinct_requests
FROM origin_events
WHERE timestamp >= CURRENT_TIMESTAMP - INTERVAL '1 hour'
  AND origin_class IN ('new_observed', 'explicitly_denied')
  AND route IN ('/api/account/email', '/api/admin/settings')
GROUP BY service, route, origin
HAVING COUNT(*) >= 5
ORDER BY request_count DESC;
```

This is generic SQL; time syntax and table names must be adapted to your SIEM/data warehouse. The threshold `5` is illustrative only. In production, calibrate to baseline traffic, tenant, route, timeframe, and sensitivity. For even a single request showing CORS credential reflection, do not wait for a volume threshold before investigating.

### Reducing false positives

- Register valid origins for SSO, payments, portals, CDNs, and preview environments per route.
- Attach expiration dates and owners to allowlist exceptions.
- Distinguish browser requests from service-to-service calls and webhooks.
- Separate `same-site` from `same-origin`; a subdomain with a different origin can still be same-site.
- Do not treat `Origin: null` or missing headers as malicious without context.
- Group alerts by request ID, pseudonymous session, route, and time window to prevent duplicates.
- Track releases/deployments to recognize newly introduced misconfigurations.
- Periodically review known origins; revoke permissions when integrations retire.

## Monitoring dashboard

A useful dashboard may contain these sections:

1. **Origin inventory:** counts of known, new, denied, opaque, and malformed origins by service.
2. **Policy decisions:** CORS allow/deny and CSRF pass/fail by route.
3. **Sensitive routes:** requests from new origins to account, admin, and state-changing APIs.
4. **Fetch Metadata:** breakdown of `same-origin`, `same-site`, `cross-site`, `none`, and missing values.
5. **CSP reports:** directives, normalized blocked hosts, and post-release changes.
6. **Trends:** frequency of new origins, port/scheme drift, and tenant spikes.
7. **Integration health:** errors for approved partners and allowlist expiration dates.

Dashboards should allow drilling down from aggregates to events by request ID, restricted to authorized users. Never display cookies, tokens, bodies, or full Referers. If origins contain internal or tenant-specific hostnames, restrict viewer access according to data classification.

## Unusual origin alert triage workflow

Upon receiving an alert, proceed sequentially to establish signals, scope, and impact:

1. **Verify the event:** inspect timestamp, service, route, method, request ID, and normalized fields.
2. **Identify the origin:** compare scheme, host, and port against the integration catalog; check IDN, default port, `null`, missing, or malformed states.
3. **Inspect request context:** determine browser vs. non-browser client, `Sec-Fetch-Site`, Referer origin, redirect chain, and content type.
4. **Check authentication:** does the request have a valid session, credentials, and which principal/tenant is affected; never view or share raw tokens.
5. **Correlate policy:** inspect CORS decision, `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, CSRF decision, cookie `SameSite`, and Fetch Metadata policy.
6. **Verify impact:** did the request reach the application, was the response exposed, and did business state change?
7. **Correlate related activity:** check requests sharing the pseudonymous session, related routes, CSP reports, WAF events, and recent config changes.
8. **Classify:** legitimate integration, misconfiguration, automated activity, suspicious behavior, or confirmed incident.
9. **Act:** fix allowlist/CORS, block requests per policy, revoke integration, or initiate incident response depending on impact.
10. **Document outcome:** record minimal evidence, responder, decision, scope, and follow-up steps.

Do not block all cross-origin traffic merely because an unfamiliar origin appeared. Broad blocks can disrupt SSO, payments, or valid integrations. If evidence shows an unapproved origin can read sensitive credentialed data, prioritize disabling faulty CORS permissions, tightening allowlists, and assessing potentially exposed data.

## Responding to confirmed incidents

When an unauthorized origin is confirmed to have accessed data or performed sensitive actions:

- Narrow or remove the origin from CORS allowlists on the affected service/route.
- Disable credentialed CORS if unneeded by functionality; verify `Access-Control-Allow-Origin` does not reflect arbitrarily.
- Ensure state-changing endpoints enforce CSRF protection and server-side authorization checks.
- If a subdomain was compromised, isolate the subdomain and evaluate `Domain` cookies, sessions, and same-site apps.
- Inspect access logs and audit logs to determine affected data or operations.
- Rotate sessions/credentials if evidence supports credential exposure; avoid blanket rotation before assessing impact and procedures.
- Preserve before/after configurations, change timestamps, request IDs, and post-remediation verification results.
- Monitor for recurrence and update baselines once the incident is resolved.

If detection originated from CSP reports or client telemetry, verify server-side before concluding unauthorized access succeeded. Reports only show the browser logged a policy violation; they do not prove data was read or exfiltrated.

## Testing monitoring in a lab environment

Create a test application with these origins:

- `https://app.example.test`: primary API.
- `https://portal.example.test`: origin permitted to read a public endpoint.
- `https://unknown.test`: unregistered origin.
- `https://evil.example.test`: same-site subdomain with a different origin.

Execute the following scenarios using mock accounts:

1. Valid same-origin request to the account API.
2. Request from the approved portal to the public endpoint.
3. Requests from `unknown.test` to both public and sensitive endpoints.
4. Request from `evil.example.test` to a session-cookie-backed endpoint.
5. Requests with `Origin: null` or missing header in appropriate test clients.
6. Request with an unconfigured scheme/port.
7. Test the CORS allowlist and verify the server logs accurate allow/deny decisions.
8. Send mock CSP reports with a new host and confirm the report endpoint enforces size, rate, and schema limits.

For each case, confirm the event records route, method, origin class, Fetch Metadata, CORS/CSRF decisions, and request ID. Verify dashboards group properly and alerts do not over-fire. Afterward, purge test data and restore lab configuration.

Example sending a custom Origin header via curl:

```bash
curl -i \
  -H "Origin: https://unknown.test" \
  https://app.example.test/api/public-info
```

This command only simulates a client-sent header; it does not replicate browser cookie, SOP, CORS, or Fetch Metadata behavior. An arbitrary client can set `Origin`, so results must be cross-checked against logs and real browser tests. Run only against lab hosts you control.

## Protecting monitoring data

Origins and Referers can reveal tenant names, internal systems, deployment environments, or partners. Logs can also become targets for discovering application architecture. Apply minimization principles:

- Collect only headers needed for decisions and investigation.
- Prefer storing Referer origin instead of full URL; strip queries and fragments.
- Never log cookies, `Authorization`, CSRF tokens, request bodies, or personal data.
- Limit lengths and sanitize control characters before writing logs.
- Rate limit CSP/report endpoints and limit body sizes.
- Enforce dashboard RBAC, encrypt logs in transit and at rest, and define retention limits.
- Audit log searches, exports, and sharing.
- Use mock data in documentation, tickets, and labs.

If correlating multiple requests within a session is needed, use managed correlation IDs or pseudonymous identifiers. Do not over-fingerprint users solely to detect new origins.

## Practice

In a QA environment, establish a baseline for a profile-reading API and an email-changing API. Register `portal.example.test` as an allowed origin for reading the public API; disallow this origin from accessing the email-changing API if design does not require it.

Execute:

1. Send a valid request from the primary app and record the standard event.
2. Send a request from the portal to the public API; confirm CORS permits it and the event is classified `known_partner`.
3. Send requests from `unknown.test` to both endpoints; confirm logs classify `new_observed` and record policy decisions.
4. Send a request from a same-site but different-origin subdomain; verify `Sec-Fetch-Site` and confirm policy does not confuse `same-site` with `same-origin`.
5. Simulate `Origin: null`, missing header, and malformed origin; confirm they are classified separately.
6. Trigger an alert for a new origin accessing a sensitive route and test the triage workflow.
7. Verify the dashboard displays no cookies, tokens, full Referers, or bodies.

Write a brief report summarizing the baseline, detection rules, chosen thresholds, expected false positives, evidence, and remediation actions. Use only mock accounts and synthetic data.

## Takeaways

- An unfamiliar origin is a signal requiring context, not automatically an attack.
- Normalize scheme, host, and port; distinguish concrete origins, `null`, missing, and malformed values.
- Correlate Origin with route, method, authentication, credentials, Fetch Metadata, CORS, and CSRF decisions.
- A CORS denial does not prove the request never reached the server or caused no side effects.
- The Origin header can be spoofed by non-browser clients; never use it as an authentication mechanism.
- Baselines and allowlists require owners, route scopes, and review expirations.
- Log enough to investigate without storing cookies, tokens, bodies, or URLs containing sensitive data.
- Verify actual impact before blocking integrations or escalating to an incident.
