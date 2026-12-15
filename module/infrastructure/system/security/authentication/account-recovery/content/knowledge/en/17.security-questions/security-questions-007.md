# Removing Knowledge Questions from Account Recovery Flows

In the **Security Questions** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, removing knowledge questions changes how the system decides who is entitled to regain an account. This work encompasses replacement recovery methods, APIs, support workflows, already-issued tokens, and answer data.

The goal is so that someone knowing a pet's name, school, birthdate, or personal history can no longer use them to reset passwords, remove MFA, replace passkeys, or register new authentication devices. At the same time, legitimate users need a clear migration path without being pushed into another weak mechanism.

## 1. Understanding the Exact Removal Scope

**Knowledge-based authentication — KBA** in this lesson refers to authenticating via answers about personal facts supposedly known only to the account owner. Examples: elementary school name, relatives' full names, birthplace, or user-defined questions.

Private information is not automatically a good authentication secret. Answers can appear on social media, be known by acquaintances, be inferred from leaked data, or be reused across many services. Even if unleaked, the answer space can be small and heavily skewed.

This lesson does not require deleting every "something you know" factor. Properly designed and managed passwords are a different class of authentication secret from biographical questions. A random recovery code also does not become KBA simply because the user has to type it.

NIST SP 800-63-4 does not consider KBA based on personal knowledge questions an acceptable secret for digital authentication. OWASP also states clearly that its security question selection guidance serves legacy contexts, not a recommendation to add this mechanism to new secure designs. [NIST SP 800-63-4, Authenticators](https://pages.nist.gov/800-63-4/sp800-63.html#authenticators), [OWASP Choosing and Using Security Questions](https://cheatsheetseries.owasp.org/cheatsheets/Choosing_and_Using_Security_Questions_Cheat_Sheet.html#introduction).

Three tasks must be distinguished:

| Task | Meaning | Example |
|---|---|---|
| Routing or record lookup | Identify which record needs handling | Entering email to initiate a request |
| Account control authentication | Prove current control over a means bound to the account | Completing a registered authenticator's challenge |
| Identity verification | Link the requester to a verified identity | An identity proofing flow with appropriate evidence and verification |

Knowing a birthdate matching the record may help staff locate the right record, yet does not by itself prove the caller owns the account. NIST SP 800-63A-4 prohibits using KBV/KBA to perform identity verification. Never relabel "security questions" as "identity verification" while keeping the exact same personal-info matching. [NIST SP 800-63A-4, Identity Verification](https://pages.nist.gov/800-63-4/sp800-63a.html#identity-verification).

## 2. Why Simply Hiding the UI Is Incomplete

A system may remove answer inputs from the website while still accepting them via old mobile apps, partner APIs, or call centers. Attackers will use whichever path stays open.

The following changes are insufficient to claim KBA removal:

- Switching from three questions to one "harder" question.
- Hashing answers while continuing to use them to grant authority.
- Disabling the question management page while leaving verification endpoints active.
- Removing KBA from login while keeping it in forgot-password or lost-MFA flows.
- Letting an account with a passkey select "cannot use it" and fall back to questions.
- Shifting questions to manual support or chatbots.
- Keeping a configuration flag that can reopen KBA when the new system errors.

Hashing mitigates part of the fallout from stored data leaks; it does not make answers harder to guess for an API caller.

A verifiable definition of done is:

~~~text
After the KBA retirement cutoff:
  no authorization path accepts personal knowledge answers;
  no new tokens/grants are generated via KBA;
  valid authority originating from KBA is revoked or handled per policy;
  users have appropriate alternative options;
  legacy data collection stops with a clear deletion lifecycle.
~~~

One does not need to wait until every backup is purged to block KBA. **Stopping trust in the mechanism** and **completing data disposal** are two separate milestones, both requiring tracking.

## 3. Inventorying Usage Paths and Data Locations

Before migrating, map according to **what authority can be granted**, not merely screens labeled "security question."

### 3.1. Flows to Review

| Area | What to look for | Risk if missed |
|---|---|---|
| Registration and onboarding | Mandatory fields, wizards, profile completion steps | Keeps collecting data even when unused |
| Forgot password | Issuing reset tokens after matching answers | Password reset path stays open |
| Lost MFA or device | Disabling TOTP, removing security keys, deleting passkeys | Attackers bypass strong factors |
| Contact info changes | Changing email, phone number, recovery address | Shifts recovery channels to someone else |
| Authenticator management | Enrolling passkeys, issuing backup codes | Turns KBA into persistent access |
| Support and admin | Call center scripts, CRM notes, override buttons | Legacy mechanism survives through humans |
| Integrations | Old mobile apps, internal APIs, partners, custom tenants | Turned off in one place while active in another |
| Federation | IdP using KBA and RP accepting results | App does not ask directly yet still trusts a KBA source |

For each path, record owner, endpoint or feature, accepted evidence, issued artifacts, and policy enforcement points. Never copy real answers into inventory spreadsheets.

### 3.2. Data Copies to Manage

Questions and answers can reside in primary tables, profile JSON, caches, search indexes, analytics stores, CDC streams, message queues, logs, traces, tickets, and backups. Custom questions or hints can also contain personal data or password hints.

Full data export is unnecessary to gauge scale. Prioritize record counts, store types, data age, access permissions, and read/write paths.

Inventory findings must answer:

1. Who still depends on KBA?
2. Which actually usable alternative means do they have?
3. Which systems can still grant authority via KBA?
4. Have any tokens, sessions, or credentials been created from KBA?
5. Where, when, and how is data deleted?

## 4. Choosing Replacement Options by Evidence and Risk Level

Removing a weak mechanism does not mean picking a single replacement for every account.

| Account state | Potentially suitable migration path | Constraints to hold |
|---|---|---|
| Still has authenticator of sufficient assurance | Re-authenticate then enroll backup means | Verify recency and evidence type server-side |
| Still has password and MFA factor | Complete policy combination before altering config | Do not treat an old session as enough to replace all factors |
| Lost one factor but still has backup code | Recovery flow using code plus extra evidence if needed | Random, single-use codes, attempt-limited, bound to exact account |
| Has pre-established recovery address | Issue recovery code per risk policy | Do not assume email access suffices to strip all MFA |
| Lost all means but previously proofed | Controlled re-verification process if suitable | Grounded in established identity link, not merely accepting ID photos |
| Anonymous account, lost all means | Purpose-built alternative if sufficient evidence exists | Never promise recovery solely from a newly stated real name |

A replacement passkey must be registered and verified per protocol; having its name in a database does not prove the user can use it. For email or phone channels, distinguish pre-verified addresses from addresses newly entered during a recovery request.

NIST distinguishes methods such as saved recovery codes, issued recovery codes, recovery contacts, and repeated identity proofing, specifying combinations by assurance level. Never treat two codes from the same batch as two independent methods. [NIST SP 800-63B-4, Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b/events/#account-recovery).

Without sufficiently strong evidence, the right status is **ineligible for recovery**, paired with a designed appeal or support path. Faster support must never become authority to skip verification.

## 5. Preventing KBA from Being Used to Enroll New Methods

A dangerous migration flaw is:

~~~text
Correctly answer old question
  -> allowed to add new passkey
  -> marked as safely migrated
~~~

An attacker only needs to beat KBA once to gain persistent access. Deleting questions afterward will not remove their passkey.

Replacement enrollment flows must prove control using evidence **independent of KBA** and sufficient for the operation:

1. Re-authenticate with a registered means or complete approved recovery.
2. Verify provenance, timestamp, and account of the evidence on the backend.
3. Generate a new enrollment challenge bound to account and transaction.
4. Verify enrollment results per protocol.
5. Confirm the new means can complete an appropriate proof-of-possession operation.
6. Notify via registered channels and write secret-free audit logs.

A session with an active cookie does not equate to strong evidence. Sessions can be stolen, stale, or freshly created via KBA. OWASP recommends re-authenticating when changing factors rather than relying solely on an active session. [OWASP Multifactor Authentication, Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

In the migration model, store metadata such as `verified_method`, `verified_at`, `credential_id`, `purpose`, and grant provenance. Metadata is recorded by trusted verification components, never taken from a client-sent `method=PASSKEY` field.

Never mark a user "ready" merely because an enrollment invite email was sent, a page was opened, or a backup code file was downloaded. Readiness must tie to evidence that the means was validly established and its usage path confirmed per policy.

## 6. Migration Roadmap with Clear Closing Milestones

### 6.1. Separating Migration State from Readiness Level

Two axes can be used instead of a single `migrated` flag:

~~~text
Mechanism state:
  LEGACY_PRESENT -> PREPARED -> KBA_DISABLED -> DATA_PURGED

User state:
  UNASSESSED
  ALTERNATIVE_READY
  NEEDS_ASSISTED_RECOVERY
~~~

`PREPARED` means replacement infrastructure is ready, not that every user already has a means. `KBA_DISABLED` means KBA is no longer accepted; data may still await retention lifecycle disposal. `DATA_PURGED` requires a scope definition and backup status, never used to conceal surviving copies.

### 6.2. Rollout Phases

| Phase | Actions | Gate to advance |
|---|---|---|
| 1. Stop new generation | Stop requiring question creation/updates; drop required fields on new accounts | No new write paths outside controlled data-handling operations |
| 2. Prepare replacements | Provide backup methods and support workflows | Enrollment, usage, revocation, and notification flows work |
| 3. Cohort migration | Invite users to set up means; turn off KBA for qualifying groups | Readiness evidence recorded and backend blocks old path |
| 4. Full shutdown | Halt KBA across all channels, handle open artifacts | Nowhere issues or accepts authority based on KBA |
| 5. Data and legacy code cleanup | Purge data per schedule, remove dependencies and legacy code | Deletion evidence, restore controls, and inability to self-reopen |

During transition, unmigrated cohorts still carry legacy risk. If an organization accepts temporary retention, define scope, deadline, and owners; do not call the system KBA-free during that period. For high-risk or actively exploited paths, early closure and routing users to appropriate recovery may be needed.

Do not let an exception cohort exist indefinitely out of fear of login metric impacts. Long-inactive users also need a return policy; one cannot wait for all of them to sign in before closing the legacy mechanism.

## 7. Backend Enforcement and Client Compatibility

### 7.1. Authorization Decisions Must Follow Current Policy

After cutover, the backend must reject KBA results even if old clients still show the form. Every component deciding whether to mint reset tokens, recovery grants, sessions, or enroll authenticators must enforce this rule.

The Java example below is **pseudocode for the decision boundary**; helper classes and methods must be implemented according to real architecture:

~~~java
void authorizeRecovery(
        VerifiedAttempt attempt,
        AccountSecurity account,
        RecoveryPolicy currentPolicy,
        Instant now) {

    require(account.enabled());
    require(attempt.accountId().equals(account.accountId()));
    require(attempt.isOpen());
    require(attempt.expiresAt().isAfter(now));
    require(attempt.isBoundToCurrentContext());
    require(attempt.policyVersion() == currentPolicy.version());
    require(attempt.recoveryEpoch() == account.recoveryEpoch());

    // provenance includes inherited origins from prior grants/sessions.
    require(!attempt.provenance().contains(ProofKind.LEGACY_KBA));

    for (VerifiedProof proof : attempt.proofs()) {
        require(currentPolicy.accepts(proof.kind()));
    }

    // Check sufficient combination and recency for the exact operation.
    // "Absence of KBA" does not yet mean sufficient evidence.
    currentPolicy.requireEvidenceFor(
            attempt.purpose(), attempt.proofs(), account, now);
}
~~~

`VerifiedAttempt` must be constructed from server-side verification results. Never deserialize user payloads into this type and trust `verified` or `provenance` fields.

Provenance must include the inherited authority chain. If a session was created from KBA and exchanged for a grant labeled "session", checking only the final proof misses the earlier KBA. For artifacts missing provenance, apply conservative policy such as revocation or requiring re-authentication; never default to treating them as strong evidence.

### 7.2. Retired Endpoints

An endpoint serving only legacy questions can return a fixed public response, for example:

~~~http
HTTP/1.1 410 Gone
Content-Type: application/json
Cache-Control: no-store

{
  "code": "RECOVERY_METHOD_RETIRED",
  "message": "This method is no longer supported. Please use the current recovery flow."
}
~~~

This is an illustrative API choice. The response does not vary by whether the account exists, whether answers match, or whether the person has migrated.

Do not accept old requests, ignore the answer field, and proceed with password reset. If the new endpoint has a different contract, clients must pass the full evidence of the new contract. "Skipping the question check" inside an `if` chain can accidentally turn the legacy mechanism into requiring no evidence at all.

### 7.3. Old Clients, Caches, and External Systems

The backend is the final control point. Removing forms, translations, caches, and CDN content reduces confusion yet never replaces server blocking.

In multi-version rollouts, a single old node retaining authorization logic is enough to keep the vulnerability alive. Maintain policy barriers compatible with running nodes, drain non-compliant nodes, or block relevant routes until all authorization paths comply.

For IdPs or partners, verify how they authenticate and what assurance is passed to the application. Never assume enabling MFA in the app suffices if a partner can still reset factors via KBA and issue assertions trusted by the app.

## 8. Cutover, In-Flight Requests, and Issued State

### 8.1. Do Not Only Block New Requests

Before cutoff, the system may have already issued:

- Question challenges awaiting answers.
- Reset tokens after matching answers.
- Recovery grants to remove MFA or replace passkeys.
- Sessions or refresh tokens with KBA provenance.
- New credentials enrolled via any of the above permissions.

Retiring issuance endpoints does not automatically invalidate those artifacts. Each category needs a decision to revoke, restrict, or require re-authentication.

### 8.2. Atomic Boundary

One implementation model uses the account's security state row as a coordination point. Every path issuing or consuming recovery authority must check the corresponding policy version and epoch.

~~~text
BEGIN
  lock account security state
  enable kba_disabled
  increment recovery_policy_version and recovery_epoch
  cancel invalid KBA challenges and attempts
  revoke affected recovery grants/tokens
  write audit and outbox
COMMIT
~~~

This is an algorithmic outline, not runnable SQL. Policy decisions may choose to cancel all open recovery attempts/grants on the account to simplify cases missing provenance; this is a UX trade-off that must be communicated clearly.

Both issuance and recovery completion paths must coordinate against the same state. When two requests race:

- If cutover commits first, the old request reads the new policy and is rejected.
- If grant issuance commits first, cutover must invalidate that grant per policy.
- When a grant is consumed, the backend re-checks epoch and state rather than trusting only the token signature.

If only the issuer checks policy, old grants can still cross cutover at the consumer. If only the gateway blocks public routes, internal services or running jobs can still grant authority.

### 8.3. Distributed Systems and Self-Contained Tokens

Incrementing `recovery_epoch` works only when token consumers actually verify the epoch. A JWT with a valid signature can continue to be accepted if services verify only signature and `exp`.

Choose an appropriate revocation mechanism: centralized state lookup, reliably checked versioning, denylist, or an alternative token design. Short TTLs only bound the survival window; they are not equivalent to immediate revocation.

If policy is distributed via caches or config, define propagation time and how nodes with stale data behave. Never claim "fully closed" while places still use snapshots allowing KBA. When mandatory policy cannot be read, halt granting authority or route to controlled handling; never auto-revert to questions.

## 9. Handling Credentials Enrolled via KBA

Distinguish **retiring a weak mechanism** from **remediating an occurred takeover**. Having KBA provenance does not prove the user is an attacker, nor is it sufficient to treat the resulting means as carrying new higher trust.

Example:

~~~text
KBA succeeds on the day before cutover
  -> password reset
  -> session created
  -> new passkey enrolled
  -> passkey used after cutover
~~~

If only direct KBA is blocked, the passkey at the end of the chain still works. The issuance chain must be evaluated using available history, creation time, and risk signals.

Handling options can include:

- Requiring re-authentication with a means that existed independently prior to the KBA event.
- Isolating the new credential from sensitive operations until sufficient evidence is gathered.
- Revoking suspected-compromised credentials or sessions per incident procedures.
- Transitioning to controlled recovery if no independent evidence remains.

Never merely relabel `origin=PASSKEY` to erase provenance history. Also do not automatically delete every credential lacking metadata without analyzing false-lockout impact on users. Missing history is a risk requiring specific handling policies and action scopes.

If contact details were detected as changed within that chain, sending codes to the current address might just hand extra authority to an attacker occupying the account. Support workflows need to inspect change history and trusted contact channels per incident policy, rather than taking a recently modified field as a new root of trust.

## 10. Retiring Question and Answer Data

### 10.1. Stop Usage First, Clean Up Data Under Control Afterward

Practical sequence is typically:

1. Stop collecting and modifying questions/answers.
2. Stop reading them to make security decisions.
3. Revoke unnecessary read permissions from services and staff.
4. Delete data in active stores per schedule.
5. Handle replicas, backups, restores, and completion evidence.

Do not drop tables still required by running old versions and inadvertently break login or trigger fallback errors. Prepare schema compatibility and deploy non-usage behavior before dropping fields.

Conversely, keeping data in the database just to "rollback if needed" prolongs risk. If retention is still mandated by a defined retention policy, document scope, purpose, authorized readers, and next disposal date; retained data must never return to serve authentication.

### 10.2. Data Categories to Address

| Data category | Perspective during retirement |
|---|---|
| Plaintext answers | Legacy secrets and potentially personal data |
| Answer hashes/verifiers, salts, matching metadata | Still answer-related data; not inherently harmless |
| Custom questions and hints | May contain real names, phone numbers, or password hints |
| Logs, traces, replays, tickets | May have copied answers or request bodies |
| Caches, indexes, analytics stores | Copies needing owners and deletion mechanisms |
| Backups, snapshots, test environments | Need retention, access controls, and restore plans |

Never decrypt or crack hashes to "see which answers need deleting." Also do not convert them into chatbot prompts, support verification signals, or new test datasets.

Avoid filling dummy answers, empty strings, or default values to satisfy `NOT NULL`. A legacy branch might treat those values as valid answers. Alter schemas and remove dependencies according to plan.

### 10.3. Batch Deletion and Evidence

For large datasets, run resumable jobs with stable-key checkpoints and load throttling. Ensure legacy write paths are already blocked so data does not reappear behind the job.

Completion evidence can include processed record counts, store scope, timestamps, job version, and verification checks showing no remaining business read/write paths. Never save original questions or hashes into audits just to prove they were deleted.

Do not equate `UPDATE ... SET answer = NULL` with erasing every physical copy immediately: transaction logs, replicas, snapshots, and storage systems have their own lifecycles. Commitments must accurately reflect what was purged and what awaits expiry.

### 10.4. Backups and System Restoration

An old backup can simultaneously hold answers, `kba_enabled=true` flags, and unrevoked tokens. Restoring it verbatim can revive the legacy mechanism.

Restore plans need guardrails before serving users:

~~~text
Restore into isolated zone
  -> apply KBA retirement policy and current version
  -> reprocess affected data/credentials
  -> invalidate old artifacts per policy
  -> verify backend no longer grants authority via KBA
  -> only then open for traffic
~~~

Do not assume every immutable backup can be edited directly. Track them with retention lifecycles and appropriate access controls; every restore must pass through remediation steps. If using cryptographic key destruction as part of the solution, prove the data was truly encrypted with a dedicated key and all related key copies were handled. A key shared with still-needed data cannot be arbitrarily destroyed.

## 11. Updating Support and Admin Workflows

If the call center still asks "first school name" and clicks remove MFA, the system has not removed KBA.

New procedures need:

- List of accepted evidence per scenario.
- How to verify evidence and its binding to the account needing recovery.
- Scope of actions staff may execute.
- Additional approval mechanisms for high-risk cases.
- Expiration, auditing, notifications, and request cancellation.
- Channels when evidence is insufficient or users appeal.

Staff may ask questions to locate records or understand incidents, yet answers matching the profile must not become sole evidence for granting authority.

Photos of IDs, utility bills, or forwarded emails also do not by themselves establish a trustworthy identity-verification workflow. Verify evidence validity and the requester's relationship to it, while considering whether the account was originally bound to that identity. For accounts never proofed, a new document may not prove ownership of the old account.

Support tools should call the same policy-enforcing, audited grant service. If admin overrides are needed, overrides need explicit scope, conditions, and controls; never use a "verified" button that skips all evidence. Staff logging in successfully proves staff identity, not caller identity.

Chatbots and automated assistants must follow this rule as well. Never let a language model conclude "the story sounds plausible" and grant authority or infer answers from records.

Train support teams before cutoff: how to explain changes, intake unmigrated users, handle phishing indicators, and escalate. Remove documentation, canned macros, and CRM screens that still encourage collecting answers.

## 12. Migration Experience and Notifications

### 12.1. Inviting Enrollment While Users Still Have Access

A favorable moment is right after the user completes appropriate authentication, before they lose their means.

Notification content can be:

> We will stop using security questions starting on [effective date]. Please open Security in your account settings to set up an appropriate recovery method. We never ask you to send security answers via email or chat.

`[effective date]` is a placeholder per actual schedule, not a date established in this lesson.

Interfaces should show users which methods are successfully configured, which still need verification, and how to store backup codes safely. Never force re-entering old answers to delete questions or opt out of that mechanism.

Encourage backup options separated from the primary point of failure. Two copies living solely on one lost phone do not offer the same redundancy as two independent storage locations. Policies must also consider users without smartphones or unable to use a given authenticator type.

### 12.2. After Retiring the Mechanism

Public flow responses can be:

> Security questions are no longer supported. You can continue with an existing recovery method or view the support process.

Do not display lists of enrolled methods, full contact addresses, or an account's migration status before sufficient authorized context exists. OWASP recommends consistent responses for forgot-password requests to reduce account enumeration. [OWASP Forgot Password, Forgot Password Request](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request).

Never send answers back to "remind users before deletion." Never announce "all data has been deleted" if backups and other stores are still being processed on schedule.

### 12.3. Unmigrated Users or Users Who Lost All Means

Provide an easy-to-find intake path explaining required evidence and processing status. Avoid forcing them into a loop to enroll a new means when enrollment itself requires authority they lack.

Support mechanisms should not promise guaranteed account recovery. With insufficient evidence, delays or denials per policy may be needed. A good experience helps users understand next steps and appeal channels while preserving verification requirements.

## 13. Anti-Abuse During Migration

A major transition can increase both legitimate recovery requests and attempts to exploit support.

Controls must be maintained on both new flows and retired endpoints:

- Rate-limit attempts and request creation by target account/identifier, attempt, and access source.
- Rate-limit sending emails or notifications to avoid harassing users.
- Never permanently lock accounts solely because strangers submit many wrong requests.
- Bind tokens to account, purpose, attempt, expiration, and consumed state.
- Grant minimal authority for recovery steps; never auto-create full sessions.
- Notify sensitive changes via established channels.
- Monitor contact address changes immediately before or during recovery.

Single-use codes or tokens must be consumed atomically. Removing KBA while adding an email flow with reusable tokens introduces new risk. Recovery tokens must be random, sufficiently long, securely stored, and invalidated after use. [OWASP Forgot Password, General Security Practices](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#general-security-practices).

Attempt limits cannot reside solely in one node's local cache when multiple instances exist. Creating a new attempt must also not wipe the account's entire backoff history.

Logs must distinguish old client integration errors from failed recovery attempts and attack signals, without recording answers. For retired KBA endpoints, minimal metadata such as client version, route, and result code typically suffices; there is no longer any business reason to store bodies containing secrets.

## 14. Measuring and Handling Rollout Failures

### 14.1. Measuring Both Readiness and Mechanism Blocking

Different metrics answer different questions:

| Metric | Question to answer |
|---|---|
| Share of accounts with confirmed replacement methods | Are users ready to transition? |
| Number of accounts still needing assisted recovery | How much support capacity must be prepared? |
| Number of new grants issued from KBA | Has the backend truly closed the mechanism? |
| Number of KBA-origin artifacts still valid | Does authority still survive across cutover? |
| Old endpoint calls by client/tenant | Which integrations are not yet upgraded? |
| Recovery completion rate and support handling time | How are legitimate users affected? |
| Count of legacy data write paths and remaining data volume | How is stopping collection/disposal progressing? |
| Completion milestones of replicas and backups | Do data disposal claims reflect full scope? |

Zero calls to an old endpoint does not prove the endpoint is blocked: nobody may have called it during the measurement window. Conversely, many `410` responses post-cutover do not imply KBA is still accepted.

Never treat "no takeover alerts" as proof the system is safe. Combine operational telemetry with authorization path verification and test results.

### 14.2. Do Not Reopen KBA to Handle Outages

When the new method experiences an outage, response options can include:

- Pausing migration of additional user cohorts prior to cutover.
- Rolling back to an application version compatible with the disabled KBA policy.
- Fixing or switching to another approved alternative method.
- Pausing sensitive operations and routing to support per policy.

Once a group has retired KBA, reverting to accepting answers is a trust-level change and reopens an attack path. Never let code rollbacks or database restores do that automatically.

Separate application rollbacks from security decision rollbacks. Before downgrading, confirm the old version understands the KBA shutdown flag, policy version, and current schema. If not, do not let that version serve the relevant authorization paths.

Configuration flags capable of reopening the old mechanism are also access paths requiring control. After completion, remove the ability to reopen via routine configuration and delete legacy code per schedule.

## 15. Illustrative Migration Scenario

A hypothetical learning platform has the following groups:

| Group | Illustrative account count | State |
|---|---:|---|
| A | 6,000 | Has eligible and usable independent means |
| B | 3,000 | Can still sign in but lacks suitable backup options |
| C | 1,000 | Has only KBA path left or recovery capability undetermined |

Numbers serve only this lesson, not data from a real system.

Group A can migrate early once backend and related artifacts are handled. Group B is invited to enroll appropriate options after re-authentication. Group C requires deeper triage and assisted recovery preparation; never mark them ready just because an email notice was sent.

A possible rollout sequence:

1. Stop creating new questions, inventory, and finalize policy.
2. Prepare replacement methods, support, and auditing.
3. Confirm Group A's independent means, then close KBA per cohort.
4. Transition Group B through enrolling and verifying backup options.
5. Route Group C; publish closing milestones and handling for cases lacking sufficient evidence.
6. Execute system-wide cutover, revoke related artifacts, and verify every authorization point.
7. Clean up data and remove legacy code/configs.

Suppose someone answered a question successfully pre-cutover and holds an unexpired reset token. Post-cutover, the password change endpoint must reject the token by epoch or revocation mechanism, even if signature and expiration remain valid. Checking only at token issuance leaves the old recovery path alive.

Suppose someone else previously used KBA to add a passkey. Never take that passkey alone as the sole independent evidence to mark migration safe while ignoring provenance. Handle per credential history policy and risk signals in Section 9.

## 16. Scenarios to Verify During Implementation

This is a learning checklist, not test results executed on an application.

| Scenario | Result to prove |
|---|---|
| Newly registered account | Not forced to create questions; no new KBA data |
| Old client submits correct answer | Receives no reset token, grant, or session from the answer |
| Same endpoint with nonexistent account | Response does not disclose profile status |
| Account with passkey chooses fallback | Does not fall back to KBA |
| KBA-created session requests adding credential | Not treated as sufficiently strong independent evidence |
| Proof labeled strong yet having KBA provenance | Policy evaluates entire provenance chain |
| Payload self-asserting `verified=true` or `method=PASSKEY` | Backend does not trust this data as a verification result |
| KBA token issued pre-cutover used post-cutover | Revoked or rejected under current policy |
| Grant issued concurrently with cutover | Does not bypass invalidation decision at consumption step |
| Un-updated node or tenant | No longer capable of granting authority via legacy mechanism |
| Policy or verification service unavailable | Does not fall back to KBA |
| Support agent has an answer matching profile | Cannot grant authority solely from the answer |
| Unmigrated user lacks replacement means | Clear handling path without lowering evidence requirements |
| Deletion job restarts or stops mid-run | Resumable, does not recreate data, and writes no secrets to audit |
| Backup restore from pre-cutover | KBA shutdown barriers applied before serving |
| Rollback to old version | Does not auto-reopen KBA or skip epoch checks |
| Replacement method uses tokens | Tokens remain bound and consumed single-use |
| Dashboard reports zero KBA calls | Direct verification still confirms old paths are rejected |

Tests must observe **actual authority granted or consumed**, not just UI or HTTP codes. A response reporting failure that still dispatched a reset token via email remains a bug.

Accounts and answers in tests must be synthetic data. Never copy real answers from production into fixtures to prove migration.

## 17. Completion Criteria and Reference Documents

An access-control retirement wave is complete when:

- No registration, verification, or support mechanism uses KBA to grant authority.
- Every artifact issuer and consumer enforces post-cutover policy.
- Tokens, sessions, and credentials with relevant provenance have been handled per defined scope.
- Users have published migration or support paths with sufficient operational capacity.
- Rollbacks, restores, old clients, and partners cannot automatically reopen legacy paths.

Data disposal completion is an additional milestone: stopping new writes, processing active stores, tracking backups, and holding evidence accurately reflecting remaining scope. Report the two milestones separately so "no longer used for authentication" is not confused with "every copy deleted."

Primary reference sources:

- [NIST SP 800-63-4 — Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63.html#authenticators): scope of KBA in digital authentication.
- [NIST SP 800-63A-4 — Identity Verification](https://pages.nist.gov/800-63-4/sp800-63a.html#identity-verification): distinguishing routing info from identity verification evidence.
- [NIST SP 800-63B-4 — Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b/events/#account-recovery): recovery methods and requirements.
- [OWASP Choosing and Using Security Questions](https://cheatsheetseries.owasp.org/cheatsheets/Choosing_and_Using_Security_Questions_Cheat_Sheet.html#introduction): notes on legacy scope.
- [OWASP Multifactor Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors): controls for changing factors.
- [OWASP Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): public responses and token lifecycles.

Migration states, epochs, API samples, Java code, and roadmaps in this lesson are illustrative designs. Applying standards requires checking against organizational scope and requirements; this lesson does not by itself certify that a system is compliant or has completed migration.
