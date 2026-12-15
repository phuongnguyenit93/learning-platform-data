# Mobile recovery

**Mobile recovery** is the process of restoring access and re-establishing trust when a user loses a device, switches phones, reinstalls an app, loses an authenticator, forgets login details, or suspects credentials on a device were exposed. A secure recovery workflow must verify the requester accurately, identify affected accounts and devices, issue appropriate replacement authentication methods, revoke old credentials, and restore data per policy.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, learners explore identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. Mobile recovery is vital to that lifecycle because devices often retain refresh tokens, passkeys or key references, local data, and sessions that can remain active after the device leaves the owner's control.

The core takeaway: **recovery is a security-critical flow that can alter or re-assign account control**. It must never become a weaker shortcut than ordinary authentication. Receiving an SMS on a new phone number, knowing a few profile details, or holding an unlocked device does not by itself prove the requester owns the account. Independent evidence, risk-based policies, notifications via trusted channels, and the ability to revoke affected credentials/sessions are essential.

## 1. What is mobile recovery?

Mobile recovery encompasses workflows that help users regain or continue access after device or authenticator state changes. Common scenarios:
- Phone lost, stolen, or broken.
- User buys a new device and wants to transfer the account.
- App uninstalled and reinstalled.
- Device wiped or restored from backup.
- User loses a passkey, security key, TOTP authenticator, or SIM.
- Biometric enrollment changes, rendering local keys unusable.
- Refresh token revoked, expired, or flagged for reuse.
- Device rooted/jailbroken, infected with malware, or non-compliant with policy.
- Employee leaves the organization and corporate devices require revocation.
- Account compromised and an attacker added authenticators or recovery methods.

Recovery may involve several distinct operations:
- Restoring account access.
- Enrolling new authenticators.
- Linking a new device.
- Revoking old sessions/tokens/devices.
- Restoring local data from backup.
- Re-establishing enterprise device trust or enrollment.

Avoid collapsing all of these into a single "password reset" operation. Each asset and credential has its own lifecycle, source of trust, and revocation method.

### 1.1. Distinguishing recovery from login, re-authentication, and restore

| Concept | Purpose | Example |
| --- | --- | --- |
| **Login/authentication** | Prove control over an active credential. | Using a passkey to sign in on the current phone. |
| **Re-authentication** | Re-verify the user prior to a sensitive action. | Using an existing passkey before changing recovery email. |
| **Recovery** | Restore access when trusted methods are lost or unusable. | Using a recovery code or authoritative proofing to re-enroll. |
| **Device migration** | Transfer allowed configuration and data to a new device. | Signing in on a new phone and registering a new passkey. |
| **Backup restore** | Recover backed-up data. | Restoring preferences and offline documents. |
| **Credential re-enrollment** | Create new credentials/authenticators after verification. | Registering a new TOTP seed or device key. |

Backup restore does not automatically restore trust. A backup can contain stale data, revoked tokens, or outdated configurations. The server must evaluate current state before permitting credentials to be used.

## 2. Assets and states requiring recovery

Before designing recovery, inventory what exists on the device and on the backend.

### 2.1. Device-side assets

- Access tokens, refresh tokens, and session state.
- Private keys in Keychain, Keystore, or hardware-backed storage.
- Passkeys or references to platform credentials.
- TOTP seeds, recovery codes, or enrollment data.
- Device registration, attestation state, and certificates.
- Local databases, offline files, caches, and downloaded content.
- Pending OAuth/OIDC transactions, `state`, `nonce`, and PKCE verifiers.
- Push notification registration tokens.
- Account/tenant selections and other app data.

Not every asset should be backed up or migrated to a new device. Refresh tokens, private keys, and device-bound credentials require explicit policies.

### 2.2. Server-side state

The backend may manage:
- Account status and identity mapping.
- Device inventory and `trusted`/`managed`/`lost`/`revoked` status.
- Sessions and refresh token families.
- Passkey/authenticator credential records.
- Certificate serial/fingerprints and revocation state.
- Recovery methods and recovery code verifiers.
- Recovery requests, challenges, approvals, and expirations.
- Risk signals, incident flags, and audit history.
- Tenant memberships, roles, and authorization epochs.

Recovery must update authoritative server state. Deleting tokens from the app does not revoke copied tokens; deleting a device record does not necessarily revoke associated certificates or refresh tokens.

## 3. Classifying recovery scenarios

Not every loss-of-control scenario carries the same risk.

| Scenario | Primary risk | Handling approach |
| --- | --- | --- |
| **Controlled device switch** | Out-of-policy credential or token transfer. | Authenticate on old device or independent recovery factor, enroll new device, revoke old device after confirmation. |
| **Lost phone** | Attacker may use still-active sessions/refresh tokens. | Report lost, revoke sessions/tokens/device binding, audit activity, and recover via another channel. |
| **Phone stolen while unlocked** | Attacker may access app or use local session. | Emergency containment, server-side revocation, rotate affected credentials, and assess accessed data. |
| **App reinstall** | Local keys or transactions lost; backend still holds old session. | Re-authenticate, inspect device registration, and re-enroll if needed. |
| **Lost SIM/phone number** | Cannot receive SMS OTP or SIM swap risk. | Use independent recovery method; never switch recovery to a new number via SMS alone. |
| **Lost passkey or security key** | Loss of one authenticator. | Use backup authenticator/recovery proofing, revoke lost credential if identifiable. |
| **Biometric change** | Key access control may become invalidated. | Re-authenticate and create new key/enrollment per policy. |
| **Account compromise** | Attacker may have altered recovery methods or added authenticators. | Incident response, freeze sensitive changes, revoke sessions/grants/credentials, and independent proofing. |
| **Employee offboarding** | Corporate devices and credentials remain active. | Offboarding, MDM action, disable account, and revoke credentials/tokens. |

A single incident can require multiple steps. For example, a controlled device swap can use the old device to approve the new one; once the old device is lost, the flow must switch to a recovery path with suitable proofing.

## 4. Assurance model for recovery

Recovery is a change of trust. The required level of proof depends on the consequences if an attacker hijacks the process.

### 4.1. Recovery assurance

Evaluate at minimum:
- Account value and accessible data.
- Privileged or administrative permissions.
- Whether lost credentials could be exploited by an attacker.
- Whether remaining recovery channels are independent of the lost channel.
- Signs of phishing, SIM swap, malware, or account takeover.
- Whether another registered device remains active.
- Whether recovery changes can be reversed or detected.
- Whether the organization has an authoritative identity proofing source.

For standard accounts, a pre-issued recovery code can be valid if well protected. For admins or sensitive accounts, another phishing-resistant authenticator, independent approval, or organizational proofing workflow may be needed.

### 4.2. Never use the same channel to request and verify

If a user loses their SIM and asks to switch recovery phone numbers, sending an OTP to the new number proves only control of the new number. It does not prove ownership of the existing account.

Similarly:
- A new email address does not verify an account.
- A device ID created by a new app install does not prove the returning user.
- Biometrics on a new phone do not prove the backend account belongs to the person holding the phone.
- Public profile details are not strong proof of identity.

Prefer pre-registered recovery factors, still-controlled trusted devices, backup passkeys, recovery codes, or authoritative independent proofing.

### 4.3. Risk-based recovery

Combine as appropriate:
- Step-up from an active authenticator.
- A previously registered device.
- Single-use recovery codes.
- Previously verified email/phone.
- Manager/helpdesk approval per procedure.
- Identity proofing aligned with account type.
- Waiting periods and notifications to old channels.
- Manual review when compromise signals appear.

Never mechanically sum multiple weak signals if they share the same root dependency. For example, email and SMS could both be compromised through a single telco or mailbox account. Source independence and control matter more than factor count.

## 5. Recovery codes and backup methods

A recovery code is a backup credential issued before the user loses their primary method. It helps when primary passkeys or MFA are gone, but must be guarded like a secret.

### 5.1. Issuing recovery codes

A sound process:
1. User authenticates with a sufficiently strong method.
2. Server generates random codes with sufficient entropy.
3. Display codes once and instruct the user to store them safely.
4. Store a verifier/hash server-side, never plaintext.
5. Record issuance timestamp, account, batch/version, and status.
6. Notify about recovery code generation via an appropriate channel.
7. When issuing a new batch, invalidate all prior codes per policy.

Never send recovery codes via email or push notifications as a permanent copy. Avoid logging codes or capturing them in analytics, clipboard history, or screenshots whenever possible.

### 5.2. Using recovery codes

When a user redeems a code:
- Identify the account and recovery transaction.
- Enforce rate limits and attempt counts.
- Compare verifiers safely.
- Mark the code consumed atomically.
- Prevent two concurrent requests from consuming the same code.
- Emit a recovery event and require enrolling a new method.
- Revoke the consumed code; if batch exposure is suspected, revoke the entire batch.

A consumed code must never be accepted again, even if the first request timed out after the server consumed it. The client should query recovery status or start a new transaction per server guidance.

### 5.3. Recovery codes are not an unlimited recovery bypass

Do not let a single code bypass all policies or maintain admin privileges indefinitely. Scope codes to a specific purpose:
- Initiating recovery.
- Enrolling a new authenticator.
- Confirming a single sign-in.
- Recovering a specific account.

After recovery, require the user to generate fresh backup methods and review old sessions/devices.

## 6. Passkey recovery and credential sync

Passkeys may sync within a platform ecosystem or remain tied to a specific authenticator/security key. Recovery depends on the credential type and the platform provider's account recovery mechanism.

### 6.1. Synced passkeys

Some passkeys sync via a platform account and can appear on a new device once the user recovers that ecosystem account. The RP may not know for sure how many devices hold the synced passkey.

Requirements:
- Explain to users that sync availability depends on platform/account settings.
- Protect the platform account used to sync passkeys with strong authentication.
- Never treat a passkey appearing on a new machine as sole proof for sensitive account recovery.
- Let users view registered RP credentials and revoke them when needed.
- Require step-up for actions modifying recovery settings or privileges.

### 6.2. Device-bound passkeys and security keys

Credentials bound to a specific authenticator may not migrate to a new device. If the device/key is lost:
- Use a registered backup passkey or security key.
- Use recovery codes or recovery proofing per policy.
- Revoke the lost credential when identifiable.
- Register a new credential after verifying the account.
- Check for the last remaining credential to avoid locking out the account.

Never assume every passkey is exportable or backed up. RPs need a recovery strategy independent of any single device.

### 6.3. Do not link accounts solely by email

When recovering passkeys via a platform account or IdP, never auto-link internal accounts solely because emails match. Use verified `issuer`-`subject` pairs and require proof of control over the target account. On account collisions, hold pending and require review instead of silently merging.

## 7. TOTP, push, and recovery when losing an authenticator

Losing a phone can mean losing the TOTP app or push authenticator. Handle each type specifically.

### 7.1. TOTP

A TOTP seed is a long-term secret; OTP codes are valid only for a short time step. If a device holding the seed is lost:
- Revoke the old seed/credential per account policy.
- Never simply wait for the current OTP code to expire.
- Recover using pre-registered backup methods or independent proofing.
- Enroll a new seed via secure provisioning.
- Verify a fresh code before activating.
- Revoke used recovery codes if redeemed.

Never ask users to send QR enrollment secrets or TOTP seeds to the helpdesk.

### 7.2. Push authenticators

If a device receiving push approvals is lost:
- Cancel old device registrations/push bindings.
- Revoke associated sessions/tokens.
- Enroll the new device through sufficiently strong authentication/recovery.
- Audit unusual push approvals before and after the loss timestamp.
- Never send approval challenges to a new device before enrollment finishes.

Notification service push tokens are not standalone authentication credentials. Server-side challenges and user-intent verification remain required.

### 7.3. SMS and SIM swap

Phone numbers can be ported to another SIM/eSIM, recycled, or hijacked via carrier social engineering. SMS OTP must not serve as the sole recovery proof for high-value accounts.

If SIM swap is suspected:
- Pause SMS-based recovery.
- Use pre-registered independent channels.
- Contact the carrier via official channels where appropriate.
- Inspect recent phone number and recovery method changes.
- Revoke sessions/tokens if takeover signs appear.
- Never update to a new number solely based on an OTP sent to that number.

## 8. Lost devices: containment first, recovery second

When a device is lost or stolen, prioritize cutting off an attacker's ability to keep using active credentials. Account recovery and containment can proceed in parallel, provided states remain clear.

### 8.1. Containment steps

1. Record time of loss, device, account, and data scope.
2. Flag the device record as `lost`/`suspected compromised`.
3. Revoke refresh token families, app sessions, and device-bound credentials per policy.
4. Revoke certificates or key registrations if present.
5. Evaluate already-issued access tokens; use introspection, state checks, or bounded lifetimes to narrow exposure.
6. Block push approvals to the old device.
7. Audit anomalous logins, token exchanges, account modifications, and recovery events.
8. Notify via an independent verified channel.
9. If corporate data resides on the device, trigger appropriate MDM/incident response.

Never rely on remote wipe as the sole control. The device could be offline, powered down, or fail to receive commands. Server-side revocation must execute immediately once authorized.

### 8.2. Already-issued access tokens

Revoking a refresh token does not necessarily invalidate existing JWT access tokens immediately. Resource servers may keep validating them offline until `exp` without additional state checks.

Know:
- Access token lifetime.
- Whether introspection or a denylist exists.
- Whether account/session versioning is enforced.
- Which resources check status online.
- Propagation time to gateways and APIs.
- Whether tokens are sender-constrained.

For sensitive actions, enforce online state checks or suitable revocation mechanisms. Never promise instant blocking of all requests if the architecture does not guarantee it.

## 9. Controlled device switching

When the user still holds the old device, it can confirm the new device. This is usually smoother than lost-device recovery, yet still requires transaction binding.

### 9.1. Device migration workflow

1. User signs in on the new device via OIDC/native flow or existing authentication.
2. Server creates a pending device enrollment with a challenge and transaction ID.
3. Old device receives a notification or approval prompt.
4. User reviews new device details, timestamp, approximate location, and purpose.
5. Old device confirms using an appropriate authenticator.
6. New device generates a key pair in Keychain/Keystore or enrolls a passkey.
7. Server verifies proof of possession/attestation per policy.
8. New device is marked `active` upon completion.
9. User chooses to keep or revoke the old device; policy may auto-revoke after an overlap window.
10. Log audit events and notify via verified channels.

### 9.2. Never approve blindly

Never display a bare "Approve new device" button without context. Users need to see:
- Device name/type at a trustworthy level of detail.
- App and account being linked.
- Timestamp and transaction reference.
- Environment or approximate location if available.
- Which permissions the action grants.
- How to deny or report unwanted requests.

Approval must bind to the exact challenge and device; never use a generic push approval that can be replayed for a different enrollment.

### 9.3. Overlap and revoking the old device

Keeping two devices active during a brief transition can be allowed if policy permits. Define limits for:
- Start/end timestamps.
- Permitted rights and resources.
- Which credentials are usable.
- Handling when new enrollment fails.
- Conditions for revoking the old device.
- Alerts if the old device continues activity after migration.

For lost or compromised devices, do not grant standard overlap; containment requires prompt revocation.

## 10. App reinstalls, backups, and restores

Reinstalled apps may lose local storage while the server still holds sessions or device registrations. Backups can restore data that should no longer be trusted.

### 10.1. Classifying backup data

| Data | Reference handling |
| --- | --- |
| Theme, locale, preferences | May back up if non-sensitive. |
| Public content cache | May back up per policy. |
| Personal offline data | Encrypt, enforce retention, and verify account post-restore. |
| Access tokens | Usually unnecessary to back up; can be re-acquired after auth. |
| Refresh tokens | Exclude from backup/migration unless explicit design and platform protection exist. |
| Device-bound private keys | Do not export/back up if policy requires device binding. |
| Pending PKCE verifier/`state` | Do not restore old transactions as new logins; discard past TTL. |
| TOTP seeds/recovery codes | Exclude from standard app backups. |

### 10.2. Restore must not auto-resume sessions

After restore:
- Check account status and device registration.
- Verify keys exist and remain OS-protected.
- Verify tokens if present; never trust client caches.
- Re-authenticate if device binding or tokens are no longer valid.
- Enroll new keys/passkeys if old credentials did not migrate.
- Clear expired pending transactions.
- Never resurrect revoked sessions.

### 10.3. Local data encryption

Sensitive offline data should be encrypted with a key kept in secure storage. Account for:
- Key invalidation when biometrics/passcodes change.
- Backup/restore and key availability.
- Account deletion and wiping local data.
- Cache files, thumbnails, database journals, and temporary files.
- Screenshots/app-switcher snapshots.
- Logs and crash reports.

Deleting a database record does not guarantee all copies in caches, backups, or filesystems are gone. Clear data lifecycles and retention policies are required.

## 11. Helpdesk recovery and identity proofing

When users lose every authenticator, support-assisted workflows may be required. This path carries high risk because people and operational processes are targets for social engineering.

### 11.1. Helpdesks must not rely on easily obtainable data

Never rely solely on:
- Full name, date of birth, or address.
- Discoverable employee IDs.
- Email/phone number just supplied by the requester.
- Screenshots of the app or device.
- Social media profile information.
- Caller ID or call display names.

Such details can be leaked, spoofed, or reused. Proofing must match account tier and organizational policy.

### 11.2. Secure support process

- Identify the account and intake the request via official support channels.
- Check account status, tenant, active incidents, and recovery history.
- Use approved independent proofing methods.
- Separate requester, verifier, and approver for privileged accounts.
- Log ticket, reason code, and evidence reference; never log secrets.
- Create pending recovery with a TTL and bounded actions.
- Notify the old verified channel if still reachable.
- After approval, allow enrolling a new authenticator per transaction.
- Revoke old credentials/sessions and inspect downstream tokens.
- Audit every admin action and provide an appeal/dispute channel.

Helpdesk staff must never ask users to read passwords, OTPs, recovery codes, or private keys. Never send temporary passwords over plain email or unauthenticated chat.

### 11.3. Dual control and delays

For admin, financial, or sensitive-data accounts, require two independent approvers. Time delays give legitimate owners a window to detect unauthorized recovery. However, delays do not replace proofing and are inappropriate during emergency containment.

Policies should define:
- Which actions require dual control.
- Who has approval authority.
- Delay durations and cancellation conditions.
- Handling when incident flags are set.
- Notifications and escalations.
- Post-recovery audits and reviews.

## 12. Recovery state machine

Recovery requests should follow explicit states. Clients must never transition requests directly to `approved` or `completed`.

| State | Meaning | Valid transitions |
| --- | --- | --- |
| **initiated** | User starts recovery. | `verifying` or `cancelled`. |
| **verifying** | Checking account, evidence, and risk. | `pending_approval`, `approved`, or `rejected`. |
| **pending_approval** | Awaiting authorized approver. | `approved`, `rejected`, or `expired`. |
| **approved** | Evidence and policy requirements met. | `enrollment_pending` or `completed`. |
| **enrollment_pending** | User enrolling new authenticator. | `completed`, `failed`, or `expired`. |
| **completed** | New credential active, old state handled. | New request if needed. |
| **rejected** | Recovery failed policy checks. | New request with valid evidence. |
| **expired** | Challenge/approval exceeded TTL. | Create new request. |
| **cancelled** | Request canceled prior to completion. | Create new request. |
| **failed** | Technical error or enrollment failure. | Bounded retry or new request. |

Each transition requires actor, timestamp, reason, request ID, and preconditions. Challenges and approvals should be single-use and bound to specific accounts/devices/actions.

### 12.1. Transaction binding

Recovery challenges should bind to:
- Stable account ID.
- Request ID and current state.
- Target new device or credential.
- Permitted action.
- TTL, nonce, and single-use consumption.
- Approval snapshot if applicable.
- Policy version and risk outcome.

If the user changes the target device or credential after approval, re-verification/re-approval is mandatory. Never reuse an approval for one device to enroll another.

### 12.2. Idempotency and concurrency

Concurrent recovery requests can arrive from retries, multiple tabs, or simultaneous user and helpdesk actions. Use idempotency keys, version/ETags, and transactions to prevent:
- Consuming one recovery code twice.
- Adding two devices unintentionally.
- Stale requests overwriting newer state.
- Replaying approvals.
- Re-issuing refresh tokens after revocation.
- Re-opening an account while an incident remains active.

## 13. Post-recovery: rotating, revoking, and auditing the account

Completing recovery is more than just "being able to sign in again." Old credentials and sessions must be evaluated for trustworthiness.

### 13.1. Credential rotation

Depending on the incident:
- Enroll a new passkey and revoke the lost credential.
- Issue a new TOTP seed and revoke the old seed.
- Generate a new recovery code batch and consume/revoke the old batch.
- Issue a new device certificate and revoke the old certificate.
- Generate a new device key and remove the old public key.
- Change the password if exposure is possible.
- Update push/device registrations.

Do not rotate every credential blindly without risk or policy justification, but explicitly document which credentials were affected and why others were kept.

### 13.2. Session and token revocation

Revoke:
- Related browser/application sessions.
- Refresh token families.
- OAuth grants if unauthorized issuance is suspected.
- Device bindings and certificates.
- Access tokens via revocation/introspection/state checks or bounded lifetimes.
- Downstream service sessions where policy requires.

If APIs verify JWTs offline, already-issued tokens may remain accepted until expiry. Understand propagation and architectural limits; never promise instant revocation unless resource servers enforce state checks.

### 13.3. Checking for unauthorized changes

Post-recovery, audit:
- Email/phone/login identifiers.
- Recovery methods.
- Passkeys, TOTP, security keys, and certificates.
- OAuth app consents and linked IdPs.
- Roles, groups, and tenant memberships.
- Session/device inventory.
- Recently created API keys or credentials.
- Logins, token exchanges, and transactions since the compromise window.

If unauthorized changes are found, open an incident and investigate accessed data rather than merely resetting credentials.

## 14. Enterprise mobile recovery and MDM

In enterprise environments, devices may be managed by Mobile Device Management (MDM) or Enterprise Mobility Management (EMM). Recovery must coordinate identity lifecycles with device lifecycles.

### 14.1. Lost corporate devices

Organizations can:
- Mark the device lost in MDM.
- Lock or wipe the device per policy and management authority.
- Revoke certificates/device identities.
- Disable managed apps or work profiles.
- Revoke sessions/tokens and account access.
- Audit synced corporate data.
- Provision a replacement device and re-enroll.

Remote wipe can erase personal data unintentionally if devices are not properly partitioned. Use management actions aligned with device ownership and policy.

### 14.2. Work profiles and BYOD

For Bring Your Own Device (BYOD), organizations may manage only a work profile/container. Recovery must separate personal and corporate data:
- Revoke work credentials and app sessions.
- Delete or retire corporate data per policy.
- Avoid wiping personal data outside authorized scope.
- Re-issue device certificates and app configurations.
- Verify consent, privacy notices, and audits.

### 14.3. Offboarding

When an employee leaves the organization:
- Disable identity/account at the authoritative source.
- Revoke mobile sessions, refresh tokens, certificates, and device bindings.
- Remove managed accounts/work profiles per policy.
- Revoke cloud/API permissions and app grants.
- Verify devices are returned or retired.
- Retain audit evidence per retention rules.
- Never rely solely on removing the app from the phone.

## 15. Threat model for mobile recovery

| Threat | How it occurs | Impact | Control |
| --- | --- | --- | --- |
| **Recovery channel takeover** | Attacker compromises email/SIM and requests reset. | Account takeover via recovery path. | Independent channels, proofing, delays, notifications to old channel. |
| **SIM swap** | Carrier social-engineered to port number. | Attacker receives SMS OTP/recovery. | Never use SMS as sole proof; independent verification. |
| **Helpdesk social engineering** | Attacker impersonates employee to request MFA reset. | Authenticator bypass. | Proofing, tickets, dual control, and audit. |
| **Recovery code theft** | Codes saved in photos, email, or cloud notes leak. | Attacker redeems code to seize account. | Display once, hashed verifiers, single-use consume, batch revocation. |
| **Device loss with active token** | Lost device keeps active refresh token/session. | Attacker retains access. | Server-side revocation, device inventory, short lifetimes. |
| **Stale JWT after revoke** | API validates tokens offline. | Old access token stays valid. | Introspection/state checks, versioning, or suitable TTLs. |
| **Passkey sync account compromise** | Platform account syncing passkeys is breached. | Attacker restores synced credentials. | Protect platform account, RP recovery controls, credential review. |
| **Callback/recovery replay** | Old challenge or approval reused. | Unapproved credential enrolled. | TTL, nonce, single-use consume, transaction binding. |
| **Device enrollment injection** | New device added without proper approval. | Attacker establishes persistent access. | Proof of control, device context, approval, and audit. |
| **Biometric fallback downgrade** | Recovery drops to weaker fallback. | Lowers account assurance. | Minimum assurance policy and review. |
| **Backup credential resurrection** | Restore brings back old tokens/secrets. | Revoked credentials reused. | Exclude secrets, re-authentication, server state checks. |
| **Account linking confusion** | Auto-linking new identity on matching email. | Mis-linking or takeover. | Issuer-subject mapping and proof of control of target account. |
| **Recovery race** | Concurrent transactions modify account. | Inconsistent credential/session state. | State machine, versioning, idempotency, atomic updates. |
| **False device trust** | Trusting client-sent device ID or attestation boolean. | Spoofed device accepted. | Server-side attestation verification and challenge freshness. |

## 16. Practical scenario: losing both phone and SIM

**Context:** Employee Huy uses an internal app on an Android phone. The app stores a refresh token in Android Keystore-backed storage, a push authenticator, and a device key. Huy loses both the phone and SIM. A stranger could pick up the unlocked device. Huy can still access corporate email from a registered laptop.

**Analysis:**

1. SMS to the old number cannot be used as recovery proof because the SIM is lost and could be ported elsewhere.
2. Corporate email on the laptop may serve as one channel, but that laptop session/device must still be verified trustworthy and uncompromised.
3. The refresh token can keep working even though the owner no longer controls the app on the phone.
4. Local biometric/Keystore protections reduce certain risks but do not guarantee a lost device cannot be used.
5. Device ID alone is insufficient to identify exact credentials needing revocation.

**Handling workflow:**

- Huy reports the loss through the official support portal from the laptop or a verified channel.
- Security team verifies the account and device state, marking the device `lost`.
- Backend revokes the refresh token family, app session, and device binding; revokes certificates/key registrations if present.
- Block push approvals to the old device and suspend SMS recovery.
- Audit login history, token exchanges, recovery methods, and account modifications since the time of loss.
- Huy completes proofing via an organization-approved independent method.
- The new device enrolls with a fresh key pair; the app receives new tokens after authentication.
- Replacing the SIM via the carrier does not automatically reopen recovery; the new number must be verified and updated in a separate transaction.
- Send notifications to trusted channels, retain audit references, and evaluate remaining token/access windows.

**Question:** If Huy can log in on the laptop, should we immediately add a new phone number and a new passkey? Not automatically. The laptop session must be evaluated for freshness and trust; recovery actions require appropriate step-up/approval, verification of the new values, and cleanup of the lost phone's credentials.

## 17. Mobile recovery design checklist

- [ ] Classify scenarios: device switch, lost device, reinstall, lost authenticator, compromise, or offboarding.
- [ ] Inventory credentials, sessions, device bindings, certificates, recovery methods, and local data.
- [ ] Scale recovery assurance to account value, privileges, and compromise indicators.
- [ ] Use pre-registered recovery factors or independent proofing; never self-verify with a new channel.
- [ ] Never rely solely on SMS/SIM or public profile data as proof for sensitive accounts.
- [ ] Issue high-entropy recovery codes, show once, store verifiers, and consume atomically.
- [ ] When issuing a new recovery code batch, revoke the previous batch per policy.
- [ ] Provide backup authenticators and prevent account lockout when deleting the last credential.
- [ ] Understand synced passkeys vs. device-bound credentials; never assume all passkeys migrate.
- [ ] Bind device enrollment to specific challenges, transactions, accounts, and approvals.
- [ ] On device loss, prioritize containment: revoke sessions/tokens/device keys/certificates and push bindings.
- [ ] Understand JWT access tokens may remain valid after refresh token revocation; define state/revocation windows.
- [ ] Exclude refresh tokens, private keys, TOTP seeds, or pending transactions from backups outside policy.
- [ ] Post-restore, check account/device state and require re-authentication or re-enrollment when needed.
- [ ] Helpdesk uses proofing, tickets, separation of duties, and dual control for high-risk accounts.
- [ ] Maintain a recovery state machine with TTLs, single-use challenges, approval snapshots, and idempotency.
- [ ] Post-recovery, review authenticators, recovery methods, OAuth grants, roles, sessions, and anomalous activity.
- [ ] Coordinate MDM/EMM for corporate devices, BYOD, wiping, and offboarding.
- [ ] Notify via old verified channels; provide a way to contest unwanted recovery.
- [ ] Audit actor, target, evidence reference, policy, decision, and outcome; never log secrets.
- [ ] Test SIM swap, helpdesk social engineering, recovery replay, token resurrection, races, and device loss.

## 18. Self-check questions

**1. What is mobile recovery?**  
It is the process of restoring access and trust when a user loses a device, authenticator, or session, or suspects credentials were exposed.

**2. How does recovery differ from login?**  
Login uses an active credential; recovery replaces or re-establishes authentication paths when old methods are unavailable, thus requiring separate proofing and controls.

**3. Why is an OTP sent to a new phone number insufficient to recover an account?**  
It proves access only to the new number, not control over the existing account.

**4. What properties must recovery codes have?**  
High entropy, secure issuance, shown once, stored as verifiers/hashes, consumed atomically, and never reused.

**5. Does a synced passkey mean the RP knows every device holding the credential?**  
No. RPs generally lack visibility into every device receiving synced passkeys; dedicated credential management and recovery controls are needed.

**6. Does losing a phone require revoking refresh tokens?**  
Yes, whenever the device/token could be used by someone else. Revoke token families and sessions/device bindings within scope.

**7. Does revoking a refresh token guarantee old JWT access tokens expire immediately?**  
No. Resource servers may keep accepting JWTs until `exp` unless introspection, state checks, or revocation mechanisms exist.

**8. Do biometrics on a new phone prove the account owner?**  
No. They verify the local user on the device under OS policy; account recovery still requires independent evidence.

**9. Why does helpdesk recovery require dual control?**  
Because support agents can be social-engineered; separating requester, verifier, and approver reduces the chance of one person bypassing controls.

**10. What should be checked after recovery?**  
New and old credentials/authenticators, sessions/tokens, device bindings, recovery methods, OAuth grants, role/tenant changes, and activity since the compromise window.

**Key takeaway:** Mobile recovery is a high-risk change of trust. Verify with independent evidence, never let a new channel prove itself, contain lost devices with server-side revocation, issue replacement authenticators via bound transactions, and audit old tokens/sessions. Backups or local biometrics do not automatically restore server access; backend account state and policy determine whether recovery is safe.
