# Preventing Bulk Registration Abuse: Protecting Accounts, Password Hashing, and System Resources

**Bulk registration abuse prevention** is the set of controls to detect, throttle, and mitigate automated actors or coordinated groups creating large numbers of accounts beyond legitimate use. Adversaries may seek to create fake accounts to send spam, exploit free-tier resources, abuse promotions, bypass product quotas, or simply exhaust the service's CPU, RAM, database, and email-sending capacity.

In password-based applications, this risk is especially acute: **every password hash computation must be resource-intensive** to deter offline guessing if the database leaks. Yet the registration endpoint is typically reached by **unauthenticated** users. If any request can force the server to run Argon2id, bcrypt, scrypt, or PBKDF2, a security defense can become a vector for **denial of service** (*DoS*).

This lesson belongs to the **Account Registration** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The goal is to design a balanced registration pipeline: storing passwords with a **password KDF using unique random salts and appropriate work factors**, never using decryptable encryption or fast hashes directly; while simultaneously deterring automated signups, verifying email ownership, minimizing account-existence leakage, and keeping the service available under abnormal load.

## 1. How Does Bulk Abuse Differ from Legitimate Registration Spikes?

A product launch campaign or a classroom enrolling together can produce a **completely legitimate** traffic surge. Conversely, bots can distribute requests across many IP addresses to look like distinct users. Therefore, “abuse” should not be decided solely from high request counts or one IP sending multiple requests.

| Situation | Observable Signals | Risk to Distinguish |
| --- | --- | --- |
| Public registration launch event | Many users arriving over a short window | Legitimate traffic; must not mass-block falsely |
| Bots creating spam accounts | Many new accounts showing identical post-activation behavior | Feature abuse, reputation harm, and data pollution |
| Mass signups to farm promotions | Many accounts sharing linked traits and consuming the same resources | Promotion fraud and unfair quota exhaustion |
| Continuous requests hitting registration endpoint | High volume of invalid inputs, failed CAPTCHAs, or abandoned verifications | CPU/API/database/email can saturate even with very few valid accounts |
| Many requests targeting a single email | User retrying or adversary harassing a mailbox owner | Email spam, account enumeration, state conflicts |
| Multiple users behind shared NAT, campus, or corporate network | Same IP, yet many legitimate individuals | False positives if blocking strictly by IP |
| Botnet across many IPs/IPv6 | Few requests per IP, but huge aggregate volume | Requires global limits, multi-signal checks, and distributed coordination |

**Principle:** detecting behavior does not equate to proving with certainty who is a bot. A sound system employs **graduated responses** (allow, throttle, extra challenge, restrict actions, review, or reject), remains internally explainable, and offers an appeal/support path for falsely blocked users.

## 2. Threat Model and Protection Goals

Bulk registration defense must protect multiple assets, not just the number of account rows.

| Asset / Bottleneck | What Attackers Can Cause | Control Objective |
| --- | --- | --- |
| **Password KDF CPU/RAM** | Force server to hash masses of unnecessary passwords | Filter early; cap running KDF tasks and queue depth |
| **Database** | Create millions of pending accounts, causing lock and index contention | Creation rate limits, TTLs, unique constraints, safe cleanup |
| **Email/SMS delivery** | Trigger bursts of verification messages, causing spam and cost | Send quotas, cooldowns, risk tiering, global quotas |
| **Victim email/phone reputation** | Abuse third-party addresses with unwanted repeated emails | Resend caps, neutral responses, anti-harassment controls |
| **Promotions and free resources** | Spin up verified accounts to claim repeated benefits | Post-verification gating, behavioral quotas, fraud controls |
| **Account data** | Infer registered emails from responses or timing | Prevent account enumeration and pending/active state leaks |
| **Legitimate users** | Blocked due to shared IPs or difficult CAPTCHAs | Minimize false positives, support accessibility and appeals |

Adversaries can:

- Rotate IP addresses or use multiple devices/human operators.
- Replay requests with scripts or browser automation.
- Pace API calls to stay beneath a single isolated threshold.
- Use disposable emails, plus-addressed aliases, or many legitimate email accounts.
- Load auxiliary endpoints like resend verification, duplicate-email checks, or registration page fetches.

Never treat CAPTCHAs, email verification, or rate limiting as an **absolute barrier**. They complement one another, and an overall capacity budget is still needed so the server continues serving legitimate traffic.

## 3. Anti-Abuse Must Never Weaken Password Hashing

Two distinct problems:

1. **Database breach and offline guessing:** the adversary holds hashes and salts and tests passwords on their own hardware. This requires a dedicated password KDF, unique salts, benchmarked cost parameters, hard-to-guess passwords, and optionally a separately managed pepper.
2. **Automated/online registration:** the adversary sends requests to exhaust server resources and create fake identities. This requires rate limits, input validation, quotas, verification, and behavioral controls.

Salts do not stop registration bots; rate limiting does not slow offline guesses against stolen hashes. **You cannot dynamically lower the work factor under load as an emergency fix when registration is under attack**: an attacker could deliberately induce overload to force new accounts to be stored with weaker hashes.

Illustrative Argon2id hash:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt_base64>$<digest_base64>
~~~

It contains algorithm, cost, salt, and digest; **it cannot be decrypted** back into the original password. The parameters `m=65536 KiB`, `t=3`, `p=1` are strictly an example for resource budgeting, not a universal default recommendation. If using bcrypt, account for cost and the **72-byte** limit of many libraries; if using scrypt or PBKDF2, configure parameters and salts properly. An approved policy should change only through benchmarking and version management.

## 4. Defense-in-Depth Architecture

A registration flow can be structured as follows:

~~~mermaid
flowchart TD
    A["Registration request over HTTPS"] --> B["Edge: payload limits, bot signals, rate limits"]
    B --> C{"Admitted?"}
    C -->|No| X["Throttle / safe rejection"]
    C -->|Yes| D["Validate schema, format, policy, risk"]
    D --> E{"Valid and eligible?"}
    E -->|No| Y["Appropriate response, skip KDF"]
    E -->|Yes| F["Check business and source quotas"]
    F --> G{"Additional anti-abuse step needed?"}
    G -->|Yes| H["Challenge or channel ownership verification"]
    G -->|No| I["Allow to proceed"]
    H --> I
    I --> J["Acquire bounded KDF permit if hashing here"]
    J --> K{"Permit within wait limit?"}
    K -->|No| X
    K -->|Yes| L["Hash password with fresh salt, approved work factor"]
    L --> M["Transactionally store account + state + outbox"]
    M --> N["Send verification via quota-capped queue"]
    N --> O["Pending account / limited capabilities"]
~~~

The diagram depicts **hashing when collecting the password at registration**. If verifying email **before prompting for a password**, steps `J`–`L` occur after channel ownership is confirmed; the application must never collect and retain plaintext passwords while waiting for verification.

Each defense layer has a distinct role:

- **Edge/WAF/API gateway:** blocks oversized payloads, anomalous request floods, and some bot traffic before expensive layers run.
- **Application:** validates inputs, password policy, signup step state, account risk, concurrent hashes, and message sends.
- **Data store:** unique constraints, pending/verified states, data expiration, conditional updates, and transactions.
- **Email/SMS:** quota-enforced queues, deduplication, and cooldowns; prevents verification endpoints from becoming spam relays.
- **Post-activation:** state-based permissions and benefit gating; a verified email **does not guarantee** a user is unique or not a bot.

## 5. Two Ways to Sequence Email Verification and Hashing

### Model A — Collect and Hash Password Immediately; Account Awaits Activation

1. User submits email and password.
2. Server checks inputs, rate limits, password policy, and quotas.
3. Server **computes the password hash with a unique salt** and stores a `PENDING_VERIFICATION` record.
4. Server queues verification email and returns a neutral response.
5. User proves email ownership; account transitions to an active/permitted state per policy.

**Pros:** user enters the password only once, and credentials never exist as plaintext in storage. **Trade-off:** bots can still incur KDF costs and create abandoned pending accounts. Requires hash quotas, pending quotas, and cleanup TTLs.

### Model B — Verify Email First, Then Collect Password

1. User enters email; server checks limits and challenge eligibility.
2. Server creates a secure verification token and sends it within quota, without collecting a password yet.
3. User completes email verification.
4. Server grants a **narrowly scoped temporary registration session** for setting a password.
5. Server now runs the password KDF with a fresh salt and creates the account.

**Pros:** reduces KDF work for unverified email addresses. **Trade-off:** more complex flow; must protect temporary state, prevent challenge replay, and ensure zero account privileges prior to completion.

| Design Question | Model A | Model B |
| --- | --- | --- |
| When does the password KDF run? | Before email verification | After email ownership is verified |
| Can bots using unowned emails force KDF work? | Possibly, if they bypass rate limits | Harder if the email step is strictly required before password |
| Can plaintext passwords be saved while waiting? | **No** | **No**, since password has not been collected yet |
| Need to manage pending state? | Yes | Yes, for challenges and registration sessions |
| Once email is verified, is the account guaranteed human? | No | No |

**Strictly avoid the broken hybrid:** collecting the password, saving plaintext in a `pending_registrations` table or message queue to “hash after the user clicks the link.” Passwords can leak through databases, backups, queues, logs, and infrastructure incidents. If you want to defer the KDF until after verification, **defer collecting the password too**.

## 6. Rate Limiting Needs Multiple Limit Keys, Not Just IP

A single rule such as “max N requests per minute per IP” is usually inadequate:

- Users on the same campus/corporate network share an IP and can suffer false-positive blocks.
- Bots can rotate across many IPs or IPv6 addresses.
- An attacker can harass one email address by repeatedly triggering signups/verifications from many sources.
- The service can still overload when many distinct sources each stay below a per-source cap.

Designs should use **multi-layered limit keys**, balancing privacy and evasion resistance:

| Limit Scope | Example Controlled Action | Risk / Trade-off |
| --- | --- | --- |
| Normalized IP or subnet | Registration requests at gateway | False positives on NAT; care needed with IPv6/proxies |
| Signed/tamper-resistant temporary identifier | Rate of completing a signup flow | Can be cleared via cookies or browser changes |
| Normalized email / target recipient | Code resends, flow initiations | Must avoid leaking account existence and permanently locking out a victim |
| Permitted device/risk signals | Deterring bots spread across IPs | Tracking, accessibility, and false-positive risks |
| Domain or network traits per policy | Observing anomalous signup clusters | Never blanket-block popular domains or shared emails mechanically |
| **Service/region-wide** | Total requests, KDFs/sec, emails/sec, pending accounts | Prevents many small sources aggregating into DoS |
| **By business privilege** | Trial accounts, content posting, claiming incentives | Signup caps alone may not stop post-activation abuse |

These keys do not need to feed into an opaque “every request gets a black-box score.” Define clear policies on limit exhaustion, smooth throttling, and false-positive review paths.

### Token Bucket Illustration

A **token bucket** allows controlled bursts while refilling capacity over time. Given bucket capacity `B`, refill rate `r` tokens/sec, and cost 1 token per action:

\[
\operatorname{tokens}_{new}=\min(B,\operatorname{tokens}_{old}+r\cdot\Delta t).
\]

If sufficient tokens exist, deduct 1 and admit; otherwise throttle, reject, or invoke an additional defense step. **Simulation-only** example:

~~~text
per-source burst capacity = 5 registrations
refill rate               = 1 registration / 60 seconds

global KDF pool           = separately bounded
global email send quota   = separately bounded
~~~

Do not adopt these numbers as defaults; tune for legitimate traffic, peak events, fraud levels, and user support capacity. In multi-instance systems, counters must use **atomic** operations and consistent shared scope (e.g., an appropriate distributed store), otherwise bots exploit independent instances.

**IP trust boundary:** if behind a reverse proxy/CDN, read the client IP only from headers supplied and normalized by an **authenticated trusted proxy**. Never trust raw `X-Forwarded-For` from arbitrary clients; that enables rate-limit spoofing. For IPv6, normalize prefixes sensibly without grouping so broadly that whole valid user bases get blocked.

## 7. Keeping Things Fair for Legitimate Users

Effective bulk-abuse defense does not mean forcing everyone through hard CAPTCHAs or banning any IP with multiple requests. Several cases need alternatives:

1. **Event surges:** scale capacity and limits proactively for genuine demand rather than disabling defenses altogether.
2. **Shared networks:** combine multiple signals rather than permanently banning campus, corporate, or residential IPs.
3. **Accessibility users:** challenges must support screen readers, keyboard navigation, and accessible alternatives; never rely solely on distorted visuals.
4. **Legitimate recovery path:** if someone's email is repeatedly targeted by third-party requests, the mailbox owner still needs a way to contact support or verify safely.
5. **Privacy:** collect only necessary anti-bot signals, bound retention and access; never build invasive device fingerprinting just for signup defense.

Risk decisions should be internally explainable via policy reasons without exposing evasion details to clients. For legitimate users, feedback should be helpful—such as suggesting trying again later or using an alternate verification method—without accidentally disclosing whether the target email already holds an account.

## 8. Secure Email Verification and Avoiding Becoming a Spam Tool

Verifying email ownership curtails creating accounts with addresses attackers **do not control**, though it does not prove the registrant is human or that one email maps to one person. Core practices:

**Verification tokens**

- Generate tokens from a CSPRNG with strong entropy; for random links, at least 128 bits is common when design permits.
- Bind tokens to exact **purpose, pending flow/account, and expiration**; never reuse password-reset tokens as signup tokens unless permissions are explicitly segregated.
- Store a digest/HMAC of the token where appropriate so raw tokens are not held in the database; match incoming tokens against stored records.
- Tokens should have bounded lifetimes and be **single-use** via atomic updates; older tokens should be invalidated per policy upon reissue or state transition.
- Never write full tokens into logs, analytics, internal URL histories, or third-party `Referer` headers; pages handling tokens need strict referrer and external-resource policies.
- For short codes/OTPs, enforce strict attempt limits and anti-guessing controls; **never treat a 6-digit code like a 128-bit random token**.

**Sending and resending**

- Enforce separate limits for initial sends and **resends** per target email, source, pending flow, and global service quota.
- Apply cooldowns and deduplication for repeated requests so retries or failures do not send floods of identical emails.
- Never send unbounded messages to a victim address at a bot's command.
- Monitor bounces, complaints, and send rates, and avoid inferring a user is “verified” just because mail delivery succeeded.
- If links risk being pre-fetched by email security scanners, **do not auto-activate accounts on an unintended GET**; use a confirmation page with an explicit POST/consent action bound to session/policy.

### Suggested State Flow

~~~mermaid
stateDiagram-v2
    [*] --> INITIATED: Valid start
    INITIATED --> PENDING_EMAIL: Challenge issued
    PENDING_EMAIL --> VERIFIED_CHANNEL: Valid unexpired token
    PENDING_EMAIL --> EXPIRED: Timed out
    PENDING_EMAIL --> CANCELLED: Cancelled or policy violated
    VERIFIED_CHANNEL --> ACTIVE: Required registration steps completed
    VERIFIED_CHANNEL --> EXPIRED: Registration step timed out
    ACTIVE --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
~~~

Exact states depend on Model A vs. Model B. If hashing immediately (Model A), `PENDING_EMAIL` may already hold a **secure hash**, never plaintext. Under Model B, collect the password only after `VERIFIED_CHANNEL`. Prior to `ACTIVE`, accounts should receive no privileges or quotas meant for verified accounts.

## 9. Avoiding Account Enumeration and Email Harassment

Endpoints can accidentally reveal whether an email is already registered:

~~~text
POST /register {"email":"a@example.test"}

Response A: "Email already exists" (when account exists)
Response B: "Verification sent" (when absent)
~~~

Or both branches return identical text while timing, HTTP status, redirects, email sends, or page details visibly diverge. Attackers exploit those differences for **account enumeration**.

A risk-reducing design can return a neutral response:

> If this address is eligible for registration, we will send corresponding instructions.

A generic response **does not mean you must send an email in every case**. Apply anti-spam policies for existing, pending, or cooled-down accounts. Internal states may differ, while clients should not receive granular details identifying accounts. Likewise, notification emails to existing accounts must carry quotas and anti-harassment controls.

Timing leaks warrant attention, yet you should not force every request through an expensive password KDF solely to equalize latency: that opens another DoS surface. Prioritize **minimizing sensitive response data, attempt limits, asynchronous processing, and empirical latency testing**.

## 10. CPU/RAM Budgeting for the Password KDF

With Argon2id, each hash can use tens to hundreds of MiB of RAM depending on configuration. Without concurrency caps, a bulk registration wave can OOM multiple instances.

Suppose an **illustrative configuration, not a mandatory standard**:

~~~text
Argon2id:
  memory cost m      = 65536 KiB = 64 MiB
  time cost t        = 3
  parallelism p      = 1

Per-instance limits:
  max running KDF    = 6
  max waiting KDF    = 10
  KDF execution mean = 0.2 seconds (assumed from benchmark)
~~~

Configured memory for six concurrent tasks is roughly:

\[
RAM_{\mathrm{KDF}} = 6\times64 = 384\ \mathrm{MiB}.
\]

**384 MiB is not total instance RAM**: account for application memory, libraries, workers, allocator overhead, caches, and headroom. CPU may bottleneck before RAM does. A six-slot pool at 0.2 seconds per task has a theoretical throughput ceiling of roughly \(6/0{,}2=30\) tasks/sec **assuming zero slowdown under parallelism**; real measurements may be significantly lower due to CPU and memory-bandwidth contention.

### Effect of Early Filtering

Suppose an abuse wave hits **120 registration requests/sec**. After rate limiting, input validation, and verification gates, only **10%** are admitted to run the password KDF:

~~~text
incoming requests      = 120 / second
admitted to KDF        = 12 / second
assumed KDF time       = 0.2 second
mean running KDF tasks ~= 12 * 0.2 = 2.4
configured memory      ~= 2.4 * 64 = 153.6 MiB (mean value)
~~~

This estimate uses **Little's Law** in steady state and mean duration **at the KDF stage**. `2.4` is the **average** number of active tasks, not an integer limit or peak. Bursts can create concurrent spikes, lengthening KDF duration and queuing. Always maintain **concurrent KDF caps**, **bounded queues**, and **clean rejection when slots are exhausted**.

Never assume “one hash takes ~200 ms” guarantees capacity. Benchmark across target instance types, CPU quotas, RAM limits, mixed login/password-change workloads, and slow/failing KMS/pepper calls (if used).

## 11. Data Structures: Pending, Idempotency, Unique Constraints, and Outbox

Conceptual schema outline:

~~~text
registration_attempt
  attempt_id
  normalized_email_key
  state                     # INITIATED / PENDING_EMAIL / VERIFIED / ...
  expires_at
  last_challenge_sent_at
  resend_count
  version

verification_challenge
  challenge_id
  attempt_id
  purpose
  token_digest
  expires_at
  consumed_at

account
  account_id
  normalized_email_key       # unique per identifier policy
  account_state
  password_hash              # if password collected, store KDF hash only
  credential_version

outbox_email_event
  event_id
  attempt_id
  template_type
  delivery_state
  dedupe_key
~~~

**Never store plaintext passwords** in `registration_attempt`, events, persistent caches, or outboxes. Under verify-email-first, pending records need no password hash; under hash-first, pending accounts may store the secure hash subject to TTLs and quotas. Fields shown are a conceptual sketch, not ready-to-run DDL.

Transactional requirements:

- **Database unique constraints** serve as the final source of truth for emails/account identifiers, because two requests can both pass an “absent” check.
- **Conditional updates or transaction locks** when consuming verification tokens, advancing state, or setting credentials, ensuring single-use tokens and no duplicate accounts.
- **Idempotency** on registration/resend actions prevents network retries from spawning extra accounts or emails; idempotency keys must be scoped, time-bound, and never usable to bypass quotas.
- **Transactional outbox** keeps registration state commits synchronized with email dispatch events. Email workers can retry, so `dedupe_key` and duplicate-send controls matter.
- **TTLs and cleanup** purge expired pending records, consumed tokens, and obsolete data while respecting retention, audit, and recovery safety policies.

Never treat a successful `INSERT` as proof that email ownership is verified or that a user is “a real person.”

## 12. Pseudocode: Handling Registration with Load Limits

The snippet below illustrates **Model A** (immediate hash with pending account). It is pseudocode not intended for verbatim pasting into a framework; assume rate-limit, KDF, transaction, and email-queue primitives are properly implemented and protected.

~~~text
function beginRegistration(request, context):
    requireTLS(context)
    rejectOversizedBody(request)
    enforceEdgeAndGlobalRegistrationLimits(context)
    validateRequestSchema(request)

    emailKey = normalizeEmailWithDocumentedPolicy(request.email)
    validateEmailSyntax(emailKey)
    validatePasswordPolicyAndByteLimits(request.password)

    risk = evaluateMinimalNecessaryRiskSignals(context, emailKey)
    if risk.requiresChallenge:
        requireApprovedChallengeCompletion(context)

    # Multi-dimensional quotas against abuse and email harassment.
    enforceLimitsBySourceAndEmailAndGlobalCapacity(context, emailKey)

    # Do not expose existence via lookup outcome.
    result = lookupRegistrationEligibilitySafely(emailKey)
    if not result.canCreate:
        maybeSendPermittedNeutralNoticeWithinQuota(emailKey)
        return neutralRegistrationResponse()

    # Keep password strictly within current execution context.
    withBoundedKdfPermit(maxRunning, maxWaiting, shortTimeout):
        encodedHash = approvedPasswordHasher.hash(
            request.password,
            currentPasswordHashPolicy
        )  # Library generates fresh salt.

    begin transaction
        createPendingAccountUnderUniqueConstraint(emailKey, encodedHash)
        createVerificationChallengeWithExpiry()
        enqueueEmailEventInTransactionalOutboxIfAllowed()
    commit

    return neutralRegistrationResponse()

function completeVerification(challengeToken, requestContext):
    enforceChallengeRateLimits(requestContext)
    validateChallengeTokenSyntaxAndBounds(challengeToken)
    begin transaction
        matchUnexpiredChallengeDigest(challengeToken)
        requireCorrectPurposeAndPendingState()
        consumeChallengeAtomically()
        activateOrAdvanceRegistrationWithoutGrantingExtraRights()
    commit
    return safeVerificationResult()
~~~

The example intentionally omits logging raw emails, passwords, hashes, tokens, or peppers. Real systems may handle existing accounts via dedicated notification flows while still returning non-disclosing responses. On KDF or database failures, never write an empty credential or **switch to direct SHA-256 to shed load**.

### Variant: Email-First

If choosing Model B, `beginRegistration` only initiates the email challenge after passing limit layers. Once verified, the `setPassword` endpoint receives the password **for the first time**, validates the temporary registration session, acquires a KDF permit, generates salt/hash, and commits the account. Never transmit passwords via email or give clients an open-ended token usable to mint accounts in bulk.

### Why Pre-KDF Uniqueness Checks Are Insufficient

Two requests can concurrently observe an email as “absent,” both run the KDF, and both attempt to create the account. Only a **unique constraint + transaction** prevents duplicate rows. Pre-checks cut wasted KDF work, but they are not consistency guarantees and can leak account existence if responses diverge.

## 13. Progressive Friction: When Are Challenges Needed?

**Progressive friction** scales verification requirements based on risk instead of placing heavy obstacles in front of every user. For example:

| Estimated Risk Level | Response | Safeguards Against Harm |
| --- | --- | --- |
| Low | Proceed with signup under baseline quotas | Maintain global resource bounds |
| Medium | Require extra confirmation step or throttle pace | Do not leak sensitive criteria to attackers; keep support paths |
| High | Appropriate challenge, additional verification, or delay | Monitor false positives; ensure accessibility |
| Critical / clear attack | Controlled rejection and operational alert | Do not permanently lock out victims or whole shared networks without strong evidence |

CAPTCHAs raise automation costs yet do not prove unique humanity; solving services, interactive bots, and real-browser scripts can bypass them. Email verification reduces uncontrolled address usage yet **does not stop bulk mailbox creation**. Hence protection is needed both **before and after accounts become active**.

Risk signals must comply with laws, privacy rules, and data retention policies. Never classify users as malicious based on sensitive attributes or a single isolated signal; measure real impact on legitimate users.

## 14. Restricting Privileges of Newly Created Accounts

Even if a bot passes email verification, the account can still be used for spam or resource abuse. Some products need **trust/state-tiered quotas**:

- Accounts pending email verification cannot send mass messages, claim promotions, or call expensive APIs unless business logic requires it.
- Newly active accounts start with conservative limits on risky actions such as posting content or inviting others; limits scale with legitimate usage signals.
- Trials/promotions enforce checks against multi-account farming without locking out genuine shared households or organizations.
- Post-registration behavior is monitored via aggregate metrics and appropriate signals without logging passwords or tokens.
- Where stronger assurance is required, add MFA or phishing-resistant authentication for sensitive actions.

The goal is separating **“record created,”** **“channel ownership proven,”** and **“specific privilege granted”** into three independent decisions.

## 15. Monitoring and Responding to Bulk Registration Campaigns

Operations teams need visibility beyond raw new-account counts:

| Metric | Meaning |
| --- | --- |
| Registration initiation requests / minute | Tracks incoming traffic by source and service-wide |
| Rate-limit / challenge / rejection rate | Detects spikes; also tracks false positives |
| Email verification completion rate | Helps distinguish spam waves from legitimate traffic in aggregate |
| Pending record count and backlog age | Detects database bloat and stalled cleanup |
| Emails sent, resends, bounces, complaints | Protects mail infrastructure and sender reputation |
| Password KDF tasks/sec and concurrency | Direct indicator of CPU/RAM saturation risk |
| KDF latency p50/p95/p99, peak RSS, queue wait | Pinpoints bottlenecks under concurrent surges |
| Account creation errors, unique conflicts, timeouts | Surfaces races, overload, and system faults |
| Active accounts violating post-signup quotas | Identifies abuse bypassing verification |
| Appeals and false-block rates | Ensures security controls do not harm legitimate users |

Logs must **never** contain plaintext passwords, peppers, full verification tokens, or unnecessary credential hashes. Handle email/IP observability and retention per privacy policy; hashed identifiers used for analytics must also be assessed for reversibility or cross-time linkability rather than assumed anonymous.

During an incident, tighten temporary global limits, cap email volume, throttle admissions prior to the KDF, scale capacity within budget, and inspect suspicious clusters. Never switch password hashing to a weak algorithm and never disable email verification merely to ride out a spike.

## 16. Practical Scenarios

### Scenario A — Bots Exhaust RAM via Argon2id

The registration endpoint calls Argon2id immediately upon receiving JSON without checking payload size, request rate, or KDF permits. Bots send hundreds of concurrent requests.

**Analysis:** Argon2id's memory demand defends hashes against offline guessing, yet can cause DoS if unthrottled. Apply cheap input validation first, rate limits, and a **bounded KDF semaphore** with a finite queue. Under overload, reject safely; never lower `m/t` for new hashes.

### Scenario B — One Email Receives Thousands of Verification Messages

Every call to `resendVerification` dispatches a fresh email immediately without cooldowns or per-recipient caps.

**Analysis:** This is an anti-harassment failure, not just a registration volume issue. Enforce per-email, per-source, and global quotas; coalesce retries/idempotency; apply cooldowns; and monitor complaints. Public responses must not reveal whether that email holds an account.

### Scenario C — University Runs Orientation Signup for 500 Students

Hundreds of valid users connect through one NAT IP. The system caps each IP at three accounts per day.

**Analysis:** A single per-IP rule causes severe false positives. Evaluate aggregate load, multi-dimensional quotas, supplemental verification, and planned capacity adjustments for legitimate events. Do not blindly allow all traffic, yet do not equate shared-IP signups with bots.

### Scenario D — Email-First Flow Stores Passwords in a Queue

The app collects password alongside email and puts plaintext into a queue waiting for the user to verify, hoping to defer hashing costs.

**Analysis:** This design **fails** because plaintext sits in persistent systems and backups. To avoid hashing unverified emails, collect only the email first; **collect the password after channel ownership is verified**. Otherwise hash immediately under Model A after passing abuse checks.

### Scenario E — Bots Bypass CAPTCHA and Email Verification

Adversaries control multiple mailboxes, solve challenges, and spin up active accounts to repeatedly claim incentives.

**Analysis:** Email verification and CAPTCHAs do not prove one person owns only one account. Enforce **benefit-level quotas** and post-signup behavioral evaluation, combining lawful signals without over-inferring identity from a single IP or device.

### Scenario F — Concurrent Signups for the Same Email

Two requests simultaneously pass the “email absent” check, hash their passwords, and write data.

**Analysis:** Pre-checks do not guarantee uniqueness under race conditions. Enforce database unique constraints, transactions, and conflict handling returning safe responses. Early filters cut wasted KDF work while consistency rests on the data store.

### Scenario G — Database Leak Follows a Bot Campaign

An organization temporarily downgraded Argon2id to plain SHA-256 during heavy signup load. Later the hash database was exfiltrated.

**Analysis:** Accounts created during the fast-hash window can be guessed offline rapidly. Anti-bot mitigations must never degrade password hashing security. Restore KDF policy, treat exposed hashes as an incident, and plan upgrades/password resets.

## 17. Acceptance Test Suite

| Test Case | Expected Result |
| --- | --- |
| Low-volume valid registration | Account/pending created per policy with no unnecessary friction |
| Two concurrent registrations for one email | Unique constraint blocks duplicates; transactions/responses stay consistent |
| Burst from one IP with multiple valid users | Not blanket-blocked; quota and supplemental challenge controls work |
| Distributed burst across many IPs | Global service limits, email quotas, and KDF permits protect capacity |
| Rotating IPv6 or spoofed proxy headers | Untrusted `X-Forwarded-For` ignored; source normalized accurately |
| Oversized payload/password or invalid types | Rejected before KDF per policy; no unbounded allocation |
| Existing, pending, and nonexistent emails | API does not easily leak status via body, status, redirect, or timing |
| Repeated resends to same email | Cooldowns/quotas and deduplication prevent harassment floods |
| Expired, wrong-purpose, or reused verification token | Account not activated; guessing/checks rate-limited |
| Two concurrent requests using the same token | At most one state transition succeeds via transaction/atomic update |
| Email scanner pre-fetches GET link | No automatic activation when design requires intentional action |
| Email queue fails after commit | Outbox/retry works per policy without infinite emails or half-built accounts |
| KDF pool reaches max permits | Bounded queue rejects excess; never lowers work factor or stores plaintext |
| Mixed registration and login load | Signups do not starve CPU/RAM needed for legitimate login verification |
| Pending account expires | Data/tokens cleaned up per TTL and policy; no active privileges granted |
| Newly active account abuses incentives | Business quotas and post-signup monitoring detect and limit abuse |
| Hash records created across flows | Fresh random salt, approved algorithm/cost, verifies accurately |
| Logs, events, backups, analytics audit | No plaintext passwords, full verification tokens, or peppers |
| Accessibility / falsely blocked user | Alternative verification and support paths function properly |

Beyond limiter unit tests, conduct **load tests combining valid and abusive traffic**, test real database race conditions, rehearse email/KMS outages, and measure false positives. A test proving “bots couldn't register” is inadequate if legitimate users are locked out or logins stall simultaneously.

## 18. Pre-Production Design Checklist

- [ ] Threat model covers signup bots, email spam, incentive abuse, account enumeration, and KDF/database exhaustion.
- [ ] Multi-dimensional rate limiting covers source, email/flow, and global service; proxy/IP normalization respects trust boundaries.
- [ ] Admission control and bounded KDF concurrency/queues are enforced; **work factors are never lowered** under load.
- [ ] Password hashing uses approved Argon2id/bcrypt/scrypt/PBKDF2 with unique CSPRNG salts and infrastructure-benchmarked parameters.
- [ ] Hash-before-email or email-first model is explicitly chosen; **no plaintext passwords stored in pending states**.
- [ ] Verification tokens have sufficient entropy or strict anti-guessing bounds, finite TTL, strict purpose, and atomic single-use consumption.
- [ ] Email send/resend quotas, cooldowns, deduplication/outbox, and bounce/complaint monitoring are active.
- [ ] Registration responses avoid easily leaking account existence; HTTP/timing channels checked without introducing DoS vectors.
- [ ] Database enforces unique constraints, transactions, appropriate idempotency, and TTL cleanup for unverified records.
- [ ] Unverified email never implies active; new accounts remain subject to behavioral/privilege quotas where needed.
- [ ] False-positive mitigation, accessibility, customer support paths, and privacy protection for anti-bot signals are established.
- [ ] Metrics cover volume, block rates, KDF latency/RAM, queues, pending age, email stats, and verification rates without logging secrets.
- [ ] Tested against distributed bots, NATs, concurrency races, infrastructure faults, token replays, resend floods, and mixed signup/login load.

**Conclusion:** Preventing bulk registration abuse is not a single CAPTCHA or per-IP limit, but a **multi-layered architecture** spanning requests, quotas, channel ownership verification, password KDFs, transactional persistence, and post-activation privileges. Systems must **filter abuse before spending expensive resources**, cap concurrent hashing and email sends, yet still create password hashes with unique salts and approved work factors. Choosing the right pending/email-first model, never putting plaintext into queues, preventing account enumeration, and testing both load resilience and false positives keeps registration both secure and accessible to legitimate users.
