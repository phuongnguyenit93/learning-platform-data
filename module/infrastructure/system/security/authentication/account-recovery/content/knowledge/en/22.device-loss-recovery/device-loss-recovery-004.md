# Device key replacement — Replacing device keys during account recovery

## 1. Objective and scope

In the **Device Loss Recovery** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, losing a device can simultaneously lose authentication keys, passkeys, sessions, refresh tokens, and recovery-code reception methods. Key replacement must restore access for the legitimate user without letting whoever holds the old device continue taking over the account.

This lesson focuses on **device key replacement**: establishing a new authentication key, binding that key to the right account via an authorized decision, and terminating the old key's privileges per lost-device handling policy.

Three overarching questions are:

1. Who is authorized to request key replacement on the account?
2. Can the new device or authenticator actually use the new key?
3. To what extent have the old key and privileges derived from the lost device been handled?

After this lesson, readers can design key lifecycles, new-key registration and confirmation workflows, contention checks at commit, old-key revocation, and session controls.

The states, endpoints, and data fields below are illustrative designs. They do not by themselves prove a system achieves a specific AAL level and do not replace specifications of the deployed authentication protocol.

## 2. Replacing a key differs from restoring a key

### 2.1. For asymmetric keys

A key pair consists of:

- **Private key**: held on the authenticator, device, or appropriate protected environment.
- **Public key**: used by the service to verify cryptographic proof.
- **Binding**: server-side association between credential and account, with privilege scope, status, and metadata.

In key replacement, a new key pair is established and a new binding is created. The service does not need to obtain the old private key, nor require the user to send the private key to support.

```text
Before:
account A -> credential C_old -> public key K_old

After replacement:
account A -> credential C_new -> public key K_new

C_old is suspended or revoked per decision
K_old is not overwritten with K_new inside the same historical record
```

Creating a new record enables tracing the replacement event and prevents results, challenges, or sessions of the old credential from being mistaken for those of the new credential.

### 2.2. Different key types do not share the same lifecycle

| Type | Role | Meaning of replacement |
| --- | --- | --- |
| WebAuthn key or passkey | Authenticates user within RP scope | Register new credential and handle old credential |
| App device authentication key | Proves key possession per application protocol | Register new key through verified protocol and bind to right account |
| Token-bound key such as DPoP | Binds token presentation to client key | Must handle both the key and bound tokens |
| Device key or certificate for mTLS | Authenticates endpoint under PKI architecture | Requires certificate authority issuance and revocation workflows |
| Data encryption key | Decrypts content or protects end-to-end data | Not automatically recovered merely because account login is restored |

This lesson uses **asymmetric authentication credentials**, with WebAuthn as the primary example. WebAuthn ceremonies should not be applied verbatim to arbitrary keys, or vice versa.

Account recovery and encrypted-data recovery are two separate problems. If a decryption private key has no pre-designed backup, creating a new login key will not decrypt old data.

### 2.3. Changing devices does not always mean changing credentials

With a key bound rigidly to one device and non-exportable, losing the device usually means it is impossible to continue using that key from a new device.

With synced passkeys, the same credential can appear on another device through the sync ecosystem. A user signing in on a new machine does not yet prove a new key pair was created.

Distinguish between:

- Reusing the same credential via sync mechanisms.
- Registering a new credential.
- Revoking a credential that may still be present on the lost device.

When the server revokes a credential, every copy using that same credential will be rejected at the service. Servers typically lack the ability to revoke a single physical copy while still accepting another copy of the same key.

## 3. Device loss is a risk event, not merely a usability error

### 3.1. Assets that may reside on a lost device

A device may contain:

```text
Authentication key or ability to use passkeys
Session cookies
Refresh tokens
Application token-bound keys
TOTP app and corresponding seeds
Signed-in email
SIM or eSIM
Recovery code screenshots
Sync account access privileges
```

Revoking one public key on the server does not automatically handle all of those assets. Changing a password also does not automatically clear all sessions or application keys.

### 3.2. Do not wait to register a new key before handling the lost key

NIST SP 800-63B-4 considers lost, stolen, or suspected-copied authenticators as compromised authenticators and requires timely suspension or invalidation. Therefore, once a loss report is verified via the appropriate workflow, the old key should not remain active simply because the user has not finished creating a new key. [NIST SP 800-63B-4, section 4.3](https://pages.nist.gov/800-63-4/sp800-63b.html#loss-theft-damage-and-compromise)

Verification conditions to restrict a credential on a loss report and conditions to issue a new credential may differ. However, an anonymous claim must not automatically become authority to revoke all keys on an account.

Design must balance:

- Rapid response to well-founded loss reports.
- Preventing attackers from locking accounts via false loss reports.
- Maintaining an appropriate recovery branch when no authenticator remains.
- Not turning the loss-report branch into a key-registration branch without evidence.

### 3.3. Do not trust a device merely because it still has a session

A browser still signed in on the lost device may be in someone else's hands. Old sessions should not automatically be allowed to approve adding new keys or deleting remaining keys.

A signature from the old key is also not always sufficient in a reported-compromise context. If the old key is suspected compromised, apply the corresponding policy branch rather than letting that key legitimize its own replacement.

In planned device migration, a still-trusted old key can participate in re-authentication. In device loss, do not force the user to approve on the very device that was lost.

## 4. Four conditions to keep separate

| Condition | Question | Verification example |
| --- | --- | --- |
| Authority to replace key | Does the requester have authority to perform the action on the account? | Authentication or recovery combination satisfying policy |
| Suitability of new key | Does the credential satisfy protocol and policy? | Registration check, algorithm, RP scope, and required attributes |
| Usability of new key | Can the registering party prove possession with the new key? | Activation authentication round with new credential |
| Transition completion | Have old key state, sessions, and record been updated properly? | Controlled commit, revocation, and audit |

A cryptographically valid new key does not prove the registrant is the account owner. An attacker can also generate a secure key pair on their own device.

Conversely, a user who passed the recovery workflow can still register the wrong credential, cancel key creation, or hit a key-storage error. Therefore, recovery authority and ability to use the new key must be verified separately.

Attestation, if used, supports specific conclusions about the authenticator under a trust model. It does not replace account-authority evidence and is not an identity certificate for whoever holds the device.

## 5. Invariants of the key replacement flow

1. **Do not collect private keys.** The server receives public material and required protocol responses.
2. **Authority to add a key precedes activating the key.** A new key does not grant itself registration authority.
3. **Every operation has a specific scope.** Exact tenant, account, case, replaced credential set, and candidate revision.
4. **Pending keys cannot be used for normal sign-in.**
5. **Challenges have dedicated purpose, expiration, and anti-reuse protection.**
6. **Registrations or confirmations from another case cannot cross into the current case.**
7. **Do not overwrite the old credential's key.** Create a new binding and record replacement links.
8. **Processed loss reports are not automatically reversed when enrollment fails or the case expires.**
9. **Revoked credentials do not automatically become active again.**
10. **Activating a new key does not implicitly permit changing email, phone number, or removing all MFA.**
11. **Key revocation must not be mistaken for revoking all sessions.**
12. **Commit checks current state, not merely an old approval flag.**

An account may have multiple valid authenticators. "Key replacement" in this lesson does not mean always reducing the account to a single key; replacement scope must be determined from the actual device and incident.

## 6. Data and state model

### 6.1. Core objects

| Object | Necessary data | Responsibility |
| --- | --- | --- |
| `AuthenticatorBinding` | Account, credential ID, public key, protocol, status, version | Manage authentication authority of a credential |
| `KeyReplacementCase` | Account, reason, affected key set, authority evidence, expiry | Manage the key replacement transaction |
| `KeyCandidate` | Case, revision, new public key or credential, check results | Store unactivated new key |
| `EnrollmentChallenge` | Case, purpose, challenge, expiry, consumption state | Bind registration and confirmation |
| `ReplacementDecision` | Scope, candidate revision, revocation target, policy version, expiry | Authorize the exact transition |
| `RevocationEvent` | Credential, version, cause, related session scope | Propagate changes to privilege check points |

User-assigned device names only aid recognition. They are not trusted cryptographic identifiers. A label "old phone" is insufficient to identify all credentials or tokens that resided on that device.

### 6.2. Old credential states

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> SUSPENDED: Loss report handled per policy
    ACTIVE --> REVOKED: Direct authoritative revocation
    SUSPENDED --> REVOKED: Finalize revocation decision
    SUSPENDED --> ACTIVE: Separate unsuspension workflow
    REVOKED --> [*]
```

In the illustrative design:

- `SUSPENDED` cannot be used to authenticate or approve new changes.
- Restoring a suspended state, if permitted, must be a separate workflow with appropriate checks.
- `REVOKED` terminates the old binding; finding the device does not automatically activate that credential.
- If a recovered authenticator needs to be used again, creating a new credential via authorized registration may be required.

### 6.3. New candidate states

```mermaid
stateDiagram-v2
    [*] --> PENDING_REGISTRATION
    PENDING_REGISTRATION --> REGISTERED_PENDING: Server accepts registration response
    REGISTERED_PENDING --> PROVED: Activation authentication succeeds
    PROVED --> ACTIVE: Commit permitted
    PENDING_REGISTRATION --> CANCELED
    REGISTERED_PENDING --> CANCELED
    PROVED --> CANCELED
    CANCELED --> [*]
    ACTIVE --> [*]
```

All pending states can expire. Candidates can only be used in restricted activation endpoints; they must not be discoverable by normal sign-in paths until `ACTIVE`.

A credential may be created on an authenticator while server-side enrollment did not complete. In that case, a local credential may exist without service-side privileges. Do not automatically restore privileges merely because the client resends the same credential ID.

## 7. End-to-end key replacement flow

### Step 1: Receive and evaluate the loss report

The user describes the lost device or factor. The server identifies the account through an appropriate workflow, verifies evidence to apply restrictions, and determines the scope of credentials with grounded association.

Do not let the caller arbitrarily send someone else's credential ID list for revocation. If device-association data is uncertain, represent that uncertainty and choose controls per policy.

### Step 2: Stop privileges of groundedly affected old keys

Execute suspension or revocation per the lost-device handling decision. Record versions and events for authentication points to apply.

This can be a separate transaction occurring before enrollment. If the user abandons later steps, do not automatically re-enable the reported-lost key.

### Step 3: Verify authority to register a replacement key

Use a still-trusted authenticator, recovery codes, or a policy-accepted recovery combination. Do not treat a link sent to a new address entered by the requester themselves as sufficient authority to replace keys.

If the account lost all factors, go through the recovery branch designed for that case. Do not require a signature from the lost key as a mandatory condition to escape the incident.

Evidence and recovery sessions must have expiration. The granted authority is permission to perform `REPLACE_DEVICE_AUTH_KEY` for this case, not a full-privilege login session.

### Step 4: Issue enrollment challenge

The server generates a cryptographically random, unpredictable, expiring challenge and records transaction bindings. For example, 32 random bytes can be used for the challenge; this value illustrates design and does not replace library or protocol requirements.

```text
challenge_id
account_id
tenant_id if any
replacement_case_id
purpose = REGISTER_REPLACEMENT_KEY
candidate_revision
expires_at
consumed_at
```

Authentication challenges generally do not need to be kept secret like a recovery token, but must be unpredictable, properly verified, and protected against reuse within ceremony scope.

### Step 5: Create key on the new authenticator

With WebAuthn, the client performs the registration ceremony via the browser API. The private key stays within the authenticator's or passkey ecosystem's protection mechanism; the application does not send the private key to the server.

Authenticator selection, user verification requirements, sync support, or attestation must align with product policy. Do not impose a hardware policy on all users unless the product has defined that requirement.

### Step 6: Verify and store the candidate

The server checks the registration response using an appropriate verifier, stores the new credential in pending state, and consumes the registration challenge atomically.

If the user creates a different key, increment candidate revision and invalidate results no longer matching scope. Do not modify the public key of an already-approved candidate while keeping the old decision.

### Step 7: Confirm usability of the new key

The illustrative design requires a separate authentication ceremony with the new credential, through an endpoint dedicated to candidates. The server uses a new activation challenge bound to candidate ID, revision, account, and case.

Success proves key usability within protocol scope. It still does not replace the recovery authority checked in Step 3.

### Step 8: Commit the replacement

Re-check the decision, old key state, candidate, evidence, and account version. Only when conditions are met, activate the new key and finalize authorized changes.

### Step 9: Sign in and verify after changes

Terminate the used recovery capability. The user signs in via normal mechanisms with the new key or receives a new session only after corresponding authentication requirements are satisfied.

Clearly display which key was replaced, which sessions were revoked, and remaining steps needed. Do not display "completely safe" simply because the new public key was stored.

```mermaid
sequenceDiagram
    participant U as Requester
    participant R as Recovery Service
    participant A as New Authenticator
    participant D as Credential Store
    U->>R: Report loss and provide appropriate evidence
    R->>D: Suspend or revoke old key per decision
    U->>R: Complete key-replacement authorization branch
    R-->>U: Scoped registration challenge
    U->>A: Create new credential
    A-->>U: Registration response
    U->>R: Submit response
    R->>D: Save candidate, disallow login yet
    R-->>U: Activation challenge
    U->>A: Authenticate with new credential
    A-->>U: Assertion
    U->>R: Submit assertion in case context
    R->>D: Record proof and verify commit
    R->>D: Activate new, finalize revocation and session policy
    R-->>U: Replacement result
```

## 8. WebAuthn checks and proof of the new key

### 8.1. Use the right ceremony and verifier

WebAuthn separates credential registration from verifying authentication assertions. The server must validate data per ceremony, including challenge, origin, RP ID, algorithms, and related protocol attributes; assertions must have signatures and corresponding user presence or user verification requirements checked. [W3C WebAuthn, sections 7.1 and 7.2](https://www.w3.org/TR/webauthn-3/#sctn-registering-a-new-credential)

In key replacement, beyond protocol checks, business checks are also required:

- Challenge belongs to the exact replacement case and candidate revision.
- Caller holds a valid recovery capability.
- Credential does not already belong to another account within RP scope.
- New credential is not a revoked old credential brought back through the registration path.
- Registration response cannot be replayed to create another candidate.
- Candidate satisfies account policy before activation.

Use a vetted WebAuthn library suitable for the deployed Java platform. Do not write your own CBOR/COSE parser and signature verifier merely to complete a recovery flow.

### 8.2. Why does this lesson have a separate activation authentication step?

Do not assume every attestation statement is a signature of the new credential private key. Attestation formats have distinct semantics; accepting registration must follow specification and trust policy.

The separate activation step in this design creates an explicit verification that the candidate can perform an assertion with the new credential. It also catches users creating the wrong credential or storage failures before treating that key as a replacement access method.

This is a design choice of this lesson to separate conditions, not a claim that every WebAuthn system must add this identical endpoint.

### 8.3. Do not let candidates participate in public login

An activation endpoint may access a candidate's public key, but must check full case context. Normal login endpoints accept only bindings with authentication authority.

If using the same verifier function, lookup and policy layers must still distinguish:

```text
verifyForActivation:
    only candidates of an authorized case

verifyForLogin:
    only ACTIVE credentials of the corresponding account
```

A valid assertion for a pending public key must not automatically create an account access token.

### 8.4. Backup attributes are not device identifiers

A backup-eligible or synced credential cannot be assumed to exist on only one physical machine. Metadata, user-assigned labels, or sync state do not grant the server authority to remotely delete a key copy.

If the goal is to prevent every copy of the old credential from authenticating at the RP, stop the corresponding binding. If a new independent credential is needed, verify that the system actually created and bound a new credential.

## 9. Key replacement authority and recovery sessions

### 9.1. Narrowly scoped authority

An internal grant can be represented as:

```json
{
  "caseId": "kr_opaque",
  "accountId": "acc_42",
  "allowedAction": "REPLACE_DEVICE_AUTH_KEY",
  "affectedCredentialRefs": ["auth_old_7"],
  "candidateRevision": 2,
  "evidenceRefs": ["evidence_11", "evidence_12"],
  "expectedSecurityVersion": 42,
  "policyVersion": "recovery-policy-v5",
  "expiresAt": "2026-11-23T05:15:00Z"
}
```

Values are server-generated after evaluating evidence. Clients must not self-declare `allowedAction`, `evidenceRefs`, or the list of keys to delete to authorize their own request.

If the grant is created before a candidate exists, the registration phase permits only creating candidates in the case. The subsequent commit decision must bind the exact checked candidate and revision.

### 9.2. Recovery credentials also need protection

Stolen key-replacement authority can let an attacker register their own key. Perfect proof-of-possession of the new key does not fix a vulnerability in the authorization step.

Therefore:

- Recovery capabilities have short lifetimes and action-accurate scope.
- Do not put sensitive credentials in URLs or logs.
- If using cookies, configure appropriate Secure, HttpOnly, SameSite attributes and check CSRF.
- Verify authority and case status at every endpoint.
- On completion, cancellation, or risk detection, revoke related capabilities.
- Do not treat matching IP or fingerprint as replacing authority verification.

If cross-device continuation is supported, use a dedicated expiring, anti-reuse transfer protocol that clearly displays the action. A QR code can carry a sensitive capability; scanning a QR code does not prove the identity of the scanner.

### 9.3. Do not miscount independent evidence

Email, recovery codes, and backup passkeys may all sit on the lost device or same sync account. Multiple items are not necessarily multiple independent lines of protection.

Policy must consider provenance and setup history of recovery methods, especially when the account shows signs of takeover. Do not rely solely on a channel just added in a session under investigation.

## 10. Atomic commit and error handling

### 10.1. Separating incident response from enrollment completion

An illustrative sequence:

```text
Transaction A:
    handle well-founded loss report
    SUSPEND or REVOKE old credential
    advance needed security version
    record event

Afterwards:
    collect replacement authority evidence
    create candidate
    activation authentication

Transaction B:
    check current state
    ACTIVE new credential
    finalize old revocation per decision
    handle sessions and close case
```

If Transaction B fails, the old-key stopped state from Transaction A remains intact. Do not use a business rollback mechanism to re-enable a key identified as lost merely because creating the new key failed.

When creating a case or decision after Transaction A, record a snapshot of the new version. Do not retain the pre-incident version after the incident-handling step already mutated the account and then treat it as an unexplained concurrency error.

### 10.2. Completion pseudocode

```text
completeKeyReplacement(recoveryContext, caseId, decisionId):

    Authenticate context, authority, request, and CSRF if needed

    BEGIN

    Lock account
    Lock replacement case and decision
    Lock target credentials in consistent order
    Lock candidate and activation proof

    Verify:
        tenant/account/case match scope
        case is not closed and not expired
        decision is unused and matches allowed action
        decision binds exact candidate revision
        recovery authority and evidence remain valid
        public key/credential did not change after checks
        candidate has fresh activation proof
        protocol policy and assurance level are met
        old credentials match target set and version
        current security state is compatible with decision
        no authoritative hold or competing completed case exists
        credential ID does not conflict with another binding

    Activate new binding
    Revoke old credentials within granted scope
    Advance security/session version per decision
    Revoke unused challenges and recovery capabilities
    Mark decision used and case completed
    Write audit and outbox for notifications/distributed revocation

    COMMIT

    Return completed status
```

Do not call authenticators, external providers, or mail services while holding database locks too long. Remote checks should be structured into scoped, expiring results prior to commit, combined with re-checking state when needed.

### 10.3. Contention between two cases

If two cases both replace one credential:

- Both may reach the candidate stage.
- When one case completes, the account version or credential state changes.
- The remaining case must be re-evaluated or terminated.
- Do not let the second case use an old decision to activate an extra unintended key.

For credential IDs, uniqueness constraints within RP scope or the appropriate data domain protect against misbinding the same credential to multiple subjects. Do not check only in the UI.

### 10.4. Retries and lost responses

The server may commit successfully while the client misses the response. Retries must return stored results or use an idempotency key bound to caller, case, and payload.

Do not create additional credentials or repeat revocations merely because the client resent the request. If issuing a new session is a post-commit step and that step fails, the user can sign in with the activated credential; there is no need to re-enable the old key.

### 10.5. Expired or canceled candidates

Unactivated candidates must not automatically transition to `ACTIVE` via a cleanup job. On cancellation, revoke related challenges and grants, retain minimal necessary audit records, and handle data per retention limits.

Canceling enrollment does not cancel a confirmed loss report. To restore a suspended state, the user must go through a separate workflow.

## 11. Revoking old keys and related sessions

### 11.1. Revoke across every credential acceptance path

Places needing state checks may include:

- Login endpoints.
- Re-authentication endpoints before sensitive actions.
- Endpoints approving additional authenticators.
- Recovery endpoints using credentials as evidence.
- Public key or metadata caches.
- Internal services verifying device signatures.

A valid signature only indicates the signature matches the public key; authority to use the key also depends on binding state. Do not accept a revoked credential merely because the signature verification library returned success.

Revocation events should carry credential ID and version. Consumers handle idempotently and ignore older updates; a late-arriving "active" event must not restore revoked privileges.

### 11.2. Sessions may outlive keys

A session created before credential revocation typically does not present a signature again on every request. Without additional mechanisms, that session may continue operating.

Policy must determine:

| Scope | Handling potentially needed |
| --- | --- |
| Sessions on lost device reliably identified | Revoke corresponding sessions and refresh tokens |
| Sessions issued via suspected compromised credential | Review and revoke per evidence and policy |
| Insufficient session provenance | May need broader scope per risk decision |
| Other still-trusted devices | Keep or require re-authentication per policy |
| Recovery session replacing the key | Keep restricted privilege only until completion, then revoke |

Do not treat deleting a "remembered device" record as having revoked refresh tokens. Nor treat a UI sign-out as proof the server has blocked old sessions.

For access tokens verified offline, updating database state does not immediately invalidate tokens. Session epoch, introspection, revocation, or appropriate lifetime limits are needed; operational documentation must state real latency.

### 11.3. Token-bound keys have separate lifecycles

DPoP binds OAuth tokens to a client proof-of-possession key. Tokens bound to an old key do not automatically become tokens of a new key simply because the app creates another key pair. [RFC 9449, DPoP](https://www.rfc-editor.org/rfc/rfc9449.html)

If the application uses DPoP:

- Handle tokens and grants tied to the old key per revocation policy.
- Issue tokens bound to the new key through an authorization-server-supported and properly authorized flow.
- Do not edit claims or metadata of a signed token to transfer it to the new key.
- Do not require falling back to bearer tokens merely to bypass key loss.

WebAuthn keys and DPoP keys have different purposes, APIs, and protocols. Do not assume a WebAuthn private key can arbitrarily sign DPoP JWTs.

### 11.4. Service limitations

Revoking a credential at the RP only blocks using that credential at the RP per service mechanisms. It does not erase private keys on the lost device, does not sign out all OS accounts, and does not guarantee erasing downloaded data.

Users may need to lock or wipe the device via platform features, protect sync accounts, and handle related SIMs or emails. Those actions supplement service-side revocation; they do not replace each other.

## 12. API and user experience

### 12.1. Illustrative API contract

| Endpoint | Function | What must not be inferred |
| --- | --- | --- |
| `POST /device-loss/reports` | Receive loss report and open verification step | Loss report does not yet grant key-addition authority |
| `POST /recovery/key-replacements/current/authorize` | Verify replacement authority evidence | Does not grant full account authority |
| `POST /recovery/key-replacements/current/registration-options` | Generate registration challenge | Challenge does not yet create an active binding |
| `POST /recovery/key-replacements/current/registration-result` | Verify and store candidate | Accepted registration does not complete recovery |
| `POST /recovery/key-replacements/current/activation-options` | Generate challenge for candidate | Usable only for an authorized case |
| `POST /recovery/key-replacements/current/activation-result` | Record proof of new key | Proof does not replace recovery authority |
| `POST /recovery/key-replacements/current/complete` | Re-check and commit | Does not automatically change other out-of-scope channels |

IDs sent in requests do not replace authorization checks. Endpoints must derive account, scope, and state from trusted server data.

### 12.2. Realistic progress notifications

Examples:

- "The key of the reported-lost device has been deactivated."
- "You are authorized to register a replacement key for this request."
- "The new key has been created. Try authenticating to complete verification."
- "The new key has been activated. The old key has been revoked."
- "Some access sessions require time or additional handling steps to terminate per service architecture."

Display only states actually recorded. If distributed revocation work has not finished, do not describe all old privileges as having terminated immediately.

### 12.3. Reducing confusion and phishing

Approval UIs should tell users they are adding a new key and which key is expected to be replaced. A valid assertion does not guarantee the user read the right content if the UI or context was swapped.

Do not ask users to send private keys, authenticator PINs, or biometric data to support staff. If a PIN or biometric is used to unlock an authenticator, that happens within the platform mechanism, not an arbitrary form requested by the service.

Alert messages should go through appropriate pre-established channels with a path to report anomalous activity. Do not send notifications only to the very device being reported lost.

## 13. Anti-abuse, audit, and operations

### 13.1. Abuse patterns to control

| Risk | Control in design |
| --- | --- |
| Using loss reports to lock a victim | Verify loss-report authority, bound scope, and rate limits |
| Stolen session adds attacker's key | Re-authenticate or independent recovery branch, do not trust single session |
| Replay registration response | Single-use challenge bound to case and revision |
| Swap candidate after approval | Decision binds candidate ID, public key, and version |
| Use credential from another account | Check uniqueness and ownership within RP scope |
| Use pending new key to sign in | Separate activation and login paths |
| Keep old key active because enrollment failed | Lost-device response is an independent decision |
| Use support to bypass policy | Limited operational permissions, reason codes, review, and audit |
| Create unlimited candidates or challenges | Quotas by account, case, and source; expire and clean up old data |
| Old event restores revoked credential | Versioning, state monotonicity, and idempotency |

Risk scores can assist choosing branches or wait times. They do not replace authority evidence for key replacement. Multiple weak facts like familiar IP, device name, and a plausible story do not add up to authenticator registration authority.

### 13.2. Logging

Events to record may include:

```text
DEVICE_LOSS_REPORT_ACCEPTED
AUTHENTICATOR_SUSPENDED
KEY_REPLACEMENT_AUTHORIZED
REPLACEMENT_CANDIDATE_REGISTERED
REPLACEMENT_KEY_PROVED
KEY_REPLACEMENT_COMPLETED
AUTHENTICATOR_REVOKED
DEVICE_SESSIONS_REVOCATION_REQUESTED
DEVICE_SESSIONS_REVOCATION_APPLIED
KEY_REPLACEMENT_CANCELED
```

Store account and case IDs per access permissions, credential ID or necessary reference, candidate revision, policy version, reviewer or verifier, and reason code. Public keys are not secrets like private keys yet remain identifying or linkable data, so full public keys need not be placed in general logs.

Do not log recovery tokens, session cookies, raw recovery codes, or unnecessary sensitive data. Separate evidence-viewing authority, approval authority, and execution authority when reviewers are required.

### 13.3. Operational metrics

Metrics to track:

- Time from well-founded loss report until credential is blocked.
- Rate of successful candidate registration followed by activation failure.
- Rate of expired cases and support requests.
- Propagation latency of revocation state.
- Number of sessions remaining active after completion milestone.
- Number of decisions invalidated due to version changes.
- Rate of key-replacement notices rejected by users.

If a verifier or mandatory state service is failing, the case can wait or proceed through an approved branch. Do not waive authorization checks or activate candidates merely to improve completion rates.

## 14. End-to-end example

Linh loses a phone holding credential C1 and an app session. Linh still has a pre-established backup method.

1. Linh uses the loss-report path and meets verification requirements to handle C1.
2. The server suspends C1, records a new security version, and requests revoking sessions identified on the lost phone.
3. Linh completes the key-replacement authorization branch. The recovery session permits handling only case KR1.
4. On a new device, Linh creates credential C2. The server validates registration and stores C2 in pending state.
5. Linh performs an activation assertion using C2 with KR1's challenge.
6. The server records proof for the right candidate and evaluates completion conditions.
7. The completion transaction activates C2, revokes C1 per decision, and closes used recovery privileges.
8. Linh signs in with C2 via normal mechanisms. The system accurately reports session revocation status and sends appropriate notifications.

If Linh closes the browser after step 4, C2 cannot yet be used to sign in and C1 remains suspended. If the step 7 response is lost, retry reading KR1's result instead of creating a new key replacement.

If C1 is a synced passkey, another device may also be using the same C1. Revoking C1 at the service blocks all presentations of that credential; the user needs to know C2 is now the remaining accepted replacement method.

If whoever holds the lost phone uses the old session to open another key-replacement case, having a session is insufficient to bypass authorization branches or override KR1's decision version.

## 15. Scenarios to verify during implementation

| Scenario | Expected outcome |
| --- | --- |
| Caller without authority evidence submits valid public key | Key must not be bound to account |
| Anonymous loss report knowing only username | Does not auto-revoke all victim's keys |
| Well-founded loss report, no new key yet | Affected keys restricted per decision without waiting for enrollment |
| Registration response has wrong challenge or origin | Rejected |
| Challenge of case A submitted to case B | Rejected even if cryptographic response may be valid |
| Replay already-used registration response | Does not create new candidate or privilege |
| Registered candidate without activation proof | Cannot be used at normal login endpoint |
| Activation assertion uses credential other than candidate | Rejected |
| Client claims user verification succeeded | Server still checks actual protocol result |
| Credential ID already belongs to another account | Does not transfer or overwrite binding |
| Revoked old credential submitted in new enrollment | Does not auto-restore old privileges |
| Candidate changed after decision | Out-of-scope decision and proof are invalidated |
| Two cases simultaneously replace one credential | One change mutates state or version requiring the other case to re-evaluate |
| New activation transaction fails | No partial completion state inside that transaction |
| Enrollment canceled after C1 was suspended | Does not auto-re-enable C1 |
| New key works while lost device's session remains | Workflow continues handling sessions per policy, does not report false completion |
| Token bound to old app key | Cannot automatically be used with new key |
| Commit response lost | Retry returns stored state, does not create credential twice |
| Old active event arrives after revocation | Does not restore revoked credential |
| Lost device is found | Does not auto-activate revoked credential |
| User regains login yet lost data encryption key | Does not claim data was decrypted or recovered |
| Distributed revocation service is slow | Reflects and monitors actual latency, applies corresponding controls |

A **device key replacement** succeeds when the new key has been verified, bound to the right account with valid authority, the old key has been handled per decision, and related sessions or tokens are controlled with clear limits. The ability to sign with the new key is part of that outcome, not the entirety of account recovery evidence.
