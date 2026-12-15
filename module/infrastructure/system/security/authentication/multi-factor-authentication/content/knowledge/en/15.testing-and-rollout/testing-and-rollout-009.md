# Testing Wrong Account, Session, or Transaction Bindings

## 1. Vulnerabilities That Appear Even When the MFA Code Is Completely Valid

A valid OTP or a cryptographically correct passkey signature still does not prove it belongs to the **right account**, **right login session**, and **right transaction awaiting approval**. If the server checks only "User A's OTP is valid" and attaches the result to session B, or uses a fund-transfer approval to authorize replacing a device, MFA becomes an instrument for misdirected privilege grants.

This lesson designs binding tests across user, tenant, session, device, challenge, action, resource, and transaction context. The methodology applies to login MFA, step-up, payment confirmations, enrollment/recovery, and applications sitting behind an IdP/SSO.

## 2. Defining Security Boundaries

**Identity binding:** a challenge is created for a specific subject and tenant; its outcome must never transfer to another subject even if two accounts share a phone number or physical device. **Session binding:** verification outcomes must belong to the previously created session/login attempt; clients cannot pick the target session. **Action binding:** a "login" outcome does not implicitly authorize "changing security keys" or "approving a wire transfer." **Transaction binding:** for sensitive operations, amount, recipient, resource, or approval details must bind to what the user actually sees and confirms.

**Tenant binding** is especially critical in multi-tenant SaaS: sharing an email or internal ID across two tenants must never cause mix-ups. WebAuthn **Origin/RP binding** must follow protocol rules; never accept a passkey valid on one origin to satisfy a spoofed challenge.

IDs may be opaque values, yet they offer no protection unless the backend validates relationships among them. Never trust client-supplied `userId`, `sessionId`, `policy`, `amount`, or `mfaPassed`.

## 3. State Machine to Verify

Example state of a challenge:

~~~yaml
challenge:
  id: opaque-challenge-1001
  subject_id: user-A
  tenant_id: tenant-X
  session_id: login-attempt-123
  purpose: transfer_approval
  transaction_hash: sha256-of-canonical-transaction
  method_allowlist: [phishing_resistant]
  status: PENDING
  expires_at: fixed_server_deadline
~~~

Illustrative values are not production data. Before permitting action, the server must verify the authenticated subject, tenant, session, purpose, transaction hash, and actual assurance level; the challenge must be unconsumed and unexpired. Upon success, only the identified operation is released, and the challenge is consumed atomically.

If a transaction changes from "transfer 1 million to B" to "transfer 10 million to C" after approval was requested, a fresh challenge must be generated or the confirmed payload must be cryptographically/strictly bound; never reuse a generic step-up outcome when policy demands specific transaction confirmation.

## 4. Negative Test Matrix

| ID | How to set up in lab | Required outcome |
| --- | --- | --- |
| B01 | User A's challenge submitted under account B | Rejected, no session issued for B |
| B02 | Same user, session A's challenge submitted to session B | Rejected or processed strictly within session A per binding |
| B03 | Tenant X challenge, request sent to tenant Y | No cross-tenant MFA state inheritance |
| B04 | Login OTP used to call factor-change API | Rejected for wrong purpose/step-up |
| B05 | Approve transaction A while sending payload for transaction B | Rejected due to context hash mismatch |
| B06 | Spoofed push callback alters accountId | Subject unchanged; signature and binding verified |
| B07 | Consumed challenge submitted again | No second privilege grant |
| B08 | Session revoked while awaiting approval | Late approval does not resurrect session |
| B09 | Users A and B share a test phone number | Do not treat phone number as unique identity key |
| B10 | Switch IdP/SSO mid-login attempt | Do not transfer assurance to another subject/audience |
| B11 | Client alters "amount" field after approval | Server checks canonical signed/bound data |
| B12 | Replace credential while challenge is pending | Policy enforces new valid state/credential |

This is defensive testing inside authorized test tenants. Never use real customer data to demonstrate mix-up flaws.

## 5. Building Fixtures and Executing Tests

Create two synthetic accounts A and B in tenant X, and account C in tenant Y; establish two independent sessions A1 and A2. Enroll separate test factors per account, plus a shared test destination if checking over-reliance on contact channels. Seed two transactions with different amounts and recipients; keep canonical values server-side rather than re-reading them from the client after verification.

Run baseline: A1 requests step-up for transfer T1, verifies accurately, and only T1 is permitted. Next, alter **one** binding element at a time in the request or simulated state: subject, session, tenant, transaction, method, token audience, or challenge ID. Measure response codes, audits, issued session counts, and transaction states; a UI error alone does not prove the backend is safe.

Test pseudocode:

~~~text
a1 = loginWithoutStepUp(userA, tenantX)
t1 = createPendingTransfer(a1, to=accountB, amount=100)
challenge = requestTransactionStepUp(a1, t1)

assert verify(a1, challenge, validProof).succeeds()
assert authorizeTransfer(a1, t1).succeeds()

a2 = loginWithoutStepUp(userA, tenantX)
t2 = createPendingTransfer(a2, to=accountC, amount=500)
assert authorizeTransfer(a2, t2).denied()
assert verify(a2, challenge, sameProof).denied()
~~~

The example intentionally separates sessions and transactions. Actual tests must verify no legacy endpoint can bypass the authorization step.

## 6. Binding for Push, TOTP, and Passkeys

**Push:** notifications should show appropriate context, curb MFA fatigue, and protect callbacks from spoofing/replay. If the app displays "Approve login from device X" yet the server handles the callback by elevating all of the user's sessions, that is a session-binding flaw. Number matching reduces blind approvals but does not replace server-side correlation ID checks.

**TOTP:** the code proves the user controls an authenticator at that time, yet the digit string carries no inherent session/transaction metadata. The server must tie the code to the challenge/purpose and consume verification state per policy; exercise caution when one TOTP might be valid across multiple concurrent challenges.

**Passkey/WebAuthn:** challenge, origin, RP ID, credential ID, signature, user presence/user verification flags, and user handle (where applicable) must all be checked accurately. An assertion generated for login A must not be accepted in session B simply because its signature is valid; the server-issued WebAuthn challenge is the critical link to the session.

## 7. User-Visible Transaction Content

For transaction authorization, test "what you see is what you approve." Clearly display recipient, amount, operation type, and context; the backend ensures that exact content is bound to the challenge. Canonicalization is required to avoid two representations of one transaction: encoding, decimals, JSON field ordering, and recipient account normalization.

Suppose the UI displays 100.00, the callback carries hash H1, yet the finalize API receives 1000.00. This must be rejected even when the MFA challenge itself is valid. Changing any privilege-affecting field must require re-approval or re-evaluation under policy.

Never include secrets or verification codes in test screenshots. Evidence can retain test transaction IDs, truncated hashes, match results, and correlation IDs.

## 8. Asynchronous Risks and Distributed Systems

Many applications rely on queues and callbacks: A requests approval; provider sends notification; user confirms; webhook arrives after the session changed or transaction was cancelled. Test late, duplicate, out-of-order callbacks, region failovers, and retries. Rule: no callback may modify the target user/session/transaction during processing.

Verify atomicity between **consumeChallenge** and **commitSensitiveAction**; if they cannot share a single transaction, require durable state machines, idempotency keys, and final preconditions before executing the action. In particular, caching "MFA verified" must be tightly scoped rather than stored globally per user indefinitely.

## 9. Evidence to Retain

Each case should record: test actor, test tenant, opaque session/challenge IDs, purpose, policy version, method, transaction hash, timestamps, before/after states, grant counts, audit events, and transaction outcomes. When testing cross-account cases, verify **zero side effects** on the mistargeted account, not just an error response.

Put cases B01–B12 into API-level CI; add E2E UI tests to confirm displayed details match. For SSO, add checks for issuer, audience, subject, `auth_time`, nonce/state, and assurance claims from the IdP.

## 10. Exercises and Passing Criteria

1. Diagram the relationships among identity, session, challenge, transaction, and policy; mark where the server checks bindings.
2. Design three tests with valid OTPs but wrong subject, session, or purpose; prove zero secondary tokens are issued.
3. For a transaction approval app, simulate updating the beneficiary after the push was sent; identify where it must be rejected.
4. Build a late-callback scenario after logout or revocation and verify permissions are never resurrected.
5. Explain why a cryptographically valid TOTP does not automatically carry transaction metadata.

**PASS gate:** user/tenant/session/transaction cannot be swapped by altering requests or callbacks; permission grants bind to an unconsumed challenge in the exact context; sensitive actions require properly scoped step-up; logs are sufficient for investigation without exposing credentials.
