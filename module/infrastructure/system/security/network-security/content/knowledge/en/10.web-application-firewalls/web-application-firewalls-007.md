# Rate Limiting at the WAF: Controlling Request Velocity and Reducing Web Application Abuse

In the **Web application firewall** chapter of the **SECURITY_NETWORK_SECURITY** module, **rate limiting at the WAF** is the practice of capping the frequency or volume of HTTP requests a source, identity, or traffic group may send to a protected resource within a time window. Its goal is to curb excessive load, limit certain forms of malicious automation, and safeguard the availability of web applications, APIs, and downstream services.

Rate limiting is a **control** inside a layered network defense architecture. It complements segmentation, L3/L4 firewalls, network-edge anti-DDoS, authentication, IDS/IPS monitoring, and application authorization. A rate-limit configuration is effective only when the designer knows **which endpoint is protected, who is limited, what events are counted, which algorithm applies, and how excesses are handled**.

After this lesson, you will be able to:

- Explain where a WAF enforces rate limiting and distinguish it from connection or throughput limits at an L3/L4 firewall.
- Compare *fixed window*, *sliding window*, *token bucket*, *leaky bucket*, and concurrent request limits.
- Choose counting keys by IP, verified identity, API key, or endpoint group; recognize the effects of NAT, proxies, and IPv6.
- Design rules, thresholds, exceptions, and actions suited to login, APIs, expensive queries, and normal user flows.
- Verify policies using positive/negative tests, logs, metrics, and false-block evaluations, then tune in a controlled manner.

## 1. Where Does WAF Rate Limiting Sit in the Traffic Path?

A WAF typically handles **HTTP/HTTPS traffic at the application layer (Layer 7)** inside a CDN/edge, reverse proxy, WAF-enabled load balancer, or equivalent protective service. For HTTPS, the WAF must observe HTTP requests after TLS termination or via suitable integration; an appliance seeing only encrypted TCP/UDP packets cannot inspect paths, methods, or identities inside requests.

~~~mermaid
flowchart LR
    U["Browser / API client"] --> D["DNS and Internet"]
    D --> W["CDN / WAF at edge"]
    W --> L["Load balancer / API gateway"]
    L --> A["Web / API service"]
    A --> DB[("Database / backend")]
    W -. "Rule match, rate counter, action" .-> O["Logs / metrics / SOC"]
    L -. "Auth, quota, telemetry" .-> O
    A -. "Latency, error, workload" .-> O
~~~

In this example, the WAF can shed most over-limit requests **before they hit the origin**. This spares downstream resources like workers, thread pools, database connections, and API budgets. However, accepting requests at the WAF still requires connection-handling and initial processing capacity at the edge; that is why it must pair with **volumetric DDoS mitigation** at the network infrastructure layer.

### 1.1. Distinguishing Limit Types

| Mechanism | Counting Unit | Example | Primary Protection |
| --- | --- | --- | --- |
| **WAF HTTP request rate limit** | HTTP requests per key and time window | 60 requests/min/IP to an endpoint | Curbs excessive HTTP traffic or basic automation |
| **API quota** | Calls or consumption units per period | 10,000 API calls/day/customer | Resource fairness, usage tiers, service bounds |
| **Concurrency limit** | Simultaneously active requests/tasks | Max 5 report exports/tenant | Prevents worker/connection exhaustion on slow requests |
| **L3/L4 connection limit** | Active TCP/UDP connections or sessions | Concurrent sessions per IP | Limits state/connection-table exhaustion |
| **Bandwidth / packet rate limit** | Bits/sec or packets/sec | PPS cap at network layer | Reduces link and network-protocol saturation |
| **Application-level abuse control** | Business operation or semantic event | OTP sends per account | Protects business workflows and sensitive resources |

These limits are **not interchangeable**. For instance, a report-export request taking 40 seconds can exhaust workers even at low requests-per-minute; it needs concurrency limits or application queues. Conversely, distributed attackers sending millions of requests can saturate resources before the WAF completes HTTP parsing; this needs upstream capacity defense.

### 1.2. Anatomy of a Rule

A rate-limiting rule generally defines:

~~~text
Traffic selector  : Which conditions route a request into this rule?
Counting key      : By whom/what are requests grouped?
Counter scope     : Count per endpoint, URL group, API, whole site, or zone?
Algorithm/window  : Counting method and time interval?
Threshold/burst   : Sustained average and permitted burst margin?
Action            : When exceeded—log, delay, challenge, block, ...?
Exceptions        : Which valid flows receive different treatment?
Observability     : How to measure rule hits, sources, latency, false blocks?
Owner/review      : Who maintains thresholds and when are they re-evaluated?
~~~

Not every WAF product exposes all of these options or actions. Always check how your platform handles **priority, aggregation keys, windows, action durations, and counter synchronization**.

## 2. Start from Threats and Legitimate Load, Then Pick Thresholds

A blanket “100 requests/minute across the entire site” looks simple yet is usually too coarse. Valid load profiles vary dramatically across static pages, list APIs, login, search, and report exports.

Scenarios to distinguish:

| Scenario / Risk Area | Illustrative Endpoint | Rate Limit Objective | Complementary Controls |
| --- | --- | --- | --- |
| Credential stuffing / password spraying | `POST /login` | Curb automated login attempts | MFA, brute-force protection, per-account and per-IP detection, login monitoring |
| OTP or password-reset abuse | `POST /otp/send`, `POST /password-reset` | Cap codes/messages issued | Per-account/phone-number quotas, timeouts, business anti-spam |
| Excessive API reads | `GET /api/items` | Maintain resource fairness across clients | API keys/JWT, per-tenant quotas, caching |
| CPU/DB-heavy endpoints | `POST /reports/export` | Prevent piling up heavy jobs | Job queues, concurrency limits, timeouts, caching, access checks |
| Data scraping/crawling | `GET /catalog/*` | Slow unexpected automation | Bot management, access policies, app-side data controls |
| HTTP flood attacks | Multiple public paths | Shed pressure reaching origin | CDN/caching, upstream DDoS mitigation, load shedding, bounded autoscaling |

### 2.1. Writing Testable Protection Objectives

Example:

> “A verified account may initiate only as many report-export tasks as backend capacity supports; sudden spikes from any source must be throttled before impacting other users. When limited, clients receive a clear signal and the system logs the reason.”

From that objective, answer:

1. Is the fairness unit **IP, account, tenant, API key, session**, or a combination of keys?
2. Which events are counted: **all requests, POSTs only, failed requests only, single-endpoint hits**, or weighted task costs?
3. Does the limit need short **burst** headroom for real UX?
4. Is the over-limit response **429**, challenge, delay, log-only, or another action?
5. When one source abuses the service, will other users sharing NAT/proxies suffer collateral blocks?

**Base thresholds on workload:** use percentiles of request rates and burst frequency from valid traffic, origin capacity, authorized load tests, and business impact. Thresholds shown below are strictly illustrative examples, not defaults to copy verbatim.

## 3. Request Counting Algorithms: Understanding Thresholds and Bursts

### 3.1. Fixed Window Counter

**Fixed window** divides time into rigid intervals, such as 12:00:00–12:00:59 and 12:01:00–12:01:59. Within each window, a key may send up to `N` requests.

~~~text
Illustrative rule: 60 requests / 60 seconds / client

12:00:00 ---------------------- 12:00:59 | 12:01:00 ---------------
          First window                   |       Second window
             max 60                      |           max 60
~~~

Pros: simple, easy to implement, small counter memory footprint. Con: **boundary bursts**. A client can send nearly 60 requests at the end of the first window and another 60 right at the start of the next—nearly 120 requests in a very short span even though neither individual window exceeds the cap.

### 3.2. Sliding Window Log and Sliding Window Counter

**Sliding window log** records timestamps of requests and counts only those within the trailing interval from the current instant, such as the past 60 seconds. This curbs boundary bunching but consumes more memory and compute when keys/volumes scale up.

**Sliding window counter** typically blends weighted counts from adjacent intervals to **estimate** requests in the sliding window. It uses less memory than full logs while introducing estimation error depending on implementation and bucket granularity.

For instance, a 60-requests/60-seconds sliding window rule blocks most attempts to pack 60 requests at minute-end plus 60 at minute-start. Even so, verify **how your specific product handles bursts**.

### 3.3. Token Bucket

A **token bucket** has maximum capacity `B` tokens. The system refills tokens at rate `r` tokens/second. Each valid request consumes one token (or more if cost weighting applies). Requests pass when the bucket holds enough tokens; otherwise, policy queues or rejects them.

Illustrative example:

- Bucket capacity **10 tokens**.
- Refill rate **1 token/second**, i.e., **60 tokens/minute** over time.
- Each HTTP request costs **1 token**.

With a full bucket, a client can burst **the first 10 requests** immediately. Afterward, it waits for tokens to refill, sustaining roughly **1 request/second** on average; exact peaks depend on synchronization and clock rounding.

~~~text
Token bucket (illustrative, vendor-neutral)

capacity = 10
refill_rate = 1 token/second
cost_per_request = 1

on_request(key, now):
    tokens[key] = min(capacity,
                      tokens[key] + elapsed(key, now) * refill_rate)
    last_update[key] = now
    if tokens[key] >= cost_per_request:
        tokens[key] = tokens[key] - cost_per_request
        return ALLOW
    else:
        return RATE_LIMIT_ACTION
~~~

This is **pseudocode**, omitting atomic updates, distributed sync, key TTLs, and clock skew handling. Across multi-worker/multi-POP deployments, naive read-modify-write counters suffer race conditions that allow exceeding thresholds unless designed properly.

**Operational significance:** token buckets suit users performing legitimate short bursts while preserving a long-term average ceiling.

### 3.4. Leaky Bucket

A **leaky bucket** is often modeled as a bounded queue accepting bursts and draining/forwarding at a steady pace. Requests arriving too fast queue up or drop when the queue fills. Some platforms use this term for variants resembling token buckets; verify your product's exact semantics.

Pros: smooths traffic hitting the backend. Cons: queuing adds **latency**; for interactive HTTP with short timeouts, prolonged queuing can worsen UX compared to returning a clear error so clients back off cleanly.

### 3.5. Concurrency Limits and Periodic Quotas

Do not force every problem into requests/second:

- Long-running or memory-heavy requests need **concurrency limits**.
- A customer might scrape excessive data over a day despite low per-minute rates; enforce stable **daily/monthly quotas**.
- Endpoints with uneven costs need **weighted rate limits** or resource-based quotas where supported.
- Long polling, streaming, or WebSocket traffic generates few HTTP handshakes while holding open resources; limit resources post-upgrade at the right layer.

### 3.6. Quick Algorithm Comparison

| Algorithm | Burst Tolerance | Relative Memory/Cost | Watch Outs |
| --- | --- | --- | --- |
| Fixed window | Can spike sharply across window boundaries | Low | Boundary pairs can double expected short-term rate |
| Sliding log | Enforces sliding window accurately | Higher with request count | Stores many timestamps; needs cleanup |
| Sliding counter | Smooths boundary bursts better than fixed window | Moderate/low depending on buckets | Approximation; depends on bucket granularity |
| Token bucket | Bursts up to accumulated tokens | Typically low per key | Must tune refill, capacity, and atomic updates |
| Leaky bucket / queue | Smooths outbound rate | Depends on queue size | Adds latency; consumes queue resources |
| Concurrent requests | Caps active in-flight tasks | Scales with active tasks/threads | Does not limit total requests over long spans |

## 4. Counting Keys: “Who Is Counted” Determines Policy Accuracy

A well-chosen threshold paired with the **wrong counting key** causes mass false blocks or easy evasion.

### 4.1. Rate Limiting by IP

Keying by **client IP** is readily available at the edge and useful for unauthenticated traffic. However:

- Many users share one public IP behind **NAT, CGNAT, corporate proxies, or VPNs**, sharing one bucket.
- Single users change IPs across mobile handoffs, IPv6 privacy addresses, or roaming; IP limits scatter.
- Distributed actors or botnets send low rates per IP while generating high aggregate load.
- Limiting whole IPv6 prefixes curbs address rotation in some scenarios while risking collateral impact on valid devices; prefix length must match context.

**An IP is a network signal, not an authenticated user identity.** Never rely on IP alone as proof of who performed an action.

### 4.2. Real Client IP Through Reverse Proxies and `X-Forwarded-For`

Behind CDNs or proxy layers, the TCP peer IP seen by the WAF may belong to an upstream proxy. Systems recover client IP via headers such as `X-Forwarded-For`, `Forwarded`, or CDN-specific headers.

~~~text
Client 203.0.113.7
    -> Trusted proxy 198.51.100.5
    -> WAF / backend

X-Forwarded-For: 203.0.113.7, 198.51.100.5    (illustrative)
~~~

Security issue: headers like these **can be forged by clients** if the path permits. The WAF should trust client IP metadata only when populated by **explicitly configured trusted proxies**, after stripping/normalizing proxy chains per platform rules; never blindly trust the first element from an Internet-supplied header.

If clients can alter the header the WAF uses as its counting key, rate limits are easily bypassed by rotating header values. Alongside header hygiene, block direct origin access so traffic cannot bypass the WAF.

### 4.3. By Account, Session, API Key, or Tenant

For authenticated services, **account ID**, **tenant ID**, or **API key ID** reflects the authorized unit and fairness far better. Note:

- Use identities **verified by a trusted system**. A client-supplied `X-User-ID` header is unsafe.
- If the WAF sits ahead of authentication and **cannot verify JWTs or tokens**, apply edge signals at the WAF and enforce per-user limits at the API gateway/application.
- Stolen API keys can still burn the owner's quota; combine monitoring and key revocation.
- Large tenants house many concurrent users; consider **both per-tenant and per-user limits** so one user cannot starve others.
- Never write raw access tokens, secret cookies, or API keys into visible logs/counting keys; prefer non-sensitive identifiers or safe derived keys per implementation.

### 4.4. Composite Keys and Layered Policies

Login defense can combine layers:

~~~text
Layer A : Per source IP       -> slows guessing from one network source
Layer B : Per account         -> slows credential spraying against one account
Layer C : Per endpoint/global -> protects overall login system capacity
Layer D : Risk-based signals  -> monitors device, session, source reputation
~~~

Limiting only by account lets **password spraying** try one password across thousands of accounts below per-account caps. Limiting only by IP struggles against distributed sources or shared NATs. Combining keys with distinct goals raises coverage, though take care to prevent attackers from locking out victims' accounts by exhausting per-account quotas.

### 4.5. Path and Method Normalization

WAFs may scope by path, method, query, or API group. Understand how your product handles:

- Case sensitivity, trailing slashes `/`, URL encoding, `..` sequences, and URI normalization.
- Whether different query parameters carry different resource costs.
- `GET /api/items` vs. `POST /api/items` differing in semantics and cost.
- Dynamic IDs in paths like `/api/items/123`: aggregate by **route template** when limiting an operation type so each ID does not get its own bucket.
- CDN cache hits never touch origin; rate limits may count pre- or post-cache depending on placement, creating divergence between WAF request rates and backend load.

## 5. Rule Design: Scope, Thresholds, Actions, and Evaluation Order

### 5.1. Illustrative Policy Set

Consider an application with product pages, a login endpoint, an authenticated public API, and a report-export endpoint. Thresholds below are **learning examples only**, requiring tuning from real workloads and capacity tests.

| Rule | Match | Counting Key | Illustrative Limit | Action When Exceeded |
| --- | --- | --- | --- | --- |
| RL-LOGIN-IP | `POST /login` | Trusted verified client IP | 20 requests/60 seconds | Log and return 429 or client-compatible challenge |
| RL-LOGIN-ACCOUNT | `POST /login` | Normalized account ID/identifier handled safely by app | 8 attempts/5 minutes | Additional auth-service controls; avoid account enumeration |
| RL-PUBLIC-API | `/api/public/*` | Verified API key ID | Token bucket 60/min, burst 10 | 429; retry guidance per policy |
| RL-EXPORT | `POST /reports/export` | Verified Tenant ID | 5 jobs/10 min, plus concurrency limit | Reject or enqueue with bounds |
| RL-SITE-PRESSURE | Selected public endpoints | IP or risk signal group | Baseline-derived threshold | Log-only first, then verified challenge/block |

In practice, one request can match **multiple rules**. Know the engine's rule evaluation order, short-circuiting actions, exemption rules, whether counting happens before/after challenges, and whether all matching rules increment counters or only the first match.

**Avoid placing a broad `ALLOW` exception ahead of all defenses** if it skips rate limits or essential checks. Instead, legitimate health checks, webhooks, and admin traffic should receive dedicated policies with explicit identities and limits rather than blanket exemptions.

### 5.2. Over-Limit Actions

| Action | Meaning | When to Consider |
| --- | --- | --- |
| **Count/log-only** | Counts and emits telemetry without blocking | Baseline gathering, testing new rules |
| **HTTP 429 Too Many Requests** | Informs client quota is exceeded | APIs, clients supporting backoff/retry |
| **Challenge** | Requests extra verification per WAF mechanics | Interactive browser traffic, suitable bot scenarios |
| **Block/deny** | Rejects requests per condition and duration | Clear risk signals after false-positive review |
| **Delay/throttling** | Slows or paces requests | Where safely supported and added latency is acceptable |
| **Escalation** | Increases enforcement upon repeated violations | Observable signal-based step-up defenses |

For API clients, **challenges requiring browser JavaScript/cookies will break integrations**. HTTP 429 with documented retry semantics is far easier to handle cleanly.

Illustrative HTTP response:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 30

{"error":"rate_limited","message":"Please retry later"}
~~~

`Retry-After: 30` advises the client to wait **30 seconds** per server policy. This header can use delay-seconds or an HTTP-date; never assume every WAF adds it automatically. Clients should implement **exponential backoff, jitter, retry caps**, and honor `Retry-After` so clients do not stampede together the moment a window resets.

Beyond 429, some WAFs return 403, challenge pages, or custom codes. Align behavior with API contracts, monitoring, and user experience.

### 5.3. Block Duration and Decay

Rate limiting **does not automatically mean banning an IP for an hour**. Some platforms reject only requests exceeding current quota; others impose a timed block duration. Key questions:

- Which time window applies, and when do counters reset or tokens refill?
- Upon exceedance, are only excess requests rejected or are all subsequent requests blocked for a duration?
- Do hits during an active violation extend the block?
- Are there alerts or exception review paths when valid users hit limits?
- Do clients receive clear signals to self-throttle?

If a corporate NAT IP serves many users, a long IP block disrupts an entire office. Match action severity to counting-key reliability and endpoint sensitivity.

## 6. Limitations and Bypass Risks to Understand

### 6.1. Distributed Across Many IPs or Edges

A rule of `100 requests/minute/IP` will not stop an attacker using thousands of IPs if aggregate load still exceeds origin capacity. Pair with **global limits**, bot/risk signals, caching, authenticated quotas, and upstream DDoS mitigation. QUIC/HTTP/3 flows over UDP/443 also need protection at protocol-aware edges; L4 TCP/443 rules alone do not govern HTTP/3 behavior.

### 6.2. Direct Paths to the Origin

If public DNS routes via CDN/WAF yet the **origin public IP remains directly reachable from the Internet**, attackers can bypass WAF rate limits. Restrict connections to trusted edge sources, use private origins where possible, authenticate edge-to-origin links, and keep firewall/ACL rules aligned.

**Origin protection** is an architectural requirement, not automatically granted by enabling a WAF.

### 6.3. WAF Does Not Know the True Cost of Each Request

A single `GET /search?q=...` can be cheap or expensive depending on the query. Counting requests alone lets attackers send low-rate expensive DB queries or flood cheap requests without matching impact. Add application limits: **query timeouts, concurrency, pagination, complexity budgets, caching, queues, and resource quotas**.

### 6.4. Attacks Unsolved by Request Rate Alone

- **Logic and authorization flaws:** a single valid-rate request can exploit broken access control (e.g., reading unauthorized records). Enforce authorization properly.
- **SQL injection / XSS / command injection:** rate limiting slows probing but never replaces validation, parameterized queries, output encoding, and WAF detection rules.
- **Slow HTTP or long-lived connections:** low request rates can still tie up connections; enforce timeouts, connection/concurrency caps, and infrastructure protections.
- **Volumetric L3/L4 DDoS:** an L7 WAF may fail before counting requests if links or edges saturate; defend upstream.
- **Distributed credential stuffing:** per-IP limits miss low-and-slow distributed attempts; enforce signals and controls in the auth service.
- **DNS amplification, wireless attacks, or cloud control-plane abuse:** belong to separate surfaces needing DNS defense, Wi-Fi auth, segmentation, and cloud configuration security.

## 7. Distributed Systems: How Must Counters Synchronize?

In multi-PoP CDNs or multi-instance WAF clusters, requests sharing a key can land on different nodes.

~~~text
Client / IP A
    |----> Edge PoP 1 : receives 45 req/min
    |----> Edge PoP 2 : receives 45 req/min

Desired system-wide limit: 60 req/min/IP
~~~

If each edge maintains **local** counters, both see 45 < 60 and allow **90 req/min** combined. That is not necessarily a bug: many platforms intentionally trade strict global accuracy for regional counting to optimize latency, cost, and availability.

Three common designs:

| Counter Architecture | Advantages | Trade-Offs |
| --- | --- | --- |
| **Local per-instance/PoP counters** | Low latency, minimal cross-region dependency | Effective limit can multiply when traffic spreads across nodes |
| **Centralized / shared data store** | More consistent global quota enforcement | Remote lookups, requires atomic updates, fault tolerance, and scaling |
| **Regional quota allocation / eventual sync** | Balances latency and global control | Complexity, drift/lag during counter propagation |

Beyond distribution, check:

- **Atomicity:** concurrent requests must not read stale values and both pass erroneously.
- **Timekeeping:** clock skew and window resets must not produce erratic behavior.
- **Eviction/TTL:** idle keys must expire cleanly without letting eviction reset active attackers' counters.
- **Cardinality:** attackers generating millions of keys (IPs, headers, paths) can exhaust counter memory.
- **Fail-open/fail-closed:** if the counter store fails, does the rule allow, block, or fall back locally? Base this on service risk and criticality.
- **Policy rollout:** config updates propagate across PoPs over time, causing brief rule divergence.

Never promise strict precision from a distributed rate limiter that guarantees only **best effort**; for billing quotas or critical resource ceilings, enforce authoritative limits inside internal services.

## 8. Calibrating and Tuning Thresholds from Real Data

### 8.1. Building a Legitimate Traffic Baseline

Measure across endpoints, client groups, and peak hours:

- Requests/second and requests/minute; P50/P95/P99 of **per-key rates** within target windows.
- Short bursts (e.g., 1–10 seconds), parallel requests, processing times, and cache hit ratios.
- Shared NAT IP distributions, large tenants, roaming mobile clients, benign bots, and webhook integrations.
- CPU/memory, DB connections, queue depth, origin error rates, and latency under rising load.
- Failed request/login rates, retry behavior, and campaign spikes.

**Never take the P99 of total site RPS directly as a per-IP limit.** Collect distributions **per counting key** matching the actual limiter key alongside overall system capacity.

### 8.2. Example Goal-Driven Calibration

Suppose a product API has these **illustrative** metrics:

| Hypothetical Metric | Observed Value |
| --- | --- |
| Typical client | 5–20 requests/minute |
| Busy legitimate client | Up to ~45 requests/minute in observed windows |
| Initial page-load burst | 8 requests in 2 seconds |
| Origin load cap target | Prevent single client sustaining 100 requests/minute |

You might **propose testing** a token bucket averaging 60 requests/minute with a burst of 10 tokens, starting in count/log-only mode. This figure comes from the hypothetical baseline and **is not yet ready for production**; you still need to check NAT sharing, distributed counting, retry patterns, and origin overload risk.

After trial runs, evaluate:

1. How many valid clients exceed the threshold and under what conditions?
2. Does excess traffic genuinely correlate with overload or abuse?
3. If thresholds are raised for a customer tier, can backend capacity handle it?
4. Should specific endpoints, tenant tiers, user classes, or costly tasks get separate policies?
5. Which action balances UX and safety: log-only, 429, challenge, or block?

### 8.3. Tuning by Endpoint Cost and Behavior

Many workloads fit a **layered policy** structure:

~~~text
Global safety ceiling  : Keeps total origin requests within capacity
Per-client rate         : Ensures fairness across users/API keys
Per-route stricter rule: Protects login, OTP, reports, costly search
Concurrency / job queue: Protects long-running tasks and worker-bound backends
Anomaly / bot signals  : Detects distributed sources or unusual contexts
~~~

When limits live across multiple systems, standardize error payloads, metrics, and evaluation order so operators know **which control** rejected a request. For example, both an API gateway and a WAF can emit 429; missing `policy_id` or trace markers complicates incident response.

## 9. Observability, Alerting, and Rate-Limit Investigation

### 9.1. What Should Logs and Metrics Contain?

A useful rate-limit event typically includes:

| Field / Metric | Meaning |
| --- | --- |
| Timestamp, request ID / correlation ID | Links events across edge, gateway, and origin |
| Policy ID, rule version, action | Identifies which control made the decision |
| Endpoint group, HTTP method, host | Separates login, API, static content, and costly routes |
| Key type, protected key identifier | Distinguishes IP, user, tenant, API key without exposing raw secrets |
| Trusted client IP, geo/ASN if lawful | Analyzes traffic distribution with privacy care |
| Observed count/rate, window, threshold | Explains why limiting triggered; product-dependent |
| Response status, challenge outcome | Separates denials, challenges, retries, and valid requests |
| Origin latency, 5xx, CPU, queue depth | Evaluates whether rate limits relieved backend pressure |

HTTP logs can capture paths, query parameters, IPs, and personal data. Collect only needed fields, enforce retention and access controls, and mask sensitive values. Never log raw passwords, bearer tokens, OTPs, or session cookies.

### 9.2. Useful Rollout Metrics

- **Match rate:** share of requests entering the traffic selector.
- **Throttle/block rate:** percentage limited, broken down by policy and counting key.
- **Suspected false positives:** valid customers blocked per support tickets, logs, or transaction drops.
- **Origin protection:** shifts in origin RPS, CPU, DB connections, queue depth, and P95/P99 latency.
- **User experience:** login success rate, checkout completion, mobile/API client error rates.
- **Attack coverage:** malicious traffic still slipping through, distributed IP/tenant bursts, key-rotation evasion indicators.
- **Operational drift:** expired rules, unreviewed exceptions, missing logs, or cross-region policy skew.

Never judge effectiveness solely by “rising blocked request counts”; higher blocks could simply reflect a threshold set too low harming real users.

### 9.3. Distinguishing WAF 429s from Backend 429s

When an app reports “Too Many Requests,” verify:

1. Did the request reach the WAF and which rule evaluated it?
2. Do WAF logs show block/throttle or forwarding?
3. If forwarded to origin, did an API gateway, auth provider, or app service return its own 429?
4. Is the client retrying aggressively, ignoring `Retry-After`, or causing retry storms across layers?
5. Is the limit keyed on shared NAT IPs vs. account/tenant, causing collateral blocks?

An HTTP 429 alone cannot prove WAF misconfiguration; trace the request across layers.

## 10. Safe, Evidence-Based Rate-Limit Testing

Testing must run against **authorized systems, accounts, and traffic**, preferably staging, avoiding production disruption. Use a small controlled test harness with logging rather than heavy load tools just to verify thresholds.

### 10.1. Positive and Negative Test Matrix

For an illustrative policy `RL-PUBLIC-API`: authenticated API key, 60 req/min average, burst 10, returning 429 when tokens run out.

| Test | Behavior | Expectation |
| --- | --- | --- |
| **P1 — normal traffic** | Valid client stays below threshold over sustained period | Requests succeed normally |
| **P2 — valid burst** | Client sends short burst within available tokens | Permitted per burst policy |
| **N1 — rate exceeded** | Single key exceeds refill rate until tokens deplete | Subsequent requests limited, `policy_id` logged |
| **R1 — post-throttle recovery** | Pause long enough for tokens to refill, then resume | Permitted again per algorithm |
| **I1 — key isolation** | Key A exceeds quota while Key B stays within quota | Key B unaffected by A's counter under per-key policy |
| **I2 — shared NAT** | Two users share one public IP | Share quota only if intended by design; otherwise adjust key |
| **S1 — spoofed header** | Client sends forged IP/user headers | Untrusted headers do not alter counting key |
| **S2 — origin bypass** | Connection hits origin directly bypassing WAF | Origin protected per network policy |
| **D1 — multi-node/PoP** | Same key hits two authorized edges | Outcome aligns with platform's sync/approximation guarantee |
| **O1 — observability** | Trigger a rate-limit event in staging | Logs contain rule, action, scope, and correlation ID |

**Verify expectations against specific configurations.** For example, token buckets grant a burst of 10 only when full; recent traffic leaves fewer burst tokens. Sliding windows behave differently.

### 10.2. Token Bucket Verification Pseudocode

Below illustrates **local calculation** for one key without sending live requests:

~~~text
Scenario (hypothetical):
  refill_rate = 1 token/second
  capacity = 10
  tokens_at_t0 = 10

At t = 0: send 10 requests immediately in sequence
  => 10 requests accepted, bucket nearly empty

Immediately after, send 11th request
  => insufficient tokens, apply RATE_LIMIT_ACTION

At t = 5 seconds with no requests sent in between
  => ~5 tokens accumulated (capped at capacity)
  => allows up to ~5 consecutive requests next
~~~

Dry calculations do not replace integration tests because real systems involve concurrency races, clock granularity, distribution, and WAF request accounting.

### 10.3. Phased Rollout

1. **Prepare:** confirm threats, baselines, endpoints, owners, logging, SLOs, and rollback.
2. **Observe:** enable count/log-only mode if supported; measure which clients would be impacted.
3. **Test:** run positive/negative tests and simulate NAT/proxies, IPv6, retries, and multiple edges.
4. **Enforce:** start with narrow scope and appropriate actions; watch false blocks and origin health.
5. **Calibrate:** refine keys, route groups, thresholds, bursts, action durations, and exceptions using evidence.
6. **Maintain:** re-evaluate when launching endpoints, shifting traffic patterns, adding edge regions, or after incidents.

## 11. Case Study: Protecting Login and APIs Behind a WAF

### 11.1. Context

Suppose a platform serves an SPA, mobile clients, and backend APIs, with corporate users connecting through shared NAT IPs. Monitoring detects repeated failed logins, aggressive polling of `GET /api/items`, and `POST /reports/export` piling up backend queues.

A blanket “30 requests/minute/IP across all paths” will break UX: browsers issue many requests loading pages, employees share one IP, and one export call costs far more than metadata reads.

### 11.2. Splitting Policies by Threat

| Threat / Asset | Proposed Layer and Rule | Rationale |
| --- | --- | --- |
| Automated login guessing | WAF rate-limits `POST /login` by IP; auth service limits by account and anomaly signals | Avoids over-reliance on a single IP or account |
| Data-read API overload | WAF/API gateway limits by verified API key or tenant; cache where appropriate | Fairness across customers, protects origin |
| Heavy export jobs | App/queue caps concurrency and daily quotas; WAF blocks crude edge bursts | Protects processing capacity, not just request count |
| Bypassing WAF to origin | Firewall/ACL or private origin permits only authenticated edges | Prevents CDN/WAF policy bypass |
| Compromised accounts/integrations | MFA, least privilege, secret rotation, auth logs, anomaly detection | Rate limiting slows attempts; it never proves legitimacy |

### 11.3. Testable Policy Specification

~~~yaml
# Policy specification sample for discussion/review, not vendor-specific WAF syntax.
policy_id: RL-API-READ
objective: "Limit sustained API reads per authenticated client"
traffic:
  path_group: "/api/items*"
  methods: ["GET"]
identity:
  key_type: "verified_api_key_id"
  fallback_for_unauthenticated: "separate IP-based abuse policy"
algorithm:
  type: "token_bucket"
  refill_rate: "60 tokens/minute"
  capacity: 10
  request_cost: 1
action:
  on_exceeded: "HTTP 429"
  retry_guidance: "Retry-After when supported"
logging:
  policy_id: true
  request_id: true
  protected_key_identifier: true
  action: true
owner: "API Platform / Security"
review_when:
  - "Client usage pattern changes"
  - "New endpoint or pricing tier"
  - "High false-positive rate or backend saturation"
~~~

**Note:** the WAF may key on `verified_api_key_id` only if it genuinely verifies and extracts that identity from a trusted source. If authentication happens at the API gateway, place per-key limits at the gateway and keep pre-auth rules at the WAF.

### 11.4. Evaluating Effectiveness and Residual Risk

After trials, record:

- **Before/after:** origin request volume, exceedance events, P95/P99 latency, 5xx errors, queue depth, and valid user success rates.
- **Coverage:** IPv4/IPv6, browser/mobile/API, active edges, and sensitive endpoints covered.
- **False positives:** large tenants affected, NAT users colliding, webhooks/monitoring blocked.
- **Residual risk:** distributed attacks, compromised credentials, app logic flaws, costly queries, and origin-bypass paths still needing controls.
- **Operations:** approvers for threshold adjustments, dashboards/alerts, emergency shedding playbooks, and rollback triggers.

Declare a policy successful only when **unwanted traffic is curbed per target** and **valid users retain acceptable service quality**.

## 12. Pitfalls to Avoid

1. **“A rate limit of 100/min/IP means the whole system handles at most 100/min.”** Per-IP rules give each IP its own counter; aggregate traffic can be far higher.
2. **“One IP always equals one user.”** NAT, proxies, CGNAT, and VPNs share IPs across many users.
3. **“Reading `X-Forwarded-For` identifies the real IP.”** Headers can be spoofed; trust only explicitly configured proxy chains.
4. **“Just raise the threshold to fix false positives.”** You may need a better counting key, endpoint split, burst allowance, or scoping out unrelated traffic.
5. **“Blocking bots stops DDoS.”** Distributed bots or volumetric L3/L4 floods exceed HTTP rate-limiting scope.
6. **“Rate limiting prevents SQL injection or data leaks.”** A single request can exploit a flaw; secure coding and authorization remain mandatory.
7. **“With WAF rate limits, the backend needs no controls.”** User/tenant quotas, access checks, concurrency, and resource budgets belong near the application.
8. **“All WAFs synchronize counters exactly across PoPs.”** Distributed platforms often use local or approximate counters; verify guarantees empirically.
9. **“429 always comes from the WAF.”** API gateways, auth services, and backends also emit 429.
10. **“Block as aggressively as possible.”** False blocks disrupt real customers; measure coverage alongside UX.
11. **“Challenges work for every client.”** API clients and webhooks rarely handle browser-based challenges.
12. **“One HTTP/1.1 rule covers every protocol.”** Verify HTTP/2, HTTP/3/QUIC, long-lived connections, and alternate paths.

## 13. Applied Exercises

### Exercise 1 — Choosing a Counting Key

An internal app serves 800 employees connecting from HQ through two NAT IPs. A rule sets **50 requests/minute/IP** site-wide. After rollout, employees frequently receive 429. What is the likely cause, and how should the policy change?

**Suggested answer:** multiple users share one IP bucket while endpoints have diverse profiles. Split endpoints, key on verified identity at the right layer, keep IP limits as a secondary layer, allow suitable bursts, and re-measure valid traffic. Avoid blanket-whitelisting both IPs, which strips an important safeguard.

### Exercise 2 — Understanding Fixed Windows

A fixed-window rule allows **100 requests/minute/key**. A client sends 100 requests at the end of minute 12:00 and another 100 right at the start of minute 12:01. Has it violated the per-window rule?

**Answer:** not necessarily; each individual window still contains at most 100 requests. This is the boundary-burst issue. If the app is spike-sensitive, consider sliding windows, appropriately sized token buckets, or concurrency limits.

### Exercise 3 — Unverified API Keys

A WAF sits ahead of an API gateway, able to read `X-Api-Key-Id` without verifying key signatures or permissions. Is it safe to treat that header as an authenticated identity for per-customer rate limiting?

**Answer:** no. Clients can rotate header values to generate arbitrary buckets and bypass limits. Key on identities verified by a trusted component, or place per-customer quotas at the API gateway/application while the WAF enforces independent IP/behavioral rules.

### Exercise 4 — WAF vs. Backend Capacity

Each export request takes ~45 seconds and holds a database connection. Just 6 requests/minute across 20 concurrent callers still overloads the system. What is missing?

**Answer:** request rate alone does not cap **concurrent** tasks. Add concurrency limits, queues, and timeouts/worker budgets at the API/backend, paired with tenant quotas and burst caps if needed.

### Exercise 5 — Designing a Control

Propose a policy for `POST /otp/send`, specifying **threat**, **counting key**, **window**, **action**, **log signals**, **under-limit test**, **over-limit test**, and **residual risk**. Note that attackers may deliberately trigger OTP sends for real users' phone numbers to cause denial of service via quota exhaustion.

## 14. Deployment Takeaways

**Rate limiting at the WAF** turns availability protection and HTTP abuse reduction into **counting by key, applying time-based thresholds, and taking appropriate action**. Effectiveness hinges on choosing the right scope, algorithm, burst allowance, trusted identity, and evaluation order—far more than picking a single requests/minute number.

For secure network design, place the WAF inside defense in depth: protect origin and links at the edge, restrict access paths with firewalls/segmentation, authenticate and authorize in the application, control expensive resources at the gateway/backend, and tie telemetry into SOC/IDS/IPS and response workflows. **Validate every rule against real behavior, false blocks, and load tolerance**, reviewing whenever the system, users, or threat model evolve.
