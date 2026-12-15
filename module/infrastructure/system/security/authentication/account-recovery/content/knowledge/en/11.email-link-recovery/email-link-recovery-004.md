# Email recovery link expiration

In the **Email Link Recovery** chapter, **Recovery link expiration** is the mechanism that limits the time window during which a recovery link remains accepted as proof. This is part of **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY**, where users may lose their password, MFA, passkey, or authentication device and need a controlled recovery path.

A link received via email typically contains a bearer token secret: anyone obtaining the secret can present it to the server to request continuing an action. Limiting time narrows the exploitation window if an email is read by an unauthorized party, a link is forwarded, or a URL leaks. However, expiration does not replace randomness, purpose binding, single-use enforcement, risk checks, or additional verification for sensitive actions.

This lesson explains how to choose, store, and enforce expiration; handle delayed emails, resends, multiple devices, and concurrent operations; and distinguish link expiration from the expiration of the subsequent recovery session.

## 1. Expiration is a server-side verification condition

Lan requests a password reset at 09:00. The server issues a token with a deadline of 09:15. The email arrives at 09:04 and Lan opens the link at 09:16.

Under this illustrative policy, the link has expired even though the email only appeared in the mailbox 12 minutes earlier. The server evaluates the stored issuance time and deadline, not the moment the user saw the message.

```text
09:00                 09:04                       09:15       09:16
  | Token issued         | Email arrives             | Expires   | Link opened
  |<---------------- validity window --------------->|
```

The 15-minute figure serves only as an example, not a mandatory level for every system. Actual lifetime must reflect the action's risk, email accessibility, and operational conditions.

A line reading "link expires in 15 minutes" in the email is not a security mechanism. The server must check the deadline at the moment of accepting the proof. A countdown timer in the browser, an expiring cookie, or periodic record deletion cannot replace this check.

Explicit convention for the validity window:

```text
issued_at <= server_now < expires_at
```

At exactly `expires_at`, the token has expired. Apply this convention consistently across all endpoints, services, and comparisons; avoid using `<` in one place and `<=` in another and creating different acceptance windows.

## 2. Distinguishing types of lifetimes and states

A recovery journey can have multiple independent limits:

| Component | What does the lifetime limit? | Anti-pattern to avoid |
|---|---|---|
| Recovery request | Maximum age of a recovery intent or workflow | Repeated retries keeping the request alive indefinitely |
| Token in email | Time window allowed to present proof from email | Reopening the link giving the token extra time |
| Restricted recovery session | Time allowed to complete steps after proof has been accepted | Turning an email token into a long-lived sign-in session |
| Privilege to execute final action | Window for a specific operation, if separated | Using a password reset privilege to remove MFA |
| Archival or audit record | Retention period for operations and investigation | Treating a token as valid merely because its record still exists |

Three causes of invalidation must also be separated:

- **Expired:** past the time deadline.
- **Consumed:** proof has already been successfully consumed.
- **Revoked:** server actively stopped validity ahead of deadline, such as when replacing a challenge or changing related security state.

A token can be unexpired yet already consumed or revoked. Checking only `expires_at` is insufficient. Conversely, a record still carrying an `ACTIVE` status because a cleanup job has not run does not make an overdue token valid.

Illustrative record model:

```text
EmailRecoveryChallenge
  challenge_id
  recovery_request_id
  tenant_id
  account_id
  purpose
  token_digest
  issued_at
  expires_at
  consumed_at
  revoked_at
  generation
  policy_version
```

`token_digest` is the value used to verify the secret, not the raw token. With a sufficiently strong random token, an appropriate digest mechanism can be used for lookup and matching. A challenge ID or request ID must never be treated as proof in place of the token.

## 3. Choosing lifetimes based on risk and usability

Too long a lifetime widens the opportunity to use a leaked link. Too short a lifetime can cause legitimate users to repeatedly fail due to delayed mail, device switching, assistive technology needs, or inability to access their mailbox immediately.

When choosing policy, consider:

| Factor | Design question |
|---|---|
| Consequence of action | Does the link only open a restricted step or can it lead to credential changes? |
| Additional proof | Is email the sole proof or is another factor also required? |
| Mail delivery latency | How long do most messages and significant delay cases take? |
| Multi-device flow | Might the user have to switch from computer to phone or vice versa? |
| Leakage surface | Do proxies, error trackers, mail forwarding, or link scanners process the URL? |
| Resend capability | Can a new link be issued without causing spam or breaking an active valid flow? |
| Support fallback | What controlled workflow exists for users unable to use the self-service path? |

No single TTL value fits all actions. Password changes, MFA recovery, and passkey re-registration can have different proof requirements. Shortening TTL does not by itself turn email into strong enough proof for every type of recovery.

An illustrative policy might set the email token to at most 15 minutes, the recovery request to at most 30 minutes, and the post-verification restricted session to at most 5 minutes. These numbers only help explain how they coordinate; products must choose and evaluate their own policies.

Do not use a long TTL to compensate for a chronically congested mail-sending system without measuring the root cause. Monitor queue latency, provider latency, and the rate of users receiving mail near or after expiration to tune based on data.

## 4. Computing deadlines and storing time consistently

When creating a challenge, the server reads issuance time from a trusted clock and computes an absolute deadline:

```text
challenge_expires_at = min(
    issued_at + configured_link_ttl,
    recovery_request_expires_at
)
```

This formula fits a design where a token cannot outlive its parent request. If there are additional business limits, the server incorporates them into the same earliest-deadline calculation. Never let the client send a larger `expires_at` and overwrite this value.

Store absolute timestamps in UTC or a time type representing an exact instant. When displaying, convert to the user's time zone. Do not use local time strings without time zones as validity-deciding data.

Units and precision must be consistent. Confusing epoch seconds with epoch milliseconds can cause tokens to expire immediately or persist far longer than intended. If the database keeps only second precision while the application compares to nanoseconds, define how to normalize so the boundary does not shift between layers.

Do not trust time from the browser, arbitrary headers, or URL parameters. Senders can alter all of those values.

In a model using stored deadlines, configuration TTL changes apply only to new challenges. If old tokens must have their validity shortened due to an incident, perform controlled revocation or policy changes with auditing. Recomputing `issued_at + current TTL` on every use can accidentally extend old tokens when the configured TTL increases.

## 5. Clocks and checks in multi-machine systems

If the API, worker, and database use skewed clocks, the same token might be rejected by machine A yet accepted by machine B. Identify the authoritative source of time, synchronize clocks, and monitor drift across involved components.

You may choose the database as the decision point or use a consistently managed application clock. What matters is that the timestamp used for the final check aligns with the operation accepting the proof.

A subtle bug occurs when a request starts before the deadline but waits a long time for a lock. If checking against request start time or transaction start time, the token could be accepted after expiring. Obtain the appropriate timestamp at the decision step after acquiring update authority. Some database time functions return transaction start time; understand the semantics of the chosen mechanism.

Define an explicit acceptance point: in this lesson, the token must still be valid at the server-side atomic consumption operation. The time the user clicked the button or the packet left the browser is not the decision point because the server cannot trust those timestamps.

Do not add a broad grace window past expiration to hide clock skew. If policy includes a tolerance, it widens the effective validity window and must be bounded, documented, and applied uniformly. The illustrative design in this lesson uses the strict boundary `now < expires_at`.

If the system detects an untrusted time source or cannot read required state, do not grant privilege by default. Classify this as a transient failure and handle it under safe operational policy.

## 6. Checking expiration in application code

The Java example below illustrates only time comparison and basic states. It does not replace token verification, account relationship, purpose, transactions, or attempt limits:

```java
import java.time.Clock;
import java.time.Instant;

record LinkWindow(
        Instant issuedAt,
        Instant expiresAt,
        Instant consumedAt,
        Instant revokedAt) {
}

final class LinkTimePolicy {
    private final Clock clock;

    LinkTimePolicy(Clock clock) {
        this.clock = clock;
    }

    boolean isTimeEligible(
            LinkWindow link,
            Instant requestExpiresAt) {
        Instant now = clock.instant();
        Instant deadline = link.expiresAt().isBefore(requestExpiresAt)
                ? link.expiresAt()
                : requestExpiresAt;

        return link.consumedAt() == null
                && link.revokedAt() == null
                && !now.isBefore(link.issuedAt())
                && now.isBefore(deadline);
    }
}
```

Required timestamps must be validated when creating or reading data. `expiresAt` must be after `issuedAt`; TTL must be positive and within policy limits. Do not treat missing deadline data as a token that never expires.

Injecting `Clock` helps describe and verify timestamps before, at, and after the deadline without relying on machine wall-clock time. In a flow using the database as the authoritative time source, the final check still needs to rely on database time and atomic operations; do not mix two clock sources as if they were identical.

A `true` result from the function above is only one condition. The server must still verify the secret by an appropriate mechanism, confirm the request is still permitted to continue, and verify the tenant, account, purpose, and accepted challenge version.

If using signed self-contained tokens, verify the signature, allowed algorithm, and token constraints before trusting the expiration field. An unprotected `exp` field is just sender-modifiable data. Signatures and `exp` also do not automatically provide single-use enforcement or immediate revocation; those requirements generally need server-side state or an equivalent mechanism.

## 7. Single-use consumption and preventing races near expiration

The following handling pattern can be wrong:

```text
if token_is_valid_and_not_expired():
    show_success_or_create_recovery_session()
    mark_token_consumed_later()
```

Two concurrent requests can both pass the check, then both create continuation privileges. A request may also stall past expiration between check and update.

A more appropriate illustrative sequence:

```text
candidate = findChallengeUsingPresentedSecret(presented_secret)
if candidate is absent:
    return safe_failure

begin transaction
    request = lockRecoveryRequest(candidate.recovery_request_id)
    challenge = lockAndReloadChallenge(candidate.challenge_id)
    decision_time = authoritative_time_at_this_step()

    require challenge belongs to request, tenant, account and purpose
    require request is in a permitted active state
    require challenge is unconsumed and unrevoked
    require challenge generation is accepted by policy
    require challenge.issued_at <= decision_time
    require decision_time < challenge.expires_at
    require decision_time < request.expires_at
    verify presented_secret against challenge
    require all additional policy conditions

    consume challenge exactly once
    record scoped evidence or create a restricted recovery grant
    append audit event
commit
```

This is pseudocode describing order and invariants. Implementations may use row locks or conditional updates combining equivalent constraints. Other update paths must follow the same concurrency rules, including request cancellation and challenge replacement.

If a conditional update affects zero rows, do not assume consumption succeeded. The token may have expired, already been used, been revoked, or the request may have changed state. Return success only when the system holds durable proof for the exact permitted operation.

At the boundary, a token validly consumed right before the deadline may commit right after the deadline according to the defined acceptance point. If business logic requires the final action to also finish before another deadline, check that deadline separately. Do not let each endpoint infer a different acceptance point.

A lost network response after commit does not revert the token to unused. Retries must follow the operation's anti-duplication contract or require appropriate proof to resume the created outcome, rather than accepting the token a second time as a fresh verification.

## 8. Delayed emails and resend requests

### 8.1. Determining where TTL starts

In this lesson's model, TTL starts when the challenge is issued, before enqueueing the send job. An email being accepted by the provider, delivered, or opened by the user does not reset the lifetime.

Another system may choose to create the token right before the first send attempt to reduce time spent waiting in the queue. If choosing that approach, clearly define issuance time, parent request age limits, and resend behavior. Do not use an email-open event as a trusted timestamp because it does not prove the user read it and may be triggered by scanners.

Example:

| Timestamp | Event |
|---|---|
| 10:00 | Create challenge, deadline 10:15 |
| 10:12 | Worker finally processes send job |
| 10:14 | User receives email |
| 10:16 | User clicks link |

Keeping the 10:00 issuance model, the click at 10:16 must be rejected. The server does not use 10:14 as a new baseline to accept until 10:29.

The worker should verify the job is still appropriate before sending, avoiding delivering an already-expired link or one without enough remaining usable time per policy. If issuing a new challenge, that must be a new issuance decision with corresponding quotas and state, not silently editing `expires_at` on the old token.

### 8.2. Mail delivery retries differ from issuing a new link

A queue may redeliver the same event after a network error. Redelivering the same send intent must not automatically mint a new token, reset attempt counters, or extend the old token's deadline.

To compose the message, the sending service needs a protected way to access the secret for as long as needed. A random token cannot be recovered from `token_digest` solely to resend. Payload design or temporary secret storage must account for access permissions, retention limits, and keeping the token out of logs.

When the user actively requests a new link, the server applies rate limits and a replacement policy. One option is revoking prior challenges; another is allowing a few challenges to coexist within controlled limits. Evaluate the risk of an attacker using anonymous requests to break a victim's valid link.

Under every option, an already-expired old token must not be resurrected. The new token's deadline must still stay within the parent request's age limit or belong to a new request created per policy. Merely knowing an email must not allow a requester to endlessly prolong an entire recovery journey.

## 9. Link opening, email scanners, and restricted sessions

Some email systems or security software automatically open URLs for inspection. If a single `GET` consumes the token, users may see an "already used" message on their very first open.

The landing page can be designed not to modify credentials or consume proof merely upon being loaded. Then require an explicit confirmation action via an appropriate method, with context control and anti-forgery protection per design. However, do not treat a button click or `POST` as new proof of identity, and do not assume all scanners only send `GET`.

Expiration must still be re-checked at the final consumption step. A page opened at 11:14 where the user confirms at 11:16 must not accept a token with an 11:15 deadline merely because the page was displayed earlier.

After a token is validly consumed, the server may issue a restricted recovery session. The lifetime model of that session must be explicitly defined. Example:

```text
Email token:
  expires_at = 11:15
  consumed_at = 11:14

Recovery request:
  expires_at = 11:30

Restricted session created at 11:14:
  expires_at = min(11:14 + 5 minutes, 11:30) = 11:19
```

In this model, the link cannot be reused after 11:14. The restricted session can continue until 11:19 even though the link had an 11:15 deadline, because the proof was accepted beforehand and the server issued a new privilege with its own lifetime.

If policy requires every step to finish before the original link deadline, the session must be capped at that deadline. Both models require deliberate design; never inadvertently create a long-lived session just because a token was used one second before expiring.

The restricted session may execute only permitted recovery steps, has an absolute deadline, and performs necessary state checks. Activity-based extension, if any, still requires an absolute cap. Do not automatically turn this session into a full sign-in session or allow changing all authentication factors.

## 10. User experience on expiration and URL protection

A public message can read:

> This link is no longer valid. You can start over to receive new instructions.

This wording can be shared across invalid, expired, used, or revoked tokens, depending on how much information may be disclosed. Do not return the username, delivery address, or MFA status simply because the sender holds a URL string.

Starting over still needs rate limiting and anti-enumeration responses. Do not automatically send a new email every time someone opens an old link; attackers can exploit that to cause spam.

The expiration time in the email and status on the UI can be shown so users know to act promptly. If using a countdown, treat it as informational assistance. The server still decides after the user changes device clock, suspends a tab, navigates via Back button, or opens the link on another device.

URLs containing tokens need protection even with short TTLs:

- Transmit only over HTTPS and use a controlled recovery domain.
- Avoid third-party resources on the token landing page; use an appropriate referrer policy such as `Referrer-Policy: no-referrer`.
- Prevent caching sensitive responses with an appropriate cache policy such as `Cache-Control: no-store`.
- Do not log full URLs containing tokens in access logs, traces, analytics tools, or error reports.
- Once exchanged into a safe context per design, redirect to a clean URL to reduce the token lingering in the address bar and subsequent navigations.

Headers and redirects cannot erase copies already present in history or intermediate systems. Secret collection must be prevented at relevant points rather than relying on the token expiring soon.

## 11. Data cleanup, caching, and observability

Expired-token cleanup jobs serve storage and operations. These jobs may run late; validity checks must not depend on whether the record has already been deleted.

Similarly, an expiring cache entry is not the sole proof of token validity. Caching a "token is still usable" result for several minutes can miss that the token was consumed or revoked elsewhere. Proof acceptance must rely on authoritative state and atomic operations.

If storing tokens in a store with automatic TTL eviction, still understand deletion latency and atomicity of read, check, and consume operations. Do not infer that "key is still readable" means "still valid."

Audit logs can record bounded fields such as:

```json
{
  "event_type": "EMAIL_RECOVERY_LINK_REJECTED",
  "challenge_reference": "<internal-reference>",
  "reason_code": "EXPIRED",
  "policy_version": "<policy-version>",
  "decision_at": "<UTC-timestamp>",
  "expires_at": "<UTC-deadline>"
}
```

Internal reason codes help operations distinguish expiration from already-used, revoked, and infrastructure errors. Those reasons do not necessarily have to be returned to the client. Do not log raw tokens, digests that could be misused unexpectedly, cookies, or email bodies containing secrets into regular logs.

Useful metrics include issuance-to-send latency, send-to-token-presentation latency, expiration rate, and resend request counts. Avoid using individual challenge IDs or emails as aggregated metric labels. Collecting usage timestamps also requires appropriate data policies and access controls.

A high expiration rate may stem from an ill-suited TTL, delayed email, scanners, confusing messages, or users no longer having mailbox access. Do not blindly extend all existing tokens to fix a rising metric without identifying the root cause.

## 12. Scenarios to verify during implementation

This table is a behavioral specification to verify, not test results executed alongside this article.

| Scenario | Required behavior |
|---|---|
| Acceptance timestamp one supported precision unit before deadline | May proceed if all other conditions are met |
| Acceptance timestamp exactly equal to deadline | Reject per `now < expires_at` convention |
| Token expired but record not yet cleaned up | Still reject |
| Browser clock turned back | Does not change server-side decision |
| Time zone change or epoch unit mismatch | Does not extend or shorten lifetime outside policy |
| Email arrives after deadline | Link is not resurrected; user has a controlled path to request again |
| Queue redelivers the same send event | Does not automatically issue a new token or extend the old token |
| Two requests consume the same token concurrently | Only one is accepted as fresh proof |
| Request waits on lock until past deadline | Checked against time at the appropriate decision point, not request start time |
| Token has remaining time but is already used or revoked | Reject |
| Parent request expired before token | Do not allow token to exceed parent request limit |
| Page opened before deadline, confirmed after deadline | Re-check and reject if link is no longer valid |
| Scanner loads landing page | Does not modify credentials or treat it as completed recovery |
| TTL increased in configuration | Does not silently extend challenges with stored deadlines |
| Self-contained token with tampered `exp` | Do not trust data without verifying integrity and constraints |
| Valid token for password reset used to request MFA removal | Do not grant privileges outside permitted purpose and proof |
| Restricted session granted right before link deadline | Has deadline and scope per published model, never becomes unlimited session |
| Response lost after consumption committed | Retry does not turn token into fresh proof a second time |
| Unable to read required state or time source | Do not accept token by default |

Expiration design must define **start time**, **absolute deadline**, **authoritative time source**, and **atomic acceptance point**. Only when those elements are tied to single-use state, exact purpose, and controlled resend paths does an email link have a clear lifecycle across the entire account recovery process.
