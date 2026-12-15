# Bot and Automation Control in Web Application Firewalls (WAF)

An e-commerce website must serve human customers, search engines, monitoring systems, and API integration partners. At the same time, it may receive thousands of automated requests attempting credential stuffing, excessive scraping, spam account creation, or resource exhaustion. The challenge is not **blocking every bot**, but **distinguishing authorized automation from abusive behavior** and applying proportional controls without degrading legitimate user experiences.

That is the goal of **bot and automation control** in the **Web application firewall** chapter of the **SECURITY_NETWORK_SECURITY** module. This lesson connects the HTTP/API-layer WAF with authentication, network segmentation, firewalls, traffic management, IDS/IPS, DNS, cloud infrastructure, and intrusion monitoring. The emphasis is on designing verifiable policies, recognizing the limits of individual signals, and avoiding assuming that a bot score or a CAPTCHA completely protects the application.

## 1. What Are Bots, Automation, and Automated Abuse?

A **bot** is software that sends requests or interacts with a service automatically. **Automation** refers to performing tasks programmatically and does not inherently imply malice. What must be evaluated are the **authorization, purpose, method, frequency, and impact** of that activity on resources.

| Activity Group | Example | Handling Direction |
|---|---|---|
| **Authorized public bots** | Search-engine crawlers, feed readers obeying policy | Identify with evidence, grant appropriate access scope, monitor load |
| **Contracted automation** | Partner order-sync APIs, webhook systems | Authenticate via API keys/OAuth/mTLS where fitting, enforce quotas and audit history |
| **Internal automation** | Health checks, synthetic monitoring, scheduled tests, CI/CD jobs | Dedicated identity, least privilege, avoid colliding with real users |
| **Login/account abuse** | Automated password guessing, leaked credential replay, fake account signups | Account- and context-based controls, MFA, anomaly detection |
| **Content/business abuse** | Excessive scraping, inventory hoarding, manipulating reservation workflows | Subject-based quotas, transaction controls, business verification |
| **Resource abuse** | Flooding CPU/DB-heavy requests or exhausting quotas | Rate limits, concurrency caps, caches/queues, upstream protection |

Seeing that a request came from a script **is insufficient to conclude a policy violation**. Consider legitimate authorization and business context. Conversely, a real browser or valid logged-in session can still be used for abuse.

### 1.1. How Does a WAF Differ from Network Firewalls and Anti-DDoS Systems?

| Component | Typical Signals / Enforcement Point | Primary Role |
|---|---|---|
| **L3/L4 Firewall** | IP, port, protocol, zone, session state | Restricts connection paths between networks/services |
| **L7 WAF** | HTTP method, URI, headers, cookies, inspectable body, request context | Filters web requests and enforces HTTP/API policies |
| **Bot management** | Frequency, behavior, client signals, identity, risk indicators | Classifies and regulates automation, often integrated with WAF/CDN |
| **DDoS protection** | Bandwidth, packet/connection rates, distributed volume, capacity | Absorbs overload impacts across layers |
| **API gateway** | Routes, identity, API keys, quotas, schemas, access rights depending on solution | Governs API contracts and accessibility |
| **Application/IdP** | Accounts, sessions, MFA, business permissions, transactions | Decides who may perform what actions and protects data |

Capabilities overlap across layers; never assume every WAF supports device fingerprinting, API governance, or L3/L4 DDoS mitigation. A WAF sees HTTPS contents when placed at an **authorized TLS termination/decryption point**; it cannot automatically inspect TLS pass-through connections.

## 2. Threat Scenarios to Recognize

| Scenario | Common Target | Indicative Signals | Controls Outside the WAF |
|---|---|---|---|
| **Credential stuffing** | Using leaked credentials to access accounts | Distributed login failures, anomalous access patterns | MFA, leaked-password checks, account-takeover detection |
| **Password guessing** | Guessing passwords on one or more accounts | High failure rates, many account/source variations | Per-account and per-source rate limits, brute-force defenses |
| **Account enumeration** | Inferring which accounts exist | Response/timing differences, repeated email checks | Neutral messages, minimizing oracle differences |
| **Fake account creation** | Creating bulk spam accounts or dummy resources | Registration spikes, repetitive behavioral patterns | Registration verification, quotas, business anti-abuse |
| **Excessive scraping** | Harvesting data or draining system capacity | Broad product page sweeps, abnormal traversal order | Usage terms, data authorization, catalog limits |
| **Inventory hoarding / scalping** | Holding or buying abnormal quantities | Repeated holds with low checkout completion | Per-user quotas and ordering rules |
| **Card testing** | Probing validity of payment details | Sequences of small/failed transactions | PSP fraud controls, tokenization, business rules |
| **L7 resource exhaustion** | Draining CPU, workers, DB connections, or quotas | Rising traffic to heavy endpoints, rising latency | Quotas/concurrency, caching, timeouts, autoscaling, DB protection |

Indicators are merely **clues for investigation**, never standalone proof of intent or identity. Many requests from one IP could come from an office behind NAT, while a distributed attack can stay low-rate per source across many IPs.

## 3. Automation Control Architecture

Consider an application with a CDN/WAF ahead of an API gateway and backend services:

~~~mermaid
flowchart LR
    subgraph OUT["External traffic sources"]
        U["Browser / Mobile / Partner / Bot"]
    end
    subgraph EDGE["TB1: Edge / WAF / CDN"]
        W["HTTP classification and inspection"]
        R["Rate limit / Challenge / Block"]
        W --> R
    end
    subgraph APP["TB2: API and identity"]
        G["API gateway / AuthN"]
        A["Application / AuthZ / Quota"]
        G --> A
    end
    subgraph DATA["TB3: Backend and observability"]
        D[("Database / Queue / Cache")]
        L[("Logs / Metrics / Alerts")]
    end
    U -->|"HTTPS request"| W
    R -->|"Allowed requests"| G
    A -->|"Authorized business flow"| D
    W -.->|"Bot signal / action / request ID"| L
    G -.->|"Sanitized identity and HTTP status"| L
    A -.->|"Transaction outcome / errors / latency"| L
~~~

**TB1** marks the boundary from the Internet to the inspection point. **TB2** is where origin metadata must be verified before the application trusts it; **TB3** guards sensitive resources. Edge bot management **does not replace** application authorization. APIs must still verify operation rights and enforce resource bounds even when the WAF lets requests through.

### 3.1. Three Commonly Missed Paths

1. **Origin bypass:** if the backend still exposes public endpoints permitting direct connections, traffic bypasses the WAF. Restrict origin sources, authenticate upstream connections, and audit approved routing/DNS.
2. **Alternate endpoints:** certain APIs, mobile backends, WebSocket/gRPC endpoints, admin portals, or staging environments may traverse a different control chain. Verify whether the WAF observes and regulates each path's traffic type.
3. **Internal and partner traffic:** webhooks, monitoring, batch jobs, and service-to-service calls lack browser JavaScript/cookies; avoid applying browser challenges without considering identity and API contracts.

TLS termination, CDN caching, reverse proxies, load balancers, and egress policies dictate which signals survive at each hop. Source headers like `X-Forwarded-For` are trustworthy only when **overwritten/validated by an authorized proxy** and direct non-chain connections to the origin are blocked.

## 4. Bot Classification Signals and Their Limits

No single client attribute is “absolute proof this is a bot.” Real classification aggregates multiple signals.

| Signal Group | What It Can Provide | Limitations and Error Risks |
|---|---|---|
| **IP and source network** | Reputation, ASN, coarse geo, hit counts | NAT, VPNs, mobile carriers, and IP churn; does not prove identity |
| **HTTP metadata** | `User-Agent`, method, headers, cookies, session continuity | Easily altered/spoofed; legitimate browsers also vary |
| **Frequency and distribution** | Requests/sec, bursts, endpoint spread, 4xx/5xx rates | Flash sales, client retry bugs, and cache misses mimic spikes |
| **Client telemetry** | TLS/HTTP fingerprints, JavaScript execution, client consistency | Updated browsers, assistive tech, mobile SDKs, or proxies risk mislabeling |
| **Authenticated identity** | User ID, API key, OAuth client, workload identity | Credentials can be compromised or shared; still needs authz and quotas |
| **Business behavior** | Repeated searches/cart holds, login failure rates, payment error rates | Tied to business flows; avoid acting on isolated behaviors |
| **History and threat intel** | Bot scores, prior challenge outcomes, abuse feeds | Scores carry error, latency, and vendor-specific semantics |

**`User-Agent`** is merely client-declared data; never verify an authentic crawler solely by matching its bot-name string. If you maintain an authorized bot list, use official vendor/crawler verification methods, curated trusted lists, and change management.

**`robots.txt`** guides voluntary crawler compliance; it is **not an access control** and never protects confidential data. Protected content demands authentication, authorization, and proper data policies.

### 4.1. Confidence Tiers Over Binary Decisions

A sound strategy avoids classifying everything as “bot or human” and blocking all bots. Instead, classify into tiers:

- **Verified and authorized:** valid crawlers or partners with credentials, defined scopes, and quotas.
- **Insufficient confidence:** continue monitoring, set reasonable rate limits, or apply compatible verification steps.
- **Abusive indicators:** tighten quotas, demand stronger authentication, or restrict sensitive operations.
- **Confirmed policy violation:** block within proper scope and log enough evidence for investigation.

A bot score can serve as **one policy signal**, never the sole gatekeeper for login, payments, or data access.

## 5. Rate Limiting: Essential Control That Must Be Properly Designed

**Rate limiting** caps request/action volume over time or relative to processing capacity. Keys can include:

- Client IP verified across the proxy chain.
- Authenticated account or session.
- API key / OAuth client / tenant / workload identity.
- Endpoint or route group, e.g., login, search, checkout, export.
- Composite keys (source + account + action) paired with global ceilings.

Relying solely on **IP** harms legitimate users behind shared NAT; relying solely on **account** leaves unauthenticated endpoints exposed and risks attacker-induced account lockouts. Combine multi-level limits and tailored responses.

### 5.1. Common Algorithms

| Algorithm | Idea | Advantages | Limitations to Weigh |
|---|---|---|---|
| **Fixed window** | Counts requests in fixed intervals | Simple, low overhead | Bursts can double up across window boundaries |
| **Sliding window** | Counts across a rolling or approximated window | Fairer across window boundaries | Stateful overhead or approximation error |
| **Token bucket** | Tokens refill at steady rate; each request spends tokens | Allows short bursts while capping sustained rate | Requires tuning bucket capacity and refill rate |
| **Leaky bucket/queue** | Smooths outflow via queue or drain schedule | Protects backend from bursts | Bounded queue adds latency or drops under overload |
| **Concurrency limit** | Caps simultaneous active tasks | Ideal for CPU/DB-heavy endpoints | Does not directly cap long-term total volume |

For a token bucket with capacity `B`, refill rate `r` tokens/sec, current tokens `T`, and elapsed time `Δt` since last update:

\[
T_{\mathrm{new}} = \min(B, T + r \times \Delta t).
\]

If post-refill tokens are **at least one**, deduct one token and allow the request; otherwise, deny/delay per policy. Suppose `B=10`, `r=1` token/sec, and a client spends all 10 tokens; after two seconds the system refills up to two tokens (assuming no intervening requests). **Bucket capacity does not mean 10 extra tokens are granted every second.**

This simple model ignores cost weighting across heterogeneous actions. Export APIs or complex queries can assign per-action **costs**, or pair with dedicated quotas/concurrency caps.

### 5.2. Multi-Layer Rate Limits to Avoid Blind Spots

Example login defense structure:

| Scope | Sample Condition to Calibrate | Purpose |
|---|---|---|
| **Per source** | Request rate toward auth endpoints | Slows bursts from a single network source and reduces load |
| **Per account** | Failure tracking per account across sources | Surfaces distributed credential attempts |
| **Per source + account** | Repeated attempts on one source–account pair | Protects targeted accounts with minimal collateral impact |
| **Per session / device** | Caps costly post-login operations | Curbs post-authentication abuse |
| **Global** | Concurrency/load cap toward auth service or DB | Shields shared infrastructure |

Exact thresholds depend on user base, access paths, NAT prevalence, SLAs, risk appetite, and telemetry. There is no universal “5 logins/minute” rule fitting every service. Avoid hard-locking accounts simply because an outsider floods failed logins for a victim's username; that turns defenses into a denial-of-service vector.

### 5.3. HTTP Responses When Exceeding Limits

Example API response:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 30
Cache-Control: no-store

{"error":"rate_limit_exceeded","requestId":"req-example-42"}
~~~

`429` indicates throttling due to excessive requests. `Retry-After: 30` illustrates a 30-second wait hint; not every WAF is required to emit it. Compliant clients should apply **exponential backoff with jitter** to avoid synchronized retries; payload or concurrency caps may return distinct codes/actions by design.

Since WAF/CDN edges may respond directly without hitting the backend, propagate **request ID and action reason** in telemetry so you can distinguish edge 429s from application-generated 429s.

### 5.4. Distributed Deployment Limitations

Separate WAF instances may keep **local counters**, allowing higher real limits when traffic spreads evenly. Enforcing strict global quotas requires platform-supported shared state/counter distribution, factoring in latency, clock skew, failover, and split-brain behavior.

A reverse proxy behind a CDN sees connections coming from CDN IPs. Reading the wrong source IP causes one limit bucket to govern all users globally. Rely on `X-Forwarded-For` or “real client IP” headers only with an explicit **trusted proxy chain** and header anti-spoofing.

## 6. Risk-Proportional Mitigation Actions

| Action | When Appropriate | Limitations and Caveats |
|---|---|---|
| **Allow + log** | Legitimate bots or baseline discovery | Must monitor and set basic bounds on costly endpoints |
| **Rate limit / throttle** | Frequency exceeds norms without warranting full block | Needs multi-key design, fair quotas, retry handling |
| **Interactive challenge** | Moderate-risk browser requests where clients support it | Adds friction; breaks JS-less, cookie-less, mobile APIs, and assistive tools |
| **CAPTCHA** | Sensitive steps showing strong abuse signals | Not proof of human identity; impacts accessibility and privacy |
| **Step-up authentication** | High-risk actions, anomalous logins, sensitive edits | Relies on IdP/MFA; never substitute WAF for auth workflows |
| **Block/deny** | Clear policy breaches, verified abusive sources, severe violations | Requires investigation paths, false-positive handling, and rollback |
| **Queue / concurrency control** | Costly jobs, exports, reports, complex searches | Requires queue bounds, timeouts, and clear status responses |

A WAF cannot inject CAPTCHAs onto **all API clients** without breaking integrations: mobile apps, webhooks, CLIs, and service accounts do not solve browser JS/cookie challenges. For APIs, favor client identities, credential-scoped quotas, schema validation, throttling, functional authz, and integration contracts.

### 6.1. Challenges Cannot Replace Authentication

CAPTCHA/JavaScript challenges raise friction against specific automation classes; they do not prove “this is a real human” nor replace authentication, authorization, or MFA. A client passing a challenge can still make unauthorized requests if the API has access-control bugs.

Provide accessible alternatives, support non-JS environments, and offer appeal/fallback paths for misclassified users. Never block permanently solely on coarse geo/IP signals with no recourse.

### 6.2. Avoid Overly Broad Allowlists

Partners may use static IPs, yet an IP allowlist **does not authenticate** the caller or authorize API operations. A site-wide “skip all WAF rules” entry for a wide CIDR lets unintended traffic bypass every defense. Prefer narrow exceptions scoped by **trusted identity, route, action, and expiration**, retaining logging and quotas.

## 7. Policies Across the User Journey

### 7.1. Login and Account Recovery

This surface is high-risk because attackers rotate across many IPs and accounts while real users frequently mistype passwords. Controls should include:

1. Source **and** account quotas, monitoring failures across sources.
2. MFA/step-up on risk signals; detect suspicious successful logins following failure bursts.
3. Neutral error messages avoiding account enumeration; secure detailed logging on the backend.
4. Session management, token rotation/revocation, password-reset protections, and replay defenses by design.
5. Support escalation channels for wrongly blocked users, especially behind corporate NATs.

The WAF supplies edge signals and load shedding, while the **IdP/application** owns authentication authority and account lifecycle.

### 7.2. Search, Catalogs, and Public Data

Not all crawling is harmful. Authorized search engines need broad access, whereas full-dataset scraping may violate policy or overload servers.

Define explicitly what data is public, permitted scopes, API/crawler quotas, terms of use, and caching. For expensive searches, pair concurrency caps, query caching, pagination, and response size bounds. **Never rely on a WAF to decide whether a sensitive data field should be exposed publicly.**

### 7.3. Partner APIs, Mobile Apps, and Webhooks

Establish explicit contracts per client class:

| Client Type | Trusted Identity / Signal | Priority Controls |
|---|---|---|
| Partner API | API key, OAuth client, signed requests, or mTLS if supported | Credential/tenant quotas, schemas, authorization, rotation |
| Mobile application | User session, access token, risk-assessed device posture | Per-user/session quotas, API hardening, avoid JS-challenge reliance |
| Inbound webhooks | Signature and timestamp/nonce per provider contract | Source/secret verification, replay prevention, queues, quotas, authz |
| Monitoring/health checks | Dedicated identity and specialized endpoints | Narrow allowlists or identities, exclude incompatible challenges, monitor |
| Legitimate crawlers | Official crawler verification methods and internal policy | Reasonable crawl caps, avoid broad bypasses, monitor errors |

Stolen secrets/API keys can still issue valid-scope requests; enforce least privilege, expiration, quotas, audits, and rapid revocation.

### 7.4. Abuse-Prone Business Operations

Checkout, promo-code generation, OTP delivery, payment-method probing, reservations, and report exports often require **business-object controls** alongside request rates. For instance, “how many OTPs may be sent to one phone number per window” must execute inside the business service; the WAF rarely knows verified phone ownership or transaction state.

For write operations, **idempotency keys**, account caps, resource quotas, and fraud checks curb retries and automation; they still do not replace authorization checks.

## 8. Example Multi-Layer Policy Specification

The document below is an **illustrative schema for aligning requirements**, not a configuration applied directly to a WAF product:

~~~yaml
policyId: WAF-AUTOMATION-LOGIN-001
scope:
  paths:
    - /api/auth/login
    - /api/auth/reset-password
  methods:
    - POST
objectives:
  - Protect authentication service capacity
  - Detect anomalous spikes in login failures
  - Minimize impact on legitimate users sharing NAT
controls:
  sourceRateLimit:
    key: verified_client_ip
    threshold: calibrated_from_baseline
  accountAbuseDetection:
    key: hashed_account_identifier
    signals:
      - failed_authentication_rate
      - distinct_sources_per_account
  sessionQuotas:
    key: authenticated_identity_when_available
  globalConcurrency:
    key: authentication_backend
    threshold: derived_from_capacity_test
  response:
    rateLimitedStatus: 429
    requestId: required
    safeErrorBody: true
exceptions:
  - Dedicated monitoring identity, narrow scope, audited
observability:
  - action
  - policy_id
  - request_id
  - timestamp
  - route
  - source_classification
owner: platform-security-and-auth-team
~~~

Note: `verified_client_ip` requires a trusted proxy chain; `hashed_account_identifier` is strictly an event-grouping key for telemetry, not an authentication method. Thresholds must come from **baselines and load tests**, never universal magic numbers.

### 8.1. Nginx Example for Per-IP Rate Limiting at an Edge Layer

Nginx supports rate limiting via shared memory zones (within **a single Nginx instance**). The snippet below illustrates configuration for a login endpoint on a **self-managed service**:

~~~nginx
http {
    upstream auth_backend {
        server 127.0.0.1:9000;  # Lab/test backend you manage
    }

    limit_req_zone $binary_remote_addr zone=login_ip:10m rate=10r/m;

    server {
        listen 8080;

        location = /api/auth/login {
            limit_req zone=login_ip burst=5 nodelay;
            limit_req_status 429;
            proxy_pass http://auth_backend;
        }
    }
}
~~~

- `rate=10r/m` caps average rate keyed by `$binary_remote_addr`; `burst=5` permits a controlled burst per Nginx's leaky-bucket mechanics. **Do not interpret this as “15 arbitrary requests are always allowed every minute.”**
- `limit_req_status 429` returns HTTP 429 when rejected by this limiter. This snippet does not emit `Retry-After`, enforce per-account rules, or mitigate distributed abuse.
- If Nginx sits behind a load balancer/CDN, `$remote_addr` may be the proxy's IP. Configure real client IP extraction only with an explicit **trusted proxy list** and protected origin.
- Counters in `login_ip` are not inherently global across nodes/regions; verify state distribution and consistency policies across instances.
- `127.0.0.1:9000` is an illustrative upstream requiring a local managed backend. Adjust `listen`, upstream, TLS, paths, and thresholds for real apps, and never deploy directly to production without testing real users, NAT, retries, monitoring, and rollback.

Dedicated WAFs often offer **managed challenges, bot scores, multi-key rate limiting**, and higher-level policies; field names/features depend on the vendor. When the WAF lacks a required signal, document the gap and place that control in the API gateway or application.

## 9. Telemetry and Monitoring Design

A WAF can enforce blocks without proving those blocks were accurate. Improving policy requires correlating edge decisions with application outcomes.

### 9.1. Essential Observability Fields

| Field | Question Answered | Security Note |
|---|---|---|
| Timestamp, timezone, edge/region | Where and when did the event happen? | Normalize clocks, monitor across regions |
| Request ID/correlation ID | How does the WAF log tie to API, auth, and DB logs? | Never embed secrets in IDs |
| Rule/policy ID, action, reason | Which rule allowed, challenged, throttled, or blocked? | Retain config version and signal confidence |
| Route/method/status | Which endpoint was hit; which layer issued 429/403? | Limit logging query strings carrying PII/tokens |
| Source IP/ASN (where lawful) | Which sources/networks show abnormal trends? | Enforce retention, access control, and privacy compliance |
| Verified identity/tenant | Is abuse distributed across one subject or many? | Never log raw tokens, passwords, or API keys |
| Auth/business outcome | Did challenges/blocks reduce failures/load/abuse? | Requires correlation and consistent metric definitions |
| Latency/CPU/DB saturation | Did the policy shield the backend? | Watch retry/caching side effects |

Alert on **ratios against baselines**, not raw request counts alone: e.g., `rate_limited / total_requests` by route and tenant, login failure ratios, p95/p99 latency, backend saturation, valid-user challenge failure rates, and regional skew.

### 9.2. False Positives and False Negatives

- **False positive:** legitimate request misclassified as abusive automation and unnecessarily blocked/challenged.
- **False negative:** harmful automation passes undetected/unblocked.

Both errors carry real costs: false blocks hurt revenue, accessibility, and SLAs; misses increase fraud, scraping, or backend load. Measure using **reliable labeled datasets** or confirmed investigations, never estimating accuracy purely by counting blocks.

For example, hundreds of employees at a company share one NAT IP. Setting a low per-IP rate limit on `/login` locks out the entire office at 9 AM. The fix is not stripping protections from the endpoint, but adding account-level quotas, verifying sources, tuning thresholds, and choosing appropriate responses.

### 9.3. Do Not Let Monitoring Create Data Leaks

Request headers/bodies can hold `Authorization` headers, cookies, session IDs, passwords, or payment data. Never dump full payloads into log stores just to inspect bots. Apply **redaction, RBAC, retention limits, pseudonymization where suitable**, and audited log access.

## 10. Deployment Workflow: From Observation to Blocking

~~~mermaid
flowchart TD
    A["Inventory endpoints and legitimate clients"] --> B["Establish baseline traffic, errors, and load"]
    B --> C["Deploy route + identity + rate rules in observe mode"]
    C --> D{"Evidence collected and false positives checked?"}
    D -->|"Not yet"| E["Adjust scope/thresholds, gather more data"]
    E --> C
    D -->|"Yes"| F["Apply controlled throttle/challenge"]
    F --> G["Test users, partners, mobile, accessibility"]
    G --> H{"Outcomes and impact meet goals?"}
    H -->|"No"| I["Roll back or relax narrowly; investigate root cause"]
    H -->|"Yes"| J["Enforce selective blocking, monitor, and review periodically"]
~~~

### Step 1 — Catalog Endpoints and Client Groups

Separate `/login`, `/register`, `/search`, `/checkout`, `/export`, partner APIs, mobile apps, and webhooks. Document owners, throughput needs, data types, sensitivity, and auth methods. Never apply homepage thresholds to a report-export API.

### Step 2 — Gather Baselines and Threat Model

Measure request rates, burst sizes, 4xx/5xx ratios, auth failures, user/tenant distributions, cache hit rates, and backend capacity. Model distributed sources, NAT IPs, batch partners, scheduled jobs, and authorized users abusing features.

### Step 3 — Design Evaluation Order and Exceptions

Determine rule execution order, overrides, and how **managed rules**, allowlists, rate limits, challenges, and blocks coexist. Overly broad exceptions can accidentally bypass SQL injection or auth policies depending on vendor behavior. Scope exceptions tightly to route, principal, purpose, and duration.

### Step 4 — Deploy in Observe / Dry-Run Mode

First quantify which requests **would be** impacted, affected users/partners, and triggers. Validate in staging or on a traffic slice; avoid broad blocking before knowing impact. Remember staging rarely matches production's bot and user mix.

### Step 5 — Throttle and Escalate Gradually

Favor targeted throttling/quotas on sensitive endpoints. Use compatible challenges for suspicious browser flows; use credential quotas and machine-readable responses for APIs. Block only with solid evidence/risk justification and tested rollback.

### Step 6 — Validate and Operate

Track 429/403 rates, auth success, legitimate orders, partner API errors, challenge completion, latency, and backend capacity. Keep dashboards tied to policy versions to detect drift. Revisit thresholds when APIs change, tenants onboard, apps update, cloud regions expand, or CDN topologies shift.

**A rule is well-deployed only when it curbs unwanted abuse or load while preserving committed legitimate behavior.**

## 11. Threat Modeling Where Controls Can Fail

| ID | Boundary / Scenario | Risk | Defense and Verification |
|---|---|---|---|
| B01 | Internet → origin | Origin allows connections bypassing WAF | Source restrictions, upstream auth, test public paths |
| B02 | Client → WAF | IP-only rate limit blocks large NATs | Add identity/route keys, benchmark with valid clients |
| B03 | WAF → API | API trusts client-supplied IP or bot-score headers | Strip/overwrite untrusted headers, verify proxy chain |
| B04 | Browser ↔ challenge | Assistive-tech or mobile users fail challenges | Provide alternatives, split policies by route and client |
| B05 | Partner API | Partner granted site-wide WAF bypass | Narrow exceptions, credential quotas, test active rules |
| B06 | Distributed edge | Node-local counters exceed expected global quota | Verify distributed state, test multi-region, observe sync |
| B07 | Shared backend | One tenant exhausts DB connections despite per-IP quotas | Per-tenant quotas, concurrency, circuit breakers, worker caps |
| B08 | Logs/telemetry | Request logs leak tokens/PII | Redaction, least privilege, retention, test against fake secrets |
| B09 | Application authz | WAF allows request yet API omits object authorization | Test functional/data authz; never treat bot scores as authz |
| B10 | Policy changes | New block/challenge rule breaks valid login or webhooks | Canary, SLO alerts, rollback playbook, owner contacts |

In threat modeling, separate **bot classification** from **authorization**. No HTTP fingerprint, CAPTCHA, or rate limit prevents broken access control, compromised credentials, SSRF, SQL injection, or exploitation of vulnerable backend code.

## 12. Case Study: Curbing Bots Without Breaking Valid APIs

**Context:** A ticketing system serves a website, mobile app, and partner distributors. During a ticket drop, requests to `/api/search` and `/api/reservations` spike and the backend throws 503 errors. Ops enables a rule: “over 30 requests/minute/IP → CAPTCHA.” Outcome: office staff on shared Wi-Fi get blocked, mobile apps fail challenges, and automated queries still overload the backend.

Hypothetical observations:

| Request Group | Signal | What to Verify |
|---|---|---|
| Office staff | Many real users behind one NAT IP | Authenticated users/sessions and valid behavior? |
| Mobile app | Carries access token, cannot solve web CAPTCHA | Per-user/device/route quotas? |
| Partners | Authorized OAuth clients running hourly batches | Rate contracts, data permissions, and quotas? |
| Unauthenticated browser | Rapid repeated searches with identical queries | Abuse indicators beyond baseline? |
| Reservations API | Booking requests hold DB connections | Concurrency caps, per-account quotas, and idempotency? |

**Questions:**

1. Why are IP-only limits plus CAPTCHA for all clients unsuitable here?
2. How should policies be split across routes and identity types?
3. What logs/metrics confirm bot activity and false positives?
4. How should WAF, API gateway, and backend coordinate to protect `/reservations`?
5. In what sequence should changes roll out for safe rollback?

**Suggested direction:**

- Apply layered quotas: per-IP at the edge for unauthenticated sources, per-user/session at the API for real app users, per-OAuth-client for partners, plus concurrency and transaction quotas per tenant/account. Calibrate thresholds from baselines rather than picking one number globally.
- Restrict challenges to suitable browser flows with accessible fallbacks; keep mobile and webhooks independent of web CAPTCHAs.
- Add caching/pagination to search, cap CPU/DB connections, queue/timeout reservations appropriately; enforce idempotency and transaction authorization on the backend.
- Correlate 429/403/503s, p95/p99 latency, DB saturation, challenge completion, auth success, and booking success rates via edge-to-backend request IDs.
- Observe first, throttle by route/client group, test valid users and partners, canary by region, define rollback triggers, and monitor continuously.

## 13. Bot and Automation Control Review Checklist

- [ ] Distinguished authorized bots, contracted automation, and abusive behavior; assigned policy owners.
- [ ] Inventoried every HTTP/API endpoint, including mobile, webhooks, partners, staging, and origin paths.
- [ ] Ensured protected traffic traverses enforcement points with no unauthorized origin bypass.
- [ ] Verified proxy chains, real client IPs, TLS termination, and WAF-inspectable protocols.
- [ ] Never trusted client-supplied `User-Agent`, client IP headers, cookies, or bot scores.
- [ ] Used multi-dimensional signals rather than deciding solely on IP or a single bot score.
- [ ] Enforced quotas by route, source, user/tenant/API key, plus concurrency limits where needed.
- [ ] Checked counter/state behavior across multi-node or multi-region deployments, including store failure fallback.
- [ ] Avoided CAPTCHAs/JS challenges on incompatible API/mobile/webhook flows; preserved accessibility.
- [ ] Maintained MFA/step-up, authentication, and app authorization; WAF never substitutes for them.
- [ ] Scoped exceptions/allowlists tightly with expiry, audits, and no blanket protection bypasses.
- [ ] Logged policy ID, action, request ID, throttle rates, effectiveness, and false positives while protecting sensitive log data.
- [ ] Ran observe/dry-run mode and valid client tests before enabling blocks; maintained canary and rollback plans.
- [ ] Monitored traffic shifts, backend impact, and business outcomes post-rollout; updated per threat model.

**Key takeaway:** Effective bot management is not “blocking as many requests as possible.” It is **governing automation by risk, identity, and business objective** through rate limits/quotas, evidence-based classification, appropriate authentication, and continuous monitoring. A WAF provides a vital HTTP/API shield, yet secure architecture still depends on firewalls, segmentation, identity protection, data authorization, and backend resilience.
