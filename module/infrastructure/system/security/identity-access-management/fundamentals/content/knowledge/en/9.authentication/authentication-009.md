# Account lockout

## 1. What problem does account lockout solve?

Account lockout is a mechanism that temporarily pauses or blocks an authentication path after events such as repeated failed attempts. The usual goal is to reduce online secret-guessing capability. However, if anyone who knows a username can lock that account indefinitely, the protective mechanism becomes a denial-of-service vector against legitimate users.

For example, an application may temporarily block password login after a cluster of wrong attempts within a short span. The user must wait, use another accepted method, or complete recovery per policy. That differs from an organization disabling an account because an employee left.

A sound design must answer: which account or authenticator is being blocked, which attempts are counted, over what interval, for how long, who may unlock it, and when counters reset.

## 2. Distinguishing control layers

| Mechanism | Target affected | Meaning |
|---|---|---|
| Request rate limiting | Source, client, endpoint, traffic slice | Limits how many requests are accepted |
| Login throttling | Authentication attempts | Slows down or reduces secret-checking attempts |
| Temporary lockout | One authentication path or account per policy | Blocks further attempts for a set duration |
| Authenticator disabled | One authenticator or set of authenticators | Cannot be reused until required recovery workflow passes |
| Administrative disable | Administrative status of the account | Account cannot operate even with a valid secret |
| Incident containment | Identity, credential, session, or related systems | Blocks access upon suspected or confirmed compromise |

Layers can work together, but do not share a single `locked=true` flag for everything. If there is only one flag, an “unlock after failed attempts” action might accidentally re-enable an offboarded account.

Similarly, locking new logins does not automatically terminate active sessions. Terminating sessions or revoking tokens requires dedicated mechanisms and policies, never inferred from password counter states.

## 3. Three core parameters and scope

OWASP highlights three key decisions when designing lockout: failure threshold, observation window, and lockout duration. Counters must tie to the account, not solely IP, so changing access sources does not erase attempt tracking. [OWASP Authentication — Account Lockout](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#account-lockout)

### 3.1. Failure threshold

Define exact boundary behavior. With a threshold of 5 in a sample policy, the fifth failure is recorded and triggers cooldown; the next request does not proceed to password checking during that window.

Avoid vague phrasing like “allow 5 tries” without knowing whether the fifth or sixth attempt gets blocked. Under concurrent requests, also specify how in-flight verifications count toward admission capacity.

### 3.2. Observation window

A fixed window divides time into discrete intervals; a sliding window evaluates events relative to the current moment. The two behave differently at minute boundaries.

For example, a user entering three wrong attempts right before a fixed-window boundary and three right after might never hit a threshold of 5 in either bucket. A 10-minute sliding window captures all six close together. Document whichever model is chosen so coding and testing align.

### 3.3. Lockout duration

Duration may be fixed or increase progressively on repeated lockouts. If using progressive backoff, enforce a cap and clear decay/reset rules. Do not let every blocked request push the unlock timestamp further out unintentionally; that lets an attacker keep a user locked out with cheap traffic.

### 3.4. Locking the account or locking the method?

If only the password is targeted, the product may block the password path while still allowing an independent method that satisfies policy. That is not a “bypass” if the alternate method is legitimately enrolled and accepted for the required authentication level.

Conversely, never use a weaker method to bypass controls on a privileged account. Distinguish permitted alternative login methods from recovery or exceptions requiring approval.

## 4. Understanding NIST's consecutive-attempt limits

NIST SP 800-63B-4 specifies consecutive failed-attempt limits per specific authenticator on an account where online guessing protection applies. The general cap of no more than 100 is a ceiling with authenticator-specific exceptions, not a recommendation that every product allow exactly 100 failures. Upon hitting the disablement limit, the authenticator must be rebound via procedure before reuse. [NIST SP 800-63B-4 — Rate Limiting](https://pages.nist.gov/800-63-4/sp800-63b.html#rate-limiting)

A 60-second cooldown and disabling the authenticator at the final threshold are two separate tiers. If cooldown expiration erases all consecutive failure history, the system could allow unlimited guesses across cycles without enforcing the second tier's intent.

Do not equate server-side limits with local PIN failure limits for unlocking an authenticator device. They differ in enforcement point, secret type, and requirements.

This lesson uses a sample policy to explain design, without claiming that merely adopting the example numbers satisfies all NIST guidelines or every organizational requirement.

## 5. An illustrative two-tier counter policy

The Expense application uses passwords and MFA. The team picks the following policy for the password verification path:

| Component | Example decision |
|---|---|
| Scope | Specific account and password authenticator within one identity realm |
| Short-term threshold | 5 failed password verifications in a 10-minute sliding window |
| Initial cooldown | 60 seconds |
| Repeated cooldown within 60 minutes | Next time 5 minutes, then capped at 15 minutes |
| On cooldown expiration | Re-open attempts per policy, start a fresh short-term batch |
| Consecutive counter | Does not auto-clear when cooldown ends |
| Sample consecutive limit | 20 failures disable the password authenticator, requiring valid recovery/re-enrollment |
| Already-blocked request | Does not count as a new password failure and does not extend current cooldown |
| Valid success | Resets relevant counters per defined rules; never re-enables administrative disablement |

All numbers are illustrative choices. Tune them to user population, authenticator type, threat model, and operational realities.

The short-term tier throttles guessing cadence. The consecutive tier caps total guesses absent qualifying success or valid recovery. Once the final threshold is reached, do not use a plain timer to automatically re-enable the authenticator.

“Start a fresh short-term batch” in the example means clearing the failures from the batch that triggered cooldown once cooldown ends. It does not clear `consecutiveFailures`. Lockout events within 60 minutes used to pick backoff are also managed separately.

### 5.1. Illustrative timeline

```text
09:00:00  Wrong password #1
09:00:10  Wrong password #2
09:00:20  Wrong password #3
09:00:30  Wrong password #4
09:00:40  Wrong password #5 -> cooldown until 09:01:40
09:01:00  Request arrives -> blocked, password not checked
09:01:40  Eligible again per policy
           Short-term counter starts fresh batch
           consecutiveFailures remains 5
```

If the user keeps failing, later cooldowns can be longer. If the 20th failure hits the consecutive limit, state transitions to requiring recovery; waiting 15 minutes does not unlock it automatically.

### 5.2. Do not mix failure counts across factors

Wrong password and wrong OTP belong to distinct verifications. When the password succeeds but the OTP fails, record the failure on the right factor rather than incrementing both indiscriminately.

Conversely, do not reset the OTP counter merely because a request just passed the password step. Otherwise, someone who already knows the password can guess OTPs repeatedly by restarting the flow.

In the sample policy, post-login counter resets happen when the required flow completes, keyed to the authenticators actually used and policy assurance rules. Do not treat any arbitrary request in an old session as a “successful login” to reset all counters.

## 6. Keying accurately on targets and login paths

### 6.1. Bind counters to canonical identity

Username, email, and aliases may all point to one account. After valid identifier resolution, those paths must apply the same policy to the same authenticator. If counters use raw client-entered strings, an attacker can swap aliases or casing to create multiple guessing budgets.

An internal key might look like:

```text
identityRealm + accountId + authenticatorRecordId
```

Identifier normalization must follow system rules. Never blindly lowercase every identifier or use global emails to merge accounts across different realms.

For non-existent usernames, still control input abuse and avoid distinguishing accounts in responses. Do not create real account records for every fake string, nor let limiter key cardinality grow unboundedly without resource management.

### 6.2. Cover every endpoint that actually verifies secrets

Web UIs, mobile apps, legacy endpoints, and reauthentication steps may all verify the same password. If one path skips the shared counter, it becomes an alternate guessing path.

Map endpoints to verifiers and state keys. Individual endpoints can have separate rate limits, yet splitting endpoints must not inadvertently grant extra guessing budget against the same secret.

With SSO, verification may live at the IdP rather than the application. The application cannot know about wrong passwords at the IdP unless the protocol emits appropriate events. Identify who owns lockout and which local login paths still exist, rather than building two counters that fail to reflect the same flow.

### 6.3. Do not rely solely on IP

Multiple people may share an IP behind NAT; mobile users change IPs; attackers use many sources. Therefore, source limits must coordinate with identity-scoped state and aggregate signals.

Never blindly trust headers like `X-Forwarded-For` from every client. Behind proxies, extract source info strictly per trusted proxy chain configuration. Wrong source attribution renders limiters and investigative evidence meaningless.

## 7. State management and concurrency

### 7.1. State must stay cleanly separated

Example attempt-control record:

```yaml
identityRealm: workforce-example
accountId: account-0042
authenticatorRecordId: password-17
credentialVersion: 6
consecutiveFailures: 4
recentFailureTimes:
  - '2026-12-01T09:00:00+07:00'
  - '2026-12-01T09:00:10+07:00'
  - '2026-12-01T09:00:20+07:00'
  - '2026-12-01T09:00:30+07:00'
cooldownUntil: null
authenticatorStatus: ACTIVE
stateVersion: 21
```

This is a conceptual schema, not a requirement to store all timestamps in a literal YAML file. Storage structures need bounded size, atomic operations, and appropriate time policies.

Administrative states like `accountStatus=OFFBOARDED` belong to a separate object. A cooldown reset operation must not modify it.

### 7.2. Avoid non-atomic read-then-write patterns

Suppose two nodes both read `failedCount=4`, both verify a wrong password, and both write `failedCount=5`. Two real guesses only counted as one. If multiple requests pass the “not locked” check before incrementing, guesses can exceed the threshold.

Atomic incrementing alone is not enough; coordinate admission and attempt completion. One simple option in the example is allowing at most one in-flight password verification per authenticator at a time. Other requests are delayed or rejected per policy without holding connections open indefinitely.

Do not hold a long database transaction open just waiting for expensive password hashing. Use short-lived permits/reservations and an atomic versioned commit step with handling for failed workers.

Conceptual flow:

```java
LoginResult tryPassword(LoginContext context, char[] candidate) {
    enforceRequestLimits(context);
    AccountRef account = resolveAccountWithinRealm(context);

    AttemptPermit permit = attempts.admitAndReserve(account, context);
    if (!permit.admitted()) {
        return genericRejectedResponse(permit.publicRetryPolicy());
    }

    VerificationResult result = passwordVerifier.verify(
        account, candidate, permit.credentialVersion());

    AttemptDecision decision = attempts.commitVerification(
        permit, result, context);

    if (!decision.mayContinueAuthentication()) {
        return genericRejectedResponse(decision.publicRetryPolicy());
    }

    return continueRequiredAuthentication(account, context, decision);
}
```

Types and methods are design pseudocode, not a complete implementation. `admitAndReserve` must evaluate cooldown, authenticator status, account status, budget, and in-flight slots using an appropriate coordination mechanism.

`commitVerification` must confirm the permit is still valid, matches the credential/state version, and has not been double-processed. If the password was reset, the account offboarded, or policy transitioned while hashing ran, stale results must not grant continuation.

A verifier timeout does not mean wrong password. Indeterminate attempts must be reconciled or handled per clear policy; do not release budget unconditionally to allow unlimited retries. At the same time, do not log user password mistakes merely due to infrastructure faults.

### 7.3. Multiple nodes must see a single effective state

Per-instance in-memory counters allow node switching or restarts to alter budgets. Authoritative state needs suitable multi-node coordination, including consistency and failover behavior.

TTLs help for short-term buckets, but must never cause authenticator disablement or retained consecutive counters to vanish. Stale snapshots and lagging replicas must also not grant verification capacity after another node recorded a lock.

If the attempt-control store fails, do not bypass all controls by default. Predefine temporary denial or a bounded degraded mode evaluated as appropriate; record operational impact and alert.

## 8. Reducing the risk of attackers locking out legitimate users

Lockout must balance anti-guessing with usability. OWASP WSTG places both objectives in evaluating lockout mechanisms. [OWASP WSTG — Weak Lock Out Mechanism](https://wstg.owasp.org/latest/4-Web_Application_Security_Testing/04-Authentication/03-Weak_Lock_Out_Mechanism/)

Helpful design choices:

- Block or throttle abusive sources before they continuously drain budgets across many accounts.
- Use bounded cooldowns that do not extend merely due to already-blocked requests.
- Offer alternative authentication methods or appropriate recovery for account owners.
- Detect many accounts being tried with the same pattern to handle spraying, not just single targets.
- Limit notification and support request flows from being spammed per failed attempt.

These mitigate risk without completely eliminating attacker-induced lockouts. If the system allows publicly trying a known username, evaluate scenarios where an adversary only wants to exhaust budget rather than guess right.

CAPTCHA or device signals can serve as an added layer, not identity proof replacing MFA. Nor is a previously recognized device reason to clear global counters unboundedly.

For administrative accounts, avoid both extremes: zero attempt controls, or locking the sole operational path without recovery. If emergency (break-glass) accounts exist, give them dedicated protection, monitoring, and testing—not a flag bypassing all controls.

## 9. Unlocking and account recovery

### 9.1. Cooldown expiration

In the example, once `cooldownUntil` passes, the system can resume admitting attempts per policy and reset the short-term batch. It does not automatically switch `authenticatorStatus=DISABLED` back to active, nor re-enable an administratively disabled account.

The UI should guide the user on how to proceed without publicly disclosing too much account state to an unauthenticated caller. Detailed info can be shared over a verified channel or context.

### 9.2. Self-service via appropriate evidence

Users can use an alternate method or accepted recovery workflow. Evidence must bind to the exact account, purpose, and expiration. Simply knowing a username and calling `POST /unlock` must not wipe state.

An unverified “forgot password” request is not a failed password attempt and must not automatically lock the account. OWASP warns that locking accounts via forgot-password abuse can be exploited for denial of service. [OWASP Forgot Password — Account Lockout](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-lockout)

Successful reset must clearly define changes to credentials and attempt state of the relevant credential. It must not bypass account offboarding, automatically wipe all MFA factors, or restore all sessions.

### 9.3. Unlocking via support or administration

Handlers need appropriate authorization, strong authentication per policy, exact realm/tenant scope, and a documented reason. Audits must show who unlocked for whom, what was verified, and which state changed.

Clearing a cooldown, resetting an authenticator, and re-enabling an account are three distinct permissions. Never build one “Unlock” button performing all three indiscriminately.

If an account keeps getting locked because an old app sends wrong passwords in the background, repeatedly unlocking will not fix the root cause. Locate the client, stale credential, or automation config generating that traffic.

## 10. Responses, sessions, and operational observability

### 10.1. Avoid leaking accounts via lock status

Messages like “account exists and is locked until 09:30” disclose valid identities. Conversely, overly vague messages across every channel can leave real users unable to recover.

Tailor responses to context trust. On public endpoints, avoid trivial differences between fake usernames, wrong passwords, and cooldowns. Check HTTP status, timing, redirects, and `Retry-After`; that header must not inadvertently become an account-status lookup API.

General waiting guidance can be exposed at an appropriate level, while account-specific details and instructions go through verified channels. Never claim a single generic error string solves every account enumeration channel.

### 10.2. Do not assume the active session is compromised

Many failed password requests can come from an outsider trying to lock out the user. Logging out all valid sessions every time gives attackers another way to disrupt users.

Policy may keep active sessions when only the login path is in cooldown, while requiring reauthentication for sensitive operations. When compromise evidence exists, incident policy may mandate revoking sessions and credentials. The two decisions need separate rationales and enforcement points.

### 10.3. Log proper events and measure side effects

Track separate groups: requests blocked by limiters, failed verifications, new cooldowns, disabled authenticators, recovery unlocks, and infrastructure errors. Never lump everything into “login failed”.

Useful metrics include affected accounts, time legitimate users spent blocked, recovery volume, false-positive rate, access source patterns, and final-limit hits. Reducing successful attacker logins is the goal, yet the volume of legitimate users calling support is also a key design signal.

Logs should include suitable internal identifiers, realm, authenticator reference, reason code, timestamp, policy version, and correlation ID. Never log passwords, OTPs, reset tokens, or session cookies. Security alerts should batch events and rate-limit themselves so they do not become a spam source.

## 11. Designing tests with controllable time

Use lab accounts and a test clock instead of waiting real minutes. For distributed mechanisms, add multi-node tests and state-store failure scenarios. Never test lockouts against real user accounts outside authorized scope.

| ID | Scenario | What must be proven |
|---|---|---|
| LK-01 | 4 failures in window, then 5th failure | 5th failure triggers cooldown at exact threshold |
| LK-02 | Submitting during cooldown | Password is not re-verified; lock duration is not extended |
| LK-03 | Reaching exact cooldown expiration | Defined boundary behavior executes; consecutive counter does not reset |
| LK-04 | Failures straddling a minute boundary | Matches chosen sliding-window model |
| LK-05 | Changing IP while targeting same account | Does not receive a brand-new password budget |
| LK-06 | Switching email/username alias of same account | Shares same policy and attempt state |
| LK-07 | Same username in two different realms | Does not mistakenly lock account in the other realm |
| LK-08 | Concurrent requests across multiple nodes | No lost counts or budget bypass due to races |
| LK-09 | Restart or failover during cooldown | Effective state is not dropped |
| LK-10 | Valid password but repeated wrong OTPs | Restarting password step does not reset OTP budget |
| LK-11 | Reaching sample 20 consecutive failures | Password authenticator disabled; regular timer does not reopen |
| LK-12 | Account offboarded while verification is in flight | Late result does not create an active session |
| LK-13 | Credential reset concurrent with old password check | Old verifier/version does not grant access |
| LK-14 | Malformed request or verifier timeout | Not logged as password mismatch; anti-abuse still holds |
| LK-15 | Only submitting forgot-password request | Does not automatically lock or unlock account |
| LK-16 | Clearing cooldown on administratively disabled account | Administrative disable status remains preserved |
| LK-17 | Comparing fake username and account in cooldown | No trivial response channel leaks state |
| LK-18 | Attempt-control state store temporarily failing | Executes published failure mode with evidence and alert |

For each case, check how many times the verifier actually ran, before/after state, whether a session was created, and audit events. An HTTP error alone does not prove a request was blocked prior to secret checking; nor does a `locked=true` field prove every endpoint enforces it.

This table lists product testing requirements for implementation, not claims that these tests were run inside this Knowledge article.

## 12. Applied exercise

Design lockout for a three-node service supporting password plus TOTP, as well as passkeys as an alternative login method. Define counter scope, reset conditions, cooldowns, final limits, and recovery paths.

Describe handling two concurrent password requests right at the threshold, a wrong OTP after a valid password, and an account being offboarded while verification is unfinished. Add a scenario where an attacker only seeks to lock a known account, along with how to measure impact on legitimate users.

The design must prove it bounds guesses, prevents secondary endpoints or other nodes from granting extra budget, and never turns a technical unlock action into permission to re-enable a disabled identity. Clear policy, separated state, and verification-point evidence form the basis for evaluating a lockout mechanism.
