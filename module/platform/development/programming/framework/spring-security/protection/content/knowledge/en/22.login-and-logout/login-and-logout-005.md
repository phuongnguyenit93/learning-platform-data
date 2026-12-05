# Spring Security's Boundaries on Login Rate Limiting

## Lesson Objectives

**Spring Security protects authentication mechanisms and HTTP/browser boundaries**, yet an application using Spring Security **is not automatically fully protected against bulk login attempts**. When an attacker sends thousands of POST /login requests, Spring Security can accurately verify each password, enforce CSRF, and manage sessions properly, yet the system can still exhaust password-hashing resources, suffer password spraying or credential stuffing, or be abused to lock out legitimate users.

In the **Login and Logout** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, this lesson explains the **responsibility boundary** between **Spring Security**, **rate-limiting/anti-abuse systems**, reverse proxies/WAFs, authentication providers, and operations teams. The approach applies to **Servlet/Spring MVC** and **Reactive/Spring WebFlux**, while connecting to CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and session protection.

After this lesson, you can:

1. State precisely what Spring Security **provides** for login and what it **does not automatically rate-limit**.
2. Distinguish **rate limiting**, **account lockout**, **authentication backoff**, **password spraying detection**, **credential stuffing defense**, **concurrency limiting**, and **gateway throttling**.
3. Choose signals, limit keys, and **fixed window, sliding window, or token bucket** algorithms based on protection goals.
4. Design **layered limits** at the edge and application without blindly trusting client-supplied IPs or forwarded headers.
5. Integrate a rate-limit decision layer into a **Servlet OncePerRequestFilter** and a **Reactive WebFilter** without bypassing CSRF, authentication, CORS, or event auditing.
6. Use a **distributed/atomic state store** across multiple instances, managing TTL, memory cost, race conditions, outages, and fail-open/fail-closed policies.
7. Choose appropriate HTTP **429 Too Many Requests**, Retry-After, and UX responses, avoiding **account enumeration** and lockouts weaponized for abuse.
8. Test with **MockMvc, WebTestClient**, staging environments with real stores, Redis/gateway observability, DevTools, and common deployment pitfalls.

## 1. Starting from a System That "Enabled Spring Security" Yet Still Suffers Abuse

Suppose an application at **https://accounts.example.com** uses:

- Spring Security form login with a strong PasswordEncoder.
- Secure, HttpOnly, SameSite=Lax HttpSession cookies.
- CSRF tokens on POST /login and POST /logout.
- CORS allowing only the approved frontend.
- CSP, HSTS, X-Content-Type-Options, and Referrer-Policy.
- An HTTP firewall blocking abnormal URLs/methods.

Yet every time invalid credentials arrive, the backend still runs:

~~~text
POST /login
  → CSRF and HTTP/security filters
  → AuthenticationManager
  → UserDetailsService / database
  → PasswordEncoder.matches(...)
  → AuthenticationFailureHandler
  → 401 or redirect /login?error
~~~

Without an **attempt-control policy**, a sender can keep driving load or distribute requests across many IPs. Strong password hashing defends against offline brute force on leaked hashes, yet its very CPU/memory cost makes **the login endpoint a resource-exhaustion target**.

### 1.1. Two Classic Attack Patterns

**Credential stuffing** tests username/password pairs leaked from external breaches against the current application. Each request may try a different user or many pairs; failure counts on **any single account** may stay low.

**Password spraying** tries one or a handful of common passwords across many accounts. A limit like "5 failures per username" misses it if the attacker only hits each username 1–2 times across thousands of accounts.

Additional abuse patterns include:

| Abuse pattern | Characteristics | Why per-user defense alone falls short |
| --- | --- | --- |
| **Targeted brute force** | Trying many passwords for one identifier. | Needs user/identifier limits without causing lockout DoS. |
| **Password spraying** | A few passwords across many usernames. | Few failures per user; requires source, pattern, and risk signals. |
| **Credential stuffing** | Large credential dumps from external breaches. | Distributed across sources and users; needs multi-dimensional anomaly detection. |
| **Distributed login abuse** | Many IPs, proxies, or devices. | Single-IP limits are easily evaded. |
| **Account lockout abuse** | Deliberate bad logins to lock out other users. | Username counters can be weaponized against legitimate users. |
| **Authentication resource exhaustion** | High request volume to overload password encoders, DB, LDAP/IdP. | Needs traffic/concurrency throttling before expensive work. |
| **Account enumeration** | Probing user existence via statuses, throttles, or timing. | Misconfigured rate limiters can leak existence themselves. |

### 1.2. Impact Goes Beyond Guessing Passwords

A login abuse campaign can:

- Lead to unauthorized access when credential reuse succeeds.
- Degrade authentication latency for legitimate users.
- Overload databases, LDAP, or IdPs, or exhaust upstream quotas.
- Spike CPU/RAM usage from password hash verification.
- Flood session/challenge/log records or incur CAPTCHA/SMS costs.
- Trigger widespread account lockouts.
- Leak account existence via differing 401/429/timing responses.
- Create dashboard/alert noise masking other incidents.

**Brute-force defense does not guarantee accounts can never be compromised**, and a simple rate limiter cannot automatically detect every distributed tactic.

## 2. Spring Security's Responsibility Boundaries

### 2.1. What Does Spring Security Do Well?

When properly configured, Spring Security provides or integrates:

| Component | Primary role | Automatically limits POST /login rate per IP/user? |
| --- | --- | --- |
| **SecurityFilterChain / SecurityWebFilterChain** | Routes HTTP security inspection layers. | **No**, unless you integrate a custom filter/limiter. |
| **AuthenticationManager / AuthenticationProvider** | Verifies credentials, account policies, and auth outcomes. | **No built-in general rate limiter** for login requests. |
| **PasswordEncoder** | Securely hashes and verifies passwords. | **No**, even though verification consumes resources. |
| **CsrfFilter / CsrfWebFilter** | Blocks unintended browser-submitted unsafe requests. | **No**; a legitimate client with a CSRF token can still make many attempts. |
| **CORS integration** | Controls cross-origin browser access. | **No**; CORS never blocks direct HTTP clients. |
| **AuthenticationFailureHandler** | Chooses redirect/status/error body on login failure. | **No**, though it can cooperate with audit/decision logic. |
| **Session management** | Session fixation protection and concurrency/session policies. | **Not** a login-attempt counter. |
| **SessionRegistry / maximumSessions** | Controls concurrent authenticated sessions per config. | **Does not** limit wrong password attempts. |
| **Remember-me / logout** | Manages persistence and ending auth state. | **Does not** solve credential stuffing. |
| **StrictHttpFirewall / ServerWebExchangeFirewall** | Rejects malformed HTTP requests and dangerous paths. | **Not** an IP/user request-rate limiter. |
| **Security headers / CSP / HSTS** | Protects browser execution, transport, and resources. | **Does not** block automated credential testing. |
| **AuthorizationFilter / authorization rules** | Checks resource permissions alongside/after authentication. | **Does not** control login form submission rates. |
| **Authentication events** | Extension points recording successes and failures. | **Does not** maintain rate counters or quotas unless configured. |

**Conclusion:** Spring Security is a foundation for **authentication, authorization, and web security**, not a distributed rate-limiting service turned on automatically by formLogin or oauth2Login.

### 2.2. Build, Integrate, or Offload to the Edge

A system can add one or more layers:

~~~mermaid
flowchart LR
    B["Browser / HTTP client"] --> E["CDN / WAF / reverse proxy"]
    E --> G["API Gateway / edge rate limit"]
    G --> F["Spring HTTP filter / WebFilter"]
    F --> C["CSRF + Authentication + authorization"]
    F --> D["Atomic limit store (Redis, service)"]
    C --> U["User store / IdP / PasswordEncoder"]
    C --> A["Audit + risk detection"]
    A --> R["Alert / response policy"]
~~~

- **Edge/CDN/WAF** drops clearly abusive traffic early, saving network and application compute. The edge may lack account-status or session context.
- **API gateway** enforces policies on public endpoints, capping aggregate traffic and sometimes verified identities.
- **Application-level filters** can account for routes, login context, normalized user identifiers, or session state; take care not to create enumeration oracles.
- **Authentication events/risk engine** evaluates real outcomes, spots distributed campaigns, and triggers step-up checks.
- **Distributed stores** synchronize counters/quotas across instances with atomic operations and TTLs.
- **Operations/security** sets budgets/constraints, monitors false positives, and adapts policies during active campaigns.

This is an **illustrative architecture**; organizations may merge layers while staying clear on where requests are blocked, where events are logged, and which layer is the source of truth.

### 2.3. Why Aren't Firewalls and CORS Rate Limiters?

**HTTP firewalls** decide whether a request conforms structurally in path and method; they do not count "username X tried 20 times." A syntactically valid POST /login can still be part of credential stuffing.

**CORS** governs browser JavaScript cross-origin access, especially reading responses and certain preflights. Attackers can use non-browser HTTP clients or submit cross-origin HTML forms under matching conditions. Thus CORS **cannot block automation**.

**CSRF tokens** prevent login CSRF and unintended browser-credentialed unsafe requests. A bot can initialize a session, fetch a valid CSRF token, and test many credential pairs within system limits. Rate limiting **complements**, never replaces, CSRF.

### 2.4. Authentication Failure Events Differ from Rate Counters

Login-failed events capture internal reasons; a listener can forward events to a limiter/risk store. However, listening **only after password verification has finished** does not save CPU on the current request, nor does it throttle requests **before** reaching the authentication provider.

Therefore, systems often need:

1. **Pre-auth admission control**: checking source/endpoint budgets before expensive authentication work.
2. **Post-auth observation**: recording accurate success/failure outcomes for risk scoring and subsequent decisions.
3. **Adaptive policies**: adjusting quotas, challenges, or step-up rules based on controlled signals.
4. **Auditing and recovery support**: identifying legitimate users hit by false positives.

Do not simply add a failure handler that increments a counter and claim distributed brute force is solved.

## 3. Distinguishing Rate Limiting, Lockout, Backoff, and Concurrency Limiting

These mechanisms serve different aims and cause side effects if conflated.

| Mechanism | Target | When typically applied? | Risks |
| --- | --- | --- | --- |
| **Request rate limiting** | Requests per key/time window. | Pre-authentication or at gateway. | Blocks shared-IP users; easily bypassed if IP-only. |
| **Failed-attempt tracking** | Failed auth count per identifier/source. | After provider returns outcome. | Leaks existence or gets abused to lock users. |
| **Account lockout** | Temporary/hard locked account state. | Per identity lifecycle policy. | Attackers can cause DoS on other accounts. |
| **Progressive backoff** | Delay/challenge increasing with risk. | After a verified series of failures. | Degrades UX, creates timing oracles, or ties up threads. |
| **Concurrency limiting** | Simultaneous auth tasks. | Before CPU/IO-expensive operations. | Protects resources but does not cap total requests over time. |
| **Adaptive risk detection** | IP/device/user/geo/behavioral patterns. | Inline or out-of-band. | Needs data governance, false-positive tracking, and privacy controls. |
| **MFA/step-up** | Additional factor/ownership proof. | High-risk logins or post-password factor. | Does not replace rate controls; OTP sending can be abused. |
| **CAPTCHA/challenge** | Friction against automation on selected requests. | Per risk/traffic policy. | Can be solved by farms, hurts accessibility, and can act as an oracle. |

### 3.1. Account Lockout Can Backfire

A rule like "5 wrong tries locks the account for 24 hours" sounds simple, yet an attacker only needs **a known username** to cause prolonged disruption for a real user.

Better approaches often combine:

- Short-term throttling across **multiple signals**, not just a single account.
- Controlled backoff/challenges rather than indefinite lockouts on unverified input.
- Adding **MFA/WebAuthn** and credential-stuffing detection.
- Alerting verified contact channels with clear support/recovery workflows.
- Never announcing "account is locked" to callers who have not proven ownership.
- Tracking false positives and user impact through operational metrics.

No single lockout threshold fits every app; weigh threat models, account value, and support capacity.

### 3.2. Single-IP Limiters Fail for Both NATs and Botnets

Suppose **an office or mobile carrier** places many users behind one public IP. A tight 10 requests/minute/IP cap can lock out the whole group of real users. Meanwhile, a botnet across thousands of IPs can send 1–2 requests/IP and slip right past.

Solutions typically use **layered limits**:

~~~text
Layer 1: Global /login concurrency and total RPS budget
Layer 2: Edge source/IP or network reputation
Layer 3: Identifier-normalized budget (without leaking existence)
Layer 4: Source + identifier combination
Layer 5: Credential-stuffing / spraying risk detection
Layer 6: User verification, MFA/challenge/recovery when appropriate
~~~

Layers must work together and have **trusted bypasses** for authenticated health checks/operations, yet **never** honor arbitrary client-supplied headers to skip limits.

## 4. Choosing Limiting Algorithms: Fixed, Sliding, Token Bucket, and Concurrency

### 4.1. Fixed Window Counter

Example: at most 5 POST /login calls per key in 60 seconds.

~~~text
Window [12:00:00, 12:01:00):
  A A A A A → 5 reached
  6th A     → blocked

Window [12:01:00, 12:02:00):
  Counter resets
~~~

Pros: simple to implement with counter + TTL/time slot. Con: **window boundary burst** — callers can send bursts right before and right after a boundary to double throughput briefly.

### 4.2. Sliding Window Counter/Log

A rolling window inspects the **last 60 seconds** instead of fixed minute boundaries. Two common variants:

- **Sliding log**: stores request timestamps, prunes expired entries, counts remaining ones; accurate, yet memory grows with traffic.
- **Sliding window counter**: combines weighted counts across adjacent sub-windows or small buckets; uses less memory as an approximation.

Pros: smooths boundary bursts. Cons: higher operation/memory cost and requires atomic coordination.

### 4.3. Token Bucket

A bucket holds tokens refilled at a steady rate:

~~~text
Capacity: 10 tokens
Refill:   1 token / 6 seconds

New request needs 1 token:
  token available → allow, subtract 1
  empty           → reject or route to challenge
~~~

Token buckets allow **controlled bursts** while capping average throughput, fitting natural user journeys with occasional back-to-back calls. Distributed across instances, refill and deduction must be **atomic** using reliable time or clear synchronization.

### 4.4. Concurrency Limit

A semaphore caps simultaneous password verifications at N, protecting CPU/IdP threads even when each source stays under requests/minute thresholds.

However:

- Concurrency limits do not replace request-rate limits: callers can still send many sequential requests.
- A pod-local semaphore **does not** cap the whole cluster unless budgeted across total pods.
- In WebFlux, never use **blocking** locks on the event loop to enforce limits; use **asynchronous/nonblocking** decisions and backpressure.
- Avoid unbounded waiting queues that hold sockets/connections open and worsen DoS; enforce timeouts, bounded queues, and clean fallbacks.

### 4.5. Algorithm Comparison Table

| Type | Strengths | Weaknesses | When to consider |
| --- | --- | --- | --- |
| **Fixed window** | Easy to understand, few ops. | Boundary bursts. | Basic edge limits where boundary variance is acceptable. |
| **Sliding log** | Exact rolling window. | High timestamp storage cost. | Low-volume/sensitive paths with controlled audit granularity. |
| **Sliding counter** | Approximates rolling window at moderate cost. | Bucket approximation error. | High-key-count RPS/attempt limits. |
| **Token bucket** | Small bursts, steady refill. | Needs atomic state/time. | Login APIs and short-burst request patterns. |
| **Leaky bucket/queue** | Smooths processing rate. | Queue latency can grow. | Backpressure in explicitly budgeted pipelines. |
| **Concurrency semaphore** | Caps parallel expensive tasks. | Does not bound total requests over time. | Resource-constrained hash verification/LDAP/IdP calls. |

**Algorithms do not replace policy**: effectiveness also depends on key design, placement, which requests count, state sharing, and error handling.

## 5. Designing Limit Keys: Who Is Consuming the Budget?

A limiter must answer four questions: **who/what does the key represent, which requests count, which window/algorithm applies, and how are limit breaches answered?**

### 5.1. Common Keys

| Key | Example meaning | Purpose | Limitations |
| --- | --- | --- | --- |
| **Verified source IP** | login:source:<hmac-ip> | Caps high-volume requests from one source. | NAT/CGNAT, VPNs, IPv6 privacy addresses, botnets. |
| **Normalized login identifier** | login:id:<hmac-normalized-id> | Spots targeted brute force against one account/name. | Can be abused for lockout DoS or quota-based enumeration. |
| **IP + identifier** | login:pair:<hmac-source-id> | Isolates one source attacking one user. | Each pair gets its own quota, letting multi-user spraying evade it. |
| **Network/subnet/ASN** | login:network:<derived-id> | Flags shared-infrastructure sources. | False positives; avoid unfair discrimination. |
| **Anonymous browser/session** | login:session:<opaque-id> | Limits repeated tries within one browser session. | Attackers spin up many sessions; watch session fixation/cookies. |
| **Endpoint/global** | login:global | Protects overall CPU/IO budget. | Real users may suffer during major incidents. |
| **Device/risk fingerprint** | login:risk:<opaque-key> | Adds device-behavior signals. | Spoofable; privacy concerns; never use as auth. |

Practical strategies **check multiple budgets together**; exceeding any applicable budget triggers the policy response. No single fixed rate suits every app.

### 5.2. Normalizing Login Identifiers Is Domain Logic, Not Arbitrary String Trimming

If a form takes email addresses, limiter identifier normalization must match authentication rules: trim boundary whitespace per policy, apply Unicode normalization/case-folding as defined by the system, without inventing email rules. For instance, **never** strip dots or `+tag` suffixes across all emails by default, as not every email provider treats them identically.

If account identity depends on a **tenant**, key design must consider whether the tenant is verified: an anonymous user-supplied tenant parameter **has no authentication weight**. Avoid overly broad keys that let one organization's logins throttle another's.

### 5.3. Minimize Identifying Data Stored

Never store plaintext emails or passwords inside Redis keys:

~~~text
Avoid:
  login:email:person@company.example
  login:ip:203.0.113.8
  login:password:guess123

Consider:
  login:id:<HMAC(secret, normalized-identifier)>
  login:source:<HMAC(secret, trusted-ip)>
  login:pair:<HMAC(secret, trusted-ip + separator + normalized-identifier)>
~~~

**HMAC** with a protected secret suits low-entropy guessable inputs far better than plain hashes, though it **does not automatically exempt personal-data obligations**. Manage key rotation, omit inputs/secrets from logs, keep keys out of metrics, and set TTLs on rate-limit state.

Never put passwords inside limiter keys: doing so leaks credentials and gives attackers infinite key-space expansion.

### 5.4. Cardinality: The Cost of Attacker-Controlled Identifiers

An often-missed issue: attackers can submit **millions of distinct usernames**. If every username creates a Redis key without TTL, counters exhaust memory long before any password is guessed.

Mitigations:

- Validate identifier length/format **before building keys**; reject oversized inputs early.
- Enforce **mandatory TTLs** on every key, paired with intentional capacity limits and eviction policies.
- Enforce **global/source budgets** to block traffic before generating excessive identifier keys.
- Cap unique keys per source/context if infrastructure supports it.
- Monitor **distinct keys, memory footprint, evictions, and latency**.
- Never store full request bodies or unnecessary emails in Redis.
- For campaign analytics, use aggregated data with strict retention and RBAC.

### 5.5. Proxies and Trusted IPs

In production:

~~~text
Browser/HTTP client
  → CDN/WAF
  → Reverse proxy
  → Spring Boot instance
~~~

On Servlet, **request.getRemoteAddr()** may only return the reverse proxy's IP. Yet **request.getHeader("X-Forwarded-For")** must not be trusted as the user's IP unless the edge **strips/overwrites client-supplied headers** and the app explicitly trusts that proxy set.

Principles:

1. Define a clear **trusted proxy chain/network boundary**; prevent clients from bypassing proxies directly to the backend when limiters rely on proxies.
2. Trust only forwarded headers normalized and controlled by the edge.
3. Extract **scheme, host, and client IP** accurately across the proxy chain; never blindly split X-Forwarded-For and take the first entry.
4. Never create **quota bypasses** honoring arbitrary client headers like X-Internal-Client or X-RateLimit-Exempt.
5. Test with spoofed headers, multiple proxies, NAT, IPv4/IPv6, and unparseable IPs.
6. Define explicit fallback behavior when no trusted IP is available instead of silently lumping **all** requests into one broken key or bypassing limits entirely.

For IPv6, privacy addresses rotate; if aggregating by /64 prefixes, understand network diversity and false-positive risks. No single subnet mask fits every ISP.

### 5.6. Do Not Turn Username Quotas into Account Enumeration

An anti-pattern:

~~~text
if username exists:
    check counter and possibly return 429
else:
    return 401 immediately

Result:
  429 → attacker learns username exists
  401 → attacker infers username does not exist
~~~

Limiter policies should apply **to the submitted identifier regardless of account existence**, keeping **public responses uniform where account existence must be protected**. Internal risk signals can still track real accounts, provided they never surface as oracles via statuses, Retry-After values, latency, CAPTCHAs, or remaining-attempt counts.

Because **429 differs fundamentally from 401**, returning 429 must depend on policies applied symmetrically across valid/invalid identifiers or source/global budgets, never solely on database user-lookup hits.

## 6. Placement in the Login Pipeline

### 6.1. Pre-Auth Admission vs Post-Auth Observation

A multi-layered flow:

~~~mermaid
sequenceDiagram
    participant C as Browser / HTTP client
    participant E as Edge quota
    participant S as Spring Security
    participant D as Limiter store
    participant A as AuthenticationProvider
    participant L as Audit / risk engine

    C->>E: POST /login + credentials
    E->>E: Global/source budget
    alt Edge out of quota
        E-->>C: 429 or challenge
    else Edge has quota
        E->>S: Forward request
        S->>S: CORS/CSRF and HTTP safety per chain
        S->>D: Admission check per key(s)
        alt App quota exceeded
            D-->>S: DENY + wait hint
            S-->>C: 429 Too Many Requests
        else Admission allowed
            D-->>S: ALLOW
            S->>A: Authenticate credentials
            A-->>S: success / failure
            S->>L: Authentication result event
            S-->>C: Login response per contract
        end
    end
~~~

Relative order among edge, CSRF, rate limiting, and form login **depends on the specific security chain**. For instance, placing a custom filter right before **UsernamePasswordAuthenticationFilter** in Servlet means Spring Security's **CsrfFilter** usually ran earlier. Thus POSTs lacking CSRF get rejected before the app limiter, while the edge still protects aggregate traffic.

### 6.2. Should Every POST /login Request Count?

Distinguish **request attempts** from **authentication failures**:

- **Attempt budget**: checked before password hashing to protect resources. Can count every request reaching admission, whether login succeeds or fails.
- **Failed-login budget**: increments only after the authentication provider rejects credentials; useful for user-level risk signals.
- **Success handling**: may decay/reset certain state per policy, yet resetting all source counters on every successful login lets an attacker use one real account to "wash" quotas.
- **Malformed/CSRF-invalid requests**: may feed edge/global anomaly policies, yet should not increment an identifier's password-failure count before reaching the provider.
- **MFA failures**: need separate quotas per factor and channel, not just passwords.
- **OAuth2/OIDC callback failures**: have dedicated state/PKCE checks; do not treat every callback as a username/password attempt.

**Never increment an account's failure counter when a request fails at CsrfFilter** if that lets attackers lock someone else's account via tokenless POSTs.

### 6.3. Placing the Filter Too Early or Too Late

**Too early**: the limiter reads login form bodies before request-size limits apply, parses identifiers on every request, or blocks CORS preflight/GET /csrf so browsers cannot log in.

**Too late**: checking quotas only inside failure handlers after BCrypt/Argon2, LDAP, or IdP calls already ran. That slows subsequent requests yet **fails to shield the current request's compute**.

A sensible Servlet placement:

~~~text
Edge quota → HTTP firewall / CORS / CSRF
       → Custom admission filter (POST /login only)
       → UsernamePasswordAuthenticationFilter
       → AuthenticationManager/Provider
       → Success/Failure handler + audit
~~~

In WebFlux, a **WebFilter** using Mono/Flux must never block the event loop and must not read/consume the request body without proper caching.

### 6.4. Match Only Real Login Endpoints

Do not equate:

~~~text
GET /login                       → HTML login page
GET /csrf                        → Issues token for anonymous browsers
OPTIONS /login                   → CORS preflight if cross-origin
POST /login                      → Form credential authentication
POST /api/auth/token             → Possible separate API auth
POST /oauth2/authorization?...   → Flow-dependent, often GET redirect
GET /login/oauth2/code/*         → OIDC/OAuth2 callback, typically GET
POST /mfa/verify                 → Additional factor verification
POST /password/reset             → Recovery
~~~

Each endpoint has a different threat model. A filter capping **POST /login** does not automatically protect **token issuance, password reset, OTP verification, or IdP callbacks**; each needs dedicated quotas and validation.

Specifically, **OPTIONS preflight is not a login attempt**. Counting OPTIONS as login tries can break SPAs before authentication even begins.

## 7. HTTP 429, Retry-After, and Error Contracts

### 7.1. 429 Is Not an Authentication Failure

An illustrative response when quota is exceeded:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json; charset=UTF-8
Cache-Control: no-store
Retry-After: 30

{"code":"TOO_MANY_REQUESTS","message":"Too many requests. Please try again later."}
~~~

**Retry-After: 30** is a **30-second** wait hint for this app scenario, **not a universal constant**. Retry-After can be delta-seconds or an HTTP-date. Wait duration must come from limiter policy, never client-supplied values.

Never return fields like **userExists, accountLockedUntil, passwordAttemptsRemaining, or accountRiskScore** to unauthenticated requests simply because the limiter knows them.

### 7.2. Distinguishing 401/403/429/5xx

| Response | Typical meaning | Defense |
| --- | --- | --- |
| **401 Unauthorized** | Invalid credentials or unauthenticated client per API contract. | Generic public message; hide account status. |
| **302 → /login?error** | HTML form login failure per default/custom Spring Security. | Generic redirect without identifiers/exceptions. |
| **403 Forbidden** | Missing/invalid CSRF token or insufficient authorization. | Separate layers in logs; never disable CSRF. |
| **429 Too Many Requests** | Rate-limit policy out of quota. | Hints that avoid enumeration and support fair retries. |
| **503 Service Unavailable** | Limiter/IdP/DB dependency down or service overloaded per design. | Generic public response; classify operational errors. |
| **Other 5xx** | Unexpected system error. | Never log credentials; never turn into account-existence hints. |

Only return 429 on a **valid quota decision**. Exceptions from Redis should not blindly map to 429 without an actual quota breach, as that misrepresents semantics and masks outages.

### 7.3. RateLimit Headers

APIs may emit rate-limit metadata (such as standardized RateLimit fields supported by the platform/spec version) to guide client retries. On **unauthenticated login**, however, overly granular per-account metadata can reveal which account is throttled.

Consider exposing only **coarse source/global quota** info or an appropriate Retry-After, avoiding revealing remaining password tries for an arbitrary username.

RateLimit headers vary across specs, versions, and systems; never assume Spring Security automatically emits a default set.

### 7.4. UX for Legitimate Users

- Clearly explain that **requests are temporarily paused** and offer a retry path when ready.
- Avoid wiping non-secret form fields on 429, yet **never store passwords in URLs, analytics, or localStorage**.
- Never infinitely auto-retry password submissions after HTTP 429.
- When Retry-After is present, the UI can briefly disable submit while keeping help/recovery accessible.
- Provide support/step-up paths for real users caught by NAT or incidents instead of silent dead ends.
- If explaining an account lock, use a verified channel; entering an identifier does not prove ownership.
- Ensure accessibility: use proper alert roles (e.g., role=alert) and avoid trapping users in CAPTCHA loops.

### 7.5. Caching, Cookies, and 429 Responses

Login-related responses should carry **Cache-Control: no-store** so proxies/browsers never cache session-sensitive statuses/tokens. Limiters should not reset session cookies or CSRF tokens merely because quota ran out unless explicitly designed to.

A 429 can fire pre-authentication; the frontend must never infer that an account **exists, had the wrong password, was logged out, or is locked** from status alone.

## 8. Distributing Counters Across Multiple Instances

### 8.1. Why a Per-Pod ConcurrentHashMap Falls Short

Suppose four instances sit behind a load balancer:

~~~text
Client → Load Balancer
          ├── Spring A → local counter A
          ├── Spring B → local counter B
          ├── Spring C → local counter C
          └── Spring D → local counter D
~~~

If each instance allows **10 attempts/minute/key**, a sender can reach well above **10 attempts/minute** across instances. Sticky sessions group some traffic per instance yet **provide no cluster-wide guarantee**; autoscaling, failovers, and multiple client sessions break consistency.

A shared limiter can use Redis or a centralized quota service, provided:

1. **Atomic read-modify-write** on counters/buckets.
2. **TTL/expiration** on keys and bounded memory.
3. **Consistent clocks/time windows** or explicit drift handling.
4. **Request/key idempotency** if architecture includes retries or at-least-once delivery.
5. **Monitoring** of latency, unavailability, memory evictions, and allow/reject counts.
6. **Fail-open/fail-closed/degraded policies** backed by threat modeling.
7. **No passwords/credentials** stored in the limiter store.

### 8.2. Redis INCR Followed by EXPIRE Is Not Automatically Atomic

Anti-pattern:

~~~text
GET current value
IF current < limit:
  INCR counter
  EXPIRE counter 60 seconds
ALLOW
~~~

Two concurrent requests can both observe a low value and both pass. Or if INCR succeeds and the process crashes before EXPIRE, the key persists indefinitely.

A **Redis Lua script** can execute increment + TTL setup + quota check as **one atomic operation**:

~~~lua
-- KEYS[1]: normalized/HMAC key including policy scope.
-- ARGV[1]: TTL in milliseconds, e.g., 60000.
-- ARGV[2]: maximum count allowed in the window.
local total = redis.call("INCR", KEYS[1])

if total == 1 then
    redis.call("PEXPIRE", KEYS[1], tonumber(ARGV[1]))
end

local ttl = redis.call("PTTL", KEYS[1])
local allowed = 0

if total <= tonumber(ARGV[2]) then
    allowed = 1
end

return { allowed, ttl, total }
~~~

This illustrates a **first-hit window** starting on the first request, **not an exact sliding window** or calendar-aligned fixed window. Manage TTLs per policy. Lua makes the sequence atomic relative to other requests on the same Redis primary, yet does not by itself solve failover, replication lag, network timeouts, multi-region partitions, or identity spoofing.

**Risk to weigh:** INCR still increments on over-quota requests. Keep TTL fixed on initial creation rather than extending TTL on every blocked request, so continuous spam cannot permanently lock a source. Escalating penalties require separate design and DoS review.

### 8.3. Atomic Multi-Key Limits

When POST /login must pass **source**, **identifier**, **source+identifier**, and **global** quotas, sequential calls have subtle semantics:

~~~text
ALLOW source → consumes 1 token
DENY identifier → request never reaches authentication

Outcome: source token was spent even though another budget rejected the request.
~~~

That can be **acceptable** if policy intentionally counts admission attempts across layers, provided it is documented. If **all-or-nothing** semantics across buckets are required, evaluate atomic multi-key scripts/transactions, Redis Cluster hash-slot constraints, and distributed consistency.

Never treat **two separate Redis commands** as an automatic transaction. Across shards or regions, strict global quotas cannot be promised without stronger coordination and latency trade-offs.

### 8.4. Choosing Fail-Open, Fail-Closed, or Degraded Mode

Suppose the limiter store temporarily stops responding. Three common choices:

| Policy | Behavior | Risk |
| --- | --- | --- |
| **Fail-open** | Allows requests through while limiter is unavailable. | Opens an abuse window right during an outage. |
| **Fail-closed** | Rejects requests whenever quota cannot be verified. | Can block all real users from logging in during a Redis outage. |
| **Degraded mode** | Applies local/global emergency limits or fallback controls. | Requires caps, TTLs, metrics, and consistent design; less exact than shared store. |

No single choice fits every app. High-risk services may fail closed on risky paths with support fallbacks; availability-critical services may use temporary local caps with alerts.

Distinguish **limiter unavailable** from **quota DENIED** in logs/metrics. Never return "too many user attempts" when Redis is simply down.

### 8.5. Timeouts, Connection Pools, and New Costs Introduced by Limiters

A limiter itself can become a bottleneck:

- Redis network timeouts tying up threads/coroutines.
- One request hitting multiple keys/transactions; bots inflating key cardinality.
- Quota service overload slowing every login.
- Driver auto-retries multiplying operations during brownouts.
- Metrics tagged with username/IP causing high cardinality and leaks.
- Long counter TTLs retaining personal data longer than needed.
- Redis evictions silently wiping quotas; know the memory eviction policy.
- Gateway/edge already blocked a request yet misrouting still hits the app store.

Set proper **timeouts, budgets, connection pools, and circuit breakers**. In WebFlux, the limiter client must be **nonblocking end-to-end**, never invoking blocking Redis drivers on the event loop.

## 9. Servlet: Integrating a Pre-Auth Rate Limiter into Spring Security

Example goal: **block over-quota POST /login requests before UsernamePasswordAuthenticationFilter processes credentials**, while keeping **CsrfFilter**, formLogin, session fixation protection, and failure handling intact.

### 9.1. Decoupling the Admission Interface from the Backend

Java 17+ illustrative contract:

~~~java
// AdmissionDecision.java
public record AdmissionDecision(
        boolean allowed,
        long retryAfterSeconds) {

    public static AdmissionDecision allow() {
        return new AdmissionDecision(true, 0);
    }

    public static AdmissionDecision reject(long waitSeconds) {
        return new AdmissionDecision(false, Math.max(1, waitSeconds));
    }
}

// LoginAdmissionService.java
public interface LoginAdmissionService {
    AdmissionDecision tryAcquire(String key);
}

// ClientSourceResolver.java
import jakarta.servlet.http.HttpServletRequest;

public interface ClientSourceResolver {
    String sourceKey(HttpServletRequest request);
}
~~~

These types are **only interfaces/records**, with no Redis implementation or bean wiring yet. In production:

- **LoginAdmissionService** must use a shared/atomic quota store or equivalent policy.
- **ClientSourceResolver** must derive sources via trusted proxy config and may HMAC/pseudonymize keys.
- Never return account-existence clues from a quota decision.
- Define **backend timeout and unavailable** policies rather than assuming only ALLOW/DENY.
- Include clear environment/route/policy-version key prefixes so services do not consume each other's quotas.

For single-instance local tests, a fake in-memory limiter can test **routing/HTTP contracts**, yet must never be treated as a distributed production solution.

### 9.2. OncePerRequestFilter Limiting Only POST /login

~~~java
import java.io.IOException;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.web.filter.OncePerRequestFilter;

public final class LoginAdmissionFilter extends OncePerRequestFilter {

    private final LoginAdmissionService admission;
    private final ClientSourceResolver sourceResolver;

    public LoginAdmissionFilter(
            LoginAdmissionService admission,
            ClientSourceResolver sourceResolver) {
        this.admission = admission;
        this.sourceResolver = sourceResolver;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        boolean loginPost =
                "POST".equalsIgnoreCase(request.getMethod())
                && "/login".equals(request.getServletPath());

        if (!loginPost) {
            chain.doFilter(request, response);
            return;
        }

        String sourceKey = sourceResolver.sourceKey(request);
        AdmissionDecision decision = admission.tryAcquire(
                "login:source:" + sourceKey);

        if (!decision.allowed()) {
            response.setStatus(429);
            response.setContentType("application/json;charset=UTF-8");
            response.setHeader("Cache-Control", "no-store");
            response.setHeader(
                    "Retry-After",
                    Long.toString(Math.max(1, decision.retryAfterSeconds())));
            response.getWriter().write(
                    "{\"code\":\"TOO_MANY_REQUESTS\","
                    + "\"message\":\"Too many requests. "
                    + "Please try again later.\"}");
            return;
        }

        chain.doFilter(request, response);
    }
}
~~~

Safety properties of this illustrative filter:

1. Applies strictly to **POST /login**, ignoring GET /login, GET /csrf, and OPTIONS /login.
2. Does not read the **request body**, log passwords, or parse usernames inside the filter.
3. Performs no authentication, calls no password encoder, and creates no authenticated principal.
4. On quota exhaustion, responds **429** and stops the chain; when permitted, delegates to Spring Security.
5. Neither creates user sessions nor clears cookies solely due to 429.
6. Abstracts the backend behind an interface, avoiding mistaking a local ConcurrentHashMap for distributed rate limiting.

**Limitations of this example:** `getServletPath()` may need adjustment for servlet mappings, context paths, proxy path rewriting, or custom loginProcessingUrls. This targets **one specific form login endpoint**, not a universal matcher for every application.

### 9.3. Adding the Filter Before UsernamePasswordAuthenticationFilter

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication
        .UsernamePasswordAuthenticationFilter;

@Configuration
class ServletLoginRateLimitSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            LoginAdmissionService admission,
            ClientSourceResolver sourceResolver) throws Exception {

        LoginAdmissionFilter limiter =
                new LoginAdmissionFilter(admission, sourceResolver);

        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/csrf", "/assets/**")
                            .permitAll()
                        .anyRequest().authenticated())
                .formLogin(form -> form.permitAll())
                .csrf(Customizer.withDefaults())
                .addFilterBefore(
                        limiter,
                        UsernamePasswordAuthenticationFilter.class)
                .build();
    }
}
~~~

**Do not also register LoginAdmissionFilter as a global servlet filter** via @Component or FilterRegistrationBean alongside addFilterBefore, or it can run outside the security chain or execute twice. Here, the filter is **instantiated strictly within the security chain configuration**.

In Spring Security Servlet's standard order, CsrfFilter runs before UsernamePasswordAuthenticationFilter; placing the admission filter right before the login filter checks quotas **after CSRF**, yet **before credential verification**. Thus:

~~~text
POST /login missing CSRF
  → CsrfFilter rejects
  → Does not hit this filter's admission counter

POST /login with valid CSRF, quota exceeded
  → LoginAdmissionFilter returns 429
  → Skips PasswordEncoder verification

POST /login with valid CSRF, quota available
  → UsernamePasswordAuthenticationFilter processes credentials
  → Normal failure/success handlers execute
~~~

**Edge/global quotas** should still cap total volume including CSRF-rejected floods. If using custom authentication filters or multiple SecurityFilterChains, test actual ordering rather than assuming addFilterBefore covers every auth path.

### 9.4. Source IP: Test-Only Example

~~~java
// Local illustration only; production must enforce trusted proxy policies.
ClientSourceResolver localSource =
        request -> request.getRemoteAddr();
~~~

Behind a reverse proxy, remote address may be the proxy IP, causing users to share one quota. Yet blindly reading `request.getHeader("X-Forwarded-For")` is worse because attackers can spoof that header.

Production setups require **trusted forwarding configuration at the edge**, verified source extraction, IP normalization/HMAC, and explicit fallbacks. Never store raw IPs indefinitely in metrics or Redis.

### 9.5. What If Limiting by Username Is Needed?

Using IP/source in a pre-auth filter avoids parsing form bodies. When identifier-level limits are needed:

- In **Servlet**, `request.getParameter("username")` can read form fields, provided request size limits, content type, encoding, and body caching are accounted for. Never log raw request parameters.
- In **WebFlux**, reading DataBuffers/formData directly inside a WebFilter can **consume the request body** before authentication and break the pipeline; use managed body caching or observe outcomes in the provider/failure event.
- Never treat an **unauthenticated username** as proof an account exists.
- Normalize identifiers identically to the authentication provider.
- Apply quotas to **both existing and non-existing identifiers** to curb enumeration.
- Keep identifier limiters as an **extra layer** alongside source/global budgets, never a replacement.

You can wrap a **custom authentication manager/provider** to enforce identifier policies before password hashing, taking care not to break session strategies or authentication events.

### 9.6. Post-Provider Failed-Login Events

Spring Security publishes **authentication failure events** in standard setups; these can drive audits or failure counters. Verify your app publishes events and maps exception types accurately.

~~~java
import org.springframework.context.event.EventListener;
import org.springframework.security.authentication.event
        .AuthenticationFailureBadCredentialsEvent;
import org.springframework.stereotype.Component;

@Component
class LoginFailureObserver {

    private final LoginRiskRecorder recorder;

    LoginFailureObserver(LoginRiskRecorder recorder) {
        this.recorder = recorder;
    }

    @EventListener
    void onBadCredentials(AuthenticationFailureBadCredentialsEvent event) {
        // Never log raw credentials or Authentication.toString().
        recorder.recordFailure(
                event.getAuthentication().getName());
    }
}

// Illustrative interface; implementation needs normalization, HMAC, and TTL.
interface LoginRiskRecorder {
    void recordFailure(String submittedIdentifier);
}
~~~

**Warning:** The identifier obtained from Authentication is **unverified caller-supplied input**. Implementations must never log plaintext emails/passwords or use unverified counters to lock an account permanently. If synchronous Redis writes inside an event listener stall or fail, they can slow or break logins; consider bounded async processing with queue limits and monitoring.

Never rely solely on this event to save CPU: **PasswordEncoder has already executed** by the time a failure event fires. Pre-auth admission remains necessary.

## 10. WebFlux: Rate Limiting Without Blocking the Event Loop

In **Spring WebFlux/Reactive**, requests flow through **WebFilters** inside SecurityWebFilterChain. Quota checks must return **Mono<AdmissionDecision>** or an equivalent nonblocking Publisher, avoiding blocking drivers or Thread.sleep.

### 10.1. Reactive Interfaces

~~~java
import reactor.core.publisher.Mono;

public interface ReactiveLoginAdmissionService {
    Mono<AdmissionDecision> tryAcquire(String key);
}

public interface ReactiveSourceResolver {
    String sourceKey(
            org.springframework.web.server.ServerWebExchange exchange);
}
~~~

You can reuse the **AdmissionDecision** record from Servlet since it is pure data; **never reuse HttpServletRequest or OncePerRequestFilter** in WebFlux.

Use reactive Redis clients, nonblocking quota services, or nonblocking caches as appropriate. **Wrapping `Mono.just(blockingRedisCall())` does not make a blocking call nonblocking** — the blocking call executes before Mono is constructed.

### 10.2. WebFilter for POST /login

~~~java
import java.nio.charset.StandardCharsets;

import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.server.reactive.ServerHttpResponse;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;

import reactor.core.publisher.Mono;

public final class ReactiveLoginAdmissionWebFilter implements WebFilter {

    private final ReactiveLoginAdmissionService admission;
    private final ReactiveSourceResolver sourceResolver;

    public ReactiveLoginAdmissionWebFilter(
            ReactiveLoginAdmissionService admission,
            ReactiveSourceResolver sourceResolver) {
        this.admission = admission;
        this.sourceResolver = sourceResolver;
    }

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange,
            WebFilterChain chain) {

        boolean loginPost =
                exchange.getRequest().getMethod() == HttpMethod.POST
                && "/login".equals(exchange.getRequest()
                        .getPath().pathWithinApplication().value());

        if (!loginPost) {
            return chain.filter(exchange);
        }

        String key = "login:source:"
                + sourceResolver.sourceKey(exchange);

        return admission.tryAcquire(key).flatMap(decision -> {
            if (decision.allowed()) {
                return chain.filter(exchange);
            }

            ServerHttpResponse response = exchange.getResponse();
            response.setStatusCode(HttpStatus.TOO_MANY_REQUESTS);
            response.getHeaders().setContentType(
                    MediaType.APPLICATION_JSON);
            response.getHeaders().setCacheControl("no-store");
            response.getHeaders().set(
                    "Retry-After",
                    Long.toString(Math.max(
                            1, decision.retryAfterSeconds())));

            byte[] body = (
                    "{\"code\":\"TOO_MANY_REQUESTS\","
                    + "\"message\":\"Too many requests.\"}"
                    ).getBytes(StandardCharsets.UTF_8);

            return response.writeWith(Mono.just(
                    response.bufferFactory().wrap(body)));
        });
    }
}
~~~

This WebFilter **does not read the request body**, matches only POST /login, and returns a Mono. When quota remains, it calls **chain.filter(exchange)**; when exhausted, it writes 429 and halts authentication. Exceptions from the admission service **are not caught here**: enforce an explicit fail-open/closed/degraded policy in the service or error-handling layer instead of silently turning every exception into DENY.

### 10.3. Registering in the Right SecurityWebFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive
        .EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.config.web.server
        .SecurityWebFiltersOrder;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveLoginRateLimitSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http,
            ReactiveLoginAdmissionService admission,
            ReactiveSourceResolver sourceResolver) {

        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers("/csrf", "/assets/**").permitAll()
                        .anyExchange().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .addFilterBefore(
                        new ReactiveLoginAdmissionWebFilter(
                                admission, sourceResolver),
                        SecurityWebFiltersOrder.FORM_LOGIN)
                .build();
    }
}
~~~

This targets **Reactive formLogin**, not Servlet. **Never register the same filter both as a global WebFilter bean and via SecurityWebFilterChain** unless you want duplicate execution or misplaced boundaries.

Verify ordering across **CORS, CSRF, admission filter, and form login**. If using custom JSON login, SSO/OIDC, or another path, place the filter before the **actual authentication mechanism** using matching security order and path rules.

### 10.4. Never Use Blocking Calls on the Event Loop for Counters

Anti-pattern:

~~~java
// NEVER invoke a blocking Redis driver on the WebFilter event loop.
long count = blockingRedisTemplate.opsForValue()
        .increment("login:source:...");
return Mono.just(count <= 10);
~~~

In WebFlux, this stalls the event loop and increases latency for unrelated requests right when the login endpoint is under attack.

Use **ReactiveRedisTemplate**, reactive Redis drivers, or nonblocking services returning Mono with timeouts and risk policies. If forced to wrap a blocking library, offload to a bounded scheduler **only after evaluating concurrency, queue bounds, and overload behavior**; never treat subscribeOn as a complete rate-limiter solution.

### 10.5. Do Not Block GET /csrf or OPTIONS as Password Attempts

A cross-origin SPA needs:

~~~text
GET /csrf          → Issues token to unauthenticated browser
OPTIONS /login     → Browser checks CORS preflight
POST /login        → Actual login attempt
~~~

Section 10.2's limiter only counts POST /login. Since GET /csrf can still be abused to churn anonymous sessions, a **separate edge/global budget** can protect it. Distinguish **token-issuance abuse** from **failed password attempts**, and never lock accounts over GET /csrf.

### 10.6. WebFlux and Context-Driven State

When recording failed-login outcomes for risk scoring:

- Never read a principal from Reactor Context on an unauthenticated request and treat it as the account owner.
- Pass **normalized, data-protected** identifiers without leaking raw passwords in events/logs.
- Hook cleanly inside ReactiveAuthenticationManager/failure handlers without double-counting events.
- Ensure Mono error/cancellation paths release concurrency permits.
- If using delayed backoff, never block; use bounded scheduling without holding connections open indefinitely.
- Distinguish admission 429 from login failure 401 and CSRF 403.

## 11. Interacting with CSRF, CORS, Sessions, and Security Headers

Rate limiting is only **one defense layer**. Misconfiguring a limiter in ways that break CSRF, cookies/sessions, or CORS leaves the app harder to use without stopping attacks.

### 11.1. Login CSRF Differs from Credential Stuffing

**Login CSRF**: an external site tries to force a victim's browser to send **POST /login into the attacker's account** or an unintended login state. The core trait is **an unintended request**, not high request volume.

**Credential stuffing**: bulk credential guessing to find valid pairs. It can run from non-browser HTTP clients immune to SOP/CORS and obtain valid CSRF tokens whenever /csrf is open to anonymous sessions.

Thus:

~~~text
CSRF token → stops forged unsafe browser requests
Rate limiting → controls request rate/source/risk
Authentication → verifies credentials
Authorization → enforces authenticated principal permissions
Session controls → protects and terminates sessions
~~~

Never replace CsrfFilter with rate limiting, and never use CsrfFilter as a brute-force counter.

### 11.2. A Bot Can Fetch a CSRF Token and Submit Valid Login Requests

Suppose the backend allows anonymous callers:

~~~text
GET /csrf     → token + anonymous session cookie
POST /login   → sends session cookie + token + credentials
~~~

This contract is required for session-cookie forms/SPAs. An HTTP client can automate these exact steps to try credentials, proving **CSRF does not verify human presence**.

Instead of blocking GET /csrf outright, apply **separate anonymous-session-issuance budgets** at the edge when appropriate, capping global and per-source session creation. Never prevent real users from obtaining pre-login tokens; overly strict /csrf limits break login completely.

### 11.3. OPTIONS Preflight Is Not a Login Attempt

An SPA at **https://app.example.com** calling **https://api.example.com** sends:

~~~http
OPTIONS /login HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

Preflights normally **omit session cookies** and carry no passwords. If a limiter counts OPTIONS as a login failure or rejects OPTIONS for missing authentication, browsers never send the actual POST.

Run CORS before cookie-dependent filters/gateway rules. Login limiters should evaluate only **actual POSTs**; the edge can separately shield against OPTIONS floods without polluting failed-login counters.

### 11.4. Gateway 429s Must Also Carry CORS Headers When Frontends Need to Read Them

Suppose the Spring backend sets CORS accurately, yet a CDN/WAF returns **429 before reaching Spring** without:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
~~~

The browser blocks JavaScript from reading the 429 response. The frontend sees a **CORS error or network error** instead of TOO_MANY_REQUESTS, often triggering unwanted retries.

If the API supports **credentialed cross-origin SPAs**, edge error responses must also return matching CORS headers **for allowed origins**, never reflecting arbitrary Origins or pairing wildcard Allow-Origin with credentials.

### 11.5. Servlet CORS Opening Only to the Official Frontend

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ServletLoginCorsConfiguration {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of("https://app.example.com"));
        config.setAllowedMethods(List.of("GET", "POST"));
        config.setAllowedHeaders(
                List.of("Content-Type", "X-CSRF-TOKEN"));
        config.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/csrf", config);
        source.registerCorsConfiguration("/login", config);
        return source;
    }
}
~~~

In HttpSecurity, integrate the source via **cors(Customizer.withDefaults())** or architectural equivalent. This does not replace rate-limiter filters, open CORS to all endpoints, or allow credentials with wildcard origins.

### 11.6. Reactive CORS Using the WebFlux Source

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive
        .UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveLoginCorsConfiguration {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of("https://app.example.com"));
        config.setAllowedMethods(List.of("GET", "POST"));
        config.setAllowedHeaders(
                List.of("Content-Type", "X-CSRF-TOKEN"));
        config.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/csrf", config);
        source.registerCorsConfiguration("/login", config);
        return source;
    }
}
~~~

In SecurityWebFilterChain:

~~~java
// Add to ServerHttpSecurity in the Reactive app:
http.cors(cors -> cors.configurationSource(corsConfigurationSource()));
~~~

**Never mix Servlet CORS classes with the reactive package**. When both a gateway and Spring WebFlux manage CORS, inspect actual responses across layers to avoid duplicate headers or conflicting policies.

### 11.7. SameSite, Secure, HttpOnly, and Session Fixation

Sample session cookie:

~~~http
Set-Cookie: __Host-APPSESSION=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

These flags protect the session, yet:

- **Secure** and **HSTS** protect HTTPS transport in browsers, without reducing POST /login volume from HTTP clients.
- **HttpOnly** stops normal JS from reading session cookies, without blocking browsers from sending eligible cookies.
- **SameSite** reduces certain cross-site cookie-bearing requests, without replacing CSRF tokens or distinguishing humans from bots.
- **Session fixation protection** rotates/guards session IDs upon authentication, without capping password tries.
- **Maximum concurrent sessions** limits active authenticated sessions per policy, without blocking thousands of wrong-password tries.

A limiter must never use **the mere presence of a session cookie** as proof of authentication: anonymous sessions can be created solely to hold CSRF tokens.

### 11.8. CSP, Clickjacking, and XSS Do Not Solve Password Spraying

CSP on the **HTML login document** might look like:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; form-action 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
~~~

This policy is illustrative; tune it when legitimate SSO redirects or external assets exist. **frame-ancestors** mitigates clickjacking and **form-action** constrains form targets on that document; neither prevents HTTP clients from testing credentials in bulk.

**CSP neither replaces CSRF tokens nor acts as a rate limiter.** Same-origin XSS can still execute requests in the user's context; handle input/output encoding, script trust, and authorization separately.

### 11.9. HTTP Firewall and URL Normalization

Spring Security's **StrictHttpFirewall** and its reactive counterpart reject abnormal request paths and methods. Attackers may try to **bypass endpoint matchers** via path encoding or proxy rewriting:

~~~text
POST /login
POST //login
POST /login/
POST /app/login
POST /login%2F...
~~~

Not all of these URLs are permitted by Spring; they illustrate **normalization mismatches between gateways, servlet containers, firewalls, and limiters**. If a limiter only matches one form while an auth filter accepts another, requests slip past quotas.

Design requirements:

- Share **the exact same canonical endpoint/method** across edge and app.
- Verify path rewriting, context paths, trailing slashes, query strings, case sensitivity, and encoded separators.
- Keep strict HTTP firewall rules intact rather than relaxing dangerous paths just to make matchers match.
- Test that **rejected paths** never secretly invoke authentication.
- Never exempt rate limiting based on unverified query parameters like redirectUri, tenant, or scope.

## 12. Testing Servlet: Quotas and Security Chains Must Not Break Each Other

**MockMvc** works well for testing filter routing, statuses, and Servlet security interactions. To verify **true distributed/atomic behavior**, add integration tests against a real quota store and multi-instance setup.

### 12.1. Required Behavior Matrix

| Scenario | Expected outcome |
| --- | --- |
| GET /login | Renders login page without spending POST-login attempt quota. |
| GET /csrf | Allows anonymous token fetch per policy; never counts as a failed password. |
| Valid OPTIONS /login | Does not consume login attempts; handles CORS preflight. |
| POST /login without CSRF | Rejected by CsrfFilter when enabled; creates no authenticated principal. |
| POST /login with CSRF + quota left | Continues to authentication filter. |
| POST /login with CSRF + quota exhausted | Returns **429**; authentication provider/password hash is never invoked. |
| Existing vs missing identifier | Quotas/public responses never accidentally leak account existence. |
| POST /logout | Not miscounted by a POST /login-only limiter. |
| One IP across many users | Source budget caps excessive tries even with varying identifiers. |
| One identifier across many IPs | Identifier budget/risk policy spots aggregate pattern as designed. |
| Concurrent instances | Shared/atomic quota enforced consistently within defined guarantees. |
| Redis timeout | Follows fail-open/closed/degraded policy; logs separate store errors from quota exceeded. |
| Browser SPA gets 429 at gateway | Actual response has valid CORS if frontend needs to read status. |
| GET /login after 429 | Retry/help/recovery paths stay usable; real users are not permanently locked out. |

### 12.2. Testing 429 with a Fake Limiter

A minimal test configuration for **the Java classes in section 9**:

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration
class DenyAllLoginAdmissionTestConfig {

    @Bean
    @Primary
    LoginAdmissionService denyAllLoginAttempts() {
        return key -> AdmissionDecision.reject(30);
    }
}
~~~

Strictly for **test configurations**, this bean returns DENY for every POST /login. It is **not a production limiter** and must never ship in normal runtime profiles.

A MockMvc test class exercising section 9's filter chain:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@Import(DenyAllLoginAdmissionTestConfig.class)
class ServletLoginAdmissionMvcTest {

    @Autowired MockMvc mvc;

    @Test
    void validCsrfButQuotaExceededReturns429() throws Exception {
        mvc.perform(post("/login")
                .with(csrf())
                .param("username", "test-user")
                .param("password", "test-secret"))
            .andExpect(status().isTooManyRequests())
            .andExpect(header().string("Retry-After", "30"));
    }

    @Test
    void missingCsrfIsRejectedBeforeAdmission() throws Exception {
        mvc.perform(post("/login")
                .param("username", "test-user")
                .param("password", "test-secret"))
            .andExpect(status().isForbidden());
    }

    @Test
    void loginPageIsNotSubjectToPostLimiter() throws Exception {
        mvc.perform(get("/login"))
            .andExpect(status().isOk());
    }
}
~~~

**Key assumptions**:

- The test app uses the generated form-login page or a **GET /login** returning 200; update the GET assertion if using custom redirects/pages.
- A ClientSourceResolver bean exists in the test context; add a test bean if missing.
- The chain places CsrfFilter before the custom limiter as in section 9, with **no earlier filter/gateway blocking first**.
- `@Primary` overrides LoginAdmissionService only when the real bean is wired compatibly.
- This test proves **limiter routing and HTTP status**, not that the provider stayed uncalled. Add spy/metrics integration tests to confirm rejection occurs **before password verification**.
- In tests, **with(csrf())** is a spring-security-test helper and does not reflect the full browser/session cookie lifecycle.

### 12.3. Testing Allow and Deny in the Same Flow

Beyond a DENY-only test, add a deterministic counter fake:

~~~text
Quota for test key: 2 attempts
Request 1 + valid CSRF → allowed into authentication
Request 2 + valid CSRF → allowed into authentication
Request 3 + valid CSRF → 429
Request 4 after test clock advances past window → allowed
~~~

Use a **controllable test clock**, never Thread.sleep for TTLs. Assert separately:

1. Counters do not increment on GET/OPTIONS.
2. Valid POST attempts consume quota per policy.
3. DENIED requests never call AuthenticationManager/PasswordEncoder.
4. Success/failure handlers still run when ALLOWED.
5. 429 bodies/headers omit usernames, exceptions, and account statuses.
6. CSRF 403s do not turn into 429s at this filter position.

### 12.4. Testing Multi-Key Quota Approval

If checking both IP/source and identifier:

~~~text
Source A tries test-1, test-2, test-3:
  → Source budget triggers.

Account test-1 tried from sources A, B, C:
  → Identifier/risk policy catches aggregate pattern (per design).

Non-existent identifier tried identically to existing account:
  → No differing public code/throttle solely from existence.
~~~

Run using **non-real test fixtures**. Avoid tests that cause production lockouts or DoS-level traffic.

## 13. Testing WebFlux and Distributed Stores

### 13.1. WebTestClient for 429 and CSRF

With Spring Security Test WebFlux:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;

import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;

// Illustrative snippet in a test with WebTestClient bound to the app.
// Test ReactiveLoginAdmissionService always returns reject(30).

webTestClient
    .mutateWith(csrf())
    .post().uri("/login")
    .contentType(MediaType.APPLICATION_FORM_URLENCODED)
    .body(BodyInserters.fromFormData(
            "username", "test-user")
            .with("password", "test-secret"))
    .exchange()
    .expectStatus().isEqualTo(HttpStatus.TOO_MANY_REQUESTS)
    .expectHeader().valueEquals("Retry-After", "30");

webTestClient
    .post().uri("/login")
    .contentType(MediaType.APPLICATION_FORM_URLENCODED)
    .body(BodyInserters.fromFormData(
            "username", "test-user")
            .with("password", "test-secret"))
    .exchange()
    .expectStatus().isForbidden();
~~~

**Prerequisites:** A fake reactive limiter is injected; CsrfWebFilter runs before the admission filter, and the chain matches POST /login as expected. Custom filter ordering can alter statuses and must be tested against real config.

WebTestClient mock csrf() **does not verify** atomic Redis quotas, cookie rules, or browser CORS. Verify those separately in staging.

### 13.2. Reactive Tests Must Prove Nonblocking Event-Loop Execution

Beyond statuses, verify via tests/metrics:

- The limiter uses a **nonblocking Redis client** and never calls blocking drivers on the event loop.
- Slow/unavailable Redis never stalls unrelated requests.
- Error/cancellation paths release concurrency permits/connections when used.
- No blocking sleeps appear inside reactive chains.
- Thousands of pending Monos do not pile up under overload.
- Timeouts and degraded decisions surface clearly in logs/metrics.
- 429 responses write cleanly when the publisher emits DENY.

A fake `Mono.just(reject)` only verifies **control flow**, not the nonblocking behavior of production drivers.

### 13.3. Redis Integration Testing

With a real Redis store or authorized container test environment, verify:

1. Test keys use isolated prefixes, short TTLs, and no PII.
2. Send a **bounded** burst of concurrent requests to the same key across workers.
3. Confirm ALLOW counts never exceed quota within defined atomic guarantees.
4. Confirm TTL is set on creation so no key lives forever.
5. Test expiration using a **fake clock if algorithm permits**, or a short, controlled wait in integration tests.
6. Test key cardinality and memory with varying identifiers; verify bounded growth.
7. Simulate Redis unavailability/timeouts and inspect fail-open/closed/degraded handling.
8. Test multiple Spring instances behind a load balancer to catch per-pod quota multiplication.
9. Where failover/replication exists, document actual consistency guarantees rather than assuming strict global quotas.
10. Verify exported allow/reject/error/latency metrics never carry raw usernames or IPs as labels.

For section 8's Lua script, atomicity holds **on the same Redis primary under consistent key policies**. Single-instance tests do not prove cross-region behavior.

### 13.4. Real Browser Testing with DevTools

In **Network** and **Application/Storage**:

1. Open the login page and verify a valid CSRF token is present.
2. Submit wrong test credentials within quota; observe **401 or 302** per contract.
3. Deliberately exhaust test limiter quota and observe **429** and Retry-After without creating any authenticated session.
4. Verify 429 includes valid CORS headers on the actual response when the SPA is cross-origin.
5. Check for OPTIONS preflight before POST; OPTIONS must not consume password attempts.
6. Verify session/CSRF cookies match Secure, HttpOnly, SameSite, Path, and Domain rules.
7. After quota recovers and login succeeds, confirm principal via a protected endpoint like **GET /api/me**.
8. If a post-login business POST hits 403, separate **stale CSRF token** from quota; refresh the token per flow.
9. Across multiple tabs, verify source/global limits apply consistently and UI state never overrides server permissions.
10. Never capture or store screenshots containing passwords, session IDs, or sensitive tokens in reports.

### 13.5. curl Preflight Checks Inspect HTTP, Not Browser Behavior

Testing OPTIONS in a test environment:

~~~bash
curl -i -X OPTIONS "https://api.example.com/login" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

Also test an unapproved origin:

~~~bash
curl -i -X OPTIONS "https://api.example.com/login" \
  -H "Origin: https://outside.test" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

Unapproved origins must not receive credentialed CORS access. **curl does not enforce SOP, SameSite, CORS, or CSP like a browser.** HTTP clients can spoof Origin freely. Never infer from a successful curl POST that arbitrary-origin JS can read responses or that CSRF is disabled.

To test password login against a CSRF-protected backend, maintain a **valid token and cookie jar from GET /csrf** rather than sending tokenless POSTs and reading 403s. Run quota/load tests strictly in authorized environments with low traffic and explicit stop conditions.

## 14. Operating a Limiter: Accurate Measurement, Safe Rollouts, and Incident Response

Rate limiting is not "write once and forget." Policies must adapt to real traffic, deployment topology, auth resources, and user experience.

### 14.1. Set Budgets from Real Data

Never copy an arbitrary limit like "5 requests/minute" as a universal rule. Measure in an authorized environment:

- Distribution of POST /login counts per normalized source IP, hour, session, and region/context.
- Peak traffic during busy hours, launches, and events.
- User density behind shared IPs at offices, schools, ISPs, or CGNATs.
- Password encoder, IdP/LDAP, DB/session, and Redis latencies at p50/p95/p99.
- Maximum concurrency sustainable before auth slows down.
- Normal **human typo login-failure** rates.
- Password reset/MFA challenge frequency, CAPTCHA impact, and recovery rates.
- Truly abusive rejected traffic versus **false positives**.

Then tune budgets to **bottlenecks and acceptance criteria**. Global, source, and identifier layers use different limits, and API login limits differ from password reset/OTP limits.

### 14.2. Useful Metrics Without Leaking Data

Suggested metrics:

| Metric | Purpose | Avoid |
| --- | --- | --- |
| **login_admission_allowed_total** | Requests passing admission control. | Using raw username as a label. |
| **login_admission_rejected_total** | Tracks 429s and overly tight rules. | Unbounded-cardinality IP or email labels. |
| **limiter_store_errors_total** | Separates store failures from quota exceeded. | Merging into "bad credentials." |
| **limiter_decision_latency** | Detects slow Redis/quota services. | Ignoring p99 tail latency. |
| **authentication_failed_total** | Tracks credential verification failures. | Putting passwords or principal PII in labels. |
| **authentication_success_total** | Compares traffic and success rates. | Treating it as proof the rate limiter is safe. |
| **login_csrf_rejections_total** | Isolates bots spamming tokenless POSTs. | Feeding into account lockout counters. |
| **login_cors_preflight_rejections_total** | Isolates browser misconfigurations. | Mixing into password-spraying detection. |
| **active_auth_verifications** | Tracks parallel hash/IdP concurrency. | Watching only RPS while ignoring CPU/IO. |
| **login_rate_limit_override_total** | Audits policy exceptions. | Client-controlled query/header bypasses. |

Use **low-cardinality labels** such as policy, endpoint, outcome, and approved instance/region. For source-specific investigations, use an RBAC- and retention-governed audit store instead of creating millions of IP/email metric time series.

### 14.3. Auditing Success/Failure Without Storing Credentials

Sample audit event:

~~~json
{
  "event": "LOGIN_ADMISSION_REJECTED",
  "requestId": "test-correlation-id-42",
  "policy": "LOGIN_SOURCE_BUCKET",
  "outcome": "DENIED",
  "retryHintSeconds": 30,
  "timestamp": "2026-11-26T12:00:00Z"
}
~~~

This uses dummy data. Never record:

- Raw passwords, OTPs, or recovery codes.
- Full Authorization/Cookie/Set-Cookie headers.
- Session IDs, CSRF tokens, or refresh tokens.
- Full form request bodies.
- Raw emails/usernames/IPs without specific privacy justification and controls.
- Redis secrets, HMAC keys, or password hashes.

A **requestId** links gateway–Spring–Redis logs without encoding IPs, usernames, or account existence.

### 14.4. Reducing False Positives and Lockout DoS

When many users share an IP, tight source budgets cause collateral outages. When attackers target a victim's username, low account thresholds become a **tool to lock out real users**.

Balancing techniques:

1. Combine **multiple signals** instead of relying solely on IP or username.
2. Permit small legitimate bursts while controlling average rates over time.
3. Use verified challenges/step-up under high risk without leaking pre-auth account status.
4. Provide spam-protected recovery/helpdesk channels.
5. Track blocked legitimate logins and user support reports.
6. Never increment account failed-attempt counters when CsrfFilter rejected the request.
7. For account-based lockouts, distinguish **temporary throttles** from **administrative locks** with verification workflows.
8. Prevent one successful login on an attacker's account from wiping all source/global quotas.
9. Never create unauthenticated bypasses for username "admin" or "internal" headers.
10. Keep a fast policy rollback switch if false positives spike.

### 14.5. Canary Rollouts and Policy Changes

Rollout roadmap:

~~~text
Phase 1: Shadow mode
  → Evaluate quotas and record hypothetical decisions without blocking
  → Spot false positives, key cardinality, and Redis load

Phase 2: Clear source limits
  → Enable conservative edge or Spring quotas
  → Monitor 429s, login success rate, and incidents

Phase 3: Identifier/risk layer
  → Enable audited distributed policies
  → Test account enumeration and lockout abuse

Phase 4: Multi-region, autoscale, IdP outage tuning
  → Verify consistency, degraded modes, and runbooks
~~~

**Shadow mode** still requires privacy controls, bounded cardinality, and TTLs rather than logging plaintext identifiers. Version policies cleanly for rollouts/rollbacks, knowing how old keys behave when changing algorithms or limits.

### 14.6. Runbook for a Limiter Redis Outage

When receiving a **limiter store unavailable** alert:

1. Determine whether the fault lies in Redis/quota service or network, DNS, TLS, or connection pooling.
2. Check latency/timeout metrics, error counts, and request queues.
3. Confirm whether the active policy is fail-open, fail-closed, or degraded.
4. If degraded, check that local limits have bounded memory and timeouts.
5. Verify fallback never disables authentication, CSRF, authorization, or session protection.
6. Keep diagnostic probes bounded per runbook; never trigger an accidental production load test.
7. Check whether real users face widespread 429/503s and ensure support channels are ready.
8. Watch WAF/edge credential-stuffing signals while app limiters are degraded.
9. When the store recovers, check TTL/key initialization does not trigger an **abnormally long lockout**.
10. Audit logs afterward to ensure no credentials leaked during debugging.

### 14.7. Managing Interaction with Password Hashing

Raising the PasswordEncoder cost factor strengthens offline hash resistance, yet **raises cost per real login** and makes login floods exhaust CPU faster.

Budget explicitly for:

- Maximum concurrent verifications.
- Hash duration and memory per verification.
- Database and IdP connections.
- Bounded batching/queuing without unbounded queues.
- Autoscaling and readiness limits on fresh pods.
- Overload detection returning clean service errors rather than telling unverified callers "wrong password."

**Never weaken password-hashing cost below safe minimums just to survive floods**. Add admission/concurrency controls, capacity planning, and risk responses instead.

## 15. Troubleshooting Table: Which Layer Actually Caused the Issue?

| Symptom | Possibilities to inspect | Appropriate action |
| --- | --- | --- |
| **Spring form login works, yet brute force continues unchecked.** | Missing rate-limit/anti-abuse layer. | Add edge/app limiters, shared store, and audit; Spring Security does not limit attempts by default. |
| **GET /login returns 429 after opening the page a few times.** | Filter matches all methods or edge quota is too broad. | Count only targeted request types; separate page and token budgets. |
| **OPTIONS /login returns 429 or 401.** | Preflight caught by limiter/auth as a login attempt. | Let CORS handle OPTIONS; use a dedicated flood budget if OPTIONS is abused. |
| **Tokenless POST /login returns 403 instead of 429.** | CsrfFilter runs before the app limiter. | Often the right order; test admission with valid CSRF tokens. |
| **Valid-CSRF POST always returns 429.** | Overbroad key, tiny quota, stuck TTL, or test bean left in prod. | Check key, TTL, policy version, and bean wiring. |
| **Wrong-password POST still returns 200 HTML.** | Redirected to login page and fetch treated final 200 as success. | Align JSON/status API contract or handle redirects explicitly. |
| **POST 429, yet browser reports CORS error.** | Gateway returned 429 without CORS actual-response headers. | Apply consistent CORS allowlist for approved origins at edge and app. |
| **Everyone at one company is blocked.** | Multiple users share a public IP. | Tune source budgets, multi-signal rules, and false-positive recovery. |
| **Botnet still probes users despite IP quota.** | Traffic spread across many IPs below threshold. | Add identifier/risk/global budgets and password-spraying detection. |
| **Account locked after a few bad-CSRF POSTs.** | CSRF-rejected requests counted as password failures. | Separate counter layers; never lock users for requests rejected pre-provider. |
| **429 only happens for existing usernames.** | Account existence checked before limiter or lockout oracle. | Apply policies symmetrically across identifiers; audit timing/status/headers. |
| **One login request counts twice.** | Filter is both a @Component global filter and addFilterBefore, or gateway and app share a key. | Check filter registration/order and per-layer scopes. |
| **Quota multiplies by pod count.** | In-memory limiter inside each instance. | Use shared/atomic distributed store or centralized edge quota. |
| **Counters never expire.** | TTL not set atomically or wrong prefix/rotation. | Test atomic+TTL script, cleanup monitoring, and memory bounds. |
| **Redis fails, users see 429 "too many attempts."** | Limiter errors wrongly mapped to DENY. | Separate store errors; enforce fail-open/closed/degraded with proper error responses. |
| **Reactive login latency spikes when Redis slows.** | Blocking Redis call on Netty event loop. | Use reactive driver, timeouts, nonblocking pipeline, and bounded queues. |
| **Limiter misses custom JSON login.** | Filter only matches formLogin POST /login; JSON endpoint uses another path. | Cover all auth endpoints/methods with right matchers and security order. |
| **Encoded paths bypass quota.** | Gateway/app/limiter normalize URLs differently. | Align HTTP firewall and canonicalization; test bypass variants. |
| **Changing X-Forwarded-For resets quota.** | Trusting client-supplied forwarded headers. | Enforce trusted proxy chain, edge overwrite, and IP normalization. |
| **Metrics cardinality explodes under attack.** | Username/IP used as metric labels or keys lack TTL. | Use low-cardinality labels, HMAC/TTLs, global budgets, and memory caps. |
| **Login succeeds, business POST returns 403.** | Pre-login CSRF token was cleared; unrelated to login quota. | Refresh CSRF token for authenticated session. |
| **Login succeeds, yet user gets denied on APIs.** | Authorization/session principal issue, not limiter. | Inspect SecurityContext and resource permissions. |
| **IdP/OIDC repeatedly errors.** | Upstream outage or state/PKCE mismatch, not password tries. | Debug protocol flow; throttle auth initiation/callbacks separately. |
| **CSP blocks fetch /login.** | Frontend HTML connect-src/form-action omits API origin. | Update HTML document CSP without opening unconditional wildcards. |
| **WAF blocks everyone at peak hours.** | Global quota too low or false-positive edge rule. | Canary/rollback policy, analyze real load, support users. |

### 15.1. Concise Investigation Sequence

1. Identify **which request failed and at which layer**: CDN/WAF, gateway, custom filter, CsrfFilter, AuthenticationProvider, or AuthorizationFilter.
2. Inspect **method/path/status** without assuming every 403/429 is bad credentials.
3. Check **CORS preflight** and actual responses if an SPA reports browser errors.
4. Verify cookies/session and CSRF tokens before POST login.
5. On 429, check **key scope, quota, TTL, source resolution, and policy version**.
6. On 401/302, inspect **AuthenticationFailureHandler/provider** without inferring existence from messages.
7. Inspect **shared store** behavior across instances, timeouts, failovers, and concurrency.
8. Check for **account enumeration, lockout DoS, NAT false positives, and botnet bypasses**.
9. Confirm metrics/logs omit usernames, passwords, and unauthorized raw IPs.
10. Fix the exact layer; never disable CSRF/CORS/HTTP firewalls or weaken password hashing to hide quota issues.

### 15.2. Edge and Spring Policy Boundaries Must Align

A multi-layer interaction:

~~~text
WAF:
  POST /login exceeds source quota → 429

Spring:
  POST /login with bad CSRF → 403
  POST /login exhausting app quota → 429
  POST /login bad credentials → 401 or 302
  POST /login succeeds → session/redirect per contract
~~~

Multiple layers can emit 429, so track **which layer** rejected and **which quota** was spent to avoid unintentionally penalizing users twice. An internal response header or correlation ID can distinguish layers in logs, while **never exposing secret account statuses or policies** in public responses.

Behind a reverse proxy, ensure **gateway 429s are not mis-cached**, HTTPS/redirects are configured accurately, and forwarded headers cannot be spoofed to bypass quotas.

### 15.3. Distinguishing Quota Enforcement from Login Authorization

Even when a limiter returns ALLOW, requests still need:

- Valid CSRF tokens when cookie/session-based and using unsafe methods.
- Valid credentials and compliant account status.
- MFA/step-up per risk policy.
- Session fixation protection and SecurityContext management.
- Resource authorization on sensitive APIs.
- Proper logout/session revocation across the lifecycle.

**Limiter ALLOW never means "user is authenticated"**; **DENY never proves a password was wrong or an account exists**. Keeping this boundary clear prevents confusing traffic control with security authentication.

## 16. Case Studies: Defining Responsibility Boundaries Correctly

### Scenario A — Does Using Spring Security Automatically Stop Brute Force?

An app enables formLogin, CSRF, HttpSession, HSTS, and CSP without a limiter. A developer claims Spring Security blocks logins by default after five wrong attempts. Correct?

**Answer:** No. Spring Security handles authentication/authorization and HTTP/browser defenses, **not a built-in general rate-limiting policy per IP/username across formLogin**. Integrate dedicated limiters/risk controls and test them.

### Scenario B — Does a Valid CSRF Token Prove a Human User?

A bot creates an anonymous session, calls GET /csrf, and sends hundreds of POST /login calls with valid tokens. Does CSRF prevent this?

**Answer:** No. CSRF confirms the request carries a server-issued token, **not that the caller is human** or rate-bounded. Add admission quotas, risk detection, and token-issuance protections.

### Scenario C — CORS Allows Only the Official Frontend

The /login API returns Access-Control-Allow-Origin solely for app.example.com. An external HTTP client still sends credential-testing POSTs. Did CORS fail?

**Answer:** No. CORS governs browser cross-origin access, not non-browser HTTP clients. Enforce authentication and edge/app rate limits; never treat Origin headers as auth proof.

### Scenario D — Using StrictHttpFirewall as a Rate Limiter

A team configures StrictHttpFirewall to reject malformed URLs without counting attempts. Does this defend against password spraying?

**Answer:** No. Firewalls check request structure/scope, **not attempt rates over time**. Valid POST /login calls can still be sent in bulk.

### Scenario E — One IP, Many Real Users

A school has hundreds of students sharing one public IP. A 5 POST /login/min/IP cap returns 429 for the whole class. Cause and fix?

**Answer:** NAT/CGNAT collapses many users onto one source IP. Tune thresholds with real data, combine multiple signals, and provide challenge/recovery paths rather than disabling protection or raising caps endlessly.

### Scenario F — One User, Many IPs

An account receives password guesses from many networks, once per IP, evading IP caps. What is missing?

**Answer:** Identifier/risk signals and distributed pattern detection, paired with anti-lockout-DoS safeguards. Never rely solely on account-based lockouts that attackers can weaponize against real users.

### Scenario G — Password Spraying Across Thousands of Usernames

An attacker tries just one password per identifier, keeping every user below the 5-failures/user limit. Does the design need to change?

**Answer:** Yes. Detect **many identifiers from one source/campaign**, combining source/global budgets and risk analysis; per-user counters alone are insufficient.

### Scenario H — Account Lockout Weaponized for Attacks

Anyone entering five wrong tries for someone else's email locks that account for 24 hours. What is the risk?

**Answer:** **Account lockout DoS**. Prefer temporary source/risk throttles, step-up challenges, recovery flows, and hiding locked status prior to ownership verification.

### Scenario I — 429 Only for Existing Accounts

The backend only creates counters after user lookup succeeds. Existing usernames hit 429 when over quota; missing usernames always get 401. What happens?

**Answer:** 429 becomes an **account enumeration oracle**. Apply admission quotas symmetrically regardless of existence at the public layer, or map risk without revealing existence.

### Scenario J — Changing X-Forwarded-For to Evade Quotas

The app reads the first X-Forwarded-For entry from any request to build IP keys; clients rotate headers on every attempt. What needs fixing?

**Answer:** Trust IPs strictly through a **trusted proxy chain** stripped/overwritten by the edge with no direct backend bypass. Never build trusted keys from client-controlled headers.

### Scenario K — Four Instances, Four Separate Quotas

Each instance uses ConcurrentHashMap allowing 10 requests/min. Behind a load balancer, a source achieves more than 10 requests/min. Why?

**Answer:** Quotas are **per-instance**, not cluster-shared. Use an atomic shared store like Redis or centralized edge quotas; sticky sessions do not guarantee cluster consistency.

### Scenario L — Separate INCR and EXPIRE Calls

Code increments a Redis counter, then calls EXPIRE separately. Crashing between calls leaves a non-expiring key. How to fix?

**Answer:** Use an **atomic** mechanism (Lua script or transaction) setting TTL upon counter initialization, and test TTL/memory bounds rather than assuming two fast commands always run together.

### Scenario M — Fixed Window Allows Boundary Bursts

A limiter caps 5 attempts/min; an attacker sends 5 right before minute end and 5 right after minute start. Bug?

**Answer:** That is fixed-window **window boundary burst** behavior, not necessarily a code bug. If the threat model requires preventing boundary bursts, switch to sliding windows or tuned token buckets.

### Scenario N — Token Bucket with 10-Token Capacity

A user sends 8 rapid requests and all pass despite a 1 token per 6 seconds refill rate. Bug?

**Answer:** Not necessarily. Token buckets permit **bursts up to capacity** when full while controlling average rate via refill. Understand capacity vs refill rate.

### Scenario O — Limiter Placed After PasswordEncoder

A custom failure handler checks quotas only after PasswordEncoder.matches finishes. Has it prevented CPU exhaustion?

**Answer:** Not fully. It curbs future tries yet still spends CPU on the current request. Add **pre-auth admission** or concurrency limits before expensive verification, alongside post-auth observation.

### Scenario P — OPTIONS Counted as Login Attempts

An SPA sends a custom CSRF header triggering OPTIONS preflights; the limiter increments failed logins and locks accounts. Appropriate?

**Answer:** No. OPTIONS only checks CORS policy and carries no passwords. POST login attempt counters must ignore OPTIONS; shield OPTIONS floods with a separate network quota if needed.

### Scenario Q — Tokenless POST /login Never Reaches App Limiter

The filter sits before UsernamePasswordAuthenticationFilter, so CsrfFilter rejects tokenless requests first. A tester says the limiter is broken. Accurate?

**Answer:** No. That is often the **right defense order**. Test quotas using CSRF-valid POSTs; edge/global quotas can also cap aggregate traffic including bad-CSRF floods.

### Scenario R — WAF 429 Blocked by CORS

The backend sets CORS properly, yet the WAF returns 429 without Access-Control-Allow-Origin for the frontend. The SPA sees Network/CORS errors and retries nonstop. Fix?

**Answer:** Configure **CORS for actual error responses at the edge** for allowed origins/credentials without wildcards. Frontends must distinguish 429 from network errors, honor Retry-After, and avoid infinite retries.

### Scenario S — Redis Error Returns "Too Many Attempts"

The limiter store times out; code catches everything and returns AdmissionDecision.reject(3600). Reasonable?

**Answer:** Never map all store errors to **quota exceeded**. Enforce explicit fail-open/closed/degraded behavior, surface operational alerts/metrics separately, and avoid hour-long lockouts caused by Redis outages.

### Scenario T — Reactive WebFilter Uses Blocking RedisTemplate

A WebFlux limiter calls synchronous RedisTemplate inside a WebFilter; under load, logins and unrelated endpoints spike in latency. Issue?

**Answer:** Blocking on the **event loop**. Switch to reactive drivers, async admission, timeouts, and bounded concurrency; wrapping blocking calls in Mono.just does not fix it.

### Scenario U — One Request Counted Twice

LoginAdmissionFilter is both annotated with @Component and added via addFilterBefore in HttpSecurity; each POST deducts two tokens. Why?

**Answer:** Registered on **two filter execution paths**. Register via a single explicit path, verify filter order, and assert exact counter increments in tests.

### Scenario V — Enabling Wildcard CORS to Read 429s

To let the SPA read 429s, a team sets Access-Control-Allow-Origin: * alongside Allow-Credentials: true. Valid?

**Answer:** Invalid for credentialed browser CORS. Use an **explicit origin allowlist** returning matching CORS headers on actual responses at both gateway and backend.

### Scenario W — Emails in Redis Keys and Metrics

A limiter stores `login:email:person@company.example` and exports email as a Prometheus label, creating millions of time series under spam. Issues?

**Answer:** Leaks **personal data** and causes **high cardinality/OOM**. Use purpose-scoped HMAC keys with TTLs, low-cardinality metric labels, key-creation caps, and retention limits.

### Scenario X — Login Succeeds, Profile POST Gets 403

After login, the SPA POSTs /api/profile with the old CSRF token and hits 403. A developer raises login quotas and retries. Right direction?

**Answer:** No. The pre-login token was likely cleared by the authentication strategy. Fetch a fresh token for the authenticated session and distinguish **CSRF 403** from **limiter 429**.

### Scenario Y — Custom JSON Login Unthrottled

The limiter only matches default formLogin POST /login, yet the app also exposes JSON-based POST /api/auth/signin. Attacks on the JSON endpoint bypass quotas. Fix?

**Answer:** Inventory and protect **all authentication entry points** with matching matchers and security ordering. Keep CSRF if the JSON endpoint uses browser-sent cookies/sessions.

### Scenario Z — Raising Hash Cost to Stop Brute Force

A team raises BCrypt cost heavily and removes rate limiters, leading to 100% CPU during login bursts. Why?

**Answer:** Strong password hashing defends against **offline cracking**, while making online verification costlier per request; it **does not bound request volume**. Pair it with admission controls, concurrency limits, risk detection, and capacity planning.

## 17. Secure Implementation Checklist

### 17.1. Clarifying Responsibilities

- [ ] Document explicitly that **Spring Security does not provide general login rate limiting out of the box**.
- [ ] Assign clear ownership for **edge/WAF quotas, app quotas, failed-attempt tracking, account lockouts, and risk detection**.
- [ ] Distinguish **HTTP firewall/CSRF/CORS** from rate limiting; never rely on one layer to replace all others.
- [ ] Inventory all entry points: **formLogin, custom JSON login, SSO initiation/callbacks, MFA, and password reset**.
- [ ] Define **attempt, failure, blocked-before-auth, challenge, and verified success** cleanly.
- [ ] Separate pre-auth admission budgets from post-provider risk signals.
- [ ] Keep session fixation protection, security context persistence, and post-login resource authorization intact.
- [ ] Never treat limiter ALLOW as proof of identity or authorization.

### 17.2. Keys, Algorithms, and Quotas

- [ ] Combine **source/global/identifier/composite policies** per threat model without relying solely on IP.
- [ ] Extract source IPs via **trusted proxy configuration**, never arbitrary X-Forwarded-For headers.
- [ ] Keep identifier normalization aligned with authentication without inventing email/tenant equivalence rules.
- [ ] Never store plaintext passwords or session/CSRF tokens in limiter keys/logs.
- [ ] Minimize PII in Redis using HMAC/TTLs with secret rotation and retention controls.
- [ ] Reject oversized/malformed identifiers early and guard against **unique-key cardinality attacks**.
- [ ] Pick fixed/sliding/token bucket based on traffic, burst tolerances, and storage cost.
- [ ] Enforce **global concurrency** budgets for expensive password hashing/IdP calls where needed.
- [ ] Bound queues/waiting requests strictly under overload.
- [ ] Support deterministic testing with a **test clock** or stable fixtures.
- [ ] Ensure lockout policies cannot be abused to permanently lock real users via anonymous input.
- [ ] Prevent source/identifier quotas from leaking account existence via 429/status/headers/timing.

### 17.3. Servlet and Spring MVC

- [ ] Use **SecurityFilterChain/HttpSecurity**, placing admission filters **before the real authentication filter**.
- [ ] LoginAdmissionFilter matches only login POSTs, never counting GET /login, GET /csrf, or OPTIONS as password tries.
- [ ] Custom filters are not accidentally double-registered globally and via addFilterBefore.
- [ ] POST /login stays protected by CsrfFilter when cookie/session-based; permitAll never disables CSRF.
- [ ] Admission DENY returns 429, proper Retry-After, no-store, and creates no authenticated session.
- [ ] Admission ALLOW proceeds to AuthenticationManager/Provider and success/failure handlers.
- [ ] Source-only admission filters do not read request bodies or passwords.
- [ ] When using username keys, enforce validation/normalization, anti-enumeration, and safe body handling.
- [ ] Authentication events/failure handlers update risk stores safely without logging raw credentials.
- [ ] With multiple SecurityFilterChains, test ordering/matchers so no chain bypasses the limiter.

### 17.4. Reactive/WebFlux

- [ ] Use **SecurityWebFilterChain/ServerHttpSecurity**; never mix HttpServletRequest/OncePerRequestFilter.
- [ ] Reactive limiters **return genuinely nonblocking Monos/Publishers**, never blocking RedisTemplate on the event loop.
- [ ] Keep CORS/CSRF, admission, and formLogin filters properly ordered.
- [ ] WebFilter matches only login POSTs without consuming the request body.
- [ ] Error/cancellation paths release concurrency permits and connections cleanly.
- [ ] Enforce timeouts, bounded queues, and explicit overload handling.
- [ ] Write 429 responses using reactive APIs in compliance with CORS policies.
- [ ] Test 429, CSRF 403, and auth outcomes with WebTestClient.
- [ ] Custom ReactiveAuthenticationManagers preserve risk policies and session lifecycles.
- [ ] WebSession is never used as proof of humanity or as a rate limiter itself.

### 17.5. Distributed Store and Availability

- [ ] Quotas are **atomic** across instances, never relying on per-pod ConcurrentHashMaps.
- [ ] Redis counters/buckets set **TTLs/expirations** atomically and are tested.
- [ ] Multi-key checks explicitly define partial-consume vs all-or-nothing semantics.
- [ ] Consistency across failovers, replication, sharding, and multi-region setups is analyzed.
- [ ] Quota services enforce proper timeouts, connection pools, circuit breakers, and budgets.
- [ ] Store unavailability follows an approved **fail-open/closed/degraded policy**.
- [ ] Redis errors never masquerade as 429 "too many attempts" without a quota breach.
- [ ] Memory bounds, eviction/TTL monitoring, and attacker-input key caps are active.
- [ ] Latency/error/rejection metrics exclude raw username/IP labels.
- [ ] Recovery plans address data loss or counter resets during active campaigns.

### 17.6. Browser, HTTP, and Error Responses

- [ ] Valid CSRF tokens are issued before POST /login; CSRF is never disabled to dodge 403s.
- [ ] Session cookies carry appropriate Secure/HttpOnly/SameSite/Path/Domain attributes.
- [ ] CORS for /csrf and /login specifies explicit allowed origins/methods/headers without credentialed wildcards.
- [ ] **OPTIONS preflights never consume password-attempt quotas**.
- [ ] **Gateway 429 responses** carry valid CORS actual-response headers for approved frontends.
- [ ] **Cache-Control: no-store** protects login/CSRF/error responses as needed.
- [ ] Retry-After never discloses lock states of specific accounts.
- [ ] Login page CSP and HSTS support browser security without being counted as rate limiters.
- [ ] HTTP firewall/URL normalization aligns between proxies and Spring to block path bypasses.
- [ ] 401/403/429/503 are cleanly separated; frontends never infinitely retry credentials.
- [ ] Login errors keep generic public messaging without exposing user existence, exceptions, or passwords.
- [ ] Post-login, frontends fetch fresh CSRF tokens whenever old tokens were cleared.

### 17.7. Negative Testing and Operations

- [ ] Targeted single-account brute force from one source is detected/throttled per policy.
- [ ] Multi-account password spraying from one source is controlled.
- [ ] Low-rate distributed attempts do not completely evade monitoring/risk signals.
- [ ] Shared-IP/NAT traffic avoids severe false positives under normal load.
- [ ] Account lockout abuse cannot easily lock real users indefinitely from anonymous input.
- [ ] Known vs unknown users produce no 429/password-failure existence oracle.
- [ ] GET/OPTIONS and CSRF-invalid requests do not corrupt policy counters.
- [ ] Valid-CSRF POST exceeding quota returns 429 before reaching the authentication provider.
- [ ] Under remaining quota, login success/failure and session defenses operate properly.
- [ ] Concurrent multi-instance tests verify atomic Redis quotas.
- [ ] Redis outages, timeouts, evictions, and degraded modes have tested playbooks.
- [ ] API Gateway/WAF and Spring do not accidentally double-count or clash in policies.
- [ ] Metrics/alerts separate 401/403/429/5xx, auth latency, and limiter store errors.
- [ ] Logs exclude raw credentials, CSRF/session/refresh tokens, and out-of-scope PII.
- [ ] Runbooks cover policy rollbacks, incident triage, and supporting real users.
- [ ] Never test credential stuffing against unauthorized accounts/production; use small fixture traffic in test environments.

## 18. Key Takeaways

1. **Spring Security does not rate-limit login attempts per IP/user by default.** Spring Security supplies authentication, authorization, CSRF, CORS integration, session protection, firewalls, and headers; **rate limiting is an additional policy** at the edge, app, or dedicated service.
2. **Rate limiting does not replace CSRF**, and CSRF does not tell humans apart from bots. Clients can fetch valid tokens and still guess credentials, requiring layered defenses.
3. **Credential stuffing, password spraying, brute force, lockout abuse, and resource exhaustion** follow distinct patterns; no single username or IP counter handles all of them.
4. **Pre-auth admission** caps traffic before expensive password verification; **post-auth observation** captures real outcomes for risk/monitoring. Both are needed when the threat model demands them.
5. **Fixed windows, sliding windows, token buckets, and concurrency limits** involve distinct trade-offs in bursts, resources, false positives, and consistency.
6. **Source IPs must come from a trusted proxy chain**, never client-supplied X-Forwarded-For headers. Unauthenticated identifiers are untrusted caller input, never proof of user/account.
7. **Distributed counters need atomic operations, TTLs, bounded memory, and unavailability policies.** Per-pod ConcurrentHashMaps do not enforce cluster-wide quotas.
8. **429 Too Many Requests** is a quota decision, distinct from 401 bad credentials, 403 CSRF/authorization, and 503 service outages. Retry-After/headers must not create account enumeration.
9. In **Servlet**, place a **OncePerRequestFilter** before UsernamePasswordAuthenticationFilter; in **WebFlux**, add a **nonblocking** WebFilter at the right SecurityWebFilterChain position. Never mix Servlet and Reactive APIs or double-register filters.
10. **CORS preflights are not password attempts**, and gateway 429s need matching CORS response headers for approved frontends. CORS never blocks non-browser HTTP clients or brute force.
11. **Session protection, HSTS, CSP, HTTP firewalls, MFA, CAPTCHA, and PasswordEncoder** are complementary layers with distinct roles. Never weaken password hashing or disable CSRF to solve login bottlenecks.
12. **Core tests:** over-quota requests stop before the provider while in-quota logins work; GET/OPTIONS/CSRF are not miscounted; multi-instance quotas stay consistent; Redis outages degrade cleanly; no identities leak or real users get wrongly locked out.

## Guiding References

Consult the **Spring Security Reference for your project's version** during implementation, and check documentation for your exact algorithm/Redis client versions. Links below cover the Spring Security foundation used in this lesson; concrete rate limiters are extensions or external services:

- [Spring Security Reference — Servlet Form Login](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/form.html)
- [Spring Security Reference — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security Reference — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security Reference — Reactive Web Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html)
- [Spring Security Reference — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security Reference — Security Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP — Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html)
- [OWASP — Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html)
- [Redis — Rate Limiting Patterns](https://redis.io/learn/develop/java/spring/rate-limiting/fixed-window)

**Closing principle:** Only by cleanly separating **who verifies passwords, who enforces quotas, who tracks risk, who protects HTTP/browser boundaries, and who handles outages** can a Spring Security system defend login endpoints against abuse while keeping sign-in reliable for real users.
