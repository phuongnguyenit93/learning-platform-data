# Credential stuffing defense

## 1. Lesson objectives

**Credential stuffing** is the practice of attempting to sign in using identifier-and-password pairs leaked from other sources, relying on the likelihood that users reuse login credentials. An attacker can supply the exact right password on the very first try for an account.

In the **Authentication requirements** chapter, credential stuffing defense must be specified as mandatory system behavior: which sign-in paths are protected, which signals are used, when supplemental verification is required, how the system handles dependency failures, and what evidence confirms protective layers work.

This lesson helps learners:

- Distinguish credential stuffing from other forms of authentication abuse.
- Translate account-takeover scenarios into concrete, verifiable requirements.
- Combine traffic rate limiting, anomaly detection, strong authentication, and account-lifecycle protection.
- Avoid letting defense mechanisms turn into account-lockout tools or sign-in bottlenecks.
- Link requirements to architecture, logging, incident response, and test criteria.

All numbers in examples are **illustrative parameters for a hypothetical system**. They must be tuned using risk analysis, legitimate usage data, and load testing; they are not universal thresholds recommended for every application.

## 2. Understanding the threat model accurately

### 2.1. Distinguishing behaviors easily confused

| Behavior | Key characteristic | Implications for defense |
|---|---|---|
| Credential stuffing | Reusing leaked account/password pairs | Counting only wrong passwords falls short, because passwords may be right |
| Password guessing on one account | Trying many passwords for the same identifier | Per-account signals and failure counts are useful |
| Password spraying | Trying a few common passwords across many accounts | Requires watching many accounts and correlating sources |
| Account enumeration | Comparing responses to identify valid identifiers | Requires limiting observable response differences |
| Session hijacking | Using stolen session cookies or tokens | Must protect and revoke sessions; sign-in defenses alone do not cover it |
| Tricking users into giving factors | Using fake sites, fake approval prompts, or social engineering | Requires evaluating authentication methods and recovery flows separately |

These behaviors may appear within the same campaign. Nevertheless, defense requirements must reflect the exact success conditions of each behavior.

For example, storing passwords with salted hashing and suitable computational cost protects against credential-store compromise. That measure does not stop someone holding the right password from using the normal sign-in screen.

### 2.2. Assets, subjects, and access paths

Assets to protect typically include:

- Account access rights and active sessions.
- Personal data, business data, and sensitive post-sign-in functions.
- MFA configuration, trusted devices, and recovery methods.
- Authentication infrastructure, password-hashing resources, and dependent services.
- Event data supporting detection, investigation, and incident response.

Scope extends beyond the web sign-in form. Enumerate mobile app sign-in APIs, admin portals, legacy sign-in paths, still-supported protocols, centralized identity services, and password-based token issuance flows.

If the application delegates authentication to an identity provider, clarify which party owns each defense layer and which signals the application receives. An existing local sign-in path can undermine policies enforced at the identity provider.

### 2.3. Assumptions that must be explicit in requirements

An illustrative model carries these assumptions:

1. Attackers may possess the exact passwords of some accounts.
2. Attack traffic may be distributed across many network addresses.
3. One network address may represent many legitimate users sharing NAT.
4. Users may switch devices, travel, or use privacy networks.
5. Risk detection services, counter stores, and MFA providers can fail.
6. Account recovery flows can become paths to bypass strong authentication.

From the first assumption follows a critical requirement: **a correct password is not automatically sufficient evidence to issue a session across all risk levels**. From the third assumption follows that blocking entire network addresses can harm many unrelated people.

## 3. Defining protection goals and boundaries

A specification should define both security goals and availability goals.

| Goal | Example property to specify |
|---|---|
| Reduce account takeover risk | A leaked password alone is insufficient to pass the chosen authentication policy |
| Curb large-scale automation | Rate limits and responses across multiple signal dimensions exist |
| Limit account enumeration | Responses do not directly disclose whether an account exists |
| Protect legitimate users | Do not lock accounts indefinitely solely from unauthenticated external requests |
| Maintain service availability | Queues, password-hashing resources, and dependent services have usage caps |
| Detect and respond to incidents | Appropriate events, alerts, owners, and revocation actions exist |
| Protect defense data | Never capture passwords or tokens in logs; device signals have defined lifecycles |

Do not set goals like "block 100% of bots" or "zero false positives" without defining measurable tests. Scoped requirements can be set instead: every password-based sign-in path passes through the same defense policy, and every session issuance carries proof of completing required factors.

The system must also state its limits. Credential stuffing defenses do not resolve every form of account loss, particularly when attackers have already stolen sessions or taken over recovery methods.

## 4. Defense in depth across multiple layers

```mermaid
flowchart TD
    C[Client app] --> E[Access perimeter & resource controls]
    E --> A[Authentication service]
    A --> L[Rate limits & abuse signals]
    L --> D{Policy for request}
    D -->|Deny or bounded delay| X[Generic response]
    D -->|Interactive verification needed| B[Challenge with accessibility fallback]
    B --> A
    D -->|Allow check| P[Verify password]
    P -->|Wrong| X
    P -->|Right| F[Complete mandatory auth factors]
    F -->|Policy met| S[Issue session]
    F -->|Policy unmet| X
    A --> T[Events & monitoring]
    F --> T
    S --> T
```

The diagram depicts logical layers, not a requirement to split them into separate services. For passwordless sign-in, the system follows its own verification branch per that method's policy; never force users with strong methods back into password entry.

Three coordination principles:

- **Anti-automation controls do not replace authentication.** Passing a challenge does not prove the user owns the account.
- **Risk signals do not create permissions.** A familiar IP or previously seen device is no reason to skip mandatory factors unless policy permits it.
- **Every session-issuing path must obey policy.** Blocking bots on the web UI is insufficient if an API or legacy flow issues sessions more easily.

## 5. Requirements for the authentication surface and responses

### 5.1. Covering every sign-in path

**CS-SURFACE-01 — Applicability scope**

> Every still-supported interface capable of exchanging a password for a session or token must be inventoried, assigned an owner, and enforce the corresponding defense policy. Non-compliant paths must not be used as fallbacks to bypass controls on the primary path.

Required evidence: session-issuance path inventory, flow diagrams, and comparative tests across web, mobile, APIs, admin portals, and related integration paths.

Distinguish human user identities from service accounts. If an integration uses a human account and password to sign in automatically, design an appropriate service identity mechanism instead of exempting a network address from all defenses.

### 5.2. Limiting account enumeration via responses

**CS-ENUM-01 — Responses must not directly disclose existence**

> For authentication failures within the same flow type, the system must not return messages directly distinguishing "account does not exist" from "wrong password." Status codes, body structure, headers, and redirect behavior must be evaluated alongside displayed messages.

Example UI response:

> Unable to sign in with the provided information. Please check your details or use an access support option.

A generic message does not by itself guarantee no enumeration channels remain. Evaluate response timing, challenges, lockout notices, forgot-password flows, and observable differences.

For processing times, target testing distinguishability across a controlled sample set rather than demanding every response take identical milliseconds. Adding a fixed sleep can still leave differences while wasting resources if implemented poorly.

### 5.3. Normalizing identifiers without altering passwords

**CS-IDENTIFIER-01 — Consistent identifier**

> Sign-in aliases of the same account must map to the same defense context per the system's identity rules. Tenants must form part of the scope when tenants can share identifiers. Never arbitrarily normalize, trim whitespace, or modify passwords to construct counter keys.

In pre-authentication handling, a key derived consistently from the identifier can avoid storing plaintext identifiers in counters. For non-existent accounts, sensible defense behavior is still needed without accidentally disclosing differences.

If using HMAC for identifier keys, the secret key must be managed, rotated, and access-restricted. HMAC reduces direct identifier exposure in counter stores, yet does not make user-linked data anonymous. Documentation must state retention and who can re-link the data.

Never normalize emails via speculative provider-specific rules across all providers unless the identity system defines it that way. Wrong merging rules can let one person affect another person's quotas.

## 6. Rate limiting and resource protection

### 6.1. Do not rely on a single signal dimension

Observation dimensions serve distinct roles:

| Signal dimension | What can it detect? | Limitations |
|---|---|---|
| Per account identifier | Multiple sources targeting one account | Can be abused to inconvenience the account owner |
| Per access source | One source probing many accounts | NATs hold many people; network addresses can shift |
| Per device or pre-auth session | Repeated behavior in one context | Cookies can be cleared; device fingerprints can be spoofed |
| Per tenant or business group | One group targeted or consuming excess resources | Large tenants have different usage profiles from small ones |
| System-wide | Broad campaigns and shared-resource exhaustion | Must separate legitimate spikes from abuse |

Systems should observe request counts, distinct identifiers, authentication outcomes, and behavioral sequences. A low wrong-password ratio alone is insufficient to conclude traffic is legitimate.

**CS-RATE-01 — Multi-dimensional controls**

> Policy must combine signals across identifier, access source, and shared resource usage; never rely solely on a per-IP limit. Each dimension must have clearly configured scope, time window, counting method, and threshold action.

### 6.2. Defining precisely what is counted

"Allow 10 sign-ins per minute" leaves much unspecified:

- Count received requests, password checks, or only failures?
- Fixed window, sliding window, or token bucket?
- How are instances, deployment regions, and account aliases aggregated?
- How is "right password but incomplete MFA" counted?
- Does a successful sign-in erase prior abuse signals?
- Do concurrent in-flight requests consume quota?
- When clients retry after network errors, do retries create duplicate side effects?

**CS-RATE-02 — Counters with deterministic semantics**

> The system must track distinct event types, including authentication requests, password check outcomes, and authentication completions. Success at one step must not by default clear all abuse history by source or campaign.

Counting must align with the action. Limits prior to password hashing must rely on data available before knowing whether the password is right or wrong; a counter updated only after failure cannot cap in-flight resource-heavy requests.

### 6.3. Consistent operation across multiple instances

**CS-DIST-01 — Do not multiply limits by instance count**

> Limits specified as shared must continue holding when requests traverse multiple instances. Checking and recording mechanisms must handle concurrent requests; never let each instance grant the full quota independently outside design.

Teams must select an approach matching their architecture, such as shared counter stores or explicit budget partitioning. If bounded error is allowed during synchronization, document **the maximum acceptable overshoot and when it can occur**, then verify under concurrent load.

Not every limit must be shared globally. Process-protection limits can be local; service-wide per-account limits must be specified at a different scope. Mixing the two invalidates single-instance test results when scaling out.

### 6.4. Preventing defense mechanisms from causing mass account lockouts

Permanently locking an account after a few bad tries turns a public sign-in page into a denial-of-service tool. Attackers need not know the password to trigger it.

**CS-LOCK-01 — Escalating actions with legitimate access paths**

> Unauthenticated failing traffic must not automatically cause indefinite account lockouts. Policy must state durations, step-down rules, and valid verification options, while limiting the support option itself to avoid abuse.

Options may include:

- Requiring a challenge before continuing password checks.
- Applying lower processing budgets to suspect sources or request classes.
- Using an enrolled strong authentication method on a dedicated-budget path.
- Temporarily rejecting a high-confidence abusive traffic class, with expiration and decision reversibility.
- Supporting controlled access recovery when owners are affected.

No option completely eliminates trade-offs between availability and defense. Specifications must identify which user groups may be impacted and how to measure it, rather than claiming added latency causes zero side effects.

### 6.5. Controlling costs before expensive steps

**CS-RESOURCE-01 — Bounded resource budgets**

> Prior to resource-intensive operations, the system must enforce appropriate admission controls. Concurrent password-verification tasks, queue lengths, timeouts, and overload policies must have limits. Delays must never hold worker threads or connections indefinitely.

Avoid designs that spawn a waiting task per request and hold it in memory. Capturing counter keys for vast numbers of fake identifiers also requires TTLs, capacity caps, and eviction strategies when full.

If behind proxies, extract access source only from configured trusted proxy chains. Client-sent headers must never be trusted by default as the originating address.

## 7. Risk detection, challenges, and strong authentication

### 7.1. Using risk signals in their proper role

Useful signals include request rate, accounts per source, multiple sources targeting one account, device changes, challenge results, and post-sign-in behavior.

Every signal has limits. Geolocation can be wrong, users travel, devices get replaced, and browser fingerprints are not proof of account ownership.

**CS-RISK-01 — Explainable and governed decisions**

> Each defense decision must carry a policy version and reason code sufficient for operations. Risk signals may only adjust actions within policy-permitted bounds; never silently waive mandatory authentication factors.

Rules and thresholds need owners, change histories, applicability scopes, and rollback procedures. Operations must know how to respond if a new rule challenges too many legitimate users.

### 7.2. Challenges are not sign-in passes

CAPTCHAs or interactive tests can raise automation costs, yet can be bypassed or outsourced to solvers. Never treat a challenge pass as an authenticated identity.

**CS-CHALLENGE-01 — Binding challenges**

> Challenge results must be time-limited, single-use, and bound to a defined context or action. Passing a challenge only permits the next step per policy; it never issues a session or waives mandatory MFA.

For example, a valid challenge might allow only one password check within two minutes. Enforcement must be verified server-side; UI state changes alone do not suffice as evidence.

**CS-ACCESS-01 — Accessibility**

> Challenge flows must provide suitable alternatives for users facing accessibility barriers or compatibility errors. Alternatives must be evaluated at equivalent risk levels with abuse controls, never creating an unguarded bypass around all checks.

Systems may prioritize enrolled strong authentication methods or verified support workflows. Never assume every user can solve the same visual puzzle.

### 7.3. MFA and methods independent of reused passwords

**CS-MFA-01 — Never issue sessions before policy completion**

> When policy requires supplemental factors, a successful password check may only create a short-lived, minimal-privilege pre-authentication state. Only after completing all mandatory factors may the system issue an account-access session.

The pre-authentication state must not read account data, modify security settings, or invoke authenticated APIs.

For high-risk systems, require MFA on every password sign-in rather than only on anomalies. Methods like passkeys, verified under compliant policy, can reduce reliance on user-reused secrets. Enrollment, device, and recovery lifecycles must still be protected.

Not all MFA resists abuse equally. OTPs can be phished; push notifications can suffer approval fatigue. Requirements must state desired assurance levels and accepted methods.

**CS-MFA-02 — Limiting abuse of the second step**

> Approval prompt sends, OTP issuances, and verification tries must have separate limits, lifetimes, and replay defenses. The system must not fire a new notification for every unauthenticated sign-in request unchecked.

A campaign holding valid passwords might generate few password errors while generating floods of MFA prompts. Monitor the "password right, next factor incomplete" state while protecting MFA channel costs and availability.

## 8. Protecting password, MFA, and recovery lifecycles

### 8.1. Detecting exposed passwords

**CS-PASSWORD-01 — Checks at password-setting points**

> When creating or changing passwords, the system must enforce policies blocking passwords found in organization-selected leaked or guessable datasets. Checks must never send plaintext passwords to third parties or write passwords to logs.

Requirements must state data sources, update frequencies, behavior when the check source fails, and query privacy if using external services. Blocking known-leaked passwords reduces risk, yet does not prove an accepted password was never leaked.

Do not force all users to change passwords solely due to a wave of failed sign-ins. Distinguish abuse signals from evidence that a specific account's credentials were compromised.

### 8.2. Enrolling and changing authentication factors

**CS-ENROLL-01 — Never let a leaked password enroll a new factor**

> Adding, replacing, or removing authentication factors must require evidence commensurate with account assurance. Never allow someone holding only a leaked password to enroll a new factor and immediately use it to complete sign-in.

Initial enrollment should tie to designed account-creation or verification flows. Modifying existing factors typically requires reauthentication via an enrolled method or approved recovery workflow.

Security change alerts are a supplemental detection layer, not a substitute for change-authorization conditions. Alerts must also be rate-limited to avoid turning the system into a mass mail/SMS spammer.

### 8.3. Recovery flows must not weaken policy

**CS-RECOVERY-01 — Commensurate policy on recovery paths**

> Forgot password, lost MFA, backup codes, and manual support must have attempt limits, replay protection, verification conditions, and audit events. Recovery flows must never act as automatic bypasses around mandatory factors when callers supply the right password.

Points to specify explicitly:

- Recovery tokens are time-limited and single-use.
- How creating a new recovery request affects older requests.
- How backup codes are stored and consumed.
- What support agents may do and what evidence is required.
- Whether sensitive changes carry delays or notifications.
- How existing sessions and tokens are handled post-password-change or recovery.

If recovery email is protected by the same reused password, never assume the email channel is always independent of the initial risk.

## 9. Behavior when defense dependencies fail

An anti-abuse mechanism may depend on counter stores, risk scoring services, challenges, MFA, and event pipelines. Never apply one blanket "fail open" or "fail closed everything" rule across all dependencies.

**CS-DEGRADE-01 — Pre-defined degraded modes**

> For each dependency, the specification must state failure detection, local budgets or alternatives, permitted actions, maximum duration in degraded mode, and recovery criteria. Dependency failures must never drop mandatory authentication factors.

| Failing dependency | Example handling to evaluate |
|---|---|
| Shared quota store | Use conservatively allocated local budgets, throttle admissions, and alert; never re-grant full budget per instance |
| Risk scoring service | Fall back to approved static policies while preserving mandatory factors |
| Challenge | Use an alternative meeting sufficient assurance or deny challenge-gated classes with clear messaging |
| MFA provider | Use another enrolled strong method or recovery workflow; never silently accept password alone |
| Event collector | Use bounded buffers and alert; define behavior when mandatory audit events can no longer persist |

Already-authenticated sessions and new sign-in attempts are distinct objects. An outage in sign-in abuse defenses is not automatically grounds to revoke all valid sessions. That decision must rest on risk and response plans.

Degraded modes must be rehearsed. A document naming a fallback plan does not prove the system upholds policy when dependencies actually stop responding.

## 10. Logging, detection, and incident response

### 10.1. Record enough to investigate without collecting secrets

**CS-AUDIT-01 — Structured authentication events**

> Throttling decisions, challenge prompts, staged authentication outcomes, session issuances, factor changes, and recovery actions must emit structured events. Events must enable correlating the processing chain without logging passwords, OTPs, session tokens, recovery codes, or full request bodies.

An event may include:

```json
{
  "eventType": "AUTH_FLOW_DECISION",
  "correlationId": "example-flow-17",
  "tenantKey": "tenant-example",
  "subjectKey": "pseudonymous-subject-key",
  "sourceKey": "restricted-source-reference",
  "stage": "PRE_PASSWORD",
  "action": "REQUIRE_CHALLENGE",
  "reasonCode": "IDENTIFIER_FAILURE_THRESHOLD",
  "policyVersion": "auth-defense-v3",
  "occurredAt": "example-timestamp"
}
```

This is a structural example, not real incident data. Actual timestamps need a consistent format supporting cross-component correlation.

Client-controlled fields must be length-limited and sanitized before entering logging systems. Pseudonymized identifiers, network source data, and device signals still require clear access controls, retention limits, and usage purposes.

Never return detailed internal outcomes like "password valid but scored high risk" in public responses. Operators may need that detail for investigation, yet read permissions must match sensitivity.

### 10.2. Metrics must have denominators and clear interpretation

| Metric | How used | What cannot be inferred directly |
|---|---|---|
| Sign-in requests over time and source | Detect shifts and traffic concentration | Traffic spikes do not inherently prove an attack |
| Distinct identifiers per source group | Spot multi-account probing | Shared sources can serve many legitimate users |
| Password right but MFA incomplete | Signal needing correlation, especially on sudden spikes | Not every drop-off is an account takeover |
| Challenge or denial rate | Track policy impact | Not equal to true-positive attacker block rate |
| Completion rate for known legitimate access | Evaluate false positives and UX | Not representative of all groups if sample is skewed |
| Auth latency and resource utilization | Verify availability | Low CPU does not prove accounts are safe |
| Confirmed takeover incidents | Assess impact and improve defenses | Zero confirmed incidents does not mean none occurred |

Some metrics should be segmented by tenant, platform, region, or method type so averages do not mask affected groups. Segmentation must respect data-collection limits and avoid exposing unnecessary identifiers.

"Takeover prevention rate" is meaningful only with reliable test sets or incident labels. Never divide failed sign-ins by total traffic and treat that as accurate detection rate.

### 10.3. Tiered response procedures

**CS-IR-01 — Evidence-based response**

> When signals cross defined alert thresholds, the system must alert responsible roles with policy ID, impact scope, and investigation guidance. Account-impacting actions must match evidence strength and produce audits.

A response sequence may include:

1. Confirm alert source, freshness, and campaign scope.
2. Cross-check against product changes, legitimate sign-in waves, or misconfigurations.
3. Raise time-bounded defenses within the appropriate scope.
4. Investigate signs of suspicious session issuance or post-sign-in activity.
5. For confirmed compromised accounts, revoke sessions or tokens within needed scope, rotate credentials, and inspect MFA and recovery settings.
6. Notify account owners via verified channels without sending secrets in messages.
7. Restore access, relax restrictions once conditions hold, and archive investigation findings.

Many external failures alone are insufficient proof that the account owner lost control. Conversely, changing only the password may fail to end an incident if attacker sessions or attacker-enrolled factors remain active.

**CS-SESSION-01 — Scoped and time-bounded revocation**

> For accounts confirmed compromised, procedures must identify sessions, refresh tokens, and recovery methods to invalidate; maximum time for revocation decisions to take effect across relevant components must be specified.

If using self-contained tokens, token lifetimes, caches, and state-checking mechanisms must align with revocation requirements. Clicking "revoke" does not prove all APIs have rejected old tokens.

## 11. Example specification for an enterprise portal

### 11.1. Context and protection decisions

A multi-tenant enterprise portal serves web and mobile apps. Accounts can sign in via passwords plus enrolled factors, or policy-compliant passwordless methods. Post-sign-in data includes HR profiles and approval functions.

Key assumption: some users' passwords may already be leaked from other services. Hence, in this example, **all password-based sign-in flows must complete MFA before receiving a session**, even when risk scores low. There is no "remember device" exception in this illustrative scope.

The following thresholds solely clarify requirement phrasing:

| Parameter | Illustrative value | Action |
|---|---|---|
| Password check failures per identifier | 8+ times in 15-minute sliding window | Require challenge for subsequent password attempts |
| Auth requests per access source | 30+ requests in 60-second sliding window | Transition matching traffic class to defined challenge or throttling policy |
| Challenge result validity | Max 120 seconds | Valid for one password check in matching context only |
| Pre-authentication state lifetime | Max 5 minutes | Incomplete MFA yields no session |
| Alert delivery latency | Max 60 seconds from detector meeting conditions | Alert on-call operations tier |

Also define when elevated defense states step down. In this example, per-identifier signals clear once no failures remain inside the 15-minute window; successful sign-in does not erase historical events. An enrolled strong method may follow its own policy branch rather than solving password challenges merely because others generated failures.

Per-identifier thresholds elevate verification rather than signaling account lockouts. Resource caps still apply so challenge solvers cannot consume unbounded verification capacity.

Per-source policies must account for shared networks. Never default to blocking entire NATs due to a few problematic requests; chosen actions should be tested with representative legitimate user groups.

### 11.2. A fully written requirement

**ID:** CS-EXAMPLE-01  
**Source risk:** R-01 — Attacker uses leaked password to obtain a session.  
**Scope:** Password sign-in on web and mobile across all supported instances.

**Mandatory statement:**

> Upon successful password verification, the service may only create a pre-authentication state with a maximum lifetime of 5 minutes. This state permits only completing or cancelling the authentication flow per design. Only once an enrolled second factor is successfully verified while still bound to the same flow may the service issue an account-access session. MFA provider errors or timeouts must never spawn a password-only session-issuance branch.

**Acceptance criteria:**

- Correct password without a second factor receives no account-access session.
- Pre-authentication state cannot call data APIs or alter security configurations.
- Expired state is rejected even if the client replays an old request.
- Evidence from one flow cannot complete another flow.
- Replayed factor submissions are rejected per method mechanics.
- Dependency failures do not alter session-issuance conditions.
- Events reflect the exact stage without containing authentication secrets.

**Evidence:** integration tests across session-issuing paths, policy checks at session issuance, and MFA provider failure test results.

### 11.3. Traceability table of risks, requirements, and architecture

| Risk | Related requirements | Enforcement points | Evidence |
|---|---|---|---|
| R-01: using leaked passwords for sessions | CS-MFA-01, CS-EXAMPLE-01 | Auth service and session issuer | Correct password missing MFA receives no session |
| R-02: distributing sources to bypass limits | CS-RATE-01, CS-DIST-01 | Per-identifier and per-source limiters | Concurrent attempts across instances and simulated sources |
| R-03: locking out account owners | CS-LOCK-01, CS-ACCESS-01 | Defense state machine and alternate auth paths | Targeted legitimate users retain controlled access options |
| R-04: legacy path bypassing policy | CS-SURFACE-01 | All session or token issuance points | Inventory and coverage tests across supported paths |
| R-05: causing MFA approval fatigue | CS-MFA-02 | Supplemental factor prompt issuer | Prompt issuance and code attempt limits enforced |
| R-06: using recovery to bypass MFA | CS-RECOVERY-01, CS-ENROLL-01 | Recovery, factor enrollment, and replacement | Password alone insufficient to swap factors; token reuse rejected |
| R-07: risk service error creating bypass | CS-DEGRADE-01 | Degraded-mode policy and session issuer | Failure tests per dependency preserving mandatory factors |
| R-08: hijacking active sessions post-remediation | CS-SESSION-01 | Session store, revoker, token-checking APIs | Scoped tokens rejected within chosen deadline |
| R-09: leaking secrets via defense data | CS-AUDIT-01 | Log producer, event collector, observability store | Schema review, read permissions, and secret-free event samples |

One risk may need multiple requirements, and one requirement may address multiple risks. The table aids traceability; it does not replace detailed acceptance criteria.

## 12. Designing verification right when writing requirements

The scenarios below target test environments and team-controlled accounts. Use synthetic credentials to simulate leaked passwords; real user password data is never needed to validate mechanisms.

### 12.1. Critical test matrix

| Scenario | Observable outcome |
|---|---|
| Legitimate user completes all factors | Session with right permissions and complete events |
| Right password missing mandatory factor | No account-access session; only pre-auth state if permitted |
| Multiple sources targeting one identifier | Shared counters and per-identifier actions take effect |
| One source probing many identifiers | Per-source signals and campaign links recorded |
| Traffic with many right passwords but abandoned MFA | Does not rely solely on password errors; staged signals present |
| Requests distributed across instances | Limits do not multiply beyond specified error margin |
| Requests arriving near time-window boundaries | Outcome matches chosen algorithm and counting method |
| One valid sign-in amid suspect requests | Does not arbitrarily wipe source or campaign history |
| Using another alias of the same account | Defense scope applies consistently per identity rules |
| Two tenants sharing a sign-in identifier | Does not mistakenly merge per-account counters across tenants |
| NAT network with many legitimate sign-ins | Meets representative group's availability criteria; avoids non-compliant mass lockout |
| Reusing or transferring challenge results across flows | Rejected; does not bypass MFA |
| Flooding MFA prompts or recovery codes | Dedicated limits hold; no unbounded notifications |
| Quota store or risk service unresponsive | Bounded degraded mode preserves mandatory factors |
| Client self-sets network source headers | Does not alter trusted source outside proxy configuration |
| Calling data APIs with pre-auth state | Rejected at every protected API |
| Recovering with expired or used token | Rejected; alters neither password nor factors |
| Revoking sessions of confirmed compromised account | Access points reject within specified deadline |
| Inputs containing sensitive data and log-spoofing chars | Logs keep structure without passwords or tokens |

For denied attempts, check side effects. Returning an error after issuing a token, sending an MFA prompt, or altering an authentication factor still violates requirements.

### 12.2. Scenario-based criteria

```gherkin
Feature: Do not issue sessions based solely on leaked passwords

  Scenario: Right password without completing MFA
    Given test account U has a second factor enrolled
    And policy mandates MFA for password sign-in
    When a request supplies U's exact password
    And provides no valid second-factor evidence
    Then the system issues no account-access session
    And the pre-authentication state cannot read U's data
    And events reflect the exact authentication stage
    And events contain neither passwords nor tokens
```

Another scenario should test identical conditions when the MFA provider times out. If the outcome flips to a successful sign-in, the degraded mode broke the requirement.

### 12.3. Verifying counters and concurrency

Tests sending sequentially to one instance routinely miss critical gaps. Plans must:

1. Create test identifiers and confirm initial counter values.
2. Distribute concurrent requests across instances sharing the same quota scope.
3. Reconcile admitted requests, password-verified requests, and elevated-verification triggers.
4. Check margins against allowed overshoot if the design permits bounded drift.
5. Test varying instance counts or counter-store disconnections.
6. Confirm TTLs and counter recovery do not reopen budgets against policy.

Clocks, time windows, and event ordering must be clear enough for reproducible runs. Saying "the counter store supports atomic operations" does not prove the entire check-then-update flow was implemented atomically.

### 12.4. Measuring impact on legitimate users

Use representative legitimate access groups: shared networks, new devices, users needing accessibility options, web, mobile, and tenants of varying sizes.

Specifications should state:

- Start and end milestones for measuring sign-in time.
- Which portion is system processing time vs. user interaction time.
- Completion rates among groups holding valid credentials and factors.
- Challenge rates, false-denial rates, and support usage.
- How labels or feedback are collected to tell which decisions caused friction.
- Which segments require separate inspection and which thresholds trigger tuning.

Never conclude zero false positives merely because no support tickets arrived. Affected users may simply give up without reporting.

## 13. Policy rollout and change management

Anti-abuse rules may change frequently, yet still need governance as part of security design.

A suitable workflow:

1. **Establish baseline:** gather needed metrics with clear data limits.
2. **Observe shadow decisions:** log how new policies would act without enforcing new actions yet, when consistent with current risk.
3. **Scoped rollout:** pick target groups, observation duration, and accountable owners.
4. **Compare security and availability:** inspect abuse signals, legitimate completion rates, and resource costs together.
5. **Expand or tune:** based on agreed criteria.
6. **Preserve versions and evidence:** ensure past decisions remain explainable.

Shadow mode for a new rule is never an excuse to turn off existing mandatory authentication factors. When rolling back, specify exactly which config sections revert; never accidentally drop MFA or session controls too.

Changes that should trigger re-evaluation include:

- Adding sign-in paths or identity providers.
- Onboarding tenants with distinct usage patterns.
- Changing load balancing, expanding regions, or scaling instances.
- Changing MFA methods, challenges, or recovery.
- Altering identifier semantics, aliases, or tenant boundaries.
- New campaigns bypassing thresholds or impacting legitimate users.
- Incidents collecting defense data beyond initial purposes.

## 14. Common mistakes

| Mistake | Consequence | Requirement fix |
|---|---|---|
| Limiting only by IP | Misses distributed traffic and harms NATs | Combine identifier, source, and shared budgets |
| Counting only wrong passwords | Misses reused correct passwords | Track entire flow and enforce strong auth policies |
| Permanent lockout after a few errors | Creates denial-of-access tool | Specify escalating actions, durations, and valid verification paths |
| Treating CAPTCHA solve as auth success | Bots bypassing challenges can seize accounts | Challenges only unlock the next step and never replace MFA |
| Each instance holds full quota independently | Scaling out inflates budgets unexpectedly | Define scope and overshoot margins of shared quotas |
| Fail open when risk service errors | Creates bypass precisely when system weakens | Establish approved, tested degraded policies |
| Using password to remove or add MFA | Leaked password suffices to hijack account | Protect factor enrollment, changes, and recovery |
| Notifying on every attempt | Causes spam and approval fatigue | Rate-limit alerts and aggregate related events |
| Logging raw sign-in requests | Exposes passwords, OTPs, or tokens | Use event schemas with allowlisted fields |
| Changing passwords without considering sessions | Attackers keep using issued sessions | Add session revocation policies and verify enforcement |
| Using denial counts as true-positive rate | Misjudges effectiveness and false positives | Define measurement sets, denominators, and reliable labels |

## 15. Applied exercise

A mobile app adds a new sign-in API. This API calls the password-verification service directly, while the web UI passes through a risk-evaluation layer. The system locks accounts for 24 hours after 5 failures, with counters stored per instance. The "lost MFA" flow allows factor re-enrollment after entering the right password and receiving an email.

Perform the following:

1. List assets and session-issuance paths to bring into scope.
2. Write four threat scenarios, covering leaked right passwords, account-lockout abuse, shared-quota bypass, and factor recovery.
3. For each scenario, write a requirement with scope, mandatory behavior, error conditions, and verification method.
4. Propose mitigations for legitimate users targeted by others.
5. Select needed events and metrics without logging authentication secrets.
6. State evidence required before permitting the new API to serve users.

Self-check hints:

- The new API must enforce policies at session issuance, not merely match web UI messaging.
- Assess whether recovery email carries enough assurance and is truly independent of the leaked password.
- Per-instance counters do not satisfy a declared shared quota without a partitioning scheme.
- A 24-hour lockout triggered by external requests carries availability impacts needing assessment.
- A correct initial password must never automatically grant rights to alter account protection factors.

## 16. Specification self-check list

Before considering defense requirements sufficiently clear, confirm:

- Have right-password reuse scenarios been described, rather than only repeated failures?
- Have all session, token, factor-enrollment, and recovery paths been inventoried?
- Does each quota clearly specify entity, timing algorithm, distributed scope, and action?
- Are password checking, MFA completion, and session issuance clearly separated?
- Are challenges, MFA prompts, and accessibility alternatives controlled?
- Are indefinite external account lockouts prevented?
- Is behavior specified when quota stores, risk services, and MFA providers fail?
- Does logging support investigation while bounding sensitive data?
- Is there a way to measure legitimate-user impact rather than merely counting denials?
- Is every requirement tied to enforcement points, acceptance criteria, and evidence?

Credential stuffing defense must maintain a consistent chain from **reused-password risk → authentication policy → anti-automation controls → account lifecycle protection → operational and test evidence**. When this chain is clear, teams can swap thresholds or technologies while knowing precisely which security properties must remain intact.
