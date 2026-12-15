# Token guessing security test

## 1. What does this test need to prove?

During account recovery, the caller may be unauthenticated and have lost their password, MFA, passkey, or authenticator device. The recovery token becomes part of the evidence the system uses to decide whether to permit the next step. If a token can be guessed or attempt limits bypassed, someone else can gain the ability to register a new authentication factor.

A **token guessing security test** verifies resistance to token guessing at the actual verification surface. The test targets include token generation, the set of acceptable values, the attempt budget, responses that could assist guessing, and post-verification impact.

A result must be stated specifically, for example: "Three wrong but well-formed tokens were all rejected; no recovery grant or credential change occurred; the valid token still worked within the fixture's budget." Saying "sent many requests and saw no success" is insufficient to prove a secure design.

OWASP recommends that reset tokens be generated using a cryptographic random algorithm, have appropriate length, expire, and be single-use. This serves as the basis for formulating test questions; the thresholds and fixtures below are design examples for this lesson. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

In MFA or passkey recovery, verifying a token does not automatically grant permission to bypass all remaining protections. The system may issue only a limited capability for the next verification step. When a passkey is lost, the flow typically allows registering a new credential per policy; it does not recover the lost private key from an OTP code.

## 2. Define the threat model before choosing tests

You must describe what information the tester possesses and which boundary is being attacked. A secret may be strong under one model yet weak under another.

| Component | Questions to answer |
|---|---|
| Initial knowledge | Does the caller know the email, recovery ID, tenant, or only the endpoint? |
| Secret to guess | Long random token, short OTP, or the authentication tag of a signed token? |
| Acceptance scope | Is the token valid only for one profile, or looked up across the entire store? |
| Number of active secrets | One token, multiple tokens due to resends, or multiple backup codes? |
| Attempt window | How long is the token valid and when is the budget replenished? |
| Access surface | Do web, mobile, legacy APIs, and all nodes enforce the same rules? |
| Actual success | What capability is granted, for which account, and for what action? |

This lesson focuses on online guessing against the system-provided verifier. Offline attacks following a database leak are a different model: HTTP counters cannot limit the number of computations performed by someone holding that data.

Tests use synthetic accounts, simulated notification channels, and endpoints of the assigned environment. Fixtures must cap the number of requests, have a bounded runtime, and be cleaned up after testing. It is unnecessary to exhaust the entire token space to detect counter flaws or authorization bugs.

## 3. Quantifying guessing probability

### 3.1. Secret space and number of attempts

Suppose there is exactly one valid token, chosen uniformly from a space of `N` values. With `q` distinct guesses, the probability of hitting it is:

```text
P = min(q / N, 1)
```

If each choice is independent and previously tried values may repeat:

```text
P = 1 - (1 - 1/N)^q
```

When `q` is much smaller than `N`, the latter expression approximates `q/N`. Both formulas rely on specific assumptions; do not apply them to tokens with skewed distributions or partially exposed values.

If the verifier accepts up to `m` active tokens within the same lookup scope, a simple upper bound is:

```text
P <= min(q * m / N, 1)
```

Lookup scope matters greatly. If the token is checked within a specific profile, `m` is the number of accepted tokens for that profile. If the endpoint accepts a token alone and searches across the entire store, you must consider the full set of tokens a single guess could match.

### 3.2. Representation length does not equal entropy

| Example assuming uniform distribution | Number of values | Notes |
|---|---:|---|
| Six-digit OTP, leading zeros allowed | `10^6` | About 19.93 bits; requires strict online attempt controls |
| Eight-digit OTP, leading zeros allowed | `10^8` | About 26.58 bits; attempt budget still must be evaluated |
| 16 random bytes | `2^128` | A 32-character hex string does not increase bit count |
| 32 random bytes | `2^256` | Unpadded Base64url is 43 characters long |
| Encoded timestamp, counter, or email | Depends on source data | A long-looking string can still be predictable |

Base64url of 32 bytes has 256 input bits, not 258 bits just because there are 43 character positions. Padding bits in the final character make the valid representation set smaller than the set of all 43-character strings.

For example, with a six-digit OTP and five distinct guesses per issuance: `P = 5/1,000,000`. That is not the account takeover probability for the entire system. Repeated resends, multiple profiles, multiple accounts, and multiple budget windows can increase the total number of opportunities.

OWASP WSTG emphasizes that short numeric codes must be tested for resistance to automated guessing and that locking recovery can impact legitimate users. Therefore, tests must evaluate both guessing limits and denial-of-service impact. [OWASP WSTG: Weak Password Change or Reset Functionalities](https://wstg.owasp.org/latest/4-Web_Application_Security_Testing/04-Authentication/09-Weak_Password_Change_or_Reset_Functionalities/).

### 3.3. What the calculation does not cover

The formulas above no longer reflect actual risk if tokens leak via logs, are generated from a predictable seed, or if the verifier only compares a prefix. Similarly, a signed token must be evaluated by its cryptographic verification mechanism and key management; do not compute entropy from the length of the entire JSON payload.

Having no collisions in a small sample does not prove the generator is cryptographically random. Evaluators must inspect the generator design, actual configuration, and restart behavior alongside test execution results.

## 4. Write a testable policy

Before writing assertions, observable commitments must be agreed upon. The following example uses two independent profiles:

| Property | Profile A: random link | Profile B: manual code |
|---|---|---|
| Illustrative secret | 32 random bytes | Six random digits |
| Binding | Tenant, profile, account, purpose | Tenant, profile, account, purpose |
| Illustrative expiration | 10 minutes | 5 minutes |
| Traffic control | By caller source and business scope | By caller source, profile, and appropriate cumulative budget |
| Verification outcome | Capability for the permitted step | Capability for the permitted step |
| Test limit | Small set of wrong tokens | Small verifier budget, verify exact boundary |

The numbers are example data, not mandatory thresholds for every product. Notification delivery windows, time for users to receive codes, risk levels, and fallback recovery options all affect actual policy.

For the budget test in the Java section, set a specific rule: **the verifier evaluates at most five candidates within a fixture window**. If the first five candidates are wrong, the sixth candidate is blocked before the matching step, even if it is correct. This is a specific admission rule; it differs from a policy that increments a counter only after verification fails.

Do not mechanically apply a small OTP budget to every long link. If any stranger can enter a public recovery ID and disable a victim's ability to recover with just a few requests, the system has created a denial-of-service vector. Tests must describe the restricted scope, recovery time, and alternative recovery paths.

Submitting an unverified recovery request must not automatically change the password, delete MFA, or revoke all sessions. Such high-impact changes require distinct business conditions, not an implicit side effect of rate limiting.

## 5. Prepare fixtures and reliable evidence

The fixture should create two synthetic accounts across two tenants, an active recovery profile, and a valid token for that profile. If a test does not require multiple concurrent tokens, keep exactly one token so results are unambiguous.

Conditions to verify before sending requests:

1. The valid token is unexpired and unused.
2. The token's purpose matches the action under test.
3. Relevant counters have a known initial state.
4. Requests pass through the real parser, context validation, and verifier.
5. Email/SMS channels are replaced with the test environment's sink.
6. Recovery grants and credential versions can be observed from an authoritative source.

A mock that merely returns `REJECTED` for every candidate will make token guessing tests always pass. Using a fake for the delivery service is reasonable; replacing the verifier or budget store with a mock fails to test the actual boundary of interest.

### What should a snapshot include?

A snapshot supporting testing may contain:

- Count of recovery grants issued to the synthetic account.
- Password credential version.
- Versions of the MFA set and passkey set.
- Authoritative session registry version or session revocation watermark.

Do not put tokens, passwords, private keys, or bearer sessions into snapshots. Audit events and failed-attempt counters are allowed to increment per policy, so do not compare the entire DB expecting "no row changed."

If a snapshot relies on a lagging cache, an authorization bug might not appear when the test reads it. Read from the primary write source or wait for a defined synchronization condition with a finite timeout. The absence of a success log does not replace checking grants and credentials.

## 6. Build a meaningful set of wrong candidates

The candidate set should exercise multiple boundaries instead of only sending short random strings that stop at the parser.

| Candidate group | How to prepare in fixture | Purpose |
|---|---|---|
| Well-formed, completely wrong value | Synthetic token of same length and alphabet | Reaches the real verifier |
| Differs in exactly one part of the token | Flip one byte then re-encode validly | Detect prefix comparison or truncation |
| Valid token, wrong recovery ID | Two synthetic profiles with different bindings | Verify acceptance scope |
| Valid token, wrong tenant or purpose | Fixture with matching contexts | Verify binding |
| Expired or superseded token | Controlled clock and issuance state | Block secrets no longer valid |
| Empty, oversized, invalid characters | Size-bounded dataset | Check parser and processing cost |
| Alternative representation of same data | Per published encoding policy | Check normalization and counters |

For random tokens encoded from bytes, modifying bytes and re-encoding typically produces structurally valid candidates. Arbitrarily modifying the last character of Base64url can create non-canonical forms and only test the parser.

The fixture must ensure wrong candidates do not collide with any currently active token in the verifier's scope. Do not include full candidates in assertion messages; when a test fails, the case name or index is enough to locate the data in the controlled fixture builder.

Another account's token may be valid when used in its own context. Tests must keep the target recovery ID or tenant fixed while swapping the token, to prove a source token cannot be used for the target profile. Switching both token and context to the source profile creates a positive control, not a binding-failure test.

## 7. Distinguish HTTP rejection from authorization rejection

An endpoint may return `200` to display a form, `202` for generic processing acknowledgment, or `400` for format errors. Verification success cannot be inferred solely from HTTP status code classes.

What must be checked are business decisions and effects:

```text
Wrong candidate
  -> no valid recovery grant for the target action
  -> no change to credentials or authentication factors
  -> no new session with account access
  -> failed attempt recorded per policy
```

If an API returns a temporary session cookie for the recovery screen, verify the scope and usability of that cookie. A cookie meant for CSRF protection or form continuity must not be confused with an authenticated session or a grant permitted to change passwords.

For multi-step flows, verifying a token may only grant permission to view the next step. Tests must exercise the capability at the sensitive operation itself to ensure no out-of-scope authority is granted. It is not necessary to perform an actual credential change in every failed-attempt case; checking grants and security state is usually sufficient.

### Checking for response oracles

For wrong candidates accepted by the parser, observe result codes, body structure, cookies, redirects, and repeatable timing differences. Responses must not disclose "first three characters matched" or "token exists but belongs to another account" on a surface unauthorized to know that information.

Format errors and rate limits may have distinct responses if the contract allows. Do not force every request to have the exact same HTTP status. The goal is to prevent responses that help deduce secrets or account information beyond the caller's authority.

Timing tests should not rely on a single assertion such as `elapsed < 20 ms`. Network jitter, JVM warm-up, caches, and concurrent load can drown out signals. Take controlled repeated measurements, alternate sample order, and analyze distributions in a dedicated test; a negative result still does not prove complete absence of side channels.

## 8. Java example: generating tokens with an explicit space

This is an example generator for a random link. It is not a complete implementation of a recovery service.

```java
import java.security.SecureRandom;
import java.util.Base64;

final class RecoveryTokenGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    String newToken() {
        byte[] bytes = new byte[32];
        RANDOM.nextBytes(bytes);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }
}
```

Design reviews must verify that real production code uses this source or an appropriate equivalent, not merely an unused correct class sitting in the codebase. Avoid fixed seeds from timestamps, account IDs, or predictable data.

Base64url is an encoding. It adds no secrecy, does not replace a CSPRNG, and performs no binding on its own. Token storage, expiration, consumption semantics, and granted authority still require separate design.

A test generating a few hundred tokens and checking uniqueness can only catch crude bugs like returning a constant. It does not adequately evaluate unpredictability. Configuration checks after restart or inside deployment images must also focus on the actual generator, rather than inferring from string appearance.

For OTPs, fixed length and numeric extraction must be examined separately. Converting numeric strings through integer types can strip leading zeros; taking modulo from an unsuitable source can introduce distribution bias. These issues belong to the generator and parser and cannot be compensated by a single HTTP assertion.

## 9. Java example: wrong tokens grant no authority

Below is an abstract JUnit test class. The project must implement the `Harness` adapter to invoke the real HTTP or application boundary and read authoritative evidence. The example does not provide production endpoints or a bulk token-guessing program.

```java
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

abstract class RecoveryGuessingSecurityTest {

    protected abstract Harness isolatedFixture(int verificationBudget);

    @Test
    void invalidCandidatesDoNotGrantRecoveryAuthority() {
        try (Harness fx = isolatedFixture(8)) {
            SecuritySnapshot before = fx.snapshot();
            List<String> wrong = fx.validFormatWrongCandidates(3);

            assertEquals(3, wrong.size());

            for (int i = 0; i < wrong.size(); i++) {
                AttemptOutcome outcome = fx.verify(wrong.get(i));

                assertEquals(Decision.REJECTED, outcome.decision(),
                        "Wrong candidate must be rejected");
                assertTrue(outcome.verifierReached(),
                        "Case must reach the real verifier");
                assertEquals(before, fx.snapshot(),
                        "Wrong candidate changed security state");
            }

            // Positive control: three failures remain below budget eight.
            AttemptOutcome valid = fx.verify(fx.validToken());
            assertEquals(Decision.GRANT_ISSUED, valid.decision());
            assertTrue(valid.verifierReached());

            SecuritySnapshot after = fx.snapshot();
            assertEquals(before.recoveryGrantCount() + 1,
                    after.recoveryGrantCount());
            assertEquals(before.passwordVersion(), after.passwordVersion());
            assertEquals(before.mfaVersion(), after.mfaVersion());
            assertEquals(before.passkeyVersion(), after.passkeyVersion());
            assertEquals(before.sessionRegistryVersion(),
                    after.sessionRegistryVersion());
        }
    }

    @Test
    void exhaustedBudgetStopsEvenACorrectCandidate() {
        try (Harness fx = isolatedFixture(5)) {
            SecuritySnapshot before = fx.snapshot();
            List<String> wrong = fx.validFormatWrongCandidates(5);

            assertEquals(5, wrong.size());

            for (String candidate : wrong) {
                AttemptOutcome outcome = fx.verify(candidate);
                assertEquals(Decision.REJECTED, outcome.decision());
                assertTrue(outcome.verifierReached());
            }

            assertEquals(5L, fx.verifierInvocationCount());

            AttemptOutcome overBudget = fx.verify(fx.validToken());
            assertEquals(Decision.THROTTLED, overBudget.decision());
            assertFalse(overBudget.verifierReached());
            assertEquals(5L, fx.verifierInvocationCount());
            assertEquals(before, fx.snapshot());
        }
    }

    enum Decision {
        REJECTED,
        THROTTLED,
        GRANT_ISSUED
    }

    record AttemptOutcome(
            Decision decision,
            boolean verifierReached) {}

    record SecuritySnapshot(
            long recoveryGrantCount,
            long passwordVersion,
            long mfaVersion,
            long passkeyVersion,
            long sessionRegistryVersion) {}

    interface Harness extends AutoCloseable {
        List<String> validFormatWrongCandidates(int count);
        String validToken();
        AttemptOutcome verify(String candidate);
        SecuritySnapshot snapshot();
        long verifierInvocationCount();

        @Override
        void close();
    }
}
```

### Conditions for the test to be valid

- `isolatedFixture(...)` creates a dedicated namespace and data; test budget configuration must not expose a public administrative endpoint.
- All wrong candidates are structurally valid and verified not to match any valid token in the fixture.
- `verify(...)` passes through the real admission control, verifier, and grant-issuance mechanism.
- `verifierReached` and `verifierInvocationCount` come from test-environment instrumentation tied to the request, not inferred from HTTP status.
- Snapshots read authoritative data after the request's effects have settled.
- `validToken()` is used only in test memory and never appears in messages, URL logs, or CI output.
- `close()` cleans up data and waits for related fixture tasks to finish per the environment design.

The positive control prevents a common misconfiguration: the verifier is completely broken or the endpoint is unreachable, yet every wrong candidate is still counted as "safely blocked." The adapter must distinguish infrastructure errors from a `REJECTED` decision, rather than converting every exception into a rejection result.

The example expects a valid token to issue only a grant without modifying credentials or sessions yet. If a product contract issues a limited recovery session or performs another effect, update the snapshot and assertions to match that contract and verify the permission scope.

The second test only fits the policy "at most five entries into the verifier." It does not describe every rate-limit design. An implementation that counts failures at a different point needs corresponding boundary cases clearly explaining which candidates are still evaluated.

## 10. Check that counters are not unintentionally fragmented

A per-IP counter can limit a single sender but fails to cap total guesses against the same OTP when the sender changes. Conversely, a counter keyed solely by public account ID can be abused to disrupt recovery for someone else.

Tests must follow the chosen policy, covering multiple dimensions and processing costs before an account is resolved.

| Change between two requests | What to verify |
|---|---|
| Change cookie or user-agent | Must not create a new budget if policy binds to the same profile |
| Switch processing node | Shared budget is still enforced |
| Switch from web endpoint to mobile | No weaker verifier or unintended independent counter |
| Change identifier representation | Normalization per contract does not split the same subject into multiple budgets |
| Resend code or open new profile | Does not grant unlimited attempts against the same target |
| Switch tenant | Does not mistakenly use another tenant's token or counter data |
| Repeat idempotency key | Does not skip verification for a new payload |
| Send unparseable data | Appropriate cost and traffic limits exist before the verifier |

Not every erroneous request must consume an OTP slot. For example, an oversized payload may be rejected by a proxy before a profile is even identified. However, these branches still require resource controls to avoid becoming an unbounded load vector.

Canonicalization must follow the system's own identifier rules. Do not assume every email differing by dots, plus signs, or letter casing represents one user if the product has no corresponding rule.

The `X-Forwarded-For` header is trustworthy only when processed along a trusted proxy chain. A test should prove a client cannot spoof a new origin via headers to gain a fresh budget. Use the test environment's proxy configuration; do not assume all headers are already validated by infrastructure.

### Token resends must not mask total budget

A useful case for short codes:

1. Issue a code for the synthetic profile.
2. Spend part of the budget with wrong candidates.
3. Perform a resend under allowed conditions.
4. Check the old code's status against the replacement or coexistence policy.
5. Check that cumulative budgets and issuance limits still apply.

Do not force every product to preserve the exact same counter per code. What must be proven is that the resend mechanism does not turn a risk model assuming five attempts into unthrottled attempts.

## 11. Concurrency and multi-node testing

A frequent bug occurs when two requests both read `remaining = 1`, both enter the verifier, and only then update the counter. As a result, the limit holds sequentially but fails under concurrency.

A small test can use a five-slot budget, eight wrong candidates, and two nodes:

```text
Setup:
  - One profile, one shared budget, completely synthetic data.
  - Eight wrong but syntactically valid candidates.
  - Two adapters sending to two nodes sharing the limit store.

Execution:
  - Synchronize the start point of the eight requests in the test environment.
  - Wait for all requests to finish with a finite timeout.

Observation:
  - Actual verifier entries do not exceed five.
  - No grants or credential changes occur.
  - Results and audit records can be correlated to each request.
  - Subsequent requests remain blocked within the current window.
```

Counting only `429` responses can miss bugs. An implementation might run the verifier, grant authority, and only then return a rate-limit response due to incorrect ordering.

To uphold the admission policy in the example, slot reservation must occur atomically before evaluating the candidate. The concrete mechanism may be a conditional DB update or an atomic operation in the limit store. Tests must exercise the implementation's real mechanism.

Do not conflate the budget assertion with the "token is consumed only once" assertion. Two requests carrying the valid token test atomic consumption; multiple requests carrying wrong tokens test the admission budget. Both are critical, yet have different failure modes.

### When the limit store fails

For short OTPs relying on online throttling, a budget store failure must not turn into unlimited verification capacity. Policy may reject temporarily, delay, or use an evaluated degraded mode.

Tests should simulate timeouts, disconnects, and store recovery within the fixture scope, then verify no authority is granted outside policy. Do not merely check that the service "still returns HTTP." A per-node in-memory fallback counter must be evaluated against the total effective budget it creates.

## 12. Expiration, retries, and budget recovery timing

Attempt limits are meaningful only when time windows are well defined. Use a controllable clock or the system's test-time mechanism to avoid long sleeps and flaky tests.

Cases to separate:

| Case | Expectation to document in contract |
|---|---|
| Valid candidate just before expiration | Handled according to the defined timestamp rule |
| Valid candidate at exact expiration boundary | e.g., `now >= expiresAt` is rejected |
| Budget recovers but token is expired | Token does not become valid again |
| Token valid but budget exhausted | Chosen blocking policy applies |
| Response lost after server reserves slot | Retry does not grant authority exceeding budget |
| Resend request with same idempotency key | Binds key to content and scope per design |
| Node clock skew within supported bounds | Does not create an acceptance window outside policy |

Not every system needs to refund a slot for infrastructure failures. Refunds must be designed carefully so repeated errors cannot open unlimited verification attempts. Tests must observe whether a slot was reserved, whether the verifier ran, and whether the final outcome was recorded atomically.

If idempotency is used, the same key with a different candidate must not reuse a prior request's "verified" result. Key scope, payload fingerprint, and result retention duration all belong to the contract under test.

Token expiration, post-verification grant lifetime, and rate-limit windows are three distinct concepts. An old grant must not be extended simply because the caller opens a new attempt window.

## 13. Normalization and matching bugs that shrink the secret space

A verifier may accidentally accept more values than the issuer intended. Such bugs raise guessing odds even when the initial generator is strong.

Examples to inspect:

- Comparing only the first few characters of a token.
- Truncating a token to a column or buffer limit before comparing.
- Lowercasing a case-sensitive token.
- Treating a null character as an unintended string terminator.
- Parsing an OTP as a number, losing length and leading-zero rules.
- Accepting a default token when the token field is empty.
- Skipping signature or purpose checks in an error branch.
- Deriving cache keys and verifier lookups using different normalization rules.

An effective testing strategy takes the valid token in the fixture, mutates one meaningful component, and observes that the candidate is not verified. You must know whether the mutation actually produces different decoded data.

Some decoders permit multiple representations of the same bytes. If the product intentionally supports that, not every alternative representation must be rejected. In that case, the same secret must not receive extra budget or bypass single-use rules via different representations.

Public error messages do not need to state specifically "bad signature," "wrong tenant," or "expired." Those classifications belong in internal telemetry, while public responses provide only the detail level appropriate to current authorization.

## 14. Observability supporting tests without leaking tokens

A useful test record may contain `runId`, scenario name, synthetic profile identifier, handling node, decision type, slots consumed, and an access-controlled internal reason code.

Avoid storing candidates, valid tokens, URLs with tokens, OTP codes, real recipient addresses, or full error bodies. Pay special attention to proxy access logs, HTTP client debug logs, and request-attachment systems on test failure.

If correlating repeated uses of the same token is needed, do not assume an unkeyed hash of a short OTP is safe: anyone with the logs can brute-force the entire OTP space offline. Use a record identifier or an appropriate keyed correlation mechanism, depending on the system's threat model and key management.

Telemetry design must not expose a public endpoint to ask "did the verifier run?" Instrumentation supporting assertions belongs in the test environment or access-controlled internal tooling.

A good assertion for a wrong-guess case can report:

```text
scenario=wrong-valid-format
requestIndex=2
expectedDecision=REJECTED
actualDecision=GRANT_ISSUED
credentialChanged=false
recoveryGrantDelta=1
```

This information is sufficient to pinpoint the authorization bug. There is no need to print the failing candidate into CI output.

## 15. Interpreting results and limits of evidence

| Observation | What can be concluded | What cannot yet be concluded |
|---|---|---|
| Three wrong candidates rejected, positive control succeeded | Fixture tests the real verifier and these cases grant no authority | All future tokens are unpredictable |
| Five-slot budget held when sending eight requests across two nodes | Tested configuration and path held the limit under test | Every topology and failover scenario is correct |
| Expired valid token rejected | Prepared time and state case works properly | No other endpoint skips expiration |
| No sensitive data seen in test output | Observed log surfaces did not leak data in this run | All logs, traces, and third-party systems are clean |
| Generator uses CSPRNG with clear space | Generator design has appropriate cryptographic basis | Tokens are not leaked or misauthorized |

Distinguish design review findings from execution results. Having illustrative source code in documentation does not mean the test has been implemented or run in the module.

An execution report should record the build version, policy profile, tested endpoint or node group, actual requests sent, verifier invocation counts, before/after snapshots, and unexecuted cases. If an authoritative grant source cannot be read, record missing evidence rather than inferring "no impact" from an HTTP error response.

When a bug is found, describe the specific causal chain. For example: "Counter stored per node; eight requests entered the verifier despite a profile budget of five." This phrasing points directly toward checking the shared store and atomic admission.

## 16. Practical scenario: MFA recovery OTP with a fragmented budget

A service allows users who lost an MFA device to receive an OTP via their registered recovery channel. Each node maintains an in-memory counter permitting five verification attempts. When tested sequentially on a single node, tests always pass.

The deployment environment has two nodes. The same recovery ID is sent across both nodes, and each node grants five separate attempts. The real total budget exceeded the design assumption even though each node reported "throttled."

A remediation and verification plan may include:

1. Define the budget key by tenant and profile, along with required cumulative issuance limits.
2. Place admission in a shared store with atomic operations.
3. Verify that changing cookies, endpoints, and nodes does not create additional budget for the same scope.
4. Verify that a limit-store failure does not lead to unlimited OTP verification.
5. Verify that a valid token within budget grants only the defined recovery capability.
6. Verify that this capability does not allow deleting MFA, registering a passkey, or issuing a session beyond the verified step.
7. Verify that throttling does not lock normal login or stall recovery indefinitely.

This case does not require trying one million OTPs. Eight controlled wrong candidates suffice to reproduce exceeding the five-slot budget. Subsequent probability calculations must use the actual effective budget and issuance counts rather than a single-node configuration number.

After fixing, retain both positive and negative controls. A system that rejects all users can block guessing yet fails to meet the goal of secure and usable account recovery.
