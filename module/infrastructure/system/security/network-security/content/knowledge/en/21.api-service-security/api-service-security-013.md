# API Gateway Security Event Logging

> **Chapter:** API and network service security  
> **Module:** `SECURITY_NETWORK_SECURITY`  
> **Scope:** Recording, normalizing, securing, and analyzing security events at the API gateway within multi-layered architectures spanning DNS, TLS/mTLS, CDN/WAF, reverse proxies, load balancers, VPNs, firewalls, IDS/IPS, workload identities, cloud services, and backends.  
> **Focus:** Logs must prove **what was checked, which decision was enforced, at which point, and for which identity**—without leaking credentials or misleading analysts when requests never reach the backend.

## 1. What Is API Gateway Security Event Logging?

An **API gateway** is the entry point routing and controlling requests to one or more services. Beyond routing and load balancing, gateways can enforce **TLS, token/API-key/mTLS authentication, route/scope authorization, rate limits, quotas, WAF/API schema validation, source IP controls, and egress policies**, depending on product capabilities.

A **security event log** captures security-relevant events or decisions: expired tokens, invalid JWT signatures, insufficient route permissions, client certificates from wrong trust domains, breached rate limits, WAF blocks, rule mode switches, or admin policy edits. Events must carry enough context to analyze **who/which entity, what action, where, when, what outcome, and under which policy**.

Consider two requests both returning **HTTP 403**:

- The gateway denies the request because the **mTLS client identity** is not on the allowlist.
- The backend accepts network and token checks, yet returns 403 because the **data object belongs to another tenant**.

Logging only `status=403` without **`decision_source`, `reason_code`, `enforcement_point`, and `request_id`** leaves the SOC guessing which layer denied it, inspecting the wrong system, and risking dangerous policy exceptions.

**Core Message:** An HTTP access log describes **how requests passed through**. A security event log records **what protections evaluated and enforced**. They complement rather than replace each other; complete logs alone also never prove security policies are properly designed.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **access logs, security decision events, audit/config events, and traces**.
2. Design events for **AuthN, AuthZ, JWT/OAuth2, API keys, mTLS, WAF, validation, rate limits, and bot/abuse controls**.
3. Standardize **event IDs, request IDs, traces/spans, actors, trusted client IPs, tenants, policy IDs, actions, reasons, and HTTP statuses**.
4. Build collection pipelines and SIEM detections without logging unneeded **tokens, cookies, keys, bodies, or PII**.
5. Distinguish **401/403/429/502/503, WAF BLOCK/COUNT/CHALLENGE, and app-level denials**.
6. Engineer detections accounting for **false positives, NAT, retries, CDN caching, multi-region setups, and clock skew**.
7. Execute end-to-end tests, build dashboards, follow incident runbooks, and verify log integrity.

## 2. Traffic Path Diagram and Event Collection Points

~~~mermaid
flowchart LR
    U[Web / Mobile / Partner Client] --> E[CDN / TLS Edge]
    E --> W[WAF / Bot Protection]
    W --> G[API Gateway]
    G --> A[Identity / Token Validator]
    G --> R[Rate Limit / Quota]
    G --> S[Service / Backend]
    S --> D[DB / Dependency]
    E -. Edge event .-> Q[Telemetry Pipeline]
    W -. WAF security event .-> Q
    G -. Auth / AuthZ / Route events .-> Q
    A -. IdP / JWKS / Revocation events .-> Q
    R -. Counter / Throttle events .-> Q
    S -. Business authorization logs .-> Q
    Q --> L[SIEM / Log Analytics / Alerting]
~~~

**Not every request reaches the backend.** Requests stopped by WAF BLOCK, gateway token rejections, missing scopes, rate limits, or CDN cache hits often **produce zero application logs**. Conversely, one API call can fan out or retry across multiple backends; correlate by ID and per-attempt context.

| Layer | Typical Decisions / Logs | Visibility Limitations |
|---|---|---|
| **CDN/Edge** | TLS, host, cache, edge ID, edge denials | Blind to backend authorization |
| **WAF/WAAP** | Signature/rule matches, anomaly scores, count/challenge/block | A rule match does not guarantee a block |
| **API gateway** | AuthN, API keys, JWTs, mTLS, scope/route ACLs, quotas, routing | Blind to backend object-level permissions unless integrated |
| **IdP/OAuth authorization server** | Token issuance, login/MFA, key rotations, revocations | Needs mapping; not every login triggers immediate API requests |
| **Backend** | Per-object, tenant, and business action permissions | Blind to edge-blocked requests |
| **Firewall/NDR/IDS** | Network allow/deny, flows, peer TLS metadata | Cannot read HTTP headers inside TLS by default |
| **SIEM** | Cross-source correlation by actor, policy, trace | Must factor sampling, ingest lag, access rights, time skew |

**Trust boundaries must stay intact.** If a public backend lets callers bypass the gateway, gateway logs no longer cover all traffic hitting the API. Protect origins/backends with security groups, firewalls, service mesh mTLS, or network policies.

## 3. How Access Logs, Security Events, Audit Logs, and Traces Differ

| Telemetry Type | Focus | Example |
|---|---|---|
| **HTTP access log** | One request/response, method, route, status, duration, upstream | `GET /v1/items → 200, 47 ms` |
| **Security decision event** | Access control or defense decision | `AUTHZ_DENY` missing scope `orders:write` |
| **Security detection event** | Anomaly or rule signal, not necessarily blocking | `WAF RULE_MATCH` in `COUNT` mode |
| **Control-plane audit event** | Who/what modified security policies, keys, roles, gateway configs | Admin updated rate-limit policy `v4 → v5` |
| **Distributed trace** | Causal span relationships and latency | `Gateway → Orders → Inventory` |
| **Metric** | Counts, rates, and distributions over time | 401 rate, p99 gateway latency, WAF block count |
| **Incident/alert** | Analytic conclusion or hypothesis from correlated events | Credential abuse alert with evidence and severity |

**One request can emit multiple security events**: JWT valid, scope allowed, WAF matched in COUNT only, and finally rate-limit denied. Never collapse every event into one status code or treat "rule matched" as the final outcome.

### 3.1. Events Differ from Alerts

An **event** is a raw fact—for example, a failed token validation. An **alert** is an analytical signal indicating events warrant investigation—for example, invalid-token spikes per client/tenant. One event does not equal an attack; misconfigured clients, clock drift, expired tokens, or app retries emit events too.

### 3.2. Control-Plane Differs from Data-Plane

**Data-plane events** record live requests checked by the gateway. **Control-plane audit events** record who edited policies, secret references, routes, trust stores, IdP configs, or WAF modes. Incidents often stem from a config edit even though traffic logs show only shifting 403/200 rates. Include **`policy_version`/`config_revision`/`change_id`** in both streams for cross-referencing.

## 4. Classifying Security Events by Decision

| Category | Suggested Event Type | When Recorded | Common Decision |
|---|---|---|---|
| **TLS** | `TLS_HANDSHAKE_REJECTED` | TLS protocol/cert validation failed at gateway | `REJECT` |
| **mTLS** | `CLIENT_CERT_REJECTED` | Missing, expired, or invalid identity/EKU/trust per policy | `REJECT` |
| **Authentication** | `AUTHN_FAILED` | Missing or invalid credential/token | `DENY`/`CHALLENGE` |
| **Authentication** | `AUTHN_SUCCEEDED` | Identity verified successfully | `ALLOW_AT_AUTHN_LAYER` |
| **Authorization** | `AUTHZ_DENIED` | Missing role/scope/permission for route | `DENY` |
| **Authorization** | `AUTHZ_GRANTED` | Route permissions evaluated and granted | `ALLOW_AT_AUTHZ_LAYER` |
| **API key** | `API_KEY_REJECTED` | Invalid/revoked key or wrong consumer | `DENY` |
| **Quota/rate-limit** | `RATE_LIMIT_EXCEEDED` | Request budget exceeded per policy | `THROTTLE`/`DENY` |
| **WAF** | `WAF_RULE_MATCHED` | Rule/signature/anomaly matched | `COUNT`/`BLOCK`/`CHALLENGE` per final action |
| **Schema** | `REQUEST_SCHEMA_INVALID` | Body/params/content-type violates contract | `REJECT` |
| **Network policy** | `SOURCE_POLICY_DENIED` | Source/zone disallowed at gateway | `DENY` |
| **Bot/abuse** | `AUTOMATION_SUSPECTED` | Bot/abuse signals triggered engine | `DETECT`/`CHALLENGE`/`BLOCK` |
| **Configuration** | `SECURITY_POLICY_CHANGED` | ACL, route policy, rule, IAM mapping modified | `AUDIT` |
| **Key/trust** | `JWKS_REFRESH_FAILED` | Failed fetching key material per policy | `ERROR`; auth impact varies by config |
| **Availability** | `SECURITY_CONTROL_UNAVAILABLE` | Rate limiter/WAF/auth provider unavailable | `FAIL_OPEN`/`FAIL_CLOSED` if product logs it |

These event names are a **lesson reference taxonomy**, not a universal vendor default. Map each vendor's native events into a unified taxonomy **without losing original error codes**.

### 4.1. Final Disposition vs. Rule Evaluation

Separate three attributes:

- **`rule_match`**: which check triggered?
- **`policy_action`**: is the rule set to `count`, `block`, `challenge`, `allow`, or `skip`?
- **`final_disposition`**: was the request actually forwarded, blocked, or challenged?

A request can match three WAF rules yet finish with **`final_disposition=ALLOW`** in monitor mode. Reporting "BLOCK" just because a rule matched corrupts incident metrics.

## 5. A Good Security Event Answers Six Questions

1. **When:** event timestamp and source timestamp, in UTC/with offset.
2. **Where:** ingress, gateway ID, cloud region, environment, route, backend/zone if applicable.
3. **Who:** authenticated client/user/workload identity and API consumer/tenant per policy; never substitute self-asserted headers.
4. **What:** request/operation type and security check executed.
5. **Outcome:** match, action, final disposition, HTTP/gRPC status, and reason code.
6. **Why/how:** policy/rule ID, config version, control-plane source, and correlation IDs.

### 5.1. Recommended Minimum Fields

| Field | Type | Content |
|---|---|---|
| `event_id` | Unique string | ID of the **event record**, never overloaded with `rule_id` |
| `event_time` | UTC timestamp | When the event occurred |
| `ingest_time` | UTC timestamp (at collector) | When the pipeline ingested the event |
| `schema_version` | String | Log contract version |
| `event_type` | Normalized enum/string | `AUTHN_FAILED`, `WAF_RULE_MATCHED`, etc. |
| `security_control` | Enum | `jwt`, `mtls`, `api_key`, `waf`, `rate_limit`, `route_acl`, ... |
| `gateway_id` / `service` | String | Event producer and enforcement point |
| `request_id` / `trace_id` | Format-bounded string | Links to HTTP access logs/traces |
| `actor_type` / `actor_id` | Scoped string | User, client app, service, or anonymous |
| `tenant_id` | Scoped string | In multi-tenant apps, once source-verified |
| `route_template` / `http_method` | Normalized string | Avoid logging raw URLs/queries by default |
| `decision` / `final_disposition` | Enum | `ALLOW`, `DENY`, `BLOCK`, `CHALLENGE`, `COUNT`, ... |
| `reason_code` | Enum | Machine-readable reason containing zero secrets |
| `policy_id` / `rule_id` / `policy_version` | String | Enforcing control |
| `http_status` / `grpc_status` | Number/string or null | Result at that layer |
| `trusted_client_ip` | IP or null | Only when derived from a verified trusted proxy chain |
| `source_context_trust` | Enum | `verified_gateway`, `trusted_edge`, `untrusted` |

**Not every event populates every field.** A TLS handshake error occurs **before any HTTP request ID, route, or user exists**, while admin config audits involve no HTTP request. Use `null` or absent fields with explicit semantics.

## 6. Sample JSON Schema for a Security Decision Event

~~~json
{
  "schema_version": "1.0",
  "event_id": "evt-628de4",
  "event_time": "2026-11-28T09:05:14.213Z",
  "event_type": "AUTHZ_DENIED",
  "security_control": "route_authorization",
  "environment": "production",
  "gateway_id": "api-gw-02",
  "region": "region-a",
  "service": "orders-api",
  "request_id": "a9c31d6e5b4c4ed29cbd095a70ab8e11",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "actor_type": "oauth_client",
  "actor_id": "consumer-orders-web",
  "tenant_id": "tenant-demo",
  "identity_verified": true,
  "method": "POST",
  "route_template": "/v1/orders",
  "client_ip": "192.0.2.18",
  "client_ip_source": "trusted_edge",
  "decision": "DENY",
  "final_disposition": "DENY",
  "reason_code": "INSUFFICIENT_SCOPE",
  "required_permission": "orders:write",
  "policy_id": "api-authz-orders",
  "policy_version": "v7",
  "http_status": 403,
  "upstream_attempt_count": 0,
  "sensitive_fields_redacted": true
}
~~~

All values are **illustrative data**. Zero fields hold JWTs, API keys, `Authorization`/`Cookie` headers, or bodies. **`required_permission`** here names the required scope, not unverified token claims.

### 6.1. Decision vs. HTTP Status

- **`decision=DENY`** states this specific control denied the request.
- **`http_status=403`** reflects the gateway response, which upstream proxies might not mirror identically.
- **`upstream_attempt_count=0`** explains why backend logs contain no entry for this request.
- **`actor_id`** is populated only after identity verification; for invalid tokens, record `actor_type=unknown` or `anonymous` and isolate unverified claims.

### 6.2. Schema for an Unauthenticated Event

~~~json
{
  "event_id": "evt-628de5",
  "event_time": "2026-11-28T09:05:15.008Z",
  "event_type": "AUTHN_FAILED",
  "security_control": "jwt_validation",
  "request_id": "782a70e3ed3e4ebba123d76ed8ccf27d",
  "route_template": "/v1/orders",
  "actor_type": "unknown",
  "actor_id": null,
  "identity_verified": false,
  "reason_code": "TOKEN_SIGNATURE_INVALID",
  "decision": "DENY",
  "http_status": 401,
  "policy_id": "jwt-validator-v3"
}
~~~

**Never promote `sub`, `tenant`, or roles claimed inside an unverified-signature JWT into verified identity fields.** To study invalid tokens, log safe reason codes and minimal metadata per investigation policy.

## 7. Authentication Events: Tokens, Sessions, and OAuth2

API gateways typically verify **valid credentials** before forwarding requests upstream, supporting OAuth 2.0 bearer tokens, JWTs, opaque tokens, API keys, session cookies, mTLS, and other schemes.

| Event Reason | What Happened? | Do Not Conclude |
|---|---|---|
| `MISSING_CREDENTIAL` | Credential absent per policy | Not enough to prove malicious intent |
| `TOKEN_EXPIRED` | Token lifetime elapsed | Does not prove user is attacking |
| `TOKEN_NOT_YET_VALID` | Token `nbf` in the future per policy | Could be clock skew or client bug |
| `TOKEN_SIGNATURE_INVALID` | Cryptographic signature failed | Never trust any claims inside |
| `TOKEN_ISSUER_INVALID` | Issuer not on trusted allowlist | Never expand allowlist to fit incoming token |
| `TOKEN_AUDIENCE_INVALID` | Token audience targets another API | Never accept tokens meant for other services |
| `TOKEN_REVOKED` | Token/session revoked per supporting mechanism | Verify freshness/lag of revocation checks |
| `API_KEY_INVALID` | API key invalid or revoked | Never log the raw key to "debug" |
| `MTLS_CLIENT_CERT_INVALID` | Client cert failed chain/SAN/EKU/trust policy | Never switch to trust-all |
| `AUTH_PROVIDER_UNAVAILABLE` | Backing auth provider unreachable | Distinguish security failure from outage |

### 7.1. HTTP `401` and HTTP `403`

Per HTTP semantics, **`401 Unauthorized`** applies when requests lack valid credentials for the authentication scheme and may include a **`WWW-Authenticate`** challenge. **`403 Forbidden`** indicates the server understood the request yet refuses to fulfill it; exact mapping depends on gateway and API contracts.

A validly signed JWT **lacking required scope** normally maps to **`AUTHZ_DENIED`**; returned HTTP statuses follow your API contract and bearer-token standards. Avoid treating every 401/403 as stolen credentials.

### 7.2. Events After MFA or IdP Login

Gateways validate access tokens, while **MFA challenges and interactive logins** occur at the IdP. Never assume a gateway verified MFA merely by reading an arbitrary text string in a JWT. Rely on **signed claims/mechanisms verified under IdP policy**, correlating with IdP session/actor logs where authorized.

## 8. JWT Validation Security Events

Validate JWT access tokens per your deployment profile: **signature and allowed algorithms, issuer, audience, timestamps, token type, key ID/JWKS, and required claims**. Follow JWT best practices rather than letting token headers dictate verification behavior.

### 8.1. Fields to Log

- **`validation_result`**: pass/fail.
- **`reason_code`**: `EXP`, `NBF`, `INVALID_SIGNATURE`, `UNKNOWN_KID`, `BAD_ISS`, `BAD_AUD`, or equivalents.
- **`issuer_config_id`** (when permitted) and **JWKS source/cache state**.
- **`algorithm_policy_version`**, without logging raw JWT headers/payloads.
- **Verified scopes/roles** minimally as needed for auditing without dumping all claims.
- **Latency / cache hits / timeouts** during JWKS/introspection calls.

### 8.2. Separating Three Failure Classes

| Category | Symptoms | Investigation Action |
|---|---|---|
| **Invalid credential** | Signature, issuer, audience, or time check fails | Keep `DENY`; check client version and issuer |
| **Validator/config error** | Wrong JWKS URI, stale trust cache, unsynced rotation | Inspect IdP/JWKS configs and change logs |
| **Infrastructure outage** | JWKS/introspection timeouts, DNS/TLS errors, clock drift | Check dependency health and fail-mode policies |

**Never assume a spike in `UNKNOWN_KID` is an attack.** When the IdP rotates signing keys before the gateway refreshes JWKS, widespread 401s erupt; keep **rejecting unverifiable tokens** while fixing trust synchronization.

### 8.3. Never Log Raw JWTs

JWTs often carry PII and act as replayable bearer credentials. **Never log `Authorization`, token strings, refresh tokens, cookies, or secrets.** Plain hashes of low-entropy secrets or short tokens risk correlation/guessing; if forensic fingerprinting is genuinely required, use a **keyed HMAC with a protected secret and approved scope/retention**, never raw values.

## 9. Authorization Events: From Route ACLs to Object-Level

Gateways commonly enforce **route authorization** using scopes, roles, consumers, tenants, mTLS identities, or resource allowlists. Yet severe API flaws live **inside the application**: BOLA (Broken Object Level Authorization), BFLA (Broken Function Level Authorization), attribute rules, and tenant boundaries.

### 9.1. Why Successful AuthN Is Insufficient

A user holding a valid token for `GET /v1/orders` still **must not read another user's or tenant's order**. Gateways see only coarse routes unless integrated with fine-grained authorization engines. Backends must check **`subject → action → object/tenant`**.

~~~mermaid
flowchart TD
    A[API Request] --> G[Gateway AuthN/Route AuthZ]
    G -->|Invalid credential/route scope| X[Gateway DENY + security event]
    G -->|Pass| B[Backend]
    B --> P{Object/tenant/business authorization}
    P -- Deny --> Y[App-level DENY + business audit event]
    P -- Allow --> Z[Execute business operation]
    G -. Request/trace ID .-> L[SIEM]
    Y -. Request/trace + app reason .-> L
~~~

**When the app returns 403**, never emit **`gateway AUTHZ_DENIED`**. The gateway passed one layer while the app denied at a deeper layer. Schemas need **`decision_source=backend_application`** and accurate **`event_origin`** so teams do not troubleshoot the wrong tier.

### 9.2. What to Omit from Authorization Events

Avoid logging full object IDs when they constitute PII or secrets; prefer **`resource_type`, `action`, `tenant_mismatch` reasons**, and pseudonymous IDs per policy. Never log full paths/queries containing customer IDs just to classify BOLA.

### 9.3. Policy Edits and Permission Propagation

When permissions change mid-session, gateways may hold cached decisions or unexpired tokens. Log **`policy_version`, token validation timestamp, and cache age** where useful without exposing credentials. Observing one event does not prove revocation took effect instantly; verify **session/token revocation, policy refresh, and backend checks**.

## 10. API Keys, Consumer Identities, and Lifecycles

API keys identify/control API consumers per product design. They **do not replace user authentication** and leak readily if embedded in public/mobile apps.

| Event | Meaning | Data to Log |
|---|---|---|
| `API_KEY_REJECTED` | Key invalid or revoked | Reason, verified `consumer_id` if applicable, non-sensitive key ref |
| `API_KEY_QUOTA_EXCEEDED` | Consumer exceeded quota | Plan/quota ID, bucket, limit, active window |
| `API_KEY_ROTATED` | Key rotated under change control | Key alias, owner, admin actor, time, policy version |
| `API_KEY_REVOKED` | Key disabled | Owner, `reason_code`, effective time, admin event |
| `API_KEY_USAGE_ANOMALY` | Usage deviates from baseline | Service/route, region, count, false-positive context |

**Never log API keys in paths, queries, headers, or tickets.** If key IDs are separate from secrets, log only the key ID under access controls; avoid weak hashes of raw keys by default without risk review.

### 10.1. Consumer Access Never Replaces User Authorization

A partner API key may permit calling **`/v1/partner/report`**, yet the backend must still verify user/tenant scope and permitted export data. Link **`consumer identity → route policy → application authorization`** across logs to investigate privilege escalation.

## 11. mTLS, Certificate Identities, and Security Events

For API-to-API traffic, gateways often enforce **mutual TLS (mTLS)** and validate client certificates. Useful events include:

- Missing client cert on mTLS-mandatory routes.
- Expired, not-yet-valid, untrusted-chain, or SAN-mismatched certificates.
- Disallowed trust domains or URI SANs for target services.
- Valid cert yet **client workload unauthorized for the route**.
- Peer transport identity conflicting with expected IAM authorization context.

### 11.1. TLS Events May Have No HTTP Request

When handshakes fail before HTTP starts, the gateway knows only **peer IP, limited SNI, TLS alert, listener, observable cert metadata, and timestamp**—no route, user, or request ID exists. Log **`event_stage=tls_handshake`** instead of fabricating fake request IDs or guessing API paths.

### 11.2. Never Default to CN as Service Identity

For DNS server identity, check SANs against expected hostnames. For SPIFFE workloads, check **URI SANs, trust domains, and exact SPIFFE IDs** per policy. A client cert signed by a trusted root CA never automatically grants access to every API.

### 11.3. Certificate Metadata in Logs

Issuers, serials, fingerprints, and identity SANs aid investigations yet can still be sensitive; enforce minimal retention, RBAC, and access limits. Never log **private keys, unneeded raw certificate chains, or session secrets** just to prove mTLS ran.

## 12. WAF, WAAP, and Schema Validation Events

WAF/API protection inspects HTTP methods, paths, headers, body schemas, signatures, anomaly scores, bot signals, and custom rules—either inline before the gateway or integrated within it.

### 12.1. A Rule Match Is Not a Final Decision

~~~json
{
  "event_type": "WAF_RULE_MATCHED",
  "request_id": "a9c31d6e5b4c4ed29cbd095a70ab8e11",
  "waf_event_id": "waf-evt-91",
  "rule_id": "waf-managed-420",
  "rule_mode": "COUNT",
  "matched": true,
  "final_disposition": "ALLOW",
  "http_status": null,
  "policy_version": "waf-v8"
}
~~~

This event records **detection only**. The client may subsequently receive HTTP 200 from the backend. To count actual security blocks, filter by **`final_disposition=BLOCK`** at the deciding point—never sum raw rule matches.

### 12.2. Signal Categories

| Signal | Possible Meaning | Distinction Needed |
|---|---|---|
| `REQUEST_SCHEMA_INVALID` | Payload violates OpenAPI/JSON Schema/contract | Client version bug vs. crafted malicious input |
| `METHOD_NOT_ALLOWED` | Method forbidden for route | Gateway 405 vs. backend 405 per design |
| `BODY_SIZE_LIMIT` | Body exceeded limit | Valid upload, client bug, or abuse |
| `CONTENT_TYPE_MISMATCH` | Out-of-contract content type | Old SDK vs. probing |
| `WAF_SIGNATURE_MATCH` | Request matched rule pattern | False positives and rule mode |
| `BOT_SCORE_LOW` | Engine scored high automation likelihood | Vendor-dependent heuristic, not absolute truth |
| `SOURCE_IP_POLICY_DENY` | Gateway rejected verified source | NAT/proxy/VPN distortion if trust chain is misconfigured |
| `REQUEST_HEADER_INVALID` | Malformed syntax or over-limit header | Client bug, proxy rewrite, or abuse |

**Never log raw payloads to inspect signature hits without explicit approval.** Bodies often carry passwords, payment info, health records, or customer secrets. Prefer **rule IDs, allowlisted field names, sizes, schema error codes, validated routes, and actions**.

### 12.3. Separating Gateway Validation from Application Validation

Gateway schema validation filters malformed traffic, yet cannot replace **business validation** like valid order amounts, object edit rights, transaction invariants, or downstream data checks. Applications must emit separate security events when those boundaries fail.

## 13. Rate Limits, Quotas, and `429` Events

**Rate limiting** bounds request speed over short windows per key, whereas **quotas** track longer-term budgets per consumer, tenant, or plan. Gateways return HTTP 429 or policy-configured responses.

### 13.1. What Belongs in a Rate-Limit Event?

~~~json
{
  "event_type": "RATE_LIMIT_EXCEEDED",
  "event_time": "2026-11-28T09:05:18Z",
  "request_id": "c44a84d985454d5caa96595b7b720b6a",
  "security_control": "consumer_rate_limit",
  "rate_limit_policy": "partner-standard-v2",
  "subject_type": "verified_consumer",
  "subject_id": "partner-042",
  "window_seconds": 60,
  "limit": 120,
  "observed_count_at_decision": 121,
  "decision": "DENY",
  "http_status": 429,
  "retry_after_seconds": 30
}
~~~

Values are synthetic, and **`observed_count`** reflects vendor-specific algorithm semantics, window clocks, distributed counters, and cross-region consistency—never treat this JSON as a universal contract across token-bucket/sliding-window products.

### 13.2. Rate-Limit Keys Must Be Trustworthy

| Key | When Suitable | Risk |
|---|---|---|
| **Verified user ID** | Post-auth fair use per user | Multiple devices per user; privacy protections needed |
| **Verified consumer/API key alias** | Partner/server-to-server APIs | Shared/leaked keys collapse multiple callers into one bucket |
| **Verified tenant ID** | Per-tenant quotas | Never read tenant from unverified queries/headers |
| **Trusted client IP** | Anonymous pre-auth traffic | NAT/CGNAT/proxies; prone to false positives |
| **Device/workload identity** | mTLS or managed devices | Account for rotation and cert mapping |

**Never key rate limits on unverified `X-Forwarded-For` headers.** Attackers alter headers to evade buckets, corrupting both enforcement and logs. In distributed gateways, design and monitor counter state sync explicitly.

### 13.3. Is a `429` Surge Always an Attack?

Not necessarily. Causes include buggy mobile SDK retry loops, scheduled batch jobs, post-outage bursts, quota reductions, shared NAT, or genuine bots. Cross-check **routes, consumers, deploy timestamps, success rates, WAF signals, and traffic baselines** before blocking broad sources.

## 14. Bots, Enumeration, Abuse, and API-Layer DDoS

API gateways/WAFs can detect **credential stuffing, endpoint enumeration, unauthorized scraping, bot automation, request floods, and abuse of valid tokens**. Because **false positives** are common here, pair signals with statistics and business context.

### 14.1. Patterns Worth Investigating

- Rapid 401/403 spikes grouped by **verified consumer/source context** and route.
- High volumes hitting nonexistent routes or routes outside client permissions.
- 429/503 surges paired with traffic spikes, latency, or saturated backend connections.
- A valid API key suddenly appearing across unexpected regions/platforms outside baseline.
- One tenant pulling export endpoints far above approved norms.
- WAF blocks/challenges jumping right after rule updates or bot engine upgrades.
- Token validation error spikes coinciding with **JWKS/IdP outages**.

**Never treat fingerprints, IPs, or `User-Agent` strings as absolute identifiers.** Mobile networks, NAT, VPNs, IPv6 privacy addresses, and legitimate automation generate overlapping artifacts.

### 14.2. Volumetric DDoS Differs from L7 Abuse

Uplink bandwidth/packet floods can drop packets **before reaching the API gateway**, leaving gateway security event counts low. Conversely, L7 request floods emit heavy 429/503s at the gateway even with idle links. Correlate **ISP/CDN traffic, WAF/LB, firewall flows, APIM metrics, and backend SLIs**.

**Gateway logs never show packets dropped upstream.** Always account for vantage point and upstream filtering during DDoS analysis.

## 15. Trusted Client IPs, Proxy Chains, and Header Spoofing

Gateways commonly sit behind CDNs/reverse proxies or before service meshes. Requests arrive with **`Forwarded`**, **`X-Forwarded-For`**, **`X-Real-IP`**, **`X-Forwarded-Proto`**, and CDN-specific headers.

~~~text
Client 192.0.2.24
  -> CDN/Edge 198.51.100.10
  -> API gateway 198.51.100.20
  -> Backend 10.20.30.20

Backend socket peer is normally the gateway.
Client IP is trustworthy only if the proxy chain is authenticated.
~~~

### 15.1. Trust Boundary Rules

1. Identify **socket peers** and approved CDN/proxy ranges per architecture.
2. **Strip or overwrite** Internet-supplied forwarded headers at the proper edge.
3. Reconstruct client IP via your product's **trusted proxy chain** logic—never blindly pick the leftmost XFF entry.
4. Log **`client_ip_source`** and **`trusted_hop_count`/`proxy_chain_version`** where useful and verified.
5. Block direct client access to origins/gateways/backends using firewalls, SGs, mTLS, private endpoints, or equivalents.
6. Test **IPv4/IPv6, PROXY protocol, NAT, failovers, and cloud ingress migrations**.

### 15.2. Two Distinct IP Fields

- **`network_peer_ip`:** TCP/QUIC/TLS peer address at the logging point.
- **`trusted_client_ip`:** client address derived from a verified proxy chain—or `null` when provenance is unproven.

Separating these exposes header spoofing and clarifies events like **one NAT IP emitting thousands of 401s**. Since IPs can constitute personal data, apply RBAC and retention limits.

## 16. Request IDs, Event IDs, Trace IDs, and WAF Event IDs

One request can emit many security events while sharing one **request ID**.

~~~mermaid
flowchart TD
    R[HTTP Request ID R] --> E1[Event ID E1 / JWT VALIDATED]
    R --> E2[Event ID E2 / SCOPE DENIED]
    R --> E3[Event ID E3 / GATEWAY 403]
    R --> T[Trace ID T if instrumented]
    T --> S1[Gateway span]
    T --> S2[Downstream span if forwarded]
    E2 --> P[Policy ID + version]
~~~

| ID | Scope | Rule |
|---|---|---|
| **`event_id`** | Single event record | Generated per event; supports ingestion dedup |
| **`request_id`** | Single HTTP request per ingress policy | Preserved across hops or explicitly mapped |
| **`trace_id`** | Distributed trace | Not guaranteed on every request due to sampling/instrumentation |
| **`span_id`** | Single operation inside a trace | Never reuse one span ID across hops |
| **`waf_event_id`** | Specific WAF evaluation event | Distinct from `rule_id` |
| **`policy_id`/`rule_id`** | Evaluating rule/policy | Repeats across many requests |
| **`edge_request_id`** | CDN-assigned request ID | Log mapping to gateway request ID |
| **`attempt_id`** | One upstream forwarding attempt | One request can trigger multiple attempts |

### 16.1. Generate IDs at Trusted Ingress

Never trust Internet client-supplied **`X-Request-ID`**. At the controlled ingress, the gateway/CDN should **generate a sufficiently unique random ID**, validate format/length, and log mappings if vendors assign separate IDs. Downstream hops propagate the trusted ID instead of overwriting it repeatedly.

### 16.2. W3C Trace Context and Untrusted Metadata

**`traceparent`** carries W3C trace ID, parent span ID, and flags; **`tracestate`** and **`baggage`** carry metadata. Since clients can send any of these, **never use them as proof of identity, permissions, MFA, tenant, or WAF bypass**. At the boundary, validate size/syntax, start fresh traces per policy, and keep credentials/PII out of baggage.

### 16.3. Blocked Requests Still Need IDs

When security policies reject requests **before backends run**, gateway/WAF logs must still emit **`request_id`, `event_id`, `policy_id`, `decision`, and final status**. Never expect backend logs for requests that were never forwarded.

## 17. Protecting Secrets, PII, and Business Data in Security Logs

Security logs are both investigative tools and **high-value targets**. Logging bodies or credentials for debugging means a SIEM breach can harm far more customers than the original API issue.

| Data | Risk | Safer Logging Practice |
|---|---|---|
| **`Authorization: Bearer ...`** | Exposes replayable access tokens | Never log tokens; log validation result/reason only |
| **Refresh tokens, session cookies** | Session hijacking | Omit; log controlled session references if needed |
| **API keys, client secrets** | Consumer impersonation | Log non-sensitive key aliases/refs, never secrets |
| **Request/response bodies** | Passwords, PII, financial/private data | Omit by default; size/schema metadata suffices |
| **Full URL/query strings** | Tokens, emails, order numbers, secrets | Log normalized route templates; allowlist query keys only if essential |
| **Raw JWT claims** | Unverified identity/scope/tenant or PII | Log minimal verified claims strictly for purpose |
| **Client IP/device ID** | Personal data, location/access tracking | Restrict access, cap retention, limit purpose |
| **WAF matched payload/snippets** | Snippets often hold secrets or user data | Keep rule ID, length, sanitized field category only |
| **TLS cert Subject/SAN** | Can expose internal topology/identities | Controlled aliases/fingerprints where needed |
| **Exception stack traces** | Paths, SQL, secrets, internal state | Error codes in public logs; stacks only in restricted redacted zones |

**Redact as close to the source as possible**, before events reach collectors or search indexes. Never rely purely on UI field masking after storing raw secrets.

### 17.1. Visibility Tiers

- **Operational security telemetry:** event type, route, decision, policy, service, reason, pseudonymous actor, IP where needed.
- **Approved incident investigations:** richer metadata, evidence references, strict retention.
- **Secrets/raw payloads:** never stored by default; extreme exceptions require independent security sign-off, narrow scope, and timed deletion.

### 17.2. Pseudonymization Is Not Automatic Anonymization

Plain hashes of emails, phone numbers, or predictable user IDs **can be reversed via dictionary/brute-force attacks**. To link events while curbing identity exposure, consider **tokenization or keyed HMACs with protected keys, scoping, rotation, and access controls**—recognizing records may still qualify as personal data under applicable regulations.

## 18. Log Injection, Spoofed Data, and Audit Trail Integrity

Security events incorporate fields derived from **untrusted clients**—URL paths, `User-Agent`, request headers, and parts of JSON errors. Concatenating raw strings into log lines lets attackers inject **newlines, control characters, broken JSON, or parser-confusing strings**.

### 18.1. Input-Handling Rules

1. **Never build JSON logs via string concatenation**; use serializers enforcing proper escaping.
2. **Bound lengths and character sets** for request IDs, trace contexts, header names/values, and request-derived fields.
3. Record **normalized route templates** from router configs rather than dynamic customer-ID paths.
4. Map **reason codes** to server-owned enums; never echo raw exception strings publicly.
5. If storing untrusted snippets is truly required, isolate them in **`raw_untrusted_context`** under restricted access, never joining actors/decisions on them.
6. Never interpolate request headers into **SIEM index names, table names, metric labels, or queries**.

### 18.2. Protecting Against Log Tampering/Deletion

| Measure | Goal | Limitation |
|---|---|---|
| **mTLS/IAM between producer and collector** | Authenticate log senders | Does not verify the producer logged truthfully |
| **Append-only/immutable retention** | Prevent altering or deleting stored events | Requires guarding admin rights and retention rules |
| **Checksums/signatures/sequences where designed** | Detect missing/altered event chains | Does not replace source and clock integrity |
| **Separate write/read/delete permissions** | Limit blast radius | IAM policies require continuous auditing |
| **Centralization off gateway nodes** | Preserve logs if nodes crash/compromise | Can lag or drop if pipelines saturate |
| **Independent config/audit logs** | Spot who disabled security logging | Risk persists if one admin controls both systems |
| **Retention + legal hold per policy** | Retain evidence appropriately | Avoid holding all PII indefinitely |

**Signed log records do not prove input truth.** If a gateway logs a spoofed `X-Forwarded-For` inside a signed record, the signature proves only record integrity—not that the client IP was authentic.

### 18.3. Monitor Logging Health Itself

Disabling, throttling, or dropping security event logs must trigger **security operational alerts**. Monitor logging config, agent/collector health, events/second, queue depth, drop counts, ingest lag, and write-permission changes.

## 19. Timelines: Event Time, Ingest Time, and Distributed Clocks

An event emitted at **09:05:14 UTC** by a gateway may hit collectors at **09:05:22 UTC** after queuing/retries. Meanwhile, an IdP logs token revocation in another region, WAF logs blocks earlier, and backends flush logs later. Ordering investigations solely by ingest time flips cause and effect.

| Concept | Meaning | Pitfall to Avoid |
|---|---|---|
| **`event_time`** | When producer reports event occurred | Source clocks can drift |
| **`ingest_time`** | When log pipeline received/indexed the event | Pipeline lag ≠ request duration |
| **`request_start_time`** | When gateway accepted request | Not when backend started |
| **`decision_time`** | When a security check decided | Multiple decisions occur per request |
| **`response_complete_time`** | When gateway finished response/log | May trail backend logs or drag during streaming |
| **`duration_ms`** | Measured interval on one hop | Use monotonic clocks within the same process |

### 19.1. NTP and Correlation Windows

- Sync clocks via NTP/chrony or platform services; alert on offset and sync failures.
- Emit explicit timezones (UTC or ISO 8601 with offset).
- Across regions, correlate via **`request_id`/`trace`/`span` + causal links**; timestamps are supporting signals.
- Allow **late arrivals and clock skew** in analytics windows so failovers do not drop correlations.
- Track **event-to-ingest latency** to gauge pipeline delays and real-time alert reliability.

### 19.2. Multiple Checks per Request

~~~text
09:05:14.100 Gateway receives request R
09:05:14.104 JWT validation SUCCESS (event E1)
09:05:14.107 Route authorization DENY (event E2)
09:05:14.109 Gateway returns 403 (access event E3)
09:05:14.450 Collector receives E2
09:05:14.610 Collector receives E1
09:05:15.010 Collector receives E3

Never sort E1/E2 solely by ingest_time to reconstruct decisions.
~~~

## 20. Control-Plane Audit Events: Policies, Secrets, and Admin Roles

Many API incidents trace back to **syntactically valid config changes with excessive scope**: an admin flips WAF from `BLOCK` to `COUNT`, sets route ACLs to allow-all, removes partner rate limits, or adds an unintended CA/trust bundle.

### 20.1. Audit Records Differ from Data-Plane Requests

~~~json
{
  "schema_version": "1.0",
  "event_id": "audit-8c6f",
  "event_time": "2026-11-28T09:10:01Z",
  "event_type": "SECURITY_POLICY_CHANGED",
  "event_domain": "control_plane",
  "gateway_id": "api-gw-cluster",
  "actor_type": "verified_admin",
  "actor_id": "admin-pseudonym-17",
  "actor_authn_method": "sso_mfa",
  "change_id": "chg-demo-104",
  "resource_type": "waf_policy",
  "resource_id": "orders-waf",
  "before_version": "v8",
  "after_version": "v9",
  "change_summary": "rule action changed",
  "approval_ref": "approved-change-demo",
  "result": "APPLIED"
}
~~~

This is illustrative JSON. **Never log API secrets, private keys, policy tokens, or configs containing secrets in before/after diffs.** Separate safe config metadata from secrets and restrict diff access.

### 20.2. Changes That Must Be Audited

| Event | Risk | Required Correlation |
|---|---|---|
| API route/auth mode changed | AuthN/AuthZ bypass | Change ID, review, old/new policy version |
| WAF switched `BLOCK → COUNT` | Malicious requests no longer blocked | Rule ID, justification, owner, expiry |
| Rate limits disabled | Quota abuse | Consumer group, route, change window |
| JWT issuer/audience added | Foreign tokens accepted | Verified admin, validation policy version |
| mTLS CA/trust bundle added | Widens trusted peer identities | Scope, approval, rollback |
| API key created/rotated/revoked | Grants or cuts consumer access | Key alias, consumer owner, effective time |
| Logging config updated | Blinds security visibility | Who/when, pipeline heartbeat, canary |
| Admin IAM/permissions edited | Escalates policy-editing power | Admin IAM audit, MFA, approval |
| Fail-open/fail-closed changed | Shifts outage behavior | Service SLO, risk acceptance, rollback |

**Never use data-plane events to replace independent control-plane audit trails.** If an operator turns off a security check, `ALLOW` events stop telling you who turned it off.

## 21. Log Collection Pipelines, Reliability, and Failure Handling

~~~mermaid
flowchart LR
    G[Gateway Pods / Instances] --> F[Local Agent / Forwarder]
    W[CDN / WAF Logs] --> F2[Vendor Export / Connector]
    A[IdP / Admin Audit] --> F3[Audit Export]
    F --> Q[Buffer / Queue]
    F2 --> Q
    F3 --> Q
    Q --> V[Parser / Schema Validation / Redaction]
    V --> S[SIEM Search + Immutable Archive]
    Q -. Queue depth / drops .-> H[Pipeline Health]
    V -. Parse/reject counts .-> H
    S -. Ingest lag / access audit .-> H
~~~

### 21.1. Why Logging Pipelines Need Dedicated Architecture

An API gateway handling tens of thousands of requests/second generates massive event volume. **Writing synchronously into a SIEM** on the response path inflates latency and couples gateway uptime to log backends. Conversely, fire-and-forget async shipping without buffers/monitoring drops events on node failures.

Balance carefully:

1. **Availability:** primary API requests do not stall on slow log collectors under normal operating modes.
2. **Audit integrity:** critical security events are not dropped silently.
3. **Backpressure:** bounded buffers/queues with drop monitoring.
4. **Security:** authenticated/encrypted producer–collector transport across boundaries.
5. **Privacy:** redaction, RBAC, retention, and residency enforced pre-/at-storage.
6. **Recovery:** replay/idempotent ingest, retry deduplication, and storage-outage runbooks.

### 21.2. Do Not Promise Exactly-Once Unless Platform-Guaranteed

Collectors retrying after timeouts create **duplicate SIEM records**; gateway crashes pre-flush create **missing events**. Rely on **`event_id`, `source_id`, sequences/offsets where supported, duplicate detection, and coverage metrics**—never assume automatic exactly-once delivery.

### 21.3. Security Check Fail-Open vs. Logging Fail-Open

These are **two independent decisions**:

- When a **JWT validator/authorization provider** fails, access policies may reject to avoid unverified grants or invoke an explicit fallback.
- When a **log exporter** fails, whether gateways keep serving or halt depends on **audit mandates, regulatory rules, criticality, and risk acceptance**—never one blanket rule.

Log **failure mode, actual behavior, and duration**. Never use "log pipeline down" as an excuse to skip AuthN/ACL checks.

## 22. Cloud, Multi-Region, Serverless, and Managed Services

API gateways run on-prem, on Kubernetes, as managed cloud gateways, or behind cloud CDNs/WAFs—each offering distinct log sources and control scopes.

### 22.1. Deployment Matrix

| Environment | Security Event Sources | Notable Risks |
|---|---|---|
| **Self-hosted Nginx/Envoy** | Access/error logs, auth plugins, filter decisions, sidecars | Inconsistent logging configs; node logs lost on container exit |
| **Kubernetes ingress/API gateway** | Proxy logs, controller audits, policy CRD changes | Pod churn, context propagation, namespace trust |
| **Managed cloud API gateway** | Provider access/execution/audit logs, WAF, IAM | Field names, retention, and coverage vary by tier/service |
| **Multi-region CDN/WAF** | Edge request IDs, WAF actions, geo/POP/region, sampled logs | Clock skew, rule version drift, vendor log lag |
| **Serverless APIs** | Gateway decisions and function logs | Cold starts, invocation IDs, absent backend logs on gateway blocks |
| **VPN/private endpoint APIs** | VPN/IAM logs, private DNS, mTLS, gateway authZ | Harder actor attribution when NAT hides callers |
| **Service mesh** | mTLS identities, policy denials, Envoy logs, spans | Not all services sit inside mesh or enforce strict mTLS |

**Never assume a cloud vendor exports full identity logs or raw details automatically.** Field names, toggles, quotas, and sampling vary by product/version. Consult current vendor docs and note which decisions only the backend knows.

### 22.2. Data Residency and Tenant Isolation

When aggregating multi-region/multi-tenant logs into one SIEM, enforce **cross-region transfer rules, storage policies, PII protections, and log ownership**. A security analyst should not automatically read every tenant's logs just by holding request-ID search rights.

### 22.3. Multi-Region Consistency

New policies often roll out to Region A before Region B. Include **`gateway`/`region`/`config_revision`** on events so SOC separates live attacks from **configuration drift**. Verify parity across IPv4/IPv6, primary/failover, and edge POPs.

## 23. HTTP, gRPC, GraphQL, WebSockets, and Protocol-Specific Security Events

### 23.1. HTTP Status Does Not Always Reflect Application Outcomes

A gateway returning 200 confirms only HTTP-layer success. Backends may return business errors inside payloads, or gateways may return 200 from cache without touching backends. Record **`decision_source`** and application outcomes separately.

### 23.2. gRPC

Many gRPC calls carry HTTP/2 status 200 while actual errors sit in **`grpc-status`** trailers. Separate them in security events:

~~~json
{
  "event_type": "AUTHZ_DENIED",
  "protocol": "grpc",
  "rpc_service": "orders.v1.OrdersService",
  "rpc_method": "CreateOrder",
  "http_status": 200,
  "grpc_status": "PERMISSION_DENIED",
  "decision_source": "gateway_grpc_authz"
}
~~~

This is an **illustrative log design**; never force every gRPC failure to show HTTP 200—gateways blocking at HTTP/TLS layers reject prior to gRPC trailers.

### 23.3. GraphQL

GraphQL uses a single HTTP endpoint like **`POST /graphql`** serving many operations/fields. Grouping solely by HTTP route blinds SOC to per-resolver permissions.

Log **normalized operation names/types**, query complexity/cost, authorization decisions, and resource categories. Avoid logging raw **GraphQL queries/variables** by default since they carry customer IDs, tokens, or sensitive inputs. Persisted queries/operation allowlists shrink both risk and cardinality.

### 23.4. WebSockets and Streaming

On WebSocket upgrades, gateways log a 101 handshake before long-lived sessions run. Security checks occur at **handshake**, per message, or in backends; logging only on connection close hides when privilege violations occurred.

Log **connection/session IDs, authenticated principals, message action categories, policy decisions, close reasons, durations, and sanitized sampling**—never raw payloads by default.

### 23.5. SSE, HTTP/3, and Non-Browser Clients

SSE streams run long responses, and HTTP/3/QUIC multiplexes differently from HTTP/1.1 TCP. Never treat a 5-tuple as a unique request ID. Since non-browser SDKs may omit trace headers, gateways must still mint **trusted request IDs** for full traceability.

## 24. Correlating Gateway, WAF, IdP, Backend, and Firewall Logs

The goal is not cramming everything into one giant record, but maintaining **provable join keys and relationships**.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as Edge / WAF
    participant G as API Gateway
    participant I as Identity Provider
    participant A as Backend
    participant S as SIEM
    C->>E: Request
    E->>G: Request ID R + trusted metadata
    G->>I: Validate/introspect if policy requires
    I-->>G: Identity/validation result
    G->>G: AuthN/Route AuthZ/Rate/WAF decision
    G->>A: Forward R if ALLOW
    A-->>G: App response / business AuthZ
    E-->>S: edge_id ↔ R, final edge outcome
    G-->>S: security event_id + R + policy + final disposition
    I-->>S: token/IdP audit metadata
    A-->>S: R + app event + trace/span
~~~

This traces requests **forwarded to backends**; WAF BLOCK or AuthN DENY stops before backend hops. With offline JWT validation, gateways **skip per-request IdP calls**, so SIEM rules must not demand an IdP event for every valid API request.

### 24.1. Why Not Join Solely by Client IP?

IPs behind **NAT, CDNs, VPNs, or mobile carriers** serve many users, while single users switch IPs between requests. Join primarily on **`request_id`/`trace_id`, verified actor/tenant, exact timestamp, endpoint, and event source**; treat IP as supplemental context.

### 24.2. Correlation Gaps Are Not Always Bugs

- **WAF BLOCK** → missing backend logs is expected.
- **CDN cache HIT** → missing origin requests is normal.
- **Offline JWT verification** → no per-request IdP log.
- **Trace sampling** → missing span does not mean missing request.
- **Ingestion lag/outage** → late/missing events need telemetry health checks.

**Never fabricate dummy backend events** to fill chains; explicitly note missing hops and confidence levels.

## 25. Querying the SIEM to Investigate Security Events

Examples below use a hypothetical **`normalized_api_security_events`** table and conceptual SQL; adapt syntax, timestamps, indexes, IAM, and fields to your log platform. Query only within authorized scope.

### 25.1. Tracing an Event Chain by Request ID

~~~sql
SELECT event_time, ingest_time, event_id, event_type,
       gateway_id, region, security_control,
       request_id, actor_id, decision, final_disposition,
       reason_code, policy_id, policy_version, http_status
FROM normalized_api_security_events
WHERE request_id = 'a9c31d6e5b4c4ed29cbd095a70ab8e11'
ORDER BY event_time, event_id;
~~~

If backend events are absent, inspect **`final_disposition`, `cache_status`, and `upstream_attempt_count`** before assuming log loss.

### 25.2. Counting AuthN Failures by Route and Reason

~~~sql
SELECT route_template, reason_code, gateway_id,
       COUNT(*) AS failure_events
FROM normalized_api_security_events
WHERE event_time >= TIMESTAMP '2026-11-28 09:00:00'
  AND event_time <  TIMESTAMP '2026-11-28 10:00:00'
  AND event_type = 'AUTHN_FAILED'
GROUP BY route_template, reason_code, gateway_id
ORDER BY failure_events DESC;
~~~

**`COUNT(*)` counts events, not unique client requests.** When one request emits multiple events or pipeline retries duplicate rows, deduplicate by `event_id` or count distinct `request_id`.

### 25.3. Separating WAF Matches from Blocks

~~~sql
SELECT rule_id, policy_version, final_disposition,
       COUNT(DISTINCT request_id) AS request_count
FROM normalized_api_security_events
WHERE event_type = 'WAF_RULE_MATCHED'
  AND event_time >= TIMESTAMP '2026-11-28 09:00:00'
GROUP BY rule_id, policy_version, final_disposition
ORDER BY request_count DESC;
~~~

**Never sum per-rule counts to get total requests:** one request can trigger multiple rules. Confirm whether `final_disposition` sits on match events or requires joining gateway decisions.

### 25.4. Checking Policy Changes Before a 403 Spike

~~~sql
SELECT event_time, actor_id, resource_id,
       before_version, after_version, change_id, result
FROM normalized_gateway_admin_audit
WHERE event_type = 'SECURITY_POLICY_CHANGED'
  AND event_time >= TIMESTAMP '2026-11-28 08:00:00'
  AND event_time <  TIMESTAMP '2026-11-28 10:00:00'
ORDER BY event_time;
~~~

Cross-reference data-plane events by **`policy_version + gateway/region + event_time`**; never assume policy edits roll out simultaneously across every POP/gateway node.

### 25.5. Checking Ingestion Lag

~~~sql
SELECT gateway_id, region,
       COUNT(*) AS events_received,
       MAX(ingest_time) AS latest_ingest
FROM normalized_api_security_events
WHERE ingest_time >= TIMESTAMP '2026-11-28 09:00:00'
GROUP BY gateway_id, region;
~~~

This check alone is incomplete: when a **producer stops emitting completely**, zero rows cannot explain why—pair with independent **heartbeats, expected traffic/control events, and exporter health metrics**.

## 26. Detection Engineering: From Events to Evidence-Backed Alerts

Strong detection rules specify:

1. **Concrete objective:** what condition triggers (e.g., sudden token validation spikes, revoked key reuse, unauthorized gateway mode edits)?
2. **Event sources and coverage:** which sources are trusted, and which regions/gateways might be silent?
3. **Grouping key:** verified consumer, tenant, actor, route, or trusted IP depending on behavior.
4. **Baselines/thresholds:** calibrated to valid volume, time of day, workloads, and expectations.
5. **Owned, expiring exclusions:** deployments, health checks, canaries, authorized pentests.
6. **Output:** severity, evidence IDs, time window, triage steps, confidence.
7. **Validation:** replayed against sanitized/lab events to measure precision/recall.

### 26.1. Candidate Detection Hypotheses

| Detection | Primary Data | Benign Explanations to Rule Out |
|---|---|---|
| **401 spike** | `AUTHN_FAILED` by route/consumer/time | Mass token expiry, SDK bugs, clock skew |
| **Unknown JWKS `kid` surge** | `TOKEN_KID_UNKNOWN` + validator health | Unsynced signing key rotation |
| **403 spike** | `AUTHZ_DENIED` by `policy_version`/gateway | New rule deploy, IAM scope edits |
| **WAF `BLOCK` surge** | `final_disposition=BLOCK`, `rule_id`, route | Managed rule update causing false positives |
| **Unusual API key reuse** | Verified consumer, region/device context | Designed multi-region/VPN routing |
| **Rate-limit exceed bursts** | `RATE_LIMIT_EXCEEDED`, quota subject, response | Valid batches, app retries, shared NAT |
| **Scope expansion** | Admin audit changes to allow/mode | Approved changes with expirations |
| **Logging gap** | Heartbeats, expected volume, ingest lag, drops | Collector maintenance/outage or idle routes |
| **mTLS identity mismatch** | `CLIENT_CERT_REJECTED`, trust domain, route | CA migration/trust bundle drift |
| **Export API anomaly** | Verified user/tenant, export counts, classification | Owner-approved periodic reporting |

### 26.2. Normalized Alert Template

~~~json
{
  "alert_id": "alert-1048",
  "detector": "authn_failure_spike",
  "severity": "medium",
  "confidence": "moderate",
  "window_start": "2026-11-28T09:00:00Z",
  "window_end": "2026-11-28T09:05:00Z",
  "source": "api-gateway-security-events",
  "grouping": {
    "route": "/v1/orders",
    "gateway_region": "region-a"
  },
  "reason_distribution": {
    "TOKEN_EXPIRED": 110,
    "TOKEN_SIGNATURE_INVALID": 6
  },
  "policy_version": "jwt-v3",
  "triage_note": "Check token refresh deployment and IdP/JWKS health",
  "sample_event_ids": ["evt-101", "evt-102"]
}
~~~

Numbers here are illustrative. A **`TOKEN_EXPIRED` spike** often reflects a client app bug rather than an attacker. Alerts should state **hypotheses and confidence**, never pre-judging root causes before triage.

## 27. False Positives, False Negatives, and Visibility Limits

### 27.1. False Positives

- Admins enable new WAF rules blocking legitimate customers.
- Old clients send JWTs missing an audience newly enforced by policy.
- Shared NAT causes source-IP rate limits to block an innocent group.
- Batch uploads trigger content-size rejections without malicious intent.
- Routing shifts/failovers skew event volumes across gateway instances.

### 27.2. False Negatives

- Backends expose **direct-to-origin** paths skipping the gateway.
- Security logging disabled on an instance/route, or collectors drop events.
- Gateways log only 5xx while omitting authz denials or admin changes.
- WAF runs in `COUNT` mode while dashboards query only `BLOCK`.
- API abuse hits object-level logic behind the gateway lacking context.
- Trace sampling drops spans while gateway security events exist.

### 27.3. Measure Logging Coverage Explicitly

Avoid claiming "100% full traces" if sampling is active by design. Instead:

- **Critical data-plane security decisions** must achieve committed logging coverage.
- **Control-plane edits** must maintain independent audit trails.
- **Traces and access logs** supplement causal/latency triage under defined sampling policies.
- **Heartbeats/agent metrics** reveal silent producers rather than relying purely on total event counts.

**Fewer `DENY` events never automatically mean a safer system**; traffic may have dropped, rules may be broken, or logging may be dead.

## 28. Policy Pseudocode: Gateway Security Event Logging

Expresses **policy intent**, not runnable configs for Kong, Envoy, Nginx, Apigee, AWS API Gateway, Azure API Management, or other cloud services.

~~~yaml
api_gateway_security_logging:
  schema_version: "1.0"
  owner: "Network Security / API Platform"
  environment: "production"
  trusted_entrypoint:
    generate_or_validate_request_id: true
    ignore_untrusted_client_identity_headers: true
    trusted_proxy_configuration_required: true

  security_events:
    authentication:
      include: ["AUTHN_FAILED", "AUTHN_SUCCEEDED"]
      reasons: ["MISSING", "EXPIRED", "INVALID_SIGNATURE", "BAD_ISS", "BAD_AUD"]
    authorization:
      include: ["AUTHZ_DENIED", "AUTHZ_GRANTED"]
      attach_policy_version: true
    mtls:
      include: ["CLIENT_CERT_REJECTED"]
      log_certificate_metadata_only: true
    waf:
      include: ["WAF_RULE_MATCHED"]
      record_matched_rule_and_final_disposition: true
    throttling:
      include: ["RATE_LIMIT_EXCEEDED"]
      verified_consumer_bucket: true
    schema_validation:
      include: ["REQUEST_SCHEMA_INVALID"]
      store_request_body: false
    control_plane:
      include: ["SECURITY_POLICY_CHANGED", "API_KEY_REVOKED"]
      independent_audit_export: true

  required_context:
    - "event_id"
    - "event_time"
    - "gateway_id"
    - "event_type"
    - "decision"
    - "reason_code"
    - "policy_id"
    - "policy_version"
  optional_context:
    - "request_id"
    - "trace_id"
    - "verified_actor_id"
    - "verified_tenant_id"
    - "trusted_client_ip"
    - "route_template"
    - "http_status"

  privacy:
    allow_request_body_logging: false
    forbid_authorization_header: true
    forbid_cookie_and_api_key: true
    forbid_raw_jwt_and_refresh_token: true
    sanitize_untrusted_fields: true
    redact_before_export: true

  delivery:
    encrypted_authenticated_transport: true
    buffer_with_bounded_retention: true
    deduplicate_by_event_id_when_possible: true
    monitor_drops_and_ingestion_lag: true
    destination: "approved-security-telemetry-store"

  governance:
    access_control: "role-and-tenant-scoped"
    auditable_policy_changes: true
    retention: "approved-by-data-governance"
    negative_security_tests_required: true
    rollback_plan_required: true
~~~

**Never copy pseudocode directly to production.** Platforms differ in field names, logging granularity, pre-TLS visibility, and overhead. Map carefully to your **vendor/version**, verify raw outputs, sanitize fields, and benchmark performance.

## 29. Dashboards and SLO Indicators for Security Logging

Good dashboards show **whether the gateway protects accurately**, **whether valid users suffer collateral impact**, and **whether pipelines collect complete evidence**.

### 29.1. Recommended Panel Groups

| Group | Suggested Metrics | Interpretation Guidance |
|---|---|---|
| **AuthN** | `AUTHN_FAILED`/s by reason, route, region | Compare to baseline; expired-token surges often trace to SDK bugs |
| **AuthZ** | `AUTHZ_DENIED`/request by policy/role | Post-deploy spikes often signal misconfiguration |
| **WAF** | Rule matches, final `BLOCK`/`CHALLENGE`/`COUNT` | Never confuse rule matches with blocked requests |
| **Rate limiting** | Throttle counts, 429 rates, bucket utilization | Separate bot abuse from under-sized quotas |
| **TLS/mTLS** | Invalid client certs, unknown CAs, handshake failure rates | Watch cert rotations and trust-store updates |
| **Config audit** | Security policy edits by actor/route/change window | Alert on unapproved changes |
| **Availability** | Gateway 5xx, auth dependency failures, p95/p99 latency | Security controls must not cause unexpected outages |
| **Logging health** | Ingestion lag, parser rejects, queue depth, drops | Zero events can signal blind telemetry |
| **Identity coverage** | % decisions carrying `verified_actor`/consumer when expected | Valid anonymous events still precede AuthN |
| **Correlation coverage** | % eligible requests carrying request ID, policy ID, source | TLS handshakes lack HTTP request IDs |

### 29.2. Error Rates Need Accurate Denominators

Compute **WAF `BLOCK` rate** over **actual WAF-evaluated requests** in the window—never divide by total **rule match events** when one request matches multiple rules. For 401 rates, use **gateway final responses**, not raw auth-check retries. Document metric definitions directly on dashboards.

### 29.3. Never Put `request_id`/`user_id` into Metric Labels

**`request_id`, `trace_id`, raw URLs, user IDs, token IDs, and unbounded client IPs** explode Prometheus/monitoring cardinality. Restrict metric labels to **service, route template, region, `event_type`, `reason_code`, status class, and policy family**; look up exact IDs in RBAC-protected logs/traces.

### 29.4. Counting Across Multiple Instances

Multi-instance gateways log across hops and retries. Never sum raw event counts across layers and call it "client requests." Measure total requests at **designated ingress points** or deduplicate explicitly.

## 30. Safe Diagnostics and Verifying API Gateway Logs

Operations below target **organization-owned endpoints and logs**, never external addresses or unapproved targets. Never brute-force, spam rate limits, or probe WAF bypasses on production.

### 30.1. Reading Response Metadata

~~~bash
# Check HTTPS response on an authorized test endpoint.
# Replace hostname/path with test-plan assets.
curl --silent --show-error --head \
  https://api.example.com/health

# View response headers and status code without sending credentials.
curl --silent --show-error --output /dev/null \
  --dump-header - https://api.example.com/health
~~~

**Note:** an `X-Request-ID` response header helps users report tickets, yet **does not prove security events logged or backends executed**. Confirm directly inside SIEM/gateway logs under proper permissions.

### 30.2. Inspecting Sanitized JSON Logs

~~~bash
# File below is an approved, redacted security event export.
# Never generate or export logs holding tokens/cookies for this exercise.
jq -c 'select(.event_type == "AUTHZ_DENIED") |
  {event_time, event_id, request_id, reason_code,
   policy_id, gateway_id, final_disposition}' \
  sanitized-api-security-events.jsonl
~~~

This is a **read-only command** on an authorized JSON Lines file that alters no policies. Adjust parsers for other formats; treat malformed JSONL rows as **parse errors** rather than dropping them silently.

### 30.3. Kubernetes or Managed Gateways

Never assume reading raw Pod stdout suffices: gateways often stream **decision events** to dedicated audit exporters. In clusters, separate **application logs, ingress proxy logs, policy CRD/audit events, and service-mesh deny logs**. Use least-privilege read-only RBAC; never widen service accounts or turn on cluster-wide debug payload logging just to resolve one ticket.

### 30.4. Minimum Evidence for Any Decision

An "API returned 403" case needs **gateway final status, `decision_source`, security event ID, policy/rule ID, request ID, timestamp, verified auth context, `upstream_attempt_count`, and backend status if forwarded**. When items are absent, state **insufficient evidence** rather than guessing between WAF and backend denials.

## 31. Security Event Logging Deployment Runbook

### Step 1 — Inventory and Threat Model

Map gateways, CDNs/WAFs, backends, IdPs, rate limiters, mTLS terminators, cloud regions, log exporters, SIEM stores, VPN/private endpoints, and public/private routes. Identify network boundaries and **direct-to-origin paths** capable of bypassing the gateway.

### Step 2 — Classify Events to Capture

Select AuthN/AuthZ, JWT/mTLS/API key, WAF, quota, schema validation, gateway fail-open/closed, and control-plane events. For each event, define **owner, impact, criticality, retention, and required investigative fields**.

### Step 3 — Design Schemas and Trust Boundaries

Define **`event_id`/`request_id`/`trace_id`**, client IP provenance, identity/tenant scope, policy IDs, reason codes, event vs. ingest timestamps, and schema versions. Enforce `null` defaults for pre-auth/unverified stages; never populate verified actors from unverified tokens.

### Step 4 — Secure Data and Transport

Implement **pre-export redaction**, encrypted/authenticated collector transport, collector IAM, role-based RBAC, retention, residency, immutable archives where mandated, and query audits. Never enable raw request/response body logging in production by default.

### Step 5 — Instrument and Test in Staging

Test allowed calls, missing tokens, lab-expired tokens, missing scopes, WAF `COUNT`/`BLOCK`, tight test rate limits, mTLS mismatches, simulated JWKS outages, and admin policy edits. Verify **event types, decision sources, reasons, HTTP statuses, and upstream/no-upstream flags**.

### Step 6 — Wire SIEM and Measure Loss

Normalize field mappings, deduplication, event/ingest time handling, parse-error tracking, drop counters, and producer heartbeats. Build canned queries by `request_id`, `reason_code`, `policy_version`, and verify analyst/tenant RBAC isolation.

### Step 7 — Canary and Rollout with Rollback

Enable per service/region/route. Monitor gateway p95/p99 latency, collector CPU, disk/buffers, event volume, ingest lag, auth availability, and user impact. If logging degrades service, roll back logging per change plan while **keeping AuthN/AuthZ/WAF enforcement active**.

### Step 8 — Regression and Periodic Audits

Re-verify after changing JWT issuers/JWKS, WAF rules, quotas, gateway/plugin versions, DNS/TLS, ingresses, cloud regions, failovers, or authorization layers. Audit log access, retention, and config changes periodically.

~~~mermaid
flowchart TD
    A[Inventory entrypoints + policy owners] --> B[Event taxonomy + schema]
    B --> C[Trusted identity + redact secrets]
    C --> D[Instrument gateway/WAF/IdP/audit]
    D --> E[Exporter + collector + SIEM + health]
    E --> F[Staging allow/deny/config tests]
    F --> G{Event correct, privacy clean, no pipeline loss?}
    G -- No --> H[Fix schema/headers/exporter; retry tests]
    H --> D
    G -- Yes --> I[Canary production rollout]
    I --> J[Dashboards, alerts, regression, audit]
~~~

## 32. Runbook for Investigating 401/403/429 Spikes

### Phase 1 — Scope Impact

1. Record **incident ID, event window, timezone, gateway/region, route, tenant/consumer grouping, recent changes**.
2. Split **401 (AuthN), 403 (AuthZ/WAF/app), and 429 (rate/quota)** by **`decision_source`** instead of lumping them as "client errors."
3. Measure **total requests, success rate, p95/p99 latency, downstream SLIs**, and affected legitimate users.
4. Check **logging pipeline health**, since concurrent log drops distort ratios.

### Phase 2 — Separate System Faults from Suspicious Activity

| Signal | Check First |
|---|---|
| `TOKEN_EXPIRED` rises across clients | Token-refresh SDKs, IdP availability, client clocks |
| `INVALID_SIGNATURE` or `UNKNOWN_KID` spikes | JWKS rotation, cache freshness, issuer config |
| `AUTHZ_DENIED` post-deploy | Scope/role policies, gateway version, backend AuthZ |
| WAF `BLOCK` jumps after rule update | Managed/custom rule edits, endpoint false positives |
| `429` spikes after campaign/batch job | Quota budgets, bursts, shared NAT, retry policies |
| mTLS failures in one region | CA/trust bundle rotation, cert expiry, SNI/hostnames |
| Single client/consumer denied | Consumer permissions, compromised credentials, client bugs |

Never declare an "attack" from one threshold spike alone. Correlate **multiple sources**: gateway events, WAF actions, control-plane edits, IdP/JWKS health, firewall flows, and authorized app logs.

### Phase 3 — Appropriate Mitigation

- If **compromised keys/identities or clear abuse** appear, coordinate with IAM/SOC to **revoke/rotate credentials, scope down consumers, tune quotas, or apply narrow rules** per approval.
- If caused by **bad policy deployment**, roll back the exact version or apply a narrow, owned, time-bounded exception.
- If **IdP/JWKS outage**, restore sources/caching/reachability—never disable JWT signature verification just to return 200s.
- If rate limits block legitimate users, adjust keys/budgets by **verified identity and real load**—never trust client-sent XFF.
- Never turn on **`ALLOW_ALL`**, disable the whole WAF, or log raw bearer tokens to debug.

### Phase 4 — Verify and Post-Incident Review

Test both **valid requests succeeding** and **unauthorized requests failing**; reconcile decision sources, log coverage, end-user SLIs, and cross-region drift. Update detections, owners, regression matrices, and explicitly list **ruled-out hypotheses**.

## 33. Runbook When Security Events Stop Reaching SIEM

### Scenario

`AUTHN_FAILED` drops near zero while total traffic and CDN 401s stay normal. This likely indicates **telemetry loss**, not disappearing security errors.

### Step 1 — Separate Absent Requests from Absent Logs

Compare **trusted ingress request counts**, gateway HTTP statuses, exporter heartbeats, collector metrics, and last-ingest timestamps per **gateway ID/region/route** to see if events emit locally yet fail to land in storage.

### Step 2 — Check Pipeline Health

Inspect agent processes, buffer/queue depths, disk quotas, exporter–collector network/TLS, service-account IAM, schema parse errors, and SIEM quotas. Never copy raw logs holding PII/credentials into ad-hoc external systems.

### Step 3 — Recover Proportionately

- If collectors broke, restore consumers/queues and replay **within retention bounds**.
- If gateway logging configs changed, inspect admin audits and revert unauthorized edits.
- If parsers reject new schemas, fix mappings while preserving redacted raw buffers and rerun regressions.
- If events are unrecoverably lost, document the **exact time/scope data gap** in incidents and qualify traffic conclusions over that window.
- Never weaken **AuthN/AuthZ enforcement** just to restore telemetry.

### Step 4 — Verify and Harden

Trigger an **authorized canary security decision** (e.g., tokenless test request to a test route) and trace **`event_id` from gateway into SIEM**. Add independent heartbeats, ingest-lag alerts, buffer bounds, and alerts whenever audit logging shuts off.

## 34. Practical Scenarios

### Scenario A — Invalid-Signature JWT Logs Spoofed Subject

**Symptom:** security logs show subject `"admin"` pulled from a JWT payload even though validation failed.

**Issue:** unverified claims leaked into **`verified_actor_id`**, corrupting attribution and distorting detections/rate limits.

**Fix:** populate `actor_id` only post-validation; mark failed tokens **`unknown`/unverified** or omit claims. Fix validation mapping without logging raw JWTs as a workaround.

### Scenario B — WAF Reports Thousands of Events Yet Users Aren't Blocked

**Symptom:** dashboards show heavy rule matches while support gets zero 403 tickets.

**Explanation:** WAF is in **`COUNT`/monitor mode**, or rule matches aren't final blocks. Count `matched_rule` vs. `blocked_requests` separately; never claim an attack was blocked based solely on match events.

### Scenario C — Legitimate Users Hit 429 Behind Carrier NAT

**Symptom:** hundreds of mobile users share one public IP and trigger IP-bucket throttling.

**Fix:** for authenticated callers, bucket by **verified user/consumer/tenant**, keeping anonymous limits on trusted IPs. Never trust client-sent XFF to split buckets.

### Scenario D — Region-Wide 401 Spike After JWKS Rotation

**Symptom:** valid clients suddenly hit `TOKEN_KID_UNKNOWN` right when the IdP rotates signing keys.

**Explanation:** key distribution/JWKS cache lag, not necessarily an attack. Keep strict validation enabled, fix refresh/caching per platform guidance, and verify both valid and invalid tokens before closing.

### Scenario E — Gateway Emits 403; Backend Shows Zero Logs

**Symptom:** app team cannot find the request ID in app logs.

**Explanation:** gateway rejected **`AUTHZ_DENIED`** pre-upstream. Confirm `request_id`, policy, 403, `upstream_attempts=0`, and gateway logs; missing backend logs are normal here.

### Scenario F — Backend Emits 403 After Gateway AuthN Succeeded

**Symptom:** gateway logs `AUTHN_SUCCEEDED`, while the app returns 403 when a user opens another tenant's data.

**Explanation:** proper **backend object-level authorization**. The gateway must not label this as a gateway `AUTHZ_DENIED` for a rule it didn't run. Link gateway and app audit events via correlation IDs rather than loosening tenant access at the gateway.

### Scenario G — Control Plane Disables Security Logging

**Symptom:** deny logs plunge on one gateway node right after an IAM edit.

**Risk:** blinded visibility or intentional tampering. Inspect **admin audits, exporter heartbeats, config diffs, IAM rights**, and ingress rates instead of assuming bad requests stopped.

### Scenario H — SIEM Merges Unrelated Events Into One Request

**Symptom:** a client sends a static `X-Request-ID`, and the gateway trusts it blindly, grouping thousands of requests into one transaction.

**Fix:** generate/validate request IDs at trusted ingress boundaries and limit trusted sources. Client-sent traces/IDs are **non-authoritative context**.

### Scenario I — One Security Event Appears Twice

**Symptom:** alert counts double after pipeline queue retries.

**Explanation:** collector replayed the batch after timeouts. Deduplicate by **`event_id + producer/source ID`** instead of treating raw ingested rows as unique requests.

### Scenario J — Valid mTLS Client Should Not Call Production API

**Symptom:** a staging workload holds a valid cert from a shared trust bundle and the gateway passes it to production APIs.

**Risk:** gateway checked only chain trust without verifying **exact SPIFFE/service identity, environment, or allowlist**. Tighten AuthZ policies and trust-domain boundaries; log `VALID_CERT_BUT_UNAUTHORIZED_IDENTITY` per taxonomy.

### Scenario K — Gateway 502 Reported as WAF Block

**Symptom:** incident dashboards lump all non-2xx responses into security denials.

**Explanation:** 502 means the gateway failed reaching upstream, not a WAF block. Separate **`status_source`, `upstream_error`, and `WAF final_disposition`** in queries to isolate availability faults from security blocks.

### Scenario L — GraphQL 200 Masks Permission Denials

**Symptom:** GraphQL returns HTTP 200 containing field-level permission errors while gateway dashboards report 100% success.

**Explanation:** HTTP transport status hides resolver rejections. Backends must emit PII-safe **operation/field-level security events** correlated to the gateway via `request_id`/`trace_id`.

## 35. Security Event Logging Test Matrix

**Test only on authorized systems and test accounts.** Never scan live third-party routes, brute-force tokens, self-inflict DDoS, or alter production policies outside change approvals.

| ID | Scenario | Expected Result | Evidence |
|---|---|---|---|
| **T-01** | Valid authenticated request | Accurate AuthN/route decision and success log | Gateway event, backend log |
| **T-02** | Test route missing credential | `AUTHN_FAILED` or policy challenge | Reason, status, `upstream=0` |
| **T-03** | Lab-expired test token | `TOKEN_EXPIRED`; raw token omitted | JWT validator event |
| **T-04** | Lab token with bad signature | `SIGNATURE_INVALID`; actor unverified | Security log, validator |
| **T-05** | Token with wrong issuer/audience | Policy-compliant `DENY` | Policy/reason, zero upstream calls |
| **T-06** | Authenticated consumer missing scope | `AUTHZ_DENIED` on exact route | Reason, `policy_version` |
| **T-07** | App object-level denial | Backend event; never mislabeled as gateway denial | Request ID, app audit |
| **T-08** | Revoked test API key | `API_KEY_REJECTED`; secret omitted | Key reference, event |
| **T-09** | Valid mTLS test client | Verified peer identity and allowed role | TLS/gateway + backend |
| **T-10** | mTLS test client with wrong trust/identity | `CLIENT_CERT_REJECTED` at handshake/auth stage | Cert validation metadata |
| **T-11** | TLS handshake fails pre-HTTP | Event lacks fabricated route/user/request ID | TLS event schema |
| **T-12** | WAF `COUNT` mode in lab | Rule matches without reporting `BLOCK` disposition | Matched/action fields |
| **T-13** | WAF `BLOCK` on test rule | Gateway/WAF logs final `BLOCK`; backend log unneeded | Rule/event/request IDs |
| **T-14** | WAF `CHALLENGE` flow test | Challenge logged distinctly from final block | WAF state events |
| **T-15** | Low test rate-limit bucket | 429 + verified subject + rule | Counter event, status |
| **T-16** | Multiple users behind lab NAT | Distinct actors; accurate bucket policy | Trusted identity/IP logs |
| **T-17** | Client sends fake `X-Forwarded-For` | Cannot spoof `trusted_client_ip` | Peer/proxy trust checks |
| **T-18** | Client sends fake `X-Request-ID` | Trusted ingress overwrites/validates cleanly | Edge/backend request IDs |
| **T-19** | Header with control characters in lab | Safe parsing; zero log injection | Structured logs/validator |
| **T-20** | Request with test markers in query/cookie | Tokens/cookies/sensitive queries excluded | Redaction audit |
| **T-21** | Failed AuthN event | Unverified claims never written as `actor_verified` | Schema/identity fields |
| **T-22** | WAF rule edited in staging | Control-plane audit + `policy_version` logged | Change log and traffic test |
| **T-23** | Simulated key rotation | Admin audit event emitted without leaking key | Key lifecycle audit |
| **T-24** | IdP/JWKS timeout in lab | Dependency outage event and explicit fail behavior | Auth service metrics |
| **T-25** | CDN cache `HIT` | No backend log demanded when origin skipped | Edge/cache logs |
| **T-26** | Backend 403 after gateway `ALLOW` | Both decisions carry accurate `decision_source` | Correlated trace/logs |
| **T-27** | Gateway 502/504 from upstream | Not misclassified as WAF block | Status source, upstream |
| **T-28** | GraphQL application denial | Backend emits resolver security event | Operation/trace, authz |
| **T-29** | gRPC `PERMISSION_DENIED` | Records `grpc_status`, not just HTTP 200 | Gateway/gRPC metadata |
| **T-30** | WebSocket/streaming test | Lifecycle and per-action decisions logged | Connection ID/status |
| **T-31** | Simulated collector lag/outage | Detects lag/drops and replays/dedups if supported | Pipeline metrics |
| **T-32** | Exporter logging disabled in lab | Alerts on config drift/heartbeat gap | Control-plane audit |
| **T-33** | Multi-region config rollout | Logs carry `gateway`/`region`/`policy_version` | Cross-region comparison |
| **T-34** | Request retries/fan-out | Event/request/attempt IDs avoid double counting | Correlation graph |
| **T-35** | Analyst queries another tenant's request ID | RBAC/tenant scope blocks unauthorized log view | Access audit |
| **T-36** | SIEM ingests duplicate event | Deduplication prevents doubled alerts | `event_id`/source |
| **T-37** | Security metrics by route/`event_type` | No random IDs in metric labels | Cardinality report |
| **T-38** | Post-test policy rollback | Valid `ALLOW` and invalid `DENY` hold | Positive/negative regressions |

### 35.1. Every Test Must Verify Both Behavior and Evidence

Getting 401 without a token is **insufficient** if security logs emit `AUTHN_SUCCEEDED` or store raw `Authorization`. Conversely, logging `AUTHZ_DENIED` while the backend still serves data is a **critical mismatch**. Always reconcile final policy decision, HTTP status, data path, and log output together.

### 35.2. Never Disable Security to Make Tests Pass

When a negative test fails, never **turn off certificate verification, skip JWT signature checks, open any/any routes, or disable the WAF** to turn tests green. Fix the schema, ingress header handling, policy engine, trust config, exporter, or app authorization.

## 36. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| **"Every HTTP access log is a security event."** | Access logs and security decision/audit logs serve distinct purposes. |
| **"Every 403 is blocked by the API gateway."** | Could be WAF, gateway AuthZ, or backend object-level authorization. |
| **"A WAF rule match means the request was blocked."** | Could be `COUNT`/`CHALLENGE`; check `final_disposition`. |
| **"Invalid-signature JWTs still yield a trusted subject."** | Unverified claims must never populate verified identities. |
| **"A 401 spike means attackers are attacking."** | Could be expired tokens, SDK bugs, JWKS rotation, or clock drift. |
| **"API keys are user identities."** | API keys usually identify consumers/clients; user AuthZ is separate. |
| **"Valid mTLS cert lets a client call any service."** | Must verify exact identity, trust domain, and route/API authorization. |
| **"Leftmost XFF is always the true client IP."** | Clients can spoof XFF; use trusted proxy chains. |
| **"Knowing a Request ID authorizes viewing its logs."** | Request IDs are correlation metadata, not access credentials. |
| **"One event ID equals one request."** | One request can emit many events; pipeline retries also duplicate records. |
| **"Missing backend logs indicate a logging bug."** | WAF `BLOCK`, gateway denials, and cache `HIT`s never hit backends. |
| **"Every API gateway sees BOLA."** | Object-level authorization generally requires backend business context. |
| **"HTTP 200 in gRPC means success."** | Inspect `grpc-status` on gRPC exchanges. |
| **"JSON logs are immune to log injection."** | Still require escaping, bounds, and sanitization on untrusted input. |
| **"Logging full payloads makes systems safer."** | Raw tokens/bodies create major exposure risks; log minimal metadata. |
| **"Hashed tokens are always safe to log."** | Plain hashes can be guessed/linked; require risk review and keyed protections. |
| **"Zero events in SIEM means zero requests."** | Log loss, sampling, caching, or upstream blocks can leave blind spots. |
| **"Signed logs prove forwarded IPs are real."** | Record integrity never verifies untrusted client-sent fields. |
| **"Every policy change carries a request ID."** | Control-plane edits do not necessarily tie to data-plane HTTP requests. |
| **"Security event logs replace firewalls/WAF/AuthZ."** | Logging observes and supports investigations; enforcement requires active policies. |

## 37. Production Deployment Checklist

- [ ] Inventory API gateways, CDN/WAFs, IdPs, service meshes, backends, regions, and network boundaries.
- [ ] Distinguish **data-plane security decisions** from **access logs and control-plane audit logs**.
- [ ] Taxonomy covers AuthN, AuthZ, JWT, API keys, mTLS, WAF, rate limits, schema checks, and policy changes.
- [ ] Every event includes **`event_id`, timestamp, `event_type`, `decision`, `source`, `reason_code`, `policy_id`/`version`** where applicable.
- [ ] Explicit `null` rules for pre-HTTP handshake or pre-identity-verification failures.
- [ ] Never promote unverified JWT claims into trusted `actor_id`/`tenant_id`.
- [ ] Never authorize from raw `X-Forwarded-For`, `X-Request-ID`, `traceparent`, or `baggage`.
- [ ] Trusted ingress establishes/protects client IPs, request IDs, and source trust per architecture.
- [ ] Log **rule match/action/final disposition** separately; never count `COUNT` hits as blocks.
- [ ] Separate 401, 403, 429, 502/504, and HTTP vs. gRPC statuses by `decision_source`.
- [ ] Account for gateway pre-upstream denials rather than expecting backend logs on every request.
- [ ] Backends emit object-level/tenant authorization logs linked via request/trace IDs.
- [ ] Govern API key lifecycles and IAM/MFA; log key aliases, never secret values.
- [ ] mTLS verifies chains, identities, trust domains, and policy authorization.
- [ ] Emit events when auth providers/JWKS/cert validators/rate limiters fail, with documented fail modes.
- [ ] Standardize **schema versions, reason codes, event/ingest timestamps, and route templates**.
- [ ] Exclude `Authorization`, `Cookie`, raw JWTs, refresh tokens, private keys, and default bodies.
- [ ] Redact pre-export; escape and bound logged inputs against log injection.
- [ ] Protect log transport with TLS/mTLS/IAM, RBAC, retention, and log-query audits.
- [ ] Use tamper-resistant/immutable storage where compliance/incident policies mandate.
- [ ] Track log pipeline heartbeats, ingest lag, drops, parse errors, replays, and dedup metrics.
- [ ] Control-plane audits record who changed WAF/ACL/JWKS/quotas/logging with secret-free before/after versions.
- [ ] Dashboards separate matched WAF rules from final blocks using accurate denominators.
- [ ] Metrics never attach `request_id`/`trace_id`/`user_id` to high-cardinality labels.
- [ ] Alerts incorporate baselines, business context, false-positive handling, and evidence refs.
- [ ] Verify log schemas, policies, and access controls across regions, IPv4/IPv6, and failovers.
- [ ] Test 401/403/429, WAF count/block, gateway timeouts, mTLS, gRPC, GraphQL, and async flows.
- [ ] Negative tests cover header spoofing, secret redaction, and cross-tenant log access.
- [ ] Maintain runbooks for deny spikes and log exporter/collector outages.
- [ ] Every change carries owner, approval, test plan, canary, rollback, and regressions.
- [ ] Use only authorized data and endpoints during exercises—never probe customer traffic.

## 38. Self-Check Questions

**1. How do security event logs differ from access logs?**  
Security events capture a specific security check/condition/control and its decision; access logs record HTTP request/response handling at a layer. They can share a request ID yet never replace each other.

**2. Why must the API gateway emit events when WAF BLOCK rejects a request?**  
Because the request never reaches the backend; logging only in the app leaves SOC blind to blocked attempts. Events need request ID, WAF rule/action/final disposition, and policy version.

**3. May the subject from an invalid-signature JWT be logged as the verified user?**  
No. Unverified claims are untrusted input that can be forged and corrupt attribution.

**4. If AuthN succeeds yet the backend returns 403, did the gateway fail?**  
Not necessarily. The gateway may have authenticated properly while the backend enforced object/tenant business authorization.

**5. Why isn't a WAF rule match always a block?**  
Rules may run in `COUNT`/monitor mode or combine across evaluations; check `final_disposition`.

**6. How many security events can one request generate?**  
Multiple: token validated, scope denied, rate limit evaluated, WAF matched, or gateway final disposition. Event IDs differ from request IDs.

**7. Should you always take the leftmost `X-Forwarded-For` entry as the real client?**  
Not by default. Rely on trusted proxy chains and verified network peers; otherwise Internet clients can spoof sources.

**8. When can IP-based rate-limit logs mislead?**  
When multiple users share NAT/CGNAT or reverse proxies into one bucket; evaluate verified consumer/user identities and false-positive impacts.

**9. Why aren't 429 logs automatic proof of DDoS?**  
429s can stem from tight quotas, valid batches, SDK retry bugs, or legitimate surges. Check baselines and upstream/network context.

**10. Why do valid mTLS certificates still need authorization?**  
Certificates prove peer identity under trust policy, without granting rights to call every route/API or read arbitrary data.

**11. Does a TLS handshake error always carry an HTTP request ID?**  
No. TLS rejections happen before HTTP requests, routes, or actor contexts exist.

**12. Why avoid logging raw tokens even for deduplication?**  
Tokens are replayable bearer credentials and often hold PII; log leaks enable hijacking. Use validation results, reasons, and non-sensitive metadata.

**13. When SIEM shows zero `AUTHN_FAILED` logs, what should you check?**  
Check request volume, gateway emitters, config audits, exporter heartbeats, queues, drops, parsers, and ingest lag before assuming errors vanished.

**14. Why separate `event_time` and `ingest_time`?**  
Because logs arrive late through buffers/retries; ingestion order does not always mirror security decision timing.

**15. Why keep `request_id` out of Prometheus labels?**  
Near-unique identifiers create extreme cardinality and overload storage/memory; use route templates, reasons, and status classes as labels.

**16. When expired-token events spike, what benign causes should you check besides attackers?**  
SDK token refresh bugs, IdP/JWKS issues, clock skew, policy edits, recent client releases, and user impact.

**17. What decisions need auditing outside request logs?**  
Changes to AuthN/AuthZ, issuers/JWKS/trust bundles, WAF modes, quotas, API keys, logging configs, and admin privileges.

**18. What must testing a logging system verify?**  
Real behavior (`ALLOW`/`DENY`), accurate event types/reasons, final statuses, event/request IDs, zero leaked secrets, complete pipeline delivery, and RBAC-protected log queries.

## 39. References

- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): designing security logs, fields, exclusions, injection prevention, and access control.
- [OWASP API Security Top 10 — 2023](https://owasp.org/API-Security/editions/2023/en/0x00-header/): API risk categories including BOLA, broken authentication, BFLA, and unrestricted resource consumption.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): securing REST APIs, authentication, tokens, inputs, and services.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny-by-default authorization, per-request checks, and object-level permissions.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP status codes, methods, and protocol semantics.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): HTTP `429 Too Many Requests`.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer tokens and error/challenge models.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): risks and best practices for verifying/using JWTs.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): `Forwarded` header and proxy chains.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent`, `tracestate`, and distinguishing trace/span IDs.
- [W3C Baggage](https://www.w3.org/TR/baggage/): request-propagated metadata and security boundaries.
- [OpenTelemetry — Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/): log event models and trace correlation.
- [OpenTelemetry — Documentation](https://opentelemetry.io/docs/): logs, traces, metrics, and context propagation.
- [NIST SP 800-92 — Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final): security log governance, analysis, retention, and evidence protection.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): identity-based AuthN/AuthZ without implicit trust in network location.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): audit, access control, monitoring, and data-protection control families.
- [gRPC — Status Codes](https://grpc.github.io/grpc/core/md_doc_statuscodes): gRPC-specific statuses distinct from HTTP transport statuses.

**Key Takeaway:** API gateway security event logging is valuable only when every record accurately reflects **the event, enforcement point, verified identity, policy/rule, reason, and final disposition**, bound with proper **event/request/trace IDs**, trustworthy timestamps, and verified provenance. Always separate **pre-backend rejections** from application denials, **rule matches** from **final `BLOCK`s**, **successful AuthN** from **proper AuthZ**, and **security incidents** from **config or availability faults**. Keep logs structured, free of leaked credentials/PII, protect pipelines, audit the control plane, and combine **WAF, IAM, TLS/mTLS, firewalls/segmentation, SIEM/OpenTelemetry, and negative testing** for genuine monitoring and response capability.
