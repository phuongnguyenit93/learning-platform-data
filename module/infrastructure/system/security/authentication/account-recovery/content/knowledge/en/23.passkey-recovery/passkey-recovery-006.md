# Binding Passkeys to the Right Account in Recovery Flows

## 1. Account Binding Is a Future Access-Granting Decision

In the **Passkey Recovery** chapter, **Passkey account binding** is establishing the link between a passkey credential and the exact account at the service. Once the binding is accepted, valid authentications using that credential can grant access to the corresponding account.

Within the scope of `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, this is the bridge between **proving recovery authority** and **issuing a new authentication method**. The user may have lost their old password, MFA, passkey, or device, yet the system must still answer two separate questions:

1. Does the actor have sufficient authority to replace authentication methods for this account?
2. Is the new credential registered, stored, and used within the exact authorized account context?

For example, Mai recovers account A after losing a phone. The server verifies evidence for A, yet the completion endpoint reads `accountId` from the request. An adversary modifies the request to bind a credential they control to account B. Even though the registration response passes protocol checks, the decision to bind the credential to B is wrong because recovery authority was only for A.

Another bug occurs right inside Mai's browser: the recovery tab is processing A, while another tab is signed in to B. If the server uses the “current account” from a cookie to pick the target at the final step, the credential may be bound to the wrong account without the user realizing it.

The data models and flows in this lesson are **reference designs**. They illustrate how to keep the target account intact, control single-use tokens, handle concurrency, and bound sessions; they are not an out-of-the-box API or a configuration guaranteed secure for every product.

## 2. Distinguishing Identifiers Before Designing

### 2.1. No Single ID Field Replaces All Relationships

| Component | Role in the design | What it does not prove by itself |
|---|---|---|
| `account_id` | Internal account identifier | That a sender knowing the ID has authority to modify the account |
| `identity_scope_id` | Identity domain to which the account belongs | That a client-selected tenant is an authorized tenant |
| RP ID | Relying party scope of the credential | Which specific user or tenant owns the credential |
| `credential_id` | Lookup key for credential record | That someone knowing the ID holds the private key |
| `public_key` | Verifies assertions per protocol | That binding the key to the initial account was authorized |
| `user_handle` | Links WebAuthn identity to RP-side account | That the handle string itself is sign-in evidence |
| `recovery_transaction_id` | Tracks a recovery transaction | That someone knowing the transaction ID holds recovery authority |
| `ceremony_id` | Looks up a registration or authentication ceremony | That the ceremony is still valid and matches the purpose |

A service may use identifiers different from the table above. What must be preserved are the relationships and trust sources of each value, not the column names.

### 2.2. Service Accounts Differ from Passkey Provider Accounts

Mai may use one manager to store passkeys for multiple accounts and multiple services. The account signed into the manager is not inherently the target account at the RP.

In the service's design, do not make the following inferences:

- The provider email matches the profile email, so binding a credential is allowed.
- The machine has the same name as an old device, so the new credential belongs to the account owner.
- A passkey reappeared after syncing, so a revoked binding automatically becomes active again.
- The same passkey manager was used, so a credential can be moved between two internal accounts.

If the user recovers the old passkey through the provider, the RP still needs to authenticate that the credential remains permitted. If a new credential must be created, authority to bind it must come from the RP account context.

## 3. Stable User Handles, Mutable Display Names

### 3.1. Designing a Dedicated Identifier for WebAuthn

WebAuthn defines `user.id` as a byte sequence from 1 to 64 bytes long. This is the user handle, not a display name. [W3C — User account parameters](https://www.w3.org/TR/webauthn-3/#dictdef-publickeycredentialuserentity).

A reference implementation generates 32 random bytes when creating the WebAuthn identity, then stores it stably for that account within that RP. The 32-byte number here is an example choice.

```text
rp_id = login.example.test
identity_scope_id = customer-main
account_id = A-1842
user_handle = <32 random bytes, stored>

credential C1 -> WebAuthn identity of A-1842
credential C2 -> same WebAuthn identity of A-1842
```

The handle does not need to contain email, phone number, employee ID, or mutable profile details. Do not generate a new handle every time a passkey is added to the same identity, and never reassign a deleted account's handle to another account.

MDN describes `userHandle` in an assertion as an opaque identifier originating from `user.id` at credential creation; it is not meant to be human-readable and should not contain personally identifiable information. [MDN — AuthenticatorAssertionResponse.userHandle](https://developer.mozilla.org/en-US/docs/Web/API/AuthenticatorAssertionResponse/userHandle).

### 3.2. Do Not Pick the Account Owner from Names in the Passkey Picker

The `user.name` and `user.displayName` fields help users distinguish accounts during interaction. They do not replace server-side identity records. [MDN — Creation options](https://developer.mozilla.org/en-US/docs/Web/API/PublicKeyCredentialCreationOptions#user).

Suppose Mai changes her email from `mai-old@example.test` to `mai-new@example.test`. The design should keep `account_id` and the handle unchanged, and handle display labels according to supported capabilities. Never look up or create a new account from an old email still appearing in the authenticator UI.

The handle is also not a secret used for recovery. An adversary who knows the handle gets no right to register a new credential, just as knowing a customer number grants no right to change that customer's login key.

## 4. Separating Credential-Binding Authority from Registration Outcomes

### 4.1. Being Signed In Does Not Necessarily Authorize Adding a Passkey

A session may have been created long ago, hold an inappropriate authentication level, or be used by an adversary. If merely holding that session suffices to add a passkey, a stolen cookie can become long-term access.

OWASP recommends treating passkey registration as a sensitive account modification, requiring appropriate re-authentication, and binding the ceremony to the intended account server-side. [OWASP — Authorized account context](https://cheatsheetseries.owasp.org/cheatsheets/Passkey_Security_Cheat_Sheet.html#establish-an-authorized-account-context).

In the reference application, binding authority can come from:

| Context | Precondition before starting | Result scope |
|---|---|---|
| Adding a passkey when a safe method remains | Re-authentication satisfying method-management policy | Add credential for that exact authenticated account |
| Recovering when required methods are lost | Accepted recovery evidence for the target account | Limited grant to register a replacement credential |
| Creating a new account | Account creation transaction has established the target identity | Bind credential to the newly created account |
| Support or administration | Dedicated workflow, explicit operational authority, controls, and audit | Specific approved action within delegated scope |

Do not mix contexts merely because they all call `navigator.credentials.create()`. Source authority from a new-account creation flow must never be used to write to an existing account.

### 4.2. When All Methods Are Lost, Authority Must Come from Recovery

NIST describes account recovery as regaining access after losing control of required authenticators; upon completion, the user can bind a new authenticator. [NIST — Account recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery).

This does not mean any arbitrary OTP always authorizes replacing a passkey. The service must define the evidence set suited to the account, risk, and how the account was established. If evidence is insufficient, the requester's ability to create a new passkey on their own device does not fill that gap.

For example, the fingerprint gesture when creating a new credential happens against the device currently in use. It does not automatically match the person touching the sensor to Mai's historical account ownership. The recovery flow still bears responsibility for that link.

## 5. Invariants of a Secure Binding

The reference design below upholds these invariants throughout the transaction:

1. **One target account:** account and identity scope are decided when granting authority, never altered in callbacks.
2. **One purpose:** `ENROLL_REPLACEMENT_PASSKEY` authority cannot be used to change email, remove MFA, or merge accounts.
3. **One registration context:** the challenge is bound to the specific grant, ceremony, RP, and verification policy.
4. **One owner per credential within an RP:** never transfer an already-registered credential to another account to resolve duplicates.
5. **One completion:** a single grant cannot produce multiple binding outcomes via retries or concurrent requests.
6. **Source state remains valid:** revoked authority, locked accounts, or changed security versions must be re-evaluated before commit.
7. **Sessions issued per policy:** writing a credential does not automatically grant all business privileges.
8. **Traceability:** the system records whether the credential was bound via re-authentication, recovery, or another authorized workflow.

These invariants catch bugs that a lone signature check misses. For example, a request might have the right challenge and origin yet still must not complete if the user cancelled the grant earlier.

## 6. Reference Data Model

### 6.1. Separating Identity, Credentials, and Transactions

```text
account
  identity_scope_id
  account_id
  status
  security_version

webauthn_identity
  rp_id
  user_handle_bytes
  identity_scope_id
  account_id

passkey_credential
  rp_id
  credential_id_bytes
  user_handle_bytes
  public_key_cose
  status
  created_at
  binding_source
  binding_transaction_id
  verifier_metadata

recovery_grant
  grant_id
  token_digest_if_client_presented
  identity_scope_id
  account_id
  rp_id
  purpose
  evidence_reference
  expected_security_version
  recovery_context_id
  status
  expires_at
  consumed_at

registration_ceremony
  ceremony_id
  grant_id
  challenge_bytes
  expected_user_handle_bytes
  recovery_context_id
  verification_policy_version
  status
  expires_at
  result_credential_id_bytes
  completion_fingerprint
```

`verifier_metadata` represents data needed by the actual library and policy; it should not be treated as an arbitrary JSON dump in place of modeling attributes that require querying or constraints.

A grant may be purely server-side state. If the client must present a token, that token needs a sufficiently strong secret, expiration, usage control, and safe lookup mechanism; never use a public `grant_id` alone as a bearer secret.

### 6.2. Unique Constraints Must Have the Right Scope

In a model where one RP holds many accounts, logical constraints can be used:

```text
UNIQUE webauthn_identity(rp_id, user_handle_bytes)
UNIQUE webauthn_identity(rp_id, identity_scope_id, account_id)
UNIQUE passkey_credential(rp_id, credential_id_bytes)

passkey_credential(rp_id, user_handle_bytes)
  REFERENCES webauthn_identity(rp_id, user_handle_bytes)
```

The credential record points to the WebAuthn identity; the account is derived via that link. If an implementation also denormalizes `account_id` in the credential table for fast queries, add consistency constraints so the two paths cannot point to two different owners.

Setting only `UNIQUE(account_id, credential_id)` is insufficient for this model: it still allows the same credential to appear under both A and B. Also compare IDs by bytes or canonical representation to avoid two different base64 encodings of the same data becoming two records.

### 6.3. Never Use Upsert to Change Credential Ownership

An operation like the following is dangerous:

```sql
-- Anti-example: a duplicate error can turn into credential ownership transfer.
INSERT INTO passkey_credential (...)
VALUES (...)
ON CONFLICT (rp_id, credential_id_bytes)
DO UPDATE SET user_handle_bytes = EXCLUDED.user_handle_bytes;
```

Upon conflict, the system must distinguish a retry of an already-committed result from an invalid new registration. Never reassign ownership or replace the public key of an old record just to “let the user continue.”

Account merging or identity migration is a separate business operation requiring its own authority and rules. It is not a quick fix for a passkey registration error.

## 7. Binding Flow After Sufficient Recovery Evidence

### 7.1. Source Authority Precedes the Ceremony

```mermaid
sequenceDiagram
    actor U as User
    participant C as Browser
    participant R as Recovery service
    participant W as WebAuthn verifier
    participant D as State store

    U->>R: Present evidence via recovery flow
    R->>R: Identify account A and check policy
    R->>D: Issue limited grant for A
    C->>R: Start registration in recovery context
    R->>D: Check grant and create ceremony for A
    R-->>C: Creation options and ceremony_id
    C->>C: User creates passkey
    C->>R: Submit registration response
    R->>W: Verify with expectations loaded from ceremony
    W-->>R: Protocol verification result
    R->>D: Re-check authority and commit atomically
    D-->>R: Credential bound to A, grant consumed
    R-->>C: Outcome and next authentication step
```

In the diagram, recovery evidence is not converted into arbitrary authority across all accounts. The grant authorizes only the defined action, and the ceremony inherits the target account from the grant.

An initiation request might simply need:

```json
{
  "recoveryTransactionId": "R-93",
  "action": "ENROLL_REPLACEMENT_PASSKEY"
}
```

The server verifies access authority for transaction R-93 from the established security context. Knowing ID R-93, modifying `action` in JSON, or injecting `accountId` grants no additional privileges.

### 7.2. Creation Options Pull Target Info from the Server

The example below illustrates only the main fields in JSON transport form:

```json
{
  "ceremonyId": "REG-71",
  "publicKey": {
    "challenge": "<base64url of random challenge>",
    "rp": {
      "id": "login.example.test",
      "name": "Example Learning"
    },
    "user": {
      "id": "<base64url of stored user handle for A>",
      "name": "mai@example.test",
      "displayName": "Mai"
    },
    "pubKeyCredParams": [
      { "type": "public-key", "alg": -7 },
      { "type": "public-key", "alg": -257 }
    ],
    "authenticatorSelection": {
      "residentKey": "required",
      "userVerification": "required"
    },
    "attestation": "none"
  }
}
```

Before calling the browser API, binary values must be converted into the data types expected by the API using a supported conversion mechanism. The algorithm list is illustrative and must match the live verifier configuration. `residentKey`, `userVerification`, and `attestation` are distinct options in creation options. [MDN — PublicKeyCredentialCreationOptions](https://developer.mozilla.org/en-US/docs/Web/API/PublicKeyCredentialCreationOptions).

In this reference flow, UV is actively required for replacement credential registration. Do not infer the user's historical identity simply from that option being satisfied.

If the account uses multiple passkeys, the server can place eligible credentials in `excludeCredentials`. This is neither a database uniqueness constraint nor an authorization or anti-ownership-transfer mechanism.

### 7.3. Storing Complete Expectations for Completion

A ceremony must store or verifiably bind:

```text
ceremony_id = REG-71
type = PASSKEY_REGISTRATION
grant_id = G-28
target = (customer-main, A-1842)
rp_id = login.example.test
expected_user_handle = handle of A-1842
expected_origin_policy = web-recovery-v3
verification_policy_version = 12
challenge = 32 random bytes
recovery_context_id = RC-8
expected_security_version = 17
expires_at = server-determined timestamp
status = PENDING
```

A 32-byte challenge length is an illustrative choice. Lifetime should be suitably short per risk model and usability; never rely on a client-sent timestamp to decide expiration.

Do not store the challenge solely in a global session field like `session.lastChallenge`. Two tabs can overwrite each other, and a completion step could accidentally use a login challenge in place of a registration challenge.

If using signed state instead of some server columns, cancellation management, single-use enforcement, and security-state changes are still required. Signing state does not by itself prevent a valid token from being replayed.

## 8. Protocol Verification and Authorization Checks Are Two Layers

### 8.1. Running the Verifier with Server-Determined Expectations

OWASP recommends using a maintained WebAuthn library while the application takes responsibility for challenges, account context, sessions, and credential lifecycles. [OWASP — Use a maintained library](https://cheatsheetseries.owasp.org/cheatsheets/Passkey_Security_Cheat_Sheet.html#use-a-maintained-library).

In the reference architecture, the verifier receives the response alongside stored configuration: ceremony type, challenge, allowed origins, RP ID, UV policy, algorithms, and attestation. The application never accepts a client-sent `verified=true` flag in place of the verifier result.

Nor does it read `expectedOrigin` or `expectedRpId` from the completion request. If the client supplies both the data to verify and the expected values, verification becomes meaningless.

With `attestation: "none"`, do not assume every registration carries a signature from the new credential's private key proving possession. If confirming credential usability is needed, require a fresh assertion after registration. [W3C — Registration verification](https://www.w3.org/TR/webauthn-3/#sctn-registering-a-new-credential).

### 8.2. Callbacks Must Not Re-Select the Account

A reference callback looks like:

```text
POST /recovery/passkeys/registration/finish

{
  ceremonyId,
  credentialResponse
}
```

If the API includes an account ID for routing, that ID is only cross-checked against the authorized context; never use it to change the target account.

The following values must never be used as evidence to choose a credential owner:

- An email re-entered on the completion screen.
- Client-supplied `accountId`, `tenantId`, or `userHandle`.
- User-defined passkey name or device name.
- An account signed in on another browser tab.
- Unverified RP-side claims of “provider verified.”

A registration response is not an identity confirmation containing all original `user` fields. The server must retain the expected handle in its state rather than waiting for a client-returned `user.id` field to decide the binding.

### 8.3. Protecting Both Initiation and Completion

An adversary can trick a signed-in browser into initiating method replacement or completing an unwanted transaction. The flow needs appropriate CSRF protection, properly configured cookies and sessions, and application-layer origin checks.

WebAuthn origin verification protects the ceremony at the protocol layer; it does not replace all controls on account management endpoints. Likewise, a page with XSS can manipulate the flow right on a valid origin.

Rate limiting must cover grant issuance, challenge generation, and completion attempts. Upon failure, never write the credential first and hope a cleanup job removes the invalid record.

## 9. Committing the Binding and Consuming Authority Within One Consistent Boundary

### 9.1. Checks at Flow Start Do Not Replace Checks Before Commit

Suppose a grant was issued when `security_version=17`. Before the callback arrives, the account owner reports compromise and the system increments the version to 18. The challenge may not have expired yet, but the registration authority at version 17 is no longer valid for completion.

In this model, grant and ceremony checks must repeat inside the transaction boundary where the credential is written. With multiple application instances, the “used” state must take effect across instances; an in-memory variable in one process is insufficient.

### 9.2. Pseudocode for the Completion Path

```text
finishRegistration(request, recoveryContext):
    ceremony = loadCeremony(request.ceremonyId)
    requireAuthorizedRecoveryContext(recoveryContext, ceremony)
    requirePendingAndUnexpired(ceremony)

    candidate = webAuthnVerifier.verifyRegistration(
        request.credentialResponse,
        expectedParametersFrom(ceremony)
    )

    transaction:
        account = lockTargetAccount(ceremony.target)
        grant = lockGrant(ceremony.grantId)
        current = lockCeremony(ceremony.id)

        requireAuthorizedRecoveryContext(recoveryContext, current)

        if current.status == COMMITTED:
            requireSameAuthorizedContextAndCompletion(request, current)
            return previouslyCommittedResult(current)

        requirePendingAndUnexpired(current)
        requireGrantActiveForExactPurposeAndTarget(grant, current)
        requireGrantAndCeremonyStillMatchSecurityState(account)
        requireCurrentPolicyStillAllowsCompletion(account, grant, current)
        requireNoCredentialConflict(current.rpId, candidate.credentialId)

        insertCredential(
            rpId = current.rpId,
            userHandle = current.expectedUserHandle,
            credential = candidate,
            source = RECOVERY,
            transactionId = grant.recoveryTransactionId
        )

        consumeGrant(grant)
        commitCeremonyWithResult(current, candidate)
        advanceRelevantSecurityVersion(account)
        appendAuditAndNotificationOutbox(account, grant, candidate)

    return committedResultWithoutAutomaticallyGrantingFullSession()
```

This is pseudocode, not library code. The `require...` functions must be implemented with explicit checks; row locking, version checks, and transaction isolation depend on the database.

If duplicate checking and insertion are separated, two requests can pass the same check. Therefore, alongside application checks, unique constraints at the write layer are required. All effects inside the transaction must roll back if inserting the credential or consuming the grant fails.

The `COMMITTED` branch inside the transaction handles a request that passed initial checks but lost a race to another request. Retries arriving after state committed can use a dedicated result-retrieval path with identical authorization checks and result matching.

### 9.3. Retries Must Not Become a Second Registration

If the server committed but the response was lost, a retry is allowed to return the existing result when:

1. The client still proves authority to view that exact transaction's result.
2. The ceremony and completion payload correspond to the recorded outcome.
3. The returned response does not emit an extra grant or full session.

A fingerprint of normalized completion data or an appropriate result reference can be stored. Do not blindly trust an arbitrary client-set `Idempotency-Key`.

For two distinct ceremonies using the same grant, the example design permits only one binding outcome. The losing ceremony must stop; never re-issue a grant from the callback to try making both succeed.

### 9.4. Notifications Can Dispatch Post-Commit, Intent Must Be Persisted

Sending email inside a transaction risks sending email when data rolls back, or committing data while the notification vanishes. One design writes an outbox row in the same transaction, then an operational worker sends and retries by event ID.

Incrementing `security_version` in the example invalidates stale modification authority per policy. Do not assume incrementing a column automatically revokes all cookies and refresh tokens; session verification mechanisms must be designed and integrated separately.

## 10. Keeping the Right Account During Passkey Authentication

### 10.1. Two Ways of Identifying the Account

After binding a credential, the server must still avoid selecting the wrong account upon receiving an assertion.

| Authentication context | Relationship that must be verified |
|---|---|
| Account already identified before ceremony | Credential belongs to that account; if `userHandle` is present, handle must match |
| Account not identified before ceremony | `userHandle` must be present; handle and credential must point to the same account |

That is a requirement in WebAuthn's assertion verification procedure. [W3C — Verifying an authentication assertion](https://www.w3.org/TR/webauthn-3/#sctn-verifying-assertion).

These checks accompany assertion verification; they do not replace signature, challenge, or credential-status checks. Never grant a session merely because an existing handle was found.

`allowCredentials` can restrict the requested credential list. Without restricting this list, the picker might let the user choose a different account's credential than the one they intended. [MDN — Request options](https://developer.mozilla.org/en-US/docs/Web/API/PublicKeyCredentialRequestOptions#allowcredentials).

### 10.2. Authenticating as B Must Not Complete Recovery for A

Suppose Mai is recovering A but picks B's passkey in the picker. The assertion for B may be completely valid.

If the ceremony's purpose is to verify A's new credential, the system must check against A and the credential bound in the transaction. B's result must not be used to mark A recovered or issue a session for A.

Conversely, a normal login flow might sign in B after verifying B's policy. That is a separate action that must show the exact outcome without silently altering the state of A's recovery transaction.

### 10.3. Do Not Accept a Revoked Credential Just Because a Copy Remains

In the reference design, the verifier looks up the record and checks permitted state before granting access. A credential still present in a manager, still capable of signing, or still showing an account name does not override the RP's revocation decision.

A synced copy of the same credential is not a new account binding. Never create another account owner each time a credential is seen from a new device.

## 11. Multi-Tenancy, Email Changes, and Account Lifecycle

### 11.1. A Shared RP ID Does Not Automatically Create Tenant Isolation

Suppose two organizations share the RP `login.example.test`:

```text
North Org:
  identity_scope_id = north
  account_id = 42
  user_handle = H-N

South Org:
  identity_scope_id = south
  account_id = 42
  user_handle = H-S
```

Two identical numeric `account_id` values are still two distinct accounts. Grants must preserve both identity scope and account; callbacks must never swap `north` to `south` via a request field.

In this model, H-N and H-S are distinct and unique within the shared RP. If handles were derived solely from local ID `42`, passwordless sign-in could lose the ability to distinguish the two identities.

If a system uses **one global identity with multiple organization memberships**, the model must reflect that: the passkey binds to the global identity, while access to each organization is verified via current memberships. Do not assume a tenant-isolated account design and then share handles like a global-identity model.

### 11.2. Tenant from URL Does Not Suffice to Grant Authority

Domains, paths, or organization pickers can assist routing. They must be cross-checked against the grant target and server configuration.

For example, if the page displays South Org while the grant is only for an account in North, the flow must stop or require starting a newly authorized transaction. Never alter the account in state just to “match the UI.”

If tenants use separate RP IDs, credentials of one RP must not automatically count as credentials of another RP. Migrating login domains or changing RP IDs requires dedicated design; recovery is not authority to bypass RP boundaries.

### 11.3. Do Not Reconnect Accounts via Reused Email Addresses

In an organizational system, a former employee leaves and their email address is issued to a newcomer. If the new account reuses the handle or inherits old credentials by email, the former user's access could carry over to the new user.

Design must rely on immutable account identifiers and identity lifecycles:

- Changing an email on the same account does not automatically change credential ownership.
- Creating a new account for another person does not inherit passkeys by matching email.
- Reactivating a closed account requires its own policy, rather than automatically reopening because a mailbox received an OTP.
- Merging or splitting accounts must handle authentication methods through separately authorized flows.

## 12. Common Attack Vectors and Operational Errors

### 12.1. Swapping the Target via Completion Request

An adversary holds a valid grant for their own account, then sends a callback with the victim's `accountId`.

Protection in the lesson's model is never using a callback ID as the target. If the API still accepts an ID for cross-checking, any mismatch must be rejected before writing data; never try to “adjust” the grant to the requested account.

### 12.2. Tricking Users Into Creating a Passkey for an Adversary's Account

An adversary can lure a victim into a registration transaction targeting the adversary's account. The user believes they are recovering their own account while creating a credential bound to another account.

Before sensitive actions, the UI inside the authorized context should clearly display the service, account, and organization being operated on with sufficiently distinguishing details. If the user notices the wrong target, they must stop and restart via an appropriate verification flow.

Showing the account name alone does not defeat all forms of phishing. It must be paired with valid browser context, CSRF protection, and server-side immutable target checks. At unverified public entry points, do not disclose credential lists or account details just to help choose a target.

### 12.3. Mixing Ceremonies Across Two Tabs

Tab 1 initiates recovery for A; tab 2 initiates adding a passkey for B. A callback from tab 1 must not consume tab 2's “latest ceremony.”

Each ceremony requires its own ID, purpose, and server-verified context reference. If cookies changed making the context incompatible, the system asks to continue via a safe path; never automatically choose B because B signed in most recently.

### 12.4. Reusing a Grant After the Account Owner Disputed It

Mai receives a method-change alert and reports the transaction was not hers. The system cancels the grant, yet an old callback is still executing on another instance.

If that instance only trusts checks performed before WebAuthn verification, the credential could still be written. Checking current state inside the transaction and version synchronization block that completion.

Being able to block the callback does not mean all privileges the adversary acquired earlier are revoked. Already-committed credentials or sessions must be handled separately.

### 12.5. Treating a Recovery Grant as an All-Access Pass

An adversary obtains an authority meant solely for binding a credential, and uses it to call APIs to change email, issue new recovery codes, or manage whole-account sessions.

The application must enforce purpose checks at every endpoint and separate limited recovery session principals from full user sessions. Using a single `loggedIn=true` flag for both blurs authorization boundaries.

## 13. Post-Binding Privileges and Handling Old Credentials

### 13.1. Having a New Credential Does Not Equal a Full Session

After commit, the service can require a fresh assertion from the newly bound credential to confirm usability. That confirmation ceremony must target the exact account and, if needed, restrict to the exact newly created credential.

A successful assertion proves usability under verified conditions; it does not automatically upgrade the quality of recovery evidence used to authorize binding that credential.

For example, a financial system's policy may continue restricting beneficiary changes post-recovery. A learning platform may apply a different policy. Do not impose a single fixed waiting period or privilege level across all services merely because both use passkeys.

### 13.2. Retaining Binding Provenance for Authorization Decisions

Provenance data may include:

```text
binding_source = RECOVERY
recovery_transaction_id = R-93
evidence_policy_version = 9
registered_credential_id = C-77
registered_at = commit timestamp
new_credential_confirmed_at = fresh assertion timestamp, if any
post_recovery_restrictions = active policy
```

These values help the service distinguish a recent authentication with a new passkey from the history of how passkey creation was authorized. Never assign an assurance level solely from the `binding_source` label; decisions must weigh full policy and actual transactions.

When issuing the subsequent session, apply session-identifier rotation and appropriate cookie protections. Never promote a limited session to a full session merely by editing a client-side attribute.

### 13.3. Handling Affected Credentials and Sessions Within Clear Scope

If C1 is lost or suspected held by an adversary, binding a new C2 does not automatically revoke C1. The service must decide separately on C1, sessions issued from C1, and pending recovery authorities.

If C1 is synced into multiple copies, a decision to revoke record C1 at the RP applies to that credential. Never promise to block only one phone when the RP cannot distinguish individual copies.

Likewise, do not delete every remaining safe credential merely because a replacement binding occurred. Containment scope must rest on incident evidence and execution authority.

## 14. When Misbinding to the Wrong Account Is Discovered

Misbinding can stem from application bugs, faulty data migrations, support actions, or attacks. The fix should never be directly updating `account_id` on the credential row in the database.

A reference remediation workflow:

1. Identify affected credentials, accounts, RP, source transaction, and potential blast radius; restrict access to the incident record.
2. Suspend or revoke the unsafe binding per available authority and evidence.
3. Review sessions, refresh tokens, and account changes originating from that binding.
4. Cancel active grants or ceremonies associated with the wrong context.
5. Re-verify authority over the account needing recovery through an accepted flow.
6. Register a new credential to the exact target and verify usability.
7. Notify appropriate subjects while separately remediating data or business actions that landed in the wrong account.

Actual incidents may require emergency containment or running some steps in parallel. Never delay handling privileges identified as dangerous just to preserve an illustrative ordering.

Support staff do not need to collect private keys, PINs, cookies, or plaintext recovery codes to fix a misbinding. They need scoped tools, evidence references, and the ability to ask the user to repeat the ceremony in an appropriate environment.

## 15. Operational Data and Verification Criteria

### 15.1. Logging Binding Decisions

A `PASSKEY_BOUND` event can log internal account, identity scope, RP, credential reference, recovery transaction, source authority type, timestamp, and policy version.

Never log raw recovery tokens, challenge responses containing unnecessary data, OTP codes, PINs, private keys, or session cookies. Credential IDs and handles can also correlate activity and need appropriate access limits and retention windows.

User notifications must clearly state that a new method was bound and how to report incidents through official channels. Never attach an unverified “switch account owner back” link.

NIST requires notification when a new authenticator is bound and describes recording key events in the authenticator lifecycle. [NIST — Authenticator binding](https://pages.nist.gov/800-63-4/sp800-63b.html#authenticator-binding).

### 15.2. Behaviors to Verify During Implementation

| Scenario | Expected behavior |
|---|---|
| Grant issued for A, callback claims B | Do not bind credential to B |
| Two tenants share the same local account ID | Preserve the exact identity scope of the grant |
| User changes email while keeping account | Do not create a new credential owner by email |
| Old email issued to a different person | Do not transfer passkeys or handle of the old account |
| Callback uses login ceremony instead of registration ceremony | Reject due to wrong purpose |
| Callback has valid challenge, but grant was cancelled | Do not commit |
| Account security state changed before commit | Re-check; do not complete with stale invalid authority |
| Two concurrent callbacks for the same grant | At most one authorized binding outcome |
| Commit finished, but response lost | Retry returns valid result; do not add a second credential |
| Credential ID already belongs to another account in the same RP | Do not transfer ownership or overwrite public key |
| Credential ID has two string encodings | Compare by canonical bytes; do not create two owners |
| User selects passkey B while confirming recovery of A | Do not use B's result to complete A |
| Passwordless flow returns handle and credential of two different accounts | Do not issue session |
| Revoked credential still creates a cryptographically valid assertion | Do not accept as an active credential |
| New credential registration succeeds | Issue further privileges only per session policy |
| Notification fails to send after commit | Have retry state; do not repeat the binding operation |
| Misbinding discovered after several logins | Handle both the binding and derived privileges |

The table above describes criteria for a system to be implemented, not executed test results.

A completed binding record must answer: which credential, belonging to which account and identity scope, within which RP, bound from which source authority, through which ceremony, how recovery authority was consumed, and which privileges remain to handle post-incident. If any link is missing, successfully creating a new passkey is insufficient to conclude recovery bound the right privileges to the right person.
