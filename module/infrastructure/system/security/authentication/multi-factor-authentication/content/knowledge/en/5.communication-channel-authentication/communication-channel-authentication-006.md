# Latency, Message Loss, and Provider Dependencies

## 1. The problem in communication-channel authentication

A user signs in and the system sends a code via SMS. After 20 seconds, the phone still has received nothing. They click **Resend**, and a few seconds later both messages appear, with the earlier code arriving second. The user enters the first code and sees an error. This is not necessarily a code-generation algorithm bug: the issue may lie in **latency, delivery order, and how the system manages authentication requests**.

In multi-factor authentication (MFA), some methods use communication channels to deliver challenges or prompts to a registered device/account:

- **SMS OTP:** the code is sent via mobile carrier messaging infrastructure and an SMS service provider.
- **Voice call:** the code or verification prompt travels through PBX systems and telephone networks.
- **Push notification:** the authenticator app receives a request on the device via push infrastructure and responds using a dedicated mechanism.
- **Email containing a code or link:** the message travels over email infrastructure. *Do not automatically treat email OTP as a sufficiently strong independent MFA method*; whether it satisfies out-of-band authentication requirements depends on standards, policies, and mailbox protection.

This lesson belongs to the **Communication Channel Authentication** chapter in general MFA security, independent of product or programming language. We focus on three questions:

1. **Latency:** why do messages arrive late, and how must challenge validity windows be calculated?
2. **Loss or abnormal delivery:** if messages fail to arrive, arrive duplicated, or arrive out of order, how should the system behave?
3. **Provider dependencies:** when a carrier, email service, or push platform suffers an outage, how do we maintain legitimate access without weakening authentication?

**After this lesson**, you will be able to analyze an authentication challenge's delivery path, design sensible expiration and resend policies, identify single points of failure, propose controlled fallback channels, and build a test suite for delivery failures.

> **Core principle:** the system reporting "sent" does not mean the device received it; the device receiving the message does not mean the recipient is the account owner; and reading the message **does not equal** the user completing authentication.

## 2. Path of an authentication challenge

Distinguish the **authentication flow** from the **message distribution flow**. These two flows are related but have different success states.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Authentication Service
    participant Q as Queue / Dispatcher
    participant P as Channel Provider
    participant D as Device / Mailbox
    U->>A: Start MFA challenge
    A->>A: Create challenge_id, TTL, attempt limit
    A->>Q: Request message delivery
    Q->>P: Send via SMS / email / push / voice
    P-->>Q: Accepted send request (not authentication)
    P-->>D: Deliver message when possible
    D-->>U: Display code or confirmation prompt
    U->>A: Return code or approval for exact session
    A->>A: Check validity, binding, and anti-replay
    A-->>U: Success or rejection
```

An authentication attempt can have distinct milestones:

| Milestone | Meaning | Cannot be inferred |
|---|---|---|
| **Challenge created** | The service created a specific authentication request. | Message has left the system. |
| **Queued** | Request entered the outbound queue. | Provider has accepted it. |
| **Provider accepted** | Messaging provider accepted the request via API/protocol. | Message definitely reached the user's device. |
| **Sent / submitted** | Message entered transport infrastructure. | User saw or read it. |
| **Delivered** (if reported) | Provider reports reaching a destination per its definition. | Account owner received, understood, and consented. |
| **Challenge verified** | Authentication service verified matching proof for the challenge. | All post-sign-in actions are safe. |
| **Expired / canceled / failed** | Request expired, was canceled, or could not complete. | All other active sessions were revoked. |

A **delivery receipt** is an operational signal, not authentication proof. Depending on the carrier, app, or mail system, a "delivered" status may be absent, delayed, or mean different things. Never use it in place of verifying a code or cryptographic signature.

### 2.1. Delivery channel and response channel

In SMS OTP, users typically **enter the code into the initial sign-in session**; the SMS channel only delivers the code. With push, the authenticator app may **reply over a separate channel** with a challenge-bound response. These two approaches carry different risks:

- **Copyable codes:** users can be tricked into entering codes on a fake page while an attacker relays them within the validity window.
- **Push approval:** users can be deceived or harassed by multiple prompts; requires context display, number matching, or appropriate challenge-binding mechanisms.
- **Phishing-resistant cryptographic methods:** such as WebAuthn/FIDO2, binding proof to the exact verifier rather than relying on codes enterable on any site.

The reliability of **message delivery** and the trustworthiness of **authentication proof** must be evaluated separately.

## 3. Where does latency come from?

The time from when a user requests MFA until they can respond consists of several segments:

\[
t_{\text{total}}
= t_{\text{challenge creation}}
+ t_{\text{queue}}
+ t_{\text{provider handoff}}
+ t_{\text{network and device}}
+ t_{\text{user response}}
+ t_{\text{verification}}
\]

This is an analytical decomposition for observation, not a guarantee that stages are always cleanly measurable in isolation.

| Stage | Common delay causes | Data to observe |
|---|---|---|
| Challenge creation | Identity service overloaded, slow state store. | Challenge creation time, internal errors. |
| Queue | Backlog, under-provisioned workers, rate limits. | Queue age, wait time, unprocessed item count. |
| Provider handoff | Slow API, retries, throttling, DNS/TLS/routing. | Response latency, error codes, throttling rate. |
| SMS/voice infrastructure | Carriers, roaming, congestion, spam filtering, coverage gaps. | Delivery receipts if available, breakdown by route/region. |
| Email infrastructure | Greylisting, SMTP retries, spam/quarantine, full mailbox. | SMTP handoff, bounces, estimated delivery time. |
| Push infrastructure | Push service, expired tokens, device network, battery saver mode. | Token errors, provider ack, app ack if supported by design. |
| User | Offline, phone locked, late code entry, notification confusion. | Creation-to-response duration, expiration rate. |
| Verification | Used-state check, challenge validation, anti-abuse checks. | Success/failure outcomes by type, verifier latency. |

A system might send an SMS in 100 ms server-side while the user receives it dozens of seconds later or longer. **Provider API response time is not end-to-end delivery time**.

### 3.1. Do not measure only averages

Suppose a service has hypothetical delivery times:

| Metric | Illustrative value |
|---|---|
| Median (p50) | 3 seconds |
| p95 | 28 seconds |
| p99 | 85 seconds |
| Rate missing delivery confirmation | 2% |

Saying only "messages arrive in a few seconds on average" leads operations to overlook users waiting much longer. For methods with expiring codes, **tail percentiles p95/p99** matter more than a single average.

These figures are solely for practicing analysis, **not real-world benchmarks for SMS/email/push**. Measure on your organization's own service, providers, regions, and devices.

## 4. Challenge expiration and the risk of late messages

A challenge typically has a *time-to-live* (TTL) and an expiration timestamp. For **codes generated and sent by the service**, expiration should be enforced verifier-side based on challenge issuance/creation time per policy. Never let providers or devices arbitrarily extend validity.

Example **illustrative policy**: code has a 120-second TTL from challenge creation.

```text
t =   0s   Challenge created, 120s TTL starts
t =  45s   Queue hands request to provider
t =  80s   Phone receives SMS
t = 110s   User submits code
t = 120s   Expires per verifier

-> At t=110s, code is still valid; at t=121s it is expired,
   even if the user only read the text at t=118s.
```

**Formula for remaining time** when the user receives the message:

\[
t_{\text{remaining}}
=\max(0,\ t_{\text{expires}}-t_{\text{received}})
\]

In the example above, the user receives it at second 80 and has only **40 seconds** left, not 120 seconds. Network delays and interaction time eat into the effective window.

### 4.1. Why not set TTL too long?

Extending TTL gives late recipients more time, but simultaneously:

- Shoulder-surfed or phished codes remain useful longer.
- Multiple unexpired codes may coexist if resend policy is unclear.
- Canceling challenges when the user switches devices or aborts login becomes more critical.

TTL should match risk, delivery performance, and applicable standard requirements; the 120-second figure here is **not a mandatory value for all services**.

### 4.2. Why not set TTL too short?

If TTL is 15 seconds while p95 delivery is 28 seconds, a large share of legitimate users may **have no chance to enter the code in time**. They will hit resend, increasing system load, provider costs, and potentially triggering anti-abuse limits.

The right fix is not necessarily stretching TTL indefinitely: reduce queue latency, pick suitable routes, support delivery-independent methods, and provide strong recovery paths.

**Distinction:** TTL of a **server-issued, channel-delivered code** differs from the time step of **app-generated TOTP**. TOTP has its own rules for counters and acceptance windows; you cannot copy an SMS resend policy verbatim onto TOTP.

## 5. Loss, duplication, and out-of-order arrival

Asynchronous communication infrastructure does not guarantee every message arrives exactly once, on time, and in order. There are at least four cases:

1. **Lost:** no message reaches the device before expiration.
2. **Late:** an old code arrives after the challenge expired or was canceled.
3. **Duplicate:** the exact same message is delivered repeatedly due to service or provider retries.
4. **Out of order:** a newer code arrives before an older code despite the newer request being created later.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Service
    participant P as Provider
    U->>A: Request code A
    A->>P: Send A (delayed)
    U->>A: Resend
    A->>P: Send B
    P-->>U: Code B arrives first
    P-->>U: Code A arrives later
    Note over A,U: Only the challenge state policy decides which code remains valid
```

The service must clearly define **what resend means**, for example:

- **Resend the same challenge/code** within the validity period so the user receives it, with rate limits. Pros: reduces A/B code ambiguity; must control duplicates and code-exposure windows.
- **Create a new challenge/code and invalidate the old one**. Pros: clear state if well designed; cons: out-of-order delivery can cause the user to enter the old code and be rejected.
- **Issue a new code while keeping multiple old codes valid in parallel:** easily widens the guessing surface and complicates state control; should not be the default.

There is no rule saying "every system must resend the same code." What matters is **a consistent, tested policy communicated clearly to users that never allows unbounded simultaneously valid challenges**.

### 5.1. Bind codes to the exact request

Each authentication attempt should have a **challenge ID** or equivalent state tied to the exact account, appropriate session/operation, and expiration. The verifier validates the code only within the permitted context.

If the user clicks resend, refreshes the page, or opens two tabs at once, the service must clearly decide which challenge remains valid. Never let a code from one login flow accidentally verify another flow, especially when switching accounts or performing sensitive actions.

### 5.2. Preventing bulk resending

A "Resend" button needs:

- A minimum cooldown interval before resending.
- Request caps per account, session, and appropriate anti-abuse signals.
- Clear messaging that *delivery may be delayed*, discouraging repeated clicks.
- Backend **idempotency/deduplication** so network retries do not spawn dozens of SMS or calls.
- Cost caps and anomaly alerts to reduce **SMS pumping/toll fraud** risk.

**Send-side idempotency** does not guarantee the provider delivers exactly one copy: a request accepted by the provider whose response was lost by the client may be retried. Design for duplicates at every stage.

## 6. Types of provider dependencies

A message does not "fly straight" from the authentication service to the user. It passes through many parties.

| Channel | Typical dependency points | Common failures | Security characteristics to consider |
|---|---|---|---|
| **SMS** | SMS gateway provider, transit aggregators, terminating carrier, SIM/number, device. | Routing delay, message filtering, roaming, no signal, sender blocking. | SIM swap, number takeover, message interception/reading, code phishing. |
| **Voice call** | PBX/voice provider, telephone trunking, voicemail, device. | Unanswered, call forwarding, call filtering or dropped connection. | Weak voicemail, call forwarding, tricking user into hearing/reading codes. |
| **Email** | Sending service, DNS, SMTP relay, receiving server, spam filter, mailbox. | Greylisting, bounce, spam/quarantine, full mailbox, mail queue delay. | Compromised mailbox, spoofed links, weak independence from recovery channel. |
| **Push** | Identity system, platform push service, app, Internet, token, and OS. | Invalid token, app uninstalled, device offline, battery saver, notifications disabled. | Push fatigue, accidental confirmation, device/session compromise risks. |
| **Verification link** | Link delivery path and browser/app opening the link. | Delayed link, blocked, or opened on another device. | Link can be forwarded, auto-scanned, leaked in logs or previews. |

A **sending provider** may report success even though the **terminating carrier** fails to deliver on time; a push service may accept a request while the phone is offline. Distinguish responsibility boundaries before diagnosing.

### 6.1. Shared dependencies across providers

Using two different SMS providers does not guarantee **two independent paths** if both ultimately rely on:

- The same mobile carrier or transit route.
- A shared network/cloud region.
- A shared authorization system or API key.
- A shared DNS service or infrastructure provider.
- The very same user phone number currently out of coverage or hijacked.

True redundancy must examine **shared failure domains**. Failing over from SMS Provider A to SMS Provider B helps when Provider A's API breaks, but not when the user lost their phone, their SIM is locked, or an attacker ported the number.

## 7. Security risks accompanying communication channels

Fast and reliable message delivery is **not enough** to prove a strong authentication method. Channels can be abused in different ways:

| Threat | Example | Defensive measure |
|---|---|---|
| **Phishing and code relay** | Fake page asks user to enter just-received SMS OTP. | Warn not to share codes, protect sessions; prioritize phishing-resistant cryptographic MFA for critical accounts. |
| **SIM swap / number porting** | Attacker gains control of the phone number. | Do not rely on SMS for high-assurance needs; scrutinize number changes/device enrollment and recovery. |
| **Email compromise** | OTP mailbox is also the account's password-reset channel. | Do not automatically count email as an independent factor; separately protect email and recovery workflows. |
| **MFA fatigue / push bombing** | Dozens of push prompts push the user into mis-tapping Approve. | Only approve self-initiated requests; number matching/context and rate limits where appropriate. |
| **Codes still valid when arriving late** | Old message arrives after user initiated a new login. | TTL, challenge binding, invalidating old challenges, and anti-replay. |
| **Code guessing attacks** | Submitting many random OTP guesses within TTL. | Rate limiting, attempt caps, sensible temporary lockouts, alerts. |
| **Messaging abuse** | Bad actors trigger mass SMS/calls to high-toll numbers. | Anti-automation, quotas, cost caps, route monitoring, anomaly blocking. |
| **Leaks inside delivery systems** | OTP codes written to API logs, queues, analytics, or dashboards. | Minimize plaintext storage, restrict permissions, mask codes/addresses, apply TTLs and deletion policies. |

Never send **a password and OTP in the same message** or accept codes from an arbitrary login session. An SMS code is also not a **transaction confirmation** mechanism unless bound to the specific transaction being approved and context the user can inspect.

### 7.1. Email OTP does not automatically ensure a second MFA factor

Email is a common channel for address verification, alerts, or account recovery. However, users can open email from the exact compromised device and session; the mailbox is often also the recovery channel for many services.

In NIST SP 800-63B digital identity guidance, **email must not be used as an out-of-band authentication mechanism** under the standard's requirements. That does not mean email can never be used to **verify address control** or send alerts; simply do not equate those purposes with an MFA authenticator meeting required assurance. When designing formal policy, read **the exact applicable standard edition** and organizational requirements.

### 7.2. SMS/voice channels have inherent limits

The public switched telephone network (PSTN) carries risks such as SIM swap, number transfer, forwarding, or call interception. A carrier reporting delivery does not prove the intended recipient controls the number or device. Modern standards account for these limits when defining assurance levels.

Using SMS/voice where necessary requires dedicated risk management; do not infer that adding another SMS provider makes the mechanism **phishing-resistant**. Where services permit, methods like passkeys/WebAuthn with user verification typically reduce code-delivery dependence and offer stronger phishing resistance.

## 8. When providers fail: what are the safe options?

An SMS, email, or push outage can block legitimate users from signing in. That is an **availability** issue, yet solving it by disabling MFA for everyone creates a **security incident**.

```mermaid
flowchart TD
    A["User does not receive challenge"] --> B{"Timeout or provider issue?"}
    B -->|"Unclear"| C["Check delivery status and retry limits"]
    B -->|"Confirmed outage"| D["Activate approved fallback workflow"]
    C --> E{"Message arrives before expiration?"}
    E -->|Yes| F["Verify exact challenge, anti-replay"]
    E -->|No| D
    D --> G{"Registered, sufficiently strong backup method available?"}
    G -->|Yes| H["Let user use that method"]
    G -->|No| I["Identity-verified recovery / controlled support"]
    F --> J["Issue session per policy"]
    H --> J
    I --> K["Never auto-drop MFA; log and monitor"]
```

### 8.1. The *fail closed* principle

If the system cannot verify a required factor, **do not issue an MFA-equivalent session** just because a provider is down. Distinguish:

- **Failed to send challenge:** no authentication evidence exists.
- **No delivery receipt received:** do not automatically conclude the code never arrived.
- **Push provider temporarily down:** never flip "pending" state to "approved."
- **Verifier or replay state store unavailable:** cannot assume an OTP has never been used.

*Fail closed* does not mean abandoning users. Systems can provide **pre-registered sufficiently strong backup methods**, or verified, approved recovery workflows. The point is never turning technical failure into unauthenticated access.

### 8.2. Switching channels can lower assurance

For instance, an admin account uses a security key with user verification. When the key has an issue, the system lets them switch straight to email OTP with no extra checks: attackers may deliberately exploit that fallback path. Policy must specify **the assurance level of each alternative method**, not just whichever delivers fastest.

If both SMS and email depend on the same recovery phone/mailbox, that combination can create a **single point of failure**. For privileged systems, design redundancy using sufficiently trustworthy independent authenticators rather than two notification channels of the same weak mechanism.

### 8.3. What must NOT be done to "fix" an outage

- Do not extend OTP TTL or attempt counts indefinitely.
- Do not default authentication to success on timeout.
- Do not create MFA-exempt accounts/sessions organization-wide without an approved process and strict limits.
- Do not send codes to a new phone number/email simply because the user asks during an outage.
- Do not ask users to read OTPs or supply seeds/QRs to support staff.
- Do not unconditionally extend expired sessions to avoid triggering MFA again.
- Do not allow support staff to reset factors based solely on easily found info or "urgency" pressure.

## 9. Designing a reliable delivery system

An architecture must treat message sending as an **asynchronous task that can fail**, while authentication maintains clear, consistent state.

| Component | Responsibility | Critical rules |
|---|---|---|
| **Challenge service** | Generates codes/challenges; binds account, session, TTL, and attempt limits. | Never trust send status as authentication proof. |
| **Queue / dispatcher** | Orchestrates outbound requests. | Monitor queue age, bounded retries, avoid excessive sensitive data storage. |
| **Provider adapter** | Interacts with SMS/email/push/voice; normalizes errors. | Distinguish provider accepted, rejected, timeout, throttled. |
| **Verifier** | Checks codes/signatures/responses and policy. | Anti-replay, exact challenge binding, atomic state updates. |
| **Rate-limit / abuse controls** | Limits code issuance, resends, wrong entries, and costs. | Never let retries or failovers bypass quotas. |
| **Observability** | Collects metrics, alerts, and controlled logs. | Never log plaintext OTPs, seeds, credentials, or sensitive content. |
| **Recovery service** | Manages backup methods, replacement, and revocation. | Enforces identity verification and auditing at required assurance. |

### 9.1. Retries must be bounded

Systems can retry on **transient** errors: timeouts, rate limits, or overloaded delivery infrastructure. However, they must:

1. Bound retry count and maximum wait time.
2. Use backoff and jitter where appropriate to avoid thousands of requests hammering back at once.
3. Never dispatch an already **expired** challenge as if still valid.
4. Distinguish transient errors from permanent failures, such as an invalid phone number.
5. Respect shared quotas when switching to another provider.
6. Use idempotency keys/deduplication when supported by APIs, while still designing for duplicates.
7. Never generate unbounded new codes simply because a network send timed out.

If a provider times out **after accepting the request**, the sender cannot be sure it was not sent. Retries can create duplicates; the fix is designing tolerance for duplicate messages rather than assuming "exactly once" infrastructure.

### 9.2. Circuit breaker and failover

When one provider has high error rates, the dispatcher can temporarily stop calling that route (*circuit breaker*) and pick a tested backup route.

**Limitation:** failover is an availability solution, not a new authentication method. Rules for challenges, TTL, replay, data protection, and assurance level must **stay consistent** regardless of which provider carries the message.

Verify whether the backup route is truly infrastructure-independent or shares the same carrier/cloud. If the fault is that the user's device is offline, rotating across three push providers will not make the notification arrive.

### 9.3. Embracing uncertain delivery states

In distributed networks, sometimes you cannot immediately tell whether a message **arrived or not**. A provider may drop the callback connection or report `delivered` late. Do not mark "definitely lost" just because no receipt appeared after a few seconds.

Designs should include internal states like `PENDING`, `SUBMITTED`, `DELIVERY_UNKNOWN`, `DELIVERY_FAILED`, `VERIFIED`, `EXPIRED`, `CANCELED`. However, **VERIFIED** must come from proof verification at the verifier, not from a delivery webhook.

A workflow already `VERIFIED` or `CANCELED` must never revert to "unverified" or "pending" simply because a late delivery receipt arrives; separate **challenge state** from **delivery state**.

## 10. Measuring and monitoring: do not equate send success with login success

A telemetry dashboard should track **both channel quality and authentication outcomes**:

| Metric group | Examples | How to interpret |
|---|---|---|
| **Latency** | Time from create → provider handoff; create → delivery if measurable; create → verify. | Analyze p50/p95/p99 by channel and region. |
| **Delivery** | Accepted/rejected rates, errors, bounces, invalid tokens, missing receipts. | Depends on each provider's definitions; never treat receipts as proof. |
| **Authentication** | Rates of verified, expired, canceled, and wrong-code challenges. | Actual success and user experience. |
| **Retry/resend** | Resends per challenge, queue age on retry. | Spots delivery delays and load spikes. |
| **Providers** | API latency, throttling, 5xx errors, failover frequency. | Evaluates SLAs and route-level failure points. |
| **Anti-abuse** | Requests per account/number, abnormal costs, denied pushes. | Separates technical outages from attacks. |
| **Recovery** | Backup method usage rate, reset requests, recovery time. | Checks accessibility without lowering security. |

**Example of a meaningful metric:** "98% of code requests were verified within policy expiration" is much closer to user experience than "99.9% of SMS API calls returned HTTP success." Both still need context: users may abandon login for reasons unrelated to delivery.

### 10.1. Alerts need grouping

If message delivery rates drop, check whether it is:

- Failure of **one provider or one route**, or across all providers?
- Only one region, one carrier, or one device type?
- Sudden challenge surge from **SMS pumping** or a retry storm?
- Auth API, queue, database, or session errors mistaken for channel failures?
- Timing coinciding with a large OTP blast, deployment event, or third-party outage?

Never log OTPs, seeds, secret-bearing content, or full contact addresses merely for query convenience. Log pseudonymous challenge IDs, normalized states, provider routes, timestamps, and necessary error codes with proper access controls and retention.

## 11. User experience and accessibility

Even a strong technical design can fail if the UI causes users to hammer resend or leaves them unsure what to do.

**Helpful practices:**

- Show **"Code requested"** instead of asserting **"Sent to phone"** before delivery evidence exists.
- Inform users that messages may arrive late; enable the resend button only after a sensible cooldown.
- Display **remaining time** based on server challenge state, rather than assuming TTL starts on page reload.
- Clearly explain if resending **invalidates the old code**, e.g., "Only the newest code is valid."
- Limit failed entries while providing helpful messages so users know when they can retry.
- Offer registered backup methods **without requiring lower authentication assurance**.
- Mask phone numbers or emails, e.g., showing only a partial destination.
- Provide options for users unable to hear calls, receive SMS, use smartphones, or read notifications; avoid forcing personal phone numbers where alternatives fit.

### Avoid confusing users with contradictory messages

If SMS A is still in transit while the service already generated code B and invalidated A, users need to know code A is no longer valid. If the system chooses to resend **the same code**, do not display "a new code was generated." Consistency between **backend policy** and **UI copy** sharply reduces wrong-code entries.

### Beware of spoofed messages

Messages sent to users can state **purpose and warnings**, e.g., "Do not share this code with anyone." Yet messages alone cannot stop phishing. Attackers can spoof SMS sender names or email display names. Encourage users to open apps/websites from trusted bookmarks rather than clicking unfamiliar links.

## 12. Runbook when an MFA delivery channel is disrupted

When many users report missing codes, operations should proceed in order:

1. **Scope the incident:** SMS, voice, email, or push; region/carrier, account group, app version.
2. **Classify the fault:** challenge not created, queue backed up, send API errors, uncertain delivery, or verifier rejecting codes?
3. **Measure timing:** inspect p95/p99 and queue age against TTL, not just HTTP success.
4. **Protect the system:** enforce quotas, stop resend storms, watch for abuse, and lock provider admin access if compromise is suspected.
5. **Switch routes if available:** fail over only to approved providers/routes while preserving auth policy, rate limits, and anti-replay.
6. **Support users:** publish accurate incident status, guide toward registered strong backups and controlled recovery.
7. **Do not downgrade:** never broadly disable MFA, never send codes to unverified new addresses, never accept expired challenges.
8. **Recover and review:** monitor backlog as providers recover, cancel sending already-expired messages, inspect late arrivals, and complete root-cause analysis.

**Nuance to watch:** if a provider recovers while the queue holds 10 minutes of stale messages, do not flush expired codes onto users' phones. That creates noise, spikes wrong-code entries, and erodes trust in authentication alerts. Prune **stale queue items** against TTL/challenge state before resuming dispatch.

## 13. Pre-deployment test matrix

Tests should run in a **lab environment** using authorized test accounts/addresses and a mock or sandbox provider where possible. There is no need to blast real bulk SMS/calls.

| Scenario | Simulation | Expected result |
|---|---|---|
| **Fast delivery** | Message arrives and user replies within TTL. | Challenge verified only after valid proof. |
| **Provider timeout** | API returns no response though request may have been accepted. | System does not assume unsent; retries bounded and duplicate-tolerant. |
| **Delayed delivery** | Code arrives right near expiration. | Verifier checks exact expiration without unconditional extension. |
| **Arrives after expiration** | Message arrives when challenge is already `EXPIRED`. | Code rejected; UI guides creating a new valid request. |
| **Lost message** | Provider errors or device never receives. | Never auto-succeeds; policy-compliant retry/fallback offered. |
| **Duplicate delivery** | Two copies of the same challenge arrive. | Does not allow two OTP uses; anti-replay holds. |
| **Out-of-order arrival** | New message arrives before old message. | Only the code valid under policy is accepted. |
| **Repeated resends** | User clicks repeatedly; network retries. | Quotas, cooldowns, idempotency, and abnormal cost protection hold. |
| **Consecutive wrong OTPs** | Submit invalid dummy codes within test limits. | Rate limits, safe messages, never leaks correct code. |
| **Cross-challenge submission** | Use code from Session or Account A in Session B. | Rejected due to binding mismatch. |
| **Push with no response** | Provider accepts request while app is offline. | Challenge remains pending/expired, never treated as approved. |
| **Provider outage** | Disconnect SMS/push adapter in lab. | Switches to allowed route/method; never auto-drops MFA. |
| **Shared infrastructure outage** | Two providers fail on a shared dependency. | Detects ineffective failover; uses controlled recovery. |
| **Late delivery receipt** | Delivered callback arrives after `VERIFIED` or `EXPIRED`. | Does not corrupt authentication state. |
| **Number/address change** | Request sending codes to a new target. | Requires factor-update verification; never blindly sends. |
| **Valid recovery** | User loses device but holds backup factor. | Legitimate access at required assurance; change logged. |

At minimum, test **valid – invalid – expired – duplicate – out-of-order – provider loss – recovery**. Delivery testing does not replace security assessment of the method itself, especially phishing resistance and factor independence.

## 14. Three decision scenarios

### Scenario A – SMS arrives after 95 seconds

The service sets a 120-second TTL. Queuing takes 50 seconds, the provider takes 45 seconds, and the user needs 35 seconds to open the text and type the code.

**Analysis:** total time is `50+45+35=130` seconds, exceeding the 120-second TTL. Rejecting the code matches expiration rules, yet the UX reveals the system handles latency tails poorly.

**Action:** cut queue wait times, inspect routing/provider performance, guide rate-limited resends, or offer alternative methods. Never stretch TTL indefinitely.

### Scenario B – Both SMS providers fail together

Operations switches from SMS Gateway A to B, yet texts still fail to reach users on one specific mobile carrier.

**Analysis:** A and B may share transit routes or the fault lies in the terminating carrier. Switching providers **does not mean** switching failure domains.

**Action:** inspect actual routing, stop flooding extra codes, and rely on independent registered backups or appropriate recovery workflows.

### Scenario C – Continuous pushes when user is not signing in

A user receives repeated confirmation prompts at night despite solid Internet connectivity.

**Analysis:** this is not necessarily a delivery error; it could be **MFA fatigue** or unauthorized login attempts. Improving push delivery reliability does not address that threat.

**Action:** deny uninitiated requests, report the event, inspect logins/credentials, and consider challenge binding, number matching, or phishing-resistant cryptographic methods.

## 15. Design and operations checklist

- [ ] Distinguish **send request**, **provider accepted**, **delivery**, and **challenge verified**.
- [ ] Enforce verifier-controlled TTL with clear start time and cancellation conditions.
- [ ] Define resend policy: **same code** or **new code invalidating the old one**.
- [ ] Handle lost, duplicate, late, out-of-order messages, and delayed callbacks.
- [ ] Bind OTPs/challenges to account, session, and purpose with anti-replay.
- [ ] Cap wrong entries, code generation, resends, retries, and sending costs.
- [ ] Monitor p95/p99 latency, queue age, route errors, and actual verification success.
- [ ] Analyze dependencies across providers, carriers, push platforms, deployment regions, and single points of failure.
- [ ] Have policy-compliant failover or fallback methods that **do not lower assurance**.
- [ ] Enforce identity verification and auditing for recovery/number change/device replacement.
- [ ] Provide safe user guidance, accessibility support, and discourage rapid code resending.
- [ ] Never log OTP codes, seeds, tokens, sensitive contents, or full contact addresses in routine logs.
- [ ] Test incidents in authorized environments and plan backlog handling when services recover.

## 16. Self-assessment questions and references

**Review questions:**

1. Why does HTTP 200 from an SMS API not prove the user received the OTP?
2. How do queue latency and user typing time affect effective TTL?
3. What errors arise from out-of-order messages if resending always creates a new code?
4. Why must delivery receipts not replace code verification?
5. Are two different SMS providers guaranteed to be independent across all outages?
6. How can retries on provider timeout create duplicates?
7. What limits must remain intact when failing over to another provider?
8. Why can turning off MFA during an outage turn an availability issue into a security incident?
9. What are key differences between relayable SMS codes and a WebAuthn authenticator?
10. Which metrics help distinguish provider outages, verifier errors, and users abandoning login?
11. Why should email OTP not be assumed to be a sufficiently strong independent MFA factor?
12. When a provider recovers while the queue holds many expired codes, how should they be handled?

**References:**

- [NIST SP 800-63B – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): out-of-band authentication mechanisms, communication channel limits, assurance requirements, and authenticator management.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): SMS, email, push, phishing, recovery design, and failure handling.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): rate limiting, authentication responses, and abuse protection.
- [CISA – Multifactor Authentication](https://www.cisa.gov/mfa): MFA selection and promoting phishing-resistant methods.
- [FIDO Alliance – Passkeys](https://fidoalliance.org/passkeys/): cryptographic methods reducing reliance on relayable code messages.

**Conclusion:** authenticating via SMS, voice, email, or push depends on a chain of asynchronous systems. Messages can be delayed, lost, duplicated, or reordered; providers can fail right when users need to sign in. Proper design must **keep a strict boundary between delivery and verification**, handle time-limited challenges with consistent state, rate-limit retries/abuse, monitor end-to-end latency, and prepare sufficiently strong backup methods. **Never assume a user is authenticated simply because a channel failed.**
