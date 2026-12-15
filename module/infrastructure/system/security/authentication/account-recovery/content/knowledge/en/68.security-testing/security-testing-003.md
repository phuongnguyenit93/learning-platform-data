# Replay security test in account recovery

## 1. Goal of replay testing

**Replay** is the retransmission of a message or piece of evidence already processed by the system, aiming to make the system accept previously spent authority again. In account recovery, that message might carry a password reset link, OTP, recovery code, recovery grant, or an authenticator re-enrollment challenge.

For example, a user has already changed their password using token `T`. A subsequent request still uses `T` but sets a different password. If the second request continues to modify the account, the token is not truly single-use, even if it was generated randomly and has a lifetime of only a few minutes.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, testing must cover flows for lost passwords, MFA, passkeys, and authenticator devices. What must be protected is the authority to mutate account state: spent evidence must not continue setting passwords, removing MFA, adding passkeys, or creating new recovery sessions outside the granted contract.

[OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) recommends that reset tokens or codes have an expiration time and be single-use. These two properties must be tested separately: expiration prevents late use, whereas single-use prevents reuse even while still within the validity window.

[NIST SP 800-63B-4, Replay Resistance](https://pages.nist.gov/800-63-4/sp800-63b.html#replay) explains that replay resistance in authentication protocols goes beyond transport-channel protection. HTTPS remains necessary, but it does not automatically stop an application from re-accepting a message captured at an endpoint.

The matrices, endpoints, test code, and transaction models below are lesson examples. They must be mapped onto the product's actual contract rather than treated as schemas mandated by OWASP or NIST.

### Replay does not mean every retransmission is an attack

A browser may resend a request on network loss; a user may double-click; a proxy may retry; a queue may deliver an event multiple times. A system may return the receipt of the prior operation while still guaranteeing that only one mutation was committed.

Conversely, when a party who intercepted a token uses it **before** the account owner, that is an issue of exploiting valid unspent evidence. A test that blocks the second use does not prove the first use always came from the legitimate owner. Understand this limit so you do not overclaim.

## 2. Identify the exact object that must be single-use

A flow may exchange evidence across multiple steps. Do not test only the token in the email while ignoring the authority that token spawns.

```mermaid
flowchart LR
    A[Recovery evidence] --> B[Verify and consume evidence]
    B --> C[Scoped recovery authority]
    C --> D[Confirm credential change]
    D --> E[Complete and invalidate spent authority]
```

The diagram illustrates a design with a step exchanging evidence for a recovery grant. Another design might use the token directly at the final operation. Document the actual model before establishing expectations.

| Object | Unit to track | Test questions |
|---|---|---|
| Email reset token | One token belonging to one request and account | After a successful redemption, can the token change the password again? |
| OTP sent via recovery channel | Challenge, account, purpose, and code generation | Can an old OTP open an extra grant or re-verify a completed challenge? |
| Stored recovery code | One code within an account's code set | Can a used code initiate another recovery? |
| Recovery grant | One authority for a specific action set and flow | After completion, can the grant keep adding credentials or spawning child grants? |
| Passkey registration challenge | One ceremony, account, and verification context | Can an old ceremony response be accepted for a new registration? |
| Recovery session | Scoped session and flow lifecycle | Can a completed session still invoke privileged endpoints? |
| Queued command | One accepted operation | Does redelivering an event cause an extra business mutation? |

At the new-password entry step, a policy error or mismatch in confirmation input may be allowed to be corrected and resubmitted before authority is consumed. That is a contract choice. Distinguish requests that did not yet meet conditions from requests that already completed the credential change.

If the product allows only one grant from a single OTP verification, creating two grants after submitting the same OTP twice is a bug even if each resulting grant is single-use. Authority was duplicated at the exchange step.

## 3. Define the oracle using business state

An **oracle** is how a test determines pass or fail. For replay, a single HTTP status is usually insufficient.

Given evidence `P` eligible to perform one final change, define:

```text
U(P) = number of times authority from P is accepted for the final operation
M(P) = number of credential mutations committed from that authority
G(P) = number of new recovery authorities issued from exchanging P
```

An illustrative contract requires `U(P) <= 1` and `M(P) <= 1`. If `P` is exchanged for exactly one grant, then `G(P) <= 1`. Each quantity must be measured at the proper layer, not inferred from access log line counts.

| Observed signal | What can be concluded | What cannot yet be concluded |
|---|---|---|
| Second request receives 400 | Public error response occurred | Credential was not mutated before returning the error |
| Both requests receive 200 | Public contract returned success twice | Two mutations occurred; one response may be a prior receipt |
| Only one current password hash | One final value exists | It could have been overwritten multiple times before snapshotting |
| Credential version increments once, one operation committed | Evidence of one mutation in the fixture | All other API paths are replay-resistant |
| Multiple audit events exist | Multiple observations or attempts occurred | Multiple credential changes occurred |
| Queue delivers event twice | Duplicate delivery occurred | Consumer applied two business effects |

In a fixture free of competing activity, you can use a combination of credential version, operation ID, grant state, and committed mutation count. In a shared environment, filter by the test's account and operation; system-wide counters prove nothing.

Auditing should distinguish `recovery_attempted`, `recovery_committed`, and `recovery_replay_rejected`. Multiple rejected attempts may legitimately emit multiple audit events. The single-use criterion rests on authority and business impact.

## 4. Prepare fixtures and test evidence

Each scenario uses a dedicated synthetic account or is explicitly reset. Existing credentials, open flows, evidence expirations, and the account's security epoch must be known beforehand.

A minimal fixture includes:

- `account-A` in tenant A, plus a reference account in tenant B.
- Mail sink or SMS sandbox to retrieve the exact evidence generated by the test.
- Two valid new credentials, referred to by aliases `candidate-A` and `candidate-B` in reports.
- A way to read committed state via an access-controlled internal observation interface.
- A controllable clock for time tests, plus routing capability to multiple instances for distributed tests.

Do not record raw tokens, OTPs, recovery codes, passwords, or cookies in reports. Use internal grant IDs, operation IDs, or fixture labels to correlate evidence. If a fingerprint is needed for high-entropy random bearer tokens, use an HMAC dedicated to observability; avoid public fingerprints of short easily brute-forced codes. Secrets used during test runs stay in a controlled temporary store.

Before and after snapshots should follow a structure like:

```text
account_ref: fixture-account-A
credential_version: 17
security_epoch: 6
grant_state: ACTIVE
committed_recovery_operations: 0
new_authenticator_count: 0
operation_ref: fixture-operation-42
```

Numbers are illustrative data. Do not assume every product has these exact fields; test adapters may pull equivalent evidence from business tables or test APIs. Observation endpoints exist solely for test environments and must not become public APIs exposing account state.

## 5. Replay test matrix

| ID | Scenario | What must be proven |
|---|---|---|
| R01 | Valid redemption then resend exact request | No second mutation or new authority |
| R02 | Reuse token with a different target credential | Credential from first run is not overwritten |
| R03 | Two concurrent requests using one grant | At most one change commits |
| R04 | Redeem on instance A, replay via instance B | Consumption state holds across instances |
| R05 | Restart instance then replay spent evidence | Consumed authority does not revive from cache loss |
| R06 | Use already verified OTP to exchange extra grant | Authority is not duplicated from same challenge |
| R07 | Use spent recovery code in another flow | Code does not open another recovery |
| R08 | Use another account's or tenant's grant | No change outside the bound principal and tenant |
| R09 | Use evidence at an endpoint with a different purpose | Password reset authority cannot remove MFA |
| R10 | Resend or issue new evidence generation | Old evidence follows published policy |
| R11 | Replay after cancel, revoke, or epoch change | Old authority is not re-accepted |
| R12 | Timeout after commit, client retries | May return prior receipt, no second commit |
| R13 | Same idempotency key with different payload | New payload is not applied under old operation |
| R14 | Expired before authority acceptance time | Credential is not changed with expired evidence |
| R15 | Failure and rollback between consume and mutation | No half-committed state appears |
| R16 | Duplicate event or callback after completion | Flow does not reopen or repeat business effect |

Expiration, resend, and revocation are freshness-related conditions. Do not lump them into a single test: an unexpired but already spent token must be blocked for single-use; an unused but expired token must be blocked for expiration.

## 6. Sequential testing with changed payload

Assume the illustrative contract completes recovery via `POST /api/recovery/complete` and does not support returning receipts via an idempotency key.

```http
POST /api/recovery/complete HTTP/1.1
Host: recovery.staging.example.test
Content-Type: application/json

{"grant":"<fresh-fixture-grant>","newPassword":"<candidate-A-from-secret-store>"}
```

After the first call, wait until the operation actually commits. Record the operation ID, credential version, and grant state. If the API returns 202, track the operation to its terminal state using test observation mechanisms; acceptance does not equal completion.

Resend the first request, then send a request using the **same grant** while substituting the password with `candidate-B`.

```http
POST /api/recovery/complete HTTP/1.1
Host: recovery.staging.example.test
Content-Type: application/json

{"grant":"<same-fixture-grant>","newPassword":"<candidate-B-from-secret-store>"}
```

This contract expects both subsequent attempts to leave credentials unchanged. They may receive a generic public error code without revealing specifically whether the grant was spent or never existed. Specific HTTP codes are chosen by the product.

Compare versions and the mutation journal. If permitted in the fixture, verify via the test verifier that the current credential remains `candidate-A`; separately verify `candidate-B` is not accepted. Login checks can increment failure counters or trigger lockout, so control them to avoid interference.

A critical bug occurs when the server updates the password first, then discovers the token was already used and returns 400. A test asserting only 400 would miss the account re-takeover. Therefore, a post-replay snapshot is a mandatory part of the oracle.

## 7. Replay across exchange steps and authority boundaries

### OTP exchanged for a recovery grant

Illustrative test sequence:

1. Create challenge `C1` for account A and fetch the OTP from the sandbox.
2. Verify the OTP to obtain grant `G1`.
3. Resubmit the OTP with `C1` to attempt obtaining `G2`.
4. Repeat in another flow, on another instance, and in another recovery session per contract.
5. Count the actual new grants issued, not just compare response bodies.

If the contract permits retries via receipts, subsequent attempts may return the existing result reference under appropriate retrieval authorization. It must not turn consumed evidence into an unlimited source of new grants.

For short codes, the same numeric string can appear in two independent challenges. Do not design an oracle with a system-wide rule that "the string 123456 can only ever be used once forever." The tracking unit must reflect the account, challenge or verifier scope, and evidence type. When TOTP is used as a recovery factor, blocking reuse within its validity window must follow the appropriate authenticator scope; do not clear the used mark simply because the client starts a new flow.

### Account, tenant, purpose, and ceremony

Try changing the account ID or tenant ID in the request while keeping the grant unchanged. The server must resolve or match the principal against the granted authority; client-supplied account fields cannot broaden a grant's scope.

Similarly, a password-reset-only grant must not work at endpoints for removing MFA, changing a recovery address, or adding a passkey. If a product has grants covering multiple actions, clearly define which actions, how many times, and when they end; do not assume all grants share the same scope.

For passkeys, replaying an old registration response into a new ceremony must be checked against the ceremony's challenge and account, along with corresponding WebAuthn verification checks. Do not use signature counter changes alone as the oracle for ceremony freshness. Tests must distinguish replaying a protocol response from a user intentionally performing a new registration with a fresh challenge and sufficient authorization.

[WebAuthn Level 2, Registering a New Credential](https://www.w3.org/TR/webauthn-2/#sctn-registering-a-new-credential) describes matching the challenge in client data against the registration's challenge. When applied to recovery, tests must cover both completing an old ceremony and trying to inject that response into a different ceremony.

## 8. Two concurrent requests: testing the authorization decision point

A common bug appears when the server reads state first and updates it in a separate step:

```text
Instance A: reads grant ACTIVE
Instance B: reads grant ACTIVE
Instance A: changes credential to candidate-A
Instance B: changes credential to candidate-B
Instance A: marks grant USED
Instance B: marks grant USED
```

The final state is still `USED`, yet two mutations occurred. Adding a transaction annotation to a method does not automatically prove the sequence above is prevented; you must know the update predicates, locks, isolation levels, and whether operations actually execute inside the same transaction.

Concurrency tests should send two requests using the same grant and two distinct target credentials. Hold them at a barrier and release them nearly simultaneously. Use two independent connections; if the client or gateway serializes all requests, the test has not created the condition under test.

A client-side barrier only starts requests close together; it does not guarantee two transactions overlap at the decision point. In controlled integration tests, hooks can pause both at the appropriate step, inspect transactions, or use delay coordination tools. Hooks must live in test infrastructure and never create a verification bypass in production.

The expectation is one committed mutation while the other request creates no new authority. If one request fails with a transport error or gets rate-limited before reaching the decision point, that does not count as proof that consumption withstands races. Record which requests actually reached the backend and check final state after all operations complete.

### Transaction model to guide the oracle

The following example describes a design where grants and credentials reside in the same database. It uses an account lock to coordinate epoch changes and conditional consumption to decide authority. This is conceptual SQL to be adapted to the real database.

```sql
BEGIN;

-- Principal is resolved server-side from the grant; never trust client account input.
SELECT security_epoch
FROM account
WHERE tenant_id = :resolved_tenant
  AND account_id = :resolved_account
FOR UPDATE;

-- After acquiring the lock, read time from an authoritative clock.
-- :locked_epoch is the epoch just read; :authorization_time is not client-supplied.
UPDATE recovery_grant
SET state = 'USED',
    used_at = :authorization_time,
    operation_id = :operation_id
WHERE tenant_id = :resolved_tenant
  AND account_id = :resolved_account
  AND token_digest = :verified_digest
  AND purpose = 'PASSWORD_RESET'
  AND issued_epoch = :locked_epoch
  AND state = 'ACTIVE'
  AND expires_at > :authorization_time;

-- Proceed only if affected rows = 1; otherwise rollback with no mutation.
UPDATE account
SET password_hash = :prepared_password_hash,
    credential_version = credential_version + 1,
    security_epoch = security_epoch + 1
WHERE tenant_id = :resolved_tenant
  AND account_id = :resolved_account
  AND security_epoch = :locked_epoch;

-- Also require affected rows = 1.
INSERT INTO recovery_operation(operation_id, tenant_id, account_id, state)
VALUES (:operation_id, :resolved_tenant, :resolved_account, 'COMMITTED');

INSERT INTO outbox(operation_id, event_kind, state)
VALUES (:operation_id, 'RECOVERY_COMPLETED', 'PENDING');

COMMIT;
```

The model assumes the token digest uniquely identifies the grant within the appropriate scope, the operation ID has a unique constraint, and the outbox has a unique constraint on the operation/event kind pair. Password policy validation and password hash preparation occur via the appropriate path before the short lock section; never store raw passwords in operations or outbox records.

The example design increments the security epoch on a successful reset because its contract invalidates older grants for the same account. Grant-issuance paths and epoch-changing paths must coordinate under the same locking rules or equivalent checks. If one path skips that rule, testing only the complete endpoint is insufficient.

Expiration in the model is evaluated at the conditional authority-acceptance time after acquiring the lock. It does not claim the transaction must commit before `expires_at`. If a product requires validity at commit time, a different mechanism and corresponding tests are needed. In particular, do not read a timestamp too early and reuse it after a long lock wait; some databases fix time functions to transaction start, so choose a time source with the right semantics.

When two transactions contend for the same grant, one wins and commits. The other transaction must see the authority is no longer eligible or hit a conflict handled without mutation. If the winning transaction rolls back completely, a later attempt may be accepted depending on policy. The invariant to preserve is no two **commits** using the same authority, not that whichever request arrived slightly earlier is guaranteed to win.

A database transaction does not automatically span mail providers, external session stores, or separate credential services. In such architectures, durable operations, recovery mechanisms, and duplicate-handling consumers are required; do not treat a local transaction as an exactly-once guarantee across all systems.

## 9. Illustrative Java harness for sequential and concurrent checks

The Java code below uses Java 17 APIs to express the oracle. `Port` is an adapter supplied by the integration test suite; the snippet is not wired to or verifying a concrete recovery system. Credential aliases are mapped to fixture secrets by the adapter to avoid placing secrets in example code.

```java
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

final class RecoveryReplayChecks {
    record Fixture(String accountRef, String grant) {}
    record Reply(String operationRef) {}
    record Snapshot(long credentialVersion, long committedRecoveries,
                    String currentCredentialAlias, String grantState) {}

    interface Port {
        Fixture freshFixture() throws Exception;
        Reply redeem(Fixture fixture, String credentialAlias) throws Exception;
        void awaitSettled(List<Reply> replies) throws Exception;
        Snapshot snapshot(Fixture fixture) throws Exception;
    }

    static void sequentialReplay(Port port) throws Exception {
        Fixture fixture = port.freshFixture();
        Snapshot before = port.snapshot(fixture);

        Reply first = port.redeem(fixture, "candidate-A");
        port.awaitSettled(List.of(first));
        Snapshot afterFirst = port.snapshot(fixture);
        require(afterFirst.credentialVersion() == before.credentialVersion() + 1,
                "Baseline did not commit exactly one credential update");
        require(afterFirst.committedRecoveries() == before.committedRecoveries() + 1,
                "Baseline recovery operation missing or duplicated");
        require("candidate-A".equals(afterFirst.currentCredentialAlias()),
                "Baseline credential differs");
        require("USED".equals(afterFirst.grantState()), "Grant not consumed");

        Reply samePayload = port.redeem(fixture, "candidate-A");
        Reply changedPayload = port.redeem(fixture, "candidate-B");
        port.awaitSettled(List.of(samePayload, changedPayload));
        Snapshot afterReplay = port.snapshot(fixture);
        require(afterFirst.equals(afterReplay), "Replay changed protected state");
    }

    static void concurrentReplay(Port port) throws Exception {
        Fixture fixture = port.freshFixture();
        Snapshot before = port.snapshot(fixture);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch release = new CountDownLatch(1);

        try {
            Future<Reply> first = pool.submit(() -> {
                ready.countDown();
                require(release.await(5, TimeUnit.SECONDS), "Barrier timeout");
                return port.redeem(fixture, "candidate-A");
            });
            Future<Reply> second = pool.submit(() -> {
                ready.countDown();
                require(release.await(5, TimeUnit.SECONDS), "Barrier timeout");
                return port.redeem(fixture, "candidate-B");
            });
            require(ready.await(5, TimeUnit.SECONDS), "Workers not ready");
            release.countDown();
            List<Reply> replies = List.of(
                    first.get(10, TimeUnit.SECONDS),
                    second.get(10, TimeUnit.SECONDS));
            port.awaitSettled(replies);

            Snapshot after = port.snapshot(fixture);
            require(after.credentialVersion() == before.credentialVersion() + 1,
                    "Expected one credential update");
            require(after.committedRecoveries() == before.committedRecoveries() + 1,
                    "Expected one committed recovery");
            require("USED".equals(after.grantState()), "Grant not consumed");
            require(List.of("candidate-A", "candidate-B")
                    .contains(after.currentCredentialAlias()),
                    "Unexpected final credential");
        } finally {
            release.countDown();
            pool.shutdownNow();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Test workers did not stop");
            }
        }
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

The adapter contract allows `redeem` to return a `Reply` for both accepted and rejected outcomes; transport errors throw exceptions rather than automatically counting as blocked replays. `awaitSettled` has a finite timeout, knows which responses created no operation, and returns only once created operations have terminal states. It must not merely wait for the HTTP response or sleep a fixed duration and guess work is finished.

`snapshot` must read committed state from an authoritative source for the exact fixture and grant. Determining the credential alias relies on a test verifier or controlled check rather than comparing salted password hashes byte-by-byte, and avoids storing raw passwords in observation tables.

The two methods illustrate a password-reset contract that completes directly and does not support idempotency receipts. They do not yet check new grant counts, MFA, passkeys, cookies, queue consumers, or multi-instance networking. Add corresponding oracles for each asset type. A single passing harness run also does not prove every transaction interleaving is safe; test evidence must be paired with atomic update mechanisms and checks on the real deployment path.

## 10. Legitimate retries and idempotency after response loss

Consider when the server committed but the response dropped before reaching the client. If the client resends an identical operation, two contracts are common:

| Contract | Resend behavior | State requirement |
|---|---|---|
| Single-use redeem without retry receipt | Returns rejection or instructions to check status | No second mutation |
| Idempotent operation | Returns the same result reference within allowed scope | No new operation or authority created |

Do not mark FAIL simply for receiving two success responses when the second contract is properly implemented. Verify that the operation ID matches and the mutation count did not increase.

An idempotency key must be bound to a tight enough context: tenant, authorized principal, purpose, grant or flow, and a fingerprint of the business content. A client-sent key is not proof of identity. Never let an arbitrary caller retrieve another user's result or secrets merely by knowing the key.

Additional matrix for endpoints supporting idempotency:

| Retry | Illustrative expectation |
|---|---|
| Same key, same grant, and same payload after commit | Same operation or receipt, no extra mutation |
| Same key, changed target credential | Report conflict per contract, do not change credential |
| Same key, changed tenant or principal | Do not reuse authority or leak receipt across scopes |
| New key, spent grant | Grant remains blocked; changing key does not restore authority |
| Missing key, spent grant | No new authority arises |
| Receipt cache expired | Grant remains spent, operation does not re-execute |
| Same key sent concurrently before commit | One operation decides durably; the other waits or receives in-progress status |

The fingerprint must cover business-impacting fields after canonicalization per contract. When content involves secrets, do not store raw-password request bodies as an idempotency cache; choose a safe binding such as a key-managed HMAC with an appropriate retention window. Returning a receipt must also not accidentally mint a fresh full session on each retry.

To test response loss, inject a fault after commit and before returning the response in the test environment. Then resend with the same key, while also testing a new key and altered payload. If the fault actually triggers before commit, that tests rollback and does not cover the committed-but-unknown-to-client scenario.

## 11. Expiration, re-issuance, and invalidating old evidence

### Testing time boundaries

Suppose the contract allows consumption when `authorizationTime < expiresAt`. Using a test clock, create independent fixtures for each case:

| Consumption time | Expectation under illustrative contract |
|---|---|
| One supported precision unit before expiration | Acceptable if all other conditions hold |
| Equal to exact expiration timestamp | Rejected |
| After expiration | Rejected |
| Request arrived early but waited on lock past expiration | Rejected if consumption is the decision point |
| Already consumed and committed, retried before token expires | No new execution authority |
| Already consumed, receipt cache cleared, then replayed | No new execution authority |

Do not reuse the same grant for both before-expiration and at-expiration tests and conclude the at-expiration branch works: the grant was already consumed earlier, so rejection might only reflect single-use. Also avoid using client-side time as an oracle for the server clock.

Prefer a controllable clock or time adapter in integration tests. When running across multiple services, record the time source and storage precision. Sleeping a specific number of milliseconds on the client makes tests flaky, especially when requests wait in queues or on transaction locks.

### Resend has no single universal policy

One system may specify that issuing a new token immediately invalidates the old token; another allows multiple requests to coexist until one recovery succeeds. Testing must record which policy applies.

If only the latest generation is valid, create `T1`, issue `T2`, then try `T1` before and after using `T2`. If multiple tokens may coexist, verify which tokens remain valid and which state terminates all pending authorities per contract. Do not treat issuing two independent tokens as replaying the same token.

In this lesson's epoch model, a completed recovery makes grants issued in earlier epochs no longer acceptable. Tests should hold back an unused token from the same epoch, complete recovery using another token, and then try the held-back token. This catches verification paths that check only signatures or TTL while ignoring current account state.

Similarly, canceling a flow, revoking a recovery session, changing security factors, or handling suspected compromise may invalidate older authority. Include each event in expectations only when the product's policy specifies its effect. Changing a recovery address must not implicitly transfer old tokens to the new address or principal.

## 12. Replay across multiple instances and after restarts

An in-memory `Set` or map may block replay within a single process, yet fails to preserve decisions across processes or restarts. Deployment tests must exercise the real serving path rather than unit-testing a single object.

| Situation | How to set up in test environment | Evidence to gather |
|---|---|---|
| A succeeds, B receives replay | Controlled routing to two instances | One grant consumed, one mutation cluster-wide |
| Two instances contend simultaneously | Two connections to A and B, coordinated wait point | No two operations commit |
| Restart after success | Restart test instance, reuse old token | Durable state still blocks old authority |
| Cache evicted or cache TTL expires | Evict test cache specifically | Cache miss is never interpreted as unused token |
| Lagging read replica | Simulate lag, keep real update decision path | Final decision never relies solely on stale ACTIVE read |
| Data store role failover | Run isolated failover scenario if supported | Confirmed consumption does not revive outside durability guarantees |
| Recovery JWT still has valid signature | Replay after grant or flow ended | Signature and `exp` do not replace single-use state checks |

If JWTs are used as recovery grants, tests must identify the store tracking consumption or its equivalent mechanism. A `jti` claim is merely an identifier if the verifier never uses it to check and update state. A nonce sent in a request likewise is not automatically single-use unless the server binds and consumes it properly.

When a storage model can lose a consumption decision already reported as successful to the client during a failover, evaluate the system's consistency and durability guarantees. You cannot patch that gap purely by retrying in a controller. Tests must record topology, read sources, and pre-failure operation outcomes so readers understand the evidence's limits.

Do not set a criterion that changing IP, user-agent, or clearing cookies must always be rejected: some recovery links are designed to open in another browser. Binding scope must follow the contract. Even if the client changes those attributes, **already consumed** evidence must never become new authority.

## 13. Fault injection and duplicate events

Fault testing must place faults at explicitly named points; a generic client timeout does not tell you whether the database committed.

| Fault point | What to verify |
|---|---|
| After validation, before acquiring consume lock | No silent credential mutation |
| After consume inside transaction, before credential update | Full transaction rollback leaves no half-applied state |
| After credential update, before commit | Uncommitted changes are never treated as final success |
| After commit, before response | Retry does not cause a second mutation |
| After commit, before outbox publish | Operation completed; outbox can replay via recovery mechanism |
| After consumer processes, before ack | Redelivered event creates no extra credential or grant |
| After calling mail provider, before recording send result | Distinguish duplicate notification risk from repeated recovery authority |

In a shared-database design, rolling back both consumption and mutation keeps state consistent. Another design may deliberately consume authority first and require restarting on error to fail closed. That may be an availability issue if there is no recovery path; do not automatically label it privilege escalation. Compare against the contract instead of forcing all architectures to share the same retry behavior.

For queues, redeliver the exact event ID or operation ID of the fixture. Observe that the consumer does not re-apply the password change, does not increment the epoch again for the same operation, and does not grant additional login access. A deduplication table separate from the mutation can also suffer races or crashes between the two steps; test how they are coordinated.

A recovery-completed event often triggers notifications and session invalidation. At-least-once event delivery does not guarantee only one request to the email provider. If an external provider lacks an appropriate idempotency protocol, a notification might be sent twice after a lost response. Report that separately; do not use email count as the counter of committed password resets.

Never reset a spent token back to `ACTIVE` merely because notification delivery failed. The notification task may retry based on the committed operation, while recovery authority remains terminated.

## 14. Sessions and authority after recovery

A token may be blocked at the password reset endpoint while the recovery session it spawned still holds special privileges. Monitor both.

After completion, retry operations permitted by the recovery session: completing the flow, changing credentials again, opening another recovery session, and calling factor-management endpoints. Evaluate each operation against its published scope and lifecycle. If the session is only allowed to view the final confirmation page, its mere existence as a cookie is not automatically a bug; retaining account-modification rights is what needs to be proven.

For suspected-compromise recovery, policy may require revoking old sessions, refresh tokens, and pending recovery evidence. Test using a pre-existing fixture session after completion. If revocation occurs asynchronously, measure the actual delay and compare it against the design's acceptable window; do not mark PASS simply because it eventually expires via normal TTL.

A rejected replay attempt may be audited or increment anti-abuse counters per policy. However, verify it has no unintended side effects such as invalidating the owner's new credential, adding a device, or elevating the recovery session's privileges. Assertions should include those effects whenever the endpoint is capable of causing them.

Specifically, password-reset tests do not prove MFA-reset safety. A recovery grant for MFA can alter different security factors than a password grant; dedicated fixtures and oracles counting removed or added authenticators are needed. For passkeys, verify registered credential counts and ownership after each replay attempt.

## 15. Reproducible result reporting

A useful replay report states initial conditions, evidence units, request ordering, committed state, and observation limits. Do not merely write "reused token failed."

The template below is **hypothetical data illustrating how to report**, not an actual run on a system:

```yaml
exampleOnly: true
caseId: R03
contract: PASSWORD_RESET_SINGLE_USE_NO_RECEIPT
fixtureRef: fixture-account-A
grantRef: fixture-grant-42
topology: two-instances-shared-authoritative-store
requests:
  - label: request-A
    target: instance-A
    credentialAlias: candidate-A
    outcome: committed
    operationRef: fixture-operation-42
  - label: request-B
    target: instance-B
    credentialAlias: candidate-B
    outcome: rejected-without-mutation
before:
  credentialVersion: 17
  committedRecoveries: 0
after:
  credentialVersion: 18
  committedRecoveries: 1
  grantState: USED
  currentCredentialAlias: candidate-A
evidence:
  - sanitized-response-pair
  - authoritative-state-snapshot
  - committed-operation-record
result: PASS_FOR_THIS_SCENARIO
```

Besides application and database versions, reports should document how routing was forced, how requests were synchronized, and how async work was awaited. If the test failed to achieve overlap, lacked access to authoritative state, or hit rate limits before the consume point, the proper result is `INCONCLUSIVE` with the reason.

When a future or request times out, stopping the test thread does not guarantee the server stopped working. Before resetting the fixture, determine whether the operation is still running or finished; preserve necessary evidence if uncertain. Never reuse an account with an indeterminate operation for subsequent tests.

When a bug is found, describe the concrete impact: an old grant changed the password a second time, one OTP created two grants, or a duplicate event enrolled an extra authenticator. Prove it using state snapshots or secret-redacted logs. Severity depends on the scope of duplicated authority and conditions to obtain evidence, not solely on HTTP status names.

## 16. Common false conclusions

| Misleading conclusion | Why evidence is insufficient | Proper way to verify |
|---|---|---|
| Token has a TTL so it blocks replay | Can be reused multiple times within TTL | Redeem successfully then reuse immediately |
| HTTPS already prevents replay | Application can still accept repeated endpoint requests | Test authority lifecycle on the server |
| JWT is signed so it is single-use | Signatures do not store spent state | Verify consumption state or equivalent mechanism |
| Subsequent request returned an error so it is safe | Mutation may have occurred before the error | Read committed state and operations |
| Two 200 responses mean a guaranteed bug | Could be the same idempotent receipt | Count mutations, match operations, check receipt scope |
| Redis or database is used so no races exist | Coordination of consume and mutation can still fail | Create interleaving schedules and boundary faults |
| One process passed so the cluster is safe | State may live only in memory or read stale replicas | Test across multiple instances, restarts, and real storage |
| Multiple audit events prove multiple resets | Audit logs may record every blocked attempt | Distinguish attempts from committed operations |
| Browser disabled the button so replay is impossible | Another client can send independent requests | Call the endpoint using a controlled test adapter |

## 17. Self-check questions

**Scenario 1:** Two concurrent requests both receive 200, share the same operation ID, credential version increments by only one, and their payloads match. Can you conclude a replay bug?

Not enough evidence. If the contract supports idempotency and receipt-retrieval authorization is properly checked, that may be valid behavior. Test a different payload, a new key with the spent grant, and verify no new session or authority was granted.

**Scenario 2:** A replay request returns 409, yet credential version increments again and the target credential changes. What is the verdict?

That is a failure of the anti-replay property for the measured operation. A public error code does not erase a committed mutation. The report must pinpoint the credential change and the operation that caused it.

**Scenario 3:** An old token is blocked after use, yet works again after restarting an instance. What should you investigate?

Check whether consumption state lives only in memory or a volatile cache, whether the verifier actually checks durable storage, and whether a cache miss falls back to treating the token as valid. Once identified, reproduce across another instance to clarify scope.

**Scenario 4:** After using an OTP to create a grant, that OTP creates another grant; each individual grant can still only be completed once. Does this satisfy the single-use goal?

It fails the contract where one OTP can exchange for only one grant. Checks must be placed at both the evidence-exchange step and the final authority-usage step. Blocking repetition at the final step does not compensate for authority already duplicated at the prior step.

A reliable replay test suite connects three layers of evidence: the retransmitted message, the server's authority-acceptance decision, and the committed effect on the account. Only when all three layers are observed against the exact contract can results distinguish valid retries from spent evidence continuing to grant credential-changing authority.
