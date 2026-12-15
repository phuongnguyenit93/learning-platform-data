# Account Recovery Production Readiness Checklist

## 1. What does this checklist verify?

An account recovery flow working in development does not prove it is safe in production. One valid request may reset a password cleanly, yet two concurrent requests might reuse the same token. Test emails may arrive, yet production workers might still run on old credentials. One browser may be signed out while an attacker's session on another device stays active.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, the production recovery checklist is the set of conditions to verify before and during rollout of password, MFA, passkey, or authentication-device recovery flows. The checklist evaluates actual system behavior with empirical evidence, not merely the presence of a configuration or annotation.

The word “recovery” here refers primarily to users regaining control of their accounts. Infrastructure disaster recovery is covered in operations because it can inadvertently resurrect consumed tokens or revoked credentials.

A sound checklist must answer:

- Who may recover which accounts, and with which combinations of evidence?
- What prevents proofs from being guessed, reused, or repurposed?
- Which security changes commit atomically together?
- Where are old sessions, tokens, and authenticators invalidated?
- When providers, databases, or caches fail, under what conditions does the system proceed?
- What evidence authorizes release, halts a rollout, or drives incident response?

Check IDs and report templates here are a reference design for engineering teams to adapt to their products. They do not certify compliance with a standard and do not substitute for testing the real implementation.

## 2. Recording results so the checklist is auditable

### 2.1. Every item needs an outcome and evidence

A line claiming “tokens are one-time” without a test or enforcement location is merely an assertion. A line backed by a concurrent two-request test, database results, and post-commit reuse rejections is verifiable.

Each item should record at least check ID, scope, owner, result, secret-redacted evidence, and tested release or configuration version.

| Outcome | Meaning | How to use in decision-making |
|---|---|---|
| `PASS` | Evidence exists matching defined criteria | Applies only to the exact tested scope and version |
| `FAIL` | Behavior fails to meet criteria | Blocks flows whose mandatory security conditions are violated |
| `UNKNOWN` | Missing or insufficient evidence | Must never be interpreted as PASS |
| `NOT_APPLICABLE` | Mechanism or flow is outside release scope | Requires rationale and proof that path cannot be invoked |

For example, not shipping SMS recovery can legitimately mark an SMS-specific item not applicable. However, you cannot mark account-binding checks not applicable just because “tokens have enough randomness”. Randomness and subject binding solve two separate problems.

### 2.2. Sample checklist item

```yaml
checkId: REC-CONS-02
scope:
  environment: staging-equivalent
  flow: password-reset
  releaseRef: candidate-release
  configurationRef: candidate-policy-generation
owner: identity-backend
result: UNKNOWN
acceptanceCriterion: >-
  Two concurrent requests using the same proof cannot both commit
  a valid credential change.
evidenceRefs: []
blocking: true
```

This template holds no proofs, passwords, session cookies, or real recipient addresses. When attaching requests/responses, strip sensitive data across headers, bodies, query strings, screenshots, and traces.

### 2.3. Ownership by responsibility group

| Responsibility group | What must be proven |
|---|---|
| Identity backend | State machine, proof verification, transactions, authority grants and revocations |
| Security | Threat model, assurance levels, bypass paths, and incident handling |
| Platform/SRE | Secrets, runtime config, providers, observability, rollout, and recovery |
| QA and testers | End-to-end scenarios, negative cases, concurrency, and evidence |
| Support and product | Support workflows, notifications, usability, and valid continuation paths |

An item may involve multiple teams, yet one owner must remain accountable for closing it. Never treat “handed off to another team” as evidence that an item passed.

## 3. Locking scope and security invariants

### 3.1. Listing flows actually being released

- [ ] **REC-POL-01:** Clear inventory of flows: forgot password, lost MFA, lost passkey, lost device, suspected account takeover, and manual support if offered.
- [ ] **REC-POL-02:** For each flow, documented accepted evidence combinations, risk conditions, permitted actions, and post-completion states.
- [ ] **REC-POL-03:** Dedicated policies for privileged accounts or high-risk users if the product classifies them.
- [ ] **REC-POL-04:** Unsupported flows cannot be invoked via legacy endpoints, mobile APIs, support tools, or forgotten feature flags.

Appropriate evidence includes state-machine diagrams, policy matrices, and negative tests calling out-of-scope paths. A hidden UI button does not prove the backend stopped permitting the action.

If applying NIST SP 800-63B-4, align recovery requirements with IAL/AAL and the authenticators in use. That standard distinguishes recovery from routine authentication and describes differing evidence combinations by context; never assume a single email satisfies every assurance level. See [NIST: Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery).

### 3.2. Invariants that must hold across every path

The following conditions must appear in the design and tests of relevant flows:

1. Evidence is valid only for the right account, tenant, purpose, and permitted state.
2. Single-use evidence cannot produce two independent security outcomes against policy.
3. Credentials do not change unless verification conditions are met.
4. Authority to continue recovery never silently becomes full business access.
5. Expired, consumed, or revoked evidence is never re-accepted due to retries, rollbacks, or failovers.
6. Operational failures never automatically lower identity-proofing requirements.

A baseline state machine can be depicted as:

```mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> ProofPending
    ProofPending --> ProofVerified
    ProofPending --> Expired
    ProofPending --> Cancelled
    ProofVerified --> CompletionCommitted
    ProofVerified --> Expired
    CompletionCommitted --> SignInRequired
    CompletionCommitted --> EnrollmentRequired
    EnrollmentRequired --> SignInRequired: Enrollment requirements completed
    SignInRequired --> NormalAuthentication
    NormalAuthentication --> AuthorizedSession: Meets current auth policy
```

This is an illustrative model. If the system issues a session immediately post-recovery, include an explicit branch proving authentication requirements are satisfied rather than skipping that step just because credential changes committed.

## 4. Proof, token, and recovery code checklist

### 4.1. Issuance and binding

- [ ] **REC-PROOF-01:** Proof generation uses sufficient randomness and length for the proof type; never use timestamps, account IDs, or simulation generators for secrets.
- [ ] **REC-PROOF-02:** Server-side records bind proofs to account, tenant where applicable, purpose, expiration, state, and usage policy.
- [ ] **REC-PROOF-03:** Password-reset tokens cannot be used as login tokens, email-change tokens, or authority to disable MFA.
- [ ] **REC-PROOF-04:** Proof storage and verification do not expose secrets from databases, logs, or support tools; for short codes, threat models address offline guessing and matching protections.

Negative tests must swap each binding independently: proof from account A to B, tenant T1 to T2, purpose password-reset to MFA-reset, or old operation to new operation. Tests that only flip one character of a token fail to verify these bindings.

OWASP recommends reset tokens be unpredictable, bound to the user, stored securely, and invalidated after use. Checklists must turn those properties into concrete tests and storage constraints. See [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

### 4.2. Timing and reissuance policy

- [ ] **REC-PROOF-05:** Expiration rules are enforced server-side at use time; never rely solely on browser clocks or cleanup jobs.
- [ ] **REC-PROOF-06:** Explicit decision on resending challenges: whether old evidence stays valid or is superseded, and that decision is verified.
- [ ] **REC-PROOF-07:** Appropriate attempt limits for short codes and related verification steps; attempt counts and limits apply consistently across nodes.
- [ ] **REC-PROOF-08:** Consumed, cancelled, or superseded proofs are rejected in subsequent independent requests.

Do not confuse cache TTL with security validity. An entry remaining in cache does not mean it is unexpired; an evicted entry does not prove other copies were revoked.

Timing tests must cover right before and right at expiration boundaries, allowed system clock skew, delayed delivery workers, and request retries. Rules governing which timestamp applies must be explicit; never let each node decide differently.

## 5. Transaction, concurrency, and idempotency checklist

### 5.1. Verifying via commit outcomes

- [ ] **REC-CONS-01:** Transaction boundaries cover changes that must stay consistent, such as proof consumption, credential updates, and revocation states or security versions.
- [ ] **REC-CONS-02:** Two concurrent requests submitting the same proof cannot both commit conflicting changes against invariants.
- [ ] **REC-CONS-03:** Mid-flight rollbacks never leave a credential changed with the proof still reusable, or vice versa, outside explicitly designed policies.
- [ ] **REC-CONS-04:** Post-commit timeouts have safe retry handling; retries never reopen consumed proofs.

The following example illustrates only a conditional database claim:

```sql
UPDATE recovery_grant
SET state = 'CONSUMED',
    consumed_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = :grant_id
  AND account_id = :verified_account_id
  AND tenant_id = :verified_tenant_id
  AND purpose = :expected_purpose
  AND state = 'VERIFIED'
  AND expires_at > CURRENT_TIMESTAMP
  AND version = :expected_version;
```

The application must verify exactly one row was updated. Secret verification, policy evaluation, and bindings occurred earlier per contract; this SQL statement does not verify tokens itself. Where tenants may be absent or nullable, design predicates and schemas accordingly rather than copying the snippet verbatim and relying on null comparisons.

Credential updates and co-invariant changes must sit inside appropriate transactions. Across separate databases or state stores, establish explicit coordination models; a sequence of API calls is not atomic merely by sitting inside one Java method.

### 5.2. Retries do not mean repeating every side effect

- [ ] **REC-CONS-05:** Operation IDs and status-viewing permissions are transaction-bound rather than becoming public account-lookup APIs.
- [ ] **REC-CONS-06:** Critical side effects have durable intent persistence, retries, and deduplication matching system needs.
- [ ] **REC-CONS-07:** Stale events or jobs never regress newer account state.

When using an outbox, verify entries commit alongside business changes, dispatchers resume after restarts, and consumers handle redelivery. Writing an outbox row does not prove an email arrived or a session was revoked.

A useful test disconnects the client right after server commit and resends the identical request. Security state must remain accurate even though the user missed the first success response.

## 6. HTTP, browser, and trust-boundary checklist

### 6.1. URLs and data crossing multiple layers

- [ ] **REC-WEB-01:** Recovery links are built from configured public origins or trusted allowlists; never derive link origins from arbitrary Host or forwarded headers.
- [ ] **REC-WEB-02:** Places that may capture URLs, headers, and bodies have been audited: load balancers, reverse proxies, apps, APM, analytics, and support tools.
- [ ] **REC-WEB-03:** Pages holding proofs restrict leakage via referrers, caches, and third-party resources per design; sensitive responses carry appropriate cache headers.
- [ ] **REC-WEB-04:** Return URLs or redirect targets are constrained so recovery cannot become an open redirect or leak secrets to unintended origins.

Evidence must include checks outside the application tier. Keeping Java logs clean of tokens does not stop a proxy access log from recording full query strings.

For URLs containing tokens, define token lifetimes in browser history and transitions into a form or scoped continuation state. Never call a logged URL safe merely because the token is short-lived.

### 6.2. State-changing requests

- [ ] **REC-WEB-05:** Never change credentials or consume completion evidence on a single GET request that email scanners or link previews can trigger automatically.
- [ ] **REC-WEB-06:** Cookie-based browser flows enforce proper CSRF protection on state-changing operations; never treat `permitAll` as a reason to disable CSRF.
- [ ] **REC-WEB-07:** CORS, cookies, and sessions are tested exactly as the production frontend calls the API, including fetching fresh CSRF tokens when needed.
- [ ] **REC-WEB-08:** Operation-status endpoints never expose accounts, recovery addresses, or private data to callers holding only an ID.

Spring Security enforces CSRF on state-changing requests. When customizing security chains, endpoints, or frontend token transport, test actual configurations rather than assuming presence of the security dependency suffices. See [Spring Security: CSRF](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html).

Browser requests and bearer-token APIs follow different models. Checklists must identify the active mechanism and protect matching boundaries rather than toggling global settings solely to fix integration errors.

## 7. Anti-enumeration and anti-abuse checklist

- [ ] **REC-ABUSE-01:** Public responses starting recovery do not reveal account existence via content, status codes, redirects, or unintended rendering differences.
- [ ] **REC-ABUSE-02:** Execution paths are measured between existing and non-existing accounts; never add a fixed sleep and assume timing differences disappeared.
- [ ] **REC-ABUSE-03:** Rate limits exist across challenge issuance, resends, proof verification, and manual support at appropriate scopes.
- [ ] **REC-ABUSE-04:** Critical limits operate across multiple nodes and concurrent requests; never rely solely on in-memory variables in a single replica.
- [ ] **REC-ABUSE-05:** Attackers cannot easily lock out victims' accounts or flood notifications by repeating a victim's identifier.
- [ ] **REC-ABUSE-06:** Client IPs and proxy headers are trusted only per trusted-proxy configuration; attackers cannot pick rate-limit keys via headers.

Evidence must cover load testing across varied identifiers, varied sources, and legitimate users sharing IPs. A single CAPTCHA never substitutes for proof limits and automation defenses across remaining steps.

If a risk engine runs asynchronously, document its response latency and mandatory barriers on live requests. Never call an alert arriving after credentials already changed a pre-commit prevention control.

## 8. MFA, passkey, and scoped continuation checklist

### 8.1. Separating factor recovery from dropping factor requirements

- [ ] **REC-FACTOR-01:** Password reset never automatically disables MFA or treats a lost factor as satisfied.
- [ ] **REC-FACTOR-02:** Lost-MFA flows require recovery evidence evaluated against product risk; never rely solely on an existing session or easily found public info.
- [ ] **REC-FACTOR-03:** Post-recovery enrollment privileges allow registering or confirming factors strictly within the granted transaction; never unlock unrelated business authority.
- [ ] **REC-FACTOR-04:** Authenticators confirmed compromised are suspended or disabled at the corresponding authentication source per policy.

OWASP emphasizes that MFA reset mechanisms must restore user access without creating MFA-bypass paths. Implementations must be evaluated against the audience and application risk profile. See [OWASP: Resetting MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa).

### 8.2. Enrollment must be verified server-side

- [ ] **REC-FACTOR-05:** TOTP or new factors activate only after proof of possession per system protocol and policy.
- [ ] **REC-FACTOR-06:** For passkeys, the server verifies challenges, origins, RP IDs, authenticator properties, and required user verification; never trust frontend results merely for matching JSON shape.
- [ ] **REC-FACTOR-07:** New credentials bind strictly to the right account and tenant; enrollment grants cannot add credentials to another account.
- [ ] **REC-FACTOR-08:** Clear handling when users abandon enrollment, lose the new factor, or run two concurrent enrollments.

WebAuthn defines Relying Party procedures to verify public-key credential creation and use. Use maintained libraries and validate protocols accurately instead of trusting a browser “success” field. See [W3C Web Authentication](https://www.w3.org/TR/webauthn-3/).

The checklist does not require the server to obtain passkey private keys; this public-key authentication model never sends private keys to the application. Deleting a passkey on the server and revoking sessions authenticated with that passkey remain two separate scopes to verify.

## 9. Post-recovery SecurityContext, session, and token checklist

### 9.1. Distinguishing the current session from all old access

- [ ] **REC-SESS-01:** Explicit decision after each flow: re-authenticate, continue scoped enrollment, or issue a new session once policy is satisfied.
- [ ] **REC-SESS-02:** Cleanup properly clears holders, repositories, and sessions for the current request; subsequent requests never reload old authentication against policy.
- [ ] **REC-SESS-03:** If a branch creates a new session, authentication stems from a trusted source, session strategies run, and context persists via the configured mechanism.
- [ ] **REC-SESS-04:** Privileges and assurance levels of new sessions are never blindly copied from pre-recovery contexts.

With explicit-save patterns, setting a context in `SecurityContextHolder` does not guarantee persistence across requests. Conversely, clearing only the holder does not prove persisted state will not reload. See [Spring Security: Persisting Authentication](https://docs.spring.io/spring-security/reference/6.5/servlet/authentication/persistence.html).

For password resets, a baseline design ends recovery and requires normal sign-in. If the product has an exception creating an immediate session, test evidence must cover full MFA, risk policies, and session creation for that exception.

### 9.2. Revoking at every enforcement source

- [ ] **REC-SESS-05:** Sessions on other devices are rejected within the committed scope and deadline, not just the recovery browser's session.
- [ ] **REC-SESS-06:** Remember-me, refresh tokens, access tokens, and related API credentials have dedicated policies matching incident scope.
- [ ] **REC-SESS-07:** Unexpired JWTs follow real revocation policies at resource servers; never assume deleting an HTTP session invalidates JWTs.
- [ ] **REC-SESS-08:** SSO sessions at identity providers do not silently re-mint authority against recovery goals; credential sources and re-auth policies are defined.
- [ ] **REC-SESS-09:** Requests that loaded authentication prior to recovery cannot bypass barriers on sensitive actions after the guaranteed revocation point.

Strong evidence is an independent request using an old session or token being rejected at a protected resource—not just asserting a logout method was invoked. Session invalidation and lifecycle principles are covered in [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

If using `securityVersion` or epochs, document which components compare it to current state, maximum cache staleness, and behavior when state stores are unreachable. Having a field in the principal without an enforcement comparator achieves no revocation.

## 10. Provider, notification, and background-job checklist

### 10.1. Production sending capability

- [ ] **REC-PROV-01:** Provider account, region, endpoint, sender, scope, and quota match the release environment.
- [ ] **REC-PROV-02:** Credentials come from managed stores; runtime holds no unnecessary provider admin privileges.
- [ ] **REC-PROV-03:** Tested new credentials, rotation, consumer restarts, and old-credential revocation with documented evidence.
- [ ] **REC-PROV-04:** Auth errors, permission errors, quotas, timeouts, and delivery failures are classified; never retry arbitrary errors across every key.

Canaries must use synthetic accounts and controlled recipients. Never pick a random real user account to test-send links capable of changing credentials. An accepted provider response does not guarantee the user received the message.

### 10.2. Queues and callbacks

- [ ] **REC-PROV-05:** Jobs do not embed raw provider secrets; workers select permitted configs at processing time per design contract.
- [ ] **REC-PROV-06:** Workers verify challenge state and deadlines before sending; queue lag never extends proof lifetimes.
- [ ] **REC-PROV-07:** Timeouts with ambiguous send outcomes are reconciled or handled via idempotency matching provider contracts.
- [ ] **REC-PROV-08:** Callbacks are authenticated, bound to the right provider account, and tolerant of redelivery or out-of-order arrival.
- [ ] **REC-PROV-09:** Consumers never treat delivery callbacks as proof the user verified account ownership.

An SMS-delivered callback does not prove the recipient entered the right OTP. Callbacks from identity-verification services also apply strictly to their correlated operation and policy checks, never an arbitrary account in client payloads.

### 10.3. Security notifications

- [ ] **REC-NOTIFY-01:** Appropriate notifications fire when credentials or authentication factors change per product policy and applicable profile.
- [ ] **REC-NOTIFY-02:** Notifications go to established, still-trusted channels—not solely an address just modified in a risky transaction.
- [ ] **REC-NOTIFY-03:** Content contains no passwords or reusable secrets; includes instructions to report unauthorized recovery.
- [ ] **REC-NOTIFY-04:** Rate limits and deduplication prevent attackers from turning alerts into harassment tools.

## 11. Configuration, deployment, and data-recovery checklist

### 11.1. Live configuration and concurrent versions

- [ ] **REC-DEPLOY-01:** Production values for TTL, attempt limits, public origins, provider routes, and policy generations are verified—not just defaults in source code.
- [ ] **REC-DEPLOY-02:** Test endpoints, bypass codes, test accounts, and internal reset tools cannot bypass policies outside permitted scope.
- [ ] **REC-DEPLOY-03:** Migrations are compatible with application versions coexisting during rolling deployments.
- [ ] **REC-DEPLOY-04:** Fresh instances, workers scaling from zero, and standby environments load accurate current configs.

A migration adding `VERIFIED` or `CONSUMED` states must consider how old builds interpret them. If old binaries ignore new conditions, rolling back binaries can reopen defective paths even while the database migration stays applied.

Feature flags are also security configuration. Disabling a flow on web requires checking whether mobile, direct APIs, retry workers, and support tools can still drive the same state transitions.

### 11.2. Backups must never resurrect old privileges

- [ ] **REC-RESTORE-01:** Executed restore drills containing consumed proofs, revoked credentials, and old sessions to prove they cannot be re-accepted against policy.
- [ ] **REC-RESTORE-02:** Mechanism exists to reconcile or invalidate old evidence when restores roll back security state; never rely solely on a version table that also rolled back.
- [ ] **REC-RESTORE-03:** DR secrets and configs do not restore revoked or compromised provider credentials.
- [ ] **REC-RESTORE-04:** Post-restore, open traffic only after old-privilege blocking is enforced and verified.

For instance, a backup predates token T's consumption. Restoring the raw snapshot can return T to unused state. Plans may require reconciling against a trusted historical log or invalidating entire evidence classes via appropriate new issuance generations. Specific mechanisms must be pre-designed; bumping a counter from old data alone does not prove it exceeds every version ever issued.

Security recoverability differs from whether the database boots. Data RTO and RPO must be evaluated alongside impact on credentials, tokens, and revocation state.

## 12. Observability and incident-response checklist

### 12.1. Events and metrics must reflect real milestones

- [ ] **REC-OBS-01:** Distinguish requests received, challenges issued, proofs verified, changes committed, and access granted or revoked.
- [ ] **REC-OBS-02:** Correlation IDs, operation IDs, and event IDs have clear roles; client-supplied IDs never confer permission to view data.
- [ ] **REC-OBS-03:** Critical audits have durable storage and protection; in-memory application events are not treated as delivery guarantees across restarts.
- [ ] **REC-OBS-04:** Metrics avoid tokens, emails, account IDs, or raw URLs as high-cardinality labels.
- [ ] **REC-OBS-05:** Alerts exist for provider errors, rising proof rejections, over-age queues, revocation failures, and lost observability signals.

Never log passwords, recovery codes, intact session identifiers, or bearer tokens. Audit exception messages and serialized objects as well, not just direct log statements. See [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

### 12.2. Define metrics before choosing thresholds

A “recovery success rate” requires defined numerators, denominators, and observation windows. If the denominator includes bot traffic while the numerator counts eligible users, low rates do not necessarily indicate a deployment bug. Measuring only completed requests can produce healthy-looking percentages while masking masses of blocked users earlier in the funnel.

Track meaningful granular milestones, such as challenge-issuance-to-dispatch latency, provider acceptance rates by route, age of pending jobs, and time until old evidence fails after a recovery commit.

Rollout stop thresholds must tie to baselines and product requirements. A canary with zero traffic provides zero evidence of a zero error rate. Require sufficient sample sizes or synthetic probes for decision criteria.

### 12.3. Runbooks must work during dependency outages

- [ ] **REC-OPS-01:** On-call ownership, intake channels, and methods to pinpoint affected flows, tenants, or providers exist.
- [ ] **REC-OPS-02:** Capability to pause challenge issuance or completion by scope while preserving verification barriers.
- [ ] **REC-OPS-03:** Runbooks exist for exposed secrets, misdirected notifications, proof replays, and missed revocation deadlines.
- [ ] **REC-OPS-04:** Diagnostic tools never require pasting secrets into tickets, support chats, or incident reports.

Degraded modes must be explicit. Pausing SMS challenge issuance differs from dropping the SMS code requirement at completion. A fallback is valid only when the alternative method is policy-approved and already bound to the user.

## 13. Support and usability checklist

- [ ] **REC-SUPPORT-01:** Support cannot complete recovery solely from name, email, public info, or an unverified urgent request.
- [ ] **REC-SUPPORT-02:** Support privileges are scoped by role, target, and workflow; security changes are audited.
- [ ] **REC-SUPPORT-03:** Actions requiring extra checks or approvals per policy are system-enforced rather than merely written in SOP docs.
- [ ] **REC-SUPPORT-04:** Users receive clear notices on next steps, deadlines, and how to report unauthorized recovery without gaining out-of-policy privileges.
- [ ] **REC-SUPPORT-05:** Completion flows are tested on committed devices and accessibility tools, including errors, timeouts, and resuming after interruption.

Usability directly affects security. If UI prevents users from entering recovery codes or obscures incomplete enrollments, they will route through support constantly. Support workflows then become a primary recovery path requiring commensurate protection.

A billing record, new contact detail, or a caller knowing profile data does not produce the same assurance as established authenticators. If the product offers specialized recovery methods, evaluate and test them in policy rather than letting agents improvise per call.

## 14. Minimum end-to-end test suite

### 14.1. Standard scenario verifying old privileges

Run with synthetic accounts in controlled test scope:

1. Establish pre-recovery state: valid credentials, browser A session, and another access source if supported.
2. Prove both sources can access protected operations beforehand.
3. Initiate recovery and retrieve proof via the staged test channel.
4. Complete verification and execute changes per flow.
5. Verify committed state and replay the proof in a fresh request.
6. Send independent requests using old sessions, tokens, or credentials per revocation scope.
7. Complete enrollment or re-sign-in per policy, then verify new session privileges.
8. Inspect notifications, audits, and background tasks via secret-redacted metadata.

When using Spring Security test support, never inject fresh authentication into requests testing old sessions. Pre-populating a mock user can mask context-loading bugs or cause tests to fail for reasons unrelated to the session under test.

### 14.2. Matrix of negative and operational-failure scenarios

| Scenario | What to observe |
|---|---|
| Wrong proof | Credentials unchanged, no extra account details leaked |
| Expired proof | Rejected at use time even before cleanup runs |
| Used proof | No extra changes or privileges outside retry policy |
| Wrong account/tenant | Binding rejected, zero access to another subject's data |
| Two parallel completions | Invariants preserved and deterministic commit outcome |
| Resend then submit old proof | Matches chosen superseding or co-valid policy |
| Email scanner opens link | Does not automatically complete credential change |
| Invalid CSRF in cookie flow | Blocked by proper protection configuration |
| Incomplete MFA | Recovery privileges cannot reach full-auth resources |
| Provider timeout | Ambiguous outcome not treated as guaranteed failure for unbounded retries |
| Database rollback | Zero credential/proof states violating invariants |
| Cache or revocation store failure | Behavior maintains committed assurance levels |
| Another node receives old session | Enforcement rejects within committed scope and deadline |
| Redelivered or out-of-order events | Never regresses state or duplicates effects against policy |
| Restart and autoscale | Never reverts to banned configs or provider credentials |
| Old snapshot restore | Invalidated evidence and credentials do not revive against policy |

Do not require a single HTTP status code for all cases. Browsers may redirect to login while APIs return contract errors. The critical evidence is that protected actions cannot execute using old privileges or invalid proofs.

## 15. Go/no-go, canary, and rollback

### 15.1. Blocking gates before opening traffic

A flow should not ship with `FAIL` or `UNKNOWN` on mandatory checks for binding, proof verification, single-use semantics, state transitions, post-recovery privileges, or committed revocations.

Operational defects like a canary failing to reach targets also require explicit scope and gate decisions rather than marking PASS because code threw no exceptions. If evidence is lacking for one flow, keep that flow excluded via enforced controls and matching tests.

The sample decision below illustrates an ineligible release candidate:

```yaml
releaseDecision: BLOCKED
scope:
  flow: mfa-recovery
blockingChecks:
  - checkId: REC-CONS-02
    result: PASS
    evidenceRef: parallel-proof-test
  - checkId: REC-SESS-05
    result: FAIL
    evidenceRef: old-session-on-second-node-still-accepted
  - checkId: REC-PROV-08
    result: UNKNOWN
    evidenceRef: null
```

Never average PASS counts against takeover-enabling failures. A critical boundary defect cannot be offset by passing unrelated operational items.

### 15.2. Canaries must verify security outcomes too

Canary deployments have defined scope, sample sizes, observation windows, and stop thresholds. Beyond error rates, run synthetic tests for proof replay, scoped privileges, and old-session rejection when those behaviors are part of the change.

Keep security policy consistent between canary and general traffic. Never give canaries bypass codes or disabled MFA to ease traffic generation and treat those results as evidence for full production flows.

Reproducible builds, deployments, and verification tie canary outcomes directly to specific artifacts. Release principles are detailed in [Google SRE: Release Engineering](https://sre.google/sre-book/release-engineering/).

### 15.3. Rollbacks must never regress security state

Before rollout, know how old binaries read new schemas, which feature flags remain active, and which token formats remain accepted. Code rollback is never grounds to restore old password hashes, reopen consumed proofs, or accept revoked provider credentials.

If an incident involves verification bypasses or broken revocations, halt the affected flow per runbook and investigate committed changes. Never just roll back and declare all accounts safe: sessions or credentials minted during the defect window may still require remediation.

After expanding rollout, continue reconciling operational state against release commitments. “Deployment finished” and “production criteria observed” can be two different milestones.

## 16. Example: reading the checklist to reach a decision

A team prepares to ship a lost-MFA flow. Password reset is already live; the new flow allows using recovery codes to enroll a new factor and then sign in again.

Test results show: expired proofs and replays fail; two parallel completions commit only once; enrollment binds to the right account. However, an old session on a second node still accesses data because that node does not yet enforce security-version checks. Additionally, authentication for the new provider's callbacks has not been tested.

The right decision is holding the new flow closed to users. Fix and re-verify session enforcement across every node; complete callback evidence or isolate that integration out of scope using verified configuration. Never mark these items not applicable simply because tests succeeded on the first node.

To continue shipping other changes, narrow the scope genuinely: endpoints, workers, support tools, and flags for lost-MFA must remain unreachable to users. Then re-verify the remaining candidate under that narrowed scope.

After fixes, re-run affected tests and attach evidence tied to the new artifact/configuration. Never reuse results from a pre-fix candidate as though they tested the current binary.

## 17. Production readiness exit criteria

- [ ] Release scope and recovery policies are defined, including unsupported paths.
- [ ] Invariants for proofs, transactions, and access rights have evidence on the exact candidate.
- [ ] Password, MFA, passkey, and related support flows preserve committed verification boundaries.
- [ ] Old sessions, tokens, and authenticators are handled at true enforcement points with clear deadlines.
- [ ] Providers, queues, callbacks, secret rotation, and restarts are verified within scope.
- [ ] Audits, metrics, alerts, and runbooks detect and handle incidents without leaking secrets.
- [ ] Rollbacks and restores cannot reinstate invalidated evidence or privileges.
- [ ] Zero mandatory items remain FAIL/UNKNOWN; any not-applicable items have rationale and scope-restriction proof.
- [ ] Release decision records artifacts, policy generations, owners, and required evidence.

A production recovery checklist has value when every check mark maps to observed behavior and an enforced security boundary. A trustworthy recovery flow restores account control to legitimate users while preventing stale proofs, old sessions, deployment errors, or support paths from becoming an attacker's way back in.
