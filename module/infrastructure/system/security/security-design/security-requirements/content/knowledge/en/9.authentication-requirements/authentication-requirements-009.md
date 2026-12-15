# Login failure handling

## 1. Login failure handling is a security requirement

**Login failure handling** is the set of rules defining what a system must do when a sign-in attempt cannot complete: responding to callers, updating attempt limits, managing authentication state, recording events, and providing appropriate continuation or recovery paths.

The goal goes beyond displaying "Wrong password." Failure handling can expose existing accounts, enable mass password guessing, lock out legitimate users mistakenly, or inadvertently grant access when a dependent service fails.

In security requirements engineering, convert these risks into measurable conditions: which cases are rejected, which responses may differ, which objects counters track, how long restrictions last, who can unlock, and what evidence proves the mechanism works.

For example, in a multi-organization learning portal, users enter an organization, username, and password. If the system returns "account not found" for unregistered names yet returns "wrong password" for registered ones, outsiders can build an account list. If it locks accounts permanently after three failures, outsiders can deliberately deny access to real users. Both risks must be addressed together.

## 2. Defining the scope of a sign-in attempt

### 2.1. Incomplete sign-in differs from successful sign-in

A flow can comprise multiple steps: determining the account namespace, verifying the password, verifying supplemental factors, evaluating account status, and issuing a session. Succeeding at one step does not mean an application-privileged session has been created.

States can be modeled as follows:

```mermaid
flowchart TD
    A[Receive sign-in request] --> B{Request valid and permitted to process?}
    B -- No --> R[Reject per response contract]
    B -- Yes --> C[Resolve account and verify evidence]
    C --> D{Current auth step meets requirements?}
    D -- No --> F[Record failure and apply limits]
    F --> R
    D -- Yes --> E{More mandatory auth steps?}
    E -- Yes --> P[Pending state with restricted privileges]
    P --> C
    E -- No --> G{Account and policy permit session creation?}
    G -- No --> R
    G -- Yes --> S[Complete auth and create session]
```

The pending-MFA state may only continue or cancel the authentication flow within its designed scope. It must never hold privileges to read business data like a complete sign-in session.

If a user already holds a valid session and tries signing into another account and fails, the system must never silently switch the identity of the existing session. Any session changes or revocations must follow dedicated policies to stop outsiders from arbitrarily logging victims out merely by entering wrong passwords for them.

### 2.2. Internal classification for accurate handling

| Internal outcome category | Example | Meaning for decisions |
|---|---|---|
| Invalid input data | Missing required field, length exceeds limit | Can reject prior to identity lookup |
| Invalid evidence | Wrong password, wrong verification code | Do not complete auth; update corresponding attempt budget |
| Unresolved account | Name does not exist in sign-in namespace | Handle response without disclosing account existence |
| Disallowed account status | Account disabled or restricted | Do not create session; do not publicly expose status to unverified callers |
| Attempt limit exceeded | A source or identifier is temporarily throttled | Reject or delay per anti-abuse policy |
| Invalid auth flow | Expired challenge, wrong session, replayed | Do not accept evidence for wrong context |
| Dependency failure | Account store, MFA service, or counter unavailable | Never interpret technical failures as successful authentication |

Internal reason codes can be more granular than public messages. This aids investigation and operations without forcing the UI to reveal full account states.

## 3. Connecting threats to protective conditions

| Threat | Manifestation | Required controls |
|---|---|---|
| Account enumeration | Comparing messages, status codes, or response times | Consistent response contract within the same failure class |
| Brute force | Trying many passwords against one account | Per-identifier and per-source limits with shared state |
| Credential stuffing | Using name/password pairs leaked elsewhere | Traffic controls, campaign observation, and appropriate supplemental auth |
| Password spraying | Trying a few passwords across many accounts | Aggregated monitoring per source and behavioral patterns, not per-account only |
| Distributed attack | Rotating network addresses to keep probing one account | Do not rely solely on IP address |
| Induced account lockout | Intentionally failing to block victims from signing in | Time-bounded throttling and protected recovery paths; never extend lockouts infinitely on blocked requests |
| Verification resource exhaustion | Flooding requests to saturate CPU, memory, or counter stores | Size checks, early rate limits, and caps on state keys |
| MFA bypass on error | Exploiting supplemental factor service outages | Issue no session when mandatory conditions are unmet |
| Pending-state reuse | Replaying challenges or swapping subjects mid-flow | Bind challenges to purpose, subject, session, and expiry |

No single threshold solves every threat. Limits too loose leave too many attempts; limits too tight turn into a denial-of-service tool against real users.

## 4. Designing a response contract to prevent account enumeration

### 4.1. Unifying cases that reveal identity status

For unauthenticated callers, cases like non-existent username, wrong password, or disallowed sign-in status should map to a common public response according to the system's risk model.

Example message:

> Unable to complete sign-in. Please verify your details or use the access support process.

Do not return internal reasons like "This account exists but is locked." Also do not hide the reason inside an undisplayed JSON attribute and assume the UI hid the info.

Surfaces to inspect include:

- Body content and structure, including machine-readable error codes.
- Status codes, headers, and distinguishing response sizes.
- Cookies set or cleared, redirects, and next URLs.
- Page contents, accessibility announcements, and recovery button behaviors.
- Response times and observable step counts.
- Behavior on mobile apps, legacy APIs, and auxiliary endpoints.

Consistency must be evaluated within **the same input class and public outcome**. For instance, missing-required-field errors can explicitly name the field since that does not depend on account existence. A generic per-source rate limit may carry its own response if applied uniformly without using account status as a signal.

### 4.2. API contract example

A system might choose this contract:

| Publicly observable condition | Illustrative response | Constraints |
|---|---|---|
| Malformed request | `400`, code `INVALID_LOGIN_REQUEST` | Reflects only input rules; discloses no account lookup result |
| Valid request incomplete due to credentials, account state, or identifier limit | `401`, code `LOGIN_NOT_COMPLETED` | Identical structure and message for real and non-existent accounts |
| Exceeded general per-source rate limit | `429`, code `LOGIN_RATE_LIMITED` | Applied across all identifiers by the same source rules |
| General sign-in service unavailable | `503`, code `LOGIN_TEMPORARILY_UNAVAILABLE` | Never emit dependency errors only after finding an account to signal existence |

This is an illustrative choice for an API; projects must align with their protocols and architecture. What must be verified is that public differences do not inadvertently encode secret identity state.

If a system detects a dependency failure only on the real-account branch, returning `503` there and `401` for non-existent accounts can leak identities. Design degraded modes or response mappings consistently across the entire request class rather than changing only UI wording.

### 4.3. Response timing is also part of the contract

A branch returning immediately when no account is found while the other executes costly password verification can create measurable differences.

A dummy verification path with matching cost can be used for non-existent accounts, combined with consistent handling for other denial states. No real password from another account is needed for this step.

The design must simultaneously preserve resource budgets: apply source limits and input checks before costly verification work. Dummy verification paths must never become an excuse for unbounded work.

Never claim all network responses will take strictly identical time. Adding a fixed sleep or random noise does not automatically erase systematic bias. Measure multiple samples under controlled conditions alongside other leakage channels.

## 5. Defining counters before picking numbers

### 5.1. What entity to count by?

| Limit key | Goal | Limitations to consider |
|---|---|---|
| Identifier within sign-in namespace | Limit guesses against one target | Outsiders can deliberately trigger throttling on victims |
| Network source | Curb traffic and processing cost | Multiple people may share a network; attackers rotate sources |
| Flow or challenge | Prevent unlimited attempts on one MFA code or pending state | Creating new flows must not wipe cumulative limits |
| Device or client signal | Add risk context | Client data can be tampered with or absent |
| Entire service or API route | Protect system capacity | Cannot fully separate attacks from legitimate traffic spikes |

Usernames must enter keys per the exact normalization rules and identity namespace specified. Throttling only on raw strings allows case variants or equivalent representations to gain extra attempt budgets.

For multi-tenant systems, decide whether tenant or directory is part of the key. Never silently merge same-named accounts across domains, nor ignore campaigns spanning multiple tenants.

For non-existent names, still apply throttling mechanics and matching response shapes. Creating counters only when an account is found turns the anti-guessing mechanism itself into an account-enumeration oracle.

State keys can be derived using a keyed function over namespace and normalized identifier to avoid storing plaintext identifiers in counter stores. That does not make data anonymous and still requires access control, key lifecycle, and retention policies.

### 5.2. When to increment, expire, or reset?

The specification must answer:

1. Which event counts as a failure: bad evidence, blocked request, or technical error?
2. Is the window fixed, sliding, or another budget-granting mechanism?
3. Which atomic operation counts parallel attempts?
4. When blocked, do new requests extend the throttling duration?
5. Which step's success resets which counter types?
6. When creating a new challenge, is the cumulative budget preserved?
7. When state expires or a server restarts, how are protections preserved?

Do not lump every technical error into "user entered wrong credentials." If the MFA service fails, incrementing failure counters mistakenly can lock out legitimate users en masse. Conversely, technically failing requests may still count against traffic limits to protect resources.

A complete authentication can clear certain per-account limits per policy. It should not erase evidence of an abusive campaign from a source, and password-step success must not reset unlimited MFA attempt budgets.

## 6. Temporary throttling, account lockout, and anti-lockout abuse

### 6.1. Distinguishing the mechanisms

**Rate limiting** caps the rate or count of processed requests. **Temporary throttling** can refuse evidence checks for a target for a short period. **Account lockout** is a policy-driven account state change that may require a dedicated unlock workflow.

Do not use these three terms interchangeably in requirements. "Lock after multiple failures" leaves unclear what is locked, for how long, on which devices, and who may recover it.

Source limits can pair with progressive delays or supplemental evidence requests. Those measures need ceilings and handling rules for legitimate users. CAPTCHAs or device signals are supporting anti-automation layers, not replacements for authentication or server-side limit checks.

### 6.2. Avoiding infinite restriction extensions via blocked requests

Suppose after several failures the system sets `blocked_until`. If every blocked request updates that timestamp to "now plus wait period," an outsider can sustain denial of access indefinitely simply by sending requests continuously.

A policy can specify that blocked requests do not extend identifier throttling; only a newly accepted and executed evidence check that fails triggers the next wait period. Source quotas can still count all requests to protect resources.

This is a design choice to document explicitly. Time-limited throttling can still be abused to cause disruption, requiring monitoring and continuation paths for users holding valid evidence.

### 6.3. Recovery paths need dedicated policies

Users may need to wait, use another enrolled method, perform recovery, or contact support. Each path needs its own trust conditions, attempt limits, and auditability.

Never let support staff unlock or change credentials solely because the caller knows a username. Also never let "forgot password" both leak account existence and bypass mandatory MFA requirements.

If sending notifications about multiple failures, rate-limit them and avoid logging passwords or generating alerts outsiders can spam to harass victims. Notification or recovery request endpoints also need an anti-enumeration response contract.

## 7. State and consistency in multi-server systems

### 7.1. Mandatory limits must hold across nodes

If each application server keeps a local counter, the same caller gains extra budget whenever requests route to another node. Clearly distinguish shared mandatory limit states from per-node supporting filters.

Budget checks and updates must be designed for concurrent requests. Two nodes both reading "one try left" and both accepting will exceed limits without proper reservation or atomic updates.

With limits on bad evidence submissions, multiple verifications may run before failures are known. If the requirement is a hard ceiling on attempts, reserve slots for in-flight checks or cap concurrency per key. If the design tolerates slight overshoot due to in-flight requests, quantify that overshoot rather than calling the limit absolute.

Time rules, retention lifetimes, and counter resets must be unified. Never rely on browser clocks to decide wait-time expiry, and never treat application restarts as an unlock mechanism.

### 7.2. Protecting the state store itself from abuse

Attackers can send random names to create millions of keys. Therefore, cap identifier size before key derivation, key TTLs, total active state count, and key creation rate.

Capacity caps should not depend on whether an identifier exists and thereby create distinguishing responses. Combine early per-source quotas, expiring state, and overall capacity protections per service design.

When rotating the secret key used to derive counter keys or changing normalization rules, plan the transition so attempt budgets are not accidentally re-granted in full. This is a security-impacting change, not mere storage maintenance.

### 7.3. Retries and resent messages

Specifications must state whether a resent request counts as a new attempt. If using deduplication, clients must not pick a fixed key to try many different credentials while counting only once.

For one-time codes or challenges, state checking and marking used must prevent races. Never issue multiple sessions from one single-use authentication result merely because two responses arrive close together.

When callers lose responses, systems need clear retry behavior. Never let "retry to be safe" bypass limits, reuse challenges, or swap subjects of a pending flow.

## 8. Handling dependency failures and degraded modes

Infrastructure errors are not identity evidence. When a mandatory authentication condition cannot be verified, the system must not issue a session carrying corresponding privileges.

| Failing component | Behavior to specify | Behavior to prevent |
|---|---|---|
| Account or credential store | Do not complete sign-in when unverifiable; map responses properly | Treating read errors as valid password or auto-creating accounts |
| MFA service | Retain or cancel pending state per lifetime; offer permitted alternatives | Bypassing MFA on timeout or network error |
| Mandatory attempt-limit store | Enter fallback mode with clear budget or halt new sessions per policy | Dropping all limits and allowing unlimited tries |
| Risk scoring service | Apply pre-approved missing-signal policy | Treating missing signals as low risk |
| Code/notification delivery channel | Report actionable continuation status; rate-limit resends | Treating failed delivery as successful verification |
| Log pipeline | Buffer safely per design and preserve mandatory evidence | Silently dropping events or writing secrets to fallback logs |

Distinguish failures forwarding logs to central systems from losing the ability to persist mandatory events. With a compliant durable queue, slow forwarding need not halt sign-ins. If mandatory pre-session evidence cannot be persisted, clearly specify rejection behavior.

A degraded mode using local counters helps protect resources yet is not equivalent to global limits. Define aggregate budgets, node counts, mode duration, and exit criteria. Never describe a weaker fallback as still fully satisfying the original requirement.

## 9. Sample measurable and verifiable requirement set

Illustrative context: a multi-organization learning portal supporting passwords and MFA. Accounts resolve within a defined sign-in namespace; application sessions are created only after completing all mandatory steps.

Values below are **parameters of a hypothetical system**, not standard baselines for every product. In real applications, evaluate legitimate traffic, risk levels, recovery capability, and operational capacity.

### 9.1. Illustrative limit policy

- Each network source is processed up to 100 sign-in requests in a 60-second sliding window cluster-wide; every request to this route counts toward the source quota.
- Per pair of namespace and normalized identifier, track password failures in a 15-minute sliding window; execute equivalent mechanics even when the identifier does not exist.
- After the 5th password failure in that window, reject subsequent password checks for 60 seconds. Once elapsed, allow retrying; if a new check fails while the window still meets the limit condition, start a new 60-second wait.
- Requests blocked during the wait period do not count as new password failures and do not extend the wait period. They still count toward the source quota.
- Each MFA challenge has a 5-minute lifetime and at most 5 invalid submissions. Upon reaching the limit or expiring, the challenge is cancelled.
- Beyond per-challenge limits, maintain a cumulative MFA limit of at most 10 failures in a 15-minute sliding window per subject. When reached, throttle MFA checks for 60 seconds; blocked requests do not extend the wait. Creating new challenges does not reset this limit.
- Counter state is retained at least until associated failures exit the window and any throttling ends. Complete authentication may reset per-subject counters per policy; never reset source quotas or delete audit events.

When multiple users share one network address, per-source thresholds can affect legitimate users. Monitor this impact and include suitable mitigation designs; never exempt limits solely because a client sends a header declaring another address.

Network source must be determined at a configured trust boundary. If behind proxies, trust forwarded headers only from permitted proxies, never raw values set by internet callers.

### 9.2. Requirements and acceptance evidence

| ID | Requirement | Acceptance evidence |
|---|---|---|
| LF-01 | For well-formed requests, non-existent name, wrong password, denied account state, and identifier throttling must share the `LOGIN_NOT_COMPLETED` contract | Compare body, status code, headers, cookies, and redirects within the same request class |
| LF-02 | All credential-verifying endpoints must enforce server-side limits, including direct APIs and still-supported app versions | Calls bypassing UI still face the exact mandatory policy |
| LF-03 | The 100-requests-per-60s source quota must hold cluster-wide, never multiplying by node count | Distributing requests across nodes does not increase processing budget |
| LF-04 | Representations equivalent per identifier contract must share the same limit key; account namespace must enter the key per design | Changing case or equivalent representations yields no fresh budget |
| LF-05 | Password limits must obey windows, thresholds, and wait periods in section 9.1; blocked requests do not extend wait periods | Controlled server-time tests prove exact start and end times |
| LF-06 | Per-challenge and cumulative MFA limits must both apply; new challenges do not restore full budgets | Creating consecutive challenges still hits throttling at 10 cumulative failures |
| LF-07 | Incomplete MFA flows must receive no session or token with business access | Correct password with wrong, missing, or expired MFA cannot reach business APIs |
| LF-08 | Challenges must bind to exact subject, purpose, and session context, with expiry and replay controls | Swapping subject, swapping session, or replaying used results is rejected |
| LF-09 | When mandatory limits cannot be enforced or mandatory steps cannot be verified, no new session is issued under this sample policy | Simulating counter-store, account-store, and MFA failures creates no app session |
| LF-10 | Budget updates must prevent races; sample policy permits no overshoot beyond granted budget from parallel requests | Concurrency tests near threshold show processed attempts stay within specified ceiling |
| LF-11 | Password-step success must not reset MFA limits; complete authentication must not erase source quotas | Repeating correct password then bad MFA creates no infinite try loop |
| LF-12 | Every failure decision, throttle, unlock, and dependency failure must emit corresponding events without logging authentication secrets | Trace a flow showing full correlation IDs and zero real passwords, OTPs, or tokens |
| LF-13 | Manual unlocks must require designated permissions, reason, and procedural evidence; never expand user business privileges | Unauthorized roles fail to unlock; valid operations leave audit trails |
| LF-14 | Response times for LF-01 cases must be tested for distinguishability under a pre-defined measurement scenario | Measurement plan, multi-sample data, and results against project acceptance thresholds exist |

LF-14 needs a concrete measurement annex before acceptance. For example, in a controlled load environment, collect 2,000 samples each for non-existent names, wrong passwords, and disallowed accounts; randomize order and verify the 95th-percentile difference does not exceed 20 milliseconds per hypothetical project criteria. Also inspect code paths and verification costs for systematic bias.

The 20-millisecond figure only illustrates turning a condition into a measurable criterion. Passing such a measurement does not prove all timing channels are gone; real-world noise and environments can differ. Never use artificial sleeps instead of fixing information-leakage causes.

## 10. Logging, data, and privacy

### 10.1. Record enough to explain decisions

A failure event should answer: which flow occurred, at which boundary, which policy applied, and why continuation was denied.

```json
{
  "event_type": "LOGIN_ATTEMPT_REJECTED",
  "correlation_id": "request-demo-204",
  "login_flow_id": "flow-demo-091",
  "identity_key_ref": "identity-ref-demo-37",
  "namespace_id": "directory-demo-a",
  "authentication_stage": "PASSWORD",
  "internal_reason": "CREDENTIAL_INVALID",
  "public_result": "LOGIN_NOT_COMPLETED",
  "policy_version": "login-policy-v2",
  "limiter_scope": "IDENTITY",
  "occurred_at": "2026-01-15T09:00:00Z"
}
```

Values above are illustrative data. `identity_key_ref` is a reference protected by design, not a password or sign-in token. Once a subject is resolved, the system can log the internal subject ID within appropriate log access scopes.

Never log passwords, OTPs, recovery codes, session cookies, bearer tokens, or full sign-in request payloads. For network addresses, identifiers, and device signals, define usage purpose, read permissions, retention, and protection.

Caller-supplied data must be logged using safe structure, length limits, and control-character handling. Never let a username containing newlines forge extra log events.

### 10.2. Monitor both attacks and impact on legitimate users

Track failure rates, throttled identifiers, sources probing multiple identifiers, cancelled MFA flows, recovery rates, and dependency errors. Separate bad evidence, blocked requests, and infrastructure errors to avoid false conclusions.

A password spraying wave may generate few failures per account while spanning many accounts. Conversely, legitimate users sharing a network can trigger per-source limits. Aggregate observation helps evaluate both situations.

Alerts and user notifications must be rate-limited. Never immediately fire an email or SMS on every failure that outsiders can trigger endlessly.

## 11. Acceptance testing matrix

| Test group | Scenario | What to verify |
|---|---|---|
| Basic function | Wrong password, non-existent name, disabled account | No session created; responses obey common contract |
| Anti-enumeration | Compare denial branches across UI, API, and other apps | No distinct fields, cookies, or redirects exposing status |
| Response timing | Sample per LF-14 scenario; inspect cost configs | Within measurement criteria; analyze any detected differences |
| Identifier normalization | Use representations deemed equivalent by contract | Identical attempt budget and resolution behavior |
| Time boundaries | Test before, at, and after wait/window expiration | Matches chosen comparison rules; never relies on client clock |
| Anti-lockout-extension | Send continuously during blocked period | Does not extend identifier wait period against policy |
| Multi-node | Distribute requests across servers | Mandatory limits remain cluster-wide |
| Concurrency | Parallel requests arrive with only one slot left | Does not exceed sample policy ceiling |
| Spoofed source | Self-set forwarded address headers | Does not alter trusted source used for limits |
| Password spraying | One source tries few times across many identifiers | Source quotas and aggregate signals trigger per requirements |
| MFA | Password right but code wrong, expired, or missing | Zero business rights; MFA budget properly tracked |
| Challenge recreation | Cancel and spawn many MFA flows | Does not bypass per-subject cumulative limits |
| Replay | Resubmit used challenge or swap session | Fails to complete authentication with invalid context |
| Dependency failure | Counter store, account store, MFA, or log channel fails | Enters right degraded mode; grants no access without mandatory checks |
| Recovery | Try unlocking, changing password, or contacting support | Does not bypass verification policy; proper permissions and logs |
| Log protection | Long names, control characters, sensitive evidence | Structured logs, no injected events, zero secrets |
| Availability | Legitimate users sharing network, random fake names, rising load | Impact metrics recorded and capacity controls match design |

Timing and load tests need suitable environments, data, and authorization. Tests can use synthetic identities and controlled clocks to verify boundaries; never run mass password guessing against real accounts to prove throttling logic.

## 12. Requirement traceability across the development lifecycle

Requirements can be traced along these chains:

```text
Risk: account list enumeration
  → Requirements: LF-01 and LF-14
  → Design: error mapping, verification paths, API contract
  → Data: internal reason codes and public response codes
  → Testing: response-surface comparison and multi-sample measurement

Risk: probing evidence across multiple nodes
  → Requirements: LF-03, LF-06, and LF-10
  → Design: shared counters, atomic updates, attempt reservations
  → Data: windows, budgets, challenge state, and deadlines
  → Testing: distributed across nodes, near thresholds, and concurrent
```

When adding sign-in endpoints, changing identity providers, deploying extra regions, altering normalization rules, or modifying recovery mechanisms, re-identify affected requirements. Notably, a limit that worked on one node may break when scaling out architecture.

For external identity sign-ins, separate failures at the external source from session-creation denials at the application. The application must verify returned results and context; a browser-sent error or success parameter does not suffice to issue a session. Limits and responses on both sides must coordinate within defined responsibility boundaries.

Operations teams need to know current thresholds, who can adjust them, how changes roll out, and approval trails. Turning off limits during an incident is also a security change requiring clear scope, expiration, and restoration mechanisms.

## 13. Specification template for a sign-in flow

> When a sign-in attempt at **[endpoint and stage]** fails **[authentication condition]**, the system must return **[public response contract]** and log **[internal reason]**. The system updates **[limit key]** on **[counted event]**, with **[threshold and window]**. Upon exceeding the threshold, apply **[action, duration, and ceiling]**; blocked requests **[do or do not extend restriction]**. State is synchronized across **[deployment scope]** and concurrency handled via **[mechanism or overshoot bound]**. When dependencies fail, execute **[degraded mode]**. Continuation or recovery requires **[evidence and permissions]**, proved by **[test cases and audit events]**.

A complete specification must tie responses, anti-abuse, session states, data, and recovery to the same threat model. Once these decisions are recorded as concrete conditions, developers can implement, testers can verify, and operators can explain behavior without disclosing authentication details.
