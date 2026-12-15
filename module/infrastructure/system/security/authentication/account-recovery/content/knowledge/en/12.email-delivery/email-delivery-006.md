# Recovery email provider failure

An account recovery request may be properly accepted by the application yet the email still never reaches the user. The mail provider can go down, throttle traffic, reject sender configuration, or accept a message and drop the connection before returning a response. If these situations are handled by endlessly issuing new tokens or skipping verification steps, an operational outage can become an account takeover incident.

This lesson belongs to the **Email Delivery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module. Its scope is designing recovery email delivery flows when providers fail, for scenarios where users lose a password, MFA, passkey, or authenticator device. The goal is to maintain controlled recoverability, protect single-use tokens, and uphold identity assurance levels and session policies.

After this lesson, you can:

- Distinguish request acceptance, provider send acceptance, delivery, and recovery completion.
- Classify errors to decide between retrying, reconciling, halting sends, or failing over providers.
- Design outboxes, queues, submission deadlines, and load limits aligned with token lifecycles.
- Handle uncertain outcomes and duplicate or late webhooks without granting extra recovery privileges.
- Communicate outages and offer alternative paths without lowering verification requirements.

## 1. Four outcomes that must not be merged into one

A successful API return does not mean the user received the email. Distinguish the milestones:

| Milestone | What is known | What cannot be concluded yet |
|---|---|---|
| Application accepts | Recovery intent was durably persisted or handled per policy | A matching account exists and the email will arrive |
| Provider accepts | Provider accepted the send request per their contract | The message reached the receiving server or inbox |
| Delivery event received | There is proof of delivery to the receiving system per the provider's event meaning | The user read it or is the legitimate account owner |
| Recovery completed | Token, proof, and final action were accepted by the server | All external sessions were automatically handled if no matching mechanism exists |

A "delivered" event usually relates to the receiving system accepting the message, not a guarantee it entered the inbox. An "opened" event can be caused by automatic image loading or scanning tools. Do not use them to verify identity, consume tokens, or grant password-change privileges.

Delivery state and security state must be stored separately. A late bounce webhook must not automatically undo a completed password change; a delivered event must not reopen an expired token.

## 2. Security invariants when a provider fails

The design must preserve the following conditions even when email service is slow or down:

1. The destination comes from a verified channel in the right account's profile.
2. Retrying the same send command does not automatically create new tokens or recovery privileges.
3. Token expiration and attempt counters are never reset due to send failures.
4. Tokens that are used, revoked, or no longer valid for the current security version must be rejected upon redemption.
5. Switching providers does not change the account, purpose, recipient address, or verification requirements.
6. Email outages do not automatically permit removing MFA, replacing passkeys, or changing recovery email.
7. Do not revoke a victim's sessions merely because someone else initiated recovery during a delivery outage.
8. Public responses do not disclose whether an email belongs to an account, bounced, or is on a send blocklist.

Email availability and identity assurance are related but distinct problems. When sending or verifying safely is temporarily impossible, the system may have to defer recovery; never manufacture privileges just to make the flow look successful.

## 3. Classifying failures before deciding to retry

Do not apply a single rule like "retry all errors three times". Classify based on protocol, error type, blast radius, and whether evidence shows the provider received the message.

| Error group | Example | Primary handling |
|---|---|---|
| Temporary pre-send failure | DNS, connection failure, service temporarily unavailable | Bounded retry; evaluate provider-wide impact |
| Rate limiting | HTTP 429 or provider quota signal | Shed/pace load, respect appropriate wait times and send budgets |
| Configuration or permission error | Wrong credentials, unapproved sender, sending account suspended | Halt futile retry loops and alert operations |
| Message rejection | Invalid payload, template error, explicitly rejected address | Analyze root cause; do not endlessly repeat identical request |
| Uncertain outcome | Timeout after sending request, process crash after network call | Reconcile or retry per idempotency contract |
| Asynchronous bounce or complaint | Receiving system rejects after provider accepted | Update delivery health and apply send policy |
| Security incident at provider | Credential leak or potential exposure of token-bearing content | Handle as a security incident, not merely traffic failover |

HTTP 4xx does not mean all errors are non-retryable; 429 is an example needing special handling. In SMTP, 4xx responses usually mean temporary rejection and 5xx mean permanent rejection for the current transaction, yet detailed codes and context must still be inspected to separate recipient errors from sender configuration errors.

A single rejected recipient address should not trip a circuit breaker halting all provider email. Conversely, widespread sender authentication errors must not be treated as per-user failures that keep filling the queue.

Do not log raw provider responses if they might contain addresses, mail content, or recovery links. Normalize error codes and keep sensitive diagnostic data under restricted access.

## 4. Durably recording send intent and decoupling from user requests

Sending email synchronously inside an HTTP request ties response latency to the provider and easily creates differences usable for account enumeration. One pattern is writing the challenge and send intent to the database, then handing work off via an outbox and queue.

```mermaid
flowchart TD
    A[Recovery request] --> B[Check policy and limits]
    B --> C[Write challenge and outbox in transaction]
    C --> D[Generic public response]
    C --> E[Dispatcher picks up send job]
    E --> F[Check deadline and security state]
    F --> G[Call configured provider]
    G --> H{Outcome}
    H -->|Accepted| I[Record provider message ID]
    H -->|Temporary error| J[Schedule bounded retry]
    H -->|Uncertain| K[Reconcile state]
    H -->|Cannot continue| L[Stop or escalate to operations]
```

A conceptual model:

```text
RecoveryChallenge
  challenge_id
  account_id
  purpose
  channel_id
  channel_version
  security_version
  token_digest
  expires_at
  state

RecoveryDelivery
  delivery_id
  challenge_id
  verified_destination_reference
  encrypted_payload_reference
  template_version
  send_deadline
  state
  next_attempt_at
  attempts_total
  version

ProviderAttempt
  attempt_id
  delivery_id
  provider_id
  provider_idempotency_key
  provider_message_id
  outcome
  error_class
  started_at
  finished_at
```

Outbox and challenge records must stay consistent within the chosen storage boundary. Do not mark "sent" just because an entry was added to a queue, and do not hold a database transaction open across a network call to a provider.

A consumer re-receiving an event must not create a new challenge. A stable delivery ID distinguishes one send intent from multiple attempts to deliver that intent.

### 4.1. Retaining tokens for retries without sprawling storage

If only the token digest is stored, the system cannot reconstruct the raw token to retry with identical content. One option is storing the send payload encrypted with a short retention period, or referencing a secrets store with restricted access.

Define who may decrypt, when payloads are deleted, and how queues, dead-letter queues, backups, and support tools are protected. Raw tokens should not appear in error messages, dashboards, or operational tickets.

Providers must receive the content needed for sending, so the trust boundary includes data they process. Do not treat encrypting the payload in your application database as eliminating token risk at the provider.

## 5. Token lifecycles constrain retries

An email can arrive very late when a provider or receiving system is backlogged. If the token has already expired, forcing a send wastes resources and confuses users.

This lesson uses a model where challenges are created with a fixed expiration before sending. Key milestones include:

```text
requested_at       time the request was accepted
issued_at          time the challenge was issued
expires_at         absolute expiration of the challenge
send_deadline      cutoff time after which the system stops starting sends
provider_accepted  time the provider recorded command acceptance
```

An illustrative calculation:

```text
send_deadline = min(
    expires_at - minimum_useful_remaining_lifetime,
    requested_at + maximum_queue_age
)
```

For example, a token has a 15-minute lifetime and the product requires at least 2 minutes remaining before attempting a send. If a job sits in the queue for 14 minutes, it is past the send deadline even though the token has not expired yet. Durations are examples, not mandatory values.

Before each send, check:

- The challenge is active, unused, unrevoked, and unexpired.
- `send_deadline` has not passed and sufficient useful lifetime remains.
- The verified channel is still the eligible channel under the current version.
- Account state and security version have not invalidated the challenge.
- The send fits within budgets, quotas, and retry policy.

Pre-send checks cannot prevent changes that happen immediately afterward or recall an email that already left the system. The token redemption step must still re-verify all relevant security state.

You can choose to issue tokens right at dispatch time to avoid queue wait cutting into lifetime. That design needs an absolute deadline on the original intent and re-verification of issuance conditions; queues must never be used to delay indefinitely and then mint fresh recovery privileges from a stale request.

Never extend an old token or issue a new token merely because a delivery attempt failed. If a new recovery request is needed, it must pass through normal initiation policy.

## 6. Bounded retries, backoff, and load control

Simultaneous retries can push an impaired provider deeper into overload. Clear timeouts, maximum total attempts, deadlines, and backoff with jitter are required.

An illustrative formula for full jitter:

```text
n = number of retries already performed, starting from 0
local_delay = random(0, min(cap, base * 2^n))
next_attempt_at = now + local_delay
```

If the provider gives a meaningful wait time per contract, combine it with the local limit. If the next attempt exceeds `send_deadline`, stop rather than ignoring the deadline or forcing an immediate retry.

Limits are needed across multiple scopes:

| Scope | Purpose |
|---|---|
| Provider and send credentials | Avoid exceeding quotas or amplifying outages |
| Tenant | Prevent one user group from starving all send capacity |
| Account and channel | Reduce inbox flooding from repeated recovery requests |
| Delivery | Cap attempts for a single send intent |
| System-wide | Protect queues, connection pools, workers, and costs |

Distinguish quotas for new user resend requests from internal delivery attempt budgets. Transport retries must not create new resend privileges, yet must still be bounded in actual calls and resources.

Set up dedicated queues, worker pools, or quotas for security emails if needed so promotional email cannot exhaust recovery sending capacity. Prioritization also needs tenant fairness; never allow unauthenticated requests to build unbounded backlogs.

### 6.1. Circuit breaker

A circuit breaker helps stop calling a dependency suffering widespread failure:

- When closed, the system sends normally and tracks relevant error rates.
- When open, the system stops or reroutes traffic per policy instead of calling continuously.
- When probing recovery, only a small number of eligible jobs are allowed through.

Breaker scope must match the failure source, such as provider, region, or credential set. Do not count isolated per-recipient bounces as a provider-wide outage.

An open breaker does not permit using arbitrary sending services. Destinations, data, and backup providers must still reside within approved configuration. Never use real recovery tokens in ad-hoc probes sent to addresses outside the user's channel.

## 7. Timeout after sending: uncertain state

This is the scenario most prone to duplicate sends:

```text
1. Worker sends request to provider A.
2. Provider A accepts and queues the email.
3. Connection drops before response reaches worker.
4. Worker only sees a timeout.
```

Do not conclude step 4 means the email was not sent. Record an `UNKNOWN` outcome and reconcile using the provider message ID, internal reference ID, or status API if supported by the provider.

If using provider idempotency, understand key scope, key retention, and behavior when retrying with the same key. Never randomize the key on every retry and expect deduplication to work.

Distinguish these IDs:

| ID | Meaning |
|---|---|
| Delivery ID | Logical send intent inside the application's system |
| Provider idempotency key | Prevents re-execution within the scope promised by the provider |
| Provider message ID | Reference to a message accepted by the provider |
| Email Message-ID header | Message identifier; by itself does not guarantee receivers deduplicate |

A database transaction cannot guarantee an external email is sent exactly once. Without strong reconciliation or idempotency, the system must choose a policy for uncertain outcomes: keep waiting, reconcile manually, or allow controlled retries with accepted duplicate risk.

In all choices, retrying the same send intent preserves the valid challenge. Never create a second token merely to work around not knowing whether the first token went out.

### 7.1. Contention between workers

Claim jobs atomically using appropriate leases or versions. Do not let two workers both send simply because both read the `READY` state.

When a lease expires, an older worker may still be waiting on a network response. Versions or conditional updates stop it from overwriting newer state, but cannot recall an already-sent network call. Thus, provider-side idempotency or an uncertain-outcome policy is still necessary.

Late-returning outcomes must be recorded for reconciliation without resurrecting stopped deliveries or invalidated challenges.

## 8. Failing over providers without changing recovery privileges

Failover helps when provider A fails and provider B is ready. It is not as simple as swapping an API URL inside an exception catch block.

Backup providers must be prepared in advance:

- Senders, domains, and appropriate email authentication configurations are verified.
- Templates and link-building logic preserve the application's official origin.
- Credentials, quotas, access permissions, and endpoints reside in controlled configuration.
- Handling of data, tokens, and events satisfies system requirements.
- Error adapters preserve the distinction between temporary, permanent, and uncertain.

Never accept provider endpoints from request data or webhooks to send token-bearing payloads. Never switch to a new recipient address merely because provider B could not deliver to the old address.

### 8.1. Deciding by send state

| State at provider A | Should you fail over immediately to B? |
|---|---|
| Definitely did not receive command, temporary error, or outage | Possibly, if policy and budgets allow |
| Accepted send, no delivery event yet | Do not assume failure by default; wait or reconcile per policy |
| Uncertain whether command was received | Assess duplicate risk and reconcile before switching |
| Rejected due to bad payload or shared config error | Fix root cause; switching providers may just repeat the error |
| Clear bounce because address rejects mail | Do not switch automatically to evade blocks or change address |
| Suspected token or credential exposure | Escalate to security incident response first |

Idempotency keys at A generally have no effect at B. When failing over, limit the number of provider attempts for the same delivery in your own system. If A accepted yet the response was lost, both A and B could send.

In situations allowing controlled duplicates, keeping the same purpose, verified address, and valid challenge avoids multiplying independent tokens. Still, two identical emails can confuse users and raise costs; never treat that as an excuse for unlimited failover.

A user-initiated resend is a different intent requiring its own cooldown and quota. Do not invalidate prior links on every provider switch only for users to receive stale emails.

### 8.2. Security incidents differ from availability incidents

If provider A may have exposed email content or sending credentials, merely shifting traffic to B does not address the leaked secrets. Assess blast radius, stop untrusted send paths, revoke or rotate appropriate credentials, and invalidate at-risk challenges per incident policy.

Re-issuing recovery privileges must rely on safe new state and proper verification conditions. Never continue sending the same potentially exposed token to another provider and pretend it is safe again.

## 9. Webhooks, bounces, and late events

Webhooks help update state, yet are external inputs. Before using an event, verify the source per provider protocol: signature, signed payload, timestamp, or anti-replay rules if specified by the protocol.

Do not trust a lone `providerMessageId` field in JSON. Bound request size, use properly scoped secrets, and avoid logging sensitive payloads in routine logs.

An ingestion workflow can be:

1. Validate structure and authenticate the webhook.
2. Durably persist the event with a deduplication key, such as provider and event ID pair.
3. Respond per contract once event persistence is guaranteed.
4. Process asynchronously and update state observations according to defined rules.

Events can be redelivered or arrive out of order. Store history and build state from the semantics of each event type, rather than overwriting a field with "last event to hit the HTTP server". A delayed bounce may add information after a prior acceptance or delivery event; there is no universal rule that every delivered event permanently ends all delivery observations.

Separate operational impacts from account privileges:

- Bounces may cause the system to stop sending further to a channel per delivery health policy.
- Complaints may trigger suppression and appropriate investigation.
- Never use those events as proof to change email, drop MFA, or automatically lock entire accounts.
- Never erase identity verification history based on a single delivery response; send health and verification proof serve different roles.

Do not remove provider suppression or switch to another provider solely to evade send-blocking policies. When an address needs fixing or re-verification, a separate authorized flow is required.

## 10. User experience and alternative recovery paths

For public initiation endpoints, responses should avoid confirming account existence or that email's specific delivery status. For example:

> If the information matches an eligible account, recovery instructions will be sent via the registered channel. Delivery may be delayed while the system resolves an outage.

Only add a delay notice when operationally warranted and apply it consistently. Never show "your email was blocked by the provider" to an unauthenticated caller who just entered that address.

If the system cannot durably persist an intent that requires durable storage, return an availability error or clear load-shedding response on the endpoint. Never report that a job has been queued when it actually only exists in process memory.

You can provide guidance to check spam folders, wait a reasonable period, and resend within quota. Never embed tracking pixels as verification proof and never ask users to forward token-bearing emails into support tickets.

When email cannot be used, alternative paths come only from pre-designed policy, such as valid recovery codes, enrolled factors, or appropriate verification and review workflows. Never automatically fall back to an unverified phone number or weaken MFA recovery requirements down to knowing profile details.

Support staff must not set temporary passwords or send tokens to an address a caller just supplied simply because the caller claims the provider is down. Operational outages do not create additional proof of account ownership.

## 11. Operations, backlog recovery, and real-world scenario

Useful metrics include:

| Metric | What to recognize |
|---|---|
| Age of oldest job in queue | Whether requests are about to lose usefulness |
| Error rate by provider and error group | Outage, quota, configuration, or per-recipient issues |
| Number of UNKNOWN outcomes | Duplicate risk and reconciliation demand |
| Time from acceptance to provider acceptance | Quality of internal sending pipeline |
| Deliveries past deadline or stopped | Actual impact on recovery |
| Failovers and total attempts | Risk of retry storms or rising cost |
| Recovery completion rate | Business outcome, separated from mail send rate |

Never put email addresses, tokens, or full URLs into metric labels. Use correlation IDs and normalized error codes; restrict access to recipient details in operational tools.

A recovery runbook should proceed in order: identify failure scope, shed load or open appropriate breakers, verify configuration and credentials, decide on failover, then drain backlog at a bounded pace. Never replay the entire dead-letter queue without checking deadlines, channel versions, and challenge states.

When the provider recovers, avoid flushing the backlog all at once. Drop expired jobs, rate-limit against quotas, and reserve capacity for fresh requests. Emails with no useful lifetime left should not compete for resources with requests that still have usable time.

### Illustrative scenario

Lan requests a password reset at 09:00. The challenge expires at 09:15 and may only begin sending when at least 2 minutes of usability remain. Provider A times out after the request was sent.

The system records an UNKNOWN outcome and reconciles using the reference ID. If it discovers A accepted, the system does not auto-issue a new token or immediately fail over to B just because no delivered webhook has arrived.

If A is confirmed not to have received it and B is eligible, the system can fail over the same send intent to B within permitted limits. Recipient address, purpose, and token do not change just because the delivery route changed.

By 09:14, another backlogged send job has passed the useful deadline and is stopped. The system does not extend the token to 09:29. Lan can initiate a new request per policy, while existing sessions are not revoked merely due to a delivery outage.

If Lan already changed her password successfully before an older email was delivered, redeeming the link in the old email must reject the expired privilege. Delivery status never reverses a completed security outcome.

## 12. Design verification criteria

| Scenario | Expected outcome |
|---|---|
| Provider returns temporary error before receiving command | Retry with backoff, quota, and deadline |
| Provider returns 429 | Throttle per policy, avoid retry storms |
| Wrong credentials or widespread sender error | Alert and halt futile retry loops |
| Timeout after provider accepted | Record UNKNOWN, reconcile or use idempotency per contract |
| Two workers pick up the same delivery | Atomic claim and update control; do not arbitrarily send twice |
| Old worker returns result after lease expires | Do not overwrite newer state or resurrect stopped jobs |
| Both provider A and B may have accepted | Do not create extra challenges; record and bound duplicate risk |
| Email lacks immediate delivered event | Do not assume failure requiring failover |
| Job exceeds send deadline | Stop sending; do not auto-extend or re-issue token |
| Channel changes while queue waits | Check version and drop jobs no longer eligible |
| Spoofed or duplicate webhook | No unauthorized effect; idempotent processing when valid |
| Webhook arrives out of order | Preserve history and update per event semantics |
| One recipient bounces | Do not trip all providers or auto-change account channel |
| Provider shows signs of token exposure | Handle security incident rather than only changing route |
| Recovering backlog after outage | Drop expired jobs and pace throughput |
| Recovery email unusable | Maintain verification requirements, do not drop MFA or grant full session |

The design succeeds when delivery errors are handled as bounded, reconcilable operational states; tokens retain their lifecycle and security constraints; failover never alters identity or granted privileges; and users complete recovery only after providing appropriate proof.