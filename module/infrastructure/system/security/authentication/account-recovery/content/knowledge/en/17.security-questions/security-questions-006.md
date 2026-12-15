# Legacy Question Migration

## 1. Objectives of the Migration Process

In the **Security Questions** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, legacy question migration is the process of removing the authentication role of existing security questions in the system while helping account owners establish more appropriate access and recovery methods.

A legacy system might allow password resets using a school name, a relative's name, or user-chosen answers. Even after adding MFA or passkeys, that recovery path can still negate the benefits of the new methods: anyone knowing the answer can reset the password, remove MFA, or register their own device.

Migration objectives must cover all three areas:

- Stop using legacy questions and answers to grant access or modify credentials.
- Enroll replacement methods for the rightful account owner through a process with a clear trust basis.
- Revoke authority derived from the legacy mechanism and handle remaining question and answer data.

NIST SP 800-63-4 states that knowledge-based authentication—authenticating via questions about information supposedly known only to the user—does not constitute an acceptable secret for digital authentication. This is the basis for eliminating the authentication role of KBA; one should not merely change question phrasing and consider migration complete. [NIST SP 800-63-4 — Digital Identity Model](https://pages.nist.gov/800-63-4/sp800-63/model/).

OWASP likewise warns that security questions are no longer an acceptable authentication factor; its question-selection guidance serves legacy contexts. Accordingly, this lesson aims to remove dependency on questions rather than building new question sets. [OWASP — Choosing and Using Security Questions](https://cheatsheetseries.owasp.org/cheatsheets/Choosing_and_Using_Security_Questions_Cheat_Sheet.html).

States, rollout milestones, and examples in this lesson are illustrative application designs. They do not by themselves prove a system satisfies an AAL or a specific standard.

## 2. Distinguishing UI, Data, and Authentication Authority Migration

Hiding the question screen changes only user experience. If a legacy API still issues reset tokens after checking answers, the account takeover path remains.

| Change | What it solves | What is still missing |
| --- | --- | --- |
| Remove questions from web UI | Web users no longer see the old option | Mobile apps, APIs, and helpdesk may still use it |
| Re-hash answers with a better algorithm | May reduce some risks when stored data leaks | Does not make public information an unpredictable secret |
| Copy answers into a `recoverySecret` field | Changes only model or field names | Creates no new evidence or new entropy |
| Allow passkey enrollment after a correct answer | Creates a new credential | Can bind an attacker's credential to the victim's account |
| Block legacy mechanism server-side and migrate with appropriate evidence | Changes authorization boundary | Still must revoke old tokens, support unmigrated accounts, and clean up data |

Never directly convert answers or their hashes into backup codes, TOTP secrets, new passwords, or key-derivation inputs. New secrets must be generated and enrolled via the dedicated workflow for that method type.

Even if a user previously typed a random string into an answer field, do not automatically promote that entire data field into a new authenticator. The system typically lacks reliable evidence of entropy, storage history, reuse likelihood, and past grant issuance for each answer.

## 3. Inventorying Every Place Questions Hold Authority

Before scheduling deprecation, know what privileges the legacy mechanism can grant. The inventory should describe **inputs, decisions, and impacts**, not merely search database table names.

| Surface | Examples to inspect | Risk if missed |
| --- | --- | --- |
| Registration and security settings | Creating questions, editing answers, re-enabling option | Continues generating legacy data and new dependent accounts |
| Forgot password | Direct password change or issuing reset tokens | Password takeover path via KBA stays open |
| Lost MFA or passkey | Removing old factors, adding devices, issuing backup codes | Bypasses stronger authentication methods |
| Legacy APIs and app versions | Differently named endpoints, compatibility parameters, old SDKs | New UI is hidden while old flow remains callable |
| Helpdesk and admin tools | Staff asking for answers then clicking remove MFA | Legacy mechanism shifts to the human channel |
| Background jobs and integrations | Recovery jobs, account imports, IdP adapters | Legacy data or authority recreated after cutover |
| Tokens, sessions, and caches | Issued challenges, reset tokens, unexpired recovery grants | Pre-cutover grants remain usable afterward |
| Secondary data stores | Logs, search indexes, replicas, exports, backups | Answers remain exposed or return upon restore |

Plaintext answers need not be collected for reporting. Necessary metrics are typically the count of accounts with legacy data, last usage timestamps, other active methods, and the types of impact each verification path allows.

Inventory outputs should assign an owner to each authorization path. An endpoint operated by another team that can still reset MFA must be included in deprecation scope.

At the same time, identify high-value accounts, privileged accounts, long-inactive accounts, and accounts that previously recovered via KBA. These groups differ in risk and likelihood of completing migration.

## 4. Do Not Use Legacy Questions to Prove Migration Authority

The greatest risk is a flow that looks like a security upgrade yet confirms the wrong person who is taking over the account.

Example:

```text
Know legacy answer
  -> reset password
  -> sign in with newly set password
  -> treated as re-authenticated
  -> register attacker's passkey
  -> delete legacy evidence and recovery mechanism
```

At the final step, the account has a passkey, yet ownership has shifted to someone else. Signing back in with the new password does not erase the weak origin of the earlier reset.

### 4.1. Tracking Provenance of Evidence

The system should retain sufficient information to evaluate how a session and credential were issued, such as:

```text
AuthenticationEvidence
  accountId
  method
  verifiedAt
  credentialId
  credentialBindingSource
  lastCredentialResetMethod
  recoveryTransactionId
  securityEpoch
```

This is server-generated and server-protected data, not client-asserted fields. It helps distinguish authentication with a previously validly bound authenticator from a credential newly bound through the legacy question recovery path.

Not every weak trace must be kept forever. A clear rule is needed on what independent evidence can re-establish trust and who decides that. If legacy data lacks provenance, do not automatically label every session "strongly verified"; a policy for handling the unknown group is required.

### 4.2. Choosing Branches Based on Remaining Actual Evidence

| Account state | Migration direction | Control point |
| --- | --- | --- |
| Still has valid authenticator with policy-compliant provenance | Re-authenticate, register replacement method, and disable KBA | Check authentication recency and authenticator binding authority |
| Previously had password only | Evaluate per policy for adding authenticators to that account type | Do not claim the account already had MFA before enrolling and verifying the new factor |
| Has password or session recently originating from KBA | Require independent evidence or accepted supplementary recovery | Do not use a recently reset password to self-elevate migration authority |
| Has pre-established recovery channel | Use corresponding recovery workflow if requirements are met | Inspect channel change history, control capability, and required evidence combination |
| No remaining policy-compliant evidence | Route to support process with appropriate verification | May withhold recovery if insufficient basis exists |

A previously verified email address does not automatically prove every recovery request is safe enough. If the email was recently changed via a KBA-originated session, it does not create trustworthy independent evidence merely by receiving a confirmation code.

Similarly, knowing a display name, public history, or holding an ID document with the same name does not automatically prove ownership of an account never bound to that identity. Support processes must rely on established binding grounds rather than inventing new sets of personal questions.

NIST SP 800-63B-4 governs adding authenticators based on existing authentication assurance and usage of the new authenticator; an account currently capable only of AAL1 is not equated to an AAL2 account. When claiming compliance, apply those exact rules alongside corresponding recovery requirements. [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/).

## 5. Separating Replacement Status from Legacy Mechanism Status

A single `migrated = true` flag is usually insufficient. It can be interpreted as email sent, settings page opened, credential created, or full flow completed.

Two independent state axes can be used:

| Axis | Illustrative value | Meaning |
| --- | --- | --- |
| `replacementStatus` | `MISSING` | No policy-compliant replacement option yet |
| `replacementStatus` | `ENROLLING` | Enrollment in progress; not yet considered complete |
| `replacementStatus` | `READY` | New method verified and bound with valid authority |
| `legacyStatus` | `PRESENT` | Question data still exists; does not mean permitted for use |
| `legacyStatus` | `BLOCKED` | Server forbids legacy questions from granting authority |
| `legacyStatus` | `PURGED` | Data purged within documented scope |

In addition to per-account state, a system-wide deprecation policy is needed, such as `legacyKbaAllowed = false` from a cutover milestone. Once this policy forbids it, accounts still in `MISSING` are still disallowed from authenticating with legacy questions.

An unmigrated account must not become an automatic exception extending KBA indefinitely. Distinguish "no longer has legacy recovery path" from "has replacement option ready"; both must be reported honestly.

An account can move from `PRESENT` to `BLOCKED` before data deletion. It can also be `MISSING + BLOCKED` after cutover. The latter state needs an appropriate support branch, not an action to re-enable question authentication.

## 6. Migration Flow for Users Who Still Have Access

```mermaid
flowchart TD
    A[User starts migration] --> B[Evaluate evidence and session provenance]
    B --> C{Sufficient authority to bind new method?}
    C -- No --> D[Alternative recovery or verified support]
    C -- Yes --> E[Issue scoped, time-bounded migration grant]
    E --> F[Enroll new method in pending state]
    F --> G[Verify usability]
    G --> H{Verification succeeded?}
    H -- No --> I[Keep incomplete; allow continuing with valid existing authority]
    H -- Yes --> J[Commit activation and block account KBA]
    J --> K[Revoke old grants; handle sessions; send notification]
```

A **migration grant** is a short-lived privilege dedicated strictly to migration, not a full application session. The grant must bind to account, transaction, client context, accepted evidence type, policy version, and allowed actions.

Do not bundle permissions to change recovery email, remove all devices, or create API keys into the grant just for convenience. If those actions are needed, separate authorization conditions must be defined.

The new method must be verified. For example, after registering a passkey, require an authentication assertion using the new credential within the flow's scope; for TOTP, perform verification per enrollment ceremony. Pending credentials must not be used to grant full sessions before account binding is validly committed.

If issuing backup codes, codes must be generated independently, have a single-use lifecycle, and be delivered over a protected flow. Displaying a page with codes does not prove the user saved them; handle lost responses or abandonment without logging the codes.

A single new passkey on only one device does not solve every device-loss scenario. Backup plans need to account for a second method, recovery codes, or a well-designed support branch. Do not require users to buy or use a single device type if the product must serve people who cannot access it.

## 7. Committing Migration and Controlling Data Concurrency

Completion should have a clear transaction boundary. Do not mark `READY` as soon as the client sends a passkey creation request or starts TOTP setup.

Coordinated business changes include:

1. Verify migration authority remains valid under latest state.
2. Verify proof of possession of the new method bound to the exact account and transaction.
3. Activate the new method and record credential binding provenance.
4. Transition `replacementStatus` to `READY` and `legacyStatus` to `BLOCKED`.
5. Advance security epoch as needed, close migration grant, and invalidate legacy recovery artifacts.
6. Write audit events and post-commit notification events.

Java pseudocode example:

```java
// Pseudocode: repositories share the same database transaction.
// grant, proof, and policy are read from authoritative server sources.
MigrationResult completeMigration(MigrationRequest request) {
    return tx.required(() -> {
        var profile = repository.lockRecoveryProfile(request.accountId());
        var migration = repository.lockMigration(request.migrationId());
        requireSameAccount(profile, migration);
        requireBoundClient(migration, request.clientContext());

        if (migration.isCompleted()) {
            return MigrationResult.completed(migration.id());
        }

        var grant = repository.lockGrant(migration.grantId());
        policy.requireCurrentMigrationAuthority(profile, migration, grant);
        // Includes expiration, scope, epoch, evidence provenance, and revocation.

        var pending = repository.lockPendingAuthenticator(migration.pendingId());
        var proof = repository.requireVerifiedBindingProof(migration.id());
        requireProofForExactAuthenticator(proof, pending, profile);
        requireProofStillValid(proof, grant);

        repository.activateAuthenticator(pending, grant.evidenceReference());
        repository.setReplacementReady(profile);
        repository.blockLegacyQuestions(profile);
        repository.advanceSecurityEpoch(profile);
        repository.invalidateLegacyRecoveryArtifacts(profile.accountId());
        repository.consumeGrant(grant);
        repository.completeMigration(migration);
        repository.insertAuditEvent("LEGACY_QUESTIONS_RETIRED", migration.id());
        repository.insertOutboxEvent("MIGRATION_COMPLETED", migration.id());

        return MigrationResult.completed(migration.id());
    });
}
```

The example only illustrates business boundaries, not a WebAuthn or TOTP implementation. Ceremony verification must use appropriate libraries and validate challenge, account, credential, purpose, and corresponding security properties.

If advancing the epoch invalidates the migrating session, a controlled transition step is needed to create or rotate the session after commit. Do not skip version checks just so the UI can keep going.

### 7.1. Concurrent Migration and Legacy Recovery

Suppose transaction A is completing migration while transaction B is resetting the password using a token issued from legacy questions. The two transactions must have a consistent decision order.

- If A committed blocking KBA, B must re-check state at password change time and be rejected.
- If B committed first, A must observe the version or authentication-provenance change and re-evaluate migration authority.
- Never accept decisions from stale caches or from token checks performed prior to state changes.

Shared row locks or conditional version control can be used. All related mutation paths must obey the same rule. In-process Java locks do not protect systems with multiple instances.

In multi-service systems, do not assume one database transaction covers every token and session store. A sufficiently strong consistency checkpoint—such as an epoch or revocation state checked before sensitive effects—is needed. An outbox delivers events durably, yet asynchronous event delivery alone does not guarantee old tokens are blocked immediately.

### 7.2. Lost Responses and Repeated Requests

If commit succeeds yet the response is lost, a retry of the same transaction from the exact client can return the completed status. Do not create extra authenticators, issue extra grants, or re-enable legacy questions.

A migration ID or idempotency key is not proof of identity. Another client knowing the ID must not gain permission to continue or receive an account session. Returning completed status also grants no new authority.

If the transaction rolls back, replacement status is not considered complete. However, the system-wide KBA retirement policy holds: rolling back an enrollment attempt must not reopen a retired authentication method.

## 8. Phased Rollout with Clear Cutoff Points

Cohort rollouts help catch bugs before affecting all users. However, user-support timelines must be separated from the decision to stop letting the legacy mechanism grant authority.

| Phase | Main tasks | Gate to proceed |
| --- | --- | --- |
| Inventory and preparation | Identify all KBA paths, account groups, and support plans | Owners assigned for authorization paths and risk groups |
| Stop creating new dependencies | Remove question creation/editing across all clients and servers | No new accounts required to set up KBA |
| Pilot migration | Let small group enroll replacements, block KBA upon completion | No misbound accounts or grants from insufficient evidence |
| Broaden and prompt | Prompt in valid sessions, send notices, prepare helpdesk | Monitor completions, drop-offs, stuck users, and takeover signals |
| Cutover | Block KBA across all decision paths, invalidate legacy grants | Every serving instance enforces new policy |
| Retirement and data cleanup | Remove old verifiers, clean secondary data, manage backups | Ordinary rollback or restore cannot reinstate KBA authority |

If KBA remains active during preparation, the system still carries that risk. Document scope, deprecation deadline, and interim mitigations; do not report being secure just because a passkey enrollment campaign started. For actively exploited paths or privileged groups, earlier cutoffs than the general schedule may be required.

Cutover milestones must be enforced server-side. Users not reading emails or not updating apps do not automatically extend the legacy method.

### Long-Inactive Accounts

Do not wait for every account to sign back in before closing the legacy mechanism. Inactive accounts may not have read notices yet can still be attacked via questions with public information.

After cutover, an account without a replacement method follows remaining valid recovery branches or an appropriate support process. Without sufficient basis, the system may withhold access or sensitive changes. This is a state to manage transparently, not a reason to revert to legacy questions automatically.

### User Communication

Notices should explain question retirement, timing of change, required user actions, and where to get support. Guide users to open the app or visit familiar security settings; never ask them to send passwords, answers, or recovery codes via email.

An in-app message template:

> We are retiring security questions for account recovery. Please re-authenticate and set up a backup method in Security settings before the announced date. If you can no longer access your existing methods, please use the recovery support process.

Avoid messages like "Answer your security question one last time to get a new passkey." It both creates authority from weak evidence and trains users to follow an easily mimicked phishing script.

## 9. Revoking All Authority Originating from Legacy Questions

Blocking endpoints that issue new tokens does not handle tokens already issued before cutover. Inventory all authority types KBA previously generated:

- Unused password reset tokens and MFA reset tokens.
- Open recovery challenges or sessions.
- Migration grants issued by an insufficient legacy flow.
- Sessions, refresh tokens, or credentials created through legacy recovery, per defined risk-handling scope.

Not every session in the system necessarily needs termination. Yet criteria must exist for selecting which group to revoke. When provenance data is missing, broader handling may be needed for the affected group rather than assuming all are trustworthy.

Tokens must be checked for **purpose**, issuance provenance, account, expiration, consumed state, and policy status at effect time. A token with a valid signature may no longer be permitted after cutover.

Do not rename `LEGACY_QUESTION_RECOVERY` to `RECOVERY` and let it pass. If tokens are verified offline solely by signature, the system needs a revocation mechanism or epoch checkable in time; waiting for natural expiration may not meet the announced cutoff.

### Blocking Bypass Paths Across Every Channel

Old clients may still display question screens. Servers must return results directing to the new flow without performing KBA verification or issuing equivalent authority. Do not support a parameter like `useLegacy=true` to bypass cutover.

If using feature flags, define behavior when the flag service fails, caches are stale, or instances boot with old configuration. After cutoff, missing policy info must not default to allowing KBA. Nodes not meeting minimum policy version must not serve sensitive mutation paths.

Check tenants, deployment regions, and IdP adapters as well. One region disabled while another still permits recovery can be enough to regain access to the same account.

## 10. Updating Helpdesk and Exception Processes

Removing questions from the app while letting support agents continue asking for answers merely moves the same mechanism to another channel.

Helpdesk needs a procedure specifying accepted evidence types, how they bind to the account, what permissions agents can grant, when additional review is required, and how account owners are notified. Support steps should be enforced by tooling, not live only in a handbook.

In admin tools, the following changes can be made:

- Remove buttons to view or compare legacy answers; do not display answers as hints to staff.
- Require recording verified workflow type and case ID before granting sensitive recovery authority.
- Restrict permissions by role, account scope, and handling duration.
- Apply additional review or risk-based approval for privileged accounts, instead of letting one agent strip all factors.
- Send appropriate notifications via established channels and log decision events without recording secrets.

Do not treat hold time, a familiar voice, job title, or a caller's verbal confirmation as automatic substitute evidence. They can be investigative context, yet the workflow must still meet designed authorization conditions.

Exceptions need scope, expiration, and an owner; they should not be a toggle re-enabling KBA for an account. A dedicated, controlled assisted recovery flow is better than silently restoring a retired authentication path.

For accounts never verified against a real-world identity, one cannot promise that presenting any ID document will always recover the account. The product's identity-binding characteristics bound what helpdesk can conclude.

## 11. Handling Questions, Answers, and Data Copies

Disabling the mechanism and deleting data are separate tasks. KBA can be blocked even before deletion across all copies is permitted or feasible under organizational retention policies.

Map data by category:

| Data | Handling direction during retirement | Evidence to record about the work |
| --- | --- | --- |
| Plaintext questions and answers | Cut off business access, delete per policy | Store scope, record counts, and processing status |
| Answer hashes, salts, and matching metadata | Delete once valid retention purpose ends | Do not keep merely assuming hashed forms are harmless |
| Custom questions and hints | Treat as potentially containing personal data | Inspect both free-text fields and historical versions |
| Caches, replicas, search indexes | Propagate deletion and verify completion | Do not check only the primary database |
| Logs, exports, analytics stores | Stop new writes, restrict access, process stored copies | Do not copy answers to another store for "reconciliation" |
| Backups unable to edit individual rows | Apply retention limits, access controls, and restore procedures | Document which backups still hold data and lifecycle expiration |

Never decrypt or bulk-export answers to migrate. Progress reports need only appropriate metadata. If answers are discovered in logs, that is an issue to remediate within the log store's scope, not a reason to copy them further into migration reports.

`PURGED` status must be scoped explicitly. For instance, "deleted from serving stores" differs from "expired from all backups containing data." Never report complete deletion while immutable copies persist until retention expiry.

### Restores Must Not Resurrect KBA

An old backup may contain `legacyStatus = PRESENT`, unrevoked tokens, and configs allowing KBA. Therefore, restore plans must reapply deprecation policy, revocation states, and data-cleanup steps before reopening authentication services.

A policy source or decision log that does not roll back with the restored backup may be needed. Without reliable reconciliation, keep related recovery paths closed until appropriate invalidation steps run. Looking solely at state inside an old backup cannot tell which grants were revoked after the backup timestamp.

### Deployment Rollbacks Must Preserve Security Boundaries

If the new method enrollment UI has a bug, halt the campaign, fix the screen, or route users to support. Never tie migration feature-off flags to re-enabling KBA.

Schema backward compatibility also does not mean restoring legacy authentication authority. Verify whether a rolled-back application version respects `BLOCKED`, minimum policy, and token revocation. If the old version ignores those controls, it is unsuitable to serve post-cutover authentication paths.

## 12. Measuring Progress and Detecting Fake Migrations

The number of users who clicked an enrollment button does not reflect accounts that truly have a replacement option. Measure at least three distinct dimensions:

| Dimension | Illustrative metric | Interpretation |
| --- | --- | --- |
| User readiness | Share of `READY` accounts per cohort | New method has been verified and validly bound |
| Legacy authority removal | Count of successful KBA-based authorization decisions post-cutover | Must equal 0 across all inventoried paths |
| Completion capability | Drop-off rate, enrollment errors, support cases | Detect UX and operational issues |
| Grant provenance | Migrations rejected due to KBA-origin sessions or credentials | Detect stuck users and privilege-escalation attempts |
| Data disposal | Deleted scope and copies remaining in retention | Distinguish blocking authentication from deleting data |

Metrics require denominators, timestamps, and state definitions. For example, "80% migrated" is meaningless without knowing whether that is 80% of last week's active users or 80% of all accounts that ever had questions.

Decision logs can record internal account ID, migration ID, policy version, evidence type, before/after state, and reason code. Never log custom question text, answers, recovery codes, tokens, or raw identity-verification data into business logs.

Restrict read access to dashboards and reports listing unmigrated accounts. Those lists can expose cohorts lacking backup options or needing support.

### Progress Calculation Example

Suppose 10,000 accounts ever configured security questions, of which 6,000 are considered active by campaign definition. 4,800 active accounts completed migration; no other accounts have completed.

```text
Completion rate in active group = 4,800 / 6,000 = 80%
Completion rate across total scope = 4,800 / 10,000 = 48%
Incomplete count = 10,000 - 4,800 = 5,200
```

Operations teams must not cite the 80% figure to claim almost every account has a replacement. After cutover, all 10,000 accounts are barred from KBA, while the 5,200 incomplete accounts must be managed via remaining valid access and recovery branches.

Normal sign-in continues following each account's policy and remaining usable actual evidence. Retiring questions does not automatically delete valid passwords or revoke properly registered independent authenticators.

## 13. Scenarios to Test During Implementation

The following table describes test requirements for a system implementation, not executed test results of a specific application.

| Scenario | Expected result |
| --- | --- |
| User with valid authenticator starts migration | Re-authenticated and granted exact migration scope |
| Answer old question correctly then request migration grant | Answer alone cannot grant authority |
| Reset password via KBA then sign back in | Weak provenance remains tracked; insufficient alone to bind new credential |
| Recovery email recently changed via KBA session | Not assumed to be trustworthy independent evidence |
| Enroll credential without verification or commit | Not marked `READY`; pending credential does not grant full session |
| Swap pending credential after proof obtained | Proof no longer matches; request rejected |
| Two completion requests for same transaction | Single consistent outcome, no duplicate credential or grant issuance |
| Response lost after commit | Context-valid retry returns prior completion state without reopening KBA |
| Another client knows migration ID | Receives no grant, session, or migration authority |
| KBA token issued pre-cutover used afterward | Rejected before password or MFA mutation takes effect |
| Migration and password reset run concurrently | Checks latest state, never crosses security epoch boundary |
| Old un-updated app calls legacy API | Does not verify KBA or issue old authority; directs to supported flow |
| Policy cache fails or stale-config instance | Does not default to allowing KBA post-cutover |
| Helpdesk tool called with insufficient role | Cannot strip MFA or grant recovery solely from question data |
| Unmigrated account returns post-cutover | Uses remaining valid branch or support; never auto-re-enables questions |
| Notification delivery fails | Event retried; KBA-blocked state remains intact |
| Application version rollback | KBA shutdown boundary and revocation state remain enforced |
| Restore from pre-cutover backup | Policies and revocations reapplied before serving authentication |
| Inspect logs, exports, and secondary stores | No new answer data created; remaining data scope documented |

When testing cookie-based enrollment paths, cover CSRF and binding actions to the exact account. When recovery can be invoked pre-login, test attempt limits and ensure responses do not reveal whether an account exists or has migrated.

Do not test only new screens. Call inventoried legacy paths directly, replay tokens created before cutoff, and simulate state skew across instances to confirm decisions live on the server.

## 14. When Can Retirement Be Considered Complete?

Completion must be evaluated by scope rather than a single percentage. A set of criteria can include:

- No creation or updating of questions used for authentication on any channel.
- Every recovery path and support tool is incapable of granting authority from legacy answers.
- Related tokens and grants are invalidated per risk scope; usage checks current policy state.
- Replacement methods are bound only after appropriate authorization workflows and usability verification.
- Unready cohorts have dedicated statuses, support paths, and metrics, never falsely marked complete.
- Question, answer, and copy data are handled within published scopes; restores and rollbacks cannot reinstate legacy authority.
- Operational and test evidence exists for inventoried paths, including legacy systems and helpdesk.

Legacy question migration changes how the system decides who gets an account back. The quality of a new method matters only when the rightful owner enrolled it and every authorization path from legacy questions is genuinely eliminated.
