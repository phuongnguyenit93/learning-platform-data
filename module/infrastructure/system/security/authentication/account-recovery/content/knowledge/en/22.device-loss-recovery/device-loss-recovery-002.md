# Stolen device response — Responding when a device is stolen

In the **Device Loss Recovery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, **stolen device response** is the workflow for reducing access privileges of whoever holds a stolen device, controlling secrets that may have been exposed, and helping the account owner re-establish safe authentication capability.

A phone or laptop may simultaneously hold signed-in sessions, passkeys, a TOTP app, a SIM receiving SMS, recovery email, and a password vault. Therefore, "signing out a device" does not mean all privileges have been revoked, and "changing the password" does not guarantee that old sessions or affected passkeys have lost validity.

This lesson presents a reference design for platforms with multiple devices, multiple authentication factors, and independent services. The goal is to handle actual privileges properly on the server side, rather than merely changing a status label on a device management screen.

## 1. Three outcomes to achieve and priority order

A complete workflow has three groups of work:

| Group | Question to answer | Outcome to achieve |
|---|---|---|
| Isolate access privileges | What can the device and related secrets still do? | Affected access paths are blocked or restricted |
| Remediate secrets and unauthorized changes | How could whoever holds the device sign in again? | Credentials, recovery channels, and new privileges are reviewed and handled |
| Recover for the account owner | Where and with what will the legitimate user authenticate? | Replacement factors are registered and new sessions issued per policy |

Do not force the account owner to complete every recovery step before being allowed to report a stolen device. During that waiting period, sessions or authenticators on the stolen device may remain active.

Conversely, incident reporting privileges must not turn into privileges to change email, remove MFA, or register a new passkey. Each group of operations needs its own level of evidence and privilege scope.

The design should represent distinct milestones:

~~~text
Report received
  -> privileges blocked at authoritative source
  -> related systems have enforced restrictions
  -> secrets and suspicious changes handled
  -> account owner has restored safe authentication factors
~~~

If only the second milestone is completed, the UI should not declare "the account is completely protected."

## 2. A device is not a single credential

### 2.1. Mapping privileges that may reside on a device

| Component | Risk when stolen | Action to evaluate |
|---|---|---|
| App cookie/session | Continues reading data and acting as the user | Revoke the session and IDs belonging to the same logical session |
| Refresh token | Generates new access tokens even after current access token expires | Revoke the corresponding token family or grant |
| Self-contained access token | Services may continue accepting until a blocking mechanism applies | Introspection, epoch, denylist, or equivalent restriction |
| Device-bound passkey | Whoever holds the device may use it if activation is bypassed | Invalidate the credential service-side when within compromise scope |
| Synced passkey | One credential may have copies across multiple devices | Assess both the credential and the sync account |
| TOTP | Seed may still be usable on the device or have been copied | Invalidate the old binding; register a new seed after verification |
| SIM/eSIM and SMS | Receives authentication or recovery codes | Assess trust in the number, coordinate with the carrier |
| Email and password vault | Creates reset paths or exposes many other secrets | Protect root accounts and replace secrets likely exposed |
| Stored recovery codes | Bypasses part of the normal authentication flow | Revoke or replace the affected code set |
| API keys, certificates, app tokens | Continues calling APIs outside browser sessions | Revoke via dedicated mechanisms |
| Offline data, downloaded files | May be readable without the server | Assess data exposure; server cannot revoke already-copied files |

The platform does not necessarily know everything on the device. The goal is to have a sufficiently reliable map of privileges managed by the platform itself and clear guidance for parts belonging to other systems.

### 2.2. Device ID is meaningful only within the product's management model

A `device_id` may be an app installation ID, a push registration ID, or a server-issued device record. It is not by itself a unique, unforgeable, immutable physical identifier.

IP, User-Agent, machine name, and fingerprints help with UI identification but do not prove who holds the device. Do not let a client send an arbitrary device ID and infer they have authority to revoke all sessions carrying that ID.

Reliable associations may include:

~~~text
account_id + tenant_id
  -> device_registration
  -> session_family
  -> refresh_token_family
  -> credential_binding or device_key
  -> notification_endpoint
~~~

Each association needs provenance, state, and version. Do not assume every credential created while accessing from the same browser exists only in that browser.

### 2.3. Screen lock is not proof the device remains safe

Information that "the device is locked" is useful for risk assessment but may be incomplete or stale. The thief may know the unlock code, the device may have been taken while unlocked, or data may have been accessed before remote lock took effect.

Nor should one infer that a private key was definitely extracted just because the device was stolen. Distinguish the risk of credential use on the device, the risk of secret copying, and actual evidence of compromise. Isolation decisions may need to be executed before investigation of those possibilities finishes.

## 3. Classifying reports and choosing isolation scope

### 3.1. Questions to support the decision

- Which device was taken, and which devices does the user still have to act from?
- Was the device taken while unlocked or is that unknown?
- Could the unlock code, password, or secrets be known to someone else?
- Which sessions, credentials, and recovery channels are involved?
- Were email, phone number, MFA, or access privileges changed around the time of the incident?
- By what factor is the requester proving authority, and is that factor on the stolen device?
- Can the system isolate one device precisely or does it only know the account is at risk?

These questions serve routing and risk assessment. An answer of "I lost my phone" or knowing the device model is not by itself evidence granting account management privileges.

### 3.2. Targeted isolation or account-wide expansion?

| Level of knowledge | Potentially appropriate handling direction |
|---|---|
| Device's own sessions and credentials clearly identified | Targeted revocation of that privilege set; review related access paths |
| Potential exposure of password or recovery codes | Expand to secrets and privileges created from them |
| Unable to bound scope or unauthorized security changes already seen | Broader revocation and apply restricted account state |
| Only unverified public report | Intake safely, request evidence; do not yet grant arbitrary locking authority |
| Evidence sufficient for loss report but not yet for recovery | Allow protective actions within policy scope; keep recovery step separate |

Signing out all sessions may be appropriate when scope cannot be determined. However, that decision impacts the legitimate user and must be based on correspondingly verified incident-reporting authority.

Do not assume "the current session" should be kept as a safe session. The caller may be using the stolen device itself or a copied session. Retaining it must be based on sufficiently trusted evidence and session provenance.

## 4. Allowing fast loss reporting without opening a takeover path

### 4.1. Separating protective privileges from re-login privileges

Narrowly scoped business capabilities should be defined:

~~~text
REPORT_STOLEN_DEVICE:
  Record a report with evidence per policy.

CONTAIN_DEVICE_ACCESS:
  Block the server-identified privilege set.

REVIEW_ACCOUNT_SECURITY:
  View minimal security data within allowed scope.

REPLACE_AUTHENTICATOR:
  Register a replacement factor after qualifying verification.

RESTORE_NORMAL_ACCESS:
  End the restricted state and grant access privileges per policy.
~~~

A `CONTAIN_DEVICE_ACCESS` capability must not be usable at password-reset or passkey-addition endpoints. The result of handling a loss report must not automatically create a full login session.

NIST distinguishes reporting lost or compromised authenticators from restoring access privileges: a backup method may be used to report an incident, and reporting may require only a single factor within the described scope. The standard requires handling compromised authenticators promptly. Full MFA requirements for the recovery step should not become an absolute barrier to every loss-reporting action. [NIST SP 800-63B-4 — Loss, Theft, Damage, and Compromise](https://pages.nist.gov/800-63-4/sp800-63b/events/#loss-theft-damage-and-compromise).

Concrete application still requires anti-abuse policy. Evidence sufficient to temporarily restrict an authenticator is not by itself sufficient to view the full profile or receive stronger tokens.

### 4.2. When no factor remains on another device

Pre-prepared paths may include:

- Another registered hardware security key or authenticator.
- Recovery codes stored separately from the stolen device.
- An established and still-trusted recovery channel.
- A support workflow with evidence appropriate to the account model.

Do not require push approval on the stolen phone itself to allow reporting that phone stolen. If that channel is within the suspected scope, do not use it as the sole independent evidence.

If the account has never been bound to a real-world identity, newly presented identity documents do not prove the bearer owned the account previously. Support workflows must know which evidence actually links to the account.

### 4.3. Preventing disruption via false reports

Public forms should have rate limits and responses that do not disclose account existence. Before applying protective effects, verify the proper scope rather than merely accepting an account ID or email.

Limit by account, access source, context, tenant, and total budget. Prevent creating many reports to repeatedly lock someone else's account, while also preventing strangers from exhausting the budget and blocking the legitimate owner from filing a real report.

Limiting policies need handling paths for legitimate users. CAPTCHA or knowing a device name does not replace authorization checks.

## 5. Revoking active sessions, tokens, and connections

### 5.1. Server-side revocation

Deleting cookies on another browser or setting a label `device=LOST` does not automatically invalidate cookies sitting on the stolen device.

For server-side sessions, mark the session or family no longer accepted at the authoritative store. Include rotated IDs still within a grace period, not only the latest displayed ID.

OWASP specifies server-side session invalidation and handling IDs belonging to the same logical session, including rotated IDs or ongoing renewal operations. This lesson applies that principle to remote device sign-out. [OWASP Session Management — Logout Button](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#logout-button).

Do not return revocation success before durable state exists so every subsequent acceptance enforces the decision under the system's consistency model.

### 5.2. Access tokens and refresh tokens need separate mechanisms

| Privilege type | Issue | Mechanism to decide |
|---|---|---|
| Session ID | Session store or cache still accepts | Authoritative revocation state, version, and appropriate invalidation |
| Refresh token | Continues creating new access tokens | Revoke token family/grant; check at refresh time |
| JWT access token | Signature remains valid after loss report | Epoch check, introspection, denylist, or equivalent restriction |
| Remember-me token | Re-login without sufficient checks | Revoke corresponding binding or family |
| API key | Not governed by session state | Invalidate key or related permissions via dedicated mechanism |
| Token bound to device key | Whoever holds the machine may still use the key | Evaluate and revoke both key/token bindings in affected scope |

Proof of possession of a key on the device does not solve every stolen-device scenario. If the attacker can use the device itself and its key activation mechanism, a device-bound token can still be abused.

Short access token lifetimes help limit some risk, but do not automatically meet immediate revocation requirements. If the design accepts a remaining validity window, document it clearly; sensitive operations may have to block at an authoritative check point.

### 5.3. Long-lived connections and already-downloaded data

A WebSocket or streaming session authenticated at open time may continue receiving data if there is no mechanism to re-check or close when privileges change.

Connections to other services, signed file-download URLs, and data export jobs must also be considered. Do not assume they re-check cookies on every use.

Server revocation prevents future access according to system mechanisms. It cannot delete already-downloaded files, screenshots, or previously copied secrets.

## 6. Handling each type of authenticator and secret

### 6.1. Device-bound passkeys and synced passkeys

For a credential identified as within the compromise scope, the relying party can stop accepting that credential in authoritative data. Do not merely hide it from the management list.

Synced passkeys must be explained differently. A single credential can appear on multiple authenticators via backup or sync mechanisms; backup eligibility and backup state flags describe those properties, not a complete list of devices holding copies. [W3C WebAuthn Level 3 — Credential Backup State](https://www.w3.org/TR/webauthn-3/#sctn-credential-backup-state).

Design consequences:

- Deleting an app device record does not automatically delete passkey copies in a sync provider.
- Revoking a credential at the relying party may render every copy of that credential unusable for the service, including copies on legitimate devices.
- There is not always a way to determine from an assertion which copy on which physical device is being used.
- Deleting a passkey only in a vault UI does not replace the server's credential acceptance state.
- If the sync account is affected, access to the sync system must be handled via the managing party's mechanisms.

Do not use device name or AAGUID as a unique identifier for the stolen machine. If it is not possible to determine which copy is affected, explain the impact of revoking the entire credential and provide an appropriate recovery path.

An assertion with user verification must still have its current credential state checked. It is not proof that the device was not stolen or that whoever is using it is the legitimate owner once the unlock code has been exposed.

### 6.2. TOTP and recovery codes

A TOTP code can still be mathematically valid even after the authenticator has been reported lost. The verifier must check binding state before accepting.

If the seed may have been copied, reinstalling the app on a new phone with the same seed does not revoke the attacker's copy. The old binding must be invalidated and a new seed issued after qualifying verification.

If recovery codes were stored on the stolen machine, replace the affected code set and invalidate old codes per policy. Do not let the user keeping another printed copy cause the server to treat an at-risk code set as still safe.

Single-use recovery codes must be consumed atomically. Reporting loss or retrying must not reset the state of already-used codes.

### 6.3. SMS, email, and password vaults

The phone number in the database may remain unchanged even while the SIM is in the stolen device. Assess who is receiving SMS, not merely whether the number still matches the profile.

Coordinate with the carrier to handle the SIM/eSIM under carrier authority; the application must not treat its own device-lock command as having locked the SIM. Registering a replacement number still requires a channel-change workflow with evidence and risk controls.

If recovery email or a password vault is signed in on the device, that can serve as a path to create new credentials right after application session revocation. Protecting root accounts and potentially exposed secrets is part of incident assessment.

Do not blindly force the user to change every password everywhere. Determine which data could be accessed, which passwords were saved or show signs of exposure, and which privileges need priority replacement.

## 7. State model: intake does not mean isolated

### 7.1. Incident record states

~~~mermaid
stateDiagram-v2
    [*] --> REPORTED: Report received
    REPORTED --> VERIFIED_FOR_CONTAINMENT: Sufficient evidence for protection scope
    REPORTED --> AWAITING_EVIDENCE: Additional evidence needed
    AWAITING_EVIDENCE --> VERIFIED_FOR_CONTAINMENT
    VERIFIED_FOR_CONTAINMENT --> CONTAINING: Authoritative block committed
    CONTAINING --> CONTAINED: Mandatory enforcement conditions met
    CONTAINING --> CONTAINMENT_DEGRADED: Some systems have not enforced yet
    CONTAINMENT_DEGRADED --> CONTAINED: Remediated and confirmed
    CONTAINED --> REMEDIATING: Handle secrets and related changes
    REMEDIATING --> RECOVERING: Re-establish safe factors
    RECOVERING --> RESOLVED: Completion criteria met
~~~

This state machine is a reference model; not every application must use the exact same names.

`CONTAINED` must have a concrete definition: which privilege set was blocked, where, and what remaining validity window is accepted. If a critical service still allows old tokens to perform sensitive operations, do not mark complete merely because a message was sent.

### 7.2. Credential states separated from the incident record

~~~text
ACTIVE -> SUSPENDED -> REVOKED
ACTIVE -> REVOKED
~~~

A policy may allow restoring `SUSPENDED` via qualifying independent verification. For credentials revoked due to compromise, the reference design does not automatically re-enable them; replacement factors use new bindings.

NIST describes temporary suspension and conditions for considering restoration when supported. Therefore, do not equate all forms of suspension with permanent revocation. [NIST SP 800-63B-4 — Loss, Theft, Damage, and Compromise](https://pages.nist.gov/800-63-4/sp800-63b/events/#loss-theft-damage-and-compromise).

Recovering the device does not automatically return credentials or sessions to `ACTIVE`. Assess whether the device could have been unlocked, had data copied, or had security settings changed while out of control.

## 8. Recording durable isolation decisions and enforcing across services

### 8.1. Reference data model

| Entity | Representative fields | Responsibility |
|---|---|---|
| `account_security` | account, tenant, account epoch, recovery version, security state | Shared barrier for authentication and security changes |
| `device_registration` | device ref, account, status, device access version | Manage a device registration with clear provenance |
| `session_family` | account, device ref if any, generation, status, issued epoch | Entire logical session and rotations |
| `refresh_token_family` | grant ref, account, source session, status | Ability to renew access privileges |
| `authenticator_binding` | credential ref, type, status, version, enrollment source | Factors the server still accepts |
| `device_loss_incident` | incident ref, actor/evidence ref, scope, status | Coordinate incident and required outcomes |
| `containment_capability` | digest, purpose, account/tenant, scope, expiry, context, uses | Verified scoped protective privilege |
| `revocation_action` | action ref, incident, target, desired version, status | Track actions per system |
| `security_event`, `outbox` | event ID, version, type, minimal payload | Audit and post-commit job dispatch |
| `operation_receipt` | operation, scope digest, context, commit result | Retries without expanding or repeating effects |

The tables state responsibilities only; implementations need corresponding account/tenant constraints, foreign keys, uniqueness, and access controls.

Synced credentials should not be modeled as always belonging exclusively to one device registration. Sessions lacking reliable linkage must also not be automatically assigned to one machine solely from User-Agent.

### 8.2. Set the barrier first, dispatch external jobs afterwards

Within an authoritative transaction, the backend can:

1. Re-verify the loss-report/isolation capability and account state.
2. Lock in the server-determined protection scope.
3. Place a restricted state on at-risk security operations.
4. Mark locally authoritative sessions, token families, and credentials revoked.
5. Increment necessary access/recovery versions.
6. Record the incident, remaining actions to perform, and outbox.
7. Consume the capability, write the receipt, and audit.

After commit, workers call systems outside the transaction such as an IdP, other token services, or device management mechanisms.

Do not hold a database transaction open waiting for a remote device lock. If an external party times out, the committed local blocking decision must not be rolled back just to make all states look uniform.

The outbox guarantees data exists for retries; it does not prove external jobs have completed. Each action needs its own result and clear incident closure conditions.

### 8.3. Pseudocode for the isolation operation

The example below illustrates business boundaries. Repositories, policies, and types are hypothetical, not library APIs or runnable production code:

~~~java
ContainmentResult contain(ContainmentCommand command) {
    inputLimits.check(command);
    abuseLimiter.check(command.publicContext());

    // Route only via server-managed capability.
    CapabilityRoute route =
            capabilities.lookupRoute(command.capabilitySecret());

    ContainmentResult result = transactions.execute(tx -> {
        LockedIncidentContext state = store.lockInOrder(tx, route);

        capabilityPolicy.requireMatchingSecretPurposeAndContext(
                state, command);

        if (receipts.hasCommittedOperation(state, command.operationRef())) {
            return receipts.safeResultForSameScopeAndContext(
                    state, command);
        }

        Instant now = tx.currentWallClockTime();
        capabilityPolicy.requireUnusedAndUnexpired(state, now);
        evidencePolicy.requireEnoughForContainment(state, now);

        ContainmentPlan plan = containmentPolicy.buildCurrentPlan(state);
        containmentPolicy.requireAuthorizedTargets(state, plan);

        security.placeRequiredRestrictions(tx, state.accountId(), plan);
        sessions.revokeAffectedFamilies(tx, plan);
        refreshTokens.revokeAffectedFamilies(tx, plan);
        authenticators.suspendOrRevokeAffectedBindings(tx, plan);
        security.advanceRequiredRevocationVersions(tx, plan);
        recovery.invalidateAffectedChallengesAndGrants(tx, plan);

        Incident incident = incidents.recordContaining(tx, state, plan);
        actions.recordRequiredExternalActions(tx, incident, plan);
        outbox.enqueueActionsAndNotifications(tx, incident, plan);

        capabilities.markUsed(tx, state.capabilityId(), now);
        receipts.recordCommittedScope(tx, incident, command, plan);
        audit.appendContainmentDecision(tx, incident, plan);

        return ContainmentResult.localDecisionCommitted(incident);
    });

    // Do not assert external actions have completed.
    return result;
}
~~~

Looking up the route before the transaction is not an authorization decision. Secret, purpose, account, tenant, scope, and context must be re-verified under authoritative concurrency control.

`buildCurrentPlan` does not accept an arbitrary account or credential list from the client. It relies on server associations and granted authority. If scope cannot be bounded using trusted data, policy must require evidence suitable for the broader scope.

`advanceRequiredRevocationVersions` can increment a per-device version when all authorization points can enforce that scope, or increment the account epoch for broad revocation. Do not assume a per-device epoch can separate individual copies of a synced passkey.

The receipt returns only minimal state of the committed operation to the authorized party. An idempotency key is not a secret replacing a capability and must not be used to change scope from one device to the entire account.

### 8.4. Local state and distributed state

Results can be represented by layer:

~~~json
{
  "incidentRef": "incident-example-24",
  "status": "CONTAINING",
  "localRevocation": "COMMITTED",
  "requiredExternalActions": "PENDING",
  "nextAction": "CONTINUE_SECURITY_REVIEW"
}
~~~

This is an illustrative response for someone authorized to view the record. Do not disclose device lists or account state through a public loss-report endpoint.

If a service cannot enforce the new version, sensitive operations may need to be blocked at the gateway or privilege-decision source until remediated. If no barrier covers that path, the record must reflect the remaining limitation.

Do not treat an ACK of message receipt as proof that every token has been rejected. Inter-service contracts must define whether an ACK indicates job receipt, state recording, or privilege enforcement.

## 9. Races to handle at privilege issuance and usage points

### 9.1. Refresh concurrent with loss report

~~~text
R1: Reads refresh token still ACTIVE.
R2: Isolates device, revokes family and advances version, then commits.
R1: Attempts to issue a new access token.
~~~

If R1 relies only on the first read, the new token may survive revocation.

The refresh endpoint must coordinate with the revocation decision using locks or appropriate conditional updates. A new token must not automatically carry the current epoch simply because the old refresh token passed an earlier check.

Renewal authority must still be valid at the synchronized issuance point. Do not "upgrade" a revoked token family into a new family.

### 9.2. Authenticator revoked mid-ceremony

A WebAuthn challenge may be generated before the loss report, while the assertion returns after the credential has been revoked.

A valid signature is not enough. Before issuing a session or sensitive privilege, the backend must verify the challenge, credential status, version, and current account state within the corresponding anti-contention mechanism.

The same applies to TOTP or OTP: a mathematically correct code does not permit bypassing a suspended binding.

### 9.3. Security changes from an old session

Whoever holds the device may start adding an email, changing a phone number, or registering a credential right before the loss report. The change-write point must re-check the session and security state, not rely solely on middleware that checked at request start.

These write paths need the same coordination mechanism with the isolation barrier. If a change committed before the barrier, it is data requiring investigation and handling, and does not disappear when the old session is revoked.

Do not revoke only credentials currently bound to a device ID if the attacker created a new credential that no longer carries that association. Enrollment provenance, source session, and change history are required; when data is lacking, assess a broader scope.

### 9.4. In-flight jobs and future effects

A file export job or background transaction may already have been queued with old privileges. The worker must decide whether to re-check privileges before creating sensitive side effects.

An effect already completed in another system cannot always be canceled. Distinguish:

- Privileges not yet used and blockable.
- Jobs accepted but not yet producing side effects.
- Side effects already committed, requiring separate business handling.
- Data already delivered or copied, cannot reliably be revoked.

A promise that "all activity stops immediately upon pressing report lost" is only true if mechanisms cover those effect-creation points. The design must state practical limits.

## 10. Changes and secrets to review after isolation

### 10.1. Do not stop at known sessions

Review by privileges and data likely affected:

| Item | Signs to look for | Handling direction |
|---|---|---|
| Recovery email/number | New channels, old channels removed, pending requests | Keep or revoke changes, re-verify per policy |
| Credentials | New passkey, TOTP, or key | Check enrollment source, invalidate when no longer trusted |
| Recovery codes | Newly issued set or old set sitting on the device | Invalidate affected set and re-issue with proper authority |
| Authorized APIs/apps | New keys, new grants, escalated permissions | Revoke related scope |
| Passwords | Saved on device, changed, signs of access | Set new password when appropriate; do not restore old hash |
| Sensitive data and activity | Data exports, shares, permission changes | Block unexecuted parts and handle effects that already occurred |
| Other sessions | Sessions created from potentially exposed credentials | Assess provenance, do not assume anything outside the stolen device is safe |

The loss-report time and the actual time control was lost may differ. Do not filter only for changes after the user clicked report.

Timestamps help narrow investigation but do not prove which changes are legitimate. A credential registered before the report could still have been created by the attacker.

### 10.2. Do not mechanically roll back security data

Do not restore the entire account profile from a pre-incident snapshot. That approach can revive previously revoked sessions, recovery codes, or credentials.

If an email or phone number change must be undone, use a compensating transaction checking object, version, authority, and current validity. Historical emails or numbers may have already lost security or been reassigned to someone else.

If an old credential is at risk of exposure, generate a new secret rather than copying old seeds, private keys, or hashes from backups.

### 10.3. When the system lacks sufficient history

Lack of audit logs is not a reason to assert no unauthorized changes occurred. Maintain an appropriate restricted state, use independent evidence to re-establish needed factors, and document investigation limits.

New systems should record provenance of security actions from the start: actor, source session or capability, credential used to authorize, version, timestamp, and commit result. Do not put secrets into these records.

## 11. Recovering authentication factors on a safe device

### 11.1. Assessing independence of evidence

An email, TOTP, and SMS may be three logical channels yet all reside on the same stolen phone. They are no longer three independent paths with respect to device risk.

Similarly, a passkey appearing on a laptop is not automatically fully independent evidence if it is a synced copy of a credential within the compromise scope or if the sync account is compromised.

Recovery policy must determine which factors remain trusted and what evidence suffices for the next operation. Do not merely count how many codes the requester can enter.

A new factor registered by the attacker during the incident window also does not automatically become evidence to resolve that incident.

### 11.2. Narrowly privileged recovery context

When recovery evidence is sufficient, a short-lived context with an explicit purpose can be created, such as `REPLACE_AUTHENTICATOR`.

The context should be bound to:

~~~text
account_id, tenant_id
incident_id
allowed_operations
recovery_version or security_epoch
evidence_refs
expires_at
context_binding
single-use or defined operation budget
~~~

It does not automatically grant permission to view all data, change every channel, or perform transactions.

Registering a new authenticator must follow the corresponding ceremony, verifying origin/challenge and factor requirements. Then confirm the user can use the new factor per policy before ending recovery.

If a mechanism requires a delay for changing phone numbers or recovery channels, the delay protects issuing new privileges. It must not delay blocking authenticators already identified as compromised.

### 11.3. Re-granting normal access privileges

Return the account to normal state only when defined conditions are met:

- Affected privilege sets have been blocked per required scope.
- No suspicious security changes remain automatically applied.
- Still-trusted authentication factors exist or replacement factors are properly registered.
- Secrets needing replacement have been handled.
- Mandatory actions at related systems have completed or have sufficient compensating controls to manage risk.
- The user has completed required authentication steps to receive a new session.

New sessions use new secrets and versions. Do not promote a revoked session to valid or copy old cookies.

If broad revocation also blocked the incident-reporting session, a separate protective receipt/context can be provided within the same authoritative decision per policy. This privilege is not itself a login session and must not waive verification merely to keep the UI running.

### 11.4. When the device is found

Finding the machine ends only physical loss status. It does not prove no data was copied.

Do not automatically cancel the incident, reopen old tokens, or reattach revoked credentials. Assess the device per appropriate procedures, then re-register new evidence and bindings if needed.

For temporary suspension, consider restoration only when policy supports it and qualifying independent evidence exists. That action must be recorded separately, not triggered simply because the machine comes online.

## 12. Coordination outside the app and limits of remote lock/wipe

Account-managing applications, OS vendors, carriers, and IdPs have different scopes:

| Party | Can manage | Does not automatically guarantee |
|---|---|---|
| Application | Sessions, credentials, and data belonging to the service | Locking the entire OS or disabling the SIM |
| Device/OS management mechanism | Lock, locate, or wipe per pre-configured capabilities | Revoking every token across every independent service |
| Carrier | SIM/eSIM and phone number services | Revoking application cookies or passkeys |
| IdP/sync account | Sessions and credentials within their scope | Automatically closing existing RP sessions without coordination mechanisms |
| Relying party | Access privileges of its own application | Deleting private keys from every physical copy |

Remote lock or wipe may depend on prior setup, connectivity, and platform capabilities. Do not treat "wipe requested" as proof that data has been wiped.

If the device is offline, server-side revocation must still take effect when it reconnects or sends requests. Do not wait for a device management command to be confirmed before revoking sessions.

Offline data already accessed or copied may be unrecoverable. The UI should clearly distinguish device command status from account privilege status.

Users should perform out-of-app actions from a still-trusted device and through official channels. Do not send recovery codes or secrets to anyone contacting them claiming to have found the device.

## 13. Notifications, audit, and handling UI

### 13.1. Notifications must not replay secrets to the stolen device

After a loss report, do not send strong recovery tokens to the push endpoint, SIM, or email currently within the suspected scope merely because they are default channels.

Minimal notifications to some channels may be needed to support detection, but destinations for secrets and continuing recovery authority must follow separate trust policies.

Notifications should state the event, time, effects executed, and how to dispute. Avoid exposing full addresses, credential lists, or new recovery paths to at-risk channels.

### 13.2. Audit distinguishes intent, commit, and enforcement

An event may take the form:

~~~json
{
  "eventId": "evt-device-containment-example",
  "eventType": "DEVICE_CONTAINMENT_COMMITTED",
  "accountRef": "account-internal-17",
  "tenantRef": "tenant-internal-03",
  "incidentRef": "incident-internal-24",
  "scopeType": "ACCOUNT_WIDE",
  "revocationVersion": 42,
  "externalActionsState": "PENDING"
}
~~~

Values are illustrative only. Do not put tokens, OTPs, private keys, TOTP seeds, recovery codes, or raw session IDs into audits.

Events `REPORTED`, `LOCAL_REVOCATION_COMMITTED`, `REQUIRED_ACTION_FAILED`, and `CONTAINMENT_COMPLETED` must have distinct meanings. Do not record completion before commit or before mandatory enforcement conditions.

Restrict access, retention duration, and location/device data according to investigation needs. If using session references to link events, use a form that does not expose secrets usable for sign-in.

### 13.3. UI must reflect real effect

Instead of a generic checkmark "device removed," the UI can display:

~~~text
Sessions within the handling scope in the application have been blocked.
Waiting for revocation confirmation from related sign-in systems.
Authentication factors and recovery channels need to be checked.
Device lock/wipe commands are separate operations of the device management platform.
~~~

Display only states the server actually knows. Do not call an application device label a guaranteed physical location.

Before a broad-impact operation, the product should explain the scope: revoking a synced credential may make other devices lose the ability to use that credential. This explanation helps users choose and understand outcomes in the flow, without replacing server authorization checks.

## 14. End-to-end example: phone taken while unlocked

An's phone is taken at 09:00. On the phone are an app session, TOTP, SIM, and email. An still has a laptop and a hardware security key stored separately.

1. At 09:05, An opens the security page from the laptop via a trusted address. The laptop session helps with routing but does not by itself prove full recovery authority.
2. An uses a qualifying factor to report the loss and authorize the isolation scope per policy. The backend does not require push approval on the stolen phone.
3. The server inspects associations across sessions, refresh families, and credentials. Because the phone was unlocked and recovery email may also have been accessed, policy expands handling rather than only deleting one device registration.
4. The transaction records the barrier, revokes local privileges, advances needed versions, holds security changes, and creates outbox entries. The response states the local decision committed, without claiming all external parties have completed.
5. A refresh request from the phone that started before step 4 must re-check state at the issuance point, so no new privilege is issued from the just-revoked family.
6. Workers handle related systems. One failing system keeps the record incomplete; retries do not remove the existing barrier.
7. An uses the still-trusted hardware security key to perform required recovery steps. Old TOTP is invalidated if within the compromise scope; replacement authenticator uses a new seed.
8. The system checks email, phone number, passkey, and authorized-app changes during the window out of control, including changes before the report.
9. When criteria are met, An re-authenticates and receives a new session. Revoked sessions are not resurrected.
10. If the phone is found later, old tokens still have no privileges. The device may only be reused after appropriate assessment and registration procedures.

If the only remaining factor An has on the laptop is a copy of a suspected synced passkey, do not automatically treat it as equivalent to the independent hardware key in the example. Assess the credential scope and sync account.

If An has no sufficiently trusted factor left, the record can still be accepted and protective effects applied per policy-allowed evidence level; new registration authority proceeds through a separate recovery path.

## 15. Scenarios to verify during implementation

The table below states design verification requirements, not test results already run on an application.

| Scenario | What must be proven |
|---|---|
| Loss report using only public email/account ID | Does not grant arbitrary account locking or viewing authority |
| Evidence sufficient for isolation but not recovery | Does not issue full session or grant to add credentials |
| Stolen device is default push destination | Does not force approval or send sole recovery secret there |
| Client modifies device ref, credential ref, or tenant | Does not expand scope outside capability |
| Deleting device registration | Privileges are actually handled, not just removed from UI list |
| Session has multiple IDs due to rotation/grace period | All IDs of the logical session in scope are revoked |
| Refresh races with revocation | No token survives past the barrier from the revoked family |
| WebAuthn assertion arrives after credential blocked | Valid signature does not bypass current state |
| Valid TOTP from revoked seed | Verifier rejects that binding |
| Attacker adds credential before report | Review and handling path exists, not just filtering by device ID |
| Same passkey has copies across multiple machines | Scope and impact of credential revocation are understood properly |
| API key does not use session epoch | Dedicated revocation mechanism is enforced |
| WebSocket or background job still active | Does not continue creating sensitive effects contrary to policy |
| Token bound to device key | Not assumed to resist someone holding and using the machine |
| Broad sign-out includes the reporting session | Continuing context has narrow privilege, does not restore old session |
| External system timeout or duplicate callback | Local barrier preserved, bounded retries and separate outcomes |
| Commit completes but response lost | Retry does not repeat effects or expand scope |
| Password changed after incident | Old sessions, API keys, and passkeys are not assumed automatically revoked |
| SIM taken while number unchanged | SMS channel evaluated by actual control |
| Device offline or wipe command unexecuted | Server revocation still blocks when privileges are reused |
| Device found | Does not automatically re-enable revoked credentials/sessions |
| Restoring backup from before revocation | Does not re-accept old privileges without recovery barriers |
| Logs, traces, and notifications | Contain no secrets or details beyond recipient scope |

Measure time from qualifying report to barrier commit, time for mandatory systems to enforce, count of failed actions, and rejected old token attempts. Do not measure only API response time.

Verification must observe behavior at privilege acceptance points: requests from the old device, refreshes, mid-flight ceremonies, and sensitive jobs. A `REVOKED` response is insufficient if downstream services still accept the token.

When a restore or failover loses revocation history, affected sessions, tokens, or credentials must be handled before reopening privileges. Restarting the application does not fix a security version that rolled backwards.

## 16. Reference documents and design scope

- [NIST SP 800-63B-4 — Loss, Theft, Damage, and Compromise](https://pages.nist.gov/800-63-4/sp800-63b/events/#loss-theft-damage-and-compromise): incident reporting, handling compromised authenticators, and suspension when supported.
- [NIST SP 800-63B-4 — Invalidation](https://pages.nist.gov/800-63-4/sp800-63b/events/#invalidation): revoking authenticator bindings.
- [OWASP Session Management — Logout Button](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#logout-button): server-side session invalidation and related IDs.
- [W3C WebAuthn Level 3 — Credential Backup State](https://www.w3.org/TR/webauthn-3/#sctn-credential-backup-state): backup properties of multi-device credentials.

The isolation capability, incident state model, epoch, receipt, and outbox workflow in this lesson are reference designs. Implementations must determine evidence levels, revocation scope, and enforcement capabilities of each service. Examples do not self-certify assurance levels, do not guarantee deletion of copied data, and do not replace device management procedures of authoritative parties.
