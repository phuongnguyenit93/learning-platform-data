# Lost phone number workflow

## 1. Problem to solve

A user can no longer receive SMS messages at their registered phone number. They still know their password and provide a new number that can receive an OTP. Should the system allow changing the number immediately?

If the system only checks the password and an OTP sent to the new number, it may hand the account over to someone who stole the password: the new number is chosen by the requester themselves, so receiving a code there does not prove they are the owner of the existing account. The recovery workflow must separately resolve **authority to modify the account**, **control over the new number**, and **termination of the old number's privileges**.

This lesson belongs to the **Phone Number Recovery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module. Within the scope of designing secure recovery when a user loses their password, MFA, passkey, or authentication device, this lesson focuses on the loss of access to a phone number and its impact on sign-in, account recovery, notifications, and sessions.

After completing this lesson, learners can:

- Distinguish losing a phone number from losing a device, losing a SIM, or temporarily failing to receive codes.
- Choose a recovery branch based on remaining evidence and the account's risk level.
- Design a number replacement process with independent verification, clear states, and handling for concurrent requests.
- Revoke privileges of the old number, manage sessions, and prevent support flows from becoming an MFA bypass path.
- Define completion conditions and test scenarios.

The reference workflow, state names, and data structures in this lesson are illustrative designs. They should be adapted to the product's architecture, authentication methods, and assurance requirements.

## 2. Identifying what the user has lost

### 2.1. Do not equate the phone number with the device

| Situation | What may have been lost | Initial handling approach |
| --- | --- | --- |
| Dead phone battery, no signal, or delayed SMS | Temporary usability | Allow trying a fallback method; avoid automatically turning this into a number change |
| Lost SIM but able to get the same number reissued | SIM or temporary access | Separate carrier handling from the application's authentication decision |
| Number expired and reassigned to someone else | Control over the old number | Stop relying on that number to prove account authority |
| User permanently changes number | Communication channel or SMS factor | Choose a replacement flow according to remaining authentication strength |
| Unauthorized SIM swap or number port-out | SMS reception may belong to someone else | Treat as suspected account compromise and evaluate containment |
| Lost phone containing TOTP and passkeys | Multiple authenticators and possibly sessions | Inventory each credential; changing the phone number does not automatically restore these credentials |

The application does not reclaim a phone number from a carrier on its own. Users may work with their carrier through a separate process, but a claim of "I got my SIM back" or a screenshot of a SIM reissue request does not automatically grant permission to change the application's authentication factor.

Conventional TOTP relies on a secret registered in the authenticator app, not on the phone number. Passkeys rely on cryptographic credentials; losing a phone number does not automatically mean all passkeys are lost. You must check remaining security keys, other devices, or access to synced credentials, while also considering whether the sync account itself depends on the lost number.

### 2.2. Inventorying the roles of a phone number

| Role | Risk if the old number remains trusted | What must be updated on replacement |
| --- | --- | --- |
| Sign-in alias | The holder of the number can initiate account-related flows | Alias binding according to policy |
| SMS or voice factor | Someone else receives authentication codes | Authenticator binding, active challenges, and usable status |
| Recovery code destination | Could create a password reset or MFA reset path | Recovery channel and pending recovery grants |
| Security notification channel | Account information continues going to someone else | List of channels authorized to receive each notification type |
| Profile or business contact info | Could leak information or contact the wrong person | Update within the scope permitted by the user and defined by the product |

A single `phone_number` column in a profile may be used by multiple systems with different meanings. Updating only the display column on a profile page may leave the SMS factor intact in the identity provider. Conversely, replacing an authentication factor does not automatically authorize changing the billing notification number across all related organizations.

An account needs a stable internal ID. A phone number is a mutable attribute or binding, not permanent proof of ownership or an immutable primary key for a human.

## 3. Security principles of the workflow

### 3.1. Three independent verification outcomes

```text
Authorized to modify the account
    + Control of the target phone number
    + Satisfies risk and authenticator lifecycle policies
    = Can activate the change within the approved scope
```

The first outcome must rely on evidence already bound to the account or an approved recovery process. Never use an OTP sent to the new number as proof of authority to add that very number. This is a common circular reasoning flaw.

If a phone number is used for authentication over the public switched telephone network, replacing the number constitutes binding a new authenticator. NIST also notes signals such as SIM changes and number porting when using this channel. See [NIST SP 800-63B-4, Authentication Using the Public Switched Telephone Network](https://pages.nist.gov/800-63-4/sp800-63b.html#pstn).

### 3.2. Invariants to maintain

- Knowing only a username, password, or profile information is not inherently sufficient to replace a second factor on an account that requires MFA.
- An active session may help initiate a case, but authority to change the number requires appropriate and sufficiently fresh authentication grounds.
- An unactivated new number must not be used to prove account ownership within the same case under evaluation.
- Tokens, OTPs, and approvals must be bound to the exact account, tenant, purpose, and target number or target revision.
- Changing the target number invalidates previous verifications and approvals associated with the prior target number.
- Do not turn an unverified anonymous request into an account lock or authenticator deletion command.
- Do not require a user who lost their number to receive an OTP at that very number as the sole condition for recovery.
- Cancelling a request does not automatically restore trust in a number already determined to be lost or compromised.
- Do not open a full login session merely because a user completed a narrowly scoped recovery step.

OWASP recommends re-authenticating when changing MFA factors rather than relying solely on an active session, while also considering risk and independent notifications. These principles apply directly to the number replacement decision in this lesson. See [OWASP Multifactor Authentication Cheat Sheet — Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

## 4. Branching based on remaining evidence

### 4.1. Reference decision tree

```mermaid
flowchart TD
    A[User can no longer use registered number] --> B{Only a temporary code delivery failure?}
    B -->|Yes| C[Try fallback method or troubleshoot channel]
    B -->|No or suspected compromise| D{Remaining authenticator meets required level?}
    D -->|Yes| E[Re-authenticate then initiate number replacement]
    D -->|No| F{Approved combination of recovery evidence available?}
    F -->|Yes| G[Execute recovery and grant scoped replacement authority]
    F -->|No| H[Support review or re-verification per policy]
    H --> I{Sufficient evidence linking to existing account?}
    I -->|No| J[Do not approve replacement; explain next options]
    I -->|Yes| G
    E --> K[Verify new number and assess risk]
    G --> K
    K --> L[Wait or additional approval if required by policy]
    L --> M[Activate new number, revoke old privileges, and control sessions]
    M --> N[Sign in again and configure fallback methods]
```

The support branch is a criteria-based verification process, not a button to bypass security requirements. If there is insufficient evidence to link the requester to the existing account, the system may be unable to recover it safely. The design must accept that outcome rather than transferring authority based on the most persuasive story.

### 4.2. Method selection matrix

| What does the user still have? | Evidentiary value | Handling approach in reference design |
| --- | --- | --- |
| Another authenticator meeting the required level | Can prove authority using a registered method | Re-authenticate for the number replacement action and proceed to verify the new number |
| Password and valid saved recovery code | May be an accepted combination under policy | Verify exact code type, scope, one-time use state, and assurance level |
| Password only | Proves knowledge factor if correct | Do not automatically allow dropping the SMS factor of an MFA account; require another recovery branch |
| Previously established email channel | May receive recovery evidence per policy | Evaluate evidence combination and dependency on the old number; do not treat every email OTP as sufficient on its own |
| Active session without ability to re-authenticate | Indicates current session authority | Allow initiating or viewing instructions within permitted scope; do not automatically grant replacement authority |
| Only the new number and an OTP sent to it | Proves ability to receive codes at the target channel | Does not prove authority to modify the existing account |
| Only identity documents and profile info | May support a designed process | Requires a link back to the original profile; do not auto-approve solely from document photos |

When applying NIST guidance, choose methods based on the authentication assurance level and the established identity proofing level; requirements are not identical for all accounts. For example, at AAL2, the guidance outlines combinations of recovery codes or a code combined with a remaining authenticator, as well as the option to re-verify when initial identity evidence exists. See [NIST SP 800-63B-4 — Recovery Requirements by IAL/AAL](https://pages.nist.gov/800-63-4/sp800-63b.html#recovery-requirements-by-ialaal).

Do not infer that "receiving two codes" constitutes two independent pieces of evidence. If an email inbox, passkey sync account, and support app can all be recovered using only the lost phone number, they share a single point of failure. The workflow must consider this dependency when selecting evidence.

## 5. Detailed workflow from intake to completion

### Step 1 — Receive the request without changing privileges

Let the user choose a reason such as permanent number loss, lost device, or suspected number compromise. Collect only the information needed to select a branch; a user's claim is evaluation context, not authentication evidence.

If started from an unauthenticated screen, use responses that limit account enumeration. Do not return account lists, full old numbers, MFA status, or fallback channels simply because a caller enters a phone number or email.

The server generates an unpredictable `recovery_id` to bind the case, set an expiration, enforce rate limits, and record the policy version. A case ID is not an access credential: knowing the ID must not allow viewing data or resuming someone else's case.

At this stage, do not modify the profile number, remove MFA, or revoke sessions merely because someone submitted a request. Signals of suspected compromise can be routed to a separate incident response process with appropriate report verification criteria.

### Step 2 — Prove authority over the account using a still-trusted channel

Prioritize another registered authenticator capable of meeting the action's requirements, such as a security key, an appropriate passkey, or a password combined with a still-controlled backup TOTP. The server verifies the authentication result and never trusts an `mfa_verified=true` flag sent by the client.

If using a recovery code, verify a previously issued code or an approved recovery code issuance flow. Consume one-time codes atomically; a single code must not be used in parallel across two cases. Issuing replacement code sets must follow policy so the old set cannot continue granting unexpected authority.

If support-assisted re-verification is needed, agents must use the case record and approved methods. Never use date of birth, old phone number, public history, or easily guessed security questions as the sole reason to remove MFA. Never ask users to send secrets, OTPs, or document copies through arbitrary chat channels.

For accounts that have never been bound to a real-world identity, a genuine ID document may prove the identity of the person holding the document, but it does not link them to the pseudonymous account. Never fabricate that link while handling a request.

### Step 3 — Grant narrowly scoped recovery operation authority

After accepting the evidence, issue a temporary grant solely for performing the approved action, such as `phone_binding:replace` for one account and one case. This grant must not allow broad reading of personal data, transferring funds, creating API keys, removing all MFA, or changing the email address.

The temporary grant must have an expiration, be revocable, and be checked on the server. If using cookies, design cookie protection and CSRF defenses for state-changing operations. If using bearer tokens, protect them from URLs, referrers, logs, and inappropriate client-side storage.

A case may outlive the operation grant. When the grant expires, the user must continue through a defined verification or secure continuation mechanism. Never issue a new grant solely from a `recovery_id`, new number, or support ticket. If no suitable proof method remains, route to additional review rather than extending tokens indefinitely.

### Step 4 — Verify the new number without activating sign-in privileges

Allow entering the target number only after appropriate change-initiation authority exists. Normalize it according to the formatting and numbering scope supported by the product; check code delivery capability per policy, but never treat syntax validation as proof that the user controls the number.

Send a confirmation code to the new number. The challenge must be bound to the account, tenant, `recovery_id`, normalized target number, new-number confirmation purpose, and target revision. A code sent for case A must not be accepted in case B, even if both screens display the same number.

The code must have an appropriately short lifetime, attempt limits, and single-use acceptance. Resending a code must not infinitely reset the guessing budget or SMS budget. A provider reporting "sent" does not prove the user received the code; only the server verifying the exact challenge marks control over the target channel at that point in time.

If the number is already linked to another account, apply the collision policy. One product may allow shared numbers while another requires uniqueness. In either case, never automatically merge accounts, transfer ownership of the other account, or delete someone else's binding simply because the requester received an OTP at the current number.

### Step 5 — Assess risk and select activation mode

Combine available signals that are permitted for processing: recent phone or email changes, anomalous sign-in sessions, recovery frequency, automation indicators, account type, administrative privileges, and telecom signals when obtained from a legitimate source. Having no SIM swap data does not mean the number has not been compromised.

Outcomes may include allowing continuation, requiring additional evidence, placing in a waiting period, routing to support, or denying. Record reason codes and the policy version so decisions remain explainable.

A waiting period, if used, creates an opportunity to detect unauthorized changes; it does not turn weak evidence into strong evidence. Do not set a single fixed duration as a "universal security standard" for all applications. During the waiting period, the new number must not become an active sign-in or recovery method.

If there are sufficiently reliable grounds that the old number is lost or compromised, suspend or revoke its privileges under the compromise handling policy rather than keeping it active just to wait for the new number's activation. That decision may have a different evidence threshold than approving the addition of a new number; define it separately to balance containment against the risk of wrongful lockout.

### Step 6 — Notify and enable safe response

Send notifications via established, still-appropriate independent channels, such as a verified email or another trusted device. Include the change type, timestamp, pending or completed status, and how to report if the request is unrecognized.

Do not use the new number as the sole independent notification channel for adding itself. When the old number is reported lost or at risk of belonging to someone else, avoid sending secrets or sensitive account information to it. If policy requires a minimal notice to the old channel, separately evaluate its content and the privileges of any included link.

A "not me" notification may open a report or a temporary hold workflow per policy. It must never become a sign-in link, an unconditional button to restore the old number, or a permanent account lock triggered by a single GET request. Also consider email scanners that automatically follow links.

### Step 7 — Re-check and execute the switch

Immediately before activation, re-check operation authority, case state, target number, evidence freshness, approval requirements, allowed activation time, and the account's security revision. If email, authenticators, or related data changed during the wait, re-evaluate rather than mechanically relying on an old approval.

If the waiting period exceeds the trust window of the new number verification result, re-verify according to policy before activation. Do not let an OTP received days ago automatically prove the requester still controls the number.

Within the approved scope, transition the new number to active status; remove the authentication and recovery privileges of the old number; invalidate superseded challenges and temporary grants. Also update sign-in aliases and related channels if they are part of the same authorized change.

Do not mark the case completed if the identity provider still trusts the old number while the application only updated a profile field. Across multiple services, maintain an intermediate state and access restrictions until all mandatory safety conditions have taken effect.

### Step 8 — Control sessions and strengthen recovery readiness

Apply the session policy according to the evaluation outcome. If account or device compromise is suspected, old sessions and refresh tokens can preserve an attacker's access even after the number changes. The reference workflow with an account recovery branch revokes existing sessions upon completion and requires signing in again with an allowed method.

A number change performed by a user who sufficiently authenticated with another authenticator may have a different session policy, but it must still assess risk and rotate or revoke affected privileges. Do not treat every number change case with a single blanket handling level.

Have the user reconfirm security methods, add appropriate fallback options, and store recovery codes safely per policy. Do not automatically enroll a new passkey or delete TOTP merely because the phone number replacement succeeded; each authenticator has its own lifecycle and grounds.

## 6. State model to prevent step skipping

### 6.1. Reference states

| State | Meaning | What is not yet allowed |
| --- | --- | --- |
| `INITIATED` | Case received | Modifying bindings or removing old factors based solely on claims |
| `EVIDENCE_PENDING` | Awaiting account evidence | Using the new number as proof of owning the existing account |
| `EVIDENCE_VERIFIED` | Evidence meets policy for the approved scope | Automatically expanding to arbitrary security changes |
| `NEW_NUMBER_VERIFIED` | Target channel confirmed for the current revision | Using the new number to sign in before activation |
| `CHANGE_PENDING` | Decision made, awaiting activation conditions | Bypassing waiting period or approval via client parameters |
| `FINALIZING` | Executing and reconciling mandatory changes | Reporting completion while old privileges unexpectedly remain active |
| `COMPLETED` | Completion conditions satisfied | Reusing already-consumed replacement authority |
| `MANUAL_REVIEW` | Controlled additional review required | Agents directly editing the DB to bypass conditions |
| `CANCELLED`, `EXPIRED`, `REJECTED` | Case ended without activating the requested change | Continuing to use tokens or approvals from a closed case |

```mermaid
stateDiagram-v2
    [*] --> INITIATED
    INITIATED --> EVIDENCE_PENDING
    EVIDENCE_PENDING --> EVIDENCE_VERIFIED: Evidence accepted
    EVIDENCE_PENDING --> MANUAL_REVIEW: Additional review needed
    MANUAL_REVIEW --> EVIDENCE_VERIFIED: Grounded approval
    MANUAL_REVIEW --> REJECTED: Insufficient grounds
    EVIDENCE_VERIFIED --> NEW_NUMBER_VERIFIED: Exact target number verified
    NEW_NUMBER_VERIFIED --> CHANGE_PENDING: Policy permits
    CHANGE_PENDING --> FINALIZING: Activation conditions met
    FINALIZING --> COMPLETED: Safety conditions reconciled
    CHANGE_PENDING --> MANUAL_REVIEW: New risk signal
    CHANGE_PENDING --> EVIDENCE_VERIFIED: Target number changed and old verification invalidated
    EVIDENCE_PENDING --> EXPIRED
    CHANGE_PENDING --> EXPIRED
    CHANGE_PENDING --> CANCELLED: Cancelled with valid authority
    COMPLETED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
```

The diagram does not list every expiration and cancellation edge. In implementation, define those transitions explicitly for each state. When changing the target number from an already-verified state, increment `target_revision`, invalidate challenges and approvals bound to the old target, and re-verify. If account evidence has also lost trust, return to the appropriate step rather than keeping `EVIDENCE_VERIFIED`.

Case state and old authenticator state are two separate pieces of data. A `CANCELLED` case does not mean the old authenticator has been restored. If suspension of the old number was validly executed, keep that decision until separate grounds exist to change it.

### 6.2. Minimal case data example

```json
{
  "recovery_id": "rec_example_01",
  "tenant_ref": "tenant_example",
  "account_ref": "acct_opaque_example",
  "purpose": "replace_lost_phone_binding",
  "state": "CHANGE_PENDING",
  "case_version": 8,
  "target_revision": 2,
  "expected_auth_revision": 17,
  "old_binding_ref": "binding_old_example",
  "new_phone_ref": "phone_candidate_example",
  "evidence_bundle_ref": "evidence_example",
  "new_number_verified_at": "2026-11-23T08:05:00Z",
  "not_before": "2026-11-24T08:05:00Z",
  "expires_at": "2026-11-26T08:05:00Z",
  "policy_version": "phone-recovery-example-3"
}
```

The timestamps only illustrate representation; they do not prescribe waiting durations, OTP lifetimes, or evidence validity windows for every application. `new_phone_ref` references a protected target number record; the case does not need to copy the plaintext number into every event or queue.

`evidence_bundle_ref` points to a verification result with scope, timestamp, and usage conditions; it is not a permanently valid `verified` flag. `expected_auth_revision` helps detect unexpected security changes. Legitimate changes made by the case itself, such as suspending the old binding, must update the expected revision consistently.

## 7. Tokens, OTPs, and atomic operations

### 7.1. Separating the purpose of each secret

| Component | Function | Key constraints |
| --- | --- | --- |
| Established recovery code | Helps prove account recovery authority | Exact account, combination policy, brute-force and reuse protection |
| Temporary operation grant | Allows continuing the number replacement case | Exact purpose, tenant, account, case, expiration, and scope |
| OTP to new number | Confirms target channel | Exact number and target revision, expiration, attempt limit, single-use |
| Support approval | Authorizes a step per policy | Actor, grounds, scope, and revocability; not replaced by an arbitrary bearer token |
| Sign-in token | Post-authentication access authority | Determined by the sign-in flow or separate session issuance policy |

Generate secrets using an appropriate random source. Do not store authorization tokens in plaintext if the server only needs to check them by digest. For short OTPs, ordinary hashing usually does not prevent offline brute-forcing of the entire code space if data is leaked; use an appropriate storage scheme, such as HMAC verification with a key protected separately from the challenge store, along with online attempt limits.

Never log OTPs, recovery codes, bearer tokens, or session cookies. When resending a code, clearly define which challenge remains valid; do not let multiple codes stay valid indefinitely or reset the guessing budget on every resend.

### 7.2. Activation pseudocode

The following example assumes that bindings, cases, and revocation state at the authoritative source reside within the same transaction boundary. The functions describe business logic, not a copy-pasteable runnable API.

```text
finalizePhoneReplacement(grant, recoveryId, idempotencyKey):
    requireProtectedRequestAndCsrfWhenApplicable()

    begin transaction
        recovery = lockRecovery(recoveryId)
        account = lockAccount(recovery.accountRef)

        authorizeGrantForExactCaseAndAccount(grant, recovery, account)
        assertAuthorizedTenantScope(grant, recovery.tenantRef)

        if completedResultExistsForAuthorizedOperation(idempotencyKey):
            return savedResultWithoutSecrets()

        assert recovery.state == CHANGE_PENDING
        assert recovery.expectedAuthRevision == account.authRevision
        assert serverNow() >= recovery.notBefore
        assert serverNow() < recovery.expiresAt
        assertEvidenceStillSufficient(recovery, account)
        assertTargetVerificationStillValid(recovery.targetRevision)
        assertCurrentRiskDecisionAllowsChange(recovery, account)
        assertTargetBindingPolicySatisfied(recovery, account)

        activateExactApprovedPhoneBinding(recovery)
        revokeOldPhoneRolesInApprovedScope(recovery)
        invalidateSupersededChallengesAndRecoveryGrants(recovery)
        applyRequiredSessionRevocationAtAuthority(account)
        advanceAuthRevisionAndCaseVersion(account, recovery)
        markFinalizingAndSaveIdempotentResult(recovery, idempotencyKey)
        appendOutboxEventsWithoutSecrets(recovery)
    commit

    reconcileRequiredDownstreamEffects(recoveryId)
    markCompletedOnlyWhenRequiredSafetyConditionsHold(recoveryId)
```

Verify authorization before returning an idempotent result so someone guessing a key cannot read another case's outcome. The same key represents only the same bound operation; if the payload changes, the system must reject or handle the conflict rather than silently returning the old result.

Record locking or appropriate version control protects against concurrent requests. Checking on the frontend and updating later is insufficient: a user could change the target number, submit in parallel, or call the final endpoint directly.

If the number update occurs at an external identity provider, a transaction annotation in the application does not make the provider's API part of the database transaction. An orchestrator, idempotency, intermediate states, and reconciliation are required. When compensating, do not automatically restore an old binding already determined to be compromised; keep the account in a restricted state and escalate for handling.

## 8. Managing the old number and sessions in distributed systems

### 8.1. The old number must have no path back into the account

Once the switch takes effect, check the old number across all roles in scope: sign-in, SMS MFA codes, password reset codes, recovery codes, alias lookup, and notification recipients. A number removed from the UI but still present in the password reset flow remains an account takeover path.

Challenges already issued to the old number must no longer grant authority once the corresponding binding is revoked. Check binding status or security revision when verifying a challenge, rather than only checking that the code matches and has not expired.

Caches and data replicas need an invalidation strategy. If a service has not yet received the change event, it must not continue letting the old factor grant authority outside policy. Checking the authoritative source for sensitive operations or temporarily restricting actions during reconciliation may be necessary.

### 8.2. Session revocation must actually take effect

A security version or `security_epoch` can be used to mark old grants as no longer accepted. However, the mechanism only works when enforcement points read and enforce that version. Issued JWTs validated solely via offline signature checks can remain usable until expiration unless an additional revocation mechanism exists.

Separately evaluate browser sessions, refresh tokens, remembered-device tokens, mobile device sessions, and sessions at the identity provider. API keys or service credentials require their own policy; changing a phone number does not inherently revoke every credential type.

In suspected compromise branches, prioritize blocking continued use of the old actor's privileges. Afterward, the user signs in again through the appropriate flow and is asked to confirm critical security changes. Do not treat closing a tab or clearing cookies in the current browser as server-side session revocation.

## 9. Abuse control and protecting the support branch

### 9.1. Preventing account enumeration and SMS flooding

Apply combined rate limits by source, case, resolved account, target number, and total sending cost. An IP is not an identity; one IP may be a shared network, while one actor may use many IPs.

Do not let creating a new case or changing the target number reset all rate limits. Monitor behaviors such as one account trying many new numbers, multiple accounts targeting one number, or one source generating many replacement requests. CAPTCHAs or anti-bot challenges only help resist automation; they do not replace proof of account ownership.

External responses must avoid revealing which account a number is bound to or whether MFA is enabled. Details such as "this number belongs to admin account X" should only appear in role-authorized internal tools, never on public screens.

### 9.2. Preventing social engineering via support staff

- Use a case record with an ID, state, grounds, and policy version rather than ad-hoc decisions in chat.
- Support staff must never ask users to read login OTPs or send recovery codes into a ticket to "check for them."
- Never add the new number as a trusted channel and then use that very number to approve the pending request.
- Never let urgency pressure, executive titles, or public info replace verification conditions.
- For high-risk accounts, apply appropriate approval controls, which may include a second reviewer and separation of duties.
- Store evaluation outcomes and evidence references per data policy; avoid copying identity documents into logs or multiple ticketing systems.

If the organization uses SSO and an identity provider manages phone factors, application support must route or coordinate at the authoritative source. Editing a local user table cannot be treated as resetting the factor at the identity provider.

### 9.3. Cancelling and disputing requests

Allow users with appropriate grounds to cancel a request or report an unauthorized change. A report from an unverified channel can be a signal to review, but it must not automatically grant authority to modify bindings, read case records, or cause a permanent lockout.

If a legitimate request is cancelled after the old number was suspended, the system must provide guidance on keeping or recovering access via still-safe methods. Never silently restore the old number to trusted status just because "the number change was rolled back."

## 10. User experience and notifications

Users need to understand whether the system is verifying their account or verifying the new number. Merging both into one "enter OTP to recover your account" screen causes users to misunderstand the code's authority and makes them vulnerable to reading codes out to others.

| Stage | Content to show | What to avoid |
| --- | --- | --- |
| Branch selection | Option to use another established method if SMS can no longer be received | Requiring a code on the lost number in all cases |
| Account verification | State accepted evidence types and action scope | Promising recovery solely from a new number |
| Target number verification | Code confirms the new number for a specific request | Stating that entering this code completes all steps |
| Waiting for activation | Remaining time or conditions, how to continue, and contact info | Pretending the new number is active before activation |
| Completion | New number within changed scope, which privileges were removed from old number, next sign-in steps | Displaying secrets or sending full details to the old number |
| Insufficient evidence | Explain outcome at an appropriate level and remaining options | Revealing verification answers, internal data, or promising support will bypass checks |

Example message after the target number is verified while still pending:

> The new phone number has been confirmed for this request. The change is not yet active. You can view remaining conditions and continuation instructions in your recovery case.

Example security notification via an independent channel:

> There is a request to change the security phone number on your account. If you did not make this request, open the official app or support page to report it. Never share verification codes with anyone who contacts you.

Message templates must be adjusted to reflect actual state. Email accepted by a provider for delivery does not prove the user was successfully notified; the system must track delivery failures and handle them per policy.

## 11. Operational evidence to retain

Record milestones sufficient to reconstruct decisions and actions, for example:

| Illustrative event | Purpose |
| --- | --- |
| `phone_recovery.initiated` | Links request with case, scope, and timestamp |
| `phone_recovery.evidence_accepted` | States evidence type, policy result, and reference in restricted store |
| `phone_recovery.target_verified` | Records target number reference and verified revision |
| `phone_recovery.decision_recorded` | Explains allow, wait, deny, or escalate to support |
| `phone_recovery.old_binding_suspended` | Records separate containment decision if taken |
| `phone_recovery.activation_started` | Indicates the system began the switch |
| `phone_recovery.completed` | Confirms completion conditions took effect |
| `phone_recovery.cancelled` / `expired` | Explains termination without activation |
| `security.sessions_revoked` | Records applied revocation scope per policy |

Common fields may include event ID, timestamp, tenant, restricted account reference, recovery ID, actor, prior/new state, case version, and policy version. Clearly distinguish an unauthenticated requester from a verified account owner. Never include plaintext numbers, OTPs, or tokens in every log line.

Reconcile events with business state; a "completed" log emitted before commit does not prove the change occurred. An outbox within the same transaction can durably store events before forwarding to a central store; consumers must handle replays and late-arriving events.

Monitor case drop-off rates at each step, new-number verification errors, SMS volume, cases stuck in `FINALIZING` too long, and disputed recovery rates. Completion metrics need a clear denominator; the number of OTPs sent is not the number of accounts recovered.

## 12. Two end-to-end examples

### 12.1. Lost number but retains an independent authentication method

Lan can no longer use her old number but still has her password and a registered security key. The old number was used for backup SMS and recovery codes.

1. Lan opens the "No longer have access to this number" flow and re-authenticates with a combination accepted by the system.
2. The server records replacement authority for that exact account, then allows entering the new number.
3. Lan receives and enters the new number confirmation code. The new number does not automatically become an active factor at this step.
4. The system evaluates risk and executes the defined activation policy. Even if no waiting period is required, it still goes through server-side state transition checks.
5. When the change takes effect, the system revokes the old SMS binding and recovery channel within scope, invalidates related challenges, and applies the session policy.
6. Lan checks her fallback methods and receives a notification via an established independent channel.

In this scenario, there is no need to remove the security key or reset the password just to change the number. If policy treats this as a binding replacement after sufficient authentication, apply that branch rather than assuming every number change means losing all account credentials.

### 12.2. Lost number and no second factor remains

Minh has his password but lost the phone containing his SIM and TOTP app. Minh also has no saved recovery codes. The email address provided in the ticket is a new address never previously attached to the account.

Agents cannot use the new email and an OTP to the new number as two sufficient pieces of evidence to remove old MFA: both channels were just introduced by the requester. They check whether the account has any pre-established recovery options, recovery contacts, or suitable initial identity verification grounds.

If a valid recovery path exists, Minh completes that path before being granted authority to replace the number and re-enroll lost authenticators within scope. If evidence is insufficient, the request is not approved. Knowing the password, display name, and old number does not rule out that those details were leaked.

If the device was stolen and sessions remain open, a successful number replacement still has not addressed the full risk. The process must also evaluate on-device credentials, session grants, and unauthorized security changes before considering account recovery complete.

## 13. Workflow test matrix

| Scenario | Expected outcome |
| --- | --- |
| Password and OTP to new number only | Does not automatically remove old MFA if policy requires additional evidence |
| Valid authenticator of sufficient level remains | Has a number replacement path without requiring an OTP on the lost number |
| Two requests use the same recovery code | Code is consumed atomically; does not grant two unexpected privileges |
| Using a challenge from another account or tenant | Rejected even if the OTP or target number matches |
| Changing target number after entering OTP | Verifications and approvals tied to the old target are invalidated |
| Repeatedly resending codes or creating new cases | Does not infinitely reset guessing and sending budgets |
| Calling activation endpoint directly | Server enforces all state, authority, and policy checks |
| Requesting activation before `not_before` | Cannot activate merely by altering time or client parameters |
| Evidence or target number verification is too old | Requires appropriate refresh step; does not extend tokens indefinitely |
| Authenticator or email changes during wait | Detects security revision change and re-evaluates |
| New number already linked to another account | Handles collision per policy; does not auto-merge or transfer ownership |
| Old number suspended then case cancelled | Does not automatically restore the old untrusted binding |
| Identity provider update fails or event is delayed | Maintains intermediate state, reconciles, and restricts appropriately |
| Old access token not yet expired after revocation | Enforcement points apply the published revocation policy |
| Profile updated only while old SMS binding remains | Does not mark `COMPLETED` when mandatory conditions are unmet |
| Scanner opens notification link | Does not auto-change number, cancel security controls, or create a session from GET |
| Support agent lacks sufficient privilege | Cannot approve, read evidence, or modify bindings outside assigned duties |
| Token or OTP appears in logs or tickets | Prevented or handled under leak procedure; secret logging is not treated as normal |

Test against controlled accounts, target numbers, and code delivery channels. Verify API results, state in the authoritative source, access privileges using the old number, and session validity; UI notifications alone do not prove the workflow is secure.

## 14. Common design mistakes

| Mistake | Why it is dangerous | Design-level fix |
| --- | --- | --- |
| "Receiving OTP on new number proves ownership" | Attackers can supply a number they control | Verify account authority before granting replacement authority |
| "Active session allows changing MFA" | Sessions can be stolen or have insufficient assurance | Re-authenticate and verify evidence scope and freshness |
| Requiring old-number OTP in every case | Creates a dead end when the number is lost, or hands access to a recycled-number holder | Provide fallback branches and independent recovery |
| Relying on a waiting period alone | Attackers can still win after waiting long enough | Combine appropriate evidence, notifications, and re-checks |
| Re-enabling the old number upon cancellation | Restores access to a compromised or reassigned channel | Separate case lifecycle from binding trust state |
| Updating number in app while missing identity provider | Old factor continues granting access elsewhere | Switch at the authoritative source and reconcile across services |
| Resetting all MFA when only replacing a number | Widens blast radius and deletes still-safe factors | Modify only credentials and privileges within the approved scope |
| Agents editing the DB directly for speed | Bypasses conditions, versioning, and evidence | Operate through authorized workflow with audit and approval controls |

## 15. Completion conditions to verify

A number replacement in the reference workflow is considered complete only when:

1. Authority to perform the change has been verified per account policy and within exact scope.
2. The new number matches the approved target and has verification results still meeting requirements at activation.
3. Authentication, recovery, and alias privileges of the old number within scope have been revoked or updated properly.
4. Superseded tokens, challenges, and approvals can no longer grant unexpected authority.
5. Session conditions and mandatory effects at the authoritative source have taken effect; remaining sync failures are not masked by a success message.
6. The user is notified via appropriate channels, with instructions to report unauthorized changes and guidance on signing in next.
7. Decision evidence and state transitions are recorded sufficiently for investigation without leaking secrets.

The secure outcome is that account authority continues to rest on trustworthy evidence, the new number is bound for the exact intended purpose, and the lost number is no longer a path back into the account.
