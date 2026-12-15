# Preventing Reuse of Revoked Authenticators and Controlling Active Sessions

## 1. Revoking MFA Does Not Mean Terminating Access

An employee reports losing a security key used to sign into an administrative account. Support removes the key from the MFA method list. From that point on, the key can no longer perform **new authentications**. However, whoever picked up the device or hijacked the account beforehand may still hold **session cookies, refresh tokens, or a valid SSO session**. Those sessions do not vanish simply because the key was deleted.

Another scenario: a phone running a TOTP app is suspected of secret exposure. The user deletes the app on the old phone, yet the service keeps the old TOTP seed in its database. Any copy of the seed an attacker grabbed can still generate valid codes. **Uninstalling an app is not revoking an authenticator at the verifier.**

This lesson belongs to the **Factor Enrollment and Lifecycle** chapter in general **Multi-Factor Authentication (MFA)** security knowledge, independent of specific programming languages, operating systems, or identity providers.

**After this lesson, you will be able to:**

- Distinguish **disabling an authenticator**, **revoking credentials**, **cancelling pending challenges**, and **revoking sessions/tokens**.
- Design an authenticator lifecycle with clear states preventing revoked authenticators from being reused.
- Understand why session cookies, JWT access tokens, refresh tokens, SSO, and remembered devices require separate handling.
- Select revocation scope by risk: one authenticator, sessions tied to a device, or all sessions of an account.
- Prevent race conditions, stale caches, uncontrolled re-enrollment, and recovery through compromised channels.
- Build runbooks and test suites proving revocation **takes real effect** rather than merely updating the UI.

> **Principle:** preventing reuse of revoked authenticators means **the verifier must reject fresh proofs from that credential**. Controlling active sessions is an **additional requirement**: access granted prior to or during revocation must also be handled.

## 2. Which Objects Actually Need Revocation?

In an MFA system, these objects have separate lifecycles:

| Object | Meaning | Example When Revoking |
| --- | --- | --- |
| **Authenticator** | User-controlled tool generating authentication proof. | Physical FIDO2 key, TOTP app, push device, PIV card. |
| **Bound credential** | Service-side record binding public key, seed, number/ID, or auth key to account. | Removing/disabling a passkey's credential ID from the account. |
| **Authentication challenge** | Incomplete authentication request with expiry and state. | Cancelling `PENDING` OTP or push requests. |
| **Session** | Sign-in state issued to browser/app. | Invalidating active session on a lost phone. |
| **Access token** | Authorization proof to access resources for a period. | Blocking active tokens or waiting out short expiry per supported mechanism. |
| **Refresh token / grant** | Mechanism to obtain new access tokens without full re-login. | Revoking the compromised device's refresh token family. |
| **Remembered device** | Trust record that may reduce MFA prompt frequency. | Clearing "remember this device" tied to a lost machine. |
| **Account / privileges** | Identity and permissions allowed by the application. | Locking account on suspected full takeover; stripping roles on departure. |
| **Recovery credential** | Recovery codes, recovery contacts, or other re-issuance methods. | Invalidating exposed recovery code set and re-issuing per workflow. |

**Deleting one row in an authenticator list does not replace the remaining steps.** Specifically, revoking an authenticator does not automatically resolve already-issued sessions, valid tokens, remembered devices, or account privileges.

### 2.1. Distinguishing "Lost Device" vs. "Exposed Credential"

- **Lost phone:** may require revoking credentials enrolled on that phone and sessions tied to it, depending on identifiability.
- **TOTP seed exposure:** you cannot merely "revoke the stolen copy" when legitimate and stolen copies share one seed. **Rotate the seed and invalidate the old seed** at the verifier.
- **Passkey exposure at one service:** the RP must reject the matching credential public key; removing a record at one RP does not delete key copies on devices or revoke credentials at other RPs.
- **Lost certificate smartcard:** inspect state of **card, key, PKI certificate, and sessions**. Revoking a certificate via CA also does not automatically lock accounts across services or invalidate all cookies.

## 3. Lifecycle of an Authenticator

A minimal state model can use:

| State | Meaning | Accepts New Authentications? |
| --- | --- | --- |
| `PENDING_BINDING` | Linking in progress, initial checks incomplete. | **No**, except bounded link-verification steps. |
| `ACTIVE` | Enrolled and eligible under policy. | **Yes**, if proof and other conditions are valid. |
| `SUSPENDED` | Temporarily disabled during investigation or operations. | **No** while suspended. |
| `REVOKED` | Binding revoked; no longer allowed to authenticate. | **No**. |
| `REPLACED` | Old credential replaced by a new credential. | **No** for the old credential. |
| `EXPIRED` | Credential/certificate expired per policy. | **No**. |

```mermaid
flowchart TD
    A["PENDING_BINDING"] -->|"Enrollment verification succeeds"| B["ACTIVE"]
    A -->|"Cancelled or expired"| C["REVOKED"]
    B -->|"Suspended on suspicion"| D["SUSPENDED"]
    D -->|"Approved restoration"| B
    B -->|"Lost, leaked, departed, revocation requested"| C
    B -->|"Replaced authenticator"| E["REPLACED"]
    B -->|"Credential/cert expired"| F["EXPIRED"]
    D -->|"Risk confirmed"| C
    C --> G["Never re-accept old credential"]
    E --> G
    F --> G
```

The model above is a **modeling proposal**, not mandatory state names from NIST or every vendor. In real systems, every credential needs a **stable identifier**, owner, method type, bind timestamp, change timestamp, current state, and state version or equivalent to prevent overwrites.

### 3.1. Revocation Cannot Be Reversed by Reusing Old Evidence

For credentials marked **permanently revoked**, never flip back to `ACTIVE` simply because the user plugs the card back in or an old OTP suddenly matches. To resume use, enforce a **fresh issuance/enrollment workflow with proper identity verification**, typically with a new key or secret when revocation involved exposure.

`SUSPENDED` may be reopened following investigation and approval if the authenticator is confirmed still safe. **Un-suspending** differs from **reusing a credential confirmed untrustworthy**.

### 3.2. Record Exact Reason and Timestamp

A revocation event should capture:

- Affected **account and credential ID**.
- Reason: lost, suspected compromise, secret leak, device replacement, contract end, or user request.
- Requesting subject and approving person/system per policy.
- **Effective timestamp** recorded by a trusted system.
- Scope: single authenticator, single device, multiple sessions, or entire account.
- Execution outcome, propagation state across dependent services, and errors requiring follow-up.

Logs store only required metadata; **never store TOTP seeds, private keys, OTPs, PINs, recovery codes, or raw session tokens**.

## 4. Mandatory Requirements to Prevent Reuse of Revoked Credentials

Upon receiving a new authentication request, the verifier must not only verify whether the signature or OTP matches. It must also check **whether the credential is permitted at decision time**.

Baseline set of conditions:

1. Credential belongs to the exact **account** authenticating.
2. Credential completed binding; current state is `ACTIVE`.
3. Credential is unexpired, unrevoked, and unlocked per policy.
4. Cryptographic proof, OTP, or authenticator output is valid and **bound to the right challenge/session**.
5. Satisfies anti-replay, attempt limits, and required assurance level.
6. No account restrictions or other risks prohibit access.

Example: a WebAuthn key produces a **mathematically valid signature**, yet its credential ID was removed from the trusted list. Authentication must **fail**. Never treat a valid signature as self-evident proof the credential is still permitted to sign in.

### 4.1. Do Not Just Delete from the UI

A dangerous flaw is hiding an authenticator from "My Devices" while the backend keeps accepting the old public key/seed. UI deletion is merely a **command request**; verify that verifier state updated.

Minimum checks post-revocation:

- Use the old authenticator to initiate a **new authentication request** in a test environment -> rejected.
- If multiple verifiers/nodes exist, every node rejects the old credential when deciding authentication.
- A **pending** login request using the old credential cannot finish after revocation.
- Re-binding APIs disallow enrolling a revoked credential through an unauthorized path.

### 4.2. Protecting Revocation Operations from Abuse

**Revocation is a sensitive action**, yet can also be an urgent step needed fast. Define workflows by context:

- **Account owner self-revocation:** require commensurate reauthentication, especially when deleting a strong or final method.
- **Support staff:** verify requester, restrict privileges, log, and require approval when needed.
- **Security system auto-revocation on strong signals:** follow approved rules with alerts and handling for false positives.
- **Departing administrators:** identity governance proactively disables accounts and associated credentials.

If users lose devices and have no authenticator left to reauthenticate, route to **recovery**, not an unverified MFA-removal shortcut.

## 5. Safe Revocation Sequence

An operational sequence may include:

1. **Verify request:** requester holds revocation authority and right scope.
2. **Assess risk:** simply broken/lost, or signs someone else already signed in?
3. **Mark disallowed at verifier:** credential state switches to `REVOKED` with timestamp and change version.
4. **Cancel incomplete challenges:** related OTP/push/challenges cannot complete post-revocation.
5. **Handle issued sessions and tokens:** scope per risk; may need to revoke all account sessions and refresh tokens.
6. **Revoke secondary state:** "remembered device" markers, SSO sessions, suspected-exposed recovery credentials as applicable.
7. **Notify and audit:** send alerts over protected channels; never treat notifications as authentication proof.
8. **Enroll new authenticator:** only after matching verification/recovery workflow.
9. **Verify effectiveness:** old credential fails, target sessions blocked, and new authenticator works.

```mermaid
flowchart TD
    A["Receive revocation request"] --> B["Verify identity/authority and scope"]
    B --> C["Invalidate credential in trusted state store"]
    C --> D["Cancel pending challenges / block unauthorized re-binding"]
    D --> E{"Session/token compromise risk?"}
    E -->|High or unknown| F["Revoke related sessions, refresh tokens, and trust grants"]
    E -->|Low, planned replacement| G["Determine session scope per policy"]
    F --> H["Sync services and verify"]
    G --> H
    H --> I["Notify, audit, re-issue with verification"]
```

**Order matters:** first stop **new authentications** with untrusted credentials, then handle pre-existing access grants per scope. High-security systems may need to **simultaneously block** credentials and sessions during incident response rather than waiting for background jobs.

### 5.1. Do Not Equate "Command Received" with "Effect Applied"

When an identity service reports "key deleted," know whether that means:

- Command was **enqueued**?
- Credential flipped to `REVOKED` in the **authoritative state store**?
- Verifiers/caches picked up the change?
- Related sessions/tokens were blocked per policy?
- Dependent applications updated their state?

In distributed systems, a success response does not automatically prove **every entry path** stopped working.

## 6. Revocation Specifics by MFA Method

| Method | What Must Be Invalidated? | Limits to Remember |
| --- | --- | --- |
| **FIDO2/WebAuthn security key** | Bound credential ID/public key record at the **Relying Party (RP)**. | Deleting on one service does not erase the physical key or other services' credentials. |
| **Synced passkey** | Matching credential at RP and, if needed, related sessions/devices. | RP may be unable to delete private keys synced inside the user's ecosystem; RP-side rejection remains mandatory. |
| **TOTP** | Old TOTP seed/enrollment; reject codes from that seed. | Two apps sharing one seed cannot be distinguished from a single TOTP code; usually requires **seed rotation**. |
| **HOTP** | HOTP credential/secret and counter state. | Never just reset the counter to "revoke" a leaked secret copy. |
| **Push authenticator** | Device/auth-key record, push binding, and pending challenges. | Deleting a push token at the notification sender does not replace disabling the credential at the verifier. |
| **SMS/voice OTP** | Account's number/channel binding, unexpired challenges, old number rights. | Changing phone numbers is sensitive; SIM-swapped/reassigned numbers can still receive codes. |
| **PKI/PIV smartcard** | Certificate/key or card status per PKI, account rights, and sessions. | CRL/OCSP and caches carry latency; certificate revocation does not auto-kill sessions. |
| **Recovery codes** | Code set or individual single-use codes; consumed state. | Never re-issue codes via a path relying solely on untrusted lost codes/devices. |
| **Local biometrics** | Credentials/keys unlocked by biometrics, or authenticator permission. | Cannot "change fingerprints" like passwords; remote auth usually relies on cryptographic proof, not raw prints. |

### 6.1. Example: Cloned TOTP

If a user scans the same seed-bearing QR into two apps, both generate **identical codes** at each time step. When one device is lost or seed leak is suspected, the verifier **cannot tell which copy produced which code** from the OTP value alone.

Safe remediation is **invalidating the old seed**, enrolling a new seed via an appropriate verification flow, and verifying old-seed codes fail. Uninstalling the app on one phone **does not revoke** existing copies.

### 6.2. Example: Revoking One Passkey

An RP may let users view credentials by device/enrollment date. When revoking credential ID `cred-A`, the verifier must reject WebAuthn requests using `cred-A`, even if signatures still verify against the old public key.

If the user still holds enrolled `cred-B` meeting policy, they can keep signing in with `cred-B`. Do not wipe all passkeys on an account **if only one credential lost trust and remaining risk was assessed**; conversely, if account takeover or unauthorized credential tampering is suspected, broader revocation may be needed.

## 7. Active Sessions: Why Revoking the Authenticator Is Not Enough

A session issued after successful MFA can keep operating **without re-prompting MFA on every request**. It may rely on:

- Application-issued session cookies.
- Identity Provider (IdP) SSO session tokens.
- API access tokens.
- Refresh tokens minting new access tokens.
- Remembered trusted-device markers.
- App sessions on another phone or workstation.

Example: an attacker hijacks an admin session **before** the FIDO2 key is revoked. If the app keeps honoring that cookie, the attacker keeps operating even though they can no longer use the key for new sign-ins.

**Two separate questions to answer:**

1. **Can the old credential perform new authentications?** -> check authenticator state.
2. **Is previously granted access still accepted?** -> check sessions/tokens/grants.

### 7.1. Narrow or Full Session Revocation?

| Scenario | Scope to Consider | Rationale |
| --- | --- | --- |
| Planned security key upgrade, no compromise signs | Revoke old credential; handle sessions per policy and risk. | Avoids needless disruption while ensuring the key swap was properly authenticated. |
| Single device lost with identifiable sessions on it | Revoke credential and **sessions/refresh tokens tied to the lost device**. | Reduces risk of others unlocking the device or holding its tokens. |
| Password and TOTP seed leaked; unknown if attacker logged in | Usually requires **revoking account sessions/tokens**, rotating secrets, and auditing authenticators. | Cannot identify which sessions remain trustworthy. |
| Unfamiliar credential found added to account | Lock/block risk, revoke unfamiliar credential and suspicious sessions; consider all-sessions revoke. | Account takeover may have occurred. |
| Employee departure | Disable account, authenticators, sessions/refresh tokens, and related rights. | Terminate access across all paths. |
| Lost backup key never used on current devices | Revoke credential; decide on active sessions via risk signals. | Not every lost method implies every session was hijacked. |

No "every revocation must log out all devices" rule fits every app. Yet when **takeover is suspected** or safe sessions cannot be proven, broad revocation warrants serious consideration.

## 8. Session and Token Revocation Mechanisms

### 8.1. Server-Side Sessions

If the browser holds a **session ID** tracked on the server, the service can:

1. Mark the session `REVOKED` or delete authoritative state.
2. Reject subsequent requests carrying that session ID.
3. Revoke related sessions if policy requires.
4. Clear client-side cookies when possible.

**Deleting browser cookies is insufficient**: stolen copies of the session ID may exist elsewhere. The decisive factor is **the server stopping acceptance** of that session ID.

### 8.2. Self-Validating JWT Access Tokens

A signed **JWT** access token can have its signature and expiry checked by APIs **without calling the IdP** on every request. After MFA credentials are revoked, old JWTs may remain cryptographically valid and unexpired.

Control options include:

- **Short-lived access tokens** to bound residual usability when state checks are absent.
- **Introspection or session state/denylist** where architecture allows, especially for sensitive APIs.
- **Token/session version** or revocation timestamp checked by resource servers against a trusted source.
- **Re-verifying assurance and recency** prior to privileged actions instead of trusting old claims alone.
- **Sender-constrained tokens** in certain architectures to curb copied-token use; does not replace handling compromised tokens.

**Instant revocation of a self-contained JWT cannot be guaranteed merely by deleting an MFA credential or refresh token** if resource servers keep accepting that JWT without revocation checks. When a token actually stops working depends on architecture and real TTL.

### 8.3. Refresh Tokens and Token Families

Refresh tokens typically obtain fresh access tokens. Blocking only the current access token while leaving the lost device's refresh token valid lets whoever holds the refresh token keep minting new tokens.

Revoke **the matching refresh token or grant** and, when appropriate, **the entire token family** tied to the compromised session. If using refresh token rotation, verify **reuse detection** and invalidation scope by design; never treat rotation alone as revocation.

OAuth defines **RFC 7009 – Token Revocation** for revoking tokens at the authorization server; **RFC 7662 – Token Introspection** lets resource servers query token status when deployed. Exact revocation guarantees and propagation scopes must be verified per provider/implementation.

### 8.4. "Remember This Device" Can Become an MFA Bypass

Systems may store **trusted device** markers to prompt MFA less often. When a device is lost, revoking only OTP codes or keys may fail to clear that trust marker.

Identify where trusted device records/cookies live, how they are revoked, and which auth steps they bypass. Never leave a "trusted device grant" active forever for a device reported lost.

## 9. SSO and Federated Apps: One Revoke Command May Not Reach Everywhere

In **Single Sign-On (SSO)** architectures, users sign in at an **Identity Provider (IdP)** and access multiple apps relying on that result.

Suppose a user signs into the IdP with a FIDO2 key. Then:

1. IdP creates an SSO session.
2. App A receives auth result and issues **A's own session**.
3. App B receives tokens and issues **B's own session**.
4. The FIDO2 key is revoked at the IdP.

Blocking key reuse at the IdP for new logins is essential, yet **A's and B's sessions may stay alive**, depending on how those apps manage sessions. Even after IdP logout, RPs may honor local session cookies lacking revocation sync or short expiry.

### 9.1. Layers to Check

| Layer | Question | Potential Action Needed |
| --- | --- | --- |
| **IdP authenticator registry** | Is the old key/credential disabled? | Reject new auth with revoked credential. |
| **IdP SSO session** | Can the user continue SSO? | Revoke matching SSO session and renewal rights. |
| **Authorization server** | Can refresh tokens/grants mint new tokens? | Revoke associated tokens/grants. |
| **Relying Party A/B** | Did apps issue their own session cookies? | Logout/back-channel notifications, session checks, or suitable TTLs. |
| **Resource server/API** | Can old JWTs still pass offline? | Introspection, revocation state, or sufficiently short token lifetimes. |
| **Trusted devices** | Do cookies/registrations skip MFA steps? | Revoke trust markers and force reauthentication when needed. |

Some protocols/implementations support **logout notifications**, back-channel logout, or session management; never assume every app properly kills sessions upon receiving an event.

### 9.2. Do Not Confuse Authentication with Authorization

MFA proves the person signing in controls an authenticator. Yet **revoking access** upon departure, role change, or contract end is a broader **authorization/lifecycle** activity. Someone may lose privileges before authenticators are revoked; conversely, deleting an authenticator does not immediately strip all roles and tokens.

For terminated accounts, plans must cover **identity, authenticators, sessions, tokens, application access, and machine-to-machine credentials** where applicable.

## 10. Revocation Consistency in Multi-Node Systems

An MFA system may run parallel verifiers, credential caches, and event queues. When a user revokes a key on node A, node B might still cache the record as `ACTIVE`.

Two common bugs:

- **Stale cache:** node B keeps accepting the old credential until cache refresh.
- **Race condition:** a verifier starts validating a signature while the credential is `ACTIVE`; concurrently another request flips it to `REVOKED`. If the verifier fails to re-check before minting a session, it accepts past the revocation point.

### 10.1. Authoritative State Source

Maintain a **trusted data source** for credential state with explicit consistency rules:

- `REVOKED` carries **timestamp and version**; never overwritten back to `ACTIVE` by stale records.
- Auth paths decide against **sufficiently fresh state** per security requirements. High-risk operations may need direct queries / tightly synced state instead of long caches.
- Revocation events propagate to dependent nodes, yet **emitting an event is not proof all nodes finished processing**.
- Implement retry emission, detect out-of-sync nodes, and run post-revocation verification.
- When a node cannot check authenticator state and policy requires guaranteed revocation effectiveness, **never grant high-assurance sessions by assuming state is ACTIVE**.

Specific consistency targets are architectural decisions. If near-instant blocking is required for high-risk transactions, caches refreshing every few minutes **fail the objective**. Where technical limits prevent instant global blocking, state the **maximum residual validity window**, apply compensating controls, and monitor.

### 10.2. Out-of-Order Events Must Not Flip State Back

Suppose these events occur:

```text
10:00:00  Credential K has state ACTIVE, version 5
10:00:01  Revoke K -> REVOKED, version 6
10:00:02  Node B receives REVOKED v6
10:00:03  Node B receives delayed ACTIVE v5
```

If node B overwrites purely by **message arrival order**, the credential "resurrects." Enforce **version/logical ordering** and state policy: stale events cannot override newer revocation decisions.

Likewise, an "add method again" request must pass a **new enrollment workflow**, never turning into an unverified `REVOKED -> ACTIVE` update.

### 10.3. Race Locking at Authentication Time

Designs must define the **final decision point**: prior to minting a session/token, the verifier confirms the credential remains allowed at check time per policy. Use transactions, conditional updates, version checks, or equivalents. Never do only:

```text
Read credential ACTIVE
... wait for crypto / network ...
Issue session
```

without checking whether the credential was revoked during the wait. Sync scope, max latency, and fail-closed behavior must be tested with deliberate concurrent requests in lab environments.

## 11. Re-Enrollment: Preventing Old Credential "Resurrection"

Post-revocation, users may enroll **new authenticators**. Guard against several bypasses:

1. A session hijacker adds a new authenticator before or after the owner revokes a key.
2. An enrollment API accepts **the same revoked credential ID** without checking history.
3. Users are tricked into scanning the same **old TOTP seed QR**, keeping exposed secrets in use.
4. Recovery workflows rely solely on compromised email/phone to strip MFA and add attacker devices.
5. Secondary services use stale authenticator lists, permitting credentials rejected by the primary service.

### 11.1. Re-Enrollment Must Be a Controlled Event

A sound workflow typically includes:

- Verify identity via a still-trusted method or appropriate **account recovery** if no methods remain.
- Generate **fresh secrets or credentials** when incidents involve seed/key exposure; never reuse untrusted secrets.
- Check enrollment challenge, user verification, and assurance requirements.
- Bind the new credential to the exact account and **prevent unintended duplicate enrollments**.
- Retain historical traces of revoked credentials—e.g., **tombstones/IDs and revocation timestamps**—within policy bounds to prevent reuse.
- Notify, audit, and inspect the authenticator list upon completion.
- Consider revoking old sessions or requiring step-up before sensitive privilege changes.

A physical security key can create **a new WebAuthn credential** for the same RP if policy and enrollment allow. If **the physical device itself** is deemed untrusted, disallow re-enrollment merely by creating another credential on that device. Thus separate **credential revocation** from **banning a physical device/model** per policy and practical identification limits.

### 11.2. Do Not Accidentally Drop the Final Valid Login Path

If a user wants to delete the last policy-compliant authenticator, warn and guide enrolling a replacement method or routing to controlled recovery. Avoid accidentally leaving them with **no valid login method**, yet never reactivate a suspected-compromised method just for convenience.

In emergencies, **revoking first to halt abuse** outweighs preserving instant sign-in. Regaining access belongs inside approved recovery workflows.

## 12. Post-Revocation Reauthentication and Session Assurance

Active sessions normally carry **authentication context**: method used, auth time, satisfied policy, and sometimes device info. After revoking an authenticator, never rely blindly on an old session to authorize privileged actions indefinitely.

Questions to answer:

- Which **credential** authenticated this session?
- Was that credential revoked for **routine device swap** or **suspected compromise**?
- Was the session issued before or after the alert?
- Which MFA level and **recency** does the target resource require?
- Does another trusted method exist for **step-up**?

For instance, an employee swaps keys as planned while an old session remains valid: policy might permit low-risk viewing in the current session, whereas **adding an administrator** may require reauthenticating with the sufficiently assured new key.

Conversely, when both TOTP seed and password leaked, treat sessions from the at-risk window as **untrusted**, revoke them, and require signing in again via verified methods.

**Never "upgrade" a session's assurance label** merely because the account later enrolled a stronger authenticator. Session assurance depends on **the actual authentication evidence verified**, not what currently sits in the profile.

## 13. Revocation Runbooks by Scenario

### 13.1. Lost Phone Without Signs of Compromise

1. User reports loss via official channel; verify authority.
2. Identify **which authenticators reside on the phone**: push, passkey, TOTP, SMS binding, and other recorded methods.
3. Revoke credentials and **sessions/refresh tokens tied to the device** if identifiable; evaluate remote-compromise risk too.
4. Cancel pending challenges on the lost device.
5. Use a sufficiently assured backup method or account recovery to enroll a new device.
6. Inspect account status, notify of changes, and test the old credential fails in lab/verification checks.

Never infer every credential on a phone solely from a phone number or nickname: require **trusted binding records**.

### 13.2. Suspected Account Takeover with Unfamiliar Methods

1. Flag incident; restrict risky actions during handling.
2. Revoke unfamiliar methods and suspected-exposed authenticators.
3. **Revoke all potentially compromised sessions/refresh tokens**, including SSO sessions and linked apps.
4. Check changes to email, phone, recovery codes, new keys, and granted privileges.
5. Re-secure account with verified methods, rotate exposed secrets, and restore rightful permissions.
6. Audit logs and entry vector (phishing, malware, session theft, helpdesk bypass); monitor recurrence.

Changing passwords or deleting the unfamiliar key alone **is insufficient** if issued tokens and privileges still work.

### 13.3. Revocation for Departure or Role Change

1. Disable or adjust **account and permissions** per HR request.
2. Revoke MFA methods tied to invalidated privileges.
3. Revoke IdP sessions, RP sessions, refresh tokens, and associated grants.
4. Revoke certificates, managed credentials, and trusted devices per organizational scope.
5. Inspect standalone apps lacking SSO or automated provisioning.
6. Reconcile results, retain audits, and handle systems unable to revoke instantly.

Do not miss **access outside SSO** or SaaS apps maintaining long-lived local sessions.

### 13.4. Accidental Revocation of a Valid Credential

Mistaken revocation can cause disruption. Avoid fixing it by **re-enabling a `REVOKED`-stamped credential** if policy treats revocation as permanent. Investigate the error, run an approved re-issuance or recovery workflow, record the reason, and ensure only the rightful subject re-enrolls.

## 14. Safe Logging, Monitoring, and Notifications

Revocation is a security event useful for auditing and takeover detection. Yet overly verbose logs can leak sensitive data.

| Event to Observe | Appropriate Data | Never Store |
| --- | --- | --- |
| Authenticator binding | Account, reference credential ID, type, time, approving actor/flow. | TOTP seeds, enrollment QRs, PINs. |
| Authenticator revocation | Reason, requester, effective time, scope, execution status. | Secrets, private keys, OTPs. |
| Auth attempt with revoked credential | Reference ID, verifier, time, denial result, request ID. | Replayable raw proof or unneeded sensitive details. |
| Session/token revocation | Internal ID or policy-compliant hashed value, app/device, scope. | Full session IDs / JWTs / refresh tokens. |
| Re-enrollment / recovery | Method, approver, alerts, completion time. | Plaintext recovery codes or unnecessary ID documents. |
| Event synchronization | Receiving node, state version, propagation delay, retry errors. | Secrets and operationally unneeded payloads. |

Useful metrics:

- **Time from revocation decision until verifiers reject the old credential**.
- Success rate of blocking revoked credentials in tests.
- **Count of sessions/tokens still valid post-revocation** within revocation scope.
- Latency and count of nodes/apps pending event receipt.
- Revocation rates by cause: lost device, suspected compromise, planned swap, or departure.
- New authenticator binding requests immediately following revocation.
- Failure rates of legitimate recoveries and manual exceptions.

User notifications should clarify **which method was revoked**, next steps, and where to report if unrequested. An email/push notice is a helpful signal, yet **is not an authentication factor** and never replaces verifier state updates.

## 15. Minimal Language-Agnostic Decision Logic

This is an **architectural description**, not production copy-paste code. Each component must define policies, data sources, and consistency guarantees.

```text
ON RECEIVING AUTHENTICATION REQUEST:
  account = find valid identity
  credential = lookup credential by ID and account

  if account disabled:
      DENY

  if credential missing or state != ACTIVE:
      DENY

  if proof invalid / challenge cancelled / already used:
      DENY

  if assurance level or session conditions unmet:
      DENY

  check credential state at session-issuance decision point
  if credential was revoked during verification:
      DENY

  issue session with method, timestamp, credential reference
  enforce session bounds and log safely

ON REVOKING CREDENTIAL:
  verify authority and scope
  update state REVOKED in trusted store
  save version/timestamp, prevent stale ACTIVE overwrite
  cancel incomplete challenges for credential
  assess risk level to revoke sessions/refresh tokens
  clear or invalidate related trusted-device grants
  notify IdP/RP/APIs and track propagation
  notify user, record audit, and verify outcome
```

In systems requiring instant blocking, **evaluating final state and minting sessions** must be engineered to avoid race windows. Do not assume from the pseudocode above that adding one `ACTIVE` check solves every race condition.

## 16. Revocation and Session Control Test Matrix

Test in **authorized environments** using test accounts and credentials. Never try using someone else's keys or sessions.

| Test | Simulated Action | Expected Result |
| --- | --- | --- |
| **Revoked credential** | Sign a fresh challenge with old key. | Verifier rejects even though math signature is valid. |
| **Leaked TOTP seed** | Revoke seed A, enroll seed B, then enter OTP from A. | Seed A rejected; only B eligible per policy. |
| **Pending push** | Issue push challenge, then revoke device prior to approval. | Challenge cannot transition to verified. |
| **Stale cache across two verifiers** | Node B caches ACTIVE after A revokes. | Node B must not mint new sessions violating sync/consistency targets. |
| **Revoke and login race** | Submit revocation concurrently with auth request. | No policy-violating sessions minted past effective revocation point. |
| **Out-of-order events** | Replay ACTIVE v5 after REVOKED v6. | State remains REVOKED. |
| **Re-enrolling old credential** | Attempt reusing revoked credential ID/seed via enrollment. | Rejected or forces compliant fresh enrollment; no silent "resurrection." |
| **Server-side session** | Revoke session then send request with old cookie. | Server rejects that cookie. |
| **Self-contained JWT** | Revoke credential yet send unexpired access token to non-introspecting API. | Identifies **residual validity window**; design must satisfy target TTL and revocation policy. |
| **Refresh token** | Revoke session/refresh family then request new access token. | Rejected. |
| **Multi-app SSO** | Logout IdP, retry using local cookies at RP A/B. | RPs must satisfy defined policy; never assume IdP logout alone suffices. |
| **Trusted device** | Revoke remembered device and perform new login. | Can no longer skip MFA based on stale trust. |
| **Low-assurance session** | Use weak-method session after strong key revocation. | Never auto-elevates to strong level; sensitive actions need step-up. |
| **Lost method with backup key** | Use policy-compliant backup key to enroll new one. | Valid workflow, logged, old key unusable. |
| **Lost all methods** | Start account recovery with insufficient proof. | No privileged rights or new key binding granted before policy passes. |
| **Departure** | Disable account and retry lingering tokens/apps. | Access paths inside revocation scope blocked. |
| **Offline device** | Revoke server-side while lost device is offline, then device reconnects. | Verifier rejects revoked credential/session; safety does not require wiping device first. |

**Important:** for the JWT test specifically, distinguish **current system behavior** from **security objective**. If APIs check only signatures and `exp`, old JWTs keep working until expiry; that test exposes a limitation rather than proving revocation met requirements. If instant blocking is required, add suitable state checks.

## 17. Three Analysis Scenarios

### Scenario A – Key Revoked Yet Cookie Lives On

A user reports a lost FIDO2 key. The service removes the credential ID from the profile; someone holding a stolen session cookie keeps reading data.

**Questions:** was the credential properly revoked? What is missing in session management? Which tokens/sessions need revocation if breach scope is unknown?

**Hint:** new authentications may be blocked yet existing session access remains open. Evaluate session cookies, IdP sessions, refresh tokens, and RP sessions.

### Scenario B – A Cloned TOTP Seed

A user enrolls TOTP via QR and backs up the QR in an insecure place. After losing their phone, they reinstall the app using the exact same old QR. Meanwhile an outsider already holds that QR image.

**Questions:** how does the service tell who generated the code? Why is deleting the old app insufficient? Does remediation require a new seed?

**Hint:** two copies sharing one seed produce identical codes. Revoke the old seed at the verifier, enroll a new seed, and protect the enrollment workflow.

### Scenario C – Two Nodes Out of Sync

Node A wrote `REVOKED v6`, yet node B has not received the event and keeps permitting logins using `ACTIVE v5` data.

**Questions:** is this a sync bug or cryptographic algorithm bug? What mechanism stops stale events from resurrecting credentials? How do you verify effective revocation latency?

**Hint:** signatures may be valid; the flaw lies in **state management and consistency**. Use authoritative sources, versions, blocking rules, and concurrency tests.

## 18. Acceptance Checklist Before Releasing Revocation Features

- [ ] Every authenticator has an ID, owner, state, and change timestamps sufficient for tracking.
- [ ] `REVOKED`/`REPLACED`/`EXPIRED` credentials cannot perform new authentications.
- [ ] Verifiers check state with consistency meeting security requirements.
- [ ] No cache or stale event can overwrite revocation state.
- [ ] Pending OTP/push challenges for revoked credentials are invalidated.
- [ ] **Revoke vs. login** race tests pass requirements.
- [ ] Revocation rules for **server-side sessions, refresh tokens, and access tokens** are explicitly defined.
- [ ] Limitations of revoking self-contained JWTs and residual token validity windows are known.
- [ ] Mechanisms handle **SSO and RP sessions** per committed scope.
- [ ] Trusted-device grants and related MFA bypasses are revoked when needed.
- [ ] Distinguish **revoking one credential** from **revoking an entire account or device**.
- [ ] When takeover is suspected, runbooks expand session/token revocation and audit privilege changes.
- [ ] Re-enrolling authenticators requires verification; old credentials never "resurrect."
- [ ] Recovery and support cannot bypass security controls via compromised channels.
- [ ] Auditing, notifications, alerts, and effective-revocation-time metrics exist.
- [ ] Multi-node/multi-app tests and **blocker** criteria exist if revocation fails to propagate.

## 19. References and Conclusion

References for evaluating MFA and session access designs:

- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator lifecycle, binding, lost methods, revocation, sessions, and recovery.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): replacing/revoking factors, protecting enrollment, and recovery.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): sign-in sessions, session ID management, expiry, and invalidation.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication, protecting account changes, and sessions.
- [IETF RFC 7009 – OAuth 2.0 Token Revocation](https://datatracker.ietf.org/doc/html/rfc7009): token revocation endpoint mechanisms.
- [IETF RFC 7662 – OAuth 2.0 Token Introspection](https://datatracker.ietf.org/doc/html/rfc7662): querying token status via authorization server.
- [IETF RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://datatracker.ietf.org/doc/html/rfc9700): protecting tokens/refresh tokens and related security measures.
- [W3C – Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-2/): credential IDs, public-key credentials, challenge binding, and RP verification.
- [IETF RFC 5280 – X.509 Certificate and CRL Profile](https://datatracker.ietf.org/doc/html/rfc5280): certificate checking and revocation handling in PKI systems.

**Conclusion:** revoking an MFA authenticator is effective only when **every responsible verifier stops accepting that credential**. Yet account protection does not stop there: session cookies, refresh tokens, access tokens, linked app SSO sessions, and device trust markers can still leave entry paths open.

A secure design manages **credential state – challenge – session – token – recovery** as related yet distinct lifecycles, backed by clear risk policies, consistent synchronization, and tests proving revocation genuinely takes effect. **The final question is not "was the key deleted?", but "does any path remain allowing untrusted credentials or sessions to keep granting access?"**
