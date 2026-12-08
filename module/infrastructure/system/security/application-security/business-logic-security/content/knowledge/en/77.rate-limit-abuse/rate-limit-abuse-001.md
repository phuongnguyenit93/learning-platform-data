# Credential testing velocity: controlling the speed of credential verification attempts

## 1. Objective and place in business logic security

**Credential testing velocity** is the rate and cadence at which a system is requested to verify credentials over a period of time, evaluated across dimensions such as source, target account, organization, and authentication flow.

Credentials may include passwords, OTP codes, recovery codes, or other authentication factors. Each type requires its own policy; they should not all be lumped into a single failure counter.

In the **Rate Limit Abuse** chapter, this topic answers the question: how do we restrict the use of legitimate authentication flows to test credentials at scale, while still serving legitimate users and protecting system resources?

The business risk does not stop at repeated failed logins. If an account is compromised, the abuser can change payout destinations, modify prices within improperly granted permissions, submit refund requests, or perform approvals against the account owner's wishes.

Rate limiting reduces testing opportunities and processing costs. It does not replace:

- Authorization checks on individual business objects.
- State machines for login, MFA, and approval steps.
- Transactions protecting balances and monetary limits.
- Idempotency for operations with business side effects.
- Step-up authentication when sensitive operations require a higher level of assurance.

After this lesson, you will be able to define the right counting unit, design multi-dimensional rate-limit keys, place controls before resource-intensive credential verification steps, and test abuse resistance in distributed systems.

The numbers in this lesson are for illustration only, not recommended thresholds for immediate use in production systems.

## 2. Behavior patterns to distinguish

| Behavior | Overview | Signals to observe |
|---|---|---|
| Guessing a single account's credentials | Many verification attempts targeting the same entity | Attempt velocity per account, number of distinct sources |
| Password spraying | A small set of guessable values tested across many accounts | Number of distinct targets from one source or source group |
| Credential stuffing | Replaying identifier-and-credential pairs obtained elsewhere | Many targets, many sources, a fraction of successful logins |
| Guessing OTP or recovery codes | Abusing a post-password or password-alternative verification step | Number of checks per challenge, account, and flow |
| Buggy client or user who forgot password | Unintentional retries or mistyped entries | Retry pattern, device history, legitimate completion rate |

A single IP address with many login errors is not sufficient proof of an attack. Many people may share a corporate network, dormitory, or mobile carrier network.

Conversely, a low request volume per IP does not prove safety either. The same account may be targeted from many sources.

A successful login does not automatically end suspicion either: it may be the result of prior credential testing.

## 3. Counting the right things to protect

### 3.1. A request is not the same as a credential check

Consider a flow:

```text
HTTP request
  -> input format and size validation
  -> pre-authentication rate control
  -> policy-compliant identity lookup
  -> account- or challenge-level control
  -> credential verification
  -> next authentication step check
  -> session issuance once all conditions are met
```

One request may be blocked before password verification. Another request may pass password verification without completing MFA.

These metrics must be separated:

| Metric | Definition |
|---|---|
| `auth_requests_received` | Requests entering the authentication flow, including those rejected early |
| `admission_denied` | Requests not allowed to proceed due to quota or admission conditions |
| `credential_checks_started` | Number of times verification of a credential type actually starts |
| `credential_checks_invalid` | Verification result confirming the credential is invalid |
| `credential_checks_valid` | The credential for the current step is valid |
| `credential_checks_error` | Technical error, timeout, or dependency failure; credential status undetermined |
| `authentication_completed` | The entire authentication flow has completed and meets conditions to issue a session |

Do not classify a timeout as "wrong password." Nor classify "correct password" as "logged in" if MFA is still incomplete.

### 3.2. Velocity formula

Given an observation key `k`, window length `W`, and point in time `t`:

```text
C(k, W, t)
  = number of credential checks started associated with k
    with timestamps in (t - W, t]

velocity(k, W, t) = C(k, W, t) / W
```

The unit of velocity must be explicit, for example checks per minute.

Additional useful features typically include:

```text
source_fan_out
  = number of distinct target identifiers tested by one source within the window

target_fan_in
  = number of distinct sources testing the same target account within the window

invalid_ratio
  = number of invalid credential results
    / number of results determined as valid or invalid
```

The denominator of `invalid_ratio` excludes technical errors and pending results. If there are not enough results yet, do not compute the ratio or mark it as low confidence.

A source with 2/2 failures is not necessarily more suspicious than a source with 400/500 failures. Therefore, ratios must be accompanied by sample volume and impact level.

### 3.3. Quota counters do not necessarily equal verifier counters

Quota is consumed before verification to protect resources. A request that consumed quota on the source dimension but was then blocked on the account dimension may never have invoked the verifier.

Therefore:

- Quota counters reflect admission budget consumed.
- Verifier telemetry reflects checks actually started.
- Outcome counters reflect completed checks.

Do not reconcile the three numbers as if they must always be equal at every instant. They can also diverge temporarily due to event latency or in-flight requests.

## 4. Invariants of the authentication flow

Before choosing a rate-limiting algorithm, lock down the rules that must never be violated:

1. Issue a session only after all mandatory authentication steps complete.
2. Never perform a credential check if a mandatory admission gate has not allowed it.
3. A challenge's outcome must be bound to the exact flow, subject, and expiration.
4. Expired, canceled, or already-used challenges must not be reused contrary to design.
5. Switching instances, switching endpoints, or replaying requests must not grant extra budget outside policy.
6. An unauthenticated caller's signal must not arbitrarily alter a victim's permissions or business state.

Example state machine:

```mermaid
stateDiagram-v2
    [*] --> START
    START --> PASSWORD_VERIFIED: valid password
    PASSWORD_VERIFIED --> MFA_REQUIRED: policy requires MFA
    MFA_REQUIRED --> AUTHENTICATED: valid MFA proof
    PASSWORD_VERIFIED --> AUTHENTICATED: policy does not require MFA
    START --> STOPPED: rate-limited or auth failed
    MFA_REQUIRED --> STOPPED: expired or attempt budget exhausted
    AUTHENTICATED --> [*]
    STOPPED --> [*]
```

The branches in the diagram are an illustrative model. A caller self-submitting `mfaPassed=true` must never trigger a state transition.

Rate limiting must exist at the exact step that needs protection. Limiting only the password-entry endpoint while leaving the OTP-verification endpoint unlimited leaves open another path for testing credentials.

## 5. Designing multi-dimensional rate-limit keys

### 5.1. Do not rely only on IP

| Limit dimension | What it protects | Signal limitations |
|---|---|---|
| Network source | Burst requests from a single observation point | Shared NAT; changing IPs; distributed sources |
| Pre-auth target identifier | Limits testing the same login hint | Does not yet prove the caller owns the account |
| Internal account after lookup | Consolidates aliases onto the same entity | Must avoid leaking whether the account exists |
| Source-and-target pair | Concentrated testing pattern from one source | Insufficient to stop distributed sources |
| Challenge | Limits OTP guessing within an auth session | Creating a new challenge must not bypass higher-level limits |
| Tenant or realm | Prevents abuse within an identity domain | Large tenants must not starve other tenants |
| Service-wide | Protects verifier capacity and dependencies | Requires fair allocation to avoid becoming a bottleneck tool |

A single request may have to pass through multiple budgets. Exceeding any mandatory limit can stop the request before the verifier.

Dimensions must serve a clear purpose. Adding many keys without controlling state size can create memory issues on its own.

### 5.2. A login hint is not an authenticated identity

Before login, an email address or username is caller-supplied data.

A key can be constructed as:

```text
login_hint_key
  = HMAC(secret, realm || separator || normalized_login_hint)
```

Where:

- `realm` identifies the appropriate identity domain or tenant.
- Concatenation must be unambiguous, for example using length-prefixed encoding.
- Normalization must match the system's own login rules.
- The secret is managed as a cryptographic key, with a rotation plan and data retention period.

Do not automatically lowercase or apply Unicode transformations to all identifier types unless the authentication system uses the exact same rules. If the counter and lookup interpret identifiers differently, they may merge unrelated entities or split the same entity incorrectly.

HMAC helps avoid storing raw identifiers in keys, but it does not make the data anonymous. Keys can still link activity and must be protected.

Never use passwords, OTPs, recovery codes, or their hashes as observation keys or write them to logs.

### 5.3. Aliases and non-existent accounts

If an account can log in with both email and username, counting only by the raw string the caller entered can split the same account's budget into multiple parts.

A design may include:

1. Input rate limiting by source and service before lookup.
2. Rate limiting by normalized login hint.
3. After lookup, mapping valid aliases to the same internal account.
4. For non-existent identifiers, following an externally equivalent policy branch with an appropriate representative bucket.
5. Avoiding returning information indicating whether the account was found internally.

Branches for existing and non-existent accounts must be evaluated for response codes, body content, timing, and rate-limit behavior. Do not claim "no account enumeration" merely because error messages look identical.

If a dummy verification operation is used to mitigate timing side channels, execute it only after admission control and measure its cost. Do not run expensive computations unboundedly for arbitrary usernames.

### 5.4. Source address must come from a trusted origin

Do not trust client-sent headers directly to determine IP addresses.

In proxied environments, configure trusted proxy chains and source-address extraction rules at system-managed boundaries. Record enough information to investigate misconfigurations.

Aggregating by IP range, network, or similar source can reduce fragmentation, but also increases blast radius on users sharing infrastructure. Group granularity must be based on network characteristics and real traffic data; no single prefix fits everywhere.

## 6. Time windows and algorithms

### 6.1. Fixed window

For example: a maximum number of requests per calendar minute.

The advantage is simplicity and minimal state. The disadvantage is that two clusters of requests straddling a window boundary can create a larger burst than the designer intended.

Do not describe "10 times per calendar minute" as "never more than 10 times in any 60 seconds."

### 6.2. Sliding window

A sliding window observes the interval `(t - W, t]`. It aligns more closely with "within any most recent W seconds," but storage and aggregation costs must be considered.

If approximate structures are used, know whether estimation error can undercount or overcount. A structure suitable for dashboards is not necessarily suitable for request rejection decisions.

### 6.3. Token bucket

A token bucket has:

- Maximum capacity `B`, representing allowed burst.
- Refill rate `r` tokens/second.
- Each admission consumes an amount of tokens per policy.

At one token per request, the ideal bound over a long interval `W` does not exceed `B + r × W`, depending on initially available tokens and discretization.

For example, `B = 10`, refilling 10 tokens/minute, allows an initial burst and refills gradually afterward. It does not mean at most 10 requests in every 60-second window.

### 6.4. Choosing by objective

| Objective | Option to consider |
|---|---|
| Limit burst and protect resources | Token bucket or equivalent mechanism |
| Limit attempts in the most recent interval | Sliding window matching the contract |
| Track slow sustained testing | Long windows and cumulative supplementary signals |
| Detect many targets or many sources | Distinct counters over the defined unit |
| Control OTP within a challenge | Budget bound to challenge and account lifecycle |

Short and long windows can be combined. Using only short windows often misses slow cumulative behavior; using only long windows easily forces legitimate users to wait too long after a mistake.

## 7. Enforcement point must sit before the work being protected

Illustrative admission flow:

```text
1. Validate size, format, and authentication flow type.
2. Apply coarse limits by source, tenant, and service.
3. Normalize identifier using system rules.
4. Apply policies by login hint, account, or challenge.
5. Only when mandatory gates allow:
   - start credential check;
   - record server-generated auth_attempt_id;
   - process outcome according to the state machine.
6. Emit structured events without credentials.
7. Issue session only when all authentication conditions are met.
```

A system that verifies the password first and counts failures afterward can detect attacks, yet still lets an attacker consume verifier resources at high speed.

Similarly, limits at the gateway do not protect internal endpoints that can be called directly if corresponding access boundaries and controls are missing.

### 7.1. Retries and idempotency must be understood properly

In payments or refunds, idempotency ensures the same operation does not produce financial effects twice.

In authentication:

- If a request actually runs the verifier again, that is a new check that must be rate-controlled.
- A client resending the same request ID must not exempt a new check from quota.
- Re-delivered telemetry events must be deduplicated by event or attempt identifier.
- Never reuse a login result or return a token just because an idempotency key matches an earlier request.

Any replay-prevention mechanism specific to an authentication protocol, if present, must be tightly bound to challenge, payload, subject, expiration, and replay protection. Do not mechanically apply business API result caching to login endpoints.

### 7.2. Do not reset all history upon one success

A valid password attempt can belong to the same abuse sequence. Clearing all counters the moment it appears erases signals for that source or other targets.

A budget recovery policy may exist for a sufficiently verified flow, but its scope must be bounded. Never reset service-wide or source-wide budgets just because one account logged in successfully.

## 8. Concurrency and multiple instances

### 8.1. Why separate read-then-increment is vulnerable

Unsafe pseudocode:

```text
current = read(counter)

if current < limit:
    allow()
    write(counter, current + 1)
```

Two requests can simultaneously read a value still below the threshold, both get allowed, and overwrite each other's updates.

An atomic operation with clear semantics is required:

```text
try_consume(key, policy):
    update time or window
    check budget
    if sufficient: deduct budget and return GRANTED
    if insufficient: return DENIED with appropriate retry time
```

Checking, consuming, and setting state expiration must have the necessary consistency at the storage layer.

### 8.2. Per-instance in-memory counters

If each instance independently allows `N` attempts and there are `K` instances, the system-wide limit can approach `K × N` under corresponding traffic distribution.

Sticky sessions only mitigate some cases; they provide no global budget guarantee when instances scale, restart, or requests are rerouted.

Implementation approaches include a shared state store with atomic operations, partitioning with clear ownership, or budget allocation schemes with analyzed drift bounds. Local counters can supplement early shedding, but should not be described as global limits without such mechanisms.

### 8.3. Multiple dimensions do not automatically form one transaction

Suppose a request must sequentially consume three budgets:

```text
source -> account -> tenant
```

If the source budget was deducted but the account budget denies, leaving the deducted portion as-is can be accepted as a conservative design. In that case, the request does not proceed and resources were partially accounted for.

Make explicit:

- Each budget has an atomic consumption operation.
- Consuming across all dimensions is not an atomic transaction.
- Failure on a later dimension may over-consume an earlier dimension.
- Do not automatically refund quota without analyzing race conditions and abuse potential.

If business requirements demand all-or-nothing consumption across dimensions, the state store must actually support that guarantee across the relevant keys. Never assume atomicity across multiple partitions.

### 8.4. Clocks, TTL, and configuration changes

Client-sent timestamps must never govern token refills or window expiration.

The state store needs consistent clock rules and handling for clock regression. TTLs must be long enough to preserve budget validity; losing a key too early can grant a fresh full bucket.

Changing config versions or rotating HMAC keys can also create a new keyspace. If every new bucket starts full, the system may inadvertently grant extra attempts. Change plans need to retain, migrate, or overlap policies during an appropriate transition window.

## 9. Java admission gate illustration

The following example illustrates only multi-budget orchestration. Atomic state persistence is a contract that must be implemented and verified separately.

```java
import java.time.Duration;
import java.util.List;
import java.util.Objects;

public final class CredentialAdmissionGate {
    public enum Outcome {
        ADMITTED,
        RATE_LIMITED,
        DEPENDENCY_UNAVAILABLE
    }

    public record BudgetSpec(
            String key,
            int burstCapacity,
            Duration fullRefillTime) {

        public BudgetSpec {
            Objects.requireNonNull(key);
            Objects.requireNonNull(fullRefillTime);

            if (key.isBlank()
                    || burstCapacity < 1
                    || fullRefillTime.isZero()
                    || fullRefillTime.isNegative()) {
                throw new IllegalArgumentException("Invalid budget");
            }
        }
    }

    public record DebitResult(
            boolean granted,
            Duration retryAfter) {
    }

    public record GateDecision(
            Outcome outcome,
            Duration retryAfter) {
    }

    public static final class StoreUnavailable extends RuntimeException {
        public StoreUnavailable(String message) {
            super(message);
        }
    }

    public interface AtomicBudgetStore {
        // Atomic per key, using a store-managed clock.
        // Rejections or connection failures must not return granted=true.
        DebitResult tryDebitOne(BudgetSpec budget) throws StoreUnavailable;
    }

    private final AtomicBudgetStore store;

    public CredentialAdmissionGate(AtomicBudgetStore store) {
        this.store = Objects.requireNonNull(store);
    }

    public GateDecision beforeCredentialCheck(List<BudgetSpec> requiredBudgets) {
        List<BudgetSpec> budgets = List.copyOf(requiredBudgets);

        if (budgets.isEmpty()) {
            throw new IllegalArgumentException("Required budgets are missing");
        }

        try {
            for (BudgetSpec budget : budgets) {
                DebitResult result = store.tryDebitOne(budget);

                if (!result.granted()) {
                    return new GateDecision(
                            Outcome.RATE_LIMITED,
                            result.retryAfter());
                }
            }

            return new GateDecision(Outcome.ADMITTED, Duration.ZERO);
        } catch (StoreUnavailable ex) {
            return new GateDecision(
                    Outcome.DEPENDENCY_UNAVAILABLE,
                    Duration.ofSeconds(3));
        }
    }
}
```

Integration must ensure only the `ADMITTED` branch invokes the verifier:

```text
decision = gate.beforeCredentialCheck(requiredBudgets)

switch decision.outcome:
    ADMITTED:
        run the requested credential verification step
    RATE_LIMITED:
        return generic rate-limit response per policy
        do not run verifier
    DEPENDENCY_UNAVAILABLE:
        return service temporarily unavailable response
        do not run verifier in this illustrative flow
```

Key constraints of the example:

- `requiredBudgets` is built by the server from verified context; the client must never choose keys or capacities.
- `fullRefillTime` is the time to refill from empty to full with no consumption, not a sliding window.
- Every `tryDebitOne` call must return a valid retry duration per the store contract.
- If a later dimension denies, earlier dimensions remain consumed; the example intentionally chooses that conservative behavior.
- A store timeout may leave it unknown whether the operation was recorded. This flow halts admission rather than running the verifier outside quota.
- The 3-second interval is an illustrative backoff for dependency errors, not computed from a bucket.
- `ADMITTED` permits executing the verification step; it does not mean the credential is valid or a session is issued.
- Real store implementations must be tested under concurrency; an interface does not create atomicity by itself.

The example uses Java 17 record syntax. It does not include key construction, gateway integration, HTTP handling, state machines, or budget store implementation.

## 10. Responding to high velocity without creating a victim lockout tool

### 10.1. Locking accounts on unauthenticated signals is a major trade-off

If anyone can submit a few wrong passwords to lock a target account indefinitely, the system has created a denial-of-service mechanism against legitimate users.

Account-based limits may still be necessary, but should consider:

- Short durations and explicit scopes.
- Combining source, challenge, and service-wide dimensions.
- Recovery flows or alternative verification backed by sufficiently strong proof.
- Not automatically invalidating all active sessions solely from an unauthenticated failure streak.
- Alerting and handling separately if there is evidence an account or session was compromised.

There is no way to both allow unlimited attempts for legitimate users and completely block all attempts by strangers based solely on the same self-declared identifier. Trade-offs between security and availability must be stated clearly.

### 10.2. Tiered responses

| Level | Actions to consider |
|---|---|
| Mild signal, insufficient evidence | Log, increase observation, gather additional signals |
| Burst from a source | Temporarily reject before expensive work |
| Concentrated on a single account | Throttle attempts and offer an assured alternative auth flow |
| Suspected stuffing with successes | Evaluate sessions, require step-up proof where appropriate |
| Service-wide pressure | Shed admission, allocate budgets, and protect dependencies |

Anti-automation challenges can raise the cost of abuse, but do not replace credential verification or attempt budgets. Solving a challenge must never automatically grant unlimited password or OTP checks.

If an alternative flow exists, it needs its own budget and state machine. Never let account recovery, mobile app login, or legacy endpoints become an unrestricted bypass.

### 10.3. HTTP responses and timing impact

Rate-limit responses such as HTTP 429 and retry guidance can be returned when aligned with the API contract. Dependency failures preventing admission can return temporary unavailability responses.

Responses should not reveal:

- Whether the account exists.
- Which internal dimension blocked the account.
- Rule names, sensitive signal values, or related source lists.
- Information about completed MFA steps if the caller is not yet authorized to know.

Retry durations should have appropriate rounding rules and bounds. Do not promise the exact time a request will be allowed if multiple budgets interact.

Do not hold a worker thread sleeping for a long time to slow down requests. Rejecting early or using orchestration that does not hold scarce resources aligns better with resource-exhaustion defense.

## 11. OTPs, recovery codes, and sensitive operation re-authentication

### 11.1. Limiting both challenge creation and verification

For OTPs, distinguish between:

- Requests to send or issue a code.
- Number of code verification attempts.
- Number of challenges created for the same entity.
- Cost and pressure on delivery channels.
- Challenge lifetime and maximum uses.

Limiting attempts per challenge alone is insufficient if creating a new challenge always grants a completely fresh budget without an account- or flow-level cap.

OTP resends must follow clear policies regarding old codes, new codes, and expiration. Never allow clients to extend lifetimes by replaying requests.

### 11.2. Logged-in sessions may still require velocity control

Some sensitive operations require re-entering a password, OTP, or other proof:

- Changing payout details.
- Changing authentication methods.
- Approving high-value transactions.
- Viewing or generating recovery codes.

These endpoints need separate limits per session, account, and operation type. Having a session is not a reason to allow unlimited credential testing.

If the final action affects funds or permissions, object-level authorization, valid state checks, and transactions are still required. Successful step-up authentication does not grant permission to perform arbitrary operations.

### 11.3. Preventing repeated business side effects

Once authentication requirements are satisfied, an approval or payout-method update can still be retried.

Here, business operation idempotency plays a distinct role: preventing the side effect from executing twice. It must be bound to the exact subject, payload, and execution authorization.

Never treat "authenticated once" as a blanket license to arbitrarily replay a sensitive request across any session or time.

## 12. Telemetry and personal data

A verification event may contain fields such as:

```text
event_id
auth_attempt_id
occurred_at
ingested_at
realm_or_tenant
flow_type
credential_factor
source_group
pseudonymous_target
challenge_reference
admission_result
verification_result
rule_version
correlation_id
```

Do not log passwords, OTPs, recovery codes, session cookies, access tokens, or entire request bodies.

Key notes:

- `auth_attempt_id` is server-managed for the check; do not trust arbitrary client values to skip counting.
- `credential_factor` distinguishes password, OTP, and other types.
- Single-step outcomes must be kept separate from full authentication completion.
- HMAC or pseudonymous data still requires access control and retention limits.
- Do not create unbounded metric labels by username, IP, or account ID; investigative detail belongs in an appropriate event store.
- Bound state size, TTL, and cardinality. Floods of random identifiers must not cause the limiter store to grow without bound.
- Apply coarse controls before creating fine-grained state for each new identifier.

Late-arriving events can update analytics and investigative records. They cannot retroactively stop a check that already happened. Thus, the admission decision path should not rely solely on aggregated streams with uncontrolled latency.

## 13. Selecting thresholds and controlled rollout

### 13.1. Start with business questions

Instead of asking "how many logins should we allow?", determine:

1. Which resource or testing opportunity needs protection?
2. What retry patterns and recovery times do legitimate users have?
3. How large are cohorts of users sharing a source?
4. What type of credential is being tested and what is the impact if guessed?
5. Do we need immediate blocking or detection for investigation?
6. When dependencies fail, what admission or rejection policy will the system follow?

Do not pick thresholds solely from averages. Examine burst distributions, long tails, cohorts, and client bugs.

### 13.2. Example signal table

| Signal | Illustrative window | Meaning to investigate |
|---|---|---|
| Source generating many checks | 1 minute | Burst, buggy client, or automated source |
| One source testing many targets | 10 minutes | High fan-out, though possibly a shared network |
| One target receiving attempts from many sources | 10 minutes | High fan-in or network environment shift |
| Many failures followed by a success | 30 minutes | Requires session and context review; inconclusive alone |
| Many new challenges for the same account | 1 hour | Possible evasion of per-challenge limits |

The windows above do not define a complete policy. Sufficient sample conditions, data sources, responses, and customer impact caps must also be selected.

### 13.3. Shadow, canary, and monitoring

Candidate detectors can run in shadow mode to log hypothetical decisions while existing mandatory controls remain enforced.

Shadow results do not definitively tell what behavior will look like once actually blocked. A request previously verified that would be denied by the candidate changes subsequent observed outcomes.

During canary rollout:

- Select stable cohorts by an appropriate unit so retries of the same flow do not switch policies.
- Maintain one consistent enforced budget; do not double budgets just because two configs run concurrently.
- Version keys, algorithms, and responses.
- Monitor security efficacy, legitimate login success, and system load together.
- Prepare rollback covering bucket state, not just configuration files.

### 13.4. Evaluation metrics

| Objective | Metrics to monitor |
|---|---|
| Verifier protection | Checks started, processing load, queue depth, and latency |
| Abuse reduction | Confirmed abuse sequences, compromised logins, and associated loss |
| User service | Rate of legitimate users throttled, auth completion rate, recovery time |
| Decision quality | Precision, recall when reliable labeled sets and denominators exist |
| Limiter reliability | Store errors, timeouts, config freshness, quota drift |
| Data reliability | Dropped events, duplicates, late arrivals, missing dimensions |

Do not use "login success rate dropped" as standalone proof of better attack defense: legitimate users may also be getting blocked.

If only blocked traffic is investigated, you cannot infer the full volume of abuse within admitted traffic. Post-hoc labels and controlled sampling methods are required; never assume uninvestigated traffic is safe.

## 14. Test suite scenarios

| Scenario | Expected verified result |
|---|---|
| Many concurrent requests near threshold | Quota guarantee not exceeded due to separate read-modify-write |
| Same subject routed across multiple instances | Budget scoped properly, not multiplied by instance count |
| Instance swap or restart | Does not grant fresh buckets outside policy |
| Burst at fixed-window boundary | Behavior matches published contract |
| Full token bucket refilling gradually | Matches burst and refill rate; not mistaken for sliding window |
| Request rejected before verifier | Expensive credential verification function is not invoked |
| Same payload resent and verifier runs again | Each new check still consumes quota |
| Telemetry for a single check replayed | Analytics does not double-count |
| Email and username pointing to same account | Account budget not unintentionally split |
| Non-existent identifier | Does not leak existence via response or unintended policy difference |
| Many legitimate users behind shared IP | Impact measured and recovery paths verified |
| Many sources targeting one account | Target-level signals and limits still operate |
| Spoofed source-address header | Does not alter trusted source identity |
| OTP challenge attempts exhausted | No further attempts permitted outside policy |
| Continuous challenge regeneration | Does not reset account- or flow-level budgets |
| Correct password but MFA not passed | Session not issued |
| One success after many failures | Does not clear all unrelated signals or quotas |
| Quota store timeout | Follows failure policy; does not run verifier outside gate |
| HMAC secret rotation or key version change | Does not inadvertently reset all budgets |
| Large volume of random identifiers | TTL and state caps prevent memory exhaustion |
| Technical error during check | Not recorded as invalid credential or successful login |
| Retry of business operation after auth | Does not execute financial effect or permission change twice |

Beyond function tests, integration tests with a real store, multi-instance concurrency, and full end-to-end paths to the verifier are needed. A mocked unit test always returning `granted=true` verifies neither atomicity nor global scoping.

Failure-path testing is equally important: exhausted quota, dependency errors, stale analytics snapshots, and invalid configs must never accidentally fall through to a session-issuing branch.

## 15. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Counting only failed logins | Does not protect pre-outcome work; misses sequences containing valid attempts | Enforce admission before verifier and track outcomes separately |
| Limiting only by IP | Misses distributed attempts; easily blocks shared networks | Combine multiple dimensions and analyze impact |
| Permanent lockout on self-declared identifier | Creates a denial-of-service tool against victims | Use scoped, time-bound responses and recovery flows |
| Trusting client IP headers | Rate-limit keys can be spoofed | Determine source via trusted proxy boundaries |
| Using per-instance counters as global limits | Quota scales with deployment size | Use state mechanisms with matching scope guarantees |
| Resetting all counters on success | Erases abuse-sequence indicators | Retain signals and only recover within justified scope |
| New challenge resets all attempts | Per-challenge limits become meaningless | Add account- and flow-level budgets |
| Treating delayed telemetry as an instant gate | Decisions arrive after testing opportunities already occurred | Enforce synchronously at the protected admission point |
| Caching login results by arbitrary request ID | Can enable replay or misuse of results | Design dedicated authentication and anti-replay protocols |
| Logging passwords or password digests for analysis | Creates additional sensitive data stores | Never collect credentials in telemetry |
| Disabling limiter on store error without a policy | Opens unlimited testing right during outages | Pre-design failure modes and fallback capacity |
| Raising thresholds solely due to complaints | May mask attacks or unfixed client bugs | Analyze cohorts, root causes, and safety metrics |

## 16. Applied exercise

You operate a platform with password login, OTP MFA, and a refund approval flow requiring re-authentication.

Develop a design proposal covering:

1. Define which events constitute a request, a credential check, and completed authentication.
2. Design keys by source, login hint, account, challenge, tenant, and service-wide; specify the data source for each key.
3. Explain how email and username pointing to the same account are handled.
4. Choose algorithms for short bursts and slow sustained testing; state exact timing guarantees.
5. Place the gate before the verifier and define behavior when the store is unavailable.
6. Propose responses when an account is tested from many sources without locking out the victim indefinitely.
7. Verify that creating new OTP challenges does not grant an unlimited budget.
8. Ensure a valid password with incomplete MFA cannot approve a refund.
9. List metrics, rules against logging credentials, and rollback conditions.
10. Design concurrency tests across multiple instances alongside retries of the refund operation.

A complete design must explain which entity owns each budget, what guarantees consumption provides under concurrency, and how legitimate users recover. At the same time, it must preserve business controls at post-authentication authorization steps.
