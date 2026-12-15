# Password Reset Eligibility

## 1. Password Reset Eligibility Is an Authorization Decision

**Password reset eligibility** is the set of conditions a system must evaluate before allowing a password change through a recovery flow. This decision answers the question: given the current account, evidence, security state, and policy, is the requester permitted to reset that specific credential?

In the **Password Reset** chapter, it is important to distinguish between accepting a request and actually allowing a password change. A "Forgot password" form may be open to anyone, but that does not obligate the server to issue a token or change the password for every submitted identifier.

Within the scope of `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, the goal is to restore access when a user loses a password, MFA, passkey, or authentication device, while reducing the risk of account takeover. Therefore, password reset eligibility must work in coordination with risk evaluation, identity verification, single-use tokens, abuse prevention, and login session controls.

A valid token is important evidence, but it is not an unconditional promise that the account will always be allowed to reset its password. While a token is still valid, the account may be suspended, switched to mandatory SSO, have its recovery channel changed, or complete another password change. Permission to execute must be re-evaluated at the time the change is committed.

For example, An receives a password reset link at 09:00. At 09:03, the organization switches An's account to a mechanism that only allows sign-in through an identity provider. If An opens the link at 09:05, the system must not recreate a local password path simply because the token has not expired.

After this lesson, learners will be able to identify the conditions that must be checked, design internal decision outcomes, handle different account states, and ensure that reset permission does not inadvertently become a way to bypass other protection mechanisms.

## 2. Identifying the Exact Operation Being Requested

Not every operation that assigns a new password is a password reset.

| Operation | Context | Condition to Distinguish |
|---|---|---|
| Change password while signed in | The user proactively changes a secret they still know or still have an appropriate authentication method for | Requires re-authentication for a sensitive action per policy |
| Reset forgotten password | Current password cannot be used; different recovery evidence is needed | Cannot require entering the forgotten password; must have a sufficiently trustworthy alternative verification mechanism |
| Set initial password | The account does not yet have a password credential | Registration or activation of a new method, not implicitly a reset |
| Add a password to a passkey-only account | Creating an additional authentication path | Requires a method enrollment policy and an assessment of the impact on protection level |
| Handle lost MFA or device | The password may still exist, but another factor is missing | Changing the password must not be treated as verifying permission to remove MFA |
| Recover an SSO account | The identity provider manages the password | Must route to the authority that manages the credential |

If the system shares one endpoint across multiple actions, the granted permission must still be strictly scoped. A token for `RESET_PASSWORD` must not be usable as a token for `DISABLE_MFA`, `CHANGE_RECOVERY_EMAIL`, or `REGISTER_PASSKEY`.

Similarly, permission to reset a password does not mean the account is immediately signed in, has all application permissions restored, or has an organizational suspension overturned.

## 3. Three Points Where Eligibility Must Be Evaluated

### 3.1. Request Intake

This is when someone submits an identifier into the forgot-password form. The sender could be the account owner, someone who mistyped, or an adversary. The system checks formatting, abuse limits, and routing while avoiding disclosing whether the account exists.

The public result at this step should only acknowledge receipt neutrally. It must not become an API that reveals "this address has a local password," "this account is locked," or "MFA is enabled."

### 3.2. Issuing a Recovery Challenge or Proof

The server internally determines that a matching account exists, the reset mechanism is supported, policy allows opening the flow, and a trustworthy channel exists to deliver the challenge. Only then should it generate a token, send a challenge, or direct the user to another verification step.

Sending a link to a verified channel is a step in the protocol. Merely entering an email address in a form does not prove the sender controls that mailbox. Completing the challenge is what can provide the corresponding proof.

### 3.3. Committing the New Password

Before writing, the system must verify the proof, check single-use validity, and re-evaluate account eligibility against the current state. Do not rely solely on the decision made when the token was issued.

| Phase | Question the Server Must Answer | What Cannot Yet Be Inferred |
|---|---|---|
| Intake | Can this request be processed without abuse? | That the sender is the account owner |
| Proof issuance | Is there an allowed recovery path for this account? | That the sender has completed the proof |
| Commit change | Does the current proof grant sufficient authority for the exact operation? | That all other factors or all sessions have already been handled |

A design might name the internal decisions `canAcceptRequest`, `canIssueChallenge`, and `canCommitReset`. Do not collapse them into a single client-decided `canReset` flag.

## 4. Condition Groups That Must Be Evaluated Together

### 4.1. Target Account and Credential

The server must identify the exact account, the exact tenant if applicable, and the exact credential it manages. The same email across two organizations does not represent the same security principal.

The password credential must exist, or creating a new one must be explicitly permitted by a different flow. Do not use the reset endpoint to silently add a password to an account that never supported this method.

### 4.2. Lifecycle State

The account state indicates whether it is active, pending activation, suspended, pending deletion, or deleted. Each state needs an explicit reset policy, not just an `active == true` check applied to every situation.

### 4.3. Recovery Channel and Proof

It is necessary to know where the proof came from, whether it was completed, whether it is still valid, which account it is bound to, and whether it is sufficient for the intended action. A recently added or modified channel may need to be treated differently from a previously verified one.

### 4.4. Authentication and Organizational Policies

Policy may mandate SSO-only, disallow self-service reset for a group of accounts, require additional proof, or route to an administrative workflow. These conditions must be enforced on the server, even when the UI does not display a forgot-password button.

### 4.5. Risk and Security Holds

A post-incident hold, signs that a recovery channel was compromised, or suspicious security changes can make ordinary proof insufficient. However, elevated risk does not necessarily lead to a permanent ban; the outcome might be requiring additional proof, applying a controlled delay, or rerouting.

### 4.6. Concurrent Validity

Even when each condition was once true, the system must ensure they remain true when writing the password. Used tokens, changed credential versions, or newly effective policies must be observed before committing.

A conceptual expression for the final phase is:

```text
allowCommitReset =
    correct principal and target credential
    AND reset action is supported by current policy
    AND lifecycle state permits that action
    AND no hold applies to the action
    AND proof is sufficient, unexpired, and unused
    AND binding versions still match
    AND request passes abuse controls
```

This is a mandatory conjunction of conditions. Do not add a "low risk score" to compensate for an already-used token or an account that is no longer permitted to have a local password.

## 5. Account State Matrix

The matrix below is an illustrative policy for design, not a mandatory rule for every product.

| State | Potentially Appropriate Handling | What to Avoid |
|---|---|---|
| Active, has local password | Allow opening reset flow when suitable channel and proof exist | Allowing password change merely from knowing the identifier |
| Expired password | May allow reset or route to an allowed update flow | Confusing password expiration with an account suspension |
| Sign-in rate-limited due to failed attempts | May still allow recovery per policy | Letting an outsider-induced lockout block every recovery path for the owner |
| Suspended by administrator | May block reset, or allow changing the secret while keeping the suspension, depending on policy | Automatically re-enabling sign-in access after reset |
| Under incident security hold | Require incident handling or additional proof per the hold | Treating a token issued before the hold as an automatic exemption |
| Pending verification or activation | Route to the appropriate activation workflow | Using reset to bypass missing registration requirements |
| Pending deletion | Enforce dedicated recovery and deletion policies | Silently canceling the deletion request just because a forgot-password request arrived |
| Deleted | Do not reset a principal whose lifecycle has ended | Recreating the account or restoring access from an old token |
| SSO-only | Route to the credential authority per policy | Creating a local password to bypass SSO |
| Passkey-only | Use an allowed method recovery or enrollment flow | Turning forgot-password into a way to add a password disallowed by policy |

A distinction to maintain is **eligibility to change the password** versus **eligibility to sign in**. An organization may want a suspended user to replace a compromised secret while still denying access. If the product supports that, the two decisions must be represented separately rather than sharing a single status flag.

The reason codes in the matrix are for internal handling. Do not expose raw account state in the public response of a forgot-password form.

## 6. Local Passwords, SSO, Passkeys, and Hybrid Accounts

### 6.1. Only Reset Credentials Under the Service's Authority

For accounts using an identity provider, the application might maintain only an internal user record without managing a password. That record does not grant authority to set a local password.

If an organization enforces SSO, a leftover local reset path can bypass the organization's centralized policies. The system must check the current authentication model on the server side, not merely hide a button in the UI.

Having had a local password in the past is also not enough. Configuration may have migrated to SSO; old tokens must not resurrect a disabled method.

### 6.2. Accounts with Multiple Methods Require Per-Method Decisions

An account might be allowed to use a password, passkey, and SSO together. In that case, the system must specifically determine whether the password method is still enabled and permitted to be reset. Do not apply a blanket rule like "if SSO exists, always forbid reset" or "if a password exists in the database, always allow reset" to all hybrid accounts.

If a passkey is still usable, the system may use it as re-authentication proof per policy. If the passkey is lost, do not automatically downgrade the proof requirement to merely knowing an email address.

### 6.3. One Identifier Can Map to Multiple Accounts

In multi-tenant systems, the same email may appear in different accounts. The flow must determine the tenant from a trustworthy context or provide an appropriate organization selection step, while avoiding disclosing membership to unauthorized parties.

Tokens must be bound to the identified principal and target credential. Do not let the client modify `tenantId`, `accountId`, or the delivery address to transfer reset authority to another account.

## 7. What Proof Can Make a Requester Eligible?

### 7.1. A Contact Channel Does Not Imply Ownership

An email address in a profile may be unverified, stale, or recently changed. A non-empty email field is not enough to treat it as a trusted recovery channel.

The server must identify a channel that is registered and permitted for recovery. Do not accept an arbitrary address in the request and send a token there just because the sender claims they lost access to the old email.

If channel replacement is allowed when access is lost, that is a separate verification flow. Allowing a channel change first and immediately using the new channel as reset proof can create a self-confirming loop without independent evidence.

### 7.2. Proof Must Match the Risk of the Action

| Proof or Situation | Potential Value | Limitations to Consider |
|---|---|---|
| Completing a challenge sent to an allowed recovery email | Demonstrates ability to receive proof via that channel at the time of execution | Does not guarantee the mailbox is controlled solely by the owner; trust level depends on threat model |
| Usable registered authentication method | Can provide strong proof for re-authentication | Must verify correct principal, recency, and method requirements |
| Valid backup code | Can assist recovery within its granted scope | Single-use secret; a compromised code can also be used by an adversary |
| Active signed-in session | Indicates an existing authenticated state | A stolen cookie does not by itself prove authority to change the password |
| Biographical details or security questions | Information the requester can provide | Easily known or guessed; not sufficient by default to replace sensitive factors |
| Identity-verification support workflow | Can handle loss of all methods | Requires criteria, authorization, auditing, and impersonation controls; staff must not arbitrarily bypass policy |

No single proof applies uniformly to all accounts. High-impact accounts, recently changed recovery channels, or ongoing incidents may require stricter conditions.

### 7.3. Lost Password and Lost MFA Are Two Different Problems

A system may allow resetting a password via an appropriate channel while still requiring MFA at the next sign-in. Thus, having active MFA is not required before resetting a password under every policy.

However, if the user has also lost MFA, completing the password reset does not fully resolve access. They must be directed to an appropriate MFA recovery flow; do not automatically disable MFA to make the password flow appear complete.

If a policy requires additional MFA before reset due to risk level, the system must provide a path for users who genuinely lost that factor. This path requires commensurate verification, not a bypass button.

### 7.4. Never Let the Client Self-Declare Proof Level

Fields like `emailVerified`, `mfaPassed`, `riskScore`, or `isOwner` from the client are not authoritative sources. The service must read server-protected verification results or validate signed, properly scoped proof with replay protection.

A reference to a recovery session is also not sufficient on its own. The server must check which steps that session has completed, whether it has been revoked, and whether it still matches the account state.

## 8. Designing Internal Decision Outcomes

A boolean flag is usually insufficient to orchestrate the workflow. An internal outcome set like the following can be used:

| Outcome | Meaning | Handling |
|---|---|---|
| `ALLOW_CHALLENGE` | Eligible to open a recovery challenge | Issue proof via an allowed channel and scope |
| `REQUIRE_ADDITIONAL_PROOF` | Current proof is insufficient | Require an additional verification step permitted by policy |
| `ROUTE_TO_IDENTITY_PROVIDER` | Service lacks authority to reset this password | Redirect to the identity provider flow within publicly allowed context |
| `ROUTE_TO_CONTROLLED_RECOVERY` | No suitable self-service path remains | Route to a controlled recovery workflow |
| `DEFER` | Temporarily disallow operation, with conditions or review window | Apply bounded delay and appropriate guidance |
| `DENY` | Action unsupported or blocked by mandatory condition | Do not grant execution permission |
| `ALLOW_COMMIT` | Eligible to write the new password at the final step | Execute only within an atomic check-and-update boundary |

Outcomes can carry a reason code, policy version, missing proof, and post-reset session conditions. Do not use `ALLOW_CHALLENGE` to skip evaluating `ALLOW_COMMIT`.

Mandatory rules should have a clear order. For example, check supported actions and holds before evaluating whether risk can be mitigated by additional proof. Do not let a "familiar device" rule override a security hold.

What information is displayed to the user must be decided separately based on the current level of verification. Internal reason codes should not automatically become public messages.

## 9. API Contracts Must Not Leak Account Eligibility

### 9.1. Public Interface Only Accepts Requests

An illustrative contract:

```http
POST /password-reset/requests
Content-Type: application/json

{
  "loginIdentifier": "<user-identifier>"
}
```

The response can use the same shape for syntactically valid identifiers:

```json
{
  "message": "If an eligible recovery flow exists, instructions will be sent via the registered channel."
}
```

Do not return public fields such as:

```text
accountExists = true
hasLocalPassword = false
accountSuspended = true
recoveryEmail = <full-address>
canReset = true
```

Differences in HTTP status codes, body structure, processing time, or per-account rate-limit behavior can leak information even when the wording is identical. Processing and responses must be designed to minimize observable differences; simply adding a fixed delay is not guaranteed to solve the problem.

Source-based rate limits may be communicated per policy, but should not reveal that an account exists merely because that specific account hit an internal threshold. Requests can be accepted with a neutral response while suppressing further proof issuance behind the scenes.

### 9.2. Do Not Let Unverified Callers Choose a Weaker Path

The client can send action intent or UI context, but must not choose the security policy. Fields like `skipMfa`, `forceLocalPassword`, or `ignoreAccountLock` must never become eligibility conditions.

If the system displays organization-specific SSO guidance, ensure the organization context is permitted to be public. Do not reveal that someone is a member of a tenant simply because an outsider entered their email.

### 9.3. Opening a Link Is Not Completing a Reset

Mail scanners and browsers may visit links before the user does. A `GET` request should not change the password, automatically unlock the account, or consume the final reset authority.

Writing the password requires an explicit state-changing request protected appropriately with session and anti-CSRF mechanisms. Secret tokens must not appear in logs, analytics tools, or data forwarded to third parties on the reset page.

## 10. A Valid Token Whose Conditions May Have Changed

### 10.1. Binding Proof to Target Object and Versions

A challenge record might include:

```text
password_reset_challenge:
  challenge_id
  token_verifier
  account_id
  tenant_id
  credential_id
  action = RESET_PASSWORD
  credential_version_at_issue
  recovery_epoch_at_issue
  recovery_channel_id
  recovery_channel_version_at_issue
  policy_version_at_issue
  issued_at
  expires_at
  consumed_at
```

The server stores only a token verifier under an appropriate protection design and never logs plaintext tokens in audit records or logs. Tokens must be unpredictable, time-limited, and specifically scoped. The attributes above are an example data model; not all of them should be sent to the browser.

`policy_version_at_issue` is useful for traceability, but the final decision must still use the current policy. The system may invalidate tokens when relevant policies change or require additional steps under the new policy. Do not assume every minor configuration change must block every token; compatibility and revocation rules must be stated explicitly.

### 10.2. Changes That Require Re-Evaluation

- The password was already changed or reset through another flow.
- The recovery channel was changed, revoked, or marked untrusted.
- The account was suspended, reached end of lifecycle, or was placed under a security hold.
- Policy switched to mandatory SSO or disabled the password method.
- Intermediate proof or the recovery session was revoked.
- A new additional verification requirement applies to pending operations.

Token expiration only bounds the usage window. It does not replace checking these changes.

### 10.3. Do Not Use Stale Reads to Authorize Writes

Final eligibility must be checked against an authoritative source with appropriate consistency. A cache still holding an "active" status after an account has been blocked must not be used to allow a reset.

If policy resides in a separate system, a versioning or coordination mechanism is needed to ensure decisions are not used after an effective change. Do not evaluate once at the start of the request and then write regardless of version changes.

## 11. Transaction Boundary for the Final Decision

The illustrative flow below focuses on reset eligibility. Password quality checks, hashing schemes, and resource protection must be implemented using appropriate system mechanisms.

```text
completePasswordReset(request):
    validateRequestShapeAndApplyAbuseControls(request)

    # Use token only to locate the challenge; do not grant write authority yet.
    challengeRef = locateAndPrecheckChallenge(request.token)
    validateNewPasswordPolicy(request.newPassword)

    # Perform resource-intensive work outside lock duration when possible.
    candidateHash = derivePasswordHash(request.newPassword)

    transaction:
        account = lockAccountSecurityState(challengeRef.accountId)
        credential = lockCredential(challengeRef.credentialId)
        challenge = lockChallenge(challengeRef.challengeId)

        verifyTokenAndChallengeAgain(challenge, request.token)
        require(challenge.action == RESET_PASSWORD)
        require(challenge belongs to account and credential)
        require(challenge is not expired and not consumed)
        require(challenge.credentialVersion == credential.version)
        require(challenge.recoveryEpoch == account.recoveryEpoch)
        requireRecoveryChannelBindingStillValid(challenge, account)

        policy = readAndGuardCurrentApplicablePolicy(account)
        evidence = loadCurrentVerifiedEvidence(challenge, account)
        decision = evaluateCommitEligibility(
            account, credential, policy, evidence,
            authoritativeServerTime()
        )
        require(decision == ALLOW_COMMIT)

        updatePasswordHash(credential, candidateHash)
        incrementCredentialVersion(credential)
        markChallengeConsumed(challenge)
        applyRequiredSessionRevocationState(decision, account)
        insertCommittedResetAuditAndNotificationOutbox(account)

    return completionWithoutAutomaticLogin()
```

This is pseudocode, not a complete implementation. Initial checks avoid wasting resources on obviously invalid tokens; they do not replace re-checking under lock. Expiration must be checked after acquiring locks, not only before.

Related mutation flows, such as account suspension, authentication method changes, or password changes, must use a compatible coordination mechanism. If only the reset flow locks data while a hold-placement flow updates without following the same rules, decisions based on stale state can still occur.

If policy is managed outside this database, `readAndGuardCurrentApplicablePolicy` needs a mechanism guaranteeing version consistency at the final decision point. Naming a function that way does not automatically create atomicity across two systems.

### 11.1. Two Tokens Both Initially Valid

Suppose two tokens are issued for the same password version. When the first token completes a reset, the password version increments. The second token must be rejected because it no longer matches, even though it has not expired and has not been used.

This mechanism prevents an old link from changing the password again after the owner has already completed recovery. Remaining challenges can be invalidated by version or an equivalent mechanism, rather than marking only the used token.

### 11.2. Concurrent Hold and Reset

The system must define an authoritative ordering. If a hold takes effect before the reset commit point, the decision must reflect it. If the reset completes first, the subsequent hold must still apply to account state and sessions per policy.

This cannot be solved simply by checking `isBlocked` on the first page of the workflow.

### 11.3. Pre-Commit and Post-Commit Failures

If the transaction fails before commit, it must never leave the password changed with the token unconsumed, or vice versa. If the commit succeeds but the response is lost, the token may already be spent; the UI should guide the user to sign in with the new password or start recovery again if needed, rather than blindly retrying the reset.

Success notifications should be emitted from committed events. An email delivery failure after commit is not a reason to restore the old password or resurrect the token.

## 12. Impact on MFA, Passkeys, and Login Sessions

### 12.1. Password Reset Does Not Upgrade Existing Proof

Someone who just completed a reset has authority only for the verified action. Do not treat them as having passed MFA, proved authority to change the recovery email, or gained permission to register new methods.

If a recovery session is used to proceed, retain its authentication provenance and restricted scope. Do not clear risk labels merely because a new password was assigned.

### 12.2. Do Not Automatically Remove Remaining Factors

Registered MFA and passkeys should remain active per their own policies. In cases of lost devices or suspected compromise, use an appropriate revocation or replacement flow. Changing a password does not prove that all passkeys are lost or that all devices remain safe.

For example, someone who lost their phone but still has a passkey on another device might still have a strong proof path. Conversely, someone who only received a reset email does not implicitly have authority to revoke the owner's passkeys.

### 12.3. Session Policy Must Have an Enforcement Mechanism

A policy may require terminating related sessions and refresh tokens after a reset, especially when password compromise is suspected. Revocation scope must be defined: all sessions, only a subset of sessions, or risk-flagged sessions.

If choosing to increment a session version within the same transaction, session verification points must actually check that version. Self-contained tokens accepted independently by other services do not automatically become invalid just because a database column changed.

The illustrative flow in this lesson does not automatically sign in after reset. Users sign in again under current policy, including MFA if still required. If a product chooses to issue a post-recovery session, that must be a separate authentication decision with clear proof levels and privilege bounds.

## 13. Abuse Prevention Without Stripping Valid Recovery Paths

### 13.1. Do Not Let an Outsider's Request Alter Account State

Submitting a forgot-password request is not proof. That action alone should not change the password, lift a suspension, sign out the account owner, or invalidate all prior recovery links.

If every new request immediately invalidates active tokens, an adversary can send repeated requests so the owner can never finish. Issuance and notification delivery must be rate-limited, and active-token policies chosen so they do not create a trivial lockout vector.

One option is to allow a strictly bounded number of active challenges to coexist, while having a successful reset advance the credential version to invalidate older challenges. This is a design choice that must be paired with expiration and delivery limits rather than allowing unlimited token issuance.

### 13.2. Evaluate Abuse Across Multiple Scopes

Limits can combine account, request source, delivery channel, and recovery flow dimensions. Do not rely solely on IP because adversaries have multiple sources and many users may share one network.

Risk signals help decide whether to add steps or delay, but should not allow outsider-generated invalid requests to turn into a permanent recovery ban. There must be a path forward for the legitimate account owner.

### 13.3. Support Is Not an Arbitrary Exception

Support staff should not rely on knowing a name, email, or easily discovered details to issue a new password. A support workflow needs verification criteria, permission scopes, auditing mechanisms, and escalation rules commensurate with account impact.

If administrative authority acts on behalf of a user, separate it clearly from owner-provided recovery proof. Record who approved it and under which policy; do not fabricate history claiming the user completed a challenge they never actually performed.

## 14. Three Application Scenarios

### 14.1. Forgotten Password with MFA Intact

Mai has a local password, an allowed recovery channel, and usable MFA on her device. Her account is active with no holds.

The system accepts the request with a neutral response, evaluates challenge-issuance eligibility, and requests proof per policy. If account policy requires MFA as well, Mai completes that step. Before committing, the server re-checks state, token scope, and relevant versions.

After reset, MFA is not disabled. Mai signs in with the new password and continues meeting current authentication requirements. Old sessions are handled according to the defined revocation policy.

### 14.2. Forgotten Password and Lost MFA Phone

Nam can receive recovery email but no longer has his phone. If policy allows resetting the password with suitable email proof, Nam can change the password while still not being signed in due to missing MFA.

The system must clearly state that the password step is complete and route Nam to the MFA recovery flow. Do not automatically disable MFA to avoid an error screen. If policy requires additional proof even before resetting the password, Nam must go through the corresponding recovery workflow.

In both cases, "eligible/able to reset password" and "fully restored access" are two distinct conclusions.

### 14.3. Token Issued Before Account Switched to SSO

Linh receives a token while the account is still allowed to use a local password. Before Linh submits the new password, the organization enables an SSO-only policy.

At the commit step, the server sees the target method is no longer eligible and refuses to write the password. The old token is not granted an exception. Public guidance must match the verified context; the system can route Linh to the organizational sign-in path without exposing membership status to outsiders.

Audit logs record the rejection under the current policy and relevant versions, without logging the token or new password.

## 15. Verification Scenarios and Decision Records

### 15.1. Behavioral Criteria

| Scenario | Expected Outcome |
|---|---|
| Non-existent identifier | No data changed; lookup result not leaked in public response |
| Account exists but does not support local password | Do not silently create a new method via reset endpoint |
| Hybrid account with reset-eligible password | Evaluate method and policy properly; do not forbid solely because SSO also exists |
| Suspended account | Do not automatically lift suspension after reset; enforce dedicated policy for changing secrets |
| Account pending activation | Do not use reset to bypass missing activation conditions |
| Arbitrary delivery channel provided by sender | Do not use as recovery target without passing an appropriate verification flow |
| Valid token that is expired or already used | Do not allow writing the password |
| Token belonging to a different account or tenant | Do not allow switching principal via client parameters |
| Password already changed after token issuance | Old token no longer has authority to overwrite password |
| Recovery channel revoked after token issuance | Re-evaluate binding and deny or require additional proof per policy |
| Policy switched to mandatory SSO | Old token cannot restore a local password path |
| Two reset completion requests run concurrently | Only an operation still meeting version conditions commits |
| Security hold takes effect before write point | Final decision reflects the hold on the authoritative source |
| Lost MFA but password reset proof is sufficient | Do not automatically disable MFA; handle factor recovery separately |
| Only forgot-password request received | Do not sign out owner or revoke all recovery capabilities |
| Write failure before commit | No state where password changed yet token remains reusable |
| Notification failure after commit | Do not revert to old password or resurrect token |
| Token opened by link scanner | Must not automatically change password, unlock account, or spend final reset authority |

These are scenarios for implementers to verify the design. They are not test results of a specific system.

### 15.2. Recording Decisions Sufficiently for Explanation Without Logging Secrets

An internal record might include:

```text
event_type = PASSWORD_RESET_ELIGIBILITY_DECIDED
account_id or appropriate internal reference
tenant_id
action = RESET_PASSWORD
phase = ISSUE_CHALLENGE or COMMIT_RESET
decision
internal_reason_code
policy_version
credential_version
evidence_type
operation_id
timestamp
```

Do not log old passwords, new passwords, plaintext tokens, session cookies, or full sensitive evidence. Read access to internal reason codes and retention periods must also be controlled because account state is valuable information.

Decision records should answer: who or which process requested authority, for which credential, with what proof, under which policy, and at what time. Password reset eligibility is only complete when that decision is bound to the actual operation, does not expand into other recovery permissions, and ceases to remain valid once security state changes.
