# Account lockout rate

## 1. What does this metric help observe?

Account lockout is when a system temporarily or conditionally prevents an account from continuing to authenticate, typically after failed authentication attempts reach a policy threshold. In IAM observability, **account lockout rate** helps answer: among accounts with authentication activity, how many accounts were newly locked during the period under review?

This metric sits at the intersection of security and accessibility. A spike in lockouts may indicate password-guessing protections are working, or it may reflect legitimate users being blocked by stale credentials, buggy applications, or overly sensitive policies. Therefore, one cannot conclude the system is safer just because lockouts increased, nor that the experience is better just because the lockout rate fell.

For example, after a password change, a mail app on a mobile phone keeps sending the old password. The account gets locked repeatedly even though the account owner enters the correct password in the browser. Looking only at failed login counts, operations might mistake this for an attack; linking password-change timing, source application, and lockouts makes the cause clearer.

In this lesson, event names, formulas, and alert thresholds form an illustrative design. When applying them to a real IdP or directory, map them to the semantics of the product in use.

## 2. Identifying lockout events accurately

### 2.1. Distinguishing state transitions from rejected requests

An account permitted to authenticate transitioning into a locked state is **one lockout onset**. Subsequent requests rejected because the account is still locked do not create additional lockout onsets.

```text
09:00:00  Authentication failed, threshold not reached
09:00:05  Authentication failed, threshold reached → lockout L1 starts
09:00:10  Request rejected due to active lockout L1
09:00:20  Request rejected due to active lockout L1
09:15:05  Lockout L1 expires
09:30:00  New failure streak reaches threshold → lockout L2 starts
```

The sequence above has two lockout episodes, one affected account, and two requests rejected because a lockout was active. Those three quantities answer three different questions.

In a multi-node system, the component that changes account state should emit the lockout-onset event after successfully updating state. If each node independently infers the event from login error codes, the same lockout episode can be counted multiple times. Logs forwarded across multiple systems must also be deduplicated by `event_id`; a `lockout_episode_id` can also be used to correlate events belonging to the same lockout episode.

### 2.2. Do not lump every form of access block into lockout

| Phenomenon | How to handle in metric design |
|---|---|
| Account locked for hitting failed authentication threshold | Count in failed-authentication lockout metrics |
| One authenticator disabled while the account still has other sign-in methods | Record separately by authenticator scope; do not default to whole-account lockout |
| IP or device rate-limited | Track throttling separately; insufficient to conclude account is locked |
| Employee offboarded and account disabled | Track identity lifecycle events separately |
| Administrator locks account during incident response | Classify as administrative or incident-response lockout |
| Login fails due to wrong password while account can still retry | Count as authentication failure, not yet lockout |
| Application returns an error without knowing state at the IdP | Mark cause unknown; do not infer lockout |

Especially in SSO, relying applications may receive only a generic error. The observation source for lockout state usually must come from the authoritative IdP or directory rather than guessing from HTTP 401 at the application.

## 3. Choosing formulas and denominators

### 3.1. New account lockout rate

For time window `W`, define:

- `A(W)`: set of identified accounts, within the measured policy scope, having at least one authentication attempt during `W`.
- `L(W)`: set of accounts in `A(W)` having at least one lockout-onset event of the measured type during `W`.

```text
New account lockout rate (%) = |L(W)| / |A(W)| × 100
```

Each account is counted only once in each set, regardless of how many logins or lockout episodes occurred. If an account was already locked prior to the window and did not incur a new lockout onset, it does not belong in `L(W)`. If that account attempted authentication during the window, it may still belong in `A(W)` per the definition above.

Scope must align between numerator and denominator: same tenant, environment, account group, authentication method, and policy type. For instance, when measuring lockouts from human password attempts, do not include workload token refreshes in the denominator.

Non-existent usernames are not identified accounts. Track those attempts with a separate metric for unknown identities or account enumeration. Putting millions of bogus usernames into the denominator will make the lockout rate look lower without reflecting real user accessibility.

If `|A(W)| = 0`, the rate is undefined and should display `N/A`. Do not turn inactivity or missing data into a seemingly normal 0% result.

### 3.2. Supporting metrics

| Metric | Formula or meaning | Question answered |
|---|---|---|
| New account lockout rate | Unique newly locked accounts / unique accounts attempting auth | How wide is the user impact? |
| Lockout episodes per 1,000 auth attempts | Lockout-onset events / auth attempts × 1,000 | How frequent are lockouts relative to traffic? |
| Requests rejected due to active lockout (%) | Attempts rejected due to active lockout / total auth attempts × 100 | How much traffic is lockout blocking? |
| Currently locked accounts | Number of accounts in locked state at observation time | How many accounts remain affected right now? |
| Repeat lockout account ratio | Accounts with >= 2 episodes / accounts with >= 1 episode in window | Is there a group of accounts whose root cause remains unresolved? |
| Lockout duration | Interval from lockout start to unlock or expiration | How long are users blocked? |

For lockout duration, unfinished episodes must be shown separately by count and current lockout age. Reporting only the median or percentiles of unlocked episodes can miss the accounts stuck longest.

### 3.3. Calculation example

In one hour, the system records the following hypothetical figures, all within the password-authenticated human user group:

| Quantity | Value |
|---|---:|
| Total authentication attempts | 6,000 |
| Unique accounts attempting auth | 1,000 |
| Deduplicated lockout-onset events | 18 |
| Unique newly locked accounts | 12 |
| Attempts rejected due to active lockout | 240 |

Results:

```text
New account lockout rate = 12 / 1,000 × 100 = 1.2%
Lockout episodes per 1,000 attempts = 18 / 6,000 × 1,000 = 3
Lockout-rejected request rate = 240 / 6,000 × 100 = 4%
```

One cannot use 18 lockout episodes to conclude 18 users were affected. Nor can one infer 240 locked accounts from 240 rejections. The distinction between events, requests, and accounts is core to reading this metric.

When aggregating from hourly to daily, recompute the unique account sets for the whole day. An account appearing in multiple hours is still one account in the daily statistic. Do not sum hourly unique counts or average hourly percentages as a substitute.

## 4. Collecting sufficient data to explain fluctuations

### 4.1. Illustrative event

```json
{
  "event_id": "evt-demo-1842",
  "event_type": "account_lockout_started",
  "occurred_at": "2026-10-12T02:15:00Z",
  "tenant_id": "tenant-demo",
  "subject_key": "subject-pseudo-81",
  "account_type": "human",
  "auth_method": "password",
  "lock_scope": "account",
  "lockout_episode_id": "lock-demo-67",
  "reason": "failed_attempt_threshold",
  "policy_version": "password-policy-v7",
  "source_system": "primary-idp",
  "client_class": "legacy-mail-client",
  "environment": "production"
}
```

This is an example schema, not mandatory field names for an IAM product. `subject_key` should be stable within the scope needed for correlation without necessarily being a directly readable email or username. Identifier keys should be scoped with `tenant_id` to avoid mixing two accounts across two tenants.

Do not log passwords, OTPs, access tokens, refresh tokens, or session cookies in events. User-identifying information, IPs, and device data must be restricted in access, retention, and purpose. Pseudonymous identifiers can still link behaviors, so they must not be treated as completely anonymous data.

### 4.2. Computation pipeline

```text
Events from IdP / directory and auth-attempt events
    → normalize timestamp, event type, and lock scope
    → deduplicate duplicate event copies
    → determine eligible account set in window
    → count unique accounts and lockout episodes
    → export aggregate dashboard, retain detailed logs for investigation
```

Use occurrence time to bucket windows while monitoring ingestion latency. A batch of old logs arriving together can create fake spikes if all are grouped by ingestion time. Dashboards should indicate when figures are provisional due to late-arriving data.

If a lockout event has no matching account in the authentication-attempt set for the same window, check for log-source differences, window boundaries, or scope definitions. Do not silently drop them to make the ratio look valid. Out-of-cohort lockout events can be reported separately to surface data-quality issues.

Aggregate metrics should use classification dimensions with bounded value sets, such as environment, authentication method, client class, or policy version. Do not put `subject_key`, email, IP, or `event_id` as labels on time series. Unique-account counting should happen in event processing or an analytical store, exporting only aggregated results.

## 5. Designing dashboards and alerts

### 5.1. Perspectives to place side by side

A useful dashboard should show new lockout rate alongside locked account count, denominator, lockout episodes, and currently locked accounts. Beside them, place authentication failure rate, authentication success rate, lockout-rejected requests, and log completeness.

It should be possible to slice by IdP, environment, account type, client group, authentication method, and policy version. In multi-tenant systems, per-tenant views must follow viewer permissions; an aggregate dashboard must not leak another tenant's activity.

Do not merge human users, administrative accounts, and workload identities into a single line. Locking an emergency admin account carries different operational meaning than a regular user mistyping a password; locking a shared service account can disrupt many jobs while increasing the affected account count by only one.

### 5.2. Combining rate, count, and duration

No single percentage threshold fits every system. Build baselines by traffic, time of day, user group, and active policy. The example below only illustrates the structure of an alert condition:

```text
Sliding window: 15 minutes
Rate condition: newly locked accounts / accounts attempting auth > 2%
Count condition: at least 20 newly locked accounts
Persistence condition: condition holds continuously for 10 minutes
Data condition: event source and denominator confirmed active
```

The count threshold suppresses alerts from tiny groups: one locked account out of two active accounts produces a 50% rate, but its impact differs from 500 locked accounts out of 10,000. For privileged identities or critical accounts, maintain separate alerts tailored to impact rather than waiting for the example's 20-account threshold.

Log loss is a condition requiring an independent alert. Do not let a data-quality condition silence a dashboard or display 0% when the system is actually no longer observable.

## 6. Reading signals and addressing root causes

| Observed pattern | Hypothesis to check | Further evidence |
|---|---|---|
| Many accounts locked close together, consecutive failures | Password guessing, credential stuffing, or widespread client bug | Source distribution, client type, target identities, failure pattern, and policy logs |
| A few accounts with many repeated lockouts | Stale credentials in an app or scheduled job | Error periodicity, password change time, app configuration, and account owner |
| Lockouts rise right after policy deployment | New threshold or misconfiguration increasing lockouts | Policy version, deployment time, affected group |
| Rate rises while locked account count is nearly flat | Shrinking denominator, traffic shift, or missing logs | Absolute active accounts, event source completeness |
| Rate drops while authentication failures stay high | Policy changed, lockout logs missing, or threshold-evading attack | Lockout config, log pipeline, and per-account failure distribution |

These rows are investigative hypotheses, not rules for declaring an attack. One IP address can represent many users behind NAT; one attacker can also use many IPs. Source information is only one piece of evidence.

A practical handling sequence:

1. Verify the spike is real: check deduplication, log latency, denominator, and schema changes.
2. Assess impact: newly locked accounts, still-locked accounts, privileged groups, and dependent services.
3. Correlate recent changes: lockout policy, password rotation, client deployments, or IdP changes.
4. Investigate by account and event source in tools with appropriate access; contact owners when needed.
5. Apply cause-specific remediation under approved procedures: fix stale credentials, address buggy clients, restrict sources with evidence of abuse, or revert bad config.
6. Monitor post-remediation: new lockout rate, repeat lockouts, recovery time, and valid user sign-ins.

Do not automatically bulk-unlock accounts just because a rate crossed a threshold. If the cause is an ongoing attack, doing so can reopen credential-guessing opportunities and cause accounts to lock again. Conversely, lowering policy sensitivity just to make the dashboard look better does not address the root cause.

OWASP notes that lockout mechanisms can be abused to cause denial of service to users and that design needs to balance protection with usability. When investigating, examine the impact of the lockout mechanism itself rather than assuming every lockout is a good outcome. [OWASP Authentication Cheat Sheet — Account Lockout](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#account-lockout).

Rate limiting and whole-account lockout are also not the same mechanism. When referencing authentication guidance, read the scope carefully: for example, NIST SP 800-63B-4 describes limiting failed attempts for an authenticator on an account, without providing a universal formula for an account lockout rate dashboard. Do not extrapolate an authentication attempt limit into a percentage alert threshold. [NIST SP 800-63B-4 — Rate Limiting](https://pages.nist.gov/800-63-4/sp800-63b.html#rate-limiting).

## 7. Self-check questions

**There are 50 lockout events and 10,000 authentication attempts. Is the locked-user rate 0.5%?**

Insufficient data. That division compares event counts to attempt counts, not unique accounts to unique active accounts. To know the proportion of affected accounts, you must define the two corresponding account sets.

**An account was locked yesterday, sends 100 requests today, and all are rejected. Were there 100 new lockout episodes today?**

No. Those are 100 rejections due to an active lockout. If there was no new transition into a locked state today, the account is not in today's new-lockout numerator; it still appears in currently locked account stats and may appear in the denominator of accounts attempting authentication.

**Does a 0% new lockout rate prove the system is not under attack?**

No. Actors may make few attempts per account, use valid credentials, or attack via another path. Before interpreting 0%, also verify that the denominator has activity and the lockout log source is complete.

**What makes account lockout rate an actionable metric?**

A consistent definition of lock scope, lockout-onset events, and denominator; deduplicated data; the ability to slice affected groups; and a workflow to correlate attacks, application bugs, and policy changes. When those elements are clear, the metric helps IAM teams protect accounts while restoring legitimate access on solid evidence.
