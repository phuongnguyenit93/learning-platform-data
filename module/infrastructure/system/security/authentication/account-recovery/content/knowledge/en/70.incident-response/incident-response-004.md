# Forced factor reset

## 1. What is forced factor reset?

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, forced factor reset is an incident response measure: the system or an authorized operator invalidates authenticator bindings that are no longer trusted and requires the user to go through an appropriate verification and re-enrollment process.

The goal is to cut access for anyone holding the factor or privileges issued from that factor, while creating a controlled recovery path for the account owner. Deleting a TOTP or passkey row in the database is only part of the task.

NIST describes invalidation as removing the binding between an authenticator and an account; guidance also requires timely handling of compromised authenticators and assessing the authenticity of revocation requests based on risk. [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/#invalidation).

In this lesson, "reset" does not mean setting `mfaEnabled=false` and letting the account continue operating normally with just a password. Whatever authentication level policy requires must still be enforced throughout the state transition.

State names, fields, and APIs below are illustrative models for learning design. They do not assert that a current system already has a corresponding admin feature or runbook, and are not instructions to perform a real reset on a specific account.

### 1.1. Distinguishing related operations

| Operation | Meaning | What it does not achieve automatically |
| --- | --- | --- |
| Suspend factor | Temporarily stop accepting factor per policy | Does not necessarily remove the binding completely |
| Revoke factor | No longer accept the revoked binding | Does not automatically delete old sessions |
| Require reenrollment | Require re-enrollment before granting corresponding privileges | Does not automatically prove caller identity |
| Revoke sessions | Revoke sessions/tokens within selected scope | Does not automatically disable factors that can still sign in anew |
| Rotate recovery codes | Issue new code generation, invalidate old generation per policy | Does not replace checking other exposed factors |
| Lock or restrict account | Restrict account privileges for containment | Not the same as completing account recovery |

Separating effects helps runbooks track what has been done, what remains pending, and what evidence suffices to restore privileges.

## 2. When to consider a forced reset?

Situations typically needing analysis include lost authentication devices, exposed TOTP seeds, unauthorized passkey binding registrations, compromised code-delivery channels, copied recovery codes, or support staff executing unauthorized factor replacements.

There are also incidents not starting from a factor: a stolen session can be used to enroll an attacker's factor. In that case, revoking only the victim's original factor misses the new authenticator the attacker added.

| Situation | Scope to investigate | Initial response direction to consider |
| --- | --- | --- |
| Lost a device holding authenticators | Bindings actually residing on the device | Revoke relevant bindings, evaluate sessions |
| Exposed TOTP seed | Seed copies and accounts using that seed | Revoke seed, generate new secret via protected flow |
| Unauthorized passkey registration | New credential, registration session, actor, and proof | Revoke unauthorized binding, review remaining privileges |
| Compromised SMS or email channel | Factors, recovery, and notices depending on channel | Do not use the compromised channel as sole evidence |
| Exposed recovery codes | Code generation, past uses, derived grants | Invalidate relevant codes and check subsequent effects |
| Admin/IdP account compromise | Accounts, factors, and admin sessions touched | Analyze broader scope beyond one user |
| Unverified factor-loss report | Reliability of report source and ongoing abuse risk | Containment per policy possible; do not yet grant new enrollment |

One does not need to wait for full root cause before taking an authorized containment measure. However, the reason for blocking a suspected compromised factor does not automatically become evidence allowing the caller to enroll a replacement factor.

### 2.1. Permission to report loss differs from permission to reclaim the account

Someone may report "my device was lost" through a limited channel. Policy may allow temporarily blocking the authenticator to reduce risk. That does not mean the reporter has met conditions to receive a recovery grant or change a phone number.

Separate the two decisions: the evidence level needed to reduce at-risk privileges, and the evidence level needed to grant new privileges. This separation supports rapid response while avoiding turning loss reports into an account takeover vector.

## 3. Defining scope with concrete data

A reset command must specify tenant, account, incident, affected bindings, and version conditions. Do not use a factor's display name as the sole identifier.

An illustrative plan:

```yaml
incidentRef: incident-test-004
operationId: reset-operation-test-001
tenantRef: tenant-test-a
subjectRef: account-test-001
expectedFactorVersion: 12
targetCredentialRefs:
  - credential-test-a
  - credential-test-b
requiredAccountGate: ENROLLMENT_REQUIRED
sessionPolicyRef: incident-session-policy-v1
recoveryMaterialPolicyRef: invalidate-affected-generations-v1
reasonCode: SUSPECTED_AUTHENTICATOR_COMPROMISE
```

The plan contains no seeds, raw tokens, passwords, recovery codes, or private keys. References must be looked up from controlled sources and bound to the right tenant.

### 3.1. Snapshots do not replace continuous containment

A credential list captured at time `t0` can miss a credential the attacker adds at `t1`. Thus one must account for new factor enrollments during handling.

It may be necessary to block enrollment outside the response flow, apply an account security generation, or check version at commit. If a snapshot is stale, the system should require re-evaluation rather than silently applying the plan to a different set of factors.

Conversely, a worker retrying a "delete all current factors" command at `t2` could delete a new factor legitimately enrolled by the account owner. Scope must be frozen or interpreted via explicit generations and conditions, never shifting dynamically with retry timing.

### 3.2. Do not reset everything by default

If only one binding is identified as at risk and an independent trusted authenticator remains, policy may keep that path for recovery. If a sync platform or control plane was compromised, scope may be broader.

Decisions depend on the attack path and real dependencies. "The user still has one factor" is insufficient if that factor lives on the same controlled device or depends on the same compromised sync account.

For privileged accounts, workloads, or emergency access, a separate fitting policy is required. Do not mechanically apply self-service customer flows to every principal type.

## 4. Execution authority and preventing support abuse

Factor reset is an operation capable of transferring account control. Permissions to view tickets, view customer profiles, and revoke/enroll factors must be distinct.

An operator needs permissions matching the right tenant, effect type, and risk level. Operator accounts, workstations, and approval factors must also lie outside the compromise scope being handled, or have defined alternative mechanisms.

OWASP recommends treating factor changes as high-risk actions, not relying solely on an active session, and notifying when factors change. When a trusted factor remains, appropriate re-authentication is an important part of control. [OWASP Multifactor Authentication Cheat Sheet — Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

If no trusted factor remains, transition to a recovery/identity verification path designed for that situation. Do not force the user to reuse a factor known to be exposed just to satisfy a "reauthentication" step.

### 4.1. Approval by effect type

Policy may require independent approvers for privileged accounts, mass actions, or high-risk overrides. This is an organizational control choice, not a claim that every reset defaults to two people.

What must be clear is who holds emergency containment authority, who permits re-enrollment, who restores full privileges, and what conditions invalidate an approval.

An approval should bind to incident, subject, scope, operation, and version/policy. If scope shifts from one factor to an entire tenant, the old approval must not automatically expand with it.

### 4.2. Evidence easily misused

Job titles, claims of urgency, a new email provided by the caller, or knowing public info about the victim are insufficient by default to receive reset authority.

An old session is not guaranteed to remain trustworthy; conversely, a risk signal like a new IP does not by itself prove account takeover. Separate facts, hypotheses, and policy decisions in the incident record.

When a support account is suspected compromised, do not let that same support session approve new enrollments. The response path needs an independent root of trust appropriate to the system.

## 5. Preserving evidence and planning impact

Collect the minimum data needed to understand scope: factor inventory, enrollment timestamps, actors, linked sessions, recovery channel change history, policy decisions, and anomalous uses.

Do not delay necessary containment merely to gather a perfect log bundle. One can record a minimal snapshot, execute the block, and continue investigating with known timestamps and states.

| Data group | Content to include | Content to avoid logging directly |
| --- | --- | --- |
| Incident | ID, owner, reason code, hypotheses, and confidence | User authentication secrets |
| Actor | Acting principal, permission scope, approval reference | Admin cookies or access tokens |
| Subject | Tenant/account reference, account type | Personal profile details unnecessary for the task |
| Factor | Credential reference, type, version, before/after state | TOTP seeds, private keys, recovery codes |
| Session | Reference, auth epoch, scope requiring revocation | Session cookies, plaintext refresh tokens |
| Operation | Idempotency key, scope fingerprint, outcome | Full dumped secret payloads |
| Timeline | Request, commit, propagation, and verification timestamps | Timestamps lacking timezone or source |

If details must be stored for investigation, place them in an evidence store with clear access controls and lifecycle. An ordinary support comment is not a place to store seeds or tokens to "restore later if mistaken."

Record hashes help reconcile changes but do not prove the data source is truthful. One must know who collected it, from where, when, and what observation gaps exist.

## 6. State model without creating an MFA gap

Separate response operation state from account privilege state.

```text
Operation:
PLANNED -> AUTHORIZED -> LOCAL_CONTAINMENT_COMMITTED
         -> PROPAGATION_PENDING -> CONTAINMENT_VERIFIED
         -> REENROLLMENT_TRACKED -> CLOSED

Account access:
NORMAL -> RESTRICTED / ENROLLMENT_REQUIRED
       -> RECOVERY_AUTHORIZED
       -> NEW_FACTOR_PROVEN
       -> NORMAL
```

State names are illustrative. Not every execution is strictly sequential: investigation may continue while containment is active, and an operation may stop due to insufficient evidence.

### 6.1. Gates must be enforced server-side

After revoking the last factor, the system must not infer "no MFA left so password alone suffices." The account still carries the corresponding authentication requirement and transitions into a restricted state.

Gates must apply at login, token issuance, and appropriate sensitive APIs. A frontend "please set up MFA again" banner does not prevent callers from directly invoking APIs to transfer funds, change email, or add admins.

If issuing a session strictly for recovery/enrollment, that session's privileges must be explicitly restricted: no inheriting full account privileges, no arbitrary channel changes, no API key creation, and no using it as evidence for another out-of-scope recovery.

### 6.2. Do not declare completion while unrevoked privileges remain

The local database may already mark a factor `REVOKED` while caches, IdPs, or resource servers have not received the change. Operations should distinguish local commit from propagation and verification.

If a dependency has not yet enforced revocation, keep status as having pending work and apply appropriate restrictions. Do not change the label to "fully safe" just because a job was pushed to a queue.

Containment closure criteria must tie to concrete requirements: which factors are rejected, which sessions no longer have access, which grants are blocked, and which paths remain under observation.

## 7. Revoking factors and blocking at-risk privileges

An internal transaction model may include:

```text
BEGIN
  Verify operation/approval is still valid and scope unchanged
  Check tenant, subject, and expected factor/security version
  Mark target bindings revoked
  Set account gate per policy
  Update security generation if design uses it
  Invalidate recovery/enrollment grants within affected scope
  Write session revocation intent and notification to outbox
  Write operation audit/outcome
COMMIT

Execute external effects and verify results per target
```

This is pseudocode, not a transaction spanning all systems. Databases, session services, and external IdPs may have separate commit boundaries.

### 7.1. Blocking new login paths

Every verifier accepting target factors must read revocation state or receive invalidation mechanisms per design. Simply hiding the factor from the management screen does not stop assertions or OTPs from being sent directly.

A login session could be between verification and session issuance when a reset occurs. Version or authorization checks must happen at the appropriate commit/issuance point so outcomes from old factors cannot cross the revocation time.

For caches, understand TTLs, invalidation events, and behavior when events are lost. If immediate blocking is required yet verifiers rely on stale caches for minutes, that is a design gap to fix, not just a progress-display issue.

### 7.2. Blocking old recovery privileges

Recovery tokens, enrollment tickets, remembered-device tokens, or pending approvals may have been issued based on old state. Evaluate whether they fall within the compromise scope.

An unexpired single-use token may still be unusable after a forced reset if the operation invalidated that privilege generation. Validators must check current state/generation, not just signature and expiry.

Do not assume every token across an entire tenant needs deletion. Revocation scope should suffice to block the attack path, be verifiable, and avoid broad side effects outside the decision.

## 8. Handling each factor type

| Type | Effects to consider | Common misconception |
| --- | --- | --- |
| TOTP/HOTP | Revoke old binding/secret, prepare new secret via enrollment | Renaming the device label does not invalidate an exposed seed |
| WebAuthn/passkey | Stop accepting target credential binding at RP | Does not mean all copies on devices or sync platforms were deleted |
| Push authenticator | Revoke device registration and corresponding approval rights | Disabling notifications does not necessarily revoke device binding |
| SMS/voice factor | Block affected channel binding, verify alternative path | Sending new codes to a compromised number does not fix compromise |
| Email-based recovery | Evaluate recovery channel and derived proofs | Changing app password does not protect the mailbox itself |
| Recovery codes | Invalidate relevant generation, issue new set post-verification | New codes must not be issued to a suspected compromised session |
| Certificate/device credential | Revoke binding and handle related trust mechanisms | Deleting only the app record may not affect all verifiers |
| Password | Evaluate exposure separately and require change per incident | Resetting MFA does not change passwords or block old sessions |

### 8.1. Passkeys and credential scope

A passkey can have multiple synced copies sharing the same credential. If the RP stops accepting that credential binding, assertions using the revoked binding must be rejected regardless of which copy generated them.

This is server-side blocking, not a guarantee of remote device wipe. For incidents affecting a sync platform, investigate related credentials and accounts rather than relying only on one displayed device name.

Do not use signature counters or device model names as sole evidence to decide whether a binding is clean. Those signals have limitations and must be interpreted according to authenticator type and policy.

### 8.2. TOTP and re-enrollment

After an old seed is exposed, a new secret is needed if the user continues using TOTP. Extending timeouts, renaming the factor, or requiring another code from the same seed does not restore secrecy.

The new secret must be delivered and verified inside an appropriately protected enrollment flow. QR codes containing seeds must never be written into tickets, logs, support screenshots, or incident notices.

If new enrollment is interrupted, pending state must not automatically become `ACTIVE`. The flow must expire and clean up per policy without losing the record of the old revoked factor.

## 9. Sessions, refresh tokens, and authentication bindings

Factors are one privilege-creation path; sessions and tokens are privileges that may have been issued earlier. Revoking a factor does not make those privileges vanish automatically.

Inventory by type: application session cookies, refresh-token families, access tokens, remembered-device tokens, IdP sessions, and relying party sessions. For API keys or workload privileges created during the compromise window, evaluate separately per incident; do not default to treating them as "MFA sessions."

### 9.1. Self-contained tokens and revocation delay

If resource servers only check signature and expiry of a self-contained access token, changing factor state in the database does not automatically cause that token to be rejected. State checks, epoch/version, denylists, gateway containment, or other measures fitting system requirements are needed.

A short TTL bounds how long a token remains usable, but does not equal immediate revocation. When describing containment, publish and test the remaining risk window per policy rather than conflating the two concepts.

RFC 7009 describes OAuth token revocation and notes propagation delay. A 200 response can also be returned when a token is already invalid; thus a successful response does not prove all related tokens/sessions at all targets are blocked. [RFC 7009 — Token Revocation and Revocation Response](https://www.rfc-editor.org/rfc/rfc7009.html#section-2).

Do not rotate a shared signing key just to revoke one account unless that is confirmed as the necessary scope. Key rotation can impact many principals and does not replace understanding which tokens verifiers currently accept.

### 9.2. Scoping by generation or cutoff

A revocation event may target sessions prior to a specific security generation or incident milestone. Scope must remain stable across retries and late callbacks.

If a new session in a later generation already exists after legitimate recovery, redelivery of an old operation must not automatically revoke the new scope outside policy. Conversely, if policy requires keeping the entire account isolated until the incident owner authorizes release, new sessions must also obey that gate.

Do not use an infinitely repeatable "log out all current" action without knowing who each run affects. Designs must specify whether the target is a set of issued privileges, everything before a generation, or the entire account until reopened.

### 9.3. Federation and target systems

Resetting a factor at the IdP may not close application cookies; closing application cookies may not invalidate the IdP session. A subsequent SSO redirect can re-issue privileges if the IdP still views the old session as valid.

Track each target with distinct states: requested, applied, verified, or unknown. Verify via denied behavior where privileges are used whenever possible, not just logs saying "logout command sent."

If using claims like `acr`, `amr`, or authentication time, do not preserve old assurance levels in new tokens merely because the user reached the enrollment page. Those claims must reflect the authentication the system actually verified.

## 10. Re-verifying identity and issuing limited enrollment privileges

After containment, the next question is who is authorized to enroll a replacement factor. The answer must rely on still-trusted evidence or a designed account recovery process.

Possibilities may include a still-valid independent authenticator, uncompromised recovery codes, pre-established recovery channels, or appropriate identity verification/support processes. There is no universal evidence list safe for every product.

Do not assume knowing the password is always sufficient. Incidents can involve password phishing, session theft, or recovery channel compromise; proof requirements must account for exactly what was affected.

### 10.1. Bootstrap grant for factor enrollment

If issuing a temporary privilege to complete enrollment, the grant should bind to subject, tenant, incident/reset operation, security generation, purpose, and expiration.

Conceptual privilege example:

```text
purpose: FACTOR_ENROLLMENT
subject: account-test-001
tenant: tenant-test-a
resetOperation: reset-operation-test-001
securityGeneration: G-new
allowedActions:
  - begin-approved-factor-enrollment
  - prove-possession-for-pending-factor
expiresAt: policy-defined deadline
usage: single-use per enrollment contract
```

This grant must not become full access, arbitrary contact-change privilege, API key creation, or factor reset for another account. Reaching the enrollment flow does not mean completing authentication at the policy-required level.

If the grant is reused after enrollment completes or after a newer reset, the system must reject it by lifecycle and generation. Checking only signature and expiry is insufficient if the grant was revoked.

### 10.2. Proving the new factor

For TOTP, a code from the new secret must be verified before accepting active status per policy. For WebAuthn, use registration/verification matching the system's RP, challenge, origin, and user verification requirements.

Do not lower standards because this is an "emergency" flow. For example, a system requiring specific authenticator characteristics must check those exact characteristics rather than accepting any successful registration.

Clarify at which step the account gate is lifted. If merely starting enrollment without proving the new factor lifts the restriction, a caller could exit the flow with an unusable factor or an attacker's factor.

### 10.3. Restoring privileges from an appropriate new session

After the new factor is accepted, a fresh authentication step and new token/session may be required per policy. Do not upgrade all old account sessions simply by flipping account state back to `NORMAL`.

For an old session that may have been stolen, letting that session regain privileges defeats containment. New privileges must bind to recognized authentication conditions and generations.

Do not send raw seeds, recovery codes, or bootstrap grants over a channel known to be compromised. Choosing the privilege delivery path is part of recovery design, not a UI detail.

## 11. Race conditions, retries, and idempotency

Forced reset can run concurrently with login, enrollment, recovery completion, or another reset. These situations must be handled with trustworthy state conditions, not just a frontend flag.

| Race | Risk | Condition needing protection |
| --- | --- | --- |
| Login verifies old factor then reset commits | Session issued from revoked factor | Check generation/state at privilege issuance point |
| Enrollment starts before reset, finishes after | New factor bound with old grant | Bind grant and account generation at commit |
| Two reset operations act together | Deletes new scope or increments epoch wrongly | Idempotency, versioning, and concrete scope |
| Worker retries after user re-enrolled | Revokes valid new factor too | Do not reinterpret old scope as "all current factors" |
| Session revocation event arrives late | Affects beyond approved cutoff | Fencing or frozen revocation scope |
| Proof approved then revoked | Grants enrollment from invalid proof | Check validity at policy-required points |

### 11.1. Stable operation ID

A technical retry must keep operation identity and scope fingerprint. Same operation ID with changed tenant, subject, or credential list must be handled as a conflict per contract, never silently adopting new data.

A conceptual handling flow:

```text
Authenticate actor and permission to view/execute operation
  -> if operation already has durable outcome:
       reconcile scope/fingerprint, return known appropriate state
  -> if no outcome yet:
       check approval, expected version, and current conditions
       commit allowed effect once
  -> track propagation at targets outside transaction
```

Do not check expected version in a way that causes every retry of a succeeded operation to be interpreted as a brand-new reset. Still, permission to return outcomes to callers must be controlled to prevent account info leaks.

### 11.2. Unknown outcomes are not guaranteed failures

If a client times out after the server committed a reset, automatically executing a new reset with dynamic scope can cause extra effects. A lookup/reconcile path using operation reference and authoritative source data is needed.

For external dependencies, record unknown status when unconfirmed. A retried job is not proof revocation failed; a successful HTTP response also must be understood per endpoint contract.

### 11.3. Old events and backup restores

Event replays, dead-letter queue retries, or database restores can bring back an old reset command. Operation records, versions/generations, and terminal states must prevent reviving privileges or revoking the wrong scope.

If a backup restores revoked bindings back to active state, the restore mechanism must retain or reapply revocation decisions per runbook. Never treat data rollback as harmless in authenticator management.

## 12. Phased practical runbook

The following runbook is a learning framework to map onto concrete systems; all account, scope, and authority values must come from a defined incident.

### 12.1. Confirmation and containment

1. Record incident reference, owner, and initial facts; distinguish suspected from confirmed.
2. Authenticate report source, check containment authority, and identify tenant/subject.
3. Inventory factors, sessions, recovery material, and suspicious changes.
4. Select revocation scope with version/generation conditions.
5. Apply required gates or blocks to stop further privilege issuance.
6. Commit binding revocation and related effect intents per design.
7. Measure propagation and verify old factors/privileges are rejected within scope.

Not every system must finish a complete inventory before urgent containment. If blocking early is necessary, record what remains unknown and continue scoping afterward.

### 12.2. Controlled recovery

1. Identify remaining appropriate roots of trust to prove account owner.
2. Check recovery/identity verification conditions commensurate with risk.
3. Issue limited enrollment privilege if flow requires, with clear binding and lifecycle.
4. Enroll and prove new factor; handle related recovery codes.
5. Issue new authentication/session when policy permits.
6. Verify old privileges stay blocked and sensitive APIs enforce gates properly.
7. Notify, accept disputes, and continue monitoring per incident.

### 12.3. Completion and learning from the incident

Record per-target outcomes: factor revoked, session revoked, grant invalidated, enrollment completed, notification recorded, and exceptions under watch.

Do not close an incident just because the user could log back in. If a suspected compromised session still accesses resource servers or an attacker's factor remains active, protection goals have not been met.

Afterward, review root causes: support overrides, exposed sessions, enrollment lacking step-up, weak recovery channels, or inconsistent revocation checks. Fix the privilege-granting path causing the incident instead of merely repeating resets on every alert.

### 12.4. Mass impact

If resetting many accounts, a scope manifest, policy version, per-subject idempotency, and per-account results are required. Verify counts, tenants, and selection criteria before executing.

Small batches and progress checks can be used if urgency permits. Do not treat success on a few accounts as proof all accounts are contained, and do not let an error cause the job to auto-expand scope.

Missing dependencies or exception accounts must be reported with true status. Pending portions must not be folded into completed counts.

## 13. Notifications and dispute handling

Notifications help account owners detect changes they did not request. NIST describes independent notifications for events like binding and account recovery to aid fraud detection. [NIST SP 800-63B-4 — Account Notifications](https://pages.nist.gov/800-63-4/sp800-63b/events/#account-notifications).

Content should state change type, timestamp, how to enter the app via a trusted path, and how to report disagreement. Never send passwords, TOTP seeds, private keys, or recovery codes in incident notifications.

An illustrative message template:

```text
An authentication method on your account has been disabled to protect your account.
You may be required to re-verify your identity and enroll a new method.

If you do not recognize this event, open the application from your usual address
and contact the support channel published inside the application.
```

Do not rely solely on a contact changed in the same sensitive transaction. Notification channels must be chosen from trusted data and policy; if an old channel is compromised, consider independent paths and content appropriate to leak scope.

### 13.1. Disputes do not automatically restore old factors

A "this wasn't me" button can trigger additional containment or investigation per policy. Clicking a notification link should not by default re-enable an authenticator determined to be exposed.

If suspension and policy-governed restoration exist, that process must apply proper conditions. For bindings revoked due to compromise, only another authorized action with appropriate evidence decides next steps; never undo by restoring old seeds from logs.

Failed notification delivery is an issue to track, but does not automatically invalidate committed containment decisions. Runbooks must distinguish privilege protection state from delivery state and user contactability.

## 14. Java contract test template

The snippet below illustrates JUnit 5 for a policy fixture: a suspected compromised factor is revoked, old in-scope privileges are revoked, and the account is restricted until valid enrollment completes. Interfaces need adapters to a real system; this is not yet a standalone runnable test.

```java
import java.time.Duration;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

abstract class ForcedFactorResetContract {
    record SubjectRef(String tenant, String account) {}
    record FactorRef(String value) {}
    record SessionRef(String value) {}
    record OperationRef(String value) {}
    record EnrollmentRef(String value) {}

    interface Harness extends AutoCloseable {
        SubjectRef isolatedSubject();
        FactorRef enrolledTestFactor(SubjectRef subject);
        SessionRef sessionFromOldSecurityGeneration(SubjectRef subject);

        OperationRef executeApprovedReset(SubjectRef subject, FactorRef factor);
        void awaitContainmentVerified(OperationRef operation, Duration deadline);

        // Generate real proof from old factor test data, not fake invalid proof.
        boolean oldFactorCanAuthenticate(SubjectRef subject, FactorRef factor);
        boolean oldSessionCanUseSensitiveApi(SessionRef session);
        boolean passwordOnlyCanUseSensitiveApi(SubjectRef subject);

        // Go through proof process approved by policy fixture.
        EnrollmentRef beginWithApprovedIndependentRecoveryProof(
                SubjectRef subject, OperationRef operation);

        boolean enrollmentGrantCanUseSensitiveApi(EnrollmentRef enrollment);
        FactorRef registerAndProveNewFactor(EnrollmentRef enrollment);
        boolean freshAuthenticationCanUseSensitiveApi(
                SubjectRef subject, FactorRef factor);

        @Override
        void close();
    }

    protected abstract Harness newHarness();

    @Test
    void revokedFactorDoesNotCreateAPasswordOnlyAccessGap() {
        try (Harness h = newHarness()) {
            SubjectRef subject = h.isolatedSubject();
            FactorRef oldFactor = h.enrolledTestFactor(subject);
            SessionRef oldSession = h.sessionFromOldSecurityGeneration(subject);

            OperationRef operation = h.executeApprovedReset(subject, oldFactor);
            h.awaitContainmentVerified(operation, Duration.ofSeconds(10));

            assertFalse(h.oldFactorCanAuthenticate(subject, oldFactor));
            assertFalse(h.oldSessionCanUseSensitiveApi(oldSession));
            assertFalse(h.passwordOnlyCanUseSensitiveApi(subject));

            EnrollmentRef enrollment =
                    h.beginWithApprovedIndependentRecoveryProof(subject, operation);
            assertFalse(h.enrollmentGrantCanUseSensitiveApi(enrollment));

            FactorRef newFactor = h.registerAndProveNewFactor(enrollment);
            assertTrue(h.freshAuthenticationCanUseSensitiveApi(subject, newFactor));
            assertFalse(h.oldFactorCanAuthenticate(subject, oldFactor));
            assertFalse(h.oldSessionCanUseSensitiveApi(oldSession));
        }
    }
}
```

Fixtures must use synthetic factors/sessions that were valid before reset and call the actual verifiers/resource servers under evaluation. If the old factor proof was already cryptographically invalid, rejection does not prove revocation works.

To avoid false positives from infrastructure errors, the harness must distinguish "rejected by policy" from timeouts or unavailable dependencies. An unanswered request is not proof a session was properly revoked.

`beginWithApprovedIndependentRecoveryProof` must traverse the test environment's proof mechanism; do not simply set a verified flag and conclude the verification flow is safe. Separate tests must check proof source, expiry, replay, and grant scope.

## 15. Verification matrix and completion criteria

| ID | Situation | Required evidence |
| --- | --- | --- |
| FFR-01 | Target factor revoked | Valid proof of old factor rejected at verifier |
| FFR-02 | Last factor revoked | Account does not fall back to full password-only access |
| FFR-03 | Old sessions/refresh privileges in scope | Rejected at the actual privilege usage points |
| FFR-04 | Resource server still holds old cache | Propagation and risk window within commitment |
| FFR-05 | Login in flight when reset commits | No session issued from old factor state outside policy |
| FFR-06 | Enrollment grant issued before reset | New factor cannot be bound using invalidated grant |
| FFR-07 | Restricted enrollment grant | Cannot call sensitive APIs or switch subject/tenant |
| FFR-08 | New enrollment has not proven possession | Account gate is not lifted prematurely |
| FFR-09 | Retry of same operation | No re-effect outside scope; valid new factor not deleted |
| FFR-10 | Same operation ID, different scope payload | Conflict handled explicitly; no expanded impact |
| FFR-11 | Worker timeout after commit | Outcome reconciles; does not run new reset unconditionally |
| FFR-12 | Late session revocation callback/event | Preserves generation/cutoff scope per policy |
| FFR-13 | Affected old recovery codes/tokens | Cannot grant privileges in invalidated generation |
| FFR-14 | Support actor lacks permission or wrong tenant | Cannot reset or issue unauthorized enrollment |
| FFR-15 | Approval expired or scope changed | Old approval unusable outside conditions |
| FFR-16 | Provider/IdP revocation fails | Pending/unknown status and proper containment |
| FFR-17 | Notification fails or is disputed | Does not revive compromised factor |
| FFR-18 | Restore/replay of old operation | Does not reopen old bindings/privileges or affect wrong scope |
| FFR-19 | Out-of-scope account | Factors/sessions not revoked outside manifest |
| FFR-20 | New enrollment and authentication complete | Privilege and assurance levels match policy; old privileges stay blocked |

"Local transaction completed" and "response completed" can be two different milestones. Incident checklists must indicate which milestone was reached, which evidence confirms it, and what remains unverified.

A learning report might record:

```text
INCIDENT: incident-test-004
OPERATION: reset-operation-test-001
SCOPE: one tenant/account, explicit credential references
LOCAL_COMMIT: report actual outcome
FACTOR_INVALIDATION: report verifier observations
SESSION_CONTAINMENT: report target-by-target result
OLD_RECOVERY_MATERIAL: report affected generations
REENROLLMENT: pending / completed under approved proof
NOTIFICATION: intent and delivery tracked separately
OUTSTANDING_ITEMS: record pending and unknown results
CLOSURE: decide from actual evidence and policy
```

Do not fill in `PASS` from a template when just writing documentation or running one unit test. An admin API returning 200, a revoked record, or one successful new login cannot substitute for complete evidence.

## 16. Common mistakes and exercises

### 16.1. Mistakes to recognize

- Deleting the last factor and removing the account's MFA requirement.
- Revoking factors while leaving refresh tokens or suspected compromised sessions active.
- Using an existing session as sole proof authorizing factor replacement.
- Sending enrollment grants to a caller-supplied channel or a compromised channel.
- Resetting all current credentials on every worker retry.
- Treating RP passkey revocation as guaranteed key deletion from every device.
- Re-enabling a compromised seed/factor for a "quick rollback."
- Closing an incident once the user can log back in without checking attacker privileges.
- Conflating notification delivery errors with containment failures or vice versa.
- Restoring databases without preserving required revocation decisions.

### 16.2. Scenario exercises

**Scenario A — Stolen session.** An attacker uses a valid session to add a passkey, then the victim reports losing their phone. Identify the inventory to inspect, which factors may be affected, and why deleting only TOTP on the phone does not adequately resolve the incident.

**Scenario B — Lost reset response.** Admin API committed, but the client timed out. The operator clicks again after the user enrolled a new factor. Design operation identity and scope so retries do not delete the new factor outside the initial decision.

**Scenario C — JWT still valid.** The factor binding is revoked in the database, but a resource server only checks signature/expiry. Describe evidence showing containment has a gap and design choices matching revocation timing requirements.

**Scenario D — No independent factor left.** The user lost both passkey and TOTP residing on the same controlled device. Describe a policy-acceptable recovery path, privileges of the enrollment session, and conditions for issuing a new session.

**Scenario E — Mistaken reset.** An incident report is determined to be a false positive after the binding was revoked. Distinguish policy-reversible suspension from revocation, and propose an authorized operation to issue an appropriate new binding instead of recovering the old secret from logs.

A forced factor reset design meets its goal when it cuts untrusted privileges, preserves authentication requirements during recovery, and grants new privileges only after evidence the system can verify.
