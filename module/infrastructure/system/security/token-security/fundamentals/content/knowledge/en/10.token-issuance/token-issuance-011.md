# Rate Limiting Token Issuance

An Authorization Server (AS) may verify passwords, authenticate clients, match authorization codes, and sign JWTs properly, yet still fail if a single client sends **thousands of token requests per second**. Attackers can abuse token issuance to exhaust resources, brute-force credentials, exploit leaked refresh tokens, or prevent legitimate clients from logging in. **Token issuance rate limiting** controls the volume and pace of token-issuance-related requests based on policy and multiple identity dimensions.

Core point: **rate limiting does not replace authentication, authorization, or token verification**. Quotas will not make a JWT secure if `iss`, `aud`, `exp`, and signature checks are missing; nor do they prevent replaying an already-stolen bearer token. They reduce abuse of the **token issuance workflow**, complementing protections on grants, clients, user sessions, and token lifecycles.

Within the **Token issuance** chapter of the **Security Token Security Fundamentals** module, this lesson explains how to place limits across OAuth 2.0/OIDC issuance points, distinguishes JWT/opaque access tokens from refresh tokens, designs multi-layer quotas, handles HTTP/OAuth errors, and operates rate limiters across multi-instance deployments.

## 1. Why Must Token Issuance Be Rate Limited?

Suppose a system has three clients:

- **Web App** uses Authorization Code + PKCE for user login and API calls.
- **Billing Worker** uses `client_credentials` to call internal APIs.
- **Mobile App** uses refresh tokens to keep sessions alive without re-prompting login every time an access token expires.

Under normal conditions, all three need tokens. Yet if a script continuously requests tokens or an application hits an infinite retry bug, the AS faces risks:

| Risk | Example | Why It Relates to Issuance |
|---|---|---|
| **Resource exhaustion** | Legitimate client or bot hammers `/token` | AS must authenticate, look up grants/sessions, read data, and sometimes sign JWTs via HSM/KMS |
| **Credential guessing** | Trying many client secrets or abusing login flows | Drives brute-force/password spraying at authentication points |
| **Refresh token abuse** | A stolen token is rapidly used to mint access tokens | Increases secret misuse attempts and load on grant/token stores |
| **Client bug causes retry storm** | After a network glitch, thousands of pods retry simultaneously | Retry storm even without an attacker |
| **Resource unfairness** | One large tenant consumes the AS's entire capacity | Other clients/tenants experience high latency or outages |
| **Out-of-policy issuance** | Service requests batches of overly broad tokens | Expands stolen-token blast radius if issuance is unbounded |
| **Monitoring noise** | Bots generate floods of failed requests | Obscures real incidents vs. attacks |

Two goal categories should be tracked separately:

1. **Availability protection:** drop excessive traffic prior to expensive steps and allocate capacity fairly.
2. **Security abuse mitigation:** curb credential/grant guessing, observe suspicious patterns, and trigger locking/step-up policies when needed.

A static threshold like "100 tokens/minute for everyone" is usually **insufficient**. Each grant, client type, tenant, and usage profile has different characteristics. Illustrative numbers in this lesson **are not OAuth-mandated thresholds**.

## 2. Where Should Limits Be Placed in OAuth 2.0/OIDC Flows?

Not every OAuth request is a **token issuance** request. Separating control points avoids throttling the wrong parties.

| Entry Point or Activity | Issues Tokens Directly? | Priority Risks/Controls |
|---|---|---|
| **Authorization endpoint** (`/authorize`) | Usually starts the authorization code flow; doesn't necessarily issue access tokens yet | Flow initiation rate, consent/login spam, checking `state`, `redirect_uri`, PKCE, CSRF defense |
| **Login/MFA/recovery pages** | Typically does not directly issue OAuth access tokens | Password/OTP attempt limits, anti-credential stuffing, protecting users from mass lockouts |
| **Token endpoint** (`/token`) | Yes: exchanges codes, refresh tokens, client credentials, device codes, or supported grants | Limit by client/grant/source; enforce single-use grants and permissions before issuing |
| **Device authorization endpoint** | Usually issues `device_code`/`user_code` rather than access tokens | Limit device generation, anti-code scanning, and QR/user-code abuse |
| **Device flow polling at token endpoint** | Issues tokens once user completes authorization | Respect `interval`, `authorization_pending`, and `slow_down` |
| **Token exchange endpoint / grant** | May issue new downstream tokens | Limit by client, subject/actor, resource/audience, and delegation |
| **Token refresh** | Typically issues new access tokens, sometimes new refresh tokens | Stop refresh storms; ensure safe rotation/reuse checks |
| **Introspection endpoint** | Does not issue new access tokens | **Separate** rate limit to protect token lookups; do not lump with issuance quotas |
| **Revocation endpoint** | Does not issue new access tokens | Check client/permissions and throttle abuse without dangerously blocking valid revocations |
| **JWKS endpoint** | Publishes verification keys; does not issue tokens | Separate caching and rate limits; avoid breaking resource servers' signature checks |

Key note on **JWT vs. opaque tokens**: both can be issued by the token endpoint, so request/token quotas **should not depend on whether the client can parse the token**. Signing JWTs can tax CPU/HSMs, while issuing opaque tokens can tax state-store writes. Measure actual system costs.

### Token Issuance Flow With Two Limiting Layers

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant G as Gateway / Edge
    participant AS as Authorization Server
    participant L as Shared Limiter
    participant DB as Grant & Token Store
    C->>G: POST /token (valid or invalid grant)
    G->>G: Check size, connections, coarse limits
    alt Edge limit exceeded
        G-->>C: 429 + Retry-After
    else Passed edge limit
        G->>AS: Forward request
        AS->>L: Check/reserve grant and client quota
        alt Quota exceeded
            L-->>AS: DENY + retryAfter
            AS-->>C: 429 (no token issued)
        else Within quota
            L-->>AS: ALLOW / reservation
            AS->>AS: Authenticate client, verify grant and policy
            AS->>DB: Consume grant/rotate refresh atomically if valid
            DB-->>AS: Valid state
            AS->>AS: Issue token with right aud/scope/lifetime
            AS-->>C: Token response with no-store
        end
    end
~~~

The diagram highlights **responsibility boundaries**; in real systems, client authentication and specialized limiters may be ordered differently to avoid trusting an attacker-declared `client_id`. The invariant is **never issue tokens unless conditions pass**, and evaluate quotas/consume grants in a concurrency-safe order.

## 3. What to Count: Requests, Auth Attempts, or Issued Tokens?

If you limit only "successfully issued tokens," attackers can send endless invalid requests without touching the quota. If you limit all requests identically, a client hitting network glitches might stay locked out despite receiving zero tokens.

| Metric | How It Counts | What It Protects |
|---|---|---|
| **Request attempts** | All requests hitting the entry point, including early rejections | Stops floods, protects CPU/network |
| **Failed authentication attempts** | Failed client or user authentications, by context | Stops client secret/password/OTP guessing; detects risk |
| **Grant validation failures** | Wrong/reused codes, rejected refresh tokens, wrong device codes | Spots grant probing and integration bugs |
| **Successful token responses** | Successful token issuances (access and possibly refresh tokens) | Manages issuer capacity, signing/state-write costs |
| **Concurrent operations** | Simultaneous auth/signing/token-write operations in flight | Prevents exhausting connection pools/HSM/KMS/DB |
| **Bytes/compute cost** | Payload size, introspection/KMS/DB cost per flow | Throttles expensive execution paths |

A practical system uses **at least two layers**:

- **Coarse request limits** to drop floods prior to expensive processing.
- **Authenticated limits** by client, subject/tenant, and grant for fair capacity sharing.

You can add **successful token issuance** quotas per client or tenant, yet success quotas **do not replace** failed-attempt limits. Counters must remain independent so operators can distinguish "legitimate user spike" from "brute force."

## 4. Choosing Rate Limiting Keys for Fairness and Anti-Abuse

Limiting by **IP alone** causes pain: users behind corporate NAT or shared proxies share one IP and block one another, while botnets with many IPs evade thresholds. Limiting by **`client_id` alone** is also risky: an attacker can send a victim's client ID to exhaust the victim's quota if the limiter trusts unauthenticated values.

### Available Key Dimensions

| Key Dimension | Example | Strengths | Limitations |
|---|---|---|---|
| **Trusted connection source** | Edge-observed IP, network/ASN per policy | Drops raw floods right at the edge | NAT, botnets, spoofing if trusting `X-Forwarded-For` unsafely |
| **Authenticated client** | AS-verified `client_id` | Fair across legitimate clients, especially `client_credentials` | Usable only after authentication or with anti-spoofing |
| **Authenticated user** | `issuer + subject`/internal session | Bounds per-user abuse | Unavailable on unauthenticated requests |
| **Tenant or organization** | `tenant-A` from trusted authority | Contains noisy tenants, ensures fairness | Large tenants have legitimately high traffic |
| **Grant type** | `authorization_code`, `refresh_token`, `client_credentials` | Splits quotas by risk and legitimate frequency | Grant type is request-declared; validate shape first |
| **Permitted resource/audience** | `invoice-api`, `payments-api` per AS | Throttles target resources and costly token types | Never trust client-declared `aud` outside policy |
| **Risk/device score** | Session, device with trustworthy evidence | Adapts to anomalous behavior | Device fingerprints can be unstable and affect privacy |

**Layered approach:**

~~~text
1. Edge:         limit by trusted network source + endpoint
2. AS, pre-auth: limit malformed/unauthenticated attempts by source
3. AS, post-auth: limit by verified client_id + grant_type
4. AS, per flow: limit by verified user/session/tenant/resource
5. System:       global quota + concurrency guard for DB/HSM/KMS
~~~

These layers must withstand **key cardinality attacks**: an attacker sends endless random client IDs to fill Redis/memory because each ID spawns a bucket. Cap key counts, set TTLs, validate request shapes early, and allocate expensive identity buckets only for verified identities.

### Pre-Auth and Post-Auth Keys Are Two Separate Sets

Prior to client authentication, a `client_id` or email in the request is **untrusted**. You can use them as *defensive signals* combined with IP, yet **never** treat them as verified identities; avoid letting "an attacker naming someone else's client lock out the real client." Once the AS authenticates, use stable keys like `verified_client_id + grant_type` for isolated quotas.

When limiting per-account during login, avoid locking an account permanently after N failures, as attackers can trigger **account-level denial-of-service**. Typically combine source throttling, risk signals, alerts, step-up verification, or out-of-band protections.

## 5. Choosing Rate Limiting Algorithms: Fixed, Sliding, Token Bucket, and Concurrency

Algorithms do not set business policy, yet strongly affect false rejections and burst resistance.

| Algorithm | Principle | Pros | Considerations |
|---|---|---|---|
| **Fixed window** | Counts requests per fixed time interval | Simple to implement | Allows up to 2x bursts straddling window boundaries |
| **Sliding window** | Counts over a moving window or approximation | Smooths boundary bursts | Higher memory/compute cost depending on implementation |
| **Token bucket** | Bucket of `capacity` refilled at `refill rate`; each request consumes units | Allows bounded short bursts plus average rate | Requires atomic updates across multiple instances |
| **Leaky bucket / GCRA** | Paces request rate evenly over time | Smooths traffic and enforces pacing | Burst tolerance depends on parameters |
| **Concurrency limiter** | Caps active in-flight operations | Protects connection pools, KMS, DB under rising latency | Does not bound total requests over long intervals |

### Token Bucket Example for a Client

**Purely for illustration:** an authenticated client has a bucket of capacity **12**, refilled at **0.2 tokens/second** (averaging 12 requests/minute). Each request costs 1 token:

~~~text
capacity = 12
refillRate = 0.2 token / second

onRequest(now):
    elapsed = max(0, now - bucket.lastUpdated)
    bucket.tokens = min(12, bucket.tokens + elapsed * 0.2)
    bucket.lastUpdated = now

    if bucket.tokens < 1:
        return DENY(retryAfter = ceil((1 - bucket.tokens) / 0.2))

    bucket.tokens -= 1
    return ALLOW
~~~

When the bucket is full, up to 12 requests pass immediately; afterward, the refill rate dictates when subsequent requests succeed. **Do not adopt these numbers as production defaults**: a web client serving many users or an M2M server may require far higher issuance throughput.

Measure `granted`/`denied` and p95/p99 latency by **grant type**; set capacity/burst/rate from SLOs, system capacity, and real traffic rather than staring solely at total request counts.

## 6. Grant-Specific and Flow-Specific Policies

### Authorization Code + PKCE

In Authorization Code Flow, `code` is normally **short-lived and single-use**. Rate limiting at `/token` curbs brute force and floods, yet must never replace:

- Binding the authorization code to client, redirect URI, and PKCE conditions per protocol.
- Checking the code is unexpired and unused; **consuming atomically**.
- Never re-issuing tokens by re-accepting a consumed code just because a client hit a network glitch.

If throttled **before** the code is validated/consumed, the client can wait and retry **while the code remains valid**. If the AS issued tokens and consumed the code yet the response dropped, retrying the same code must obey the **single-use code** rule; the app may need to restart the authorization flow. **Do not rely on "blind retries" as a recovery mechanism.**

### Refresh Token Grant and Rotation

Refresh tokens typically outlive access tokens and can obtain new tokens under active grants. Checks required:

1. Authenticate client and bind refresh token to client/grant per contract.
2. Verify validity, revocation, expiry, and device/session if applicable.
3. Never auto-escalate scope/audience beyond the permitted grant.
4. When using **refresh token rotation**, mark the old token used and issue the successor atomically, preventing replay.
5. Guard against concurrent requests or slow retries so benign races aren't misread as theft, without disabling reuse detection.

**Example:** Two tabs both hold refresh token R1. Tab A exchanges R1 for R2; tab B nearly simultaneously submits R1. If the AS fails to act atomically, two valid refresh branches could emerge, weakening rotation. When the AS detects R1 reuse, apply an appropriate response such as investigating/revoking the token family; clients should also implement **single-flight refresh** to avoid self-induced races.

Rate limiting curbs refresh storm frequency; it does **not** replace rotation, binding, expiry, or replay detection.

### Client Credentials

Clients using `client_credentials` request tokens representing a **service**, typically without an end user. Quotas must account for:

- Each authenticated client and workload application; isolate quotas/priorities between batch jobs and online traffic.
- Client-side caching of access tokens until near expiry, **never requesting a new token per API call**.
- Limiting JWT signing or opaque token writes; placing concurrency guards when AS/HSM slows down.
- Never treating self-declared `client_id` as authenticated; client authentication must use the registered method.

### Device Authorization Grant (RFC 8628)

Device Flow requires **polling the token endpoint** while the user confirms on another device. These repeated requests are **protocol-expected**, not generic floods:

- Clients respect the returned `interval`; if omitted, RFC 8628 defines a default.
- While awaiting approval, the AS returns OAuth error **`authorization_pending`**; the client waits another interval.
- When the AS returns **`slow_down`**, the client must increase its wait per RFC 8628 rules (adding 5 seconds for the current and all subsequent polls in the session).
- When `device_code` expires or the user denies, the client stops per the corresponding error.

**Do not mechanically replace `authorization_pending` or `slow_down` with `429` everywhere** in ways that break Device Flow clients' state handling; infrastructure overload protections can complement it while still respecting the grant's specification.

### Token Exchange and Audience Switching

With OAuth 2.0 Token Exchange (RFC 8693), a service can request a token targeting another resource server. Beyond general quotas, check:

- Verified identity of the client/actor.
- Subject token and actor token if present; validity and delegation permissions.
- Request volume per permitted resource/audience, preventing one client from hammering every API.
- **Downscoping**: never self-expand scopes or audiences beyond AS policy.

For the newly minted access token—whether JWT or opaque—the target resource server must still check `aud` and scope/object permissions; token exchange quotas do not prove downstream authorization.

## 7. Enforcing Limiters Safely in Distributed Architectures

If an AS has 20 instances each maintaining a local counter of "12 requests/minute/client," a client can actually achieve ~240 requests/minute when load-balanced evenly. A **cluster-wide** quota requires shared/synchronized state.

~~~mermaid
flowchart LR
    C["Clients"] --> G["Gateway / WAF"]
    G --> A1["AS instance 1"]
    G --> A2["AS instance 2"]
    G --> A3["AS instance 3"]
    A1 --> L[("Distributed limiter")]
    A2 --> L
    A3 --> L
    A1 --> D[("Grants / tokens DB")]
    A2 --> D
    A3 --> D
~~~

### Quota Check and Update Must Be Atomic

With Redis or an equivalent shared store, "read count → compute refill → decrement → save" must run **atomically** (e.g., via appropriate Lua scripts/transactions). If two instances both read 1 remaining token and both permit, the quota has been bypassed.

An AS-side interface might look like:

~~~text
interface IssuanceLimiter:
    reserve(
        key = trustedClientOrSourceKey,
        grant = normalizedGrantType,
        cost = requestCost,
        timestamp = trustedServerClock
    ) -> ALLOW(reservationId) | DENY(retryAfterSeconds)
~~~

This is **contract pseudocode**, not an off-the-shelf library. In multi-region deployments, decide whether quotas must be **globally exact** or accept **approximate per-region limits**. Multi-region setups may combine local quotas with global quotas to cut latency, while understanding the bounded overshoot during sync windows.

### Should Limiter Failures Fail-Open or Fail-Closed?

There is no single answer for every path:

| Situation | Option to Consider | Risks to Understand |
|---|---|---|
| Unauthenticated internet traffic spike | Prefer edge blocking/defense and fallback quotas | Unconditional fail-open easily crashes the AS |
| Critical internal service loses limiter connection | Tightly bounded local fallback quota plus alerts | Full fail-closed can disrupt vital business workflows |
| Grant/refresh request shows attack indicators | Deny or require stronger checks per policy | Never skip grant/token checks just because the limiter failed |
| Limiter loses distributed state | Temporary local caps, circuit breakers, controlled load shedding | Quota enforcement becomes approximate |

**Regardless of fallback choice, never fail-open on client authentication, grant verification, PKCE, rotation, or authorization.** Fail-open here applies solely to **auxiliary rate quotas**, never bypassing core security checks.

### Quota Counting vs. Grant Consumption: Avoid Ordering Bugs

A safe design establishes:

1. Prior to heavy checks, apply **cheap admission control**.
2. After authenticating sufficient context, evaluate **finer client/tenant/grant quotas**.
3. Before issuance, verify and **consume the grant/rotate the refresh token atomically**; stop two requests from redeeming the same grant.
4. Build the token response once from transaction results and never issue tokens if the grant was already used or revoked.
5. Record metrics/quota charges per designed semantics, handling reservation failures cleanly **without making codes/refresh tokens multi-use**.

Never **consume an authorization code and then reject due to quota**: the client loses its code without ever receiving a token. Conversely, never **sign a token, wait on quota, and roll back in a way that fails to revoke an already-emitted token**. Align reservations, grant transactions, and responses carefully—especially when DB, limiter, and AS span separate systems.

## 8. Java Illustration: Rate-Limiting PEP Before Issuance Logic

The following illustrates a **Java 17/Spring use case** with an internal policy interface. It is not a standalone runnable app and does not replace the token endpoint provided by an Authorization Server framework; the goal is clarifying check placement.

~~~java
public interface IssuanceRateLimiter {
    LimitDecision check(String trustedKey, String grantType);
}

public record LimitDecision(
    boolean allowed,
    long retryAfterSeconds
) {}

public final class TokenRequestHandler {
    private final IssuanceRateLimiter limiter;
    private final ClientAuthenticator authenticator;
    private final GrantValidator grantValidator;
    private final TokenIssuer issuer;

    public TokenResponse handle(TokenRequest request, TrustedNetworkSource source) {
        // Coarse pre-auth admission layer before expensive checks.
        LimitDecision preAuth = limiter.check(
            "edge:" + source.stableKey(), request.normalizedGrantType());
        if (!preAuth.allowed()) {
            throw new TooManyRequestsException(preAuth.retryAfterSeconds());
        }

        VerifiedClient client = authenticator.authenticate(request);

        // Never use raw request client_id as a trusted identity.
        LimitDecision clientQuota = limiter.check(
            "client:" + client.id(), request.normalizedGrantType());
        if (!clientQuota.allowed()) {
            throw new TooManyRequestsException(clientQuota.retryAfterSeconds());
        }

        // Includes PKCE/single-use code, refresh rotation, audience,
        // scope/grant, and per-grant policies.
        VerifiedGrant grant = grantValidator.validateAndConsumeAtomically(
            client, request);

        return issuer.issueWithinVerifiedGrant(client, grant);
    }
}
~~~

`TrustedNetworkSource`, `VerifiedClient`, `VerifiedGrant`, `TokenIssuer`, and the exceptions are **illustrative application-designed types**. Production requires distributed **atomic limiters**, transactional grant checks, timeouts, deduplication, quota ordering, and matching HTTP codes. Notably, `validateAndConsumeAtomically` and `issueWithinVerifiedGrant` must coordinate if token signing or state persistence fails; writing two lines does not magically make distributed calls atomic.

Never write an interceptor that "rate-limits by `client_id` in JSON" and call it secure, since attackers can pick any client name. In Spring, if adding filters to the chain, verify they **do not miss the actual token endpoint** managed by the Authorization Server framework.

## 9. When Limits Are Exceeded: HTTP 429, OAuth Errors, and Retries

### HTTP 429 Too Many Requests

For standard HTTP throttling, return **429 Too Many Requests** with **`Retry-After`** telling the client when it may retry:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
Cache-Control: no-store
Content-Type: application/json

{"error":"rate_limited"}
~~~

`Retry-After: 5` here is an **illustrative 5 seconds**, not a standard default. Clients should use exponential backoff, jitter, and retry caps; respect `Retry-After` if supplied rather than immediately re-flooding.

At the OAuth token endpoint, **do not conflate** throttling with grant errors:

| Condition | Typical Response | Meaning |
|---|---|---|
| **Hit HTTP issuance rate limit** | `429` and optionally `Retry-After` | Retry per policy; does not imply invalid grant |
| **Wrong, expired, or invalid authorization code/refresh token** | OAuth `invalid_grant`, typically HTTP `400` | Grant rejected; never loop endlessly |
| **Client authentication failed** | `invalid_client`; HTTP `401` in appropriate context | Client unauthenticated; throttling does not replace validation |
| **Client not permitted to use grant** | `unauthorized_client` (per OAuth error semantics) | Grant/client registration policy |
| **Device Flow awaiting user approval** | `authorization_pending` | Continue polling per interval |
| **Device Flow polling too fast** | `slow_down` | Increase interval per RFC 8628 |
| **Infrastructure overload not caused by one client** | `503 Service Unavailable` and backoff in some designs | Shared availability issue, not necessarily per-client quota |

With OAuth, error payloads must conform to the **corresponding endpoint, grant, and profile**; not every AS returns JSON `{"error":"rate_limited"}` under the same extension. When using RFC 6749 token error responses, do not invent custom error codes and pretend they are standard OAuth error codes.

**Do not expose details aiding account/client enumeration**, such as disclosing exactly which accounts exist, remaining password guesses, or which clients are active. Quotas can be communicated to legitimate clients via admin channels while keeping public API errors uniform.

### Safe Client Retries Without Causing Request Storms

- **429 or 503:** respect `Retry-After` if present, apply exponential backoff + jitter; bound retry budgets and prevent synchronized fleet retries.
- **`invalid_grant`:** do not keep retrying old codes/refresh tokens forever; investigate expiry, reuse, rotation, or restart the flow when appropriate.
- **`invalid_client`:** do not brute-force credentials; fix client/secret configuration safely.
- **Authorization Code Flow:** once a code is consumed, retrying the same code will never grant a second exchange.
- **Refresh token rotation:** clients should coordinate **one active refresh per token family/session** and persist new tokens safely; timeouts do not prove the initial request failed.
- **Device Flow:** obey `interval`, `authorization_pending`, and `slow_down` rather than applying generic business-API retry loops.

## 10. Rate Limits and Token Security: What They Do and Do Not Solve

| Issue | How Rate Limiting Helps | Protections Still Required |
|---|---|---|
| **Leaked bearer access token** | Slows attacker's pace of minting fresh tokens | TLS, secure storage, narrow audience/scope, short lifetime, revocation, sender-constraining where suitable |
| **Stolen refresh token** | Caps `/token` calls and surfaces spikes | Rotation/reuse detection, client binding, session/grant revocation |
| **Client secret guessing** | Throttles guesses, detects brute force | Proper client authentication, strong secrets/mTLS/`private_key_jwt` per design |
| **Replayed authorization code** | Slows code guessing/probing | Short-lived codes, atomic single-use, PKCE, client/redirect binding |
| **Forged JWT** | Does not fix directly | Signature checks, trusted algorithms/keys, `iss`, `aud`, `exp`, type/profile |
| **Scope abuse** | Bounds frequency of requesting sensitive scopes | Validate grants and permitted rights; never auto-expand scopes |
| **Out-of-bounds resource access** | Does not solve itself | Resource Server checks scope, tenant, owner, role, live data, and business policy |
| **Unauthorized token exchange delegation** | Limits exchange request frequency | AS verifies subject/actor and target resource server permissions |

Example: An attacker holds a valid bearer access token with `aud=payments-api` and `scope=payment:write`. They can **call Payments API directly with that token**, without ever requesting a new one. Issuance rate limits at the AS **cannot stop** requests using an existing access token. Payments API needs its own **resource/transaction rate limiting**, object-level authorization, anti-replay/transaction confirmations, and fraud detection.

## 11. Monitoring, Alerting, and Policy Tuning

Rate limiting is effective only with telemetry. Signals to measure:

| Signal | Breakdown to Track | Purpose |
|---|---|---|
| **RPS at `/token`** | Grant type, client class, edge zone | Spot bursts and size capacity |
| **429 / `slow_down` rejection rate** | Grant/authenticated client (anonymized as needed) | Spot overly tight limits or abuse |
| **`invalid_client` / `invalid_grant` rate** | Source/client group, without secrets | Spot misconfigs, brute force, and replay |
| **Successful tokens issued/minute** | Access/refresh, JWT/opaque, tenant, audience | Forecast AS/DB/HSM costs |
| **p50/p95/p99 token issuance latency** | Grant type and infrastructure layer | Alert on SLO degradation |
| **Concurrent issuance/signing operations** | HSM/KMS/DB pool/AS instance | Prevent system overload |
| **Refresh reuse/race events** | Hashed session/token family IDs | Detect stolen tokens or concurrency bugs |
| **Limiter backend errors** | Region, instance, datastore | Evaluate fallback behavior |

Never put access tokens, refresh tokens, authorization codes, client secrets, or OTPs into logs or metric labels. `client_id` and subject IDs may be sensitive identifiers; use grouping labels, managed hashes, or low-cardinality metrics, keeping detailed audits inside access-controlled systems when needed.

### Threshold Selection Process

1. **Measure baselines** by grant, client class, tenant, and resource before tightening limits.
2. **Estimate capacity** of AS, DB, signing/KMS, and downstream dependencies, including legitimate traffic spikes.
3. **Adopt multi-layer policies** (edge requests, verified clients, tenants, grants, concurrency) with suitable burst allowances.
4. **Enable observe-only/shadow mode** if supported by infrastructure to estimate false positives.
5. **Canary and tune** using 429 metrics, issuance failures, latency, login completion rates, and refresh errors.
6. **Re-evaluate on changes**: new client launches, access token TTL adjustments, JWT-to-opaque migrations, or adding token exchange all shift RPS.

Changing **access token TTL** directly affects refresh traffic: shorter TTLs increase `/token` load even while shrinking bearer token exposure windows. Balance security and AS capacity rather than slashing TTLs without re-sizing quotas.

## 12. Test Matrix: Security and Availability

| Case | Input | Expected Outcome |
|---|---|---|
| **Valid client within quota** | Valid `client_credentials`, normal rate | Issues token with right audience/scope/lifetime |
| **Burst exceeding token bucket** | Rapid requests from same valid client | Rejects excess requests; does not sign or persist out-of-policy tokens |
| **Attacker spoofs client ID** | Many unauthenticated requests claiming victim `client_id` | Cannot easily exhaust victim's authenticated quota via self-declared input |
| **Many users behind NAT** | Legitimate requests sharing one public IP | Does not mass-block users solely due to an IP-only quota |
| **IP-rotating botnet** | Many IPs attacking one grant | Source/resource caps and additional risk signals engage |
| **Multiple AS instances** | Concurrent requests across replicas | Cluster/region quota enforced per design; no double-spending buckets beyond documented bounds |
| **Reused authorization code** | Two requests exchanging same code | At most one valid code consumption; other rejected |
| **Refresh rotation race** | Two tabs send same R1 nearly simultaneously | No unauthorized dual token branches; handles reuse/race per policy |
| **429 and retry** | Client throttled then retries after `Retry-After` | No retry storm; grants not consumed solely on quota rejection |
| **Device Flow polling too fast** | Poll prior to interval | Returns `slow_down`/grant policy response; client increases interval |
| **JWT signing overloaded** | KMS latency spikes | Concurrency limiter/backpressure prevents unbounded pool exhaustion |
| **Limiter datastore fails** | Redis/shared limiter unreachable | Fallback per policy, alerts; never skips auth/grant validation |
| **Client privileges revoked** | Continues asking for elevated scopes after role change | AS refuses to issue scopes beyond current entitlements |
| **Token exchange wrong audience** | Client requests token for unauthorized API | AS denies or issues only permitted resources/scopes |
| **Revoked opaque token** | Inactive opaque token presented at resource API | RS denies via introspection; issuance quotas don't replace this step |
| **Old bearer token calls API** | No new token requested, hammering resource directly | AS rate limits have no direct effect; RS enforces its own limits |

### Case Study Exercise

The **Shop Mobile** app uses 10-minute access tokens and rotating refresh tokens. The team recently cut access-token TTL from 30 minutes to 10 minutes, yet left a `5 requests/minute per IP` quota on the token endpoint. Every peak hour, thousands of corporate/NAT users share one public IP; many concurrent refreshes get 429. Upon seeing 429, the client retries 10 times/second while two tabs of the same user keep refreshing concurrently with R1.

**Question 1: Why does the current limiter fail even without an attack?**

An IP-only quota lumps many legitimate users into one bucket. Shorter TTLs increase refresh frequency; the old policy was never re-sized. Retries without backoff trigger a new request storm.

**Question 2: What needs to change?**

Adopt multi-layer quotas: generous edge network-source admission, quotas per authenticated client, per verified user/session and grant, plus system concurrency limits. Re-size to the new baseline, support `Retry-After`/backoff+jitter, and consider separate quotas for refreshes vs. logins or M2M.

**Question 3: If two tabs both exchange R1, is raising the quota enough?**

No. Clients must use **single-flight refresh** and persist new refresh tokens safely. The AS must ensure **atomic** rotation, reuse checks, and race policies; rate limiting does not replace refresh token security.

**Question 4: If Shop Mobile already holds an access token and calls Payment API 1,000 times/minute, will the `/token` quota stop it?**

No. That traffic is **access token usage at the Resource Server**, not token issuance. Payment API needs audience/scope/object permission checks, business rate limits, and its own anti-abuse controls.

## 13. Token Issuance Rate Limiting Implementation Checklist

1. **Identify all entry points:** Do `/authorize`, login/MFA, `/token`, device flow, token exchange, introspection, and revocation each have tailored policies rather than one blanket quota?
2. **Classify grants:** Are authorization code, refresh token, client credentials, device polling, and exchange sized to real traffic patterns?
3. **Multi-dimensional limits:** Edge/source, **authenticated** client, verified tenant/user/session, and system-wide concurrency quotas?
4. **Anti-spoofing & anti-DoS:** Avoid relying solely on IP or self-declared `client_id` for all decisions; defend against high-cardinality buckets?
5. **Explicit algorithms:** Are bursts, refill/windows, concurrency caps, and counting semantics documented?
6. **Multi-instance sync:** Atomic quota updates, cross-region/fallback strategies, and race monitoring in place?
7. **Never weaken grants:** Are PKCE, single-use authorization codes, refresh token rotation, and token exchange delegation still fully verified?
8. **Least-privilege issuance:** Issue tokens strictly within AS-permitted `aud`, `scope`, and lifetimes, even when requests sit within quota?
9. **Protocol-compliant responses:** Distinguish 429/`Retry-After` from `invalid_grant`, `invalid_client`, and device flow's `slow_down`?
10. **Safe client retries:** Backoff, jitter, retry budgets, single-flight refreshes, and never reusing codes/tokens in ways that break rotation?
11. **Observability & alerts:** Measure attempts/failures/successes, latency, issuer capacity, token reuse, and limiter errors while strictly avoiding logging secrets/tokens?
12. **Regression tests:** Test multi-instance, shared NAT, botnets, Redis outages, forged tokens, changing permissions, overloads, and edge bypasses to verify defense layers?

**Key takeaway:** Token issuance rate limiting is **an availability and anti-abuse policy wrapped around the Authorization Server**. Doing it right requires **counting both failed requests and issued tokens**, distinguishing each grant, using trustworthy identity keys, atomic distributed limiters, and responses enabling clients to retry safely. Quotas only govern **how often one may try or receive tokens**; authority to issue and use tokens still rests on **valid grants, issuer, audience, scope, lifetime, refresh token protection, and resource server policies**.

### Standard References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** token endpoint, grant types, `scope`, and token error responses.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** using bearer tokens at resource servers, distinct from issuance.
- **RFC 8628 — OAuth 2.0 Device Authorization Grant:** polling, `interval`, `authorization_pending`, and `slow_down`.
- **RFC 8693 — OAuth 2.0 Token Exchange:** token exchange grant and delegation checks for downstream tokens.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** specifying target resources when requesting tokens.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** claims and profile of JWT access tokens.
- **RFC 7662 — OAuth 2.0 Token Introspection:** verifying validity of opaque/reference tokens.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens, distinct from issuance.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `aud`, `exp`, `jti`, and JWT rules.
