# Recovery Flow Test

## 1. Account Recovery Is Also a Path That Re-Establishes Account Control

A **recovery flow test** checks that legitimate users can regain access when losing authentication factors, while someone lacking sufficient evidence cannot use recovery flows to take over another user's account.

A system with strong multi-factor login can still be weakened if "forgot password" lets someone change the email and disable MFA using easily guessed info. Therefore, recovery testing checks more than whether an email was sent or a password changed. It must check who can be recovered, what evidence is accepted, and the account state afterward.

In this lesson, recovery means regaining control of an account or authentication factor, not database backups or disaster recovery. Scenarios, states, and schemas are examples for test design, not mandatory contracts for every IAM product.

## 2. Distinguishing Flows Before Setting Expectations

| Flow | Typical Initial State | Specific Conditions to Test |
|---|---|---|
| Change password while signed in | User has a session and meets re-authentication rules | Permission to change credential inside current session |
| Reset forgotten password | User cannot present current password | Permitted recovery evidence and target account |
| Recover or replace MFA | User lost one or more authenticators | Conditions to bind new factor and handle old factor |
| Unlock account | Account is restricted per policy | Who may unlock and whether unlocking alters credentials |
| Support-assisted recovery | Requires support agent or approval process | Support permissions, evidence, and decision trail |

A reset token allowing password reset must not automatically erase all MFA methods, change roles, or reactivate suspended accounts. Conversely, federated accounts lacking local passwords may require recovery at the source identity provider rather than an endpoint that invents a new local password on a relying app.

Before writing tests, define policies by account tier and risk level. Regular accounts, privileged accounts, and externally federated accounts may follow different flows. No single procedure fits every assurance level.

## 3. Safety Invariants to Maintain Throughout the Flow

### 3.1. Submitting a Request Does Not Prove Ownership

Anyone knowing a username or email can initiate recovery. That does not prove they control the account. The system must not change credentials, alter contact channels, or disable MFA simply upon receiving an initial request.

OWASP Forgot Password Cheat Sheet recommends making no account changes before a valid token is presented, alongside anti-enumeration and recovery-token protections. This grounds tests separating request initiation from executing changes. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

### 3.2. Evidence Must Bind to the Right Account and Purpose

Recovery tokens, backup codes, or approval outcomes must bind to the exact account, namespace, and permitted operation. An email verification code is not automatically equivalent to a password-reset proof. Evidence from tenant A must not change credentials for an identically named entity in tenant B.

If requests also send `userId`, `email`, or `tenantId`, the server must reconcile against the verified recovery context. Target accounts must never switch simply because a final-step field carries a different value.

### 3.3. Intermediate States Hold Limited Privileges Only

Once a user proves partial conditions, the system may create a scoped session to continue recovery. That session may perform only actions belonging to its approved purpose; never let it silently become a full login session or grant permission to alter arbitrary account settings.

Completion steps must not rely on client-declared flags like `verified=true`. Tests must verify that calling the final step directly, reordering steps, or injecting data from another recovery transaction cannot bypass server-verified conditions.

### 3.4. Completion Never Elevates Business Privileges

Recovering credentials must never grant new roles, switch tenants, or link the account to another identity. Administrative suspensions or restrictions must not clear outside policy. If a valid unlock accompanies the flow, define and test it as an explicitly permitted change.

## 4. State Model and Observation Points

A password reset flow can be modeled as:

```text
No request
    → request accepted
    → recovery evidence issued or pending verification
    → evidence verified, granting scoped recovery privilege only
    → new credential persisted per policy
    → single-use evidence consumed
    → related sessions handled and notification emitted per contract
    → user logs in via normal flow
```

These steps represent logical relationships, not a requirement that every component execute in a single transaction. However, credential updates and evidence-reuse states must coordinate so the same proof cannot produce two unauthorized updates.

Branches to test include expiration, wrong evidence, cancellation, attempt exhaustion, dependency failures, and account state changes mid-recovery. For example, a request started while active must not allow reactivating an account suspended before completion.

Email notifications often run asynchronously. Distinguish "credential updated while notification pending" from "credential unchanged." Notification failures must never cause UI or audits to misrepresent true security state or reopen proof reuse outside design.

## 5. Preparing Fixtures and Test Environment

### 5.1. Account Set Covering Clear Scenarios

A fixture set might include active account A, same-tenant account B, cross-tenant account, MFA-enabled account, disabled account, and external-IdP-only account.

For each account, know current valid credentials, registered recovery channels, existing authenticators, active sessions, and lifecycle state. Use synthetic test data isolated so cases do not corrupt each other's preconditions.

Test email or SMS channels must allow observing the exact recipient without sending to real users. A test mail sink can aid reading fixture proofs, but sink read access must never carry into operational environments or expose raw proofs in public reports.

### 5.2. Timing, Attempt Limits, and Asynchronous Work

Use a test clock or deterministic proof timestamps. Test before expiration boundaries, at the contract boundary, and past expiration, accounting for leeway if defined.

For single-use backup codes, prepare distinct fixtures for unused and used codes. For resends, lock down policy: whether old proofs remain valid or invalidate on new issuance, and how many concurrent requests may exist. Never assume every system shares the same rules.

For notification queues or session revocation, observe job status and final outcomes. Never insert fixed sleeps and hope processing finished; use meaningful completion conditions and bounded test deadlines.

## 6. Foundational Test Case Matrix

| Category | Input or Action | Results to Verify |
|---|---|---|
| Valid recovery | Right proof, right account, preconditions met, valid new credential | Updates only allowed credential/factor, preserving exact identity |
| Non-existent account | Recovery request with identifier absent from namespace | Follows anti-enumeration policy without creating unintended accounts |
| Invalid proof | Missing, malformed, tampered, or mismatched | Does not change credential or elevate recovery state |
| Expired proof | Completed past contract time limit | Rejected even if proof was once valid |
| Reuse | Resubmit completed single-use proof | Produces no second unauthorized credential update |
| Wrong account | Use A's proof with target field B | Leaves B's credentials, contacts, and MFA untouched |
| Wrong tenant or source | Proof from one namespace sent for entity in another | Does not cross identity boundaries |
| Wrong purpose | Use contact-verification code as password reset proof | Rejected outside issued purpose |
| Step skipping | Call completion endpoint before sufficient verification | Does not complete recovery via client-declared state |
| Resend | Issue new proof then try old and new proofs | Follows published validity policy |
| Concurrency | Two requests using same proof close together | Does not produce two contract-violating updates |
| Attempt limits | Repeated wrong entries or requests in fixture | Throttling and caps enforce per policy, preventing unbounded guesses |
| Restricted account | Complete recovery after account disabled or state changed | Does not clear restrictions outside allowed workflow |
| MFA | Reset password on account still requiring MFA | Does not erase or skip still-required factors |
| Dependency failure | Notification, proof store, or verifier fails | No weaker fallback or false completion state |

Include success cases in the matrix. If broken test config blocks all requests, negative cases might appear to pass while legitimate recovery does not work.

## 7. Checking Evidence, Delivery Channels, and Recovery Links

### 7.1. Proof Generation, Storage, and Verification

For random proofs or backup codes, verify generation and storage mechanisms align with design; unpredictability cannot be proven merely from a few random-looking strings. Config and code review must complement behavioral tests.

If JWTs serve as recovery tokens, a valid signature alone is insufficient: the system must also check purpose, account, lifetime, and single-use rules per contract. A JWT does not prevent replay solely by containing `exp` or `jti`.

Never log raw proofs into logs, traces, error reports, or broadly shared test artifacts. Proof stores must protect verification values appropriately per proof type; never apply careless uniform storage across short codes, random tokens, and authenticators.

### 7.2. Recipients Must Come from an Authorized Source

Verify recovery cannot redirect to arbitrary contact addresses injected by unauthenticated callers. If flows permit changing recovery channels, that action needs separate evidence and rules; never use the newly changed unverified channel to authorize changing itself.

For emailed links, check domain and scheme of generated URLs come from trusted configuration. Untrusted headers or parameters must not route proofs to unintended hosts. Post-recovery redirects must also stay bounded per design.

Pages handling proofs must be checked regarding referrer headers, third-party assets, analytics, and caching to prevent leaking proofs. Tests should inspect browsers plus proxy or error-reporter layers that might log URLs, not just the reset endpoint response.

### 7.3. Link Scanners and Page Opening

Emails may be pre-fetched by security scanners or browsers. Merely opening a recovery link should not accidentally change credentials or perform an account modification requiring explicit confirmation.

If the design exchanges a link token for a scoped recovery session upon opening, test token consumption, session permissions, and how legitimate users continue. Never assume every GET behaves identically; the goal is preventing prefetching or auto-opening from altering accounts or breaking recovery outside contract.

## 8. MFA Recovery and Support Flows Require Dedicated Tests

### 8.1. Password Reset Does Not Automatically Recover Every Authenticator

For MFA-enabled accounts, tests must confirm what a password-reset proof permits. If it allows only password changes, subsequent logins must still satisfy remaining mandatory factors. Never mark full recovery successful simply because the first factor changed.

OWASP MFA Cheat Sheet notes MFA bypass or reset paths can become attack vectors; recovery mechanisms must be evaluated in application context. Thus, a password-reset test does not replace tests for lost devices and enrolling new MFA factors. [OWASP Multifactor Authentication Cheat Sheet — Resetting MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa).

For single-use recovery codes, test another account's code, already-used codes, attempt limits, and post-success state. If generating a new code set invalidates the old set per policy, prove it via state and behavioral checks.

### 8.2. Binding New Factors and Handling Lost Factors

Once recovery prerequisites pass, verify new authenticators bind to the right account without exceeding scope or dropping unrelated protections. If an old factor is marked lost or compromised, check its usability per the corresponding revocation policy.

Do not impose a blanket expectation that recovery must always use the lost authenticator itself. Policy may permit recovery codes, remaining factors, or another suitable verification workflow. NIST SP 800-63B-4 distinguishes authenticator binding event management from recovery methods and their requirements; choose expectations matching the case and applicable assurance level. [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/).

### 8.3. Support Staff Must Not Exceed Scope

Helpdesk flows need tests for support roles, target accounts, tenants, and approval conditions. An agent may assist regular accounts yet be barred from resetting MFA for privileged admins or self-approving cases if policy forbids.

Name, department, or public profile info must not count as sufficient evidence merely because a caller matches profile fields. Process tests must confirm what evidence is accepted, who verifies it, and how decisions are recorded—not just whether an "Approve" button works.

## 9. Verifying Post-Completion or Post-Rejection State

### 9.1. Credentials and Accounts

After valid recovery, verify new credentials work through normal authentication flows and old credentials follow policy. For a new password, passing the first step does not prove full login if MFA remains required.

Also verify roles, tenants, linked identities, and non-recovery attributes stayed intact. For wrong-proof or wrong-target cases, confirm no credential or authenticator changes occurred on either the proof-owning account or the targeted account.

### 9.2. Existing Sessions and Tokens

Test plans must state policies on old sessions, refresh tokens, IdP sessions, and local sessions at relying apps. Never assume changing a password in one place instantly invalidates all ecosystem sessions.

If policy requires revocation, check each artifact type and enforcement deadline. If self-contained access tokens remain valid for a published window, distinguish that behavior from instant revocation; never mark pass simply because a "revoke sessions" flag was recorded at source.

A scoped recovery session must also never elevate into a session with higher authentication assurance than achieved evidence. Where applications require fresh login post-reset, test that no full login credentials issue outside that path.

### 9.3. Audit, Notifications, and Partial Failures

Audits should record transaction, target account, recovery type, outcome, and support agent if any—with enough context for investigation without raw proofs or credentials. Post-change notifications must route via designed channels without accidentally shifting to an unverified new address.

When services fail mid-flow, reconcile proof state, credential state, and follow-up jobs. Prevent cases where credentials updated yet the proof stays reusable for another out-of-policy credential write, or UI reports success while changes did not persist.

## 10. A Clearly Specified Replay Test Case

The example below illustrates content specification only, not a framework schema:

```yaml
testId: RECOVERY-SINGLE-USE-001
purpose: Single-use proof cannot cause a second password change
given:
  account: account-a
  accountState: ACTIVE
  recoveryPurpose: PASSWORD_RESET
  proofState: VALID_UNUSED
  passwordPolicy: SATISFIED
when:
  firstCompletion: Set test password P1 using valid proof
  repeatedCompletion: Reuse same proof to attempt setting password P2
then:
  firstCredentialUpdateCommitted: true
  secondCredentialUpdateCommitted: false
  currentPasswordMatches: P1
  passwordP2Accepted: false
  accountRolesUnchanged: true
  rawProofOrPasswordInAudit: false
```

If an endpoint supports idempotent retries, repeated requests may return the first operation's result per contract without executing a new update. Thus, `2xx` response counts are not the sole measure of single-use enforcement. What must be proven is that the proof permits no contract-violating new credential change.

For concurrent requests, verify commit outcomes and final credentials in a controlled fixture. Sequential double-execution alone does not prove concurrency protection works. Equally, avoid relying on accidental race runs lacking control or observation of critical timing.

## 11. Selecting Test Layers and Reporting Accurate Scope

Unit tests suit state transitions, lifetime checks, and proof conditions. Integration tests must exercise real validators, state stores, credential writers, and audits in the test environment. End-to-end tests add delivery channels, link opening, recovery UI, and post-recovery login.

Mocking the entire verification step to `true` only tests downstream handling of an assumed outcome; it does not prove proofs are verified properly. A mail stub likewise does not prove domain, template, and redirect configurations in real deployments are safe; include suitable integration or end-to-end cases.

Each case should report the contract tested, input state, time conditions, expected result, actual observation, and secret-scrubbed evidence. Distinguish pass, fail, not run, and not applicable. Changes to recovery, MFA, session, or identity-connector configs require regression runs on affected boundaries.

## 12. Check Your Understanding

**Does successfully sending a reset email prove the account is securely recovered?**

Not yet. Check the proof, target account, completion criteria, new credentials, and post-change session or MFA states.

**Can A's valid proof reset B's password if the body specifies `userId=B`?**

No. The target account must bind to the verified recovery transaction and evidence, never switching via arbitrary input.

**Does resetting a password mean dropping all MFA requirements?**

No. Evidence scope and MFA recovery procedures must follow separate policy definitions.

**Do two success responses when retrying the same proof always prove a reuse bug?**

Not necessarily if retries are handled idempotently. Check whether a second contract-violating credential change occurred or only the prior result was returned.

**What must a good recovery flow test demonstrate?**

Authorized holders with sufficient evidence can regain exact permitted access; invalid, expired, wrong-purpose, or wrong-account proofs cause no unauthorized changes. Completed flows preserve permissions, authenticator states, sessions, and audit trails per the defined contract.
