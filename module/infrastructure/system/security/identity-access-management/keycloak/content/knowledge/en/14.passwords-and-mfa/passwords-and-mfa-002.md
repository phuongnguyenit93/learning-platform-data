# Brute-force detection and account lockout trade-offs

Keycloak's brute-force detection slows down or blocks repeated failed authentication attempts. This mechanism helps reduce the number of times an attacker can guess a password, OTP, or recovery code. However, if merely knowing a username allows someone to lock out an account, the protection mechanism itself can become a tool for denial of service against legitimate users.

Therefore, good configuration does not ask only "lock after how many failures," but also balances credential-guessing resistance, impact on genuine logins, recoverability, and operational capacity. This lesson presents Keycloak's processing model, how to interpret its parameters, and how to test the policy in a centralized identity platform.

## 1. Learning objectives

After this lesson, learners can:

- Distinguish brute force, password spraying, and credential stuffing.
- Interpret failure counting, wait duration, and counter reset parameters.
- Compare temporary lockout, permanent lockout, and combined mode.
- Identify the risk of attackers intentionally locking out other people's accounts.
- Inspect status and handle unlocking using appropriate administrative tools.
- Design layered defenses, observability, and testing for multiple clients or multiple nodes.

Examples use general administrative configuration and HTTP, independent of Java, Spring, or application frameworks.

## 2. Attack types to distinguish

| Type | Behavior pattern | Limit of per-account lockout |
| --- | --- | --- |
| Targeted brute force | Trying many credentials against one user | Per-user counter easily detects this pattern |
| Password spraying | Trying very few common passwords across many users | Each individual user may stay below threshold |
| Credential stuffing | Trying leaked account/password pairs | A valid pair can succeed immediately without many failures |
| OTP guessing | Trying many codes after knowing or bypassing the first factor | Requires failure controls on the secondary factor |
| Intentional account lockout | Deliberately entering wrong credentials for a target user | Can trigger lockout without knowing the valid password |

A per-user counter is a necessary layer of defense for appropriate patterns, but it does not by itself solve every form of login abuse.

## 3. Where does Keycloak protect?

In the Admin Console, the configuration is typically located at:

```text
Realm settings → Security defenses → Brute force detection
```

Check the right realm and version. Current documentation notes that brute-force detection is disabled by default along with the corresponding lockout modes. Do not assume a realm is protected merely because the configuration screen exists.

Keycloak applies this mechanism to guessable methods such as passwords, OTP, and recovery codes depending on version capabilities. Do not treat it as a general network-blocking layer for all requests or every authentication method. [Keycloak documentation on brute force attacks](https://www.keycloak.org/docs/latest/server_admin/index.html#_brute_force_attacks).

### 3.1. Centralized scope affects multiple applications

One user in the same realm can log in through multiple clients. The user's protection state in Keycloak can affect authentication across those applications, not only the page where wrong input was just submitted.

Consequently, a legacy application automatically resending stale credentials can cause a user to encounter errors when logging into another application. When diagnosing, check the client and authentication path causing failures, not just the application where the user reports the error.

### 3.2. Authentication lockout differs from revoking all access

Do not assume a brute-force lockout automatically terminates all SSO sessions, cancels all refresh tokens, or causes all JWT access tokens to be rejected immediately by APIs.

If the goal is to handle a compromised account, inspect session state, tokens, upstream IdPs, and credentials separately. Brute-force detection does not replace an access revocation procedure.

## 4. Three lockout modes and key trade-offs

### 4.1. Temporary lockout

The user is restricted from authenticating for a wait period. After that period, the system can allow another attempt if no other lockout condition applies.

The advantage is that users can self-recover after accidental mistyping. The downside is that an attacker can keep triggering wait windows, and lockout alone does not prove the account is safe.

### 4.2. Permanent lockout

"Permanent" here means it does not expire automatically like a normal wait window; appropriate administrative action is required to allow the account to operate again.

This stops guessing chains until someone intervenes, but increases intentional denial-of-service risk and support overhead. A predictable username can become a target for lockout right before a critical moment.

### 4.3. Permanent lockout after a number of temporary lockouts

Combined mode applies temporary lockouts first and can escalate to permanent lockout based on configured counters and thresholds.

Do not treat one temporary lockout as equivalent to one failed attempt. Lockout counters and failure counters serve different roles; quick-login protection, successful logins, and reset windows can also interact depending on the version's algorithm.

| Mode | User self-recovery | Intentional lockout risk | Operational requirement |
| --- | --- | --- | --- |
| Temporary | Yes after appropriate wait window | Still exists; can be repeated | Monitor and address sources of continuous failures |
| Permanent | Usually requires admin action | High if username is known and threshold is easy to hit | Verification and unlock workflow ready |
| Combined | Yes in early stage | Increases when escalating to permanent lockout | Clear understanding of counters and escalation thresholds |

No single mode fits all audiences. Public learner portals, internal staff accounts, and administrator accounts have different usage patterns and support capacities.

## 5. Parameters to understand by group

| Parameter | Role |
| --- | --- |
| Max Login Failures | Failure threshold used in lockout decisions or wait calculation |
| Strategy to increase wait time | How wait time grows, such as By multiples or Linear |
| Wait Increment | Unit of added wait time under the strategy |
| Max Wait | Ceiling on temporary lockout wait applied under the corresponding mechanism |
| Failure Reset Time | Window without corresponding failures for the counter to reset per the algorithm |
| Quick Login Check Milliseconds | Time interval used to detect failures occurring too closely together |
| Minimum Quick Login Wait | Minimum wait applied by the quick-login mechanism |
| Maximum temporary Lockouts | Parameter escalating from temporary to permanent lockout in combined mode |
| Maximum Secondary Authentication Failures | Separate threshold for secondary-factor failures when supported and enabled |

Do not copy numbers from an old screenshot without checking units. Milliseconds, seconds, minutes, and hours differ dramatically. Parameter names, defaults, and fields shown per mode can vary across versions.

### 5.1. Failure Reset Time is not a fixed cleanup schedule

Do not interpret this parameter as "every hour on the hour, every user's errors are cleared." The algorithm documentation describes checking the time between the current failure and the previous failure to reset the counter in corresponding modes.

If repeated failures occur, actual recovery timing may differ from what an operator predicts from a fixed schedule.

### 5.2. Max Wait and Failure Reset Time must coordinate

If the counter resets too early relative to the intended growing wait window, the strategy may never reach expected wait durations. Keycloak documentation recommends that Failure Reset Time be greater than Max Wait for the described algorithm.

Conversely, keeping failure history for too long can let sporadic mistakes accumulate and affect genuine users. Choose values based on usage data and testing, not simply an intuition that "longer is safer."

## 6. How wait time is calculated in an example

Use this number set **only to study the algorithm**, not as a recommended production default:

```text
N = Max Login Failures = 5
W = Wait Increment = 30 seconds
C = Max Wait = 180 seconds
Failure Reset Time = 3600 seconds
```

Let `n` be the failure count currently recorded by the counter. Temporarily ignore quick-login protection and other lockout conditions to compare the two strategies.

### 6.1. By multiples

Base wait time:

```text
wait_base = W × floor(n / N)
wait_effective = min(wait_base, C)
```

Wait time increases as the counter crosses multiples of the threshold.

### 6.2. Linear

Before reaching the threshold, base wait is 0. Once the threshold is reached:

```text
wait_base = W × (1 + n - N)
wait_effective = min(wait_base, C)
```

For this example, the below-threshold case can be written concisely as `max(0, W × (1 + n - N))`.

### 6.3. Comparison

| Recorded `n` | By multiples | Linear |
| --- | --- | --- |
| 1–4 | 0 seconds | 0 seconds |
| 5 | 30 seconds | 30 seconds |
| 6 | 30 seconds | 60 seconds |
| 7 | 30 seconds | 90 seconds |
| 9 | 30 seconds | 150 seconds |
| 10 | 60 seconds | 180 seconds |
| 15 | 90 seconds | 180 seconds |

The table does not mean sending 15 rapid HTTP requests guarantees the counter reaches 15. Keycloak documentation states that failures while the account is temporarily locked do not increment `count` in the same way. To observe rows beyond the threshold, you must consider attempts permitted after the wait expires while the counter has not yet reset.

The formulas, Max Wait capping, and quick-login branch are described in [Keycloak's brute-force detection algorithm](https://www.keycloak.org/docs/latest/server_admin/index.html#_brute_force_attacks).

### 6.4. Quick login can trigger a wait before the main threshold

If failures occur too closely together and the threshold-based wait is not yet positive, the quick-login mechanism can apply Minimum Quick Login Wait.

Therefore, users or test suites may hit a temporary lockout sooner than predicted from Max Login Failures alone. That is why timestamps for every attempt must be recorded rather than only counting button clicks.

## 7. Counter lifecycle is not identical to log line counts

A conceptual model for temporary lockout:

```mermaid
flowchart TD
    A[Receive relevant authentication attempt] --> B{Currently locked?}
    B -->|Yes| C[Reject according to lock state]
    B -->|No| D[Perform appropriate authentication]
    D --> E{Outcome?}
    E -->|Success| F[Update/reset counter per mechanism]
    E -->|Failure| G[Check reset window and increment counter]
    G --> H[Compute wait from strategy and quick-login]
    H --> I{Lockout condition met?}
    I -->|Yes| J[Update lock state]
    I -->|No| K[Allow next attempt per policy]
```

This diagram does not replace the detailed algorithm of each version, especially combined mode and secondary-factor counters.

Key points to keep in mind:

- A request blocked because the account is already locked is not necessarily a fresh password verification attempt.
- A successful login can reset corresponding counters.
- Log events, total counters, and secondary-factor-specific counters are not the same metric.
- A correct password does not prove the user completed full MFA and entered the application.

When multiple authenticators exist in a flow, test what success/failure events each authenticator actually reports to the defense mechanism.

## 8. Protecting OTP and secondary-factor failures

An attacker who already knows the password may focus on guessing OTPs. If operations monitors only total password failures or sees the first step succeed, it may miss that the second factor is being hammered continuously.

Keycloak versions supporting **Maximum Secondary Authentication Failures** provide a dedicated threshold for eligible additional-factor failures, documented for OTP in current documentation. When enabled and exceeded, the account can be permanently locked.

A crucial detail is that this separate mechanism can take effect even when the primary brute-force mode is temporary. Do not promise users that "every lockout clears automatically after Max Wait" if a path to permanent lockout still exists.

Test these scenarios:

```text
Multiple wrong passwords
Correct password followed by multiple wrong OTPs
Successful OTP after a series of failures
Canceling and restarting the authentication flow
User with a secondary method other than OTP
```

Do not assume every authenticator uses the exact same secondary counter. Verify the capabilities and algorithm of your running version. [Keycloak on secondary authentication failures lockout](https://www.keycloak.org/docs/latest/server_admin/index.html#_brute_force_attacks).

## 9. Trade-offs: credential-guessing defense vs. denial of service

### 9.1. Low thresholds reduce guessing but increase impact of honest mistakes

Users can mistype because of:

- Unexpected keyboard layouts or input methods.
- Password managers holding outdated entries.
- An application or device continuing to send a previously changed password.
- OTP clock drift or usage workflow mistakes.
- Users confusing different accounts or realms.

Thresholds that are too low or waits that are too long can turn these mistakes into prolonged inability to work.

### 9.2. Attackers can deliberately lock out accounts

If an account locks solely from failed submissions, an attacker does not need to know the password to cause disruption. With public or predictable usernames, they can target specific users.

Permanent lockout raises recovery costs. Even temporary lockout can have major impact if re-triggered right when the user needs to log in.

Keycloak explicitly notes this denial-of-service risk in its brute-force detection documentation. Add source controls and observability rather than merely lowering per-account thresholds. [Trade-offs described by Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html#_brute_force_attacks).

### 9.3. Password spraying can stay below per-user thresholds

A pattern of few failures across many accounts may not lock any single user. The system needs cross-user, client, network-source, and temporal pattern detection.

### 9.4. Credential stuffing can use valid credentials

Failure counters cannot stop a login using a leaked password that is still valid. Combine password policy, restricting use of breached passwords where supported, MFA/passkeys, and anomalous-login monitoring.

Never state "accounts cannot be compromised" merely because brute-force detection is enabled.

## 10. Defense in depth without creating a new bottleneck

| Layer | Purpose | Risk to avoid |
| --- | --- | --- |
| Keycloak per-user | Limit repeated attempts against an account | Being weaponized to lock targeted users |
| Reverse proxy/API gateway/WAF | Limit load and abusive sources before deep processing | Mistakenly blocking many users sharing NAT/VPN |
| Cross-account detection | Spot spraying, distributed sources, or misbehaving clients | Looking only at single IPs or one isolated threshold |
| MFA/passkeys | Reduce risk that a leaked password leads directly to takeover | Weak flows or recovery creating a bypass path |
| Observability and support | Detect, verify, unlock, and fix root cause | Unconditional auto-unlocking or slow recovery |

### 10.1. Per-IP rate limiting is not enough

A botnet can distribute attempts across many IPs. Conversely, many legitimate users can share a school or corporate IP.

Limiting policies must consider source, target account, client, and total traffic within infrastructure capacity. Do not apply a tight global IP threshold across all login endpoints without testing real NAT patterns.

### 10.2. Identifying the true source address behind a proxy

If Keycloak sees only the reverse proxy's IP, logs and source-based decisions lose meaning. Conversely, trusting arbitrary client-supplied forwarded headers can falsify source data.

Configure trusted proxies and network paths according to your deployment topology. Never treat changing a request header as trustworthy evidence of login origin.

### 10.3. Limiting load before expensive steps

Failed authentication requests still incur processing cost. Edge rate limiting or controls help protect availability; per-account lockout alone does not guarantee the system can withstand attack traffic.

Additional measures such as interactive challenges should be evaluated for integration, accessibility, and UX impact. Do not assume placing a CAPTCHA on one screen protects every authentication endpoint.

## 11. Inspecting lock status and handling unlocks

### 11.1. Do not read only the user's `enabled` field

Temporary lockout due to brute force differs from administrative account disablement. Keycloak versions have changed how temporarily locked users are represented in the user API.

Upgrade documentation states that the Attack Detection endpoint should be used to inspect temporary lock status rather than inferring it solely from `enabled` in UserRepresentation. [Keycloak guidance on reading temporarily locked users](https://www.keycloak.org/docs/latest/upgrading/index.html).

### 11.2. Reading brute-force status

Illustrative request:

```http
GET /admin/realms/training/attack-detection/brute-force/users/USER_ID HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
Accept: application/json
```

`USER_ID` is the user's internal ID in the realm, not their username or email.

The response is a status object; exact fields must be checked against your deployed version. Support tools should display fields accurately according to their meaning regarding failure counts, lock state/timestamp, and failure source if present.

### 11.3. Clearing failure state for a user

Documented API:

```http
DELETE /admin/realms/training/attack-detection/brute-force/users/USER_ID HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
```

Documentation describes this operation as clearing the user's login failures and potentially releasing a temporarily locked user. Do not assume it resolves every disabled state or every inability to log in. [Keycloak Admin REST API, Attack Detection](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

Do not use the endpoint that clears status for all users to handle a single case. The administrative identity must have appropriate permissions and reside in backend/operational tooling—never expose admin tokens to end users.

### 11.4. Unlock workflow must address root cause

1. Identify the exact realm/user and lock status.
2. Distinguish accidental mistyping, a client sending stale credentials, intentional attack, and signs of account compromise.
3. Verify the requester per support procedure.
4. Remediate any ongoing failure source where possible.
5. Clear failure state or restore account status via the appropriate operation.
6. Re-read status and perform a controlled login check.
7. Monitor whether the account locks again.

If an account was disabled for another business reason, do not re-enable it simply upon receiving a "brute-force unlock" request. If credential exposure is suspected, unlocking without handling credentials and related sessions leaves the account unprotected.

## 12. User messaging and avoiding account enumeration

Keycloak documentation notes that the default error message when locked can match an invalid username/password error so lock status is not disclosed externally.

Applications or themes should not inadvertently defeat this goal with a public message such as:

```text
This username exists and has exactly 2 attempts left before lockout.
```

However, legitimate users still need an understandable support path, such as retrying later, using an appropriate recovery flow, or contacting support per policy.

More detailed messaging can be provided in a more reliably verified context. Notification frequency must be controlled so attackers cannot turn a series of failed logins into an email/SMS spam flood against the victim.

## 13. Context-specific policies

Do not copy one set of numbers into every realm just because it worked in another environment.

| Context | Priorities to weigh |
| --- | --- |
| Public learner portal | Self-recovery, defense against intentional lockout, high scale, and mass support |
| Internal employee apps | Identity source integration, shared corporate IPs, legacy clients caching credentials |
| Admin accounts | Restricted access surface, strong methods, monitoring, and controlled recovery paths |
| Organizations with peak periods | Impact of false lockouts right before exams, registration, or critical operations |

When tuning, watch both sides:

```text
Number of guesses restricted and abuse-detection capability
```

and:

```text
Rate of legitimate users blocked, recovery time, support load
```

A configuration under which very few people succeed in logging in does not by itself prove high security effectiveness.

## 14. Multi-node, federation, and upstream IdPs

### 14.1. Consistency across nodes

Test across multiple nodes to verify that failures and lock states are handled consistently under the supported architecture.

Do not rely on sticky sessions as an excuse to skip failover testing. Nor should restarting a node be treated as a standard unlock method; state and storage mechanisms have their own lifecycles.

### 14.2. LDAP or external credential sources

A user may be subject to both Keycloak's lockout policy and an external directory's policy. Clearing a counter in Keycloak does not automatically unlock the account in LDAP/Active Directory or the corresponding source.

Determine where credentials are checked and which layer raises the error. If the two layers have uncoordinated policies, a user may wait out one layer only to remain rejected by the other.

### 14.3. Keycloak as broker

If the password is entered at an upstream IdP, password failure controls reside primarily where that authentication executes. Do not assume every wrong password at upstream increments Keycloak's local counter identically.

Conversely, if Keycloak still runs local OTP after brokering, that step has its own failure mechanism requiring testing. Monitoring should correlate layers appropriately without logging sensitive tokens or credentials.

## 15. Operational metrics and evidence

Useful information groups:

| Group | Examples |
| --- | --- |
| Failures | By realm, client, target user, and appropriate source |
| Lockouts | Temporary lockouts, permanent lockouts, cause, and duration |
| Recovery | Unlock count, handling time, re-lock rate |
| Cross-account patterns | One source targeting many users or many sources targeting one user |
| Real impact | Legitimate users blocked and support ticket volume |

Configure event/log storage appropriately; do not assume every dashboard is prebuilt or every field is logged automatically. Never log passwords, OTPs, recovery codes, cookies, or admin tokens.

An unlock record might look like:

```json
{
  "action": "CLEAR_USER_LOGIN_FAILURES",
  "realm": "training",
  "targetUserId": "USER_ID",
  "reason": "STALE_CREDENTIAL_ON_OLD_DEVICE",
  "performedBy": "support-operator-12",
  "verification": "STATUS_RECHECKED"
}
```

This is a suggested model for operational systems, not a mandatory Keycloak event format.

## 16. Controlled testing

Use only realms and test accounts controlled by the team, with bounded attempt counts. Never probe real production accounts needing availability to discover when lockout triggers.

### 16.1. Test matrix

| Case | What to verify |
| --- | --- |
| A few wrong passwords then correct | Appropriate counter reset behavior |
| Reaching primary strategy threshold | Wait starts at expected point |
| Very closely spaced failures | Quick-login protection may trigger before main threshold |
| Attempting while temporarily locked | Do not confuse blocked requests with fresh credential checks |
| Continuing to fail after wait expires | Wait grows per strategy and respects cap |
| Gap exceeding Failure Reset Time | Counter resets per algorithm |
| Combined mode | Temporary lockout count and escalation timing match deployed version |
| Correct password but repeated wrong OTP | Secondary-factor counter/lockout matches policy |
| One user across two clients | Understand centralized state scope |
| Multiple users sharing an IP | Rate limiting does not cause unacceptable collateral impact |
| One user across multiple nodes | Consistent behavior across node switches/failover |
| Unlocking while failure source still active | Re-lock detected and issue not prematurely closed |
| User federated from external source | Distinguish Keycloak state from upstream state |
| Sessions/tokens issued prior to lockout | Observe actual access policy; do not assume full revocation |

### 16.2. Algorithm lab exercise

1. Record Keycloak version and pre-change configuration.
2. Enable temporary lockout mode in a test realm.
3. Use a small set of numbers with clear units to observe wait times.
4. Space failed attempts enough to distinguish the main strategy from quick login.
5. Record timestamps, reflected failure counts, and status read via Attack Detection.
6. Retry with very short intervals between failures to observe quick-login protection.
7. Clear status for that exact test user, read back, and verify recovery.
8. If testing combined mode or secondary lockout, document permanent lockout conditions and recovery steps.
9. Restore intended configuration after completing the exercise.

Results must capture both credential-guessing restriction and impact on legitimate users. A reliable brute-force detection policy has well-understood thresholds, complementary defense layers, and a recovery workflow that does not become a bypass around protection.