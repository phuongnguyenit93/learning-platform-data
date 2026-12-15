# Logging, Rate Limiting, and Preventing Lockout Abuse

## 1. Why Must Account Recovery Both Protect and Preserve Accessibility?

A user loses the phone holding their MFA app and opens **Access Recovery**. The system sends a verification code and lets them enroll a new authenticator. This flow is essential; if weakly protected, attackers can use it to **bypass MFA**. If overly rigid, an outsider merely typing wrong codes or spamming code requests against a victim's account leaves the victim **locked out**.

Three goals must be met **simultaneously**:

1. **Audit logging:** enough evidence to know who requested, what happened, which checks ran, and who approved factor changes.
2. **Rate limiting / throttling:** preventing recovery code guessing, code-delivery spam, mass automation, and support abuse.
3. **Anti-lockout / anti-DoS:** preventing **unverified actions by outsiders** from easily locking owners out or forcing repeated recoveries.

This lesson belongs to the **Access Recovery** chapter within module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, aiming to **understand the nature of multi-factor authentication and related factors**. The scope is **general security**, independent of programming languages and product vendors.

> **Guiding principle:** “Stopping code guessers” and “preventing victim lockouts” are not opposites. Limits must target the **right objects**: requests, codes, authenticators, accounts, sources, and support workflows—never equating an **unverified recovery request** with an **administrative account-locking action**.

## 2. Learning Objectives

After this lesson, you can:

- Distinguish **recovery requests**, **identity verification**, **recovery proofs**, **authenticator re-binding**, **account lockout**, and **session revocation**.
- List events to log at each stage and design **secret-free** logs.
- Build multi-layered rate limiting for **sending codes, entering codes, trying recovery codes, swapping contact channels, and helpdesk**.
- Analyze counting failures solely by IP, resetting counters upon new code sends, or frontend-only limits.
- Design bot mitigation that does not hand attackers an indefinite lockout lever.
- Keep responses neutral to mitigate **account enumeration**.
- Distinguish preventing **account takeover** from preventing **denial of service** in recovery features.
- Verify atomicity, expiration, and single-use of recovery tokens/codes.
- Design independent alerts, incident handling, tests, and acceptance criteria.

## 3. Concepts and Boundaries of a Recovery Flow

| Concept | Meaning | Example |
|---|---|---|
| **Account recovery** | Restoring access when users lose control of authenticators needed for desired assurance | Losing both TOTP phone and backup security key |
| **Recovery request** | An initiated recovery proposal | Entering email and clicking “Unable to sign in” |
| **Recovery proof** | Evidence per defined workflow | Saved recovery code, issued code, recovery contact, or identity re-proofing |
| **Rate limit** | Limiting action count within a time window or by state | Sending only a fixed number of codes per account/channel |
| **Throttling / backoff** | Increasing delays or slowing pace when risk rises | Longer waits after repeated failed verifications |
| **Lockout** | Temporarily or permanently blocking an access/action type | Stopping acceptance of one authenticator after exceeding threshold |
| **Audit log** | Event trail for inspection and investigation | Event “recovery code invalid,” omitting the entered code |
| **Authenticator binding** | Attaching a new factor to the exact account post-recovery | Enrolling new passkey and confirming credential |
| **Session revocation** | Revoking use of existing sessions/tokens | Signing out unfamiliar sessions after suspected takeover |

**Not every “forgot password” action is NIST-defined account recovery.** If the user can still authenticate via another authenticator and only swaps passwords, that may be **binding a new authenticator**. Account recovery when lacking needed authenticators carries dedicated evidence and notification mandates.

**Never merge passwords, recovery codes, phone numbers, and recovery contacts** into a single murky “verified” boolean: distinct evidence carries distinct attack surfaces and assurance levels.

## 4. Threat Model by Entry Point

| Abused path | Attacker goal | Potential impact | Control point |
|---|---|---|---|
| **Initiating recovery** | Probe email lists or flood alerts | Account existence leak; harassment | Neutral responses, request limits, anti-bot |
| **Resending codes** | Flood SMS/email or gain extra guessing attempts | Costs money, victim misses real codes | Issuance caps, preserve verification counters |
| **Entering verification codes** | Guess short OTPs or tokens | Seize factor-swap rights | Limits per account + challenge + source; single-use consumption |
| **Trying saved recovery codes** | Brute-force backup codes | MFA bypass | Strong random generation, protected storage, throttling, invalidation |
| **Changing delivery address** | Bind attacker's email/phone | Recover to untrusted channel | Verify authority to change address, verify new channel |
| **Contacting helpdesk** | Impersonate user, ask support to bypass MFA | Unauthorized authenticator binding | Identity proofing, staff RBAC, approvals, audit |
| **Exploiting failure limits** | Deliberately fail codes to lock owner out | Target account DoS | Separate challenge locks from account locks, bounded backoff |
| **Replaying recovery tokens** | Reuse previously succeeded code | Attach multiple rogue devices/sessions | Single-use, atomic state updates |
| **Exploiting old sessions** | Maintain access post-recovery | Retain access despite factor changes | Inventory sessions, refresh/API tokens, revocation policy |

**Two distinct risk classes:** *account takeover* means adversaries seizing control; *account lockout DoS* means adversaries blocking rightful access. An anti-takeover control can cause DoS if applied to the wrong scope.

## 5. Trustworthy Recovery Flow and Where to Log

~~~mermaid
flowchart TD
    A["Receive recovery request"] --> B["Create request ID + log event"]
    B --> C["Rate limit requests and code channels"]
    C --> D{"Allowed to continue?"}
    D -- No --> E["Neutral message / backoff<br/>log reason and state"]
    D -- Yes --> F["Require recovery evidence<br/>per assurance level"]
    F --> G{"Evidence valid, unexpired,<br/>unused, meets rules?"}
    G -- No --> H["Log failure/throttled<br/>limit exact scope"]
    G -- Yes --> I["Verify owner<br/>and factor-binding rights"]
    I --> J["Create pending new authenticator"]
    J --> K{"Proved control<br/>of new factor?"}
    K -- No --> L["Do not activate; log failure"]
    K -- Yes --> M["Atomic activation<br/>revoke affected factors"]
    M --> N["Review sessions/tokens<br/>independent alert and audit"]
~~~

When account compromise is suspected, **isolating/revoking suspicious sessions can occur immediately**, without necessarily waiting for all steps in the diagram to finish.

**Trust boundaries:** browsers submit requests yet **do not confirm identity**; email/SMS vendors merely deliver messages; helpdesk executes authorized steps yet **cannot declare high assurance alone**; verifiers/IdPs decide outcomes after verifying trusted evidence and state.

## 6. Where to Log: Minimum Event Catalog

Investigations require reconstructing the **timeline**, including failures and throttles—not merely logging “reset succeeded.”

| Event | When to log? | Investigation objective |
|---|---|---|
| `recovery.requested` | Syntactically valid request received | Who/what source initiated; spam signs? |
| `recovery.delivery_scheduled` | Decision to send code/alert | Limits exceeded or anomalous channel shifts? |
| `recovery.delivery_failed` | Delivery channel erred | Separate infra bugs from adversary channel interference |
| `recovery.proof_failed` | Code/evidence invalid | Count failures and spot guessing |
| `recovery.throttled` | A limit triggered | Which scope blocked, until when? |
| `recovery.proof_verified` | Evidence passed checks | Which proof category was accepted? |
| `recovery.manual_review` | Escalated to support/extra checks | Who handled, what checked, which decision? |
| `recovery.factor_pending` | Started binding new factor | Which credential pending, right account? |
| `recovery.completed` | Recovery finished | Which new factor active, which old revoked? |
| `recovery.cancelled_or_expired` | Request no longer valid | Did late callbacks/OTPs arrive? |
| `recovery.notification_sent` | Alert dispatched to owner | Which channels received alerts? |
| `recovery.reported_fraud` | Owner disavowed action | Were investigation, isolation, and edit blocks triggered? |
| `recovery.session_review` | Session/token revocation review | Which sessions remain risky post-recovery? |

**Distinguish event levels:** “request submitted,” “code sent,” “proof verified,” and “recovery completed” are **distinct events**. Never log recovery succeeded merely because an SMS provider returned `delivered`.

### Useful Log Fields

A minimal record might include:

~~~text
event_type: recovery.throttled
event_time: 2026-12-01T08:42:00Z   # illustrative only
event_id: evt-...
correlation_id: rec-...
account_ref: pseudonymous-account-reference
actor_type: anonymous_claimant
source_ref: privacy-protected-source-reference
method: issued_code
action: verify
decision: delayed
limit_scope: account_and_recovery_method
retry_after_seconds: 120
policy_version: recovery-policy-v3
~~~

References are **not** recovery tokens or authorization proofs. Illustrative timestamps do not reflect real incidents.

**Prefer structured logs**, synchronized timestamps, consistent event codes, and `correlation_id` linking steps across IdP, apps, notification providers, and support systems. All components must agree **which request ID** is under investigation.

## 7. What Never to Log: Avoid Turning Audits into a Secret Vault

Over-logging can create leaks worse than the recovery feature itself.

**Keep out of logs and analytics systems:**

- OTPs, saved/issued recovery codes, token-bearing recovery links, provisioning QRs, or TOTP/HOTP secrets.
- Passwords, PINs, FIDO2 private keys, API keys, access/refresh tokens, or session cookie values.
- Unnecessary raw ID document/biometric images, call recordings containing sensitive data outside authorized scope.
- Full email/SMS bodies, URLs with token query parameters, `Authorization` headers.
- Secrets inside exception traces, URL logs, reverse proxies, APMs, support chatbots, or screenshots.

**Proper practice:** log **references and outcomes** (`recovery_request_id`, method type, event type, reason code, failure count, timestamp)—never the **proof values** sent or entered.

IPs, email addresses, phone numbers, and device fingerprints can still be **personal data**. Assess purpose, granularity, encryption/pseudonymization, access controls, retention periods, and local laws.

### Defending Against Log Tampering and Injection

Requester inputs like account names can contain newlines or delimiters designed to **inject fake events into logs**. Sanitize and encode inputs, avoiding raw string concatenation into unstructured logs.

Logging systems need restricted read/edit/delete permissions, transport security, tamper detection, retention governance, and alerts on log-source drops. For **sensitive recovery operations**, if minimum audit trails and approvals cannot be guaranteed, **pause completion** rather than swapping factors unlogged.

See [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

## 8. Rate Limiting Must Split by Operation

**Rate limiting** is not a single `attempts` counter shared across every step.

| Limit point | What is counted? | Why is a separate layer needed? |
|---|---|---|
| **Initiate recovery** | Requests per account identifier and source | Stop harassment, enumeration, automated ticket flooding |
| **Send code / email / SMS** | Outbound messages per account, destination, channel | Curb spam, carrier costs, and overload |
| **Enter code for one challenge** | Wrong entries per `challenge_id` | Block guessing a specific code |
| **Account + recovery method** | Total failures across challenges, sessions, IPs | Stop refreshing codes to buy fresh guesses |
| **Source / IP / device / ASN** | Request velocity and bot signals | Supplement distributed abuse detection |
| **Tenant / system** | Total traffic and delivery costs | Protect service capacity against large campaigns |
| **Helpdesk and manual recovery** | Cases/re-issuances per account or staff agent | Block social engineering and support privilege abuse |
| **Change recovery contact** | New email/phone/contact edits in a short window | Curb channel hijacking and recovery-path takeover |

**IP-only limits are merely a secondary layer.** One victim can suffer guesses from hundreds of IPs; conversely, many legitimate users share corporate NATs. Counting strictly by IP is both easy to evade and triggers DoS on valid users.

### State Must Be Shared Across Servers

If each app node keeps local counters, attackers spraying requests across nodes bypass total budgets. Critical counters belong in a **consistent state store** or equivalent; counter increments/checks must handle concurrent requests properly.

Never trust frontend JavaScript, client cookies, or unverified `X-Forwarded-For` headers to enforce primary limits.

## 9. Separating Code-Send Limits from Code-Check Limits

A common bug limits **5 wrong entries per issued code**, yet **every resend resets all counters**. Attackers simply request fresh codes for endless guessing rounds.

Enforce **two independent budgets**:

1. **Issuance/resend budget:** caps outbound messages with inter-send cooldowns; protects recipients and operational costs.
2. **Verification budget:** caps failed guesses per challenge **and** total account/method failures within an appropriate window.

~~~text
Scenario:
  R1: send code M1 -> 4 wrong entries
  Requester clicks "Resend"
  R2: send code M2, M1 revoked per policy

Right:
  - attempt budget on R2 is tracked separately;
  - total account/method failures still retain the 4 failures from R1;
  - code-send budget also increments;
  - revoked M1 cannot be used.
Wrong:
  - issuing M2 wipes all failure history, granting infinite guessing loops.
~~~

For channel-delivered codes like SMS/email, enforce **cryptographic randomness**, **expiration**, **purpose/request binding**, and **single-use**. Consumed recovery codes must never revive simply because a new request opened.

## 10. Multi-Layer Sample Policies and Threshold Selection

Values below are **technical discussion examples only**, not a mandatory standard:

| Layer | Example test config | Response |
|---|---|---|
| Resend code | Max 1/min/destination and 5/hr/account | Return neutral message, delay sending |
| Manual code entry | 10 wrong entries per challenge | Cancel challenge, require controlled flow |
| Total verify failures | 20 failures/hr/account + method | Backoff, bot/source checks, restrict specific method |
| Anomalous source | High rate from IP/device/ASN | Throttle source, detect distributed campaigns |
| High-risk cases | Admin MFA swap, multiple lost factors | Audited/approved manual review |
| Multi-day abuse | Account persistently targeted | Investigate, block sources, protect channels and recovery path |

**Never copy numbers straight into production policy** without testing guessing resistance, delivery latency, users with disabilities, legitimate traffic, channel costs, and intentional-lockout risks. Distinguish **soft backoff thresholds** from **authenticator-disable thresholds** per applicable standards.

### What Does NIST SP 800-63B-4 Say About Consecutive Failures?

When throttling applies for an authenticator type, NIST mandates **no more than 100 consecutive failed authentication attempts with a specific authenticator on an account** before disabling that authenticator, unless specialized rules apply. **100 is a ceiling, not a target recommending letting attackers try 100 times before reacting.** Techniques like increasing delays, bot detection, and risk scoring are encouraged to reduce both guessing odds and intentional-lockout risks.

Saved/issued recovery codes also require **throttling** per NIST guidance. See [NIST SP 800-63B-4, Rate Limiting and Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html).

## 11. Preventing Lockout Abuse: Never Let Attackers Lock Victims Out

This focus differs sharply from ordinary brute-force defense.

**Dangerous design:** simply entering a victim's email and failing 3 codes locks the entire account for 24 hours; each new wrong attempt **extends the lock**. Attackers need zero secrets to keep victims locked out forever.

**Better design:**

- **Never alter account state solely from an unverified reset request.** OWASP stresses not locking accounts or altering credentials before the requester presents a valid token in forgot-password flows.
- **Separate request limits from login limits:** temporarily block one recovery challenge or abusive source without disabling all remaining trusted authenticators.
- **Bounded backoff with recovery paths:** use capped progressive delays; let owners prove control via another factor or verified support channel.
- **Avoid “infinite lock extension”:** never let anonymous failed requests keep pushing unlock times arbitrarily far out.
- **Preserve room for legitimate users:** prioritize requests accompanied by strong proof (e.g., working security key or verified support channel).
- **Block upstream where possible:** defend infra, sending channels, and abusive IPs/bots rather than punishing only the target account.
- **Distinguish fraud from infra glitches:** slow SMS delivery does not mean the user is brute-forcing codes.

**Limits must genuinely stop guessing**; never drop verifier rate limiting just to avoid DoS. Use **multi-layered evaluation** and clear recovery procedures once hard thresholds trip.

## 12. Anti-Enumeration: Public Messages and Equivalent Behavior

A recovery form can accidentally leak account existence:

- `This email is not registered` vs. existing emails getting `Code sent`.
- Real accounts take 2 seconds due to sending email; nonexistent ones reply instantly.
- Only real accounts trigger CAPTCHAs or distinct HTTP status codes.
- An unauthenticated “check recovery status” endpoint exposes authenticator lists.

**Appropriate message template:**

> “If the details match an eligible account, we will send instructions through your registered channel. Please check your contact channel.”

Return equivalent messages for existing/nonexistent accounts and **minimize measurable timing differences**, e.g., dispatching messages asynchronously. Never go so far for uniformity as to blindly email arbitrary non-registered addresses or leak results via side endpoints.

**Note:** anti-enumeration does not mean zero logging. Backends still need to record anomalous requests for rate limiting and investigation, while public responses **never disclose secret state**.

## 13. Recovery Codes and Recovery Channels: Key NIST Points

NIST SP 800-63B-4 distinguishes recovery methods: **saved recovery code**, **issued recovery code**, **recovery contact**, and **repeated identity proofing** under applicable conditions.

| Method | Abuse risk | Controls tied to this lesson |
|---|---|---|
| **Saved recovery code** | Printed/stored code copied or guessed online | Sufficient randomness, protected hash storage, throttling, single-use, revoke post-use |
| **Issued recovery code** | Send spam, SMS/email hijacking, short-OTP guessing | Rate limit sending **and** checking, channel expiry, single-use |
| **Recovery contact** | Impersonating acquaintance, leaks at third party | Verify contacts, manage list, log code-issuance steps |
| **Repeated identity proofing** | Forged IDs/identities or procedural abuse | Review RBAC, audit, match against established identity |

Per NIST SP 800-63B-4, **saved recovery codes** have at least **64 bits of randomness**, are stored suitably hashed, must be **invalidated after use** with a replacement saved code issued. **Issued recovery codes** have at least **6 digits or equivalent**; example max lifetimes are **10 minutes for SMS/voice** and **24 hours for email** where specified by the standard. Both demand throttling; exact rules depend on IAL/AAL and method.

**Do not infer** “entering one valid email code suffices to recover every AAL2 account.” At higher assurance, NIST specifies multi-proof combinations or identity re-proofing under defined conditions. **Recovery email codes are not OOB MFA by default.**

See [NIST SP 800-63B-4 – Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery).

## 14. State, Expiration, and Recovery Token Consumption Must Be Atomic

~~~mermaid
stateDiagram-v2
    [*] --> Requested: Create request
    Requested --> Pending: Issue challenge
    Pending --> Verified: Valid proof
    Pending --> Throttled: Attempt budget exceeded
    Pending --> Expired: Expired
    Pending --> Cancelled: Cancelled or superseded
    Verified --> Completed: Verified new factor bound
    Completed --> [*]
    Throttled --> Pending: Only when policy permits
    Expired --> [*]
    Cancelled --> [*]
~~~

The state machine is **illustrative**; not every system shares identical state names.

**Security invariants to enforce:**

1. A consumed recovery token/code **never has a second successful use**.
2. Evidence belongs to the **exact account, request, purpose, and issued channel**.
3. Reject expired, cancelled, or unverified requests.
4. Under concurrent requests, **pending → verified/completed** transitions must be **atomic** so two workers never both grant access.
5. **Resending codes** or refreshing UI must never revive revoked codes or wipe related failure budgets.
6. New factors in `pending` state cannot authenticate logins until control verification and binding finish.
7. If failures happen after consuming a token yet before creating a factor, **reconcile state consistently**, preventing one recovery proof from unlocking unlimited enrollment retries.

### Conceptual Transaction

~~~text
When user submits recovery proof:
  - Verify account/request remains valid and unthrottled.
  - Check proof, expiration, context, and attempt count.
  - Consistently record error/throttle if checks fail.
  - If passed, consume proof once inside trusted state store.
  - Check permissions and configure new authenticator via separate enrollment.
  - Grant no access before binding finishes.
  - Log outcome events, alert, and handle sessions/tokens per risk.
~~~

Never accept browser-sent `recovered=true` parameters or validate only a secret URL without server-side state management.

## 15. Helpdesk and Exception Workflows: Hard-to-Spot Risk Sources

A system may rate limit code guessing brilliantly, yet support staff hold rights to **waive checks** and issue fresh MFA using discoverable personal trivia. Attackers simply switch to **social engineering** instead of code guessing.

Required controls:

- **Least privilege:** intake staff do not hold high-privilege authenticator binding rights by default.
- **Identity verification:** grounded in approved workflows, not just DOB, employee ID, or caller-provided new email.
- **Elevated approvals:** admin accounts or anomalous recoveries may require independent checks/second-approver sign-off.
- **Support case rate limits:** detect repeat recovery requests on one account, many accounts from one source, or one agent handling abnormal volumes.
- **Clear actor audits:** who viewed, who approved, which proof type, which factor revoked/added, timestamps, and case IDs.
- **Never ask users to read OTPs/secrets to staff** over improper support channels.
- **Reduced temporary session privileges:** accounts in recovery mode may have sensitive actions restricted until checks finish.

Authorized staff may **assist steps**, yet must never **delete audit trails or self-approve their own exceptions** when policy mandates independent approvers.

## 16. Notifications, Sessions, and Post-Recovery Checks

**Successful recovery** does not mean the incident is over.

- Send **independent alerts** of recovery and factor changes to pre-verified contact channels per policy; never solely to newly added emails/numbers.
- Alerts must show how to **report “I did not do this”** via official support; omit recovery codes, tokens, or risky login links.
- Check whether **new authenticators** were added during a suspected takeover window.
- **Revoke used or suspected exposed recovery codes**; ensure old factors are revoked if lost/untrusted.
- Audit **IdP sessions, RP sessions, refresh tokens, API tokens, trusted devices**; swapping MFA does not auto-logout every app.
- For financial or high-privilege accounts, audit **transactions/activity and role grants** around the recovery window.
- Maintain linked audit trails from initial request through completion and incident response.

NIST requires account recovery events to emit **notifications to the subscriber or designated party** with specific notification address rules. When implementing NIST, consult [Account Notifications](https://pages.nist.gov/800-63-4/sp800-63b.html#account-notifications) directly for account class and assurance level. Never use one “email sent” log line in place of real fraud detection.

## 17. Three Real-World Scenarios

### Scenario A — Adversary Deliberately Triggers Account Lockout

**Context:** Someone knowing A's email repeatedly enters wrong recovery codes. Each error locks A out of logging in for another hour.

**Design flaw:** system uses **unauthenticated failures** to lock the whole account and continually extend lock timers.

**Fix:** limit challenges and sources separately, add an account/method total budget, use capped backoff, avoid locking valid remaining factors needlessly; let owners use other strong factors or approved recovery paths. Log `recovery.throttled` while keeping public messages neutral.

### Scenario B — Continuously Requesting New Codes to Buy More Guesses

**Context:** App validates six-digit SMS codes. After every five wrong tries, an attacker requests a resend and tries again. Account counters keep resetting to 0.

**Design flaw:** verification budgets sit only on individual codes, lacking limits **across resends**.

**Fix:** retain total failures per account/recovery method, throttle code issuance, revoke old codes per policy, and enforce single-use. Once threshold trips, block resend endpoints from acting as “quota resets.”

### Scenario C — Helpdesk Recovering a Privileged Account

**Context:** Admin C lost their FIDO2 key. A stranger calls support knowing personal facts and asks to send a code to a new phone number. An agent wants to resolve quickly and issues a replacement passkey.

**Risk:** caller may control the **new number** without proving they are C; staff could be tricked into **binding an attacker's factor**.

**Fix:** route to approved privileged-account identity verification with approvals and logging. Codes sent to self-stated numbers are **not sole proof**. After issuing the new passkey, verify control, revoke the lost factor, handle sessions/tokens, and notify via independent channels.

## 18. Detecting and Responding to Sustained Abuse

Signals below **do not prove attacks alone**, yet help tune controls.

| Signal | Hypothesis | Response to consider |
|---|---|---|
| Many recovery requests for one account | Targeted harassment or takeover attempt | Cap sends, alert, inspect sources |
| Many accounts from one IP/device cluster | Bots or account-list probing | Source-level anti-automation, check false positives |
| One account getting wrong codes from many IPs | Distributed guessing | Maintain cross-source account/method counters |
| Many “expired code” errors after delayed SMS | Carrier lag or UX friction | Review latency, reasonable TTLs, never extend endlessly |
| Spikes in contact email/number changes | Preparing recovery redirection | Step-up, independent checks, audit |
| Surge in helpdesk overrides | Bypassing automated checks or unusable factors | Audit approvers, analyze root causes |
| Successful recovery immediately adds factors and edits roles | Potential account takeover | Monitor, force reauth / restrict sensitive actions |
| Mass legitimate users blocked together | Misconfigured rate limits/infra | Investigate, curb false positives without opening brute force |

### Incident Response Playbook

1. **Triage:** distinguish spam, brute-force, account-lockout DoS, takeover, or vendor outage.
2. **Containment:** block abusive sources/traffic, protect sending channels, throttle abused methods/flows; avoid disabling all accounts by default.
3. **Verify impact:** did any account actually swap authenticators, mint new sessions, or run unauthorized transactions?
4. **Restore rightful access:** guide owners via backup factors or sufficiently trusted identity verification.
5. **Revoke:** invalidate leaked codes/credentials and at-risk sessions/tokens; don't just flip UI states.
6. **Preserve evidence:** correlation IDs, event timelines, throttle decisions, actors/approvers, and post-check outcomes; copy no secrets into reports.
7. **Improve:** tune thresholds, RBAC, alerts, anti-enumeration, and track wrongful-lockout rates.

## 19. Metrics to Track

| Metric | Objective |
|---|---|
| Recovery success rate after valid verification | Legitimate usability |
| Recovery requests throttled by account/source | Monitor bots and policy impact |
| Rate of legitimate users wrongfully locked out | Assess anti-DoS risk |
| SMS/email sends per account and channel | Cost and harassment |
| Percentage of codes expiring before user entry | Channel lag and UX |
| Saved recovery codes failed/consumed | Guessing or batch-leak risk |
| Helpdesk override and exception-approval volume | Audit human and process risk |
| Time from suspected compromise report to isolation | Incident responsiveness |
| Completed recoveries **lacking audit trails** | Should equal **0** |
| Consumed codes accepted again | Must equal **0** |
| New factors bound without authorization proof | Must equal **0** |
| Public responses leaking account existence | Must be controlled by design |

Never optimize solely one metric like **“fewer blocked requests”**: that can boost attacker guessing success. Also never optimize solely for **“zero takeovers”** by locking out all valid users. **Measure security and accessibility side-by-side.**

## 20. Acceptance Test Suite

Test strictly on **authorized accounts and environments**. Never proactively spam codes or test recovery against other people's accounts.

| Test case | Passing result |
|---|---|
| Recovery request for existing vs. nonexistent account | Public messages and behavior equivalent enough to curb enumeration |
| Request submitted without proof | Never alters password/MFA or locks whole account |
| Rapid repeated code requests | Issuance rate limit triggers |
| Repeated wrong codes on same challenge | Verification rate limit triggers |
| Failures on R1, resend R2, continued failures | **Does not wipe** relevant account/method counters |
| Wrong guesses from multiple IPs/sessions on one account | Total budget limits still enforce |
| Many valid users sharing corporate IP | Not mass-locked solely over shared IP |
| Expired/cancelled request | Rejects proof use |
| Consumed recovery token | No second success |
| Two workers concurrently consume one token | At most one completes |
| Account A's recovery proof used for Account B | Rejected |
| Already used saved recovery code | Rejected and rotated per policy |
| Issued code past channel expiration | Rejected |
| Recovery pending while factor unverified | Denies login via new factor |
| Abusive requests trigger backoff | Anonymous requests cannot extend locks forever |
| Recovery-limited account retains other strong authenticator | Valid usage path remains per policy |
| Helpdesk binds new factor lacking required approval | Rejected and audited |
| Recovery alert sent solely to newly self-stated address | Not counted as full independent alert |
| Recovery finishes while rogue RP session remains | Separate review/revocation measures exist |
| Logs hold OTP, token, cookie, or recovery code | **Fails**, must purge |
| Newline injection attempt in account name field | Logs do not emit forged events |
| System fails to persist critical audit during privileged step | Does not finish silently without controls and incident handling |
| Modifying rate-limit configs | Versioned, approved, impact-monitored |
| User reports “Not me” | Access-restriction and investigation workflow exists |

**Overall acceptance criteria:** unauthenticated strangers cannot indefinitely lock accounts or swap factors; codes resist unlimited guessing; legitimate owners retain protected recovery paths; critical events remain investigable **without leaking secrets in logs**.

## 21. Scenario Exercises

### Exercise 1 — Scoping Limits Properly

A dev team sets only 10 requests/minute per IP on the recovery code entry endpoint. Describe two scenarios: (a) attacker uses many IPs to guess one account, (b) many employees share one NAT. Design the missing limit scopes.

### Exercise 2 — Attacker-Induced Lockout

Someone continuously submits wrong codes, extending a full-account lockout by 24 hours on every failure. How do you redesign backoff/lockout and support paths to stop guessing without enabling infinite DoS?

### Exercise 3 — Resending Codes as a Bypass

Each new OTP send resets error counters to zero. Specify which budgets can reset per challenge and which must persist per account/method across requests.

### Exercise 4 — Over-Logging

The system logs `recovery_code_entered` and full reset-token URLs in access logs. Redesign events, fields, access controls, and remediation for legacy secret-bearing logs.

### Exercise 5 — Helpdesk Swapping Factors

A FIDO2 key is lost. A caller knows employee ID and DOB, giving a new phone number for OTPs. Design identity verification, approvals, audits, and independent notifications.

### Exercise 6 — Clean Recovery Yet Rogue Session Survives

User recovered account and added a new passkey. Next day, activity appears from a pre-incident RP session. Explain why and plan session/token remediation.

### Exercise 7 — False Alarms from Slow SMS

SMS OTP arrives late; user clicks resend several times and gets throttled. Analyze distinguishing abuse from channel glitches, and how to tune UX and quotas without enabling infinite code guessing.

## 22. Self-Check Questions and Answers

1. **Why is recovery a critical MFA attack path?** Because it can swap authenticators when users lack old factors.
2. **Two goals of recovery throttling?** Prevent code guessing and channel spam/abuse while avoiding locking out legitimate owners.
3. **Are IP-only limits enough?** No; address account, method, challenge, source, and system scale.
4. **Does sending a new code clear prior failures?** No; relevant cumulative failures must persist.
5. **When should recovery events be logged?** On request, send, failure, throttle, verification, approval, completion, cancellation, and alerts.
6. **Should plaintext recovery codes ever be logged?** No.
7. **Can a valid yet already-used recovery code be accepted again?** No.
8. **Should an unverified recovery request lock the entire account automatically?** Avoid such account-wide impact; limit the exact scope.
9. **Can CAPTCHA replace backend rate limiting?** No.
10. **What risk does “email does not exist” carry?** Account enumeration.
11. **What protections does NIST specify for saved recovery codes?** At least 64 bits of randomness, hashed storage, throttling, single-use, and replacement post-use.
12. **Do SMS and email recovery codes share identical lifetimes?** No; NIST defines bounds per channel and context.
13. **How can attackers lock out accounts?** Repeatedly entering wrong codes when locks/extensions have no cap.
14. **Why does helpdesk need dedicated auditing?** Because staff can bypass automated paths and bind new factors.
15. **Does proving control of a new phone number suffice to recover any account?** No; account authority must match risk.
16. **Does successful recovery auto-revoke RP sessions?** No.
17. **Why are independent notifications needed?** So real owners spot unauthorized recovery.
18. **How must two concurrent requests using one recovery token be handled?** At most one consumes it successfully.
19. **Can logs contain personal data?** Yes; restrict collection, viewing rights, and retention.
20. **How do you evaluate a strong recovery policy?** Measure blocked attacks, wrongful lockouts, recoverability, and audit completeness together.

## 23. Short Pre-Deployment Checklist

- [ ] Distinguished account recovery, password changes with old factors, and binding new authenticators.
- [ ] Recovery endpoints leak no account existence via text or response timing.
- [ ] Accounts never lock/change solely from an unverified request.
- [ ] Separate budgets exist for **sending codes** and **verifying codes**.
- [ ] Limits cover challenges **and** account/method across multiple requests/IPs.
- [ ] Backoff/lockout mechanisms cannot be infinitely extended by strangers.
- [ ] Recovery proofs are strongly random, unexpired, context-bound, single-use.
- [ ] Proof/binding state updates atomically across nodes.
- [ ] Helpdesk, recovery contacts, and channel swaps governed as sensitive actions.
- [ ] All factor swaps verify owner, test new factor, and audit.
- [ ] Independent notifications and “not me” reporting paths exist.
- [ ] Sessions/tokens evaluated post-recovery, never assuming MFA reset revoked everything.
- [ ] Event logs support correlation, **containing no secrets, OTPs, recovery codes, or tokens**.
- [ ] Dashboards monitor brute force, spam, lockout DoS, false positives, and missing audits.
- [ ] Ran negative tests, concurrency tests, slow-network tests, and support exceptions.

## 24. Conclusion

An **access recovery** design is trustworthy only when solving three problems together:

- **Proper logging:** identifies requests, proofs, approvers, outcomes, and related sessions; protects logs from tampering and prevents logs from leaking secrets.
- **Proper limiting:** curbs code-send spam and verifier guessing via multi-layered controls; prevents new sends, IP swaps, or new sessions from wiping failure budgets.
- **Anti-wrongful-lockout:** unauthenticated outsiders cannot easily lock victims indefinitely; backoff and valid owner recovery paths exist alongside standard-compliant hard caps.

Successful recovery **does not end at the “Reset MFA” button**. Verify the new authenticator belongs to the rightful owner, revoke risky factors and sessions, notify independently, and test both **valid usability** and **abuse resistance**.

## References

1. [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): **Rate Limiting**, **Account Recovery**, and **Account Notifications** sections; code protection, throttling, recovery methods, independent alerts.
2. [OWASP – Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): anti-account-enumeration, request limits, single-use/expiring tokens, and avoiding account edits prior to valid proof.
3. [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): handling factor loss, MFA resets, alerts, and backup path protection.
4. [OWASP – Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): security events, log protection, data to exclude from logs, and retention management.
5. [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): login throttling, account lockout, and denial-of-service risks.
6. [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle management and session/token revocation after account changes.
