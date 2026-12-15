# Session invalidation test — Testing session invalidation after account recovery

## 1. Problem to prove

A user changes their password after losing account access, logs in with the new password, and sees a recovery-succeeded message. Meanwhile, a hijacked session on another device can still read private data. The recovery flow updated the credential yet failed to fully restore control over the account.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, session invalidation testing confirms that older access rights are handled according to policy after a user recovers a password, MFA, passkey, or authenticator device. What must be observed is the server's decision upon receiving old session credentials, not merely UI state in the browser that just performed recovery.

This lesson constructs a testing methodology from revocation contracts to fixture preparation, observation points, concurrency cases, and result reporting. Java code examples are illustrative harnesses for integrating with a test system and do not assume the repository already contains matching endpoints or adapters.

After this lesson, learners will be able to:

- Identify which session and token types fall within the revocation scope of a recovery event.
- Distinguish client-side data clearing from server-side rejection of old credentials.
- Test for both under-revocation and over-revocation.
- Detect sessions resurrected by refresh, remember-me, or in-flight session-save operations.
- Verify execution time bounds across multiple nodes and resources using different authentication mechanisms.

[OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) emphasizes the role of server-side invalidation in session management. From that principle, this lesson's test question is: after the committed revocation point, does the system still accept an old credential falling within the revoked scope?

## 2. Distinguish objects before writing assertions

Within an application, the word "session" may refer to many distinct objects. If a test only knows about a login cookie, it can miss access arriving via refresh tokens or a session at another service.

| Object | Role | Post-recovery question |
|---|---|---|
| Cookie containing session ID | Reference to server-side session | Does the server still accept an ID issued before the event? |
| Access token | API access within a lifetime | Does the resource server know about revocation and reject tokens as committed? |
| Refresh token | Request next access token or token pair | Can the old token or its descendants keep minting new authority? |
| Remember-me credential | Long-lived login restoration | Can a new session be created from a long-lived cookie issued before recovery? |
| Recovery session/grant | Scoped authority to continue recovery flow | Does it expire or transition state properly, and can it be used as a full session? |
| Identity provider session | Maintains sign-in with the identity provider | Does policy require ending this session too, or only the app session? |
| Relying-party application session | Access authority of a linked application | Does it receive and enforce the required event, or keep an independent session? |
| WebSocket or stream | Long-lived authenticated connection | Can the old connection still read or send operations after revocation? |

Passwords, TOTP seeds, and passkey credentials are authentication methods or secrets, not sessions. Disabling a lost passkey may block future logins with that passkey yet does not automatically prove previously issued sessions were revoked.

Similarly, an expired access token does not mean the refresh token lost validity. A deleted session does not mean a remember-me credential cannot recreate it. The test suite must traverse the system's actual paths for minting and sustaining authority.

API keys, personal access tokens, or service-account permissions require a separate policy if the product supports them. Do not assume they are always revoked when a user changes their password, nor skip them if the recovery contract requires handling them.

## 3. Write a session invalidation contract per event

### 3.1. Do not infer policy from screen names

A screen titled "Reset Password" might belong to a routine forgot-password branch or a suspected-compromise branch. The two branches may have different revocation scopes. Base the contract on the business event, risk level, and verified evidence.

Example policy for a sample application:

```text
Event: COMPLETE_COMPROMISED_ACCOUNT_RECOVERY
Subject: exact account in exact tenant
Scope: all login sessions of the subject issued before commit
Renewal: all refresh families and remember-me credentials in scope
Enforcement: immediately after completion endpoint returns success
New login: allowed with the new credential and any remaining required factors
Recovery grant: does not become a full session merely because recovery completed
Out of scope: sessions of other accounts remain unchanged
```

This is an example contract with a synchronous requirement. A system with asynchronous propagation must specify explicit time bounds and behavior during that window. Do not replace product requirements with whichever policy is easiest to test.

In OAuth, [RFC 9700, section 4.14.2](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14.2) notes that an authorization server may automatically revoke refresh tokens upon security events such as a password change. This does not mean every authorization server enforces the same policy by default; testing must confirm the specific deployment configuration and contract.

### 3.2. Invariants that should be expressible

Let `R` be the set of session credentials requiring revocation and `T_effective` be the point when policy mandates enforcement. Core invariants can be written as:

```text
For credential c in R:
    a request authenticated after T_effective
        => must not be granted authority from c

For refresh/remember-me credential r in R:
    r must not mint a new session or token bypassing revocation policy

For session s outside the event scope:
    must not be invalidated due to mismatched subject or tenant lookup

For new session n issued after valid re-authentication:
    evaluated under the new security state, not carrying old revoked state
```

These invariants concern the authentication or authorization decision point. A read already authorized before revocation is not retroactively undone. Especially sensitive operations may need re-verification at commit time; that is an additional contract that must be tested separately.

### 3.3. Event and scope matrix

| Event | What to determine before testing | Assertions not to assume automatically |
|---|---|---|
| Forgot password, normal risk | Automatic revocation, optional, or partial sessions | Always keep or always wipe all sessions |
| Recovery after suspected compromise | Affected sessions, tokens, and devices | Password change alone clears all access |
| Lost MFA | Lost factor, replacement proof, sessions to revoke | Having a new password suffices to skip MFA |
| Lost passkey | Credentials to disable and related sessions | Deleting a credential means deleting all sessions |
| Cancelled recovery | Which state changed prior to cancellation | Cancellation must always revoke or always keep sessions |
| Invalid recovery | Whether any security side effects are permitted | Public request suffices to lock all victim sessions |
| Single-device logout | Same logical session vs. entire account | Local logout equals global logout |

## 4. Establish exact timing milestones

A test stating only "after recovery" is hard to analyze in distributed systems. Distinguish these milestones:

- `T_request`: server receives the recovery completion request.
- `T_commit`: credential state and revocation decision are durably committed per design.
- `T_response`: client receives the completion response.
- `T_effective`: time by which all enforcement points in scope must apply the policy.
- `T_observed`: test observes a specific request being rejected.

```mermaid
sequenceDiagram
    participant R as Recovery client
    participant S as Recovery service
    participant D as Security state
    participant A as API node
    participant C as Client holding old session
    R->>S: Complete valid evidence
    S->>D: Commit credential and revocation decision
    D-->>S: Commit succeeded
    S-->>R: Result per synchronous or asynchronous contract
    D-->>A: Revocation state enforced
    C->>A: New request with old credential
    A-->>C: Reject old access authority
```

The diagram does not prescribe a specific propagation order. If a successful response implies all old authority is already invalid, enforcement points must reach that condition before the response or use an equivalent check. If the response merely means the request was accepted, UI and tests must distinguish in-progress state from completed recovery.

When measuring wait times in the test runner, use a monotonic clock for deadlines. To correlate against the server's commit milestone, use agreed correlation and measurement methods; do not subtract two timestamps from two machines with clock skew and treat the difference as exact latency.

Observing one rejection does not prove old authority will not return after a cache refresh or node restart. For those risks, add observation points after the corresponding events instead of lengthening an aimless wait.

## 5. Prepare test data and harness

### 5.1. Minimal dataset capable of detecting bugs

Create an isolated namespace per test and at least these objects:

| Object | Purpose |
|---|---|
| Account A in tenant T1 | Subject performing recovery |
| Session A1 | Browser session issued prior to recovery |
| Session A2 | Independent device session, also issued prior to recovery |
| A's refresh/remember-me if applicable | Check persistence or authority regeneration |
| Account B with session B1 | Check against accidental cross-account revocation |
| Equivalent subject in tenant T2 if model supports | Check tenant scoping |
| Independent recovery client | Execute verification flow per design |

Two tabs sharing cookies may represent only one session. To test multiple sessions, log in independently with distinct cookie jars or contexts. To test one session having multiple IDs from rotation, intentionally save IDs from that lifecycle.

### 5.2. Prove the baseline before the event

Before recovery, use each old session to call a real private resource and verify the right subject/tenant. If a session was already expired or lacked permissions, its rejection after recovery does not prove revocation works.

Keep natural expiration far enough beyond test execution time or use a controlled test clock. Record that access tokens remain naturally valid at check time, avoiding confusion between expiration and revocation.

For rotating refresh tokens, a baseline refresh call might consume that exact token. If a refresh baseline is required, retain the active token after rotation and snapshot the credential set for the recovery test. Do not replay an already spent refresh token and claim recovery revoked it.

### 5.3. Preserve old credentials during checks

Clients often have interceptors that auto-refresh or auto-relogin. After recovery, an SDK request might fail with the old token and silently succeed with a new token unseen by the test. Conversely, the SDK might clear cookies before sending, preventing the test from ever retrying the old credential.

Use a test client with auto-refresh disabled, no auth-branch auto-retries, and no automatic credential fallback. Store old credentials as opaque secret handles in memory, then replay those exact values via the supported auth path. Do not print cookies or tokens into reports.

Collect credentials only for test accounts in authorized environments. Fixtures manage memory release and namespace cleanup, even on test failure.

## 6. Design the oracle: what counts as losing authority?

### 6.1. A private endpoint matters more than a redirect

Choose an endpoint requiring real login and returning a marker readable only by that test account. The endpoint must traverse the same auth chain, gateway, and policy under test. A test endpoint bypassing middleware does not represent real resources.

Baseline results must include the right subject, tenant, and marker. Post-revocation results must show authentication failure per contract and return no private payload. In the sample application, `401` expresses that the old credential is no longer valid.

Do not treat every `403` as proof a session is invalid: that could be a valid session lacking business permissions. A `500`, timeout, or TLS error is likewise not proof of successful revocation. If the application uses different status codes, the adapter must classify causes based on response contracts and server evidence.

Disable automatic redirect following during HTTP checks. If a client follows a `302` to a login page and gets `200`, an assertion checking only the final code will misreport. Inspect response bodies too so login HTML is not confused with a private marker.

### 6.2. Combine independent evidence

A test can combine three sources:

1. A read-only snapshot indicating the revocation decision or new security epoch has committed.
2. Requests over the real path proving enforcement points reject old credentials.
3. Valid re-authentication proving the account can still receive new authority per policy.

A database row showing `revoked=true` while the API still returns data is an enforcement bug. An API rejecting requests because the database lost connectivity does not prove the recovery event was durably processed. Pieces of evidence must corroborate, not replace, each other.

Do not rely on cached responses to conclude the server retains or lost authority. Test resources should carry appropriate caching policies; tests control client caching and confirm requests reached the observed point. A nonce helps only when the server actually processes and echoes it per contract, not when the client merely adds it to logs.

## 7. Baseline integration scenario

For a contract revoking all old sessions after high-risk recovery, an integration case can follow this sequence:

1. Create A and B; log in independently to obtain A1, A2, and B1.
2. Save the current credential sets of each session; confirm baseline across in-scope enforcement points.
3. From the recovery client, complete full evidence for A via the real application flow.
4. Confirm response and commit state match the timing contract.
5. Send new requests using saved A1 and A2; both lose authority within the deadline.
6. Use old refresh/remember-me credentials to attempt minting new authority; rejected for the right reason.
7. Verify B1 still accesses B's resources properly.
8. Log A in with the recovered credential and all remaining required factors; new session works.
9. Verify the recovery grant cannot be used for out-of-scope authority.

If the system lacks refresh tokens, mark that branch as architecturally not applicable. Do not mock a "refresh revoked" result for a non-existent object.

## 8. Java example: synchronous revocation contract harness

The example below uses JUnit Jupiter and interfaces defined for this lesson. `Scenario` is an adapter to the system under test, not a mock returning canned results. `FrozenSession` instances keep secrets in memory and do not expose tokens in `toString()`.

The sample contract requires old sessions and refresh credentials to be rejected immediately after recovery succeeds. Do not apply this exact timing assertion unchanged to systems with asynchronous contracts.

```java
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

abstract class RecoverySessionInvalidationContractTest {
    enum AccessDecision {
        AUTHENTICATED,
        INVALID_AUTHENTICATION,
        OTHER_DENIAL,
        TRANSPORT_OR_SERVER_ERROR
    }

    enum RefreshDecision {
        TOKEN_ISSUED,
        INVALID_GRANT,
        UNEXPECTED_ERROR
    }

    interface TestAccount {
        String subjectTag();
        String tenantTag();
    }

    interface FrozenSession {
        // Opaque handle: holds old credential set, no auto-rotation/refresh.
    }

    record Target(String name) {}

    record Probe(
            AccessDecision decision,
            String subjectTag,
            String tenantTag) {}

    record RecoveryCommit(boolean completed, long securityEpoch) {}

    interface Scenario extends AutoCloseable {
        TestAccount createPasswordOnlyAccount();

        FrozenSession loginAndFreeze(TestAccount account);

        List<Target> enforcementTargets();

        Probe probePrivateResource(FrozenSession credential, Target target);

        RecoveryCommit completeHighRiskRecovery(TestAccount account);

        RefreshDecision refreshUsingFrozenCredential(FrozenSession credential);

        FrozenSession loginUsingRecoveredCredential(TestAccount account);

        @Override
        void close();
    }

    protected abstract Scenario openIsolatedScenario();

    private void expectAllowed(Probe probe, TestAccount account) {
        assertEquals(AccessDecision.AUTHENTICATED, probe.decision());
        assertEquals(account.subjectTag(), probe.subjectTag());
        assertEquals(account.tenantTag(), probe.tenantTag());
    }

    private void expectInvalidAuthentication(Probe probe) {
        assertEquals(AccessDecision.INVALID_AUTHENTICATION, probe.decision());
    }

    @Test
    void highRiskRecoveryRevokesOldSessionsWithoutRevokingOtherAccount() {
        try (Scenario scenario = openIsolatedScenario()) {
            TestAccount owner = scenario.createPasswordOnlyAccount();
            TestAccount unrelated = scenario.createPasswordOnlyAccount();

            FrozenSession oldBrowser = scenario.loginAndFreeze(owner);
            FrozenSession oldMobile = scenario.loginAndFreeze(owner);
            FrozenSession otherAccount = scenario.loginAndFreeze(unrelated);

            List<Target> targets = scenario.enforcementTargets();
            assertFalse(targets.isEmpty(), "No enforcement target was tested");

            for (Target target : targets) {
                expectAllowed(scenario.probePrivateResource(oldBrowser, target), owner);
                expectAllowed(scenario.probePrivateResource(oldMobile, target), owner);
                expectAllowed(scenario.probePrivateResource(otherAccount, target), unrelated);
            }

            RecoveryCommit commit = scenario.completeHighRiskRecovery(owner);
            assertTrue(commit.completed(), "Recovery did not complete");

            for (Target target : targets) {
                expectInvalidAuthentication(
                        scenario.probePrivateResource(oldBrowser, target));
                expectInvalidAuthentication(
                        scenario.probePrivateResource(oldMobile, target));
                expectAllowed(
                        scenario.probePrivateResource(otherAccount, target), unrelated);
            }

            assertEquals(RefreshDecision.INVALID_GRANT,
                    scenario.refreshUsingFrozenCredential(oldBrowser));
            assertEquals(RefreshDecision.INVALID_GRANT,
                    scenario.refreshUsingFrozenCredential(oldMobile));

            FrozenSession renewed = scenario.loginUsingRecoveredCredential(owner);
            for (Target target : targets) {
                expectAllowed(scenario.probePrivateResource(renewed, target), owner);
            }
        }
    }
}
```

To run this harness, the project needs a subclass implementing `openIsolatedScenario()`, JUnit dependencies, and a real application environment. The adapter must complete recovery via the public API with valid test-account evidence; it must not delete sessions directly in the fixture and report as if recovery logic did so.

`loginAndFreeze()` must create independent sessions with their current refresh credentials. `probePrivateResource()` must not auto-refresh, follow redirects, or collapse network errors into authentication failures. `enforcementTargets()` must be a verified list of testable targets, not arbitrary labels for requests that actually hit the same node.

The example uses password-only accounts to isolate re-login conditions. Lost MFA or passkey branches require dedicated fixtures and verification sequences. `securityEpoch` is correlation metadata when supported by the architecture; that field does not substitute for probes over real paths.

This harness does not yet test all tenants, credential types, long-lived connections, or concurrency orderings. Subsequent sections describe cases to add according to deployment scope.

## 9. Architectural differences that change the tests

### 9.1. Server-side sessions and Java applications

With `HttpSession`, invalidating only the session bound to the recovery request affects only that session object. If policy is account-wide, tests must verify that other sessions of the subject are also rejected through the system's session management mechanism.

In Spring Security applications, clearing the current thread's `SecurityContext` does not prove all sessions in the session store were invalidated. Tests must send new requests from clients A1/A2 holding old IDs through the real filter chain and repository.

For sessions stored in Redis or a database, do not merely count deleted rows. A node may retain an in-memory copy, an in-flight request may write the session back, or an account-to-session index may miss entries. Observe authentication behavior using credentials saved before the event.

### 9.2. Self-contained JWTs and security epochs

A JWT with a valid signature and unexpired `exp` does not automatically become invalid when a password hash changes. If resource servers check only those attributes, recovery requires an additional mechanism to meet early-revocation contracts, or the product must publish a validity window acceptable for its risk level.

Mechanisms may include session-state checks, denylists, account security epochs, or introspection. Each creates a different test matrix around caching, synchronization, and dependency failure handling.

A simple epoch model:

```text
Account A before recovery: securityEpoch = 7
Old sessions A1/A2: issuedEpoch = 7
Recovery commit: securityEpoch = 8
Requests with A1/A2: epoch mismatch => no authority granted
Valid re-login: new session carries issuedEpoch = 8
```

The model works only if all relevant authorization points actually check a sufficiently fresh epoch and new sessions do not receive stale values due to races. A token carrying an `epoch=7` claim with nothing comparing it against current state provides no revocation.

If the system compares `issuedAt` against `revokedBefore`, test timestamp resolution, boundary comparison operators, and clock skew between issuer and verifier. Two sessions issued within the same second may not be distinguished as designed. Epochs or revisions must be evaluated against the concrete architecture rather than assumed to solve every race automatically.

### 9.3. Introspection and caching

[RFC 7662, section 4](https://www.rfc-editor.org/rfc/rfc7662.html#section-4) describes the tradeoff when a resource server caches introspection results: cached entries may keep reporting a token active even after it was revoked. Thus, checking `active=false` at the authorization server is insufficient if APIs rely on stale caches.

Establish a baseline to warm the cache before recovery, then replay the old token to the same enforcement point after the event. Exercise both cache-hit and cache-miss paths while checking against the policy deadline. Testing only cold caches can miss the exact window most common in production.

### 9.4. OAuth revocation endpoints

[RFC 7009, section 2.2](https://www.rfc-editor.org/rfc/rfc7009.html#section-2.2) specifies that a revocation endpoint may return `200` both when a token is revoked and when an invalid token is submitted. Hence, asserting "revocation endpoint returned 200" does not prove the test chose the right token or that resource servers reject it.

Baseline a working token beforehand and probe the resource afterward. Revocation scope across related tokens follows server policy; do not assume revoking an access token always revokes refresh tokens, or that revoking a refresh token takes immediate effect across every resource server.

## 10. Testing refresh tokens, rotation, and resurrected sessions

Session revocation can fail in two ways: old credentials still read resources, or old credentials fail to read directly yet mint new authorized credentials. Test both paths.

### 10.1. Refresh after recovery

Save A's active refresh token before recovery, complete the flow, then call the token endpoint with proper client binding. In the sample OAuth application, the expectation is an `invalid_grant` error, no new access/refresh tokens, and no private data in the response.

An `invalid_client` error caused by test misconfiguration does not prove the refresh token was revoked. Likewise, a token already spent during baseline and rejected due to rotation does not prove recovery caused revocation.

### 10.2. Refresh racing with commit

A noteworthy scenario is a refresh running at the exact moment recovery commits:

```text
Refresh R reads stale account state
Recovery C commits revocation decision
Refresh R completes and returns a new token
Client uses new token to call resource
```

Criteria depend on the design's serialization point. If R is ordered before C, tokens issued by R must fall within C's revocation scope and grant no authority past the effective point. If R is ordered after C, R must inspect the new state and act per policy. There must be no "slip-through" branch granting authority outside both rules.

Use test latches, barriers, or fault hooks to establish exact ordering. Two requests sent randomly together once rarely prove the race was actually exercised. Hooks only coordinate timing; refresh and recovery logic remain real.

### 10.3. Rotation of the same logical session

One logical session may have a pre-rotation ID, current ID, and IDs still accepted during a grace period. Capture the set of IDs belonging to the test lifecycle, then invalidate the logical session. After the effective point, no ID in that scope may restore authority against policy.

Add a case where a request is saving or extending the session while recovery commits. After that request completes, retry the ID it returned and inspect store state. A common bug overwrites a deleted session record from a stale in-memory snapshot.

### 10.4. Remember-me must not regenerate old authority

Create a remember-me credential before recovery. After recovery succeeds, delete the short-lived session cookie in the test client while keeping the old remember-me cookie and send a new request. This tests automatic re-authentication, distinct from retrying an old session ID.

If remember-me falls within revocation scope, the outcome must require re-authentication and issue no new full session from that credential. If the product retains it in a specific branch, document that branch and risk clearly, then test the exact retention conditions.

## 11. Multi-node, cache, and dependency-failure testing

### 11.1. Do not confuse load balancing with node coverage

Sending ten requests through a load balancer does not guarantee ten nodes were tested. Sticky sessions can route every request to one node, and routing policies may steer away from a degraded zone.

In the test environment, use authorized routing or serving-node observation while keeping security middleware and issuer/audience intact. Never introduce an arbitrary production header to bypass routing or security policy.

Record which nodes, regions, gateways, and services were observed. If a test traversed only two of three required points, report the coverage gap instead of claiming cluster-wide revocation passed.

### 11.2. Stale caches, delayed events, and restarts

Cases to consider include warmed session caches; delayed, duplicated, or reordered events; nodes temporarily disconnecting and rejoining; and process restarts after recovery commits.

After a restart, old credentials must not resurrect because revocation lived only in RAM. After duplicate events, a valid new session must not be wrongly revoked by stale versionless events. When testing reordering, record the committed state version and how late events are handled.

### 11.3. Dependency failure is not test success

If an epoch store or introspection service becomes unreachable, endpoints may reject requests or follow the system's fallback policy. Testing must determine permitted decisions per resource type.

A `503` proves the service could not fulfill the request, not that the credential was durably revoked. Once the dependency recovers, resend the exact old credential to confirm security state remains valid.

Do not default to permitting old authority merely to preserve availability. If the design has a fallback grace window, document its bounds, permitted actions, and impact on the recovery contract; tests measure against approved bounds.

## 12. Account scope, tenant scope, and cases that must not be wrongly revoked

A test suite checking only that A1 is rejected could miss a bug wiping every session in the system. Always include checks that out-of-scope sessions keep working.

In multi-tenant systems, use the subject identity matching the model: globally shared accounts, per-tenant memberships, or isolated per-tenant accounts. Whether recovery in T1 affects T2 depends on identity design and cannot be guessed merely from matching emails.

If accounts are isolated per tenant, craft data able to catch missing tenant keys in lookups, such as identical local identifiers when fixtures allow. If identities are shared, write an identity-wide contract and test related apps/tenants against that scope.

Other negative cases to include:

- Unverified recovery requests do not automatically revoke a victim's sessions, unless a separate specified protective event triggers.
- Invalid or expired recovery tokens do not trigger revocation like a valid completion.
- Cancelled recovery does not finalize changes via a request left open in an old tab.
- A revocation event for A never maps onto B due to wrong subject or issuer handling.
- Newly issued sessions under the fresh state are not revoked later by cleanup jobs using stale snapshots.

Every case needs a baseline to distinguish revocation mechanism bugs from sessions that were already invalid.

## 13. Recovery grants, session fixation, and re-login

A recovery grant permits only actions within the recovery flow. Both before and after completion, attempt to use that grant against full account resources to confirm it is never mistaken for a normal authenticated session.

If the product transitions to a new session upon sufficient evidence, test grant timing, new session ID issuance, and corresponding assurance level. Do not assume every design auto-logs in after recovery; tests follow the application contract.

For systems with pre-authentication sessions, record the initial ID, go through recovery, and perform a valid re-login. Confirm the old ID cannot access the account once privilege levels change. Observing that a cookie value changed name or content is insufficient; replay the old credential against the server.

Lost-MFA branches must confirm that resetting a password does not silently grant an assurance level equivalent to completing MFA. New passkey registration branches must verify the right account, origin, and authorization state of registration, then verify old sessions per defined policy.

Logging in fresh with the recovered credential is a critical positive control. If every request fails because the account is permanently locked or the system is broken, the suite must not report recovery succeeded merely because old sessions lost access.

## 14. WebSockets, streams, and in-flight requests

With short HTTP APIs, each request typically forms a new check point. WebSockets or streams may authenticate once on connect and continue transmitting long afterward.

If the contract requires terminating authority after recovery, establish a valid connection before the event, prove it receives private markers, then complete recovery. Past the effective point, try sending a privileged message and emitting a new private event. Verify the connection closes or message-level authorization rejects per design.

Failing to open a new socket does not prove an old socket lost authority. Keeping a TCP connection open likewise does not prove authority remains: some systems keep the socket while blocking business messages. Oracles must rely on permitted data and actions.

For in-flight requests, split cases by authentication time versus commit time. A read authorized prior to revocation may already have produced its response or buffered bytes. A client receiving bytes after recovery cannot alone be used to conclude the request was authorized after recovery.

For sensitive mutations that must not execute under stale authority, place a barrier before commit and complete recovery in between. Tests verify security state is rechecked per contract. That is a distinct business test, not an automatic consequence of deleting sessions.

## 15. Test matrix for incremental implementation

| Code | Scenario | Primary criterion |
|---|---|---|
| SI-01 | High-risk recovery with two old sessions | Both lose authority by committed milestone |
| SI-02 | Out-of-scope session | Out-of-scope account/tenant keeps working |
| SI-03 | Active refresh token | Grants no new authority after revocation |
| SI-04 | Old remember-me | Cannot mint full session against policy |
| SI-05 | Access token within natural TTL | Handled per revocation mechanism and deadline |
| SI-06 | Warmed cache | Enforcement points do not serve stale state past limit |
| SI-07 | Rotation with grace period | All IDs of logical session handled properly |
| SI-08 | Refresh/save racing with recovery | No authority slips outside revocation order |
| SI-09 | Node restart or duplicate events | Revocation persists without breaking valid new sessions |
| SI-10 | Invalid recovery | Triggers no out-of-policy revocation effects |
| SI-11 | Recovery grant | Never becomes full account access |
| SI-12 | Valid re-login | New session gets proper authentication level |
| SI-13 | Old WebSocket/stream | Stops receiving authority after specified milestone |
| SI-14 | Dependency failure then recovery | Infrastructure errors not mistaken for revocation |
| SI-15 | Linked-application session | Achieves published local/global logout scope |

Prioritize SI-01, SI-02, SI-03 if the system uses refresh tokens, SI-11, and SI-12 for the core regression suite. Add distributed, race, and long-lived connection cases matching the deployed architecture. Never mark non-applicable cases as PASS; document clearly why they are out of scope.

## 16. Bounded waiting and avoiding overclaiming

Under a synchronous contract, probing with old credentials immediately after the completion response must be rejected. Do not insert a long polling loop that turns a violation into a pass.

Under an asynchronous contract, set a deadline from the specified milestone, such as after recovery commits. Evaluate every enforcement point in scope. Individual probes need timeouts and total duration must stay within test budget; do not give each node a full fresh window that inflates the aggregate limit.

Do not stop at "saw one 401." During checks, a `200 → 401 → 200` sequence can occur due to inconsistent caches or nodes. If the contract forbids restoring old authority, returning to an authorized state is a failure even if a rejection was seen earlier.

A useful observation trace looks like:

```text
eventRef=recovery-test-event-17
credentialRef=opaque-session-A1
target=api-node-2
phase=after-effective-deadline
decision=invalid-authentication
privatePayloadReturned=false
```

Reference values here are sanitized test labels. Never use tokens, cookie values, recovery URLs, or passwords as reference IDs. To correlate logs across components, use non-privileged correlation IDs.

A finite test suite does not prove every future request will be rejected. Reports should state which enforcement points, credential types, and concurrency orderings were observed so the conclusion scope matches the data.

## 17. Reporting results and handling failures

A good result answers: which event triggered revocation, which credential types were captured prior to the event, where probes were sent, and what criteria classified a request as having lost authority.

| Failure symptom | First investigation lead |
|---|---|
| A1 loses access while A2 still works | Only current session revoked, or session index incomplete |
| API rejects yet refresh still issues tokens | Missing grant/family revocation or token-issuance race |
| Old token works on only one node | Cache, replica, event propagation, or routing |
| Old authority returns after restart | Revocation decision not durable |
| B1 also loses access | Overly broad subject/tenant scope or wrong lookup |
| Valid new session gets revoked later | Stale events or cleanup lacking accurate version/cutoff |
| Only server errors seen on probes | Missing evidence of true authentication state |
| Browser goes to login yet API returns marker | Frontend-only handling or alternate auth path |

Do not increase retries to ignore an observation where an old session retained authority past the deadline. Preserve the first failure and classify infrastructure errors separately from policy bugs. A later passing run does not invalidate earlier failure evidence.

Test artifacts may contain cookies, authorization headers, or private data if full network dumps are recorded. Choose sanitization and access controls prior to collection; a report needs only session labels, credential types, authorization decisions, and observation milestones—never secrets—for readers to understand a bug.

## 18. Applied exercise

Build a test plan for a sample application having two independent login sessions, unexpired access tokens, and rotating refresh tokens. Choose the suspected-compromise recovery branch and explicitly write the timing contract and revocation scope.

Carry out these parts:

1. Establish baselines for A1, A2, and B1; verify subject/tenant and private resources before the event.
2. Complete real recovery for A using valid test evidence.
3. Replay frozen credentials A1/A2 while checking B1 retains access.
4. Attempt refresh using current credentials saved prior to recovery.
5. Log A in via the normal path with the recovered credential and required factors.
6. Warm caches then repeat probes at designated enforcement points.
7. Use a barrier to place refresh in both orders: before and after recovery commit.
8. Restart the caching component, then verify old authority does not return.

For each part, record preconditions, execution milestones, evidence sources, and conclusion limits. If node routing or race hooks are unavailable, report the exact coverage gap instead of marking the case passed just because other requests were rejected.

Completion criteria require the suite to prove all three facets: old credentials lose authority within scope and deadline, out-of-scope subjects keep working, and the recovered user can establish new authority via valid authentication.
