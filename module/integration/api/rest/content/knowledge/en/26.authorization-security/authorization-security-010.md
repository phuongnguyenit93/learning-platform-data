# Protecting Sensitive Business Flows from Automated Abuse

API **POST /v1/campaigns/{id}/redemptions** can receive a valid JWT and valid JSON and still be drained of offers by automated accounts. Likewise, valid reservation requests can lock up inventory in bulk. **Correct authentication and authorization are not enough to stop abuse of legitimate actions.**

This lesson belongs to **Authorization and Security** in the **INTEGRATION_API_REST** module, combining HTTP, idempotency, Java/Spring, business limits, and testing. Curb abuse while still respecting genuine users, accessibility, and privacy.

## 1. Learning Objectives and Scope

After this lesson, you can:

1. Distinguish **legitimate bot traffic**, beneficial automation, **resource exhaustion**, **BOLA/IDOR**, and **abuse of sensitive business flows**.
2. Identify business invariants needing protection across **sign-up, OTP delivery, inventory holds, promo redemptions, checkout, payouts, and rewards**.
3. Design defense in depth: **authentication → authorization → rate/cost limits → risk policy → atomic data updates → auditing**.
4. Choose **quotas, rate limits, concurrency limits, CAPTCHA/challenges, and step-up MFA** using trusted signals and assessing user impact.
5. Use **HTTP 429, Retry-After, 401, 403, 404, 409, 412, 422** semantically and return consistent **Problem Details**.
6. Implement a Spring Boot/Spring Security example with Redis atomic counters and conditional SQL updates, understanding each control's limitations.
7. Test concurrency, replays, tenant swaps, quota exhaustion, Redis/DB failures, false positives, and incident recovery.

**Abuse** depends on the impact of an entire action sequence, not syntax errors. **Not all automation is malicious**: partner batches, accessibility tools, and fast legitimate users can be valid. Measure false positives and provide exceptions/appeals.

## 2. Threat Model Across Business Journeys

Model **who receives benefits, what resources are held/consumed, irreversible actions, and signals exceeding product intent**.

| Flow | Abuse to prevent | Invariant to preserve | Typical controls |
|---|---|---|---|
| Sign-up / login | Mass account creation, credential stuffing | Cap auth cost, do not enumerate accounts | Multi-dimensional rate limits, risk detection, appropriate MFA |
| OTP / password reset | OTP bombing, code brute-forcing, user enumeration | Single-use codes, short TTL, attempt caps | Per-account/destination quotas, cooldowns, atomic consumption |
| Ticket / slot holds | Scalping, holding inventory then abandoning | Held count never exceeds stock, proper TTL/cleanup | Actor/beneficiary quotas, atomic holds, lease expiration |
| Promotions / rewards | Sybil accounts, duplicate claims, referral abuse | Each eligible subject receives exact benefit count | Unique constraints, eligibility checks, risk review |
| Checkout / payment | Card testing, abnormal purchase volume, replay | No duplicate orders/charges, no negative stock | Idempotency, step-up, cost caps, PSP controls |
| Payout destination change | Account takeover, changing payout target and draining | Real authorized owner confirms the change | Re-auth/step-up, cooling-off periods, alerts and audit |
| Search / report export APIs | Scraping, spawning expensive jobs | Resource/cost fairness | Pagination/max sizes, cost budgets, async job quotas |

**BOLA** is accessing unauthorized resources; **business-flow abuse** can happen on legitimate resources. **Rate limits do not replace authorization**, and vice versa.

### 2.1. Assets, Actors, and Trust Boundaries

Identify users, tenants, sessions, devices, beneficiaries, offers, inventory, and payment orders. Trust boundaries:

- **Verified JWTs/sessions** identify callers, but do not prove one person controls only one account or device.
- **IP, User-Agent, and device fingerprints** are only correlative signals—shared, mutable, or spoofable; never use them as sole user identity.
- **`tenantId`, `userId`, `promoCode`, `beneficiaryId` in JSON/queries** are untrusted inputs to validate, not proof of permission.
- **Webhooks, message queues, and partner retries** can also be replayed: verify signatures, trusted origins, and deduplicate by operation ID.
- **CDNs/WAFs/gateways** see only part of HTTP; services and databases know whether a transaction violates business invariants.

### 2.2. Mapping a Sensitive Flow

~~~mermaid
flowchart TD
    A["Client POST /redemptions"] --> B["Gateway: TLS, max body, admission"]
    B --> C["Spring Security: token/issuer/audience"]
    C --> D["Service: owner/tenant/eligibility"]
    D --> E{"Risk / policy budget"}
    E -->|Block or verify| F["429 / 403 / step-up per contract"]
    E -->|Proceed| G["DB transaction: quota + unique + inventory"]
    G -->|Used/over quota| H["409 or idempotent replay result"]
    G -->|Commit| I["201 + Location / result"]
    G --> J["Outbox + deduplicated audit"]
~~~

Illustrative diagram; exact order depends on the contract. Detect **replays with the same Idempotency-Key after authz**, before counting a new benefit claim; still limit replay spam.

## 3. Different Limits Protect Different Things

### 3.1. Rate Limits, Quotas, and Concurrency

| Mechanism | Question answered | Example |
|---|---|---|
| **Rate limit** | How many requests are allowed per unit time? | 6 OTP sends / 10 minutes / account |
| **Business quota** | How many benefits may one person or beneficiary claim? | 1 code claim / campaign / eligible user |
| **Concurrency limit** | How many tasks may run/hold slots simultaneously? | 2 active report export jobs / tenant |
| **Cost budget** | How much total compute/money/items may be consumed? | 100,000 compute units / day / tenant |
| **Velocity signal** | How abnormally is an action sequence spiking? | Multiple accounts changing to the same payout target |
| **Global circuit breaker** | Must the system shed load when upstream/DB saturates? | Temporarily throttle new jobs when queues fill |

**Rate limits differ from business quotas:** slow bots can still drain offers; failed OTPs still burn SMS/CPU. Gateways protect general traffic, services enforce policies, and **databases enforce invariants**.

### 3.2. Designing Keys for Each Limit

Key off **tenant + verified actor + operation + beneficiary**. Normalize emails/phone numbers before pseudonymizing with **HMAC**; never store raw PII/tokens/session IDs in keys or logs.

IP is only an auxiliary signal: NAT puts many users behind one address. **Forwarded/X-Forwarded-For** is trustworthy only when ingress strips/overwrites client-supplied headers.

Pre-auth flows need quotas by network, OTP destination, and global budget; avoid locking out legitimate accounts merely because attackers send many attempts.

### 3.3. Rate-Limiting Algorithms

- **Fixed window counter:** easy with Redis INCR/EXPIRE, but allows boundary bursts.
- **Sliding window/log:** smoother over time at higher memory/CPU cost; logs grow unless TTL-trimmed.
- **Token bucket:** permits short bursts then refills steadily, suited for interactive APIs.
- **Leaky bucket/queue:** smooths execution rate; must cap queue size and wait time rather than queuing infinitely.

Choose based on user/downstream behavior, measuring load, cost, and false positives; no single threshold fits all APIs.

## 4. HTTP Contract When Limiting or Rejecting

APIs must give clients actionable feedback **without exposing fraud detection logic**.

~~~http
POST /v1/campaigns/c-17/redemptions HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: redeem-c17-transaction-019
Content-Type: application/json

{"offerCode":"WELCOME-17"}
~~~

Temporary throttling response:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 60
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Too many requests",
  "status": 429,
  "detail": "Please retry later.",
  "code": "RATE_LIMITED"
}
~~~

**Retry-After** takes seconds or an HTTP-date; clients should add jitter/backoff to avoid **thundering herds**. Never return 429 when a benefit is already exhausted, misleading clients into waiting and retrying.

| Cause | Typical HTTP | Notes |
|---|---|---|
| Missing/expired credentials | **401 Unauthorized** | Appropriate challenge; do not convert into 429 |
| Authenticated but unauthorized | **403 Forbidden** or **404 hiding resource** | Do not reveal other owners/tenants |
| Malformed JSON/field constraints | **400 Bad Request** | Validate before workflow; leak no data |
| Temporary request rate exceeded | **429 Too Many Requests** | Retry-After or rate-limit metadata if in contract |
| Benefit already claimed / business quota exhausted | **409 Conflict**, or **422** per domain | Discourage pointless retries |
| Modifying resource with stale ETag | **412 Precondition Failed** | Distinct from limits |
| Step-up authentication required | **401/403 + contract challenge** | Never treat CAPTCHA as authorization |
| Server overloaded / dependency down | **503 Service Unavailable** | Retry within budget, never label user as "fraud" |

**Problem Details (RFC 9457)** needs stable error codes and safe trace IDs; never emit fingerprints, internal risk reasons, SQL, or secrets.

## 5. Atomic Limits Across Multi-Replica Systems

Four instances with separate in-memory counters can allow four times the quota. Use **shared/atomic counters**, and enforce benefits with **database transactions**.

### 5.1. Fixed-Window Redis INCR + EXPIRE via Lua

Example: **10 attempts / 60 seconds / actor + campaign**. Lua provides **atomic INCR + EXPIRE** on shared Redis.

~~~lua
-- KEYS[1]: server-pseudonymized key.
-- ARGV[1]: TTL in seconds.
local n = redis.call('INCR', KEYS[1])
if n == 1 then
    redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1]))
end
return n
~~~

Spring Data Redis (Java 17, Spring Boot 3) can execute Lua from a service component:

~~~java
import java.time.Duration;
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Component;

@Component
class RedemptionRateBudget {
    private static final int MAX_PER_WINDOW = 10;
    private static final int WINDOW_SECONDS = 60;
    private static final String SCRIPT = """
            local n = redis.call('INCR', KEYS[1])
            if n == 1 then
                redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1]))
            end
            return n
            """;

    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> incrementScript;

    RedemptionRateBudget(StringRedisTemplate redis) {
        this.redis = redis;
        this.incrementScript = new DefaultRedisScript<>();
        this.incrementScript.setScriptText(SCRIPT);
        this.incrementScript.setResultType(Long.class);
    }

    boolean allow(String pseudonymousActorCampaignKey) {
        String key = "abuse:redemption:" + pseudonymousActorCampaignKey;
        Long count = redis.execute(incrementScript,
                List.of(key), String.valueOf(WINDOW_SECONDS));
        if (count == null) {
            throw new IllegalStateException("Budget unavailable");
        }
        return count <= MAX_PER_WINDOW;
    }
}
~~~

**Limitations:** fixed windows measured from the first request allow boundary bursts; counters do not prove identity, fairness, or successful claims. Redis failover can lose counters; **never use it as the final financial safeguard**.

Quota keys are generated server-side from verified identity/campaign and **HMAC**. Never use raw emails/JWTs or client-chosen keys; OTPs require per-destination quotas, not just IP.

### 5.2. Fail Open or Fail Closed When Redis Fails?

No single fail-open/fail-closed policy fits every route:

- **Newsletter signup / catalog reads**: may degrade to conservative gateway quotas with alerts if risk is acceptable.
- **Budgeted coupon claims, payouts, paid OTPs**: usually prefer halting value-consuming operations when quotas cannot be verified; return **503** with a neutral message and retry budget.
- **Requests with an already-recorded idempotent result**: if the datastore confirms the prior result, return it per contract without creating a new operation.

Maintain **SLOs/runbooks** for Redis; never disguise outages as 429 or fall back to unbounded local RAM. Test failover, TTLs, and multi-replica behavior.

### 5.3. Rate Limiting Does Not Replace Concurrency Limits

A 20-minute job consumes resources even at low RPS. Cap **QUEUED/RUNNING** counts using leases/TTLs, cleanup, and queue capacity. Never return 202 unless the job has been durably accepted.

## 6. Enforcing Invariants in the Database Instead of Blocking Bots Alone

In a **100-claim** campaign allowing one claim per beneficiary, two requests can both read **remaining=1** and both decrement under naive check-then-act:

~~~text
// Anti-pattern: two transactions both read remaining = 1.
if (campaign.remaining > 0 && !alreadyRedeemed(user)) {
    campaign.remaining--;
    createRedemption();
}
~~~

Replace with **transactions and data constraints**:

~~~sql
-- Execute inside transaction; requires proper tenant/campaign WHERE clauses.
UPDATE campaigns
   SET remaining = remaining - 1
 WHERE id = :campaign_id
   AND tenant_id = :tenant_id
   AND status = 'ACTIVE'
   AND starts_at <= CURRENT_TIMESTAMP
   AND ends_at > CURRENT_TIMESTAMP
   AND remaining > 0;

-- Proceed only when affected_rows = 1.
INSERT INTO redemptions
       (id, campaign_id, tenant_id, beneficiary_id, created_at)
VALUES (:redemption_id, :campaign_id, :tenant_id,
        :beneficiary_id, CURRENT_TIMESTAMP);
~~~

Add **UNIQUE (tenant_id, campaign_id, beneficiary_id)** and proper foreign keys. Insert failures must roll back the decrement; check **affected rows = 1** rather than trusting cached prechecks. Cross-campaign quotas need separate ledgers/constraints.

A unique userId does not stop one person creating multiple accounts. Verify legitimate beneficiaries and minimize data; fingerprints are not identities.

### 6.1. State Machines Prevent Repeats and Step Skipping

Holds/charges should follow explicit states and conditional transitions:

~~~text
NEW -> ELIGIBLE -> RESERVED -> CONFIRMED
                   |            |
                   v            v
                 EXPIRED      REFUNDED
~~~

**confirm** requires valid actor/tenant, TTL, and state, enforced via conditional UPDATE on status/version. Workers and webhooks must obey the same state machine.

### 6.2. Idempotency Serves Retries, Not Extra Reward Quotas

**Idempotency-Key** identifies a **logical operation** for retries; **it never grants extra claims**. The server must:

1. **Scope** keys by tenant/principal/operation and authenticate the actor.
2. Store a **payload fingerprint**; reusing a key with a different payload must be rejected.
3. Persist state/result/TTL with **unique constraints and transactions**.
4. Replays return the prior result or processing state, **creating zero new side effects**.
5. Timeouts after commit require reconciling operation status.

Example constraints:

~~~sql
CREATE UNIQUE INDEX uq_redemption_operation
    ON redemption_operations
       (tenant_id, actor_id, operation_key);

CREATE UNIQUE INDEX uq_redemption_benefit
    ON redemptions
       (tenant_id, campaign_id, beneficiary_id);
~~~

Two requests with the same key may arrive before commit: use a **unique claim**, wait or return in-progress, and read the stored result after commit. **`DataIntegrityViolationException`** typically requires a new transaction to re-read; never put PII/card data in fingerprints or logs.

### 6.3. Protecting Operation Order and Budgets

For **refunds or payout-target changes followed by withdrawals**, add beneficiary verification, **cooling-off** periods, step-up MFA, amount quotas, atomic balance checks, and manual review. These are **server-side policies**, not JavaScript checks.

PSPs do not roll back atomically with your DB: use operation IDs, idempotency, outboxes, event deduplication, and reconcile **PENDING/UNKNOWN** states after timeouts.

## 7. Risk-Based Policies, Step-Up Verification, and Fairness

Requiring CAPTCHAs or locking accounts on every request can be weaponized into a DoS against victims. Tier controls by **value, velocity, history, device, and beneficiary**.

| Risk level | Typical response | Things to watch |
|---|---|---|
| Low | Allow with minimal telemetry | Avoid needless friction |
| Elevated spike | Rate limit, reduce concurrency, or cooldown | Provide accurate Retry-After, avoid arbitrary "shadow bans" |
| Suspicious, needs verification | Step-up MFA / re-auth / challenge | Verify evidence server-side, provide accessible paths |
| High value / high impact | Hold in PENDING_REVIEW, run extra checks | Never report completed/credited before commit |
| Clear abuse evidence | Deny, alert, investigate, revoke valid grants | Audit, offer appeals, restrict data sharing |

**CAPTCHA does not replace authz/quotas/DB invariants**. Verify challenges **server-side** binding action, TTL, and replay prevention; never trust a JavaScript boolean. Support accessibility and alternative verification paths.

**Step-up MFA** for payout target changes or large withdrawals must check **auth_time and acr/amr** per IdP, bound to principal, action, transaction, and TTL; an earlier login MFA alone is insufficient.

Track **false-positive rates**, retention, and appeals; store only minimal reason codes and never expose detailed blocking rules.

## 8. Java/Spring: A Controlled Benefit-Claiming API

Spring Boot 3/Java 17 example with JWT and atomic DB commits. **Skeleton** requires implementing identity, services, Redis/SQL, and risk policies.

### 8.1. Protecting Routes with Spring Security

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class RedemptionSecurity {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST,
                        "/v1/campaigns/*/redemptions")
                    .hasAuthority("SCOPE_campaign:redeem")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 ->
                    oauth2.jwt(Customizer.withDefaults()))
            .sessionManagement(session ->
                    session.sessionCreationPolicy(
                            SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable());
        return http.build();
    }
}
~~~

Only **disable CSRF** for bearer-only APIs not using auto-sent cookies; browser sessions/BFFs still need CSRF protection. Verify JWT **issuer, audience, lifetime, and algorithm**; scopes do not replace tenant/beneficiary authorization.

### 8.2. Controller Only Coordinates HTTP

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import java.net.URI;
import java.util.UUID;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.util.UriComponentsBuilder;

record RedemptionInput(@NotBlank @Size(max = 80) String offerCode) {}
record RedemptionView(UUID id, String status) {}
record VerifiedActor(UUID tenantId, UUID userId) {}

interface VerifiedActorResolver {
    VerifiedActor fromValidatedJwt(Jwt jwt);
}

interface RedemptionWorkflow {
    // Key scoped by actor/operation and replay responses.
    RedemptionView redeem(VerifiedActor actor, UUID campaignId,
                          RedemptionInput input, String idempotencyKey);
}

@RestController
@RequestMapping("/v1/campaigns/{campaignId}/redemptions")
class RedemptionController {
    private final RedemptionWorkflow workflow;
    private final VerifiedActorResolver actorResolver;

    RedemptionController(RedemptionWorkflow workflow,
            VerifiedActorResolver actorResolver) {
        this.workflow = workflow;
        this.actorResolver = actorResolver;
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<RedemptionView> redeem(
            @PathVariable UUID campaignId,
            @RequestHeader("Idempotency-Key") String idemKey,
            @Valid @RequestBody RedemptionInput input,
            @AuthenticationPrincipal Jwt jwt) {
        VerifiedActor actor = actorResolver.fromValidatedJwt(jwt);
        RedemptionView result = workflow.redeem(
                actor, campaignId, input, idemKey);
        URI location = UriComponentsBuilder
                .fromPath("/v1/redemptions/{id}")
                .encode().buildAndExpand(result.id()).toUri();

        return ResponseEntity.created(location)
                .cacheControl(CacheControl.noStore())
                .body(result);
    }
}
~~~

**201 + Location** is for initial creation only. Replays with the same key must return the original result/status/headers per contract; the controller omits the replay branch. A new key must never grant extra benefits.

Validate Idempotency-Key, scope/fingerprint; never trust self-declared tenants. **Relative Location** prevents Host spoofing; absolute URLs must use a trusted public base URL.

### 8.3. Service Boundary: Order of Controls

~~~text
1. Verify JWT -> actor from validated issuer/audience/claims.
2. Check campaign/tenant/beneficiary within visible authorized scope.
3. Look up durable operation (actor, campaign, idemKey, payload fingerprint):
   - Completed + same payload -> return saved result.
   - Different payload -> reject; in-progress -> return appropriate status.
4. For new requests: rate/cost budget -> risk policy/step-up if required.
5. Start DB transaction:
   claim operation -> condition campaign ACTIVE -> decrement remaining
   -> insert redemption UNIQUE beneficiary -> save result -> outbox.
6. Commit; only then return 201 + Location.
7. Consumer processes outbox idempotently; audit, metrics, and alerts.
~~~

**Authorize before looking up operation IDs** to avoid leaking tenants. Do not count replays as new redemptions, but cap replay spam. Return 503/fail-safe on Redis/DB errors.

### 8.4. Exception Mapping for 429

~~~java
import java.net.URI;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

class RateBudgetExceeded extends RuntimeException {}

@RestControllerAdvice
class AbuseProblemAdvice {
    @ExceptionHandler(RateBudgetExceeded.class)
    ResponseEntity<ProblemDetail> rateLimited(RateBudgetExceeded ignored) {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(
                HttpStatus.TOO_MANY_REQUESTS, "Please retry later.");
        body.setType(URI.create(
                "https://api.example.test/problems/rate-limited"));
        body.setTitle("Too many requests");
        body.setProperty("code", "RATE_LIMITED");
        return ResponseEntity.status(HttpStatus.TOO_MANY_REQUESTS)
                .contentType(MediaType.valueOf("application/problem+json"))
                .header(HttpHeaders.RETRY_AFTER, "60")
                .header(HttpHeaders.CACHE_CONTROL, "no-store")
                .body(body);
    }
}
~~~

**Retry-After: 60** is illustrative; real values should come from **TTL/reset time** and be tested through gateways. Map 409/422, 401/403, and 503 separately rather than collapsing into 429.

## 9. Flow-Based Testing, Including Concurrency and Infrastructure Faults

| Scenario | Outcome to prove |
|---|---|
| Missing bearer token / wrong scope | 401/403 from security chain, no redemption created |
| Tenant A JWT targets Tenant B campaign | 403/404 without disclosing campaign or consuming budget |
| Exceeding 10 requests/window across replicas | Shared counter blocks per policy, 429 + Retry-After |
| Same key and payload after commit | Replay returns prior result, **does not decrement remaining twice** |
| Same key, different payload | Rejected, does not adopt another request's record |
| Two different keys for the same beneficiary | Unique constraint permits **at most one claim**, counter rolls back |
| Two actors race for the last slot | Total redemptions never exceed initial remaining count |
| Redis error / DB timeout | 503/fail-safe per policy, never flagged as user abuse |
| Repeated wrong OTP attempts | Attempt cap and single-use consumption, no recipient enumeration |
| Shared NAT, accessibility, partner batch scenarios | Measure false positives and provide approved limits/exceptions |

MockMvc verifies security boundaries before business workflows:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class RedemptionSecurityTest {
    @Autowired MockMvc mvc;

    private static final String URL =
        "/v1/campaigns/41ea9158-1338-4868-ac5d-ac04b2c6c7c0/redemptions";

    @Test
    void noTokenIsRejected() throws Exception {
        mvc.perform(post(URL)
                .header("Idempotency-Key", "operation-001")
                .contentType("application/json")
                .content("{\"offerCode\":\"WELCOME-17\"}"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void tokenWithoutScopeIsRejected() throws Exception {
        mvc.perform(post(URL)
                .with(jwt().authorities(
                        new SimpleGrantedAuthority("SCOPE_catalog:read")))
                .header("Idempotency-Key", "operation-002")
                .contentType("application/json")
                .content("{\"offerCode\":\"WELCOME-17\"}"))
            .andExpect(status().isForbidden());
    }
}
~~~

Snippet requires JUnit/Spring imports and **spring-security-test**. **`jwt()` only mocks principals** and does not test signatures/audience; add JWKS integration tests. Test Redis atomicity/TTL and DB races with **barriers + a real database**.

## 10. Operations, Privacy, and Incident Response

Measure **allowed/throttled/challenged/replayed/committed**, p95, errors, quotas, cost, and queues; label by route template/policy version, never raw JWTs/PII.

Version and canary threshold changes; track **false positives**, owners, retention, and appeals. Alert on spikes in 429/503, Redis failures, or negative inventory; on invariant violations, halt writes and reconcile ledgers.

## 11. Exercise: Protecting a Voucher Claim Campaign

A campaign has **100 vouchers**; each eligible customer may claim at most one voucher, and each user is capped at **6 attempts per minute**. The API runs four replicas with Redis, PostgreSQL, and a mobile client that retries automatically after timeouts. Some customers share corporate IPs, and partners run legitimate batch jobs.

Design: **(1)** limits by user/campaign/beneficiary and auxiliary IP signals; **(2)** 429 + Retry-After and 409 responses when already claimed; **(3)** transactional SQL preventing duplicate claims or negative voucher counts; **(4)** idempotency keys when responses are lost; **(5)** at least six tests including a two-request race, Redis outage, tenant isolation, and false positives; **(6)** a fair step-up/manual review path.

**Hint:** Redis tracks request cadence, while PostgreSQL is the source of truth for budgets and unique beneficiaries. Do not block an entire office just for sharing an IP; use verified actors and per-benefit quotas. Replays with the same key only read back results without decrementing again. On Redis outages, fail safe for new claims without accusing users of "fraud" during infrastructure failures.

## 12. Checklist and References

- [ ] Threat model covers **benefits, states, and costs**, not just RPS.
- [ ] JWT/session/tenant/owner are verified; prevent BOLA and client-chosen keys.
- [ ] Rate limits, quotas, concurrency, risk policy, and DB invariants each own clear responsibilities.
- [ ] Counters/quotas update atomically; transactions and unique constraints stop races.
- [ ] Idempotency solves retries, not anti-abuse; POST timeouts do not imply failure.
- [ ] 429/Retry-After, 409, 401/403/404, 503, and Problem Details are used semantically.
- [ ] Challenges/step-up preserve accessibility; false positives and appeals are tracked.
- [ ] Integration tests cover gateway, Redis, DB, multi-replica, and fault injection.

References: **OWASP API Security Top 10 (API4/Unrestricted Resource Consumption, API6/Unrestricted Access to Sensitive Business Flows)**, https://owasp.org/API-Security/editions/2023/en/0x11-t10/; **OWASP Automated Threats to Web Applications**, https://owasp.org/www-project-automated-threats-to-web-applications/; **RFC 9110 HTTP Semantics**, https://www.rfc-editor.org/rfc/rfc9110.html; **RFC 9457 Problem Details**, https://www.rfc-editor.org/rfc/rfc9457.html; **Spring Security**, https://docs.spring.io/spring-security/reference/; **Redis scripting**, https://redis.io/docs/latest/develop/programmability/eval-intro/.

**Conclusion:** Defending against automated abuse means **protecting business journeys and entitlements** in depth: accurately identifying actors, capping costs, applying risk-based verification, storing state atomically, resisting replays, and monitoring false positives. **No single CAPTCHA, JWT, WAF, or rate limiter replaces data invariants and per-operation authorization.**
