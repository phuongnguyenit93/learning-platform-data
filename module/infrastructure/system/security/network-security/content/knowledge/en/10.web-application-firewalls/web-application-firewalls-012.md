# WAF Logs and Request IDs

> **Chapter:** Web application firewall  
> **Module:** SECURITY_NETWORK_SECURITY  
> **Context:** Combining Web Application Firewall (WAF) logs with request IDs, reverse proxies, applications, identity systems, firewalls, VPNs, IDS/IPS, DNS, and monitoring platforms to trace incidents, detect intrusions, and build secure network architectures.

## 1. What Problems Do WAF Logs and Request IDs Solve?

A **WAF log** is a record of an HTTP/HTTPS request observed or processed by the WAF, capturing request context, matched policies, actions taken, and operationally useful attributes. A **Request ID** is an identifier used to distinguish or trace a single request within one system or across multiple components, depending on ID generation and propagation mechanics.

For instance, a user receives **403 Forbidden** calling an API while the WAF dashboard shows numerous Block events. Looking solely at status 403 and total block counts does not tell you whether the user's specific request hit a WAF block; 403 could equally come from the API gateway or the application itself. When every component records a consistent request ID or correlation ID, operations can answer:

1. **Which request?** Timestamp, host, path, method, connection source, and identifier.
2. **Where was it handled?** Did the WAF block it, did the reverse proxy fail, or did the application deny it?
3. **Why?** Which rule ID matched, what was the final action, and what evidence sits in related logs?

**Key limitation:** No universal standard forces every WAF, CDN, proxy, and framework to share identical field names or request ID formats. Multiple identifiers exist for different scopes. Good design specifies **who mints the ID, where it remains valid, which boundaries it crosses, and which fields map them**.

### Learning Objectives

After this lesson, learners will be able to:

- Identify critical WAF access/security event fields and explain how to interpret them.
- Distinguish **WAF event ID, request ID, correlation ID, trace ID, span ID, rule ID**, and session/user IDs.
- Design secure ID generation and propagation across CDN, WAF, load balancer, API gateway, and application.
- Analyze **Allow/Block/Count/Challenge/Rate limit** outcomes alongside HTTP status codes and origin logs.
- Verify logging coverage while keeping secrets and personal data out of SIEM.
- Execute investigation workflows for false positives, API abuse, origin bypasses, and log-correlation failures.

## 2. What Does a WAF Event Typically Contain?

WAF products vary in schema. The table below outlines **commonly useful fields**, not mandatory fields across every vendor.

| Category | Common Fields | What It Helps Answer |
|---|---|---|
| **Time** | `timestamp`, `event_time`, `timezone`, `ingest_time` | When did the request happen, and when did SIEM ingest the log? |
| **Identifiers** | `request_id`, `event_id`, `trace_id`, `transaction_id` | Which log records belong to which access? |
| **Access path** | `hostname`, `URI path`, `HTTP method`, `scheme`, `protocol version` | Which endpoint and protocol were involved? |
| **Source** | `socket/peer IP`, `trusted client IP`, `proxy chain`, `geo/ASN` if present | Where did the client connect from and how trustworthy is the source? |
| **Resource** | `WAF policy/web ACL ID`, `listener`, `route`, `edge region`, `origin pool` | Which policy and enforcement point handled it? |
| **WAF outcome** | `matched rule ID`, `managed group/version`, `rule action`, `final action`, `score`, `labels` | Which condition matched and what was the final decision? |
| **HTTP outcome** | `edge response status`, `origin response status`, `upstream latency` | Which component returned 403/429/5xx? |
| **Context** | `content type`, `request size`, sanitized `headers` or `fields` | Did the request conform to the API contract? |
| **Operations** | `logging pipeline`, `sampling flag`, `policy version`, `collection status` | Is logging complete and under the right policy version? |

A WAF might emit **one summary record per request**, separate records per matched rule, or dedicated challenge/bot events. Thus, **one log line does not automatically equal one request**, and total rule-match rows should never be mistaken for blocked request counts.

### 2.1. Request Logs vs. Security Events

**Access/request logs** focus on requests served and response outcomes. **Security events** focus on detection signals: matched rules, actions, anomaly scores, rule groups, or risk labels. A platform may combine both into one record or emit two separate streams.

Never report “blocked requests” by counting all rows in **security events**, since one request can trigger multiple rule matches and emit multiple events. When the platform provides a **final disposition** per request, use that to compute true block counts.

## 3. Distinguishing Identifier Types to Avoid Mis-Correlation

| Identifier | Represents | Who Usually Generates It? | Should It Substitute for Another ID? |
|---|---|---|---|
| **WAF event ID** | A single WAF log record/event; sometimes an engine transaction ID | WAF or logging system | **Do not** assume it matches the application request ID |
| **WAF request ID** | Request within the WAF's scope and definition | Edge/WAF | Useful for WAF lookups, not guaranteed to reach origin |
| **Application request ID** | Request entering an app instance or ingress | Proxy/API gateway/app | Not guaranteed to match WAF ID without explicit propagation |
| **Correlation ID** | Key linking records belonging to the same logical flow/transaction | Trusted ingress or orchestrator | May span multiple requests or spans by convention |
| **Trace ID** | A distributed trace, typically spanning multiple spans | Tracing system/trace initiator | Not necessarily limited to one HTTP request |
| **Span ID** | A single unit of work inside a trace | Tracing component | One trace can hold many span IDs |
| **Rule ID** | A detection or control rule | WAF operator/vendor | **Does not** identify a request; many requests trigger the same rule |
| **Session/user/tenant ID** | Session, identity, or business subject | Auth system/application | Never replaces request ID; requires sensitive-data protection |

For instance, a request carrying correlation ID **`req-7f91a2c4`** may emit WAF events **`evt-001`** and **`evt-002`** if the engine logs each match separately. The application might mint internal request ID **`app-8842`** and its own trace ID. Accurate correlation requires **recording mappings** or propagating one shared key across components.

### 3.1. One Request Can Produce Many IDs

Requests and IDs do not always map 1-to-1:

- **CDN cache hit:** WAF/edge handles the request while the origin **never receives it**.
- **WAF Block:** no upstream application log exists for edge-blocked requests.
- **Client retry:** one user action can generate **multiple HTTP requests**, each getting its own request ID.
- **Redirect:** browsers issue a follow-up request to the new URL, creating separate logs.
- **Gateway fan-out:** one inbound request fans out across microservices, sharing a trace ID with distinct span/request IDs.
- **Queue/async:** an initial request enqueues a background job running later with its own timing and ID; link via trace context, message metadata, or a business operation ID.

**Do not force every component to use the exact same ID string at every level.** Keeping WAF request ID, app request ID, and trace ID distinct works fine as long as a clear linking key is preserved.

## 4. Request Journey in a Layered System

Suppose an API runs in the cloud behind a CDN/WAF, reverse proxy, API gateway, and application. Model:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant W as CDN / WAF
    participant P as Reverse proxy
    participant G as API Gateway
    participant A as Application
    participant S as SIEM / Trace backend
    C->>W: HTTPS GET /v1/orders
    W->>W: Generate WAF event ID and correlation ID
    W->>P: Forward request and trusted correlation ID
    P->>G: Forward correlation ID; add local request ID
    G->>A: Forward context; start new span if tracing
    A-->>G: HTTP response
    G-->>P: Response
    P-->>W: Origin response
    W-->>C: HTTP response + public request ID if appropriate
    W-->>S: WAF event
    P-->>S: Proxy access log
    G-->>S: Gateway log / trace
    A-->>S: Application log / trace
~~~

Here, the **WAF event ID** looks up edge events while the **correlation ID** propagates through trusted components. Each tier may log its own **local request ID**. If the WAF blocks before forwarding, the chain stops at the WAF; seeing zero origin logs in that case is **completely expected by design**.

### 4.1. Illustrative Correlation Table

| Component | Local ID | Correlation ID | Outcome |
|---|---|---|---|
| WAF | `waf-ev-8841` | `req-7f91a2c4` | ALLOW |
| Reverse proxy | `proxy-req-220` | `req-7f91a2c4` | 200 from upstream |
| API gateway | `gw-req-991` | `req-7f91a2c4` | Route `/v1/orders` |
| Application | `app-req-445` | `req-7f91a2c4` | Returned response |

This is **illustrative data**, not vendor output. During investigations, filter by correlation ID to trace the cross-tier chain, then pivot to local IDs for device-specific detail logs.

## 5. Generating and Propagating Request IDs Safely

A sound request ID should **contain no personal data, be hard to guess, have low collision risk**, be easy to query, and remain consistent within its documented scope. Random UUIDs or high-entropy random identifiers are common choices. Pure timestamps or incrementing counters are predictable and can leak activity rates; acceptability depends on context, though **never treat a request ID as a secret or authentication token**.

### 5.1. Selecting the Authoritative Generation Point

A straightforward pattern:

1. **Trusted ingress** (CDN/WAF or API gateway) generates a correlation ID whenever no contract-verified ID is present.
2. Proxies forward the ID via an agreed internal header such as **`X-Request-ID`**; this is a common convention, **not a mandatory HTTP standard header**.
3. The application includes the ID in every request log alongside timestamp, route, and service name.
4. Responses may return a **non-sensitive** request ID for users to cite to support.
5. At boundaries with external providers, partners, or untrusted services, specify whether IDs are preserved, regenerated, or linked, and sanitize headers.

**Never trust an Internet client-supplied `X-Request-ID`** as the authoritative ID in internal logs. Clients can reuse one ID across requests, send giant strings, inject control characters, or spoof another session's trail. Validate length/characters and **overwrite with a trusted-ingress ID**, or store the client value in a separate **`untrusted`** field if needed for reconciliation.

### 5.2. HTTP Example

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
X-Request-ID: req-7f91a2c4
~~~

This block illustrates request/response structure for learning; real responses carry additional headers and bodies. Returning an ID in the response **does not prove the request was safe**—it simply aids support tracing. If your environment already uses a standard tracing or request-ID mechanism, adopt and document it instead of inventing redundant IDs.

### 5.3. Trust at Each Hop

| Hop | Risk | Design Decision |
|---|---|---|
| Client → WAF | Client sends spoofed `X-Request-ID` or trace headers | Generate/normalize ID at trusted ingress; cap length and charset |
| CDN → dedicated WAF | Multiple proxy tiers and header names | Confirm proxy source, forwarding rules, and trust conditions |
| WAF → Proxy → App | Header overwritten or dropped at a hop | Define contract and run end-to-end tests |
| API gateway → Microservices | Fan-out, retries, new spans | Propagate trace/correlation context; keep local IDs distinct |
| WAF/Proxy → SIEM | Incomplete logs or schema drift | Normalize fields; include source and policy version |

**Keep trusted client IP separate from request ID.** Across proxies, client IP travels via **`Forwarded`** or **`X-Forwarded-For`**, trustworthy only when constructed/normalized by verified proxies. Wrong IPs break IP rate limits, attack attribution, and VPN/cloud incident investigations.

## 6. W3C Trace Context and Its Relationship to Request IDs

In microservice architectures, **W3C Trace Context** standardizes trace propagation over HTTP. A common header is **`traceparent`**, holding version, trace ID, parent/span ID, and trace flags. Illustrative example matching the spec format:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

In version `00`, the trace ID is 16 bytes (32 hex characters) and parent ID is 8 bytes (16 hex characters); all-zero values are invalid. Trace flags carry hints like **sampled**, which **are not security decisions** and do not guarantee every span is retained.

**A Trace ID can span multiple HTTP requests and internal calls**, so it does not replace gateway/WAF request IDs. Log both:

~~~json
{
  "correlation_id": "req-7f91a2c4",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "service": "orders-api"
}
~~~

A `traceparent` header arriving from Internet clients is also **untrusted input**. Ingress components must parse/validate it and enforce policy on whether to continue the trace or start a fresh one; never use trace IDs for authorization, identity, or client IP trust. If the WAF neither propagates trace context nor logs trace IDs, link them at the proxy/gateway tier post-WAF and store the mapping per operational needs.

## 7. Example Logs Traceable from WAF to Application

Suppose a valid API request returns HTTP 200 and each tier emits normalized JSON. Fields below are an **illustrative schema**; field names and action labels do not represent a specific vendor.

### 7.1. WAF Log When Allowing a Request

~~~json
{
  "event_time": "2026-11-28T05:40:12.120Z",
  "source": "edge-waf",
  "waf_event_id": "waf-ev-8841",
  "correlation_id": "req-7f91a2c4",
  "host": "api.example.com",
  "method": "GET",
  "path": "/v1/orders",
  "trusted_client_ip": "198.51.100.25",
  "web_acl_id": "api-prod-policy",
  "matched_rule_ids": [],
  "final_action": "ALLOW",
  "edge_status": 200,
  "origin_status": 200,
  "policy_version": "waf-policy-v12"
}
~~~

Address **`198.51.100.25`** and **`example.com`** domains are documentation examples. Some WAFs lack origin status visibility or omit full allow logs; verify actual schemas and logging settings.

### 7.2. Reverse Proxy and Application Logs for the Same Request

~~~json
{
  "event_time": "2026-11-28T05:40:12.135Z",
  "source": "reverse-proxy",
  "local_request_id": "proxy-req-220",
  "correlation_id": "req-7f91a2c4",
  "upstream_service": "orders-api",
  "upstream_status": 200,
  "duration_ms": 18
}
~~~

~~~json
{
  "event_time": "2026-11-28T05:40:12.152Z",
  "source": "orders-api",
  "local_request_id": "app-req-445",
  "correlation_id": "req-7f91a2c4",
  "route": "/v1/orders",
  "method": "GET",
  "status": 200,
  "duration_ms": 12
}
~~~

The join key is **`correlation_id`**, not local request IDs. If the proxy or app lacks the correlation ID, inspect forwarding middleware and trust boundaries before blaming SIEM.

### 7.3. Request Blocked by the WAF

~~~json
{
  "event_time": "2026-11-28T05:41:00.000Z",
  "source": "edge-waf",
  "waf_event_id": "waf-ev-8850",
  "correlation_id": "req-0c6f91ab",
  "host": "api.example.com",
  "method": "POST",
  "path": "/v1/orders",
  "matched_rule_ids": ["managed-example-42"],
  "rule_action": "BLOCK",
  "final_action": "BLOCK",
  "edge_status": 403,
  "origin_status": null,
  "policy_version": "waf-policy-v12"
}
~~~

**Absence of a matching application log can be expected**, because the WAF stopped the request. Still verify origin addresses and paths before concluding no bypass occurred—never rely solely on a missing app log.

## 8. Distinguishing Matched Rules, Rule Actions, and Final Actions

In many WAFs, **one request can match multiple conditions**, yet only one final outcome occurs at the enforcement point. Exact terms vary by engine; learn how your WAF handles **priority, terminating actions, scoring, and overrides**.

| Rule Action / Mode | Common Meaning | Conclusions Not to Jump To |
|---|---|---|
| **ALLOW** | Passes request at a step/policy | Does not prove origin returns 2xx or request is safe |
| **BLOCK** | WAF rejects request at enforcement point | Does not prove real attack; could be a false positive |
| **COUNT / LOG / MONITOR** | Records match and normally continues evaluation | **Does not** mean the request was blocked |
| **CHALLENGE / CAPTCHA** | Requires client to pass engine verification | Does not show whether client passed or failed; check challenge outcome |
| **RATE LIMIT** | Throttles requests per threshold and key | Does not prove client is a bot; shared-NAT users may collide |
| **EXCEPTION / OVERRIDE** | Modifies scope or action of a rule | Can create blind spots if overly broad or terminating early |

### 8.1. Separate Three Result Layers

1. **Rule matched:** which rule/signal identified the request.
2. **WAF final disposition:** whether the WAF allowed, blocked, challenged, or otherwise handled the request.
3. **Final HTTP status:** whether the client saw 200, 401, 403, 429, 502, 504... across the entire chain.

**HTTP 403 does not guarantee the WAF sent it.** It may originate from the app due to missing permissions, from the API gateway on an invalid token, or from a proxy policy. Likewise, HTTP 429 can come from WAF, gateway, or backend quotas.

If logs contain **`matched_rule_ids`** without **`final_action`**, never build “blocked requests” charts by counting every match. Query the source holding final dispositions or clearly label the chart as **match counts**.

## 9. WAF Logs for Managed Rules vs. Custom Rules

WAF policies typically combine **managed rule groups** maintained by vendors/communities with **custom rules** tailored to APIs or the organization. Logs should distinguish them:

| Attribute | Managed Rule | Custom Rule |
|---|---|---|
| **Rule ID / group ID** | Identifies provider-supplied rule and group | Operator-defined name/ID |
| **Version** | Crucial when providers update signatures or engines | Crucial when deploying policy edits |
| **Matched field** | URI, header, query, body, or score per support | Custom-defined targets and conditions |
| **Action override** | Can switch a rule to COUNT or apply exclusions | Can allow, block, rate limit, or challenge per engine |
| **Owner** | WAF service owner and group rollout lead | Custom rule owner and affected application |

False positives after a managed group update should be traced via **version, rule ID, endpoint, matched field, final action, and onset timestamp**. Keep rule and exception change history to correlate against 403/429 spikes and app errors.

**Beware high-priority custom ALLOWs:** in engines where ALLOW terminates evaluation, matching requests skip downstream managed rules. Logs showing only a final ALLOW without managed-rule events do not prove the request lacked malicious indicators.

## 10. Logging and Data-Source Limitations

### 10.1. Why Expected Logs Might Be Missing

- Request dropped **ahead of the WAF** by another CDN/DDoS/edge policy.
- Request went **straight to the origin** via another IP/hostname/route or IPv6, bypassing the WAF.
- Request blocked by the WAF, so **zero app logs** exist.
- Request served from **CDN cache**, so origin has no log.
- WAF configured to emit **Block/Challenge** events only, omitting Allows.
- Sampling, ingest caps, collector disconnects, export retries, or pipeline bugs delaying or dropping logs.
- Protocols like **HTTP/2, HTTP/3, WebSocket, gRPC**, or oversized bodies not fully parsed/logged by the product.
- ID fields renamed, stripped across gateways, or mismatched with SIEM schemas.

Investigations should **compare request counts across every hop** in the same window rather than assuming “no logs” means “no traffic.”

### 10.2. Clock Sync and Log Arrival Times

Distinguish **`event_time`** (when the request happened) from **`ingest_time`** (when the collector/SIEM received the log). Log export is typically asynchronous; older records can arrive after newer ones. Normalize timestamps to UTC, synchronize device clocks, and keep source/timezone metadata where needed.

When querying incidents, include **time buffers** matching measured delivery lag and clock skew. In multi-region systems, never infer request ordering purely from log arrival order.

### 10.3. Fan-Out, Retries, and Duplicate Records

Proxies may retry across backends, or a single request can emit multiple per-rule events. Joining logs requires **source, local ID, correlation ID, timestamp, and hop relationship** rather than treating every row as a unique user request. If SIEM re-ingests records on export retries, **deduplicate by event ID and source** where exporters guarantee stable identifiers.

## 11. Protecting WAF Log Data and Integrity

Because a TLS-terminating WAF sees headers, query strings, and bodies with sensitive content, security logs are **sensitive assets needing protection**.

### 11.1. What Should Never Be Logged?

- Active **passwords, access tokens, refresh tokens, API keys, session cookies, and `Authorization` headers**.
- Personal data unnecessary for triage: contact details, government IDs, payment cards, health records, or sensitive user content.
- Full request bodies, uploaded files, or secret-bearing query parameters without explicit justification and governance.
- Unbounded client-controlled strings that bloat storage, create noise, or introduce **log injection** risks.

**Log sufficient evidence, not all raw data.** Retain method, normalized route, policy/rule ID, action, sizes, hashes or metadata, and redacted field snippets. When raw payload samples are strictly required for investigation, store them under tight access controls and never expose them in broad dashboards.

### 11.2. Pipeline Controls

1. **Structured formatting:** emit JSON/structured events with stable schemas, escaping control characters to prevent log forging and parser confusion.
2. **Mask/redact before export:** scrub tokens, cookies, and PII upstream; never rely merely on hiding columns in the SIEM UI.
3. **Bound client-controlled fields:** limit length, encoding, header count, and untrusted inputs.
4. **Access control:** separate ops, SOC, and app permissions using RBAC, MFA, and access audits.
5. **Protect transit and storage:** encrypt properly, manage keys, and enforce retention and deletion policies.
6. **Tamper protection:** centralize log storage, restrict write permissions, and use immutability or audit trails where fitting.
7. **Monitor the pipeline itself:** track drop rates, ingest lag, schema parse errors, and collector health.

A request ID is **not a credential**, yet can still be sensitive metadata in some systems by letting readers trace an activity thread. Never expose trace/request IDs on unauthenticated data-lookup endpoints.

## 12. Designing a Unified Log Schema for SOC

In architectures spanning WAFs, firewalls, VPNs, DNS, IDS/IPS, and cloud platforms, consistent field naming speeds up triage.

### 12.1. Core Fields Worth Normalizing

| Convention Field | Example | Notes |
|---|---|---|
| `event_time` | `2026-11-28T05:41:00Z` | UTC event timestamp |
| `ingest_time` | `2026-11-28T05:41:03Z` | SIEM ingestion timestamp |
| `source` | `edge-waf` | Emitting system name |
| `service` | `orders-api` | Owned asset/service |
| `correlation_id` | `req-0c6f91ab` | Cross-hop join key when present |
| `local_request_id` | `proxy-req-220` | Source-generated local ID |
| `waf_event_id` | `waf-ev-8850` | WAF event identifier |
| `http.host` / `http.route` | `api.example.com` / `/v1/orders` | Prefer route templates to reduce PII and cardinality |
| `http.method` | `POST` | Request method |
| `network.peer_ip` | `198.51.100.25` | Observed peer IP; separate from trusted client IP |
| `waf.rule_id` | `managed-example-42` | Rule/group ID and version if needed |
| `waf.final_action` | `BLOCK` | Final WAF disposition |
| `http.status_code` | `403` | HTTP code at that logging hop |
| `policy_version` | `waf-policy-v12` | Evidence of active config |

This is an **illustrative recommended schema**, not a mandatory vendor standard. Map to OpenTelemetry, Elastic Common Schema, or internal schemas where adopted, preserving the distinction between **rule action** and **final action** rather than collapsing them.

### 12.2. Separating Observed Peer IP from Verified Client IP

Behind a CDN, the socket IP may belong to a proxy. Client-supplied **`X-Forwarded-For`** values are untrusted unless normalized by a trusted proxy. Logs should record **observed peer IP**, **trusted client IP** per policy, and **source trust confidence** where available—directly impacting IP rate limits, bot scoring, and VPN/cloud investigations.

## 13. Querying to Trace a Request

Given a request ID, follow a structured sequence:

1. Identify **which layer issued the ID** and its field name in each log source.
2. Query the **layer closest to the client** within a buffered time window.
3. Inspect **final action, matched rules, policy version, host/path, and edge status**.
4. If the WAF passed the request, query reverse proxy/gateway logs by correlation ID; verify mappings if only local IDs exist.
5. Inspect application traces, authn/authz, and upstream calls; join with session and user IDs **only when identity is verified**.
6. Cross-reference firewall flow logs, DNS, VPN, and IDS/IPS when path, network source, or anomalous behavior is involved.

### 13.1. Illustrative SQL Queries

Below is **reference SQL on a hypothetical schema**; real SIEMs differ in syntax, tables, and functions:

~~~sql
-- Find exact correlation ID within a time window
SELECT event_time, source, correlation_id, waf_event_id,
       waf_final_action, http_status_code, policy_version
FROM normalized_security_events
WHERE correlation_id = 'req-0c6f91ab'
  AND event_time >= '2026-11-28T05:35:00Z'
  AND event_time <  '2026-11-28T05:50:00Z'
ORDER BY event_time;
~~~

To count 403s from the WAF across policy versions, separate **event rows** from **distinct requests**:

~~~sql
-- Count distinct request IDs with final BLOCK at WAF
SELECT policy_version, waf_rule_id,
       COUNT(DISTINCT correlation_id) AS blocked_requests
FROM normalized_security_events
WHERE source = 'edge-waf'
  AND waf_final_action = 'BLOCK'
  AND event_time >= '2026-11-28T05:00:00Z'
  AND event_time <  '2026-11-28T06:00:00Z'
GROUP BY policy_version, waf_rule_id;
~~~

In real environments, handle events with **missing IDs**, ID collisions across hops, multi-rule matches, and multi-event requests. `COUNT(DISTINCT correlation_id)` is valid only if IDs are genuinely unique within the queried window/source; otherwise use the engine's authoritative per-request identifier.

## 14. Incident Investigation Workflow: From Request ID to Root Cause

### Scenario A — User Receives 403 Right After Enabling Managed Rules

**Facts:** the app team just shipped an API accepting product descriptions; a user reports request ID **`req-0c6f91ab`** and status 403.

**Steps:**

1. Search WAF logs for the request; verify whether 403 came from **`final_action = BLOCK`** or the origin.
2. If WAF BLOCK: correlate **managed group ID, rule ID, policy version, matched field**, deployment timestamp, and 403 spike.
3. Validate input against the API contract and confirm a **false positive** with evidence rather than user assumption.
4. Apply a **narrow override/exclusion** for the exact rule, field, and endpoint with owner and review deadline; avoid broad ALLOWs skipping other rules.
5. Re-test with valid requests and benign test patterns verified by app/defense teams, check final logs, and monitor post-rollout.

**Evidence-backed conclusion:** Specific rule blocked a valid request; scoped exception resolved it while preserving remaining inspection layers. Simply writing “WAF returned 403” is insufficient.

### Scenario B — 403 From Application While WAF Allowed

**Facts:** WAF logged **ALLOW**, origin status 403; application logged “permission denied.”

**Interpretation:** The WAF did not block the request. Inspect tokens, accounts, resource/tenant ownership, and API **authorization** policies. Never disable WAF rules to fix an authorization error.

### Scenario C — Origin Logs Unusual Traffic With No WAF Events

**Facts:** origin server logs anomalous requests while WAF logs show zero events in that window.

**Hypotheses to test:** public origin IP/hostname, private VPN/peering route, IPv6, health checks, internal APIs, or broken WAF log pipeline. Audit secondary DNS, route tables, security groups/ACLs, TLS termination points, and time ranges. **Missing WAF logs do not prove bypass by themselves**; prove routing and logging coverage.

### Scenario D — Rate Limit Blocks Multiple Employees Behind NAT

**Facts:** users from one office receive 429s sharing one public IP.

**Investigation:** inspect rate key, trusted client IP extraction, count of distinct identities, per-route patterns, and peak legitimate demand. If NAT merges users, consider verified tenant/user/API-key quotas or adjusted thresholds. Avoid whitelisting the entire corporate IP across all defenses.

### Scenario E — One Request ID Appears Out of Order Across Services

**Facts:** API gateway, app, and worker share a correlation ID; worker logs appear in SIEM before WAF logs.

**Possible explanations:** request fan-out, async queues, clock skew, or ingest lag. Separate **`event_time`**, **`ingest_time`**, **`trace/span ID`**, and parent–child relationships. Never assume a shared ID implies a single HTTP request or that events occurred in display order.

## 15. System-Wide Monitoring of WAF Logs

To make WAF logs dependable evidence, measure **pipeline coverage and reliability** alongside detection metrics.

| Metric Group | Example | Operational Value |
|---|---|---|
| **Coverage** | Count of public hostnames/routes with active WAF policy and logs | Reveals which services actually have visibility |
| **Security actions** | Ratio of final ALLOW/BLOCK/CHALLENGE/RATE LIMIT | Tracks policy impact |
| **Rule quality** | False positives by rule/endpoint, expired exceptions | Measures tuning load and stale-rule risk |
| **Request correlation** | Percentage of requests carrying IDs across WAF → proxy → app | Measures end-to-end traceability |
| **Log delivery** | Collector delivery rate, ingest lag, export errors | Detects pipeline outages |
| **Incident telemetry** | 403/429/5xx grouped by policy version, host, and origin | Separates app bugs from WAF changes |
| **Bypass indicators** | Origin requests arriving outside approved ingress paths | Detects misrouting or non-WAF access paths |

**Never use request ID as a metric label/tag for real-time time-series metrics**: each unique ID causes **cardinality explosion**, driving up monitoring costs and latency. Keep request IDs in logs and traces; use low-cardinality labels like service, route template, action, and rule group on metric dashboards.

### 15.1. Worthwhile Alerts to Design

- Sudden spike in **BLOCK/403** rates right after changing policies or managed rule versions.
- Single rule generating bursts of matches/blocks on critical business routes alongside rising 4xx or falling conversions.
- **Direct origin requests** from sources outside trusted proxy paths.
- Dropped WAF logs, rising ingest lag, schema parse errors, or full collectors.
- Concentrated rate-limit hits coming from a few NAT IPs serving many valid users.
- Unexpected rule flip from BLOCK to COUNT or overly broad custom ALLOW deployed to production.

Set thresholds from **baselines and real operational goals**; never treat every block spike as an attack. Managed rule updates, routing edits, or authorized testing also produce shifts.

## 16. Reference Architecture for a Log Pipeline

~~~mermaid
flowchart LR
    C[Client / Partner] --> E[CDN / WAF]
    E --> P[Reverse proxy / API Gateway]
    P --> A[Application / Services]
    E -. Structured WAF events .-> L[Log collector / Stream]
    P -. Access logs .-> L
    A -. App and auth logs .-> L
    F[Network firewall / VPN / IDS] -. Security events .-> L
    L --> R[Validation / Redaction / Normalization]
    R --> S[SIEM / Search index]
    R --> T[Trace backend]
    S --> O[SOC / Operations]
    T --> O
~~~

Here, **SIEM** handles security search and detections while the **tracing backend** visualizes span relationships when applications emit traces. Both systems can be separate or unified. Joining them requires consistent correlation IDs, timestamps, service names, and mappings between WAF events and internal traces.

### 16.1. Minimum Responsibilities Across Teams

| Team | Responsibility |
|---|---|
| **Network Security / WAF team** | WAF policies, managed/custom rule IDs, final actions, log exports, and WAF placement |
| **Application / API team** | Generating or accepting correlation IDs per contract, propagation, app logs, and authz |
| **Platform / Cloud** | Reverse proxies, TLS termination, trusted headers, log pipelines, routing, and origin access |
| **SOC / Detection** | Cross-layer correlation, dashboards, alerts, investigations, and false-positive reviews |
| **IAM / Data governance** | Log access permissions, sensitive-data controls, retention, and auditing |

No single team can fully verify cross-boundary incidents when each sees only its own siloed logs.

## 17. Logging and Correlation ID Test Matrix

Run tests **on authorized environments or endpoints** using synthetic data at low load, cross-checking both **WAF final action and next-hop logs**.

| Test | Scenario | Expected Result |
|---|---|---|
| T-01 | Valid HTTP request via WAF to app | WAF/proxy/app show clear ID mapping; request succeeds |
| T-02 | WAF BLOCK triggered by valid staging test rule | WAF logs final BLOCK; no origin log expected for blocked request |
| T-03 | Managed rule COUNT on test request | Match logged clearly, while final action is tracked separately |
| T-04 | App returns 403 due to missing permissions | WAF may log ALLOW; app logs authz denial with matching correlation ID |
| T-05 | Client sends duplicate or malformed `X-Request-ID` | Trusted ingress replaces/validates ID; logs reject spoofed authoritative key |
| T-06 | Request traverses CDN → proxy → gateway | ID follows contract without unintended stripping/overwriting |
| T-07 | CDN cache hit | Appropriate edge trace logged; origin log not required |
| T-08 | Client retry or redirect | Each HTTP request gets proper ID; business flow remains traceable |
| T-09 | Multiple users sharing NAT | Identities not conflated by IP alone; correlation ID separates requests |
| T-10 | HTTP/2, HTTP/3, WebSocket, or gRPC if used | Exact WAF inspection/logging scope and gaps are known |
| T-11 | Temporary log export drop or delay | Lag/loss measurable; pipeline recovers cleanly without fabricating data |
| T-12 | Managed group policy/version upgrade | New events show right policy version; dashboards do not confuse matches with blocks |
| T-13 | Request hits origin via unauthorized path | Blocked by L3/L4 policy; firewall/origin logs prove block beyond WAF |
| T-14 | Test request contains sensitive fields | Logs redacted; zero unexpected exposure of tokens/cookies/bodies |

### 17.1. Basic Request ID Verification Commands

Run these routine HTTP checks solely against authorized websites/APIs. Substitute your live environment host; **`example.com`** is illustrative.

~~~bash
# Inspect HTTP status and response headers, including request ID if returned
curl -sS -i https://api.example.com/health

# Send a client-chosen value to confirm whether ingress overwrites/validates it
# Never trust this client value as an authoritative internal ID.
curl -sS -i https://api.example.com/health \
  -H 'X-Request-ID: client-provided-test-id'

# Check latency and status code without putting secrets in commands/logs
curl -sS -o /dev/null -w 'status=%{http_code} total=%{time_total}\n' \
  https://api.example.com/health
~~~

If the response returns `X-Request-ID`, search for that exact value in **live logs**. Otherwise, look up the CDN/WAF-generated ID or designated trace header using timestamp, host, route, and connection path. Never ask users to send tokens, cookies, or sensitive payloads just to debug an error.

## 18. Common Design Mistakes

| Mistake / Misconception | Consequence | How to Improve |
|---|---|---|
| “Every event ID is a request ID.” | Bad joins or inflated request counts | Document each ID's schema and scope; separate event/rule/request |
| “Trust client-supplied `X-Request-ID` verbatim.” | Spoofing, collisions, log injection, broken trails | Trust IDs from verified ingress; validate and overwrite untrusted values |
| “WAF BLOCK still leaves an origin log.” | Wasted time hunting non-existent events | Identify blocking point; treat WAF event as primary source |
| “No WAF logs means no requests happened.” | Misses bypasses, caching, or log-pipeline drops | Audit coverage, sampling, routing, and pipelines |
| “Every 403 came from the WAF.” | Misguided rule tuning weakening security | Compare WAF final action with app/gateway responses |
| “COUNT means a blocked request.” | Inflated security effectiveness reports | Count final disposition, not just matched rules |
| “Same correlation ID means one HTTP request.” | Miscounts fan-out/retries | Log local IDs, trace/span IDs, and hop relationships |
| “IP in `X-Forwarded-For` is always real.” | Wrong rate limits and misattributed incidents | Trust verified proxy chains; keep peer IP separate |
| “Logging full bodies makes triage easier.” | Token/PII leaks, higher cost and exposure | Minimize collection, redact, enforce RBAC and retention |
| “Random IDs replace authentication.” | Data leaks if IDs serve as access tokens | Enforce independent identity/authorization checks |
| “A `request_id` metric label speeds tracing.” | Cardinality explosion overloading metrics | Keep IDs in logs/traces; use low-cardinality labels in metrics |
| “Logs arrive in SIEM in exact event order.” | Wrong timeline conclusions | Separate `event_time`/`ingest_time`, synchronize clocks |

## 19. WAF Logging Design and Operations Checklist

- [ ] Defined **where IDs are minted** and which ID is authoritative for WAF, proxy, gateway, and app.
- [ ] Schema clearly separates **event ID, request ID, correlation ID, trace/span ID, and rule ID**.
- [ ] Never trusts untrusted client-supplied IDs or IPs; normalizes at ingress.
- [ ] Tested propagation, overwriting, retries, caching, fan-out, and async flows where applicable.
- [ ] Captures host, method, route/path, UTC timestamp, active policy/rule ID, and version.
- [ ] Separates **rule match/action** from **WAF final action** and HTTP response status.
- [ ] Knows whether WAF logs Blocks only or Allows too, plus sampling and body/protocol limits.
- [ ] Cross-checks origin traffic to spot WAF bypasses, IPv6 paths, or unattached endpoints.
- [ ] Links WAF events with reverse proxy, app, authn/authz, and flow logs.
- [ ] Exposes a non-sensitive request/correlation ID for support lookups where appropriate.
- [ ] Protects logs from tokens/cookies/passwords/PII via redaction, RBAC, retention, and audits.
- [ ] Monitors ingest lag, parser errors, log drops, and logging coverage gaps.
- [ ] Dashboards separate final Block, Count, Challenge, Allow, and match counts.
- [ ] Metrics avoid high-cardinality request ID labels.
- [ ] Runs regression tests after changes to WAF rules, TLS termination, proxies, API routes, and log schemas.
- [ ] Policy and logging exceptions have owners, rationale, review dates, and operational evidence.
- [ ] Reviews WAF logs alongside network firewalls, segmentation, VPNs, IDS/IPS, DNS, and cloud layers.

## 20. Self-Check Questions

**1. Is a WAF event ID always the application's request ID?**  
No. An event ID may identify only a single WAF log entry; apps usually generate separate local request IDs. Use a correlation ID or explicit mapping across IDs.

**2. Why does a WAF-blocked request leave no log at the origin?**  
Because execution stopped at the WAF. This can be intended behavior; confirm the final action and WAF placement.

**3. If the WAF logs COUNT for an SQLi rule, can you report that the WAF blocked the request?**  
No. COUNT normally records the match and continues pipeline processing; check **`final action`**.

**4. Should `X-Request-ID` from an Internet client be treated as trustworthy?**  
No. Validate and mint/overwrite IDs at trusted ingress, or store the client value in a separate untrusted field.

**5. How does a Trace ID differ from a Request ID?**  
A Trace ID spans multiple spans in a distributed trace across multiple requests/calls; a Request ID identifies a single request within its defined scope. Both can be stored together.

**6. Why is seeing HTTP 403 insufficient to conclude a managed rule caused a false positive?**  
403 can originate from the WAF, gateway, or app. Check rule ID, matched field, policy version, final action, and corresponding application logs.

**7. If the origin sees requests while the WAF has no logs, what should you check?**  
Check bypass paths, DNS/routes/IPv6, upstream pre-WAF filters, caching, and export/sampling/log pipeline health. Missing logs alone do not prove bypass.

**8. Why avoid putting request IDs as metric labels on every request?**  
Every request creates a distinct value, triggering extreme cardinality growth and performance/cost degradation. Keep IDs in logs/traces and aggregate metrics by stable labels.

**9. How should you handle logs if a request body contained a token?**  
Prevent token emission, mask/redact prior to storage, restrict access, enforce retention, and handle exposed credentials per incident policy. Never paste raw tokens into investigation reports.

## 21. References

- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): security logging, field design, anti-log-injection, and protecting sensitive data.
- [OWASP Web Application Firewall](https://owasp.org/www-community/Web_Application_Firewall): WAF role and key limitations.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent`, `tracestate`, and cross-service trace context propagation.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/): distributed tracing, logs, correlation, and observability.
- [NIST SP 800-92 — Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final): security log management and analysis.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, response statuses, and semantics.
- [OWASP API Security](https://owasp.org/API-Security/): API access control and abuse risks requiring correlation between WAF and app logs.

**Key takeaway:** WAF logs show **what the WAF saw and decided**; request IDs and correlation IDs tie that evidence across hops. Reliable investigations separate **rule matches from final actions**, **event IDs from request IDs**, and **missing logs from absent traffic**, while guarding trust boundaries, sensitive data, and monitoring coverage.
