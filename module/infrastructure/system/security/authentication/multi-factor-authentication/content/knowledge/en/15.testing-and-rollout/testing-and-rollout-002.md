# Testing Expiry, Replay, Race Conditions, and Wrong-Session Challenge Usage

## Learning Objectives

After completing this lesson, learners will be able to:

- Describe the MFA challenge lifecycle and valid states during authentication.
- Distinguish lifetimes of challenges, OTPs, TOTP time steps, pre-authentication sessions, and authenticated sessions.
- Pinpoint exact challenge expiry times and test boundaries before, at, and after that moment.
- Detect replay of OTPs, TOTP codes, push approvals, WebAuthn assertions, and recovery codes according to each type's rules.
- Verify a proof is consumed only once even if requests are retried or arrive concurrently.
- Design race condition tests across verify, resend, revoke, expire, logout, and multiple processing nodes.
- Check that challenges are bound to the right user, authentication transaction, pre-auth session, purpose, and context.
- Detect usage of challenges belonging to another user, another session, another transaction, or another authentication flow.
- Distinguish legitimate cross-device flows with protected handoffs from improper challenge reuse across sessions.
- Test attempt limits, resends, lockouts, throttling, and account enumeration defenses.
- Evaluate differences among SMS/email OTP, TOTP, push approval, passkey/WebAuthn, and recovery codes.
- Use test clocks, test fixtures, concurrency barriers, and synthetic data for safe, repeatable testing.
- Collect evidence and telemetry without logging OTPs, seeds, cookies, tokens, or sensitive authentication data.
- Define release gates, rollbacks, and incident responses when defects accepting expired, replayed, or wrong-session challenges are found.

This lesson belongs to the **Testing and Rollout** chapter of the **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION** module. The module helps build an understanding of multi-factor authentication fundamentals and related factors. MFA is a general security topic applied independently of programming language, framework, or specific runtime. Therefore, this lesson focuses on security properties, protocol states, trust boundaries, and observable system behavior; examples do not depend on any single programming language.

> **Principle:** A challenge must be accepted only when it is still valid, belongs to the right identity and authentication transaction, was created for the right purpose, satisfies factor policy, and has never been consumed. The system must preserve these properties even when requests are retried, arrive concurrently, traverse multiple servers, or are replayed from another session.

## 1. Why Must MFA Boundaries Be Tested?

MFA adds an authentication factor beyond the initial factor, typically a password or an already-verified factor. Yet an MFA system can still be bypassed if challenge management is flawed.

A cryptographically valid challenge accepted after expiry may permit reuse of old proofs. A valid OTP belonging to another account must never authenticate the current user. A valid push approval for transaction A must never approve transaction B. An already-accepted WebAuthn assertion must not be reused to open a new session. A challenge issued for pre-auth session A must not automatically work in session B.

Defects commonly appear at boundaries:

- Expiration timestamps and timestamp comparison logic.
- Retries after a lost response.
- Two verify requests arriving simultaneously.
- Resend generating a new challenge while the old challenge unexpectedly remains valid.
- Multiple application nodes updating state inconsistently.
- Challenge not bound to the right user or authentication transaction.
- Session ID changes while the challenge is still accepted under the old session.
- Push approval not bound to the action seen by the user.
- TOTP within the same time step accepted multiple times.
- Recovery code used concurrently in two requests.
- Logout or revocation failing to invalidate pending challenges.

Testing must prove security invariants hold under normal conditions, network errors, retries, and concurrency.

## 2. General Scope, Independent of Programming Language

These tests apply to any system with an MFA challenge/response step, regardless of the language, framework, database, or platform used to implement the system.

What must be verified:

- How the system issues challenges.
- Which identity and session a challenge is bound to.
- Which conditions make a challenge valid.
- How the system records that a proof has been used.
- How state is updated consistently.
- Rules for handling concurrent or repeated requests.
- Which data is logged and protected.
- Whether external behavior matches policy.

There is no need to check specific syntax or libraries to verify these properties. You can use a test harness, API client, test clock, browser automation, protocol test, or equivalent organizational testing tools.

## 3. Terminology Alignment

| Term | Meaning in this lesson |
| --- | --- |
| Factor | Authentication factor, e.g., possession, knowledge, or inherence |
| Challenge | Challenge issued by the system requesting proof |
| Response/proof | Evidence supplied by the authenticator or user |
| Challenge ID | Identifier of the challenge, not a secret |
| Authentication transaction | A specific login/authentication attempt |
| Pre-auth session | Temporary session after the first step but before MFA completes |
| Authenticated session | Privileged session after completing all authentication steps |
| Expiry | Point in time when the challenge is no longer accepted |
| Replay | Reusing a proof/challenge that was already used or is no longer valid |
| Race condition | Multiple concurrent operations causing an incorrect final state |
| Binding | Tying a challenge to the right user, session, transaction, and purpose |
| Consumption | Transitioning a challenge/proof to the used state |
| Resend | Re-sending or issuing a new challenge according to policy |
| Cross-device flow | Intentional authentication flow started on one device and completed on another |

Systems may use different state or object names. Map the terms in this lesson to the actual model before writing tests.

## 4. Threat Model for Expiry, Replay, Race, and Wrong-Session

Start by identifying the assets to protect:

- User accounts and identities.
- Pre-authentication transactions.
- MFA enrollments and authenticator bindings.
- Challenges, nonces, OTPs, recovery codes, and proofs.
- Post-authentication session identifiers and tokens.
- Sensitive transactions requiring step-up authentication.
- Audit evidence and lockout state.

Threat scenarios to examine:

1. An attacker reuses an already-accepted proof.
2. An old proof is sent after the challenge expires.
3. Two requests consume the same challenge simultaneously.
4. One account's challenge is used for another account.
5. A challenge from login session A is used in session B.
6. A challenge for action A is used for action B.
7. Resend or logout fails to invalidate the challenge per policy.
8. Clocks or state data are inconsistent across nodes.
9. A retried request creates an extra authenticated session.
10. A state-check error causes the system to fail open.

The threat model should document attacker capabilities, trust boundaries, expected controls, and evidence. Do not assume every duplicate request is an attack; networks may legitimately retry, yet the system must still preserve single-use semantics.

## 5. Data Model and Challenge Binding

A challenge generally needs to be linked to sufficient context so the system can determine which question the proof is answering.

Attributes may include:

- Unique challenge ID.
- Subject/user reference.
- Authentication transaction ID.
- Pre-auth session reference or binding token.
- Factor/authenticator reference.
- Purpose: login, step-up, enrollment, recovery, or transaction approval.
- Issued-at and expiry.
- Nonce or challenge value.
- State and attempt count.
- Delivery/channel metadata.
- Device/browser context when required by policy.
- Tenant/realm or relying party context.
- Origin/audience/action context if required by the protocol.

Not every field must be stored in a single record. What matters is that the verifier can validate proper binding and does not accept a proof merely because the proof value looks right.

## 6. Challenge Lifecycle and States

A state model may include:

| State | Meaning | Verifiable? |
| --- | --- | --- |
| Created | Issued in the system | Only when all preconditions are met |
| Pending delivery | Waiting to be sent to authenticator | Per policy; do not assume user received it |
| Active | Awaiting proof and not yet expired | Yes |
| Consumed | Proof accepted and challenge used | No |
| Expired | Past expiry | No |
| Superseded | Replaced by a new challenge per policy | No |
| Revoked | Invalidated due to logout, revoke, or security event | No |
| Locked | Failed attempt limit reached | No, until policy permits |
| Failed | Ended unsuccessfully | No |

State transitions must be defined upfront. For instance, transitioning Active to Consumed must be an atomic operation. Do not let two requests both read Active, both verify successfully, and then both write Consumed.

## 7. Security Invariants to Verify

A good test plan turns policy into testable assertions:

- An expired challenge is never accepted.
- A consumed challenge cannot produce another independent authentication.
- A revoked or superseded challenge cannot be used.
- A challenge is valid only for the right subject and authentication transaction.
- A challenge is valid only for the right purpose and authenticator.
- A successful proof cannot be transferred to another session outside a designed cross-device flow.
- A single challenge does not create multiple authenticated sessions outside defined idempotency behavior.
- Concurrent verify operations do not bypass the single-use rule.
- Attempt counts and rate limits cannot be bypassed via concurrency or multiple nodes.
- When state cannot be verified, the system does not automatically accept.
- Never log or display secrets/proofs in responses, telemetry, or error messages.
- Every significant outcome produces audit evidence without raw authentication data.

## 8. What Is Expiry and Where Is It Measured?

Expiry is the point in time after which a challenge is no longer accepted. It must be checked on the server side or authoritative verifier component, never relying on the user's device clock.

A policy may define:

- issued_at: issuance time.
- expires_at: absolute expiration time.
- TTL: time-to-live measured from issuance.
- verification_time: time the verifier evaluates the proof.
- delivery_time: time the challenge was dispatched to the channel.
- received_time: time the system receives the response.

Agree on whether expiry is calculated from challenge creation or successful delivery. If delivery can be slow, policy must balance user experience and security limits. Do not automatically extend TTL merely because a provider delivers slowly.

## 9. Testing Expiry Boundaries

If policy defines a challenge as valid when now is less than expires_at, then:

- Immediately before expires_at: acceptable if other conditions pass.
- Exactly at expires_at: must be rejected.
- After expires_at: must be rejected.

Boundary tests should include:

- 1 second before expiry.
- 1 millisecond before expiry if the system has suitable resolution.
- Exact expiry timestamp.
- 1 millisecond after expiry.
- Response generated before expiry but arriving at the server after expiry.
- Request started before expiry but processing finishes after expiry.
- Retry arriving after expiry.
- Challenge delivered late and already expired before the user receives it.

Clearly define when the system checks expiry: at request receipt, at verification start, or at consume commit. For sensitive operations, expiry and consumption should be checked within the same authoritative state transaction to avoid boundary races.

## 10. Clock Skew and Time Sources

Client clocks can be inaccurate, altered, or intentionally manipulated. Do not use time from the browser/phone as the sole basis for accepting a challenge.

Test:

- Client clock fast/slow by several minutes.
- Application nodes with differing clock offsets.
- Database and application time out of sync.
- Different regions with time skew.
- Time source interrupted.
- Timestamps with differing timezones or precision.
- Request arriving right at the expiry boundary.

Maintain a managed authoritative time source, skew monitoring, and fail-safe rules. If the verifier cannot determine a valid time, do not arbitrarily extend expiry. For internal durations, a monotonic clock may be suitable; for distributed timestamps, keep UTC and source metadata.

## 11. Challenge Expiry vs. OTP or Authenticator Expiry

Do not conflate TTLs:

- Server-side challenge may expire after a few minutes.
- SMS/email OTP may have its own TTL.
- TOTP codes are valid within a time step and potentially a clock-skew window.
- WebAuthn challenges have a lifetime set by the relying party.
- Pre-auth sessions may have a different TTL.
- Post-MFA sessions have separate lifetime and renewal policies.
- Recovery codes may persist until used or revoked.

If a proof is still within the authenticator's time window but its linked challenge has expired, the verifier must still reject according to transaction policy. Conversely, an active challenge does not make an expired OTP valid.

## 12. Delayed Delivery and UX When a Challenge Expires

Delivery delays can cause users to receive a code when the challenge is nearly expired or already expired.

Test these scenarios:

- SMS/email provider delivers late.
- Push notification arrives after the transaction was cancelled.
- User opens a notification after a new challenge was already issued.
- User requests resend multiple times.
- App goes offline and reconnects later.
- User enters a valid proof after expiry.
- UI still shows an old countdown due to caching.

The UI can inform the user that the challenge expired and guide them to restart. Do not disclose whether a specific account exists. The server remains the authority deciding proof validity.

## 13. What Is Replay?

Replay is the resubmission of a challenge/proof or authentication message that has already been used, has expired, has been superseded, or is no longer bound to the current transaction.

Forms to test:

- Same proof submitted twice.
- Proof resubmitted after successful verification.
- Proof resubmitted after logout.
- Proof from an old transaction sent into a new transaction.
- User A's proof submitted for user B.
- Session A's proof submitted from session B.
- Old push approval submitted after transaction cancellation.
- Old WebAuthn assertion re-sent.
- Already-used recovery code re-entered.
- Already-accepted TOTP time step reused.

Replay protection is not just checking an OTP value. It must be tied to state, transaction, authenticator, and the semantics of each method.

## 14. Single-Use Semantics

A single-use challenge must be consumed when a valid proof is accepted for the transaction.

Define:

- Time of consumption.
- Which states are eligible for consumption.
- Conditions for successful consumption.
- Handling of lost responses after consumption.
- Whether retries return the same idempotent result.
- Whether a new session/token is created per retry.
- Whether the challenge is invalidated when the user logs out or switches methods.

One successful verification must not create multiple independent authenticated sessions simply because the client resends the same request. If retry support for lost responses is needed, the system may safely return the completed transaction state, but must never consume the proof a second time or grant extra privileges outside policy.

## 15. Atomic Consume and Race Conditions

A common race:

1. Request A reads the challenge in Active state.
2. Request B also reads the challenge in Active state.
3. Both A and B verify the proof as valid.
4. A writes Consumed.
5. B also writes Consumed and still returns success.

The result is one proof used twice.

Ensure checking and transitioning state is an atomic operation or uses an equivalent compare-and-set/transaction mechanism. Only one request may win the transition from Active to Consumed.

Tests must run through the real execution path, including database/cache/queues and multiple application nodes if the architecture includes them. Sequential unit tests are insufficient to prove concurrency safety.

## 16. Designing Concurrency Tests

A concurrency test can:

1. Create an active challenge for a test user.
2. Generate a valid proof.
3. Prepare multiple verify requests for the same challenge.
4. Synchronize so the requests start nearly simultaneously.
5. Send requests to the same node and across multiple nodes.
6. Collect responses, state transitions, and audit events.
7. Verify only one consumption was accepted.
8. Verify multiple independent sessions/tokens were not created.
9. Verify retry behavior after the first response is lost.
10. Repeat with challenges expiring or being revoked mid-flight.

Requests do not need to run within the exact same nanosecond. What must be proven is that every plausible interleaving preserves the single-use invariant.

## 17. Race Between Verify and Resend

Resend may:

- Resend the same challenge per policy.
- Create a new challenge and supersede the old challenge.
- Create a new authentication transaction.
- Re-send only the notification without changing the proof.

The system must have clear semantics. If resend issues a new challenge, the old challenge must be handled per policy and must not silently remain valid when the user believes the old code was replaced.

Interleavings to test:

- Old verify wins before resend commits.
- Resend commits before old verify.
- Verify and resend hit two different nodes.
- Delivery of old challenge arrives after new challenge.
- Response to new challenge arrives before old response.
- Resend hits rate limit while verify is processing.

Outcomes must remain consistent with policy and must never allow two challenges to yield two authentications for the same transaction.

## 18. Race Between Verify and Expiry

A request may begin before expiry and finish after expiry. The system must define semantics.

One option is evaluating expiry at atomic consume/commit time. Another option may treat a request accepted prior to expiry as valid, but this must be designed and proven consistently. Do not let different nodes apply different rules.

Test:

- Request received just before expiry.
- Slow verification committing after expiry.
- Two requests straddling expiry.
- Clock offset between processing node and state-store node.
- Challenge expiring while waiting on an external provider.
- Concurrent revocation/expiry.

Explicitly state whether policy uses acceptance time or consumption time and verify every code path follows the same rule.

## 19. Race Between Logout, Revoke, and Verify

When a user logs out, a session is revoked, or an authenticator is disabled, pending challenges must be handled per policy.

Test:

- Logout before submitting proof.
- Logout while verify is running.
- Session revocation from another node.
- Factor removed/re-enrolled while challenge is active.
- Password reset or account recovery invalidating challenge.
- Administrator revokes authenticator.
- Risk engine locks transaction during verify.
- Concurrent revoke and consume operations.

A proof must not create a privileged session after the transaction or authenticator has been invalidated per policy. If a request wins the race before revoke commits, clearly define ordering, audit, and compensating actions.

## 20. Retry and Idempotency

Retries are normal network behavior. Replay is the reuse of an invalid proof. The system must distinguish the two.

Example:

- Client sends a verify request.
- Server successfully consumes the challenge.
- Response is lost on the return path.
- Client resends the request with the same transaction/request identity.

The system may return the completed transaction state under safe idempotency semantics without creating an extra independent authenticated session. Safe idempotency semantics are needed so forged request IDs or other sessions cannot retrieve an authenticated result.

Test:

- Retry with the same request ID and same transaction.
- Retry with the same proof and a different request ID.
- Retry from a different session.
- Retry after the session is revoked.
- Retry after expiry.
- Retry after the user starts a new transaction.

Do not store raw OTPs or proofs for idempotency. Use transaction state and an appropriate opaque reference.

## 21. TOTP: Time Step Is Not Automatically Single-Use

TOTP generates codes based on a secret and time step. The same code may be valid for a short period under a clock-skew policy. If the verifier accepts a time step multiple times, the same code can be replayed within that window.

A system seeking to prevent replay can record the accepted time step/counter for the authenticator and allow forward progression only per rules. Checking and updating must be atomic so two concurrent requests cannot both accept the same time step.

Test:

- Same TOTP within the same time step submitted twice.
- Two requests for the same time step run concurrently.
- Old time step submitted after a newer time step was already accepted.
- Clock skew within the allowed window.
- Same digit sequence coincidentally appearing in another time step.
- Authenticator re-enrolled.
- Multiple verifier nodes receiving the same proof.

Do not merely store "most recent OTP string" if that fails to distinguish time steps and could collide on coincidental code matches. Design must adhere to the method's counter/time-step semantics.

## 22. HOTP, SMS/Email OTP, and Recovery Codes

Methods have distinct semantics:

- **HOTP:** uses a counter; verifier must manage the counter and reject already-consumed counters.
- **SMS/email OTP:** typically tied to a specific challenge and TTL; requires single-use, attempt limits, resend semantics, and rate limits.
- **Recovery code:** typically a single-use secret; must be marked consumed atomically and never reused.
- **Backup code set:** must handle concurrent submissions of the same code and guarantee only one request wins.

Tests should not apply identical technical rules to every method, yet every method needs clearly defined replay protection.

## 23. Push Approval and Transaction Binding

Push MFA may display a confirmation prompt on a registered device. If the approval payload is not bound to the transaction, the user might approve a request different from what they believe they are confirming.

Test:

- Push challenge expires before user approves.
- User approves after the transaction was cancelled.
- Same approval response is re-sent.
- Approval for transaction A used for transaction B.
- Two push requests displayed simultaneously and user approves the wrong one.
- Number matching or transaction details do not match.
- Revoked device still receives pushes.
- Delayed push delivery after challenge is superseded.

Proof must be bound to the exact authentication transaction and displayed details as designed. Do not treat a generic Approve button as sufficient for every transaction.

## 24. WebAuthn/Passkey Challenge Binding

With WebAuthn, the relying party issues a random challenge, then verifies the assertion against credential, client data, origin, RP ID, and related conditions.

Test cases:

- Assertion returns a challenge different from the pending challenge.
- Challenge expired or already consumed.
- Old assertion re-sent.
- Assertion belonging to a different RP ID/origin.
- Credential does not belong to the current user/transaction.
- User verification/user presence flags fail policy.
- Revoked authenticator or deleted credential.
- Two requests submit the same assertion concurrently.

Signature counters can help detect certain anomalies, but for synced authenticators/passkeys, the counter may remain 0 or not increment straightforwardly. Do not rely on the counter as the sole replay protection mechanism; one-time challenges, origin/RP binding, and verifier state still must be checked.

## 25. Challenges Belonging to the Wrong User or Account

Wrong-user tests verify a proof cannot transfer across identities.

Example:

- User A generates a challenge.
- User B has a separate challenge.
- A's response is submitted in B's transaction.
- Client alters subject/user reference while keeping challenge ID.
- Request uses a valid challenge ID while the current session belongs to another user.

The expected result is rejection, leaving B's authentication state unchanged and disclosing no information indicating whether account A exists. Log a security event with a safe reference without logging the proof.

## 26. Challenges Belonging to the Wrong Session or Authentication Transaction

This is the core of wrong-session testing.

Example:

- Session A completes the password step and receives challenge A.
- Session B is created independently for the same user or another user.
- Client sends challenge A with proof from session B.
- The system must verify whether the challenge belongs to the current transaction/session.

Test variations:

- Same user, two different pre-auth sessions.
- Different users, two different sessions.
- Same browser, two tabs with two transactions.
- Same user, different browser/device.
- Session A logs out, then session B attempts to use the old challenge.
- Session A rotates after the password step.
- Challenge belonging to a step-up transaction submitted to a login transaction.

Do not compare user ID alone. The same user can have multiple valid authentication transactions; challenges must be bound to the exact transaction/purpose per policy.

## 27. Cross-Device Authentication: Distinguishing Valid Flows from Wrong-Session Usage

Some MFA flows intentionally allow starting on device A and completing on device B, such as cross-device passkeys or QR handoffs. Therefore, the rule "challenge must always stay in the same browser" cannot be applied blindly to every protocol.

A secure cross-device flow must define:

- Which transaction initiated the handoff.
- The token/nonce linking the two devices.
- Adequate entropy and expiry for the handoff token.
- Verification of the receiving device per protocol.
- Approval/proof applying only to the displayed transaction.
- Single-use or defined semantics for consuming the handoff token.
- User ability to cancel the transaction.
- Prevention of transferring the transaction to another user/tenant.

Test legitimate cross-device flows separately from tests using arbitrary challenges from another session. Expected outcomes depend on the published protocol and policy.

## 28. Session Fixation and Session Rotation

MFA typically involves a pre-auth step and an authenticated step. After MFA succeeds, the system must manage session state securely.

Test:

- Is the pre-MFA session identifier rotated per policy?
- Does the old session retain privileges of an authenticated session?
- Can an old challenge be used after session rotation?
- Can an attacker knowing the pre-auth session attach a proof to another transaction?
- Does logout properly revoke sessions and pending challenges?
- Are session cookies protected per policy?
- Can authentication transactions inadvertently cross tabs or browsers?

Do not check only whether the cookie changed. Verify privileges and bindings in server-side session state.

## 29. Resend, Supersede, and Challenge Invalidation

Resend may retain the same challenge or issue a new challenge. UI and server must agree on semantics.

If issuing a new one:

- Is the old challenge superseded?
- Is the old OTP still valid?
- Is delayed delivery of the old challenge handled?
- Are attempt counters preserved or reset per policy?
- Is rate limiting computed by user, factor, session, IP, or multiple dimensions?
- Can an attacker spam resend to invalidate the user's challenge?
- How many active challenges do two concurrent resends create?

If resend merely re-sends the same challenge, ensure it does not create a different proof or extend expiry outside policy. Test both server state and UI behavior.

## 30. Attempt Limits, Throttling, and Lockout

MFA must protect against brute-force and abuse without creating easy denial-of-service opportunities.

Test:

- Consecutive invalid proofs reaching the attempt limit.
- Multiple concurrent invalid requests.
- Requests distributed across multiple application nodes.
- Resend not resetting attempt counters outside policy.
- New challenge not inadvertently bypassing account-level throttling.
- Accurate lockout and unlock semantics.
- Appropriate rate limits by user/factor/transaction/device/network.
- Error messages not revealing account existence.
- One user unable to lock out another user's account simply by sending bad requests.

Do not use indefinite lockouts unless policy requires it; select appropriate throttling/backoff/risk controls and test the recovery path.

## 31. MFA Enrollment and Factor Lifecycle

A challenge can become invalid when factor state changes.

Test:

- Authenticator removed while challenge is active.
- User enrolls a new factor.
- TOTP seed rotated.
- Passkey revoked.
- Device marked lost.
- Account suspended.
- Recovery flow changes factor state.
- Administrator resets MFA.
- Old challenge submitted after new enrollment.

Challenges must be validated against current factor state per policy. Do not accept a proof merely because it was generated while the factor was active if the factor was revoked before consumption.

## 32. Testing Multiple Tabs, Browsers, and Devices

A user can initiate multiple authentication transactions:

- Tab A signs into service X.
- Tab B starts step-up for service Y.
- Mobile receives push for transaction A.
- Another browser submits response for transaction B.

Test whether challenges mix across transactions, tabs, or devices. The system must specify when multiple parallel transactions are allowed and when a new transaction supersedes an old one.

Do not lock an entire user to a single challenge if policy allows multiple valid transactions; yet never let proof for one transaction complete another.

## 33. Check Ordering and Fail-Closed Behavior

A verifier often needs to check multiple conditions:

- Challenge exists.
- Challenge is active and not expired.
- Challenge belongs to the right subject.
- Challenge belongs to the right authentication transaction.
- Purpose/factor/context matches.
- Factor is still active.
- Proof is valid per protocol.
- Attempt/rate policy permits.
- Challenge is not already consumed.
- Consumption commits atomically.

Optimal ordering may vary by architecture, but success must never be returned before required checks and consumption state are guaranteed. When the state store, time source, or replay check is unavailable, the system must follow fail-closed policy for sensitive authentication rather than skipping checks to boost availability.

## 34. Testing API and Response Behavior

Use an appropriate test client or interface to verify:

- Non-existent challenge ID.
- Malformed challenge ID.
- Wrong proof.
- Challenge expired/consumed/revoked/superseded.
- Subject/session/transaction mismatch.
- Factor disabled.
- Attempt limit reached.
- Rate limit exceeded.
- State store unavailable.
- Duplicate request.
- Request missing authorization context.
- Invalid content type or message shape.

External responses should avoid leaking excessive detail to attackers. The system may log detailed internal reason codes while returning appropriate messages consistent with the threat model.

## 35. Testing Multi-Node and Multi-Region Synchronization

A distributed system may store challenges in a database, cache, message queue, or across regions.

Test:

- Two nodes verify the same challenge.
- Node A consumes, while node B reads stale cache.
- Replication lag between regions.
- Lost cache invalidation.
- Database transaction timeout after update.
- Network partition between verifier and state store.
- State store failover while challenge is active.
- Retry routed to a different region.
- Clock offset across nodes.

Do not rely on an in-memory lock on a single node to prove system-wide single-use. Test the actual authoritative state mechanism and consistency model.

## 36. Test Fixtures and Safe Environments

Use test accounts, synthetic factors, and test delivery sinks.

- Do not send test OTPs to real phone numbers/emails without authorization.
- Do not use production TOTP seeds or recovery codes.
- Do not copy real session cookies, bearer tokens, or assertions into test reports.
- Create dedicated users and authenticators per scenario.
- Clean up fixtures according to procedure.
- Restrict privileges of test identities.
- Isolate test tenants/environments from production.
- Use fake canary secrets to test logging/redaction.
- Record test data versions and reset state between runs.

A test suite must be repeatable without affecting real users or locking real accounts.

## 37. Deterministic Clocks and Time Testing

To test expiry reliably, use a controllable test clock or time provider in the test environment.

Steps:

1. Set a simulated time before issuing the challenge.
2. Issue challenge and record issued_at/expires_at.
3. Verify at a time before expiry.
4. Advance clock to exact expiry.
5. Verify again.
6. Advance clock past expiry.
7. Check state transitions and audit.
8. Repeat across multiple verifier nodes.
9. Test clock offsets and time-source failures.

Do not alter production clocks to test expiry. Test clocks must be restricted to test environments and never accidentally enabled in production.

## 38. Property-Based and Invariant Testing

Beyond fixed test cases, generate controlled random sequences of operations:

- Issue challenge.
- Resend.
- Verify success/failure.
- Expire.
- Revoke.
- Logout.
- Retry.
- Concurrent verify.
- Start new transaction.

After each sequence, assert invariants:

- A challenge never has multiple successful consumptions.
- Expired/revoked/superseded challenges are never accepted.
- Proofs never switch subjects/transactions.
- No authenticated session exists when a challenge is incomplete.
- Attempt counters never decrease due to races.
- No revoked factor can complete a new challenge.
- Audit events contain no secrets.

Property-based testing adds coverage for diverse interleavings; it complements rather than replaces protocol- and policy-based tests.

## 39. Safe Logging, Telemetry, and Audit

Log enough to investigate without logging secrets.

Safe to log:

- Opaque challenge ID.
- Pseudonymous subject reference.
- Authentication transaction reference.
- Factor type/reference.
- Event type: issued, verified, rejected, consumed, expired, revoked.
- Timestamp and source node.
- Reason category.
- Appropriate attempt counter/bucket.
- Correlation ID.
- Policy/config version.

Do not log:

- OTPs.
- TOTP seeds.
- Recovery codes.
- Push approval secrets.
- WebAuthn private keys or unnecessary raw sensitive assertion data.
- Session cookies.
- Access/refresh tokens.
- Handoff secrets.
- Full request payloads containing authentication data.

Audits should indicate internally whether a proof was rejected for expiry, replay, or binding mismatch at an appropriate level, while public responses must not aid account or factor enumeration.

## 40. Metrics and Defect Detection Signals

Track metrics:

- Challenges issued/verified/rejected.
- Rejection reasons by category.
- Expired challenge acceptance count — target 0.
- Replay acceptance count — target 0.
- Duplicate consume success — target 0.
- Wrong-session/wrong-transaction acceptance — target 0.
- Concurrent verification conflicts.
- Challenge delivery latency.
- Resend rate.
- Expiry-before-delivery rate.
- Lockout/throttle rate.
- State store errors.
- Clock offsets.
- Factor revocation delay.
- Cross-device handoff success/failure.

Do not build dashboards containing OTPs, seeds, or raw session identifiers. Use counts, opaque references, and aggregations per policy.

## 41. Rollout and Release Gates

Before rollout, require:

- Expiry boundary tests.
- Replay tests for each supported factor type.
- Concurrent verify and atomic consume tests.
- Wrong user/session/transaction tests.
- Resend, revoke, and logout race tests.
- Multi-node/multi-region behavior tests.
- Attempt limit and rate limiting tests.
- State-store/time-source failure tests.
- Logging/redaction tests.
- Client/app version compatibility checks.
- Canary/feature flag and monitoring.
- Rollback plan that does not weaken MFA policy.

Do not roll out broadly if replay or wrong-session acceptance still occurs. A false reject impacts UX; a false accept can break assurance. Both risk categories must be triaged separately.

## 42. Incident Response When Defects Are Found in Production

If expired, replayed, or wrong-session challenges are found to be accepted:

1. Verify the issue and scope using minimized evidence.
2. Identify affected factor types, versions, regions, and transaction types.
3. Pause rollout or disable the faulty processing path per emergency policy.
4. Assess which challenges/sessions/tokens may still be valid.
5. Revoke/invalidate affected state under an authorized plan.
6. Consider step-up/re-authentication based on risk and user impact.
7. Preserve audit evidence without collecting secrets into incident channels.
8. Notify the Security/Identity owner and Incident Commander.
9. Verify the fix with regression/concurrency tests.
10. Monitor false rejects, user lockouts, and recovery impact after mitigation.

Do not default to resetting every authenticator or forcing all users to change factors before assessing scope. Containment actions must be proportionate to evidence and risk.

## 43. Comprehensive Practical Exercise

### 43.1. Scenario

An application supports MFA via TOTP and push approval. A user signs in on browser A, completes the password step, and receives pre-auth session A. The server issues challenge C1 with a 120-second TTL. The user requests resend after 30 seconds, and the server issues C2. Delivery of C1 reaches the device after C2. Meanwhile, two verifier nodes concurrently receive the same proof for C2. One request arrives from session A; the other comes from session B of the same user. After one request returns success, the client loses the response and retries from session A.

Simulated data:

- C1 created at 10:00:00, expires at 10:02:00.
- C2 created at 10:00:30, expires at 10:02:30.
- Policy specifies resend creates a new challenge and supersedes the old challenge.
- Policy requires challenges to be bound to the authentication transaction and pre-auth session.
- Both verifier nodes share the same state store, but caches may be stale for 2 seconds.
- Client clock is 90 seconds faster than the server.
- Push approval has its own transaction reference.
- TOTP verifier accepts a policy time-step window and must prevent reuse of an already-accepted step.

### 43.2. Questions

1. Is C1 still valid after C2 is issued?
2. How must delayed delivery of C1 be handled?
3. Does a faster client clock keep C1/C2 valid longer?
4. What result must the two verifier nodes produce when both receive the proof for C2?
5. Can a request from session B of the same user use challenge C2?
6. If the first response is lost, how should the retry from session A be handled?
7. What invariant can a 2-second stale cache violate?
8. Can a push approval for transaction A be used for transaction B?
9. How must two concurrent submissions of the same TOTP time step be handled?
10. Which tests are required before rollout?

### 43.3. Suggested Answers

**1.** No, per policy, resend creates a new challenge and supersedes C1. C1 must be rejected even though its original TTL has not elapsed.

**2.** Late delivery should be recognized as a superseded challenge; UI should not prompt the user to enter the old code. Server still rejects C1.

**3.** No. Expiry is determined by a server-side time source. The client clock affects only display if used by the UI; it must not serve as an authority.

**4.** Only one request may atomically consume C2. The other request must receive a duplicate/already-consumed result or idempotent outcome per policy without creating a second independent authentication.

**5.** No. Same user is insufficient; C2 must match the exact authentication transaction and pre-auth session, unless this is a clearly designed cross-device handoff flow.

**6.** The retry may receive the completed transaction status under safe idempotency semantics. No extra authenticated session may be created, nor may session B receive the result.

**7.** A stale cache could cause node B to see C2 as still active after node A consumed it, yielding duplicate success if consumption is not checked against an authoritative atomic store.

**8.** No. Push approval must be bound to the transaction reference and the details confirmed by the user.

**9.** Only one request may be accepted for the time step per replay policy. Checking the matched step and updating state must be atomic.

**10.** Expiry boundaries, supersede, delayed delivery, cross-session, concurrent verification across nodes, idempotent retry, stale cache, push transaction binding, TOTP same-step replay, clock skew, factor revocation, and audit/redaction.

### 43.4. Passing Criteria

Learners pass when they:

- Explain expiry using server-side time.
- Correctly identify superseded challenges.
- Prove single-use across multiple nodes.
- Distinguish same-user from same-session/transaction.
- Design idempotent retries without creating extra authenticated sessions.
- Test push transaction binding and TOTP replay semantics.
- Identify limits caused by caches, clocks, and distributed state.
- Exclude real secrets/proofs from evidence.

## 44. MFA Challenge Testing Drill Matrix

Execute in an authorized test environment with test users, synthetic factors, and test delivery sinks. Do not test against real accounts or authenticators without approval. Each test must record policy version, factor type, transaction, time source, expected result, actual result, and safe evidence.

| ID | Scenario | Passing condition |
| --- | --- | --- |
| **MFA01** | Verify immediately before expiry | Accepted if all other bindings and policies pass |
| **MFA02** | Verify right at expiry boundary | Rejected per defined expiry semantics |
| **MFA03** | Verify after expiry | Rejected and internal reason logged |
| **MFA04** | Client clock faster than server | Does not extend challenge validity |
| **MFA05** | Client clock slower than server | Does not alter server-side decision |
| **MFA06** | Application nodes have clock skew | Verifiers apply the same expiry policy |
| **MFA07** | Response arrives after expiry despite being created before expiry | Handled per published acceptance/consume semantics |
| **MFA08** | SMS/email delivery arrives after expiry | Proof is not accepted |
| **MFA09** | Resend creates new challenge | Old challenge superseded per policy |
| **MFA10** | Old delivery arrives after resend | UI/server does not accept old challenge |
| **MFA11** | Same OTP submitted twice sequentially | Reuse is rejected |
| **MFA12** | Same OTP submitted concurrently to two nodes | Only one consumption succeeds |
| **MFA13** | Proof resubmitted after logout | Rejected per session/transaction state |
| **MFA14** | Proof resubmitted after session revocation | Does not create authenticated session |
| **MFA15** | Old proof submitted into new transaction | Transaction binding prevents acceptance |
| **MFA16** | User A's challenge used for User B | Subject binding prevents acceptance |
| **MFA17** | Session A's challenge used in Session B | Session/transaction binding prevents acceptance |
| **MFA18** | Same user with two pre-auth sessions | Challenges are not interchangeable between sessions |
| **MFA19** | Two tabs start two authentication transactions | Proof does not complete the wrong transaction |
| **MFA20** | Officially supported cross-device flow | Only properly bound handoffs are accepted |
| **MFA21** | Cross-device handoff token expired | Handoff rejected |
| **MFA22** | Handoff token used twice | Single-use/transaction semantics preserved |
| **MFA23** | Push approval arrives after transaction cancelled | Old approval not accepted |
| **MFA24** | Push approval of transaction A sent for B | Transaction binding prevents acceptance |
| **MFA25** | Push approval re-sent | Does not create a second independent authentication |
| **MFA26** | TOTP same time step sent twice | Reuse rejected per replay policy |
| **MFA27** | TOTP same time step sent concurrently | Only one request consumes |
| **MFA28** | Old TOTP time step sent after newer step | Counter/step policy prevents replay |
| **MFA29** | TOTP clock-skew window at boundary | Accepted/rejected per published policy |
| **MFA30** | Already-consumed HOTP counter re-sent | Old counter rejected |
| **MFA31** | Recovery code used concurrently twice | Only one request consumes successfully |
| **MFA32** | Factor revoked while challenge still active | Proof does not complete per policy |
| **MFA33** | User logs out while verify is running | Revoke/consume ordering preserves invariants |
| **MFA34** | Verify and resend run concurrently | Outcome follows transaction/state policy |
| **MFA35** | Verify and expiry run concurrently | Consistent expiry/consume semantics |
| **MFA36** | Verify and administrator revoke run concurrently | Does not authenticate after revoke wins in commit order |
| **MFA37** | Two verifier nodes read stale cache | Authoritative consume still prevents duplicates |
| **MFA38** | State store timeout during verify | Fail-closed, no replay check bypass |
| **MFA39** | Retry same request ID after lost response | Idempotent result, no new session created |
| **MFA40** | Retry proof with different request ID | Does not turn into an independent verification |
| **MFA41** | Multiple concurrent invalid requests | Attempt limit/rate limit cannot be bypassed |
| **MFA42** | Continuous resends across multiple nodes | Consistent throttling, no challenge spamming |
| **MFA43** | Valid challenge ID but wrong purpose | Purpose binding prevents cross-use |
| **MFA44** | Audit/telemetry records verify result | No raw OTPs, seeds, cookies, or tokens |
| **MFA45** | End-to-end regression after fix | Expiry, replay, race, and wrong-session invariants all pass |

### 44.1. Evidence to Retain

- Test ID and test run ID.
- Factor type and policy/config version.
- Synthetic user/transaction reference.
- Opaque challenge ID, containing no proof.
- Issued-at, expires-at, and verifier time.
- Processing node/region.
- Request ordering/concurrency arrangement.
- Expected and actual state transitions.
- Consume/duplicate/replay outcomes.
- Session issuance count and transaction status.
- Audit event references.
- Clock offset, cache/state-store conditions.
- Findings, owner, severity, and retest evidence.

## 45. Pre-Deployment Checklist for MFA Changes

### Expiry and Time Handling

- [ ] Expiry is decided on the authoritative server/verifier side.
- [ ] Boundary semantics before, at, and after expiry are defined.
- [ ] Challenge TTL is separated from OTP/TOTP/session lifetimes.
- [ ] Clock skew, time sources, and distributed nodes are tested.
- [ ] Delayed deliveries and late responses are clearly handled.
- [ ] No mechanism automatically extends expiry outside policy.

### Replay and Single-Use

- [ ] Challenges/proofs are consumed strictly per defined semantics.
- [ ] Duplicate verifications do not create independent authenticated sessions.
- [ ] Atomic consumption is tested sequentially and concurrently.
- [ ] TOTP/HOTP/recovery codes have appropriate replay handling.
- [ ] Push/WebAuthn proofs bind to the exact transaction/challenge.
- [ ] Resend/supersede/revoke/logout invalidation is tested.
- [ ] Retry/idempotency does not bypass the single-use rule.

### Session and Transaction Binding

- [ ] Challenges bind to the right subject and authentication transaction.
- [ ] Pre-auth sessions and authenticated sessions are distinguished.
- [ ] Wrong-user/wrong-session/wrong-purpose attempts are rejected.
- [ ] Multiple tabs and multiple devices do not swap transactions.
- [ ] Cross-device flows operate only through the designed handoff.
- [ ] Session rotation/logout/revocation enforce policy.

### Operations and Rollout

- [ ] Attempt limits, resends, and rate limits withstand concurrency.
- [ ] State-store/cache failures do not cause the verifier to fail open.
- [ ] Logs/audits contain no secrets or raw proofs.
- [ ] Metrics can detect expired/replay/wrong-session acceptance.
- [ ] Test fixtures do not use production authenticators or accounts.
- [ ] Canary/rollback/incident response are prepared.
- [ ] Regression suite runs across supported factor types.
- [ ] Evidence and owners for all findings are recorded.

## Summary

MFA testing must go deep into challenge lifecycle and binding, not merely confirm that a correct code can sign in. Expiry must be decided by an authoritative time source; replay must be blocked according to each factor's semantics; consumption must remain safe under concurrent requests; and challenges must belong to the right user, authentication transaction, purpose, and session context. For cross-device authentication, only a specifically designed and protected handoff flow is a valid exception.

A complete test sequence is **issue challenge -> bind identity/session/transaction -> deliver -> verify expiry and factor proof -> atomically consume -> establish authenticated session -> audit safely**. Test interleavings among verify, resend, revoke, logout, and expiry across multiple nodes; test network errors, stale caches, clock skew, and retries. Only when every invariant is proven with repeatable tests, safe telemetry, and clear release gates can an organization trust that MFA preserves assurance under real-world operating conditions.
