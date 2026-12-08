# Progressive friction

## 1. What is progressive friction?

**Progressive friction** is the practice of gradually increasing obstacles on an operation as evidence of risk or potential damage increases. Obstacles can include throttling, waiting periods, human verification, re-authentication, approval requirements, or holding a request for review.

The goal is to make abusive behavior difficult to scale while keeping normal flows convenient enough for legitimate users. An account using a feature with valid formatting, authenticated sessions, and successful API calls can still cause harm if it repeatedly reserves inventory, probes promo codes, or files refund requests.

In the **Abuse Controls** chapter of the business logic protection module, progressive friction sits between detecting abuse signals and permitting an action to execute. This mechanism must combine with business rules, state machines, object-level authorization, transactions, and idempotency.

After this lesson, you should be able to:

- Identify which operations need increased controls and which losses must be prevented.
- Design control tiers with clear escalation, de-escalation, and expiration conditions.
- Bind verification results to the exact user, object, and operation content.
- Preserve business invariants during retries, concurrent requests, or auxiliary service failures.
- Evaluate both abuse-reduction effectiveness and the cost imposed on legitimate users.

## 2. Start from business harm

An API can be completely valid in HTTP structure yet still allow exploitation of business processes. OWASP API6:2023 describes risks when sensitive business flows are overused, such as bulk purchasing, inventory hoarding, or exploiting referral programs. Therefore, identify the flow and its impact before choosing technical measures. [OWASP API6:2023 — Unrestricted Access to Sensitive Business Flows](https://api-security.owasp.org/editions/2023/en/0xa6-unrestricted-access-to-sensitive-business-flows/).

The following scenarios are design examples for this lesson:

| Business flow | Harmful behavior | Friction that can apply | Rules that must always hold |
| --- | --- | --- | --- |
| Apply promo code | Automated probing of many codes across carts | Throttling, human verification, temporary pause on code attempts | Campaign conditions met; budget and redemption counts never exceeded |
| Reserve inventory | Repeatedly creating then abandoning holds | Cap on active holds, queuing, wait times | Never oversell capacity; holds must expire |
| Refunds | Splitting into many small requests to evade thresholds | Re-authentication, hold for review, periodic aggregate controls | Total refunds never exceed refundable amount; no self-approval if prohibited |
| Change payout destination | Compromised account alters payout target | Re-authenticate with enrolled factor, confirm change details | Only authorized subject can change; every change is audited |
| Approve requests | Requester attempts to self-approve | Require proper approver, route to manual handling | Separation between requester and approver per policy |

Not every row needs a CAPTCHA. If the risk is a logged-in user changing a payout account, the core issue is authentication assurance and transaction confirmation. If the risk is automated bulk inventory holding, resource and operation limits are needed in addition to user verification.

### 2.1. Distinguish mandatory conditions from adaptive controls

**Mandatory conditions** determine whether an action is valid:

- The caller has authorization on the exact order being operated on.
- Prices and amounts are computed from trusted server data.
- The state transition lies within the allowed state machine.
- The approver satisfies role and separation-of-duties requirements.
- Quantity, budget, balance, and uniqueness constraints remain satisfied.

**Adaptive controls** determine how much extra proof is required or how much execution capability is constrained in a specific case.

A user passing a CAPTCHA still lacks permission to modify someone else's order. Successful re-authentication still does not allow refunding more than was paid. A requester entering a valid OTP still does not become an independent approver.

Execution eligibility can be expressed as:

~~~text
permitted to execute =
    authenticated as required
    AND authorized on the object
    AND business state and data are valid
    AND mandatory quota remains
    AND satisfies current adaptive controls
~~~

Reducing friction may only relax additional requirements that policy permits relaxing; mandatory conditions are still checked.

## 3. Designing a control ladder

An illustrative five-tier ladder:

| Tier | Typical situation | Handling |
| --- | --- | --- |
| L0 — Normal | Behavior within expected usage patterns | Proceed after baseline checks |
| L1 — Throttled | Rising frequency or signs of probing | Slow down, limit bursts, set retry time |
| L2 — Additional verification | Notable evidence of automation | Require appropriate challenge; keep rate limits active |
| L3 — Identity or intent assurance | Sensitive operation or signs of account takeover | Re-authenticate, confirm details; require authorized human if business rules mandate |
| L4 — Pause or hold for review | High-risk evidence or large potential loss | Block execution for a defined duration or create a review case |

This is a mental model, not a checklist that must be walked sequentially. A request to change a payout destination may require L3 on the very first attempt. A request clearly violating authorization must be rejected immediately without giving the caller a chance to clear lower tiers.

Measures are also not fully interchangeable:

- Strong authentication proves confidence in who controls the account, yet that account can still automatically abuse promotions.
- CAPTCHA provides one kind of interaction evidence, yet does not prove order ownership.
- Manual review may suit high-value refunds, yet easily overloads if every request is pushed into a queue.
- Waiting periods slow down one scope, yet can be distributed across many accounts if aggregate controls are missing.

OWASP views CAPTCHA as a supplemental defense layer since it can be solved automatically or via human farms. Adaptive authentication guidance also uses context to decide verification levels rather than treating IPs or device fingerprints as credentials. [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html).

## 4. Choosing properly scoped risk signals

Do not begin with "how many times has this IP called?". Begin with "which business action is being used and who or which resource bears the impact?".

### 4.1. Signal categories

| Category | Examples | Pitfalls to avoid |
| --- | --- | --- |
| Velocity | Distinct codes tried; holds created per window | Counting every retry as a new business transaction |
| Outcome pattern | Failure ratio, rapid code switching, many steps ending in identical failures | Equating usability errors with malicious behavior |
| Account context | New device paired with sensitive change; unusual multiple sessions | Assuming aged accounts are always safe |
| Resource relationship | Multiple accounts holding one item group or targeting one object | Letting a stranger send fake requests to lock out the legitimate owner |
| Impact level | Transaction value, held resource count, periodic total refunds | Inspecting only small individual requests while ignoring cumulative totals |
| Infrastructure | Network characteristics, device data trustworthiness, verified proxies | Treating shared networks, VPNs, or assistive tools as conclusive proof |

Signals have varying trustworthiness. A browser-sent `riskScore` field is not a trustworthy risk score. An IP from `X-Forwarded-For` is meaningful only after validating the trusted proxy chain. Unprotected device cookies can be regenerated arbitrarily.

Missing data also needs explicit semantics: "unknown" does not mean "safe", nor does it automatically mean "fraud".

### 4.2. Combining multiple control keys

For applying promo codes, it may be necessary to combine simultaneously:

~~~text
tenant + account + action
tenant + account + campaign
tenant + cart + action
tenant + campaign + aggregate-impact
network-signal + action
~~~

Account-scoped keys reduce the effectiveness of IP rotation. Campaign-scoped keys reveal total damage. Cart-scoped keys detect rotating accounts to act on the same object. Network signals add context when no trusted account exists yet.

A campaign-wide limit must not become a switch locking out all customers just because one source sends many requests. Distinguish aggregate alert signals from conditions that block a single subject, using narrow-scope limits and shared capacity protection.

### 4.3. Scores as a decision tool

Illustrative example, not default deployment thresholds:

| Signal | Capped score addition |
| --- | ---: |
| Code-attempt rate exceeds cohort baseline | +20 |
| Trying many distinct codes with high failure ratio | +25 |
| Multiple meaningfully linked accounts targeting one campaign | +25 |
| New context combined with high-impact action | +15 |
| Continuing requests during an active cooldown | +15 |

In this example, each signal group contributes only within a set cap; the total is clamped between 0 and 100. Never add uncapped points per request and accidentally create an endlessly growing ban.

A possible mapping:

~~~text
0–19:   normal processing
20–39:  throttle
40–59:  throttle + challenge if automation is suspected
60–79:  step-up identity/intent assurance per operation type
80–100: temporary hold or temporary rejection per policy
~~~

A score of 70 is not inherently a 70% probability of fraud. Without calibration against proper data, it is merely a priority ordering produced by a model or rule set.

Thresholds must be evaluated per business flow, customer cohort, and loss profile. Actions mandating re-authentication still require re-authentication when the score is 0.

## 5. Escalate quickly, de-escalate conditionally

If every request independently picks a control level, users can bounce back and forth between "allowed" and "must verify". Policies should have clear states and transition rules.

~~~mermaid
stateDiagram-v2
    [*] --> Normal
    Normal --> Throttled: Frequency or risk rises
    Throttled --> Challenged: Signs of automation
    Challenged --> Restricted: Repeated failures or high impact
    Normal --> Restricted: Severe evidence
    Challenged --> Throttled: Valid proof, limit still retained
    Restricted --> Throttled: Duration expired and re-evaluated
    Throttled --> Normal: Clean window and risk drops
~~~

This is an abuse-control state, separate from business states such as `DRAFT`, `APPROVED`, `PAID`, or `REFUNDED`. Exiting a restricted state does not automatically move a business request to approved.

### 5.1. Hysteresis and signal decay

**Hysteresis** uses different entry and exit conditions to prevent oscillation. For example, enter challenge mode at score 40, but return to normal only after staying below 25 over a stable window. This is specifically an example of step-down behavior, not a replacement for mandatory per-operation checks.

Short-term signals can decay over time; confirmed violation evidence may require different handling durations. Specify clearly:

- Which signals expire after which window.
- Which requirements a single successful verification clears.
- When retries become allowed.
- Who has authority to lift restrictions manually and in what scope.

Logging out, clearing cookies, or generating a new idempotency key must not wipe account-level history. Conversely, users need a viable recovery path when their network changes or a false assessment occurs.

### 5.2. Bounded backoff

An illustrative formula:

~~~text
delay(n) = min(cap, base × 2^min(n, exponentLimit)) + boundedJitter
~~~

Here, `n` is the number of qualifying violation events in the active window, not client UI auto-retries after network loss. Cap the exponent to prevent overflow and cap total wait duration.

The `nextAllowedAt` timestamp must be enforced by the server. Countdown timers and disabled buttons in the browser are solely for presentation.

Do not call `Thread.sleep` per request to hold connections open. Reject early with a retry timestamp, or use bounded queues with expiration and condition re-checks at execution time.

## 6. End-to-end scenario: applying a promo code

Suppose a store supports applying promo codes to carts. Business rules include:

1. Caller must be authorized to edit the cart.
2. Cart is still in an editable state.
3. Prices, promotion eligibility, and discounts are computed server-side.
4. An account may redeem benefits only up to the campaign's allowed count.
5. Campaign budget cannot be overspent due to concurrent requests.
6. Retrying the same command does not create additional benefits.

An abuser may probe many codes, rotate IPs, spin up sessions, or send concurrently. Progressive friction raises the cost of probing and detects behavioral patterns; transactions and data constraints still remain responsible for protecting the budget.

A sensible progression:

- Account tries a first code at normal pace: processed after baseline checks.
- Multiple distinct codes fail in a short window: throttle and record retry timestamp.
- Evidence of automation appears: require verification for that exact attempt.
- User completes verification: re-evaluated; rate and campaign limits still apply.
- Abuse continues or a linked account cluster appears: restrict in appropriate scope or hold for review.
- Unauthorized request or locked cart: reject per business rules, even if verified.

Do not grant unlimited subsequent attempts after each passed CAPTCHA. If one solve unlocks endless attempts, the verification cost gets amortized across an entire code-guessing run.

## 7. Place the enforcement point at the server

~~~mermaid
flowchart TD
    A[Web, mobile, or API request] --> B[Coarse traffic controls]
    B --> C[Authentication, schema, and authorization checks]
    C --> D[Identify business command and object]
    D --> E[Evaluate risk and policy]
    E --> F{Eligible to proceed?}
    F -->|Not yet| G[Return challenge, wait time, or hold status]
    F -->|Yes| H[Execution transaction]
    H --> I[Re-check state, quotas, grants, and idempotency]
    I --> J[Write changes, outcome, and outbox if needed]
~~~

Gateways fit coarse rate limiting and rough signals. Business services know which cart an account owns, which campaign is affected, and whether money is allowed to change. Therefore, you cannot simply put a CAPTCHA on a UI page and consider the business logic protected.

Cover every path with the same impact: website, mobile app, legacy API versions, bulk endpoints, background jobs, and operational tools. Machine accounts need appropriate mechanisms like workload identities, scopes, and explicitly granted quotas; never skip controls simply because they cannot render a CAPTCHA.

Preliminary checks enable early rejection. Mutable conditions, such as cart state or budget, must be re-checked at the write point with appropriate isolation, locking, or conditional updates.

## 8. Challenges must bind to the exact operation

A client-sent `captchaPassed=true` attribute is insufficient proof. The server must verify the result with a trusted verifier, check scope, and manage the lifecycle of the post-verification grant.

### 8.1. Challenge and grant model

- **Challenge** is the requirement to complete a verification step.
- **Grant** is server-side proof allowing one continuation within a defined scope after the challenge passes verification.

A grant for applying a promo code might bind to:

~~~json
{
  "grantId": "opaque-random-id",
  "tenantId": "shop-a",
  "subjectId": "account-42",
  "sessionBinding": "server-session-reference",
  "operation": "APPLY_COUPON",
  "resourceId": "cart-815",
  "commandId": "server-command-id",
  "requestDigest": "digest-of-canonical-command",
  "resourceVersion": 12,
  "challengeType": "HUMAN_CHECK",
  "policyVersion": "coupon-abuse-v3",
  "expiresAt": "2026-11-22T10:05:00Z",
  "maxUses": 1
}
~~~

This is illustrative server-side data. The API may return only an opaque reference rather than exposing the full structure. Expiration and identifiers in the example are not default configurations.

`requestDigest` should be computed from a canonical form of meaningful fields: action type, cart, promo code, relevant data versions. The server creates or recomputes this itself and never trusts a client-declared digest. Digests bind content; the digest itself is not an authentication secret.

If the client swaps the code, changes the cart, or alters meaningful content after verification, the old grant is no longer valid for the new command. If pricing or cart version changed, re-evaluate and potentially require new confirmation.

OWASP recommends enforcing transaction verification server-side, protecting transaction data from tampering, controlling step order, and time-bounding proof usage. For single-use proofs, consumed state must also be checked and updated atomically to prevent replay. [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

### 8.2. Passing verification does not clear all risk

A solved CAPTCHA grant only satisfies the requirement for that challenge. It does not replace a re-authentication grant, elevate permissions, or reset the entire risk score to 0.

If policy requires re-authentication, the server must check freshness, method, and binding to the session or operation. For transaction confirmation, users need to see the critical details they are approving. An earlier successful login does not implicitly prove intent for every subsequent transaction.

Immediately prior to execution, verify the grant still matches the current request. When policies change, define rules accepting or invalidating old versions; never silently accept a weaker grant than the new policy requires.

### 8.3. Preventing replay across instances

If a grant is single-use, two instances must both observe the consumed state. A `read unused → execute → mark used` pattern without concurrency protection has a race condition.

An illustrative conditional update:

~~~sql
UPDATE challenge_grant
SET used_by_command_id = :command_id,
    used_at = :server_now
WHERE grant_id = :grant_id
  AND tenant_id = :tenant_id
  AND subject_id = :subject_id
  AND command_id = :command_id
  AND request_digest = :request_digest
  AND expires_at > :server_now
  AND used_by_command_id IS NULL;
~~~

The server requires exactly one row updated. This is only the grant-consumption step; session, object, version, and policy constraints must still be verified per the design.

If the grant and business data share a database, grant consumption can occur in the same transaction as the business mutation. On rollback, both roll back together. If using separate stores, an atomic update in the grant store does not create a cross-system transaction; a properly designed reservation, command state, and recovery model is required.

## 9. Coordinating with idempotency and transactions

Progressive friction handles control level; idempotency handles retry semantics; transactions and data constraints protect consistency. All three must coordinate.

### 9.1. Separate request budgets from business benefits

**Request budget** limits consumption of CPU, connections, verifiers, and service capacity. Every request, including retries, can remain subject to coarse limits at this layer.

**Business budget** tracks meaningful attempts, new commands, redemptions, or monetary value used. A properly recognized retry does not create additional benefits or repeat business impact.

Examples:

| Case | Interpretation |
| --- | --- |
| Same key, same payload, command succeeded | Return stored result after checking read authorization; do not deduct campaign budget again |
| Same key, different payload | Conflict; do not treat as a valid new command |
| Same key, command in progress | Return in-progress status or handle conflict per published protocol |
| New key, same intent to claim already-used benefit | Still constrained by invariants and uniqueness in data |
| Generating endless new keys | Does not erase history on the account, cart, or campaign |

Idempotency keys must be scoped to tenant, subject, and action. Result retention must fit retry windows and business deduplication mechanisms. Never treat client-chosen keys as an anti-abuse quota.

### 9.2. Command processing order

An illustrative flow:

~~~text
1. Authenticate and derive tenant from trusted context.
2. Check cart authorization; normalize command and compute digest.
3. Look up or claim command processing under idempotency key.
4. If a final result with matching digest already exists:
   check authorization to view result and return stored result.
5. If not yet completed:
   evaluate risk, quotas, and required proofs.
6. If challenge required:
   save/continue WAITING_FOR_VERIFICATION state without creating benefit.
7. Once proof is present, begin a short transaction:
   - lock/check command and objects in consistent order;
   - if command already completed, return stored result;
   - re-check authorization, state, version, and promo eligibility;
   - verify policy/proof remains valid;
   - update budget and benefit via concurrency-safe operations;
   - consume properly scoped grant;
   - store final result and outbox event if needed.
8. Commit and return result.
~~~

Do not hold database transactions open while waiting for a user to solve a challenge or making network calls to providers. External proof checks should yield a suitably scoped and time-bound internal result; the transaction checks that internal result before writing.

A "verification required" outcome is an intermediate command state, not a final success that blocks the same key from continuing. Clearly distinguish `WAITING_FOR_VERIFICATION`, `PROCESSING`, `SUCCEEDED`, and other terminal states.

If commit succeeded yet the response was lost, retries must retrieve the old outcome. Do not require the grant to still be unused or unexpired just to return an already-completed result, since that retry executes no new transaction. Nevertheless, the caller must still be authorized to access the result.

### 9.3. Constraints that must stand independently

For example, a campaign allowing one redemption per account may require a unique constraint on `tenant + campaign + account`, depending on the benefit model. Budgets need conditional updates or appropriate locking.

With two concurrent requests, both passing a challenge must still be unable to spend budget sufficient for only one. If sending events externally post-commit, outboxes and consumer deduplication prevent retries from creating extra impact.

## 10. Policy example in Java

The following example expresses only policy decisions. It does not implement quota stores, CAPTCHA verification, transactions, or full state machines. Signals in `Context` must be loaded and verified server-side, never bound directly from client JSON.

~~~java
import java.util.EnumSet;
import java.util.Set;

enum Control {
    THROTTLE,
    HUMAN_CHECK,
    STEP_UP,
    HOLD,
    DENY
}

record Context(
        int riskScore,
        boolean hardViolation,
        boolean automationSuspected,
        boolean stepUpRequiredByOperation,
        boolean humanProofValidForCommand,
        boolean freshAuthValidForCommand) {
}

record Decision(Set<Control> controls) {
    Decision {
        controls = Set.copyOf(controls);
    }
}

final class FrictionPolicy {
    Decision decide(Context context) {
        if (context.riskScore() < 0 || context.riskScore() > 100) {
            throw new IllegalArgumentException("Invalid risk score");
        }

        if (context.hardViolation()) {
            return new Decision(Set.of(Control.DENY));
        }

        if (context.riskScore() >= 80) {
            return new Decision(Set.of(Control.HOLD));
        }

        EnumSet<Control> controls = EnumSet.noneOf(Control.class);

        if (context.riskScore() >= 20) {
            controls.add(Control.THROTTLE);
        }

        if (context.riskScore() >= 40
                && context.automationSuspected()
                && !context.humanProofValidForCommand()) {
            controls.add(Control.HUMAN_CHECK);
        }

        boolean needsStepUp = context.stepUpRequiredByOperation()
                || context.riskScore() >= 60;

        if (needsStepUp && !context.freshAuthValidForCommand()) {
            controls.add(Control.STEP_UP);
        }

        return new Decision(controls);
    }
}
~~~

Points to read accurately:

- `DENY` indicates a detected mandatory violation; completing a challenge cannot fix that violation.
- `HOLD` halts execution until the corresponding resolution workflow completes, rather than just showing a warning.
- `THROTTLE` instructs the enforcement layer to check and update quotas; the enum itself does not slow requests.
- Once valid human-verification proof exists, only the `HUMAN_CHECK` requirement is cleared; rate limits remain.
- When an operation mandates re-authentication, a low risk score does not clear that requirement.
- An empty control set means no extra friction from this example policy; all baseline checks still run.

In a real system, add expiration conditions, existing restriction states, hysteresis, policy versioning, accepted proof types, and missing-signal handling. Never return an empty control set merely because the risk engine threw an exception.

## 11. Response protocols and user experience

Clients need to know whether to wait, verify, or track processing status. Clients do not need to know internal weights or detection rules.

Example response when throttled:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Cache-Control: no-store
Content-Type: application/json

{
  "code": "RETRY_LATER",
  "message": "You are performing this action too quickly. Please try again later.",
  "retryAfterSeconds": 30,
  "correlationId": "req-example"
}
~~~

The server still enforces when retries are allowed. Clients should avoid bursting right when the timer ends; retries can be jittered within allowed bounds.

For verification requests, return a business code such as `VERIFICATION_REQUIRED`, a challenge reference, and allowed methods. HTTP status choices must stay consistent with the system's API contract and authentication semantics; do not default every challenge to `429`.

If a request is queued, the response needs an identifier and a status-tracking path per the API contract. Users must understand the action is not yet complete, especially when money or reservations are involved.

Good messages should:

- Clearly state the next step and when retries are allowed.
- Preserve user-entered data appropriately so users do not recreate entire commands.
- Offer alternative verification methods meeting the same assurance goal.
- Support keyboards, screen readers, and unstable network conditions.
- Never reveal account existence, internal scores, or exact triggered signals.

Avoid telling users "your device is in a fraud group" based on an uncertain signal. For flows prone to account enumeration, examine status codes, bodies, and timing differences alike.

OWASP notes that account lockout mechanisms can be abused to deny service to others; authentication notices should also avoid differences that disclose account status. [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html).

## 12. When dependencies fail

Risk engines, counter stores, challenge services, and review systems can all become slow or unreachable. Degradation policies must be defined upfront by action impact.

| Failed dependency | Potentially appropriate handling |
| --- | --- |
| Risk engine temporarily unresponsive | Use a bounded local rule set for low-impact flows; hold or temporarily reject sensitive flows |
| Distributed quota store fails | Apply controlled temporary local limits; never claim cluster-wide caps still hold |
| Challenge provider fails | Switch to an authorized method with equivalent assurance; or ask to retry |
| Review system overloaded | Throttle intake, expire cases, and return clear statuses |
| Idempotency store cannot guarantee reads/writes | Do not perform further duplication-risky effects without an equally safe mechanism |

"Fail open to avoid bothering users" can open the exact bypass an attacker seeks. Conversely, blocking everything because an auxiliary dependency failed can degrade availability unnecessarily.

Explicitly specify which actions continue, temporary limits, duration, owner, and what signal ends degraded mode. Mandatory authorization and business-validity rules must still hold.

Do not let expensive requests hit challenge providers without limits. Apply quotas to issuing challenges, sending OTPs, verifying proofs, polling, and creating review cases to avoid turning the defense itself into a cost-drain vector.

## 13. Implementations easily bypassed

### 13.1. Blocking only in the UI

**Wrong:** After several attempts, the website shows a CAPTCHA, but the promo API still accepts requests directly.

**Fix:** The server evaluates policy and verifies proof prior to business impact; all channels go through the same enforcement point.

### 13.2. Treating verification as a session-wide pass

**Wrong:** After one passed CAPTCHA, set a "trusted" flag for all actions for hours.

**Fix:** Limit scope, expiration, and use count of proofs. Relax only the requirement that proof satisfies.

### 13.3. Relying solely on IP

**Wrong:** Changing IPs regains all attempts; multiple users on one network get locked together.

**Fix:** Combine subject, action, object, impact level, and network signals. Evaluate shared networks separately.

### 13.4. Unbounded penalty escalation

**Wrong:** Each request extends the lockout further, including requests sent by others targeting a victim's account.

**Fix:** Bound duration, counted event sources, restricted scope, and recovery paths; avoid letting unauthenticated callers extend someone else's lock.

### 13.5. Allowing downgrade to weaker methods

**Wrong:** Client sends `verificationMethod=none` or uses a legacy endpoint to skip re-authentication.

**Fix:** Server determines minimum method, verifies exact proof type, and manages exceptions with scope, expiration, issuer, and audit.

### 13.6. Using friction to patch missing invariants

**Wrong:** Assuming a user who solved a CAPTCHA no longer needs a one-redemption-per-account constraint.

**Fix:** Enforce invariants in data and transactions. Friction reduces scalable exploitation; invariants protect correctness of every transaction and related aggregates.

## 14. Observing effectiveness and side effects

The number of challenges shown does not prove the system is safer. Measure both business losses and user impact.

| Metric | Question answered |
| --- | --- |
| Share of actions at each control tier | Are too many users being pushed into harder flows? |
| Challenge completion and subsequent business completion rates | Can users get past the challenge and actually finish their task? |
| Abandonment rate after friction increases | Where is the user-experience cost concentrated? |
| Promo value, held inventory, or confirmed abused funds | Is actual harm decreasing? |
| p95/p99 latency of control decisions | Is the protection layer slowing flows excessively? |
| Appeals, unlocks, and review outcomes | Are there signs of misjudgment for specific user cohorts? |
| OTP, challenge, and manual-queue costs | Are defense costs being abused or exceeding operational capacity? |
| Grant reuse attempts and idempotency conflicts | Are there replays, integration bugs, or non-compliant retries? |

Challenge failure rate does not automatically equal attacker rate. Real users fail due to accessibility barriers, provider errors, or weak networks. Similarly, a passed challenge does not prove the subsequent transaction is non-fraudulent.

Decision logs should include correlation ID, tenant, appropriate internal identifiers, action, object, control tier, reason code, policy version, and timestamp. Never log OTPs, grant tokens, session secrets, or unnecessary personal data. Device features and behavioral-linking data must be restricted by purpose, retention, and access rights.

When comparing before and after changes, account for promotional seasons, traffic volume, user mix, and adversary adaptation. Improvement in a single chart is not enough to establish causality.

## 15. Abuse scenario test matrix

The following scenarios are for designing tests in authorized, impact-controlled environments. Focus on business outcomes, not solely HTTP statuses.

| Scenario | Outcome to guarantee |
| --- | --- |
| Normal low-impact usage | No unwarranted friction applied; baseline checks still run |
| Requests exactly at and around thresholds | Escalation/de-escalation matches definition with no off-by-one boundary error |
| Direct API call bypassing UI steps | Cannot bypass server verification requirements |
| Using another account's or tenant's grant | Rejected; object remains unchanged |
| Solve challenge for cart A then apply to cart B | Wrong scope rejected |
| Keep grant but swap code or cart version | Re-evaluated; old proof not accepted for new content |
| Expired grant or wrong verification type | Cannot be used to execute a new command |
| Two concurrent requests using the same grant | Only one new execution consumes the grant; true retries get matching outcome |
| Two concurrent commands competing for last budget | Never overspends budget even if both hold valid proofs |
| Response lost after commit, retry with same key | Returns old outcome; creates no extra benefit |
| Same key with different payload | Conflict rejected; accepted command semantics unaltered |
| Create new key, clear cookies, or rotate IP | Does not erase account-level restrictions or business invariants |
| Multiple real users behind shared NAT | No mass lockout solely due to shared IP |
| Third party sends requests targeting a victim's account | Protection cannot easily become a victim-lockout tool |
| User requiring assistive tech completes verification | Viable path exists without arbitrarily lowering assurance requirements |
| Counter store or challenge provider fails | Degradation obeys policy; mandatory checks never skipped |
| Mobile, legacy API, or batch endpoints creating same impact | Equivalent control objectives preserved |
| Restriction timer expires | Re-evaluates conditions properly; expiry does not strip all protection |
| Verification passes but action lacks authorization | Still rejected; no data leak or state mutation |
| Manual approval granted yet data changed | Re-checks approval scope and data before execution |

For concurrency tests, synchronize start times and assert final persisted state: redemption counts, budgets, grant state, and command records. Two seemingly reasonable HTTP responses can still hide an extra write.

For timeout and signal-decay tests, use a controllable clock in the test environment instead of waiting in real wall-clock time. Real tokens need not be recorded in test reports to prove outcomes.

## 16. Step-by-step rollout

An applicable rollout sequence:

1. **Pick one flow and define the harm.** E.g., reduce code-guessing attempts and mispaid benefits while preserving checkout completion.
2. **Verify invariants are enforced.** Friction cannot compensate for missing authorization, missing uniqueness constraints, or unsafe budget updates.
3. **Record intended decisions in observation mode.** Do not block yet, while still controlling collection and evaluation costs.
4. **Evaluate labeled samples and operational feedback.** Inspect vulnerable cohorts like new users, shared networks, or accessibility users.
5. **Enable in narrow scope.** Monitor both loss metrics and business completion rates; define rollout stop conditions.
6. **Expand, calibrate, and version.** Every change has history, an owner, and a rollback path.
7. **Rehearse dependency failures and support paths.** Ensure operations can resolve mistakes without creating authorization-bypass backdoors.

Observation mode does not stop attacks and does not prove a threshold is safe. Rolling back to a prior policy must also never disable authorization, state machines, or mandatory invariants.

## 17. Applied exercise

Design progressive friction for a reservation feature on a service with finite capacity.

Input requirements:

- Each account may hold at most a policy-defined number of active reservations.
- Reservations expire automatically if unconfirmed.
- The system serves both shared-network users and authorized partner integrations.
- Confirmation operations may be retried after connection loss.
- Multiple requests may compete for the same slot.

Describe:

1. Which invariants must be protected via data and transactions.
2. Signals distinguishing fast legitimate usage from bulk hoarding.
3. Control tiers, escalation/de-escalation rules, and expirations.
4. Grant scope if step-up verification is needed.
5. How retries, single-use grants, and two concurrent requests are handled.
6. Behavior when the quota store fails.
7. Metrics showing reduced loss without excluding too many legitimate users.

A satisfactory design must pinpoint the exact server decision point and data constraint preventing over-capacity holds. Simply adding a CAPTCHA or disabling the confirm button does not solve the problem.
