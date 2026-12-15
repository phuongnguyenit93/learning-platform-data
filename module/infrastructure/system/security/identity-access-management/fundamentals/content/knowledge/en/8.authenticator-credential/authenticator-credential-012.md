# Authenticator Replacement

**Authenticator replacement** is the process of replacing an authentication mechanism bound to an account with another one while managing the state and trust level of the old mechanism. Examples include switching phones used for an OTP app, replacing a broken security key, or registering a new key after suspecting the old key was exposed.

This is a sensitive operation in IAM. Anyone able to bind their own authenticator to someone else's account can gain persistent login access, even if the application's normal authentication mechanism is very strong.

A proper replacement process must address authorization to perform the change, verification of the new authenticator, how trust in the old authenticator is ended, and the impact on previously issued sessions or tokens.

## 1. Replacing an Authenticator Is Not the Same as Swapping a Device

Distinguish the physical device from the authentication binding managed by the server.

One phone can hold multiple authenticators or credentials for multiple accounts. One credential can have copies or be synced via another management mechanism. Consequently, "wiping the old phone" and "revoking the old credential at the server" can be two distinct tasks.

Common terms:

| Operation | Main Action | Question to Answer |
| --- | --- | --- |
| Add authenticator | Bind an additional mechanism to the account | Are old mechanisms kept as-is? |
| Replace authenticator | Introduce a new mechanism and disposition the old one | When does the old mechanism stop being accepted? |
| Renew | Continue usage through an appropriate renewal process | Is the key rotated or only the lifetime/certificate? |
| Rotate key or seed | Generate new secret material | Can old copies still generate valid evidence? |
| Account recovery | Restore access when insufficient authentication methods remain | Based on what evidence is permission granted to bind a new authenticator? |
| Unsuspend | Restore the state of an older mechanism | Is there grounds to trust that mechanism is still safe? |

In the model of [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html), authenticator management includes binding, renewal, recovery, and handling loss or compromise. This article uses an illustrative application design; state names, grant types, and transaction structures below are not mandatory NIST schemas.

## 2. Classify the Reason Before Choosing the Workflow

Not all replacement requests carry the same risk.

### 2.1. Planned Replacement

Lan still holds her old phone, the authenticator still works, and there is no sign of compromise. Lan wants to move to a new device.

In this situation, you can verify Lan using her registered authenticator, set up the new one, and switch over per policy. If the new registration fails, the old authenticator can remain active provided it is not suspected compromised.

### 2.2. Lost, Stolen, or Suspected Exposure

If the phone is lost or an OTP seed was copied, keeping the old authenticator active creates risk. Do not mechanically apply the "wait until replacement finishes before revoking" rule from planned replacement.

An incident-reporting flow and appropriate suspension or disablement mechanism are needed. Restoring login capability afterward goes through a backup authenticator or recovery workflow.

Reporting a loss and being authorized to register a new authenticator are two separate decisions. An incident-reporting channel helps limit damage, yet does not by itself prove authority to attach the reporter's new key to the account.

### 2.3. Broken or Expired Device

A broken device can prevent the user from authenticating, yet you must still consider whether secrets could be extracted. An expired device can be replaced in a planned way before its lifetime ends.

Do not conclude "broken means nobody can use it." UI status and a user's description of physical condition do not replace risk assessment.

### 2.4. No Eligible Authenticator Remains

If Lan no longer has enough authenticators to satisfy the authentication policy for a replacement operation, the application must transition to a pre-designed recovery branch.

Never turn this branch into an MFA-bypass endpoint. Recovery is a conditional way to re-establish trust, not permission to drop all security requirements.

## 3. Verify Who Is Authorized to Perform Replacement

An existing login session may already be hijacked. Therefore, authority to replace an authenticator should not be decided solely from a request carrying a valid session cookie.

The application must determine:

- Who is the principal requesting the change.
- Which account is the target of the change.
- Whether the user still has eligible authenticators for reauthentication.
- Whether the verification result is fresh enough and suited to this action.
- Whether the new authenticator type meets policy for the account.
- Whether risk signals or additional approvals apply.

The [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors) treats changing MFA factors as a high-risk operation, recommending reauthentication with a registered factor rather than relying solely on an active session.

For example, a verification result used to view a profile does not automatically allow replacing an authenticator. A short-lived, single-use operation grant scoped strictly to that replacement flow can be issued.

Never let the client self-submit:

```json
{
  "reauthenticated": true,
  "allowMfaReplacement": true
}
```

and treat it as evidence. Such state must be established by the server from actual verification outcomes.

For administrators or support staff, permission to view account information does not equal permission to replace login methods. Recovery-support privileges must be granted separately, scoped tightly, and attributed to the acting operator.

## 4. Separating Three Types of Evidence

A clear design distinguishes three questions:

| Evidence Type | Question Answered | What Remains Unproven |
|---|---|---|
| Subject verification or approved recovery | Who is permitted to initiate changes for this account? | Does the new authenticator actually work? |
| New authenticator verification | Does the subject control the new mechanism and is registration proof valid? | Does that person have authority to replace the target account's mechanism? |
| Switchover decision | Do current conditions allow activating the new one and dispositioning the old one? | Have all prior sessions or tokens been invalidated? |

An attacker can prove very well that they own a new key. Without checking authority over the target account, the server would bind the right key of the wrong person.

Conversely, a legitimate account owner might mistype details or fail to configure the new app. Verifying the owner and immediately activating an unverified record risks locking them out.

For WebAuthn, verifying the registration ceremony must follow protocol and relying party policy. The [WebAuthn specification](https://www.w3.org/TR/webauthn-3/) defines public-key credentials bound to a relying party; the application remains responsible for authority to bind the credential to the right account.

## 5. Planned Replacement Workflow

Suppose Lan has an old authenticator `auth-old-17` and wants to replace it with `auth-new-31`. An illustrative design uses the following steps:

### Step 1: Create a Scoped Request

The server creates an operation bound to the account, the old authenticator, the new authenticator type, and the replacement purpose.

A User ID in the URL must not be treated as proof of ownership. For accounts with multiple authenticators, the server must clearly identify which one is being replaced and which ones are kept.

### Step 2: Reauthenticate

The user proves authority to make the change using an eligible mechanism per policy. The server records the verification result and issues a scoped operation grant.

If the old authenticator is suspected compromised, do not rely on it as the sole basis of trust merely because it can still generate valid codes or signatures.

### Step 3: Register New Authenticator in Pending State

The new mechanism is set up in `PENDING` state. This state permits only completing registration or testing within that operation; it cannot yet be used for ordinary login.

New data must bind to the exact subject and authentication realm. Do not pull the target account from a payload unchecked against the operation.

### Step 4: Verify New Authenticator

The application verifies the registration response or executes a bounded test step per authenticator type. For instance, TOTP needs verification of ability to generate codes matching the new seed; public keys must go through the proper registration ceremony.

Verification here does not grant a pending registration full account access.

### Step 5: Switch Over per Policy

Once all conditions pass, the application activates the new authenticator and disables the old one according to the transition plan.

The design may switch immediately or allow a bounded overlap window where the old authenticator remains trusted. If overlap exists, an end time, monitoring owner, and automatic closure mechanism are needed; never leave both active indefinitely due to forgotten cleanup.

### Step 6: Confirm Outcome and Notify

The user is guided to confirm usability of the new authenticator. The application notifies of the change via an appropriate independent channel, records an audit trail, and offers a way to report unauthorized changes.

If the old authenticator was revoked due to compromise, failure in the new step must not automatically reactivate the old one. In that case, proceed through recovery.

## 6. Loss and Recovery Branch

The flow when no eligible authenticator remains can differ markedly from planned replacement:

```mermaid
flowchart TD
    A["Request to replace authenticator"] --> B{"Eligible authenticator remains?"}
    B -->|"Yes"| C["Reauthenticate and issue scoped replacement grant"]
    B -->|"No"| D["Approved recovery workflow"]
    D --> E{"Evidence meets policy?"}
    E -->|"No"| F["Deny or escalate for controlled handling"]
    E -->|"Yes"| C
    C --> G["Register new authenticator in pending state"]
    G --> H["Verify new authenticator"]
    H --> I["Activate new and disposition old authenticator"]
    I --> J["Handle sessions, notifications, and audit"]
```

Depending on the account model, recovery may rely on pre-issued recovery codes, backup methods, recovery contacts, or re-performing appropriate identity verification steps. Not every account underwent real-world identity proofing enabling the same re-verification flow.

A recovery method must be bound to the account and usage-limited. One-time codes must be consumed atomically. Recovery links or codes must not turn into indefinite authority to register arbitrary numbers of authenticators.

If waiting periods or additional approvals are required, those are policy controls with explicit goals. Do not treat a waiting period as proof of account ownership; an attacker can wait too.

Be especially cautious about changing contact channels right before recovery. If an attacker just changed the email address and all notifications and recovery codes go exclusively to that new email, multiple protective layers can fail together.

Support staff should not ask users to send passwords, OTP seeds, private keys, or full recovery code sets over ordinary communication channels. Evidence and support workflows must be defined upfront rather than improvised based on a caller's urgency.

## 7. Data Model for a Replacement Operation

An operation must be managed separately from the authenticator. The following example is an illustrative schema only:

```json
{
  "operationId": "replace-demo-901",
  "subjectId": "user-demo-42",
  "oldAuthenticatorId": "auth-old-17",
  "candidateAuthenticatorId": "auth-new-31",
  "reason": "PLANNED_REPLACEMENT",
  "state": "NEW_AUTHENTICATOR_PENDING",
  "authorizationEvidenceRef": "evidence-demo-52",
  "subjectSecurityVersion": 18,
  "expiresAt": "2026-01-15T09:10:00Z",
  "version": 4
}
```

Key points:

- `subjectId` is server-bound to the authorized request.
- `oldAuthenticatorId` is not an arbitrary ID the caller is allowed to revoke.
- `authorizationEvidenceRef` references verified authentication evidence, not client-asserted contents.
- `subjectSecurityVersion` detects changes to account context while the operation remains open.
- `expiresAt` must be checked on use; an unpurged record does not prove validity.
- `version` supports handling concurrent requests.

An operation lifecycle might look like:

```text
REQUESTED
    → AUTHORIZED
    → NEW_AUTHENTICATOR_PENDING
    → READY_TO_COMMIT
    → COMPLETED

Other terminal branches:
    EXPIRED, CANCELLED, REJECTED
```

Authenticators have a separate lifecycle, such as `PENDING → ACTIVE → REVOKED`. Never use a single `mfaEnabled` field in place of the full list of authenticators, states, and change history.

Operation grants issued after verification should be short-lived, single-use, and scoped to the operation. If passed as a bearer secret, the secret itself must be protected and kept out of logs or easily cached URLs.

## 8. Safe Switchover Under Concurrent Requests

A common bug:

```text
Request A reads: operation incomplete.
Request B reads: operation incomplete.

A activates the first new key.
B activates the second new key.

Both believe they are the sole replacement.
```

The result can be an account ending up with unexpected multiple authenticators or keeping the wrong one.

Design must ensure consistency across activating the new authenticator, revoking the old one, consuming the operation grant, and marking the operation completed. The pseudocode below assumes a transactional data store for core state:

```text
completeReplacement(operationId, protocolResponse, clientContext):

    snapshot = loadOperationForVerification(operationId)

    verifiedCandidate = verifyEnrollmentProtocol(
        snapshot,
        protocolResponse,
        clientContext
    )

    begin transaction:

        operation = lockOperation(operationId)
        account = lockAccount(operation.subjectId)
        old = lockAuthenticator(operation.oldAuthenticatorId)
        candidate = lockAuthenticator(operation.candidateAuthenticatorId)
        grant = lockReplacementGrant(operation.id)

        require operation.version == snapshot.version
        require operation.state == READY_TO_COMMIT
        require operation.expiresAt > trustedServerNow()
        require account.state == ACTIVE
        require account.securityVersion == operation.subjectSecurityVersion

        require old.subjectId == account.id
        require candidate.subjectId == account.id
        require candidate.state == PENDING
        require verifiedCandidate matches candidate and operation
        require grant is valid, unconsumed, and scoped to operation
        require currentReplacementPolicyAllows(operation, account)

        activate(candidate)
        applyOldAuthenticatorDisposition(old, operation.policy)
        consume(grant)
        markOperationCompleted(operation)
        advanceSecurityVersion(account)
        appendAuditRecordAndOutboxEvents(operation)

    commit

    return replacementResult(operation.id)
```

This is architectural pseudocode, not a cryptographic protocol implementation. The record transitions to `READY_TO_COMMIT` only after the required verification step is recorded. Verified responses must bind to the exact challenge, candidate, and operation; never use a generic "proof valid" result for any account.

Commit-time checks avoid acting on stale snapshots. For example, the account could be locked or the operation cancelled between starting verification and switching over.

A request retried after success can return the saved outcome of the same operation if the caller is still authorized to view it. It must not create another authenticator or re-consume an operation grant.

### When State Spans Multiple Services

If revoking the old mechanism happens at an external IdP, a local database transaction alone cannot guarantee IdP revocation has completed.

An orchestration workflow with intermediate states, bounded retries, idempotency, and confirmation from the authoritative system is needed. Never report "revoked" simply because a revocation message was emitted.

An outbox helps avoid losing post-commit events, yet does not make every consumer process instantaneously. The application must define what state counts as complete and how to behave while external steps remain unconfirmed.

## 9. Differences by Authenticator Type

### 9.1. HOTP/TOTP Apps

Restoring the same seed onto a new phone can create another copy of the same authentication mechanism. The old phone can keep generating matching codes if it retains the seed.

If the goal is eliminating usability of old copies, issue a new seed and stop accepting the old credential. The server generally cannot distinguish two copies generating codes from the same seed based solely on an OTP code.

Never send the old seed over email for a "quick device transfer." Provisioning details for the new seed must also be protected and bound to the exact operation.

### 9.2. Security Keys and Passkeys

With public keys, replacement typically creates a new credential with its own public key and management binding. Deleting a credential on one device does not mean the relying party revoked the corresponding record.

Conversely, disabling the record at the relying party does not guarantee data was physically erased from all devices. It means that relying party no longer accepts the credential under its policy.

A synced passkey may not map one-to-one to a physical phone. If multiple copies share the same credential, revoking the server record can affect all of those copies. Management UIs should avoid promising "remove only Phone A" if the system has no basis to distinguish it.

### 9.3. Certificates and Private Keys

Renewing a certificate and rotating a key pair are two different decisions. If private key compromise is suspected, merely issuing a new certificate reusing the old key does not remove the attacker's control of that key.

The process must cover new key pairs, trust relationships, and ending acceptance of the old credential at relevant verifiers.

### 9.4. Local Unlock PINs or Biometrics

Changing a local PIN or updating biometric data does not always change the credential the server sees. Some actions only change how an authenticator is activated; others may wipe or regenerate keys.

Applications must understand platform behavior rather than guessing from a button labeled "reset." Never demand collecting biometric samples on the server merely to replace a mechanism that verifies locally.

### 9.5. Federated and Workload Identities

In SSO, authenticators may fall under the IdP's management scope. An RP should not create a local MFA reset path that bypasses IdP policy. Identify where the authoritative system and actual recovery flow reside.

For workloads, credential replacement typically involves issuing new keys or certificates, updating deployments, and checking for instances still using old credentials. Workloads do not reauthenticate like humans typing OTPs; authority to request re-issuance must rely on workload identity and provisioning mechanisms.

## 10. Handling Sessions, Tokens, and Permissions After Replacement

An authenticator is part of authentication. Sessions and tokens are outcomes or access mechanisms that can persist afterward.

Therefore:

```text
Revoking the old authenticator
    does not automatically ensure
All issued sessions and tokens are revoked.
```

The application needs policies based on replacement reason:

| Scenario | Handling to Consider |
|---|---|
| Planned change, no sign of compromise | Review sensitive sessions, record timestamp and new method |
| Lost or exposed authenticator | Evaluate revoking related sessions/tokens and requiring reauthentication |
| Recovered via restricted flow | Grant only capability to finish recovery; do not automatically elevate all sessions to high assurance |
| Privileged accounts | Apply session policies and approvals matching administrative privileges |

A `securityVersion` mechanism can help requests detect changes if they actually verify the current version. Simply adding this field to a database does not create instant revocation for tokens accepted offline.

You must know which systems check state, how long data is cached, and until when self-contained tokens remain accepted. The residual access window must be described accurately, especially during compromise response.

Replacing an authenticator also does not change roles, memberships, or tenants. Someone who restores authentication capability still holds only the account's current permissions. Never automatically grant admin rights to "help them log back in."

## 11. Notifications, Audit, and Anti-Support-Abuse Controls

Notifications help detect changes not performed by the account owner. Notification channels should be independent and appropriate to the change; never display a notice solely inside the very session that might be hijacked.

Notifications should help recipients understand what changed and how to report an incident. They must never include seeds, private keys, recovery codes, or overly broad secret links.

Example audit event defined for this lesson:

```json
{
  "eventType": "authenticator.replacement.completed",
  "operationId": "replace-demo-901",
  "subjectId": "user-demo-42",
  "actorId": "user-demo-42",
  "authorizationMethod": "EXISTING_AUTHENTICATOR",
  "oldAuthenticatorId": "auth-old-17",
  "newAuthenticatorId": "auth-new-31",
  "oldDisposition": "REVOKED",
  "policyVersion": "replacement-policy-demo-3",
  "sessionAction": "REAUTHENTICATION_REQUIRED",
  "result": "COMPLETED"
}
```

If the actor is a support agent, `actorId` must reflect that exact operator along with the ticket ID or approval decision. Never falsify audit logs as though the account owner acted themselves.

Signals to monitor can include repeated replacement requests, registration from unfamiliar environments, changing contact channels followed immediately by recovery, or attempts to replace authenticators across many accounts.

Rate limiting must apply across operation creation, verification, notifications, and recovery handling. If every new operation resets the attempt counter, attackers can bypass per-operation limits.

Also avoid letting outsiders lock out accounts en masse via uncontrolled loss reports. Permissions to report an incident, to suspend, and to register new methods should be separated by impact.

## 12. Example and Verification Criteria

Lan still holds her old key and wants to replace it with a new key. A valid outcome in the illustrative design is:

```text
Before:
    auth-old-17 = ACTIVE
    auth-new-31 = not yet bound

During:
    operation = authorized, time-limited
    auth-new-31 = PENDING
    account does not yet accept the new key for ordinary login

After verification and commit:
    auth-new-31 = ACTIVE
    auth-old-17 = REVOKED per immediate-cutover policy
    operation = COMPLETED
    grant = CONSUMED
    audit event and notification task recorded
```

If Lan reports the old key stolen, the design must disposition the suspected authenticator immediately per policy instead of preserving its previous state merely to complete a convenient flow.

Scenarios to prove in testing:

| Scenario | Expected Outcome |
|---|---|
| Old session only, missing additional verification required by policy | Replacement disallowed |
| Proof of new key present but lacking authority over target account | Binding disallowed |
| Tampering with subject or old authenticator in payload | Rejected due to operation mismatch |
| New mechanism not yet verified | Cannot be used for ordinary login |
| Operation or operation grant expired | New mechanism not activated |
| Two requests completing the same operation | At most one effective switchover |
| Retrying an already-succeeded request | Does not create extra authenticators |
| Account locked during new registration | Cannot complete from stale context |
| IdP-side revocation unconfirmed | Not reported as fully revoked everywhere |
| New registration fails during planned replacement | Keeps or handles old one per actual trust state |
| New registration fails after old one suspected compromised | Does not automatically restore old one |
| Restoring same OTP seed onto new phone | Recognizes old copy may still generate codes |
| Deleting passkey locally | Does not infer server revoked it |
| Authenticator revoked while tokens remain unexpired | Behavior matches published session/token revocation policy and window |
| Recovery succeeds in tenant Alpha | Does not elevate privileges or expand scope to other tenants |
| Support staff performs replacement | Audit shows the exact actor and authority used |

A trustworthy replacement process must uphold two goals simultaneously: legitimate account owners can continue using the system, and switching authentication mechanisms never becomes an account-takeover path. That requires controlling the entire new binding, old state, and previously issued access rights.
