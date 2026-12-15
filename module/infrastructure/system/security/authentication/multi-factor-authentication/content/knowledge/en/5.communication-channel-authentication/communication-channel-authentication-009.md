# Expiration, Resends, Attempt Limits, and Rate Limiting on Out-of-Band Channels

During sign-in, a user may be asked to enter a code sent via SMS, answer an automated call, or confirm a request in an app on a registered device. These approaches are commonly described as **out-of-band (OOB) authentication**: the initial request flow occurs on one channel, while proof or confirmation is exchanged over another channel.

A one-time code may be generated properly yet the system remains insecure if the code lives too long, can be resent endlessly, allows thousands of guesses, or stays valid after use. Conversely, setting an overly short expiration and locking accounts after one wrong entry causes legitimate users to fail repeatedly and turn to weaker recovery paths.

This lesson belongs to the **Communication Channel Authentication** chapter in the multi-factor authentication (MFA) foundations module. It focuses on **four directly interconnected policy decisions: expiration, resends, attempt limits, and rate limiting**. Content covers general security, independent of programming language or vendor.

After this lesson, you will be able to:

- Distinguish an **authentication request (challenge)**, a **code/notification**, a **session**, and an **authentication factor**.
- Design **service-enforced** expiration protecting against expired codes, replay, and concurrent requests.
- Choose between **resending the same code** and **issuing a new code**, understanding the impact when messages arrive late.
- Limit **failed verifications**, **code/notification sends**, and **new requests** across multiple dimensions.
- Analyze risks specific to SMS/voice, email, and push notifications, especially SIM swap and push fatigue.
- Write a test matrix, operational metrics, and user-support workflows without weakening the authentication path.

## 1. What is and isn't out-of-band authentication?

Consider a desktop browser login session:

1. The user opens the service and enters initial credentials.
2. The service creates an **additional authentication request** bound to the exact account and session.
3. A registered authenticator receives a code or prompt over another channel.
4. The user enters the code back into the original session, or approves the request on the second authenticator.
5. The service checks the evidence and decides whether to complete authentication.

```mermaid
sequenceDiagram
    participant U as User
    participant P as Primary Login Session
    participant S as Verification Service
    participant O as Secondary Method / Channel
    U->>P: Start login
    P->>S: Request authentication
    S->>S: Create challenge + expiry + limits
    S-->>O: Send code or confirmation request
    O-->>U: Display content
    alt Code entry
        U->>P: Enter code from secondary channel
        P->>S: Submit code and challenge ID
    else Push with protected response channel
        U->>O: Confirm request
        O->>S: Return protected result
    end
    S->>S: Check expiry, state, limits, and proof
    S-->>P: Success or failure result
```

**"Another channel" does not automatically mean "an independent factor."** A phone can open the login browser and receive SMS simultaneously. If the phone is compromised, both paths can be affected. Sending a code to an email open in the same session also does not automatically meet requirements for an independent *out-of-band authenticator*.

Distinguish two usages of the term:

- In products, "out-of-band authentication" is sometimes used loosely for **codes or links sent via email, SMS, voice calls, or another app**.
- In authentication standards with strict requirements on **out-of-band authenticators**, the channel/method must meet concrete criteria on device control and protocol. **Email should not be assumed to be a compliant out-of-band authenticator** simply because messages travel over another path.

Therefore, when assessing assurance, state the **actual channel, proof, device, and policy**, rather than labeling "OOB = strong MFA."

## 2. How are the four mechanisms connected?

| Mechanism | Question to answer | If weakly designed |
|---|---|---|
| **Expiration (expiry/TTL)** | How long is the proof valid? | Exposed codes have longer windows to be abused |
| **Resend** | What happens if the user didn't receive the prompt? | Spawns multiple valid codes, stretches TTL, confuses old/new codes |
| **Attempt limit** | How many wrong entries or failed approvals are allowed? | Adversaries guess codes with small value spaces |
| **Rate limiting** | How many send/create/verify requests are allowed per interval? | Spam, SMS costs, harassment, push fatigue, and broad code guessing |

The four mechanisms **cannot substitute for one another**. A code with a two-minute expiration can still be guessed thousands of times in two minutes without rate limiting. A five-wrong-attempt limit does not stop an attacker from continuously creating hundreds of new challenges if the failure counter resets on every challenge.

A sound design combines **challenge lifecycle** with **attempt and send budgets across account, session, destination, and request source**.

## 3. Units to manage: challenge, code, and session

Before picking a TTL number, pinpoint **exactly which object is expiring**.

| Object | Example | Key states |
|---|---|---|
| **Challenge** | Authentication request for the current login | Created, pending, completed, expired, canceled, blocked |
| **OTP/verification code** | Random 6–8 digit string sent out | Linked challenge, expiration, used/unused |
| **Send request** | One call to SMS gateway or push service | Queued, sent, failed, delayed |
| **Primary session** | Login or sensitive operation | Account, device, timestamp, auth level, action |
| **Registered method/channel** | Linked phone number or app | Account owner, enrolled/revoked status |
| **Policy counters** | Failed entries and send request counts | Scope (account/destination/source), time window |

If the service only checks "code matches account" without verifying it belongs to **the current session's challenge**, adversaries can try using codes from another context.

A logical challenge record might contain:

```yaml
# Example data model, not a standard product config.
challenge_ref: "ch-2048"
account_ref: "acct-042"
purpose: "login"
session_ref: "session-abc"
destination_ref: "registered-device-7"
created_at: "2026-01-01T10:00:00Z"
expires_at: "2026-01-01T10:03:00Z"
state: "PENDING"
verify_failures: 0
send_count: 1
```

This data is **illustrative**; timestamps and references do not relate to a real system. Never store plaintext OTPs or authenticator secrets in audit records or publicly shared examples.

### Challenges must bind to purpose

The same code sent to a user must not automatically work for any operation. Purposes to separate include:

- Sign-in.
- Password change.
- Adding or removing an MFA method.
- Account recovery.
- Changing email/phone number.
- Confirming a transaction or sensitive business action.

For transactions, also include **amount, recipient, transaction target, and critical fields** when designing challenge linkage. A code proving only channel control without binding transaction contents can be abused in relay attacks.

## 4. Expiration: expiry must be enforced server-side

**TTL (time to live)** is how long proof or a challenge is allowed to be used per policy. The server side must decide validity or expiration.

A logical rule:

```text
challenge is valid in time when:
    service verification time < expires_at
    AND state = PENDING
    AND not consumed or revoked
    AND all other conditions still hold
```

If the screen counts down to 0 yet the API still accepts the code for ten more minutes, **expiration is just UI decoration**. Conversely, if the browser shows "30 seconds left" while the server already expired it due to clock skew, the UX becomes confusing.

### 4.1. Choosing TTL based on risk and latency

TTL too long:

- Widens the window during which shoulder-surfed or phished codes can be used.
- Increases risk of users entering old messages and mixing up challenges.
- Gives more time for guessing if attempt/rate limits are weak.

TTL too short:

- Delayed SMS or voice calls leave users unable to respond in time.
- Users needing accessibility time may expire repeatedly.
- Increases "resend" clicks, operational costs, and disruption opportunities.

There is no **single fixed TTL** fitting every method and system. For instance, a service might pick **3 minutes for an SMS login code**, yet that is solely an **illustrative policy**, not a mandatory number for all apps or a legal requirement claimed here. Sensitive transactions, push challenges, and recovery flows require separate analysis.

### 4.2. Easily confused timestamps

| Timestamp | Meaning | Risk if misunderstood |
|---|---|---|
| `created_at` | Challenge generated | Wrong clock or delayed write |
| `queued_at` | Send request queued | Does not mean provider dispatched it |
| `sent_at` | Gateway reports accepted/sent | Does not mean user received it |
| `delivered_at` | Provider signal reporting delivery to device | May be delayed or unreliable across channels |
| `expires_at` | Deadline for service to accept proof | Must not auto-extend just because alert arrived late |
| `consumed_at` | Proof verified and consumed | Any reuse must be rejected |

A simple policy is **computing expiration from challenge creation**. If a system uses another anchor, define it clearly and still ensure **no unbounded window occurs due to slow message transport**.

### 4.3. Code TTL is not session TTL

A code expiring in a few minutes **does not mean the login session also expires in a few minutes**. After successful authentication, the service can establish a session/token with its own lifetime and protection policy.

Conversely, if **the original session was canceled or expired before the code was entered**, the code should not spin up a new login session outside verified context.

## 5. Challenge states and single-use consumption rules

A useful state model:

```mermaid
flowchart TD
    A["Create challenge"] --> B["PENDING: waiting for proof"]
    B --> C{"Receive code / response"}
    C -- "Valid + unexpired + policy met" --> D["VERIFIED / CONSUMED"]
    C -- "Wrong with budget left" --> B
    C -- "Attempts exhausted" --> E["BLOCKED"]
    B -- "Expired" --> F["EXPIRED"]
    B -- "Canceled / replaced" --> G["CANCELLED"]
    D --> H["Disallow reuse"]
    E --> H
    F --> H
    G --> H
```

**Terminal** states like `CONSUMED`, `EXPIRED`, and `CANCELLED` must never revert to `PENDING` simply because the user refreshes the page, the client retries a request, or a queue delivers an old message late.

When a valid code is verified, **verifying + marking used + attaching result to session** must execute consistently, preventing two parallel requests from consuming the same code.

### Why is "matching code" not enough?

Suppose code `042915` matches a challenge yet was already used successfully. A second request arriving nearly simultaneously with the same code must still be rejected under single-use policy.

The service must check simultaneously:

- Does the challenge belong to the **exact account and session**?
- Is the code valid and within expiration?
- Has the challenge already completed or been replaced?
- Do attempt budgets and channel status still permit it?
- Does the state update protect against **race conditions**?

Do not rely on reading a `used=false` flag and writing later separately without proper synchronization.

## 6. Resending codes: two models, choose clearly

Users may miss an SMS due to spotty signal, delayed email, or OS notification throttling. A **"Resend"** button is necessary for UX, yet without clear definition it opens vulnerabilities.

### Option A — Resend the same still-valid code

The service resends **the same code** of the pending challenge.

**Pros:** when messages arrive out of order, both contain the same code; users get confused less often. Does not spawn an extra code to pick from.

**Risks to manage:** an exposed code remains the active code. Most importantly, **resending must not silently extend TTL indefinitely**. The challenge still expires at the original `expires_at`.

### Option B — Issue a new code and invalidate the old one

The service replaces the old code with a new one, either creating a new challenge or rotating the code version inside the same challenge.

**Pros:** old codes stop working, limiting the impact of leaked codes or stale messages.

**Risks to manage:** out-of-order SMS/email can cause users to type the old code thinking it is new; clearly state "only the newest code is valid." Old codes must be invalidated **atomically**, and code/challenge lifetimes managed consistently.

| Property | Resend same code | Generate new code |
|---|---|---|
| Code in older message | Still valid if challenge unexpired | Invalidated once new code takes effect |
| UX when delivery is slow | Easier to follow | Easy to confuse old/new codes |
| State management | One code per challenge | Needs code/challenge versioning or replacement state |
| Key security concern | Do not extend expiration endlessly | Do not allow two codes valid unintentionally |
| Failed attempt counts | Must still count across sends | **Never auto-reset** attempt budget on code change |
| Send rate limits | Must still apply | Must still apply |

**There is no single right choice for all systems.** Organizations decide based on risk, delivery method, support capability, and requirements for only one code being valid at a time.

### 6.1. When messages arrive out of order

A user requests send #1, clicks resend 20 seconds later; message #2 arrives before message #1.

If using Option B:

1. Code #2 is active; code #1 has been revoked.
2. Message #1 arrives late and appears at the top of the SMS list.
3. The user may mistakenly enter code #1.
4. The system rejects the old code, and guidance must be clear enough that the user does not keep retrying fruitlessly.

Messages can include issuance timestamps or "use only the newest code," yet **never put sensitive data or unfamiliar links in the alert**. Do not reveal codes in logs and never ask users to send codes to support staff.

### 6.2. Resending does not mean resetting all authentication privileges

A resend button must respect:

- The original challenge's account and purpose.
- The original session remaining valid.
- The registered, authorized destination.
- Send count and frequency limits.
- Old/new code state policy.
- Maximum lifetime of the authentication flow.

If every resend click starts a fresh three-minute window with no overall cap, an adversary can **keep an authentication request alive indefinitely** via resends.

## 7. Limiting verification code attempts

OTPs have a finite value space. With a random 6-digit code, there are **1,000,000** possibilities; a single random guess has probability roughly **1/1,000,000**, assuming one valid code and a nearly uniform distribution.

Suppose a system allows **5 wrong attempts** per challenge; with one valid code, the chance of guessing right across five independent tries is roughly **5/1,000,000**. This is a simplified illustration ignoring concurrent challenges, multiple accepted codes, skewed distributions, or attackers holding side-channel info.

**Attempt budgets must not be scoped solely to a single challenge**, because an adversary can spawn new challenges endlessly to gain more guesses. Cumulative limits by account and request source are necessary.

### 7.1. Which attempts count?

Handle these requests per policy:

- Entering a wrong OTP.
- Entering a well-formed OTP belonging to an old challenge.
- Submitting already-used proof.
- Submitting invalid challenge IDs or responses repeatedly.
- Trying to use a code for a different purpose (login instead of changing methods).

You need not permanently lock accounts for an accidental typo; however, **never allow millions of malformed requests without resource limits**. Separate UX handling from anti-abuse limits.

### 7.2. Do not reset all failed counts on resend

Suppose a user makes three wrong attempts. If after every three attempts they click **"Resend"** to get five fresh tries, an attacker can repeat the cycle to multiply guesses.

Designs should track appropriate counters:

- **Failures within one challenge.**
- **Cumulative failures per account/destination** within a risk window.
- **Failures per request source**, such as session, device, network address.
- **New challenges created** without completing authentication.

A legitimate new challenge for a real user can have its own budget, yet must never bypass the **overall anti-abuse budget**.

### 7.3. Temporary lockouts differ from permanent account locks

When thresholds are exceeded, services can pause verification, enforce a wait period, require another secure authentication method, or route to support.

Do not turn anti-guessing controls into a **denial-of-service tool** where anyone knowing a username can lock another person's account long-term. Consider escalating delays, extra checks, risk signals, and controlled recovery paths.

## 8. Limiting send rates and challenge creation

Limiting **code guessing** and limiting **code sending** are two distinct problems.

Without send limits, an adversary can:

- Blast hundreds of SMS or calls to a victim, causing harassment.
- Rack up messaging/voice costs for the service, including **SMS pumping**.
- Make it hard for users to tell which code is valid.
- Flood push requests to push users into accidental approval.
- Saturate gateways or system resources.
- Abuse "sent successfully" responses to enumerate existing accounts.

### Scopes to limit

| Scope | Example target | Why insufficient alone? |
|---|---|---|
| **Challenge** | Limit resend count | Adversary creates new challenges |
| **Account** | Limit total sends/verifications | Adversary spreads across many accounts |
| **Destination phone/email** | Curb spam to one recipient | One person may hold multiple accounts |
| **Session or device** | Stop rapid client bursts | Can spin up new sessions/devices |
| **IP or network block** | Curb abuse from one source | NAT, VPN, and shared networks risk impacting real users |
| **Carrier/country/prefix** | Control abuse and toll costs | Can skew or exclude geographic regions |
| **System-wide/provider** | Control total load and cost | Broad impact if only a global threshold exists |

Multi-dimensional limits stop attackers from changing one parameter to dodge counters. Still consider **users sharing IPs**, recycled phone numbers, or business travelers: overly aggressive blocks can lock out legitimate users.

### Windowed and burst-rate limits

Combine:

- **Minimum interval** between consecutive sends.
- **Short-window quota**, e.g., per 10 minutes.
- **Longer quota**, e.g., total sends per day.
- **Preventing multiple concurrent pending challenges** for one purpose.
- **SMS/voice cost caps** or provider budgets.
- **Risk-based responses** when spikes are detected.

Numbers must be chosen after measuring channel latency, real demand, and risk levels. **Never copy one product's thresholds into every service** as if they were mandatory standards.

## 9. Illustrative policy example for login codes

To study combining the four mechanisms, consider a hypothetical service using 6-digit random SMS codes for users with a valid registered channel.

```yaml
# Illustrative policy; not a standard deployment schema.
purpose: login
code_digits: 6
challenge_ttl_seconds: 180
resend:
  minimum_interval_seconds: 30
  strategy: replace_old_code
  max_resends_per_challenge: 2
verification:
  max_failed_attempts_per_challenge: 5
  enforce_account_wide_budget: true
  consume_success_atomically: true
send_limits:
  max_sends_per_account_per_10_minutes: 3
  max_sends_per_destination_per_day: 10
  apply_additional_source_and_global_limits: true
security:
  bind_to_account_and_session: true
  invalidate_old_code_on_resend: true
  no_secret_in_logs: true
```

**All figures are hypothetical for discussion**, not default recommendations or compliance mandates. In a real service, adjust for risk, user volume, carrier delay, accessibility needs, and alternatives. SMS also has its own security limits, analyzed in section 11.

With this policy:

1. The service creates a challenge with a three-minute total lifetime.
2. Users wait at least 30 seconds between sends.
3. Each resend **replaces the old code with a new code**; the old code must be invalidated.
4. Failures per challenge are capped alongside broader per-account quotas.
5. Total sends per account or destination are governed across short and long windows.
6. Valid codes must still **be consumed once**, with consistent state updates.

**Key implementation detail:** if a new code is issued close to challenge expiration, the new code remains subject to the **overall deadline**; it does not get another three minutes by default. Services can guide users to start a fresh auth flow after expiration, yet that new flow remains subject to overall anti-abuse limits.

## 10. Server-side verification flow: accurate, unexpired, non-reusable

Conceptual pseudocode, language-agnostic:

```text
ON RECEIVE verify_request(challenge_ref, submitted_code):
    IDENTIFY session and account for request
    CHECK rate limits for source and account

    IN A CONSISTENT STATE TRANSACTION:
        LOAD challenge matching exact account, session, and purpose
        IF state != PENDING:
            REJECT
        IF server_now >= expires_at:
            MARK EXPIRED
            REJECT
        IF failure count or overall limit exceeded:
            MARK BLOCKED if appropriate
            REJECT

        IF proof matches currently active code version:
            MARK CONSUMED once only
            RECORD auth result for exact session and purpose
            ACCEPT
        ELSE:
            INCREMENT failure counter in proper scope
            REJECT and apply appropriate response
```

Checks must live **at the verification service**, never trusting browser-sent flags like `expired=false` or `attempts_remaining=5`.

### 10.1. Short codes must be stored as sensitive data

Never write active OTPs, reset links, or push secrets into logs or analytics.

If a service stores code verifiers, **merely hashing a 6-digit code with a plain hash function—even with salt—may not resist exhaustive guessing if data leaks**. Protect records and consider verification schemes using a server-side secret key stored in a protected component, per threat model.

Never send codes to support tools to "check for the user." A login code is **temporary security-sensitive proof**, not harmless debug info.

### 10.2. Consistency across multiple servers

In multi-server or multi-region environments:

- Two nodes must never both accept an already-used code.
- Concurrent resend and verify operations must cleanly determine **which code version remains valid**.
- Failure counters must not reset when requests route between nodes.
- Expiration must use a trustworthy server time source and controlled shared state.
- When losing connection to the state store, never **fail open** by accepting codes without verifying validity.

These belong to authentication system consistency and cannot be fixed by adding frontend counters.

## 11. Each channel has its own risk model

| Channel | UX strengths | Primary risks | Controls to watch |
|---|---|---|---|
| **SMS OTP** | Ubiquitous, no separate app needed | SIM swap, number porting, phishing, delayed texts, delivery cost | Send limits, protect number changes, attempt caps, alternatives |
| **Voice call** | Helps users unable to use SMS in some cases | Call forwarding, voicemail, toll fraud, caller ID spoofing | Call limits, backup management, destination verification |
| **Email code/link** | Familiar, easy to use | Compromised mailbox, link forwarding, non-independent channel, phishing | Session/purpose binding, expiry, anti-replay; do not assume compliant OOB authenticator |
| **Push approval** | No code typing, can show transaction info | Push fatigue, blind approval, compromised device, delayed alerts | Challenge binding, number matching, context info, push limits |
| **App with protected cryptographic response** | Can verify device/credential more clearly | Device enrollment, device compromise, recovery, protocol flaws | Anti-replay, account and transaction binding, user verification |

Crucially, **the transport channel does not automatically prove an authentication factor**.

For example, email can **verify mail receipt or aid recovery** in some products. Yet that does not mean an email code carries the same assurance as a hardware key or an out-of-band authenticator meeting strict criteria in relevant standards.

### 11.1. SMS and phone numbers are a sensitive boundary

An SMS reaching a stored number does not prove the person holding the phone is the original account owner. Numbers can be SIM-swapped unlawfully, recycled, or tied to forwarding systems.

Therefore:

- Changing an OTP phone number must be treated as **changing a sensitive auth/recovery channel** whenever it affects sign-in authority.
- Never use a code sent to a **new number supplied by an unverified actor** to authorize changing the number without independent verification.
- Do not assume short TTLs and rate limiting completely eliminate SIM swap risk.
- For high-risk operations, consider phishing-resistant methods or stronger device protection.

### 11.2. Push fatigue and request limits

An adversary can trigger repeated push requests to frustrate or confuse users into tapping **"Approve."** Limiting push sends is a security control, not just load optimization.

Consider:

- Avoiding floods of approval prompts from the same session.
- Showing **service name, action, reasonable context**, and warnings not to confirm unfamiliar requests.
- Using **number matching or challenge matching** where suitable, instead of context-free approve buttons.
- Blocking approval once a challenge is canceled, expired, or replaced.
- Binding responses to the **exact registered credential and current request**; never trust an arbitrary client `approved=true` HTTP request.

**Number matching reduces some blind approvals yet does not eliminate phishing or social engineering.** For transactions, bind key business attributes rather than merely matching two numbers.

## 12. Denial of service and harassment: limiting without locking out real users

OTP protection rules can be turned around by adversaries to harm victims:

- Adversary repeatedly enters wrong codes to lock the account.
- Adversary triggers sends repeatedly to flood the user with SMS/pushes.
- Adversary triggers codes to high-toll numbers to drain service budgets.
- Adversary spawns junk challenges to slow gateways for legitimate users.
- Adversary abuses "account not found" errors to enumerate users.

A sound strategy combines:

1. **Cost and rate limits** across multiple sources, not just per account.
2. Error responses that avoid leaking unnecessary account info.
3. Temporary pauses or extra challenges instead of indefinite lockouts.
4. Accessible/recovery paths for legitimate users when channels fail.
5. Monitoring abnormal bursts without classifying every user behind a shared IP as an attacker.
6. Out-of-budget send blocks with early alerts on sudden transport cost spikes.

Anti-abuse policies must be tested alongside **accessibility**: someone needing extra time to read SMS or using a screen reader must not constantly time out because TTL ignores real needs.

## 13. Three illustrative scenarios for decision-making

### Scenario A — User does not receive SMS

**Context:** code has a three-minute TTL, carrier lags 90 seconds, user clicks "Resend" after 30 seconds.

Questions to resolve:

- Is the system resending the same code or generating a new code?
- Which message is valid if they arrive out of order?
- Is TTL extended or not?
- How many times may the user resend before waiting?
- If SMS keeps failing, is there a safe backup authentication path?

Solutions must be explicit in policy and clearly explained in the UI. Avoid spawning a new simultaneously valid code on every resend without managing concurrent code counts.

### Scenario B — Attacker guesses codes across multiple challenges

**Context:** each challenge permits five wrong tries, yet a new challenge can be created immediately once exhausted.

If failure counters live **only per challenge**, an adversary can open multiple challenges to accumulate hundreds of guesses. Short TTLs cannot stop this if attempts happen rapidly.

Design needs cumulative budgets by account and source, caps on creating new challenges, and cross-account detection to mitigate distributed attacks.

### Scenario C — User receives an uninitiated push

**Context:** phone alerts "Sign-in request" while the user is not signing in.

Safe behavior is **deny or do not approve**, inspect alert sources via official channels, and check account security for signs of compromise. Systems should rate-limit repeated pushes, log anomalous events, and never treat user non-response as approval.

Never instruct users to tap "Approve" just to silence notifications. An uninitiated request is an **investigation signal**, not an action to complete.

## 14. Mandatory test matrix for TTL, resends, attempts, and rate limits

Test only on **authorized environments and accounts**, using simulated codes or test channels; never spam SMS/calls to others' numbers.

| Case ID | Scenario | Expected result |
|---|---|---|
| T01 | Enter valid code while challenge `PENDING` and unexpired | Accepted per policy; marked used |
| T02 | Enter code after `expires_at` | Rejected even if client still shows timer remaining |
| T03 | Reuse an already accepted code | Rejected; no new session/confirmation created |
| T04 | Two concurrent requests with the same valid code | Only one request allowed to consume the challenge |
| T05 | Enter valid code belonging to another challenge/session | Rejected |
| T06 | Use login code for changing authentication method | Rejected for wrong purpose |
| T07 | Resend under same-code policy | Original TTL not silently extended |
| T08 | Resend under new-code policy | Old code immediately revoked; only valid code accepted |
| T09 | Old message arrives after new message | User gets clear guidance; old code rejected if replaced |
| T10 | Multiple wrong entries then click resend | Overall anti-guessing budget does not auto-reset |
| T11 | Exceed failure count of challenge | Rejected and bounded response applied |
| T12 | Rapidly create multiple challenges for same account | Issuance rate limits still apply |
| T13 | Exceed send quota in short window | Stops sending; appropriate feedback returned |
| T14 | Exceed quota per destination number across accounts | Destination anti-spam still enforces |
| T15 | Rotate IPs continuously to dodge counters | Account/destination and global limits still enforce |
| T16 | Login from crowded NAT network | Does not falsely lock entire network without extra evaluation |
| T17 | User unable to use SMS | Registered alternative method / safe recovery available |
| T18 | Push arrives after session canceled | Not accepted |
| T19 | Many pushes appear rapidly | Fatigue limits engage and blind approval rejected |
| T20 | Two nodes process verify and resend in parallel | Consistent state; never two codes valid against policy |
| T21 | SMS provider fails | Does not falsely log "user received"; stays within retry budget |
| T22 | Non-existent account | Does not leak unnecessary info via errors/code sends |
| T23 | Change OTP phone number | Requires policy-compliant change verification; never auto-trusts new number |
| T24 | OTP has leading `0` | Handled as fixed-length string without dropping leading `0` |

When testing, inspect **server responses, challenge state, counters, and event logs**, not just UI messages. Time-based tests should use simulated clocks or controlled test tooling rather than depending on real SMS latency.

## 15. Operations: what to measure to tune policy?

A secure policy should be monitored using **minimized data containing no secret codes**.

| Metric | Operational meaning | What to avoid when interpreting |
|---|---|---|
| Rate of codes expiring before entry | Are TTL/channels suitable? | Do not conclude every expiration is an attack |
| Time from send to verification | Latency and UX | Do not confuse gateway send time with user receipt |
| Resends per challenge | Delivery health and UI clarity | May stem from transport faults, not just user behavior |
| Wrong-code attempts | Guessing risk or code confusion | Do not assume every typo is fraud |
| Blocked challenges | Rate limits taking effect | Excessive blocks may signal false lockouts |
| Sends per account/destination | Spam and cost detection | Avoid storing raw phone numbers in broad-access dashboards |
| Denied/unanswered pushes | Fatigue and unauthorized requests | Do not treat every skipped case as an incident |
| SMS/voice costs | Detecting SMS pumping | May fluctuate by region and provider |
| Fallback method usage rate | Accessibility and channel reliability | Do not treat every recovery as an attacker |

Audit events to record may include `challenge_created`, `send_requested`, `delivery_failed`, `verification_failed`, `challenge_consumed`, `challenge_expired`, `resend_blocked`, and `rate_limit_applied`, with appropriate reference IDs.

**Never log OTP codes, token links, recovery codes, authenticator keys, or secret-bearing SMS content** in analytics logs, error logs, or support tickets.

## 16. Four-layer implementation checklist

- [ ] Challenges bind to the **exact account, session, purpose, and registered channel/method**.
- [ ] TTL is enforced **server-side** with consistent start and expiration timestamps.
- [ ] Canceled/expired/consumed challenges never re-validate on late delivery or client retry.
- [ ] Resend policy is documented: **send same code** or **replace old code with new**.
- [ ] Resends never create infinite lifetimes; old codes do not stay valid unintentionally.
- [ ] Failed entries are counted per challenge and **cumulatively** to stop spawning new challenges to dodge limits.
- [ ] Rate limits cover **sending, challenge creation, and verification** across multiple dimensions, not just one IP.
- [ ] Rate-limiting mechanisms cannot easily lock out another person's account indefinitely.
- [ ] Code consumption and session updates execute **atomically**, even across multiple servers.
- [ ] OTPs come from an appropriate cryptographic random generator; leading `0`s are preserved.
- [ ] Codes/secrets never appear in logs, tickets, analytics, or error responses.
- [ ] Changing recipient numbers/emails or push devices requires a dedicated flow, never trusting an unverified new channel.
- [ ] Push includes fatigue controls, context display, and exact challenge binding.
- [ ] Safe fallback/recovery paths exist when delivery fails, without lowering requirements for convenience.
- [ ] Tests cover expiration, out-of-order resends, exhausted attempts, spam, race conditions, and revoked accounts.
- [ ] Policy effectiveness is monitored and tuned based on risk and accessibility.

## 17. Practical exercises and discussion

**Exercise 1 — Choosing TTL.** A service normally sees low SMS latency, though occasionally texts arrive after one minute. Pick a trial TTL range, describe how to measure real data, how to show the timer, and how to handle late arrivals. Explain why **not just extending TTL endlessly**.

**Exercise 2 — Two resend modes.** Draw a timeline of three events: send code A, user clicks resend for code B, then message A arrives after B. For each strategy in section 6, mark which code is accepted, where TTL starts, and whether failure counts reset.

**Exercise 3 — Limiting code guessing.** A system allows five failures per challenge yet allows unlimited new challenges. Identify the bypass path and propose three differently scoped counters to stop abuse.

**Exercise 4 — Denial of service.** An adversary knows a victim's username and submits wrong codes repeatedly. Design a response protecting the account without permanently locking out the victim.

**Exercise 5 — Push fatigue.** A user receives 30 approval alerts in one minute without initiating login. Propose rate limits, context display, anomaly reporting, and why number matching is only a supplemental control.

**Exercise 6 — Sensitive transaction.** A code is created to confirm adding transfer recipient A, yet transaction details change to recipient B. Design server-side checks so the code cannot apply to another action; distinguish confirmation codes from transaction signatures.

**Exercise 7 — Race condition.** Two requests carrying the same valid OTP hit two servers simultaneously. Describe which state must be locked/synchronized and the expected single-use outcome.

**Exercise 8 — Compromised channel.** Compare consequences of SIM swap versus a compromised email mailbox for sign-in, recovery, and changing methods. Explain why TTL/attempt limits cannot stop an adversary who **receives the valid code**.

**Exercise 9 — Test matrix.** Pick at least eight cases from section 14, split evenly across expiry/resend/attempts/rate limits. Describe test data, expected decision, and permitted audit events.

**Exercise 10 — Accessibility policy.** A user relying on assistive technology needs more time to read alerts. Propose how to balance TTL, alternative methods, and security without assuming everyone reads SMS in a few seconds.

### Self-assessment questions

1. How does an out-of-band channel differ from proving possession of an independent authenticator?
2. Why is a code sent via email not automatically a compliant OOB factor?
3. Does OTP TTL equal login session TTL?
4. What happens when the client shows time remaining while the server already marked expiration?
5. How do resending the same code and issuing a new code differ?
6. Why must resending not extend a challenge indefinitely?
7. Why can an old code arriving after a new code easily cause confusion?
8. Why can a five-failure limit on one challenge be bypassed by creating new challenges?
9. What abuses beyond code guessing do send limits mitigate?
10. Why is IP not a suitable sole key for rate limiting?
11. What conditions prevent two concurrent requests from both consuming one OTP?
12. Why does a short SMS TTL still fail to stop someone controlling the number via SIM swap?
13. What risk does number matching reduce, and what does it leave unsolved?
14. Why must leading `0`s in codes be preserved?
15. When must method-change/recovery workflows apply instead of just resending codes?

## 18. Takeaways

- **Expiration, resends, attempt limits, and rate limiting are four mechanisms that must be designed together.** One strong control does not compensate for the other three.
- **TTL is enforced server-side**, not just by a UI timer; expired, used, or replaced codes must never be re-accepted.
- **Resends need a clear policy**: resend the same code or rotate to a new one; both require an overall deadline, send limits, and handling for delayed messages.
- **Wrong-entry budgets must prevent spawning new challenges to dodge limits**; send limits also reduce spam, costs, and push fatigue.
- **Every code/challenge must bind to the exact account, session, and purpose**; single-use consumption must update atomically across all nodes.
- **SMS, email, voice, and push carry distinct risks**; "another channel" does not automatically mean "an independent factor" or phishing resistance.
- **Good design needs both security and usability**: sensible fallbacks, minimized logs, and a test suite covering timing, resends, replay, concurrency, and rate limiting.
