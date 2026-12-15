# Brute-force defense

## 1. From account-protection goals to verifiable requirements

**Brute-force defense** is the set of measures for limiting, detecting, and responding to systematic guessing of authentication secrets. In security requirements engineering, the goal does not stop at "block repeated failed sign-ins." Specifications must state the protected subject, counting unit, time window, state storage location, threshold-exceeded behavior, and evidence proving limits hold when distributed.

A useful specification must solve three goals simultaneously:

- Reduce the number of secrets an adversary can test online.
- Protect CPU, memory, and availability of the authentication system.
- Limit adversaries from exploiting defense policies to block legitimate users.

This lesson belongs to the **Authentication requirements** chapter. The focus is translating threat models into identified requirements with measurable criteria and links to architecture, operational data, recovery, and testing. Numbers in the illustrative scenario are hypothetical design decisions that must be evaluated for the target system prior to adoption.

### 1.1. Distinguishing secret-guessing patterns

| Attack type | Probing pattern | Why a simple counter may miss it |
|---|---|---|
| Single-account password guessing | Many passwords against one identifier | Rotating IPs or sending concurrently to bypass local counters |
| Password spraying | A few common passwords across many accounts | Each account sees only a few failures |
| Credential stuffing | Trying identifier/password pairs obtained elsewhere | Can succeed on the first try without generating many per-account failures |
| Verification code guessing | Guessing OTPs, recovery codes, or reset codes | Spawning fresh challenges to reset attempt budgets |
| Offline guessing | Guessing against stolen copies of verification data | Sends no requests to the service, bypassing online rate limits |

The terms guessing, spraying, and stuffing describe distinct attack patterns; designs must observe both per-account and cross-account dimensions. [OWASP Credential Stuffing Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html)

Sign-in rate limiters do not protect a leaked password hash table. Offline risks must link to credential storage requirements: purpose-built password derivation functions, salts, computational cost, and access controls. Never use rate-limit test results to conclude database compromise is fully mitigated.

## 2. Threat model and scope of a sample scenario

Consider a learning portal with student and administrator accounts. The authentication service runs on three instances behind a load balancer. Users can sign in from web or mobile apps; administrators must complete MFA. An identity realm defines the identifier namespace and authentication policies; aliases of the same account within a realm must resolve to the same subject.

Adversaries can send requests directly to APIs, use multiple IPs, vary usernames, generate concurrent requests, and initiate multiple forgot-password flows. Adversaries are not assumed to control the servers or user devices.

| Risk ID | Attack condition | Impact | Requirement objective |
|---|---|---|---|
| R-BF-01 | Trying many passwords against one account | Unauthorized access | Cap granted verification attempts |
| R-BF-02 | Slow attempts spread across many accounts and sources | Mass account takeover | Campaign detection, supplemental factors where appropriate |
| R-BF-03 | Calling KDF repeatedly or sending huge inputs | CPU/RAM exhaustion, latency spikes | Block before costly operations, limit resources |
| R-BF-04 | Deliberately failing against a victim's account | Locking out legitimate users | Time-bounded throttling, not extended by blocked requests |
| R-BF-05 | Probing across multiple instances or API routes | Multiplying allowed attempts | Shared state, unified scope |
| R-BF-06 | Relying on errors, HTTP codes, or response timing | Account enumeration | Response contract disclosing no excess info |
| R-BF-07 | Counter store data loss or disconnection | Loss of policy enforcement | Specified failure and recovery behavior |
| R-BF-08 | Secrets entering logs or observability tools | Credential leakage | Investigible events containing no secrets |

The following APIs must be inventoried: web sign-in, mobile sign-in, legacy sign-in versions still served, reauthentication for sensitive edits, MFA verification, and recovery evidence verification. Each API may carry its own budget, yet must never create an unbudgeted password-probing path for the same subject.

Machine accounts, API keys, and random tokens have usage models differing from human accounts. If in scope for the product, specify secret space, valid rates, and revocation separately; never copy human sign-in thresholds verbatim across every protocol.

## 3. Defining clearly what is being counted

### 3.1. Four metrics that should not be conflated

| Metric | When recorded | Purpose |
|---|---|---|
| Requests arriving at endpoint | When ingress receives an in-scope request | Early anti-abuse and overload protection before deep processing |
| Verification attempts granted | When the service grants permission to perform one secret check | Capping probing opportunities and processing cost |
| Failed verification outcomes | When a check finishes and determines the secret is wrong | Attack signal triggering throttling windows |
| Complete authentication outcomes | When all mandatory factors pass | Session issuance, risk evaluation, and business event logging |

A rejection prior to KDF is not a failed password verification. Credential-store or library errors are also not evidence that the user typed the wrong password.

Conversely, if the same wrong password is submitted and verified five times, that consumes five attempt opportunities. There is no need to store or compare plaintext passwords to "deduplicate" them. Never let clients supply an idempotency key to get unlimited guesses counted as one attempt.

### 3.2. Choosing limit keys matching the right subject

An account limit key may combine operation type, identity realm, and internal subject ID. Emails, usernames, or sign-in aliases must resolve consistently before selecting the key. Changing identifier formatting must not yield a fresh budget.

If a subject shares credentials across multiple tenants, define the shared budget bound to that subject. Never split silently by tenant merely because an API URL carries a tenant ID. Conversely, two independent subjects across two realms must not merge solely due to matching display names.

For non-existent accounts, derive a synthetic key from the normalized identifier using a keyed mechanism, with expiration and record-count caps. Never store arbitrary strings sent by adversaries indefinitely. Synthetic keys help enforce a uniform public behavior without creating real accounts.

For access sources, use IP info strictly from configured trusted proxy chains. Client-sent headers must never become the source of truth. IPs, subnets, devices, and locations are limited signals: NATs group many users; VPNs, mobile networks, and IPv6 shift sources. Never equate one IP with one user.

Passwords, OTPs, and recovery tokens must never serve as counter keys, metric labels, or log lookup values.

## 4. Specifying a measurable defense profile

In the sample scenario, the team proposes the profile below for acceptance. This is an illustrative configuration, not a claim that a standard mandates these exact thresholds.

| ID | Scope | Sample rule | Behavior when unmet |
|---|---|---|---|
| SR-BF-01 | Per subject, all password-checking routes | Max 5 attempts granted in a 60-second sliding window | Do not execute subsequent verification checks |
| SR-BF-02 | Per subject | Max 1 in-flight password verification | Reject overlapping requests; never build long per-account queues |
| SR-BF-03 | Per subject | 5+ failures in a 15-minute sliding window trigger 60s throttling | Grant no new attempts while throttling remains active |
| SR-BF-04 | Per trusted access source | Max 120 verification requests per 60s and 20 per 5s | Throttle prior to expensive operations |
| SR-BF-05 | Campaign signal | One source probing 20+ distinct identifiers in 5 minutes raises risk signal | Emit event, evaluate, and apply supplemental policy measures |
| SR-BF-06 | Per instance | Max 8 concurrent KDF tasks; wait at most 2 seconds in a max-32 queue | Controlled overload response; no unbounded tasks |
| SR-BF-07 | Shared limit state | Instances share the same budget; grant no attempt if right-to-try is unconfirmed | Return temporary error; never bypass limiter |
| SR-BF-08 | Public auth APIs | Do not expose account existence, privilege status, or internal counters in failures | Use common response contract; also check timing signals |

A **60-second sliding window** in this profile is defined at time *t* as events with timestamps greater than *t* − 60 seconds and less than or equal to *t*. Events exactly at *t* − 60 seconds have exited the window. Time is determined by the state-holding service, never supplied by clients.

Granted attempt budgets count both successes and failures. Success does not refund used attempts or erase window history. Consequently, one valid sign-in does not wipe spraying signals or allow unbounded KDF loops.

Throttling begins when a failure brings the 15-minute failure count to at least five. Blocked requests neither increment the failure counter nor shift the expiration deadline. Once expired, a new failure while the window still holds five or more failures can trigger a new 60-second window.

The "20 identifiers" signal does not mean automatically banning the source permanently. A school network can have many legitimate users signing in concurrently. Evaluate speed, error ratios, history, and impact before selecting an action.

Example per-source thresholds must be tested against real NAT traffic. If an exception is needed for a legitimate multi-user source, that exception needs scope and expiration; never simultaneously drop per-subject budgets or MFA.

## 5. Enforcing limits across instances and concurrent requests

### 5.1. Granting attempt rights before verifying secrets

A "read counter, run KDF, then increment counter" design has a race condition. When the counter sits at four, multiple instances can all read four and all permit checking. The final result may be blocked, yet the adversary gained extra probing opportunities.

Requirements must specify an **atomic reservation or attempt-ticket issuance** prior to KDF. Tickets bind to subject, operation type, policy version, and task state. "Atomic" here means competing requests cannot consume the same budget slice or occupy the same execution slot simultaneously.

A single transaction across every limit dimension is not strictly required. For instance, source budget can be deducted before reserving per-account attempts, provided KDF runs only after all conditions succeed. If one budget was deducted yet a later check rejects, keeping that deduction must be documented as the profile's conservative choice.

Atomicity within one process or one cache replica does not prove cluster-wide atomicity. Specify storage technology, transaction boundaries, replication, and failover behavior. An atomic script on one shard does not govern keys residing on other shards.

### 5.2. Illustrative processing flow

~~~text
handle_login(request):
    check_request_limits_at_ingress()
    normalize_identifier_per_contract()
    principal = resolve_subject_or_synthetic_key()

    if not consume_source_budget():
        return generic_throttled_response()

    slot = acquire_verification_resource_with_bounded_wait()
    if not slot:
        return overload_response()

    ticket = acquire_atomic_subject_ticket()
    if not ticket:
        release_slot()
        return generic_throttled_response()

    result = verify_real_or_bounded_dummy_credential()

    if result.is_system_error:
        close_ticket_without_recording_password_failure()
        release_slot_once_task_stopped()
        return temporary_error_response()

    finalize_ticket_once_and_update_outcome()
    release_slot()

    if result.wrong:
        return invalid_credentials_response()

    if missing_other_mandatory_factors():
        transition_to_bounded_next_auth_step()

    issue_session_per_policy()
~~~

This pseudocode illustrates obligations without covering full exception handling, CSRF protection, or MFA protocols. In implementation, every exit path must explicitly release or transfer resource ownership.

If the service cannot confirm whether ticket issuance committed, never run KDF anyway. It can query state via a server-managed task ID; if still uncertain, act conservatively. Counting one reserved-but-unexecuted attempt may slightly lower availability, yet uncertainty must never become free probing attempts.

Ticket finalization must be server-side idempotent: the same outcome must not increment twice upon retried events. That differs from letting clients declare an ID to disable counting.

### 5.3. Timeouts do not mean work stopped

An HTTP timeout does not prove KDF stopped executing. Releasing a processing slot immediately when a client disconnects lets subsequent requests launch more KDFs than permitted.

Requirements must define when a task is considered finished, who may release slots, and how dead processes' tickets are reclaimed. Expiring leases are safe only with mechanisms ensuring stale tasks cannot keep causing limit overshoots or use results to proceed. Cleanup TTLs alone do not replace coordination.

For dead processes, coordinators can verify task ownership before reclamation. Exact designs vary by platform, yet acceptance evidence must cover process loss, event retries, and mid-step timeouts.

## 6. Throttling, delays, and account lockouts

A measure can curb guesses while creating a denial-of-service tool. Specifications must distinguish these actions:

| Action | Purpose | What to specify |
|---|---|---|
| Rate limiting | Cap requests or attempts within an interval | Algorithm, keys, window, accuracy |
| Throttling duration | Temporarily refuse further attempts after risk signals | Start/end times and re-trigger conditions |
| Progressive backoff | Slow down probing cadence | Time ceiling, shared state, and waiting-resource caps |
| Anti-automation challenge | Raise bot costs | Trigger criteria, accessibility, and challenge-service failure behavior |
| Supplemental factor prompt | Demand independent proof before session issuance | Accepted methods and bypass prevention |
| Account suspension | Halt usage with grounds of compromise or abuse | Authorized decider, reason, and recovery workflow |

Never block a serving thread sleeping for minutes just to slow down an adversary. Store the next-allowed timestamp in limit state and reject early with controlled responses.

In the sample scenario, adversaries cannot extend throttling merely by sending additional blocked requests. However, once the period expires, adversaries can still resume guessing and trigger another wait. Thus, time-bounded limits do not wholly eliminate harassment risk; monitoring and evidence-backed recovery paths remain necessary.

Do not use "unlock via email" as an operation resetting all budgets triggerable by anyone. Sending a recovery request merely starts a flow; it does not prove account control.

CAPTCHAs, IP reputation, and device fingerprints are supplemental layers. They are not account-possession factors. Solving a CAPTCHA must never clear password attempt budgets or replace mandatory MFA.

## 7. API responses and anti-enumeration

SR-BF-08 must cover response bodies, HTTP codes, headers, redirect URLs, and timing branches. For example, returning identical text yet using 404 for non-existent accounts and 401 for existing accounts still leaks info.

Public contracts can group into three classes:

| Outcome class | Example response | Consistency condition |
|---|---|---|
| Invalid secret or identifier | Invalid credentials | Do not publicly distinguish "no account" from "wrong password" |
| Currently throttled | Please try again later | Throttling behavior for synthetic identifiers and real accounts shares public policy |
| Dependency or capacity error | Temporarily unable to authenticate | Never log/report infra errors as wrong password or imply account lockout |

If using HTTP 429 for throttling and 503 for overload/dependency errors, apply uniformly per endpoint contract. Never return extra details like remaining attempts, "admin account locked," or internal IDs. Retry-After headers, if present, must be evaluated as public signals.

Non-existent accounts should not exhibit obvious early-return branches compared to real accounts. Cost-matched dummy verification can help, yet that calculation must still sit behind rate gates and share resource budgets. Legacy/new credential profiles with differing costs must also be assessed for timing signals. [OWASP Authentication, Authentication and Error Messages section](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#authentication-and-error-messages)

Requirements demanding "strictly equal response times across all requests" are unrealistic over networks. Define controlled measurements, sample sizes, and criteria to spot significant distinguishing signals; fix exploitable early-return branches. Observing two nearly equal responses once is insufficient proof.

Historical limits may still produce observable differences. The requirement's goal is curbing unnecessary disclosures and preventing business errors from becoming account-lookup tools, not promising every side channel disappears.

## 8. Keeping MFA and recovery from becoming free guessing paths

A right password completes only one step if the account mandates MFA. Issue no full session prior to the next factor. Intermediate steps must bind to the exact account and transaction, expire, limit attempts, and never work as normal session tokens.

For OTPs or recovery codes, specify separately:

- Which challenge, subject, and purpose count attempts.
- Whether recreating challenges preserves per-subject budgets.
- When old challenges expire and how concurrent identical-code submissions behave.
- What happens on wrong codes, expired codes, replays, or verification dependency errors.
- When codes may be reissued and how email/SMS flooding is prevented.

A mathematical example shows why attempt counts must tie to secret space: if a six-digit code is drawn uniformly without leakage and an adversary tries five distinct values during validity, the guessing probability for that code is 5/1,000,000. This is not a complete risk assessment; spawning many consecutive codes or exploiting recovery channels can invalidate this model.

Hence, "5 tries per challenge" fails if adversaries can spawn unlimited challenges. Issuance and verification budgets at the subject or recovery-flow level are essential per risk.

Forgot-password flows also need send limits, verification limits, and post-success evidence revocation. Initiating recovery must never auto-lock accounts or clear defense state. Reset tokens need randomness, expiration, single-use, and protected storage. [OWASP Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

MFA mitigates guessed or reused passwords, yet password steps still need protection to curb resource abuse. MFA methods, phishing resistance, and lost-factor recovery need dedicated requirements. A password plus a security question still belong to the same knowledge factor, failing to form two independent factors.

## 9. Designing behavior during dependency failures and recovery

Requiring "store counters in cache" is insufficient. State which data needs what reliability and what the system does if state cannot be confirmed.

| Incident | Sample scenario behavior | Required evidence |
|---|---|---|
| Limit store disconnected or cannot confirm attempt right | Grant no new tickets; return generic temporary error | No KDF or new session issued via limit-bypass branch |
| Credential store unreachable | End task with system error; record no password failure | Failure counter does not rise from infra errors |
| KDF error or timeout | Stop/contain work; reconcile tickets and slots by real state | No orphaned tasks causing limit overshoots |
| Source reputation service error | Maintain baseline limits and mandatory factors | Never drop per-account budgets or MFA |
| Telemetry store temporary error | Bounded buffer, emit observability-loss signal, store no secrets to compensate | No unbounded memory growth or login blockage from log-send failures |
| Instance restart | Read shared state; never re-grant full account budgets | Rolling or restarting instances grants no extra attempts |
| State store failover | Grant attempts only when state confirms trusted policy compliance | No hard-limit overshoot from stale replicas or lost updates |

If the state store evicts entries when full, adversaries can flood random identifiers to evict targeted accounts' counters. Separate critical limit state from evictable caches, cap synthetic-key cardinality, and test under memory pressure.

Windows and throttling durations must rely on controlled clocks. Client clock manipulation or instance hops must not cause premature expiry. Cleanup TTLs must last long enough to preserve window semantics; never set a TTL shorter than the history the policy relies upon.

Refusing attempts when state is lost carries availability costs. Design teams must capture that cost in capacity and recovery requirements for the limiting service. Any degraded mode permitted in another system needs conservative budgets and clear bounds; never write "skip checks to avoid disruption."

Active valid sessions follow separate session policies. Sign-in counter outages do not automatically imply every existing session is compromised.

## 10. Architecture, observability data, and privacy

### 10.1. Assigning enforcement points

~~~mermaid
flowchart LR
    C["Client / adversary"] --> G["Gateway: size & source limits"]
    G --> A["Authentication instances"]
    A --> L["Shared rate-limiting service"]
    A --> K["Bounded KDF resource pool"]
    K --> D["Credential store"]
    A --> M["MFA & session issuance"]
    A --> E["Secret-free security events"]
    E --> O["Campaign detection & response"]
~~~

Gateways aid early anti-abuse yet never replace per-subject limits inside the authentication service. Internal access paths, mobile endpoints, or legacy API versions must obey policy too. Putting a WAF in front of a web page does not prove backend APIs are protected.

If an identity provider handles verification, document what is delegated, what the application still performs, and what evidence confirms configuration. Fallback sign-in paths must be inventoried to prevent weaker routes.

### 10.2. Sample event data

~~~json
{
  "eventType": "AUTH_ATTEMPT_REJECTED",
  "reasonClass": "RATE_LIMIT",
  "realmId": "realm-demo",
  "principalRef": "opaque-demo-reference",
  "operation": "PASSWORD_VERIFY",
  "policyVersion": "bf-profile-v1",
  "requestId": "server-generated-demo-id",
  "enforcementPoint": "auth-service"
}
~~~

The example illustrates structure only, containing no real identifiers or secrets. Timestamps and purpose-minimized source references may also be needed for investigation. Internal reason labels can be finer-grained than public responses, yet read access must be restricted.

SR-BF-09 forbids logging passwords, OTPs, recovery tokens, cookies, access tokens, or verification hashes into logs and traces. Scope includes debug logs, error messages, APM, analytics, and support records. [OWASP Logging, Data to Exclude section](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude)

Fast-hashing passwords before sending them to telemetry still creates data aiding secret guessing. Record only whether a check was granted, rejected, or finished with which outcome category.

### 10.3. Metrics needed for decisions

| Metric | Operational question |
|---|---|
| Granted vs. rejected attempts per limit tier | Is policy actively enforcing or merely alerting? |
| Subjects and sources in a campaign | Is distributed spraying or stuffing underway? |
| Running KDFs, queue depth, CPU/RAM, and latency | Are defenses preserving authentication capacity? |
| Rate of legitimate users throttled | Are thresholds breaking UX on NAT or mobile networks? |
| State-store errors and ticket-grant outages | Do defense dependencies meet availability goals? |
| Detection and response latency | Does the system act fast enough when one layer is bypassed? |

Do not count only failures; stuffing can create anomalous successes. Detection workflows need accountable owners and permitted actions: verifying events, stepping up challenges per policy, revoking sessions on evidence, or guiding recovery.

Retention, access rights, and IP handling must fit the purpose. Never use emails or arbitrary identifiers as unbounded-cardinality metric labels.

## 11. Writing complete requirements and linking evidence

A requirement must ensure implementers and testers share the exact same behavior understanding. Complete example for per-subject budget:

| Field | Sample specification |
|---|---|
| ID | SR-BF-01 |
| Objective | Limit online password verification checks per subject |
| Linked risks | R-BF-01, R-BF-03, R-BF-05 |
| Scope | All APIs checking the same credential, all instances in the identity realm |
| Obligation | Grant at most 5 attempts in a 60-second sliding window; checks execute only with a valid ticket |
| Counting unit | Granted attempts, including right, wrong, or post-grant error outcomes |
| Enforcement point | Authentication service and shared rate-limiting service |
| Error condition | If attempt right cannot be confirmed, do not run KDF |
| Relations | Pairs with SR-BF-02 on in-flight tasks and SR-BF-03 on throttling periods |
| Owners | Identity team implements; Ops ensures dependencies; InfoSec approves policy |
| Acceptance criteria | Probing across instances, aliases, and API routes never exceeds defined budget |
| Exceptions | Must specify scope, risk owner, expiration date, and compensating evidence |

Abridged traceability matrix:

| Requirement | Risks | Related components | Evidence |
|---|---|---|---|
| SR-BF-01, SR-BF-02 | R-BF-01, R-BF-05 | Ticket issuer, subject keys, instances | Window, alias, and concurrency tests |
| SR-BF-03 | R-BF-04 | Throttling state, recovery flow | Blocked requests do not extend expiration |
| SR-BF-04, SR-BF-05 | R-BF-02 | Gateway, campaign detector | Spraying scenarios and legitimate NAT traffic |
| SR-BF-06 | R-BF-03 | KDF, queues, ingress | Load, resource, timeout, and disconnect tests |
| SR-BF-07 | R-BF-07 | State store and failover workflow | Network errors, restarts, lost updates, eviction |
| SR-BF-08 | R-BF-06 | API, UI, dummy verification branch | Response comparisons and timing-signal measurements |
| SR-BF-09 | R-BF-08 | Logs, traces, analytics, support tools | Tagged synthetic data absent from telemetry |

Citing reference guides provides design rationale only. Compliance evidence must derive from actual system behavior and configuration within committed scope.

## 12. Acceptance plan by attack scenario

Cases below form a test plan for the sample profile, not executed runs.

| Case ID | Action | Expected outcome |
|---|---|---|
| AT-BF-01 | Use account with valid secret, complete required steps, run 6 attempts under 60s | No more than 5 tickets; success does not refund budget |
| AT-BF-02 | Check events at *t* − 60s and both immediate sides of boundary | Matches window definition rather than clock-minute boundaries |
| AT-BF-03 | Send 50 concurrent requests to one subject across three instances | Max 1 in-flight password check; total attempts obey window |
| AT-BF-04 | Alternate username, email, web, mobile, and legacy API versions | Same credential shares the same budget scope |
| AT-BF-05 | Switch IP after every failed attempt on one account | Per-subject limit stays effective |
| AT-BF-06 | Try few times per account across many accounts | Campaign signal emitted; relies not solely on single-account counters |
| AT-BF-07 | After 5th failure, flood blocked requests continuously | No extra KDF runs and 60s throttle deadline does not extend |
| AT-BF-08 | Once throttling ends, fail again while 15m history still hits threshold | New throttling period triggers per profile |
| AT-BF-09 | Spoof source headers from non-trusted-proxy connections | Fails to forge arbitrary source IP to evade limits |
| AT-BF-10 | Many legitimate users behind same NAT | Impact measured, with threshold evaluation and exceptions if needed |
| AT-BF-11 | Disconnect client mid-KDF then retry | Actual work stays within limits; slots never freed early |
| AT-BF-12 | Disconnect limit store or time out during ticket issuance | No sessions via bypass branch; ambiguous outcomes grant zero free attempts |
| AT-BF-13 | Restart instances, fail over state store, induce eviction pressure | No fresh budgets recreated; untrusted-state policy enforced |
| AT-BF-14 | Fail credential store across multiple attempts | Failure count does not rise as if passwords were wrong |
| AT-BF-15 | Replay completion event with same ticket | Outcome recorded only once |
| AT-BF-16 | Compare real accounts and non-existent identifiers across matching states | No message, error code, or early return leaking info outside contract |
| AT-BF-17 | Spawn new OTP or recovery challenges after exhausting tries | Never gets infinite budgets by re-initializing |
| AT-BF-18 | Enter right admin password then skip MFA step | Receives neither full session nor admin privileges |
| AT-BF-19 | Send huge payloads and load exceeding KDF capacity | Controlled rejection or overload; bounded tasks and queues |
| AT-BF-20 | Use tagged synthetic secrets through success, wrong, and error paths | Secrets absent from logs, traces, analytics, or support tools |

Timing tests require multi-sample runs in controlled environments. Availability tests must record both legitimate-user denial rates and resource usage; reporting only "bots blocked" is insufficient.

When checking hard limits, measure verification tasks actually launched or granted, not merely HTTP 429 counts. A system may return client errors while still burning background resources if cancellation handling is broken.

## 13. Maintaining requirements across the development lifecycle

During analysis, teams identify assets, adversaries, secret-probing paths, and impact levels. During design, teams pick limit dimensions, counting units, timing models, and atomicity boundaries. During implementation, configuration versions tie to enforcement points and observability data.

During acceptance, map every requirement to normal, race, and dependency-failure scenarios. In operations, evaluate attack mitigation alongside legitimate-user impact. Every threshold adjustment needs an accountable owner, rationale, and rollback capability; never quietly delete a protection layer just to cut error counts.

Changes warranting specification review include adding sign-in APIs, switching identity providers, changing KDF costs, adding regions, altering proxy configs, adding tenants sharing subjects, or changing MFA and recovery flows.

For multi-region deployments, state whether budgets are global or regional. Granting each region an independent quota can multiply an adversary's total attempts by region count; that is a risk decision to record explicitly, not a harmless implementation detail.

Brute-force defense succeeds when every opportunity to test secrets falls inside a policy that is enforceable, measurable, and explainable. Threshold numbers are only one part; subject scope, atomicity, failure behavior, resilience, and test evidence determine whether limits actually hold in production systems.
