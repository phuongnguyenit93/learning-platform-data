# Token Replay Test

## 1. Testing Objective

A token replay test checks what happens when a previously used credential is resubmitted: whether the system continues allowing it, rejects it, or detects and handles a security incident. In IAM, the answer depends on the token type and its usage contract.

An access token may be designed to call APIs multiple times. Conversely, an authorization code or single-action confirmation token may be strictly single-use. Therefore, a blanket rule that "the second request must fail" cannot apply to every token type.

After this lesson, learners can:

- Identify which tokens are permitted to be reused and which proofs require freshness.
- Design sequential, concurrent, and multi-node replay test cases.
- Distinguish anti-replay bugs from authentication, authorization, and duplicate business operation bugs.
- Collect evidence without exposing tokens or secret keys.

Running example: an enterprise administration application where users log in through an identity provider, call an account listing API, refresh access tokens, and confirm granting a special privilege. Each flow has distinct anti-replay requirements.

## 2. Legitimate Reuse vs. Unauthorized Replay

### 2.1. Bearer Tokens Are Not Inherently Single-Use

A bearer token allows whoever holds the token to exercise its associated rights without proving possession of a separate cryptographic key. Thus, a valid bearer access token can normally serve multiple requests. Copying the token to another process can still succeed unless additional bindings exist. This is a risk to evaluate, not automatic proof that the token verifier violates its contract. [RFC 6750, Section 1.2](https://www.rfc-editor.org/rfc/rfc6750.html#section-1.2).

For example, an application uses the same access token to call `GET /accounts` and then `GET /profile`. You should not make every access token single-use just to turn a replay test "green."

### 2.2. Replay Controls May Target a Proof or a Token Exchange

A design can bind an access token to a client key. With DPoP, requests carry a signed proof; with mTLS certificate-bound access tokens, the caller must prove possession of the matching certificate key. The access token can still serve multiple requests from the legitimate subject. [RFC 9449, Section 3](https://www.rfc-editor.org/rfc/rfc9449.html#section-3), [RFC 8705, Section 3](https://www.rfc-editor.org/rfc/rfc8705.html#section-3).

In a DPoP deployment enforcing single-use proofs, what must be rejected on repeat is the old proof within the same acceptance context. A fresh, valid proof signed with the right key for the current access token should still be accepted. Confirm deployment policy before writing assertions about single-use proofs.

### 2.3. Properties That Must Not Be Conflated

| Property | Question It Answers | What It Does Not Guarantee Alone |
|---|---|---|
| Valid signature | Was the token signed by a trusted key? | That the token has never been used |
| Valid lifetime | Is the token within its acceptance window? | That the token was used only once in that window |
| Right audience | Is the token intended for this service? | That the sender is the original subject |
| Right scope/permission | Is the subject permitted to perform the action? | That the request has not been sent before |
| Sender constraint | Can the sender prove possession of the matching key/cert? | That a business action is not executed twice |
| Single-use control | Has this proof or token already been consumed? | That the overall business transaction completed exactly once |

A `jti` claim is merely an identifier unless logic exists to check usage history properly. Likewise, short lifetimes limit the exposure window but do not replace replay controls within that window.

## 3. Writing the Contract Before Writing Tests

For each flow, specify:

1. **Target object:** access token, refresh token, authorization code, DPoP proof, or operation confirmation token.
2. **Permitted reuse unit:** entire token, a proof, a session, or a transaction.
3. **Bindings:** issuer, audience, client, key, resource, tenant, timing, and session state if any.
4. **Control scope:** single node, cluster, multi-region, or system-wide.
5. **Consequence on violation:** reject request, invalidate related tokens, revoke grant, or emit alert event.

Hypothetical contract example for the lab:

```yaml
testProfile:
  resource: account-admin-api
  accessToken:
    mode: DPoP
    reusableWithFreshProof: true
  proof:
    duplicatePolicy: reject
    duplicateScope: all-nodes-serving-the-same-resource
    maximumAgeSeconds: 60
    allowedFutureSkewSeconds: 5
  refreshToken:
    mode: strict-rotation
    reuseAction: revoke-active-refresh-token-in-grant
  confirmationToken:
    operation: grant-privileged-role
    successfulConsumptionLimit: 1
```

The 60-second and 5-second numbers are illustrative lab settings, not default DPoP lifetimes. Real contracts must come from the configuration and requirements of the system under test.

If a product only supports bearer tokens, mark DPoP cases not applicable. Never report PASS for an unimplemented mechanism.

## 4. Foundational Test Matrix

| ID | Conditions and Action | Expectation per Corresponding Contract |
|---|---|---|
| B01 | Call read API twice with valid bearer access token and sufficient rights | Both may succeed; valid reuse control |
| B02 | Move bearer token to second test client | Record bearer possession risk; require rejection only if binding is published |
| D01 | Send valid DPoP request, then resend exact same proof | Under single-use proof profile: only first succeeds |
| D02 | Keep access token, generate fresh proof with right key | Accepted if token and permissions remain valid |
| D03 | Use token with proof signed by unbound key | Rejected before accessing resource |
| D04 | Send fresh proof with wrong method, URI, or access-token hash | Rejected due to corresponding binding mismatch |
| D05 | Send same proof concurrently to multiple nodes | Total accepted count does not exceed profile limit |
| R01 | Exchange refresh token R0 for R1, then resend R0 | Under strict rotation: reject R0 and apply reuse detection policy |
| C01 | Exchange same authorization code twice with valid client data | Second exchange is rejected |
| O01 | Submit privilege-grant confirmation token twice | Does not grant privilege or cause side effects a second time |

Authorization codes are required not to be used more than once; when a used code is resubmitted, the authorization server must reject it. [RFC 6749, Section 4.1.2](https://www.rfc-editor.org/rfc/rfc6749.html#section-4.1.2).

Do not force every row to expect the same HTTP status. Resource servers, token endpoints, and the TLS layer report errors differently. Assertions must match the specific protocol and endpoint contract.

## 5. Preparing Environment and Baseline Controls

### 5.1. Test Data

Use an authorized test environment, dedicated accounts, and recoverable resources. For the account admin example, prepare:

- Two test accounts in separate tenants to check tenant boundaries.
- Two clients or two test keypairs, named K1 and K2.
- Access tokens with the right audience and scope for target APIs.
- A dedicated grant per refresh-token reuse case, since this case may invalidate remaining tokens.
- At least two service nodes if the contract mandates cluster-wide anti-replay.
- Ways to observe side effects: privilege write counts, outbox events, or operation confirmation records.

Never use real user tokens and never include tokens, refresh tokens, or private keys in CI reports. Cases only need protected correlation identifiers and test outcomes.

### 5.2. Proving the Initial Request Is Valid

Before a replay case, send a control request and verify it succeeds due to valid token, permissions, and resource. If the first attempt failed due to missing scope or wrong endpoint, the second attempt also failing provides no anti-replay evidence.

For exact replay cases, store the exact token and proof bytes in the test runner's memory. Never invoke the proof-generation function again for the second send. Disable automatic token refresh or automatic client retries in these cases so you know exactly what each request contained.

### 5.3. Avoid Changing Multiple Variables at Once

When testing proof reuse, keep method, URI, access token, body, and permission context identical. Changing both the endpoint and replaying the proof could yield a rejection simply from the wrong URI.

For binding-mismatch cases, use a fresh, unconsumed proof with a valid signature but the wrong target claim. Directly editing the payload of a signed JWT only tests a broken signature; it does not prove `htm` or `ath` validation works.

## 6. Sequential DPoP Testing

### 6.1. Main Test Flow

```text
1. Obtain access token AT bound to key K1.
2. Create proof P1 with K1 for GET /accounts.
3. Send request with AT and P1 to node A: expect accepted.
4. Resend exact request with same AT and P1: expect rejected
   if profile enforces single-use proofs.
5. Create fresh proof P2 with K1 for the same request.
6. Send request with same AT and P2: expect accepted.
```

Step 6 is crucial because it proves the system blocks stale proofs while letting legitimate clients continue operating. If both steps 4 and 6 fail, check whether the test accidentally expired the token, revoked the session, or triggered rate limiting.

The illustrative request below shows structure only; placeholders are not usable tokens:

```http
GET /accounts HTTP/1.1
Host: iam-test.example
Authorization: DPoP <access-token-test>
DPoP: <signed-proof-P1>
```

In DPoP, `htm` binds the HTTP method; `htu` binds the URI without query and fragment; `ath` binds the access token when accessing a protected resource. The proof must also match the key and accepted time window. [RFC 9449, Sections 4.2–4.3](https://www.rfc-editor.org/rfc/rfc9449.html#section-4.2).

Accordingly, separate wrong-method, wrong-path, and wrong-token cases. Changing query parameters or body does not inherently invalidate a DPoP proof: DPoP is not a full HTTP message signature. If business logic requires binding transaction payloads, test the additional mechanism designed for that purpose.

### 6.2. Nonce, Freshness, and Retries

If the server requires a nonce, first complete the nonce-acquisition flow and build a valid proof. Then test missing nonce, mismatched nonce, and duplicate proof per policy. Do not infer "single-use nonce" solely from the word nonce: DPoP allows reusing the same server nonce across distinct proofs; replay protection must examine proof identifiers and corresponding acceptance windows. [RFC 9449, Section 11.1](https://www.rfc-editor.org/rfc/rfc9449.html#section-11.1).

Separate two cases:

- **Intentional replay:** resend the exact old proof to measure detection capability.
- **Legitimate client retry:** generate a fresh proof per protocol and apply business idempotency controls if the operation has side effects.

The first request might have succeeded while its response was lost. An old proof being rejected does not tell the client with certainty that the first transaction did not run. That is why business state must also be checked.

## 7. Testing Refresh-Token Rotation

With refresh-token rotation, each refresh mints a new refresh token and invalidates the prior one. Lineage metadata helps detect reuse of an old token. RFC 9700 requires public clients to be protected by sender-constrained refresh tokens or rotation; not every system implements identical rotation styles. [RFC 9700, Sections 2.2.2 and 4.14](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14).

Under the strict rotation profile above, the test sequence is:

1. Create a new grant and receive R0.
2. Send a valid refresh request with R0, receiving R1 and a new access token.
3. Resend R0 with still-valid client data; verify error from token endpoint.
4. Confirm reuse event is recorded.
5. Attempt to use R1 to verify the policy of revoking active refresh tokens in the grant.
6. Verify grants for other accounts still work to detect overly broad revocation.

In RFC 9700's rotation model, the server cannot tell whether the sender of an old token is the legitimate client or an attacker, so detecting reuse revokes the active refresh token. [RFC 9700, Section 4.14.2](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14.2).

Do not assume all previously issued access tokens are also immediately canceled. That depends on the system's revocation mechanism and policy. If a maximum revocation lag is required, measure against that lag.

If a product implements retry handling or a grace window, document allowed behavior inside and outside the window. Prove it cannot branch into multiple active refresh-token chains outside the contract. Never quietly loosen strict-rotation assertions just to make tests pass.

## 8. Concurrent and Multi-Node Testing

### 8.1. Check-Then-Mark Race Conditions

A common bug arises when checking "already used?" and "mark as used" are two separate operations:

```text
Node A: does not see proof P1 in replay store.
Node B: does not see proof P1 in replay store.
Node A: allows request and writes P1.
Node B: also allows request and writes P1.
```

Sequential tests can PASS while concurrent tests FAIL. Verify that consumption is atomic within the deployment scope.

Under a "valid proof used once" contract, dispatch N requests containing the same fresh proof behind a synchronized start barrier. Under normal component conditions, expect exactly one acceptance; in fault-injection safety checks, the minimum invariant is at most one acceptance. Cases where zero requests succeed still warrant separate investigation.

### 8.2. Java Coordination Pattern

The Java snippet below illustrates launching eight concurrent calls. `sendSameProof` is provided by the integration suite: each invocation must send the exact same token and proof, returning `true` only when receiving a contract-defined success response. It must not regenerate proofs or auto-retry.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class ReplayRaceProbe {
    public static int countAccepted(Callable<Boolean> sendSameProof)
            throws Exception {
        int workers = 8;
        ExecutorService pool = Executors.newFixedThreadPool(workers);
        CountDownLatch ready = new CountDownLatch(workers);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<Boolean>> results = new ArrayList<>();

        try {
            for (int i = 0; i < workers; i++) {
                results.add(pool.submit(() -> {
                    ready.countDown();
                    if (!start.await(5, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("Start barrier timeout");
                    }
                    return sendSameProof.call();
                }));
            }

            if (!ready.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Workers not ready");
            }
            start.countDown();

            int accepted = 0;
            for (Future<Boolean> result : results) {
                if (result.get(10, TimeUnit.SECONDS)) {
                    accepted++;
                }
            }
            return accepted;
        } finally {
            start.countDown();
            pool.shutdownNow();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

HTTP clients must be thread-safe, enforce per-request timeouts, and record each outcome. Network exceptions must be reported as infrastructure errors or inconclusive outcomes; never turn an exception into `false` and count it as a successful replay block.

This is illustrative test-design code, not execution output against a specific IAM system. A start barrier induces contention without guaranteeing every request hits the server at the exact same instant; multiple rounds with fresh proofs per round may be needed.

### 8.3. Cluster-Wide Scope

Run the same test across routing patterns:

- First call to node A, replay to node B.
- Concurrent requests distributed across A and B.
- Replay after node A restarts while the proof remains within its valid time window.
- Replay after replay-store failover in supported infrastructure scenarios.

If nodes keep state only in local memory, cross-node cases will catch "single-use per node" failing a "single-use service-wide" contract. Sticky sessions can mask this bug and must not be accepted as proof of cluster-wide safety.

For mTLS, test certificate-bound tokens using a client lacking the matching key or using another certificate. Then test with the right certificate as a control. TLS may reject before an HTTP response exists, so the test runner must distinguish expected TLS handshake failures from unrelated connection errors.

## 9. Time Windows, Replay Store, and Revocation

### 9.1. Boundary Testing

For proof profiles with age limits, test timestamps right before, at, and right after boundaries. Document allowed clock skew and timestamp rounding rules. When possible, use controllable clocks in component tests to avoid sleeping.

Replay a consumed proof across the entire duration the verifier might still accept that proof. The replay store must not evict records too early, allowing an old proof to be reused before the acceptance window closes.

Repeat with nodes having clock skew within operational limits to catch TTL vs. verifier mismatches on expiration times. These cases test configuration consistency, not just claim presence.

### 9.2. Replay Store Loss

If the contract mandates rejection when proof usage cannot be determined, fail the replay store in the test environment and confirm requests cannot proceed. It need not masquerade as an invalid token: dependency failures may return service temporarily unavailable per design.

Verify store recovery does not wipe still-needed state. If the system publishes a different degraded mode, measure that exact behavior and document anti-replay guarantee limits during degradation.

### 9.3. Logout and Revocation Are Separate Contracts

A "logout then reuse token" case tests post-logout validity, not automatically single-use proofs. For JWTs verified purely locally, closing a session at the token issuer does not automatically propagate updated state to every API.

If requirements dictate tokens must lose validity within a maximum timeframe after revocation, resend the token across nodes during that window and measure when rejection occurs. Check caches, revocation events, and real token paths instead of assuming every request fails instantaneously.

## 10. Business Side Effects and System Observability

### 10.1. Blocking Replay Does Not Automatically Mean Single Execution

In privileged-grant operations, inspect both responses and data:

- Count of new privilege-grant records matches contract.
- Emitted events or scheduled tasks are not duplicated.
- Consumed confirmation token state ties cleanly to the transaction.
- Other valid requests are not wrongly blocked.

If a request passes proof consumption yet fails before business completion, the client may need to submit a fresh request. Idempotency keys, operation states, or database transactions answer "did business logic run?"; the replay store answers "was this evidence already used?" Both mechanisms need separate and combined tests.

### 10.2. Evidence to Retain

Test results should capture config version, timestamp, case ID, target node, request correlation ID, validation decision, and business side effects. Use masked proof IDs or protected fingerprints for correlation when needed; never assume any simple hash is safe for every token type.

Example record designed for a test environment:

```json
{
  "testCase": "D05",
  "runId": "replay-run-42",
  "node": "resource-node-b",
  "proofReference": "protected-reference-7",
  "decision": "DENY",
  "internalReason": "PROOF_ALREADY_USED",
  "businessEffectCount": 0
}
```

`PROOF_ALREADY_USED` is an illustrative internal observability code, not a mandatory OAuth error code and need not be exposed to clients. When analyzing, correlate events with the exact request to avoid mistaking an alert from an earlier test run.

## 11. Misleading Conclusions to Avoid

| Claim | Why It Is Insufficient or Incorrect |
| --- | --- |
| "JWTs are signed so they cannot be replayed" | Unmodified tokens can still be resent; signatures do not record consumption history |
| "HTTPS prevents copied tokens from working" | Transport protection does not bind a token to the private-key holder |
| "Two calls with the same access token succeeding is a bug" | Access tokens may be designed for reuse |
| "Changing the body invalidates a DPoP proof" | Check what data scope the proof actually protects |
| "Every second request failed so it PASSED" | First call may have lacked scope, token expired, or rate limit blocked it |
| "One node PASS means the whole cluster PASSES" | State may not be shared or atomically consumed cluster-wide |
| "HTTP error means no side effects occurred" | Business logic may have committed before the error response |
| "Refresh token reuse must revoke all user sessions" | Revocation scope must follow grant and policy to avoid excessive blast radius |

## 12. Practice Lab and Completion Criteria

For the hypothetical enterprise admin app, execute in sequence:

1. Write contracts for access tokens, proofs, refresh tokens, and privilege-grant confirmation tokens.
2. Build positive controls for each flow and prove valid requests succeed.
3. Test sequential replay using the exact consumed bytes.
4. Test fresh proofs with the existing access token to detect false-positive blocks.
5. Run concurrent and two-node cases with fresh data per round.
6. Test timing boundaries, revocation, and replay-store failures per contract.
7. Reconcile acceptance counts, business side effects, and observability evidence.

A case is marked PASS when it meets expectations for its token type, has a valid positive control, and provides evidence for the claimed scope. Results run on a single node must be labeled single-node verified; cases unable to route across nodes must be labeled cluster scope unverified.

When a bug is found, report the replayed object, reproduction conditions, acceptance count, blast radius, and secret-redacted observations. This lets the IAM team pinpoint whether the flaw sits in token binding, replay storage, rotation, or business transactions.
