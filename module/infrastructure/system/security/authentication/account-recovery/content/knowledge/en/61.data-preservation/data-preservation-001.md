# Preserving user profile data during account recovery

## 1. Recovering access while keeping user profile intact

When users forget a password or lose their MFA, passkey, or authentication device, the goal of the recovery process is to re-establish valid access. Users should not lose their display name, avatar, language, accessibility settings, or profile data simply because they need to change their authentication method.

**Preserving user profile data** means maintaining the integrity, associations, and valid scope of use of profile data throughout the recovery process. This does not mean keeping every value forever, restoring every old copy, or automatically restoring information that was legitimately deleted.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, profile preservation must work alongside identity verification, risk assessment, single-use tokens, abuse prevention, and session controls. Data preservation cannot be used as a reason to retain compromised credentials or grant access before eligibility criteria are met.

For example, Mai loses the phone containing her MFA. After completing recovery, Mai's account still has the same account ID, personal profile, and relationships with business data. The lost MFA factor is handled according to the security plan, but the system does not create a blank account and ask Mai to re-enter her profile.

An important invariant is:

```text
Credential recovery
    does not automatically mean
recreating the account, changing ownership, or restoring the profile from an old copy
```

## 2. Classifying data before designing recovery operations

In many systems, profile data and authentication data reside together in a `users` table. Storage location does not give them the same security meaning. They must be classified by function and modification authority.

| Data group | Examples | Handling during normal recovery |
| --- | --- | --- |
| Stable identifier | Account ID, tenant ID, profile reference key | Preserve and verify the exact target |
| Presentation profile | Display name, avatar, bio | Keep current state, do not overwrite from a recovery snapshot |
| Experience preferences | Language, time zone, accessibility | Preserve unless a separate authorized operation modifies them |
| Contact channels and verification state | Email, phone, verification state | Handle according to security policy; do not treat as harmless profile fields |
| Credentials and sessions | Password verifier, MFA, passkey, refresh token | Change only according to the authorized plan |
| Permissions and administrative state | Roles, tenant membership, account lock | Do not restore or grant additionally during a password reset |
| Business data associations | Learning records, orders, owned resources | Keep associations to the exact account ID; do not transfer ownership out of scope |
| Deleted or restricted profile data | Data pending deletion, quarantined data | Respect current lifecycle and access restrictions |

A field named `contactEmail` might only serve display purposes, or it might be where recovery tokens are sent. The second case directly affects account control. Do not determine sensitivity solely from a column name or from the fact that it appears on a profile edit screen.

Similarly, a display name is not a verified identity. Keeping the display name preserves the experience, but it does not prove that the requester is the account owner. Public or easily known profile data should not be used in place of sufficiently strong recovery evidence.

## 3. Keeping the account ID instead of creating a new user

A stable identifier is the anchor connecting authentication, profile, permissions, and business data. Recovery should normally update the authentication capabilities of the existing account itself, rather than replacing the user's primary key.

```text
Before recovery:
  account_id = A17
  authentication → A17
  profile        → A17
  learning_data  → A17

After recovery:
  account_id = A17
  new authentication → A17
  current profile    → A17
  learning_data      → A17
```

If the system creates A99 instead of A17 and only copies the name and email, the user may look the same as before but has lost links to their data. Shared permissions, logs, transactions, or references in other services still point to A17. Arbitrarily copying additional data can also cause duplicates or improper permission transfers.

Do not use email as an immutable internal identifier. Emails can change or be reassigned; two accounts may share contact details in ways that policy does not allow automatically linking. Finding the right account is part of the verification workflow, not an inference that "same email means same owner."

For multi-tenant systems, every operation must be bound to the properly scoped tenant and account ID. An account ID in a client request must not be trusted without matching it against server-verified recovery authorization.

If an account merge or identity migration is genuinely required, that is a separate flow with evidence for the involved accounts, a data migration plan, and corresponding authorization. Do not silently perform it inside a password reset endpoint.

## 4. Separating write scope between authentication and profile

A controllable design can separate data groups:

```text
Account
  account_id, tenant_id, lifecycle_state

AccountAuthentication
  account_id, password_verifier, authentication_version, session_epoch

UserProfile
  account_id, display_name, locale, timezone, avatar_reference
  profile_version, updated_at

AccountContact
  account_id, contact_type, contact_value, verification_state

RecoveryRequest
  request_id, account_id, tenant_id, allowed_actions, expires_at, state
```

Separating tables is not a strict requirement. A system using a shared table can still preserve profile data if the write statement updates only the permitted columns. Conversely, separating into multiple tables while using a "save the whole user" function can still lose data.

The contract of a recovery operation should explicitly state the set of fields written. For example, a password reset may replace the password verifier, increment the authentication version, invalidate the used recovery grant, and handle sessions according to policy. It does not need to update display name, date of birth, avatar, or language.

Avoid a shared DTO for profile updates and recovery:

```text
RecoverAccountRequest
  accountId
  newPassword
  displayName
  email
  roles
  avatar
```

This DTO creates opportunities for accidental writes or mass assignment: the client can send extra fields that the recovery endpoint should not have authority to process. Use a dedicated command and an allowlist of fields, rather than automatically mapping the entire JSON payload onto the user entity.

A minimal password change command may contain only the recovery token and the new password over a protected transport channel. The target account ID and modification authority must be derived from server-verified recovery state, not from an optional `userId` re-selected by the client after the check step.

## 5. Avoiding overwriting a newer profile with an old snapshot

A recovery request can remain open long enough for data to change. The user might still have a valid session on another device and change their language or avatar while the request is pending. Authorized staff might also update data through another workflow.

A common mistake is saving the entire user object when creating the request and writing it back when recovery completes:

```text
09:00  Create recovery request, snapshot locale = vi
09:05  User on another session changes locale = en
09:10  Recovery completes, save old snapshot
Wrong result: locale is reverted to vi
```

A snapshot may serve verification context or auditability if policy permits, but it should not by default be the data source for restoring the entire profile. The authoritative source for profile fields outside the recovery scope is the valid current state.

With an ORM, an old detached entity or a full merge operation can write back columns that recovery code did not intend to change. You must understand the actual set of columns updated and version constraints; do not assume safety just because the code contains a single `save` call.

Two common approaches are:

- Performing targeted updates to only the authentication columns that need to change.
- Loading the current state within an appropriate concurrency mechanism, changing only the target fields, and using version checks to detect conflicts.

If `authentication_version` and `profile_version` are separated, normal profile updates do not necessarily have to fail every password change request. However, changes that affect recovery conditions—such as changing the code delivery channel or locking the account—must still be re-checked at the execution gate. Separating versions does not mean ignoring security relationships between data groups.

## 6. Profile-preserving recovery flow

A flow can be designed as follows:

1. Receive the request and identify the account through a policy-permitted workflow.
2. Verify identity, assess risk, and create a scoped recovery grant.
3. Bind that grant to the account ID, tenant, action type, and expiration.
4. When the user completes the step, re-verify the token, account state, grant, and current conditions.
5. Modify only the authorized authentication credentials; consume the single-use execution grant.
6. Keep the current profile and out-of-scope associations unchanged.
7. Handle sessions, caches, and notifications according to plan; record each partial outcome clearly.

In step 4, do not return the full profile to someone who only knows an email address or is in a restricted recovery session. Preserving data includes not leaking that data before the user has the corresponding access rights.

After recovery succeeds, the application can load the profile using the existing account ID. Do not use a "complete new profile" form to overwrite old data with default values. If the user wants to edit their profile, perform a separate operation with appropriate authentication and authorization.

If an avatar or language does not appear immediately due to cache or a slow auxiliary service, distinguish a display error from data loss. Do not rush to create a blank profile to mask a temporary read failure.

## 7. Targeted update example in Java and SQL

The example below illustrates an operation that replaces only the password verifier and authentication version. It uses JDBC so that the written columns are explicit. No profile fields are in the update list.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;

record AccountKey(UUID tenantId, UUID accountId) {
}

final class AuthenticationWriter {
    static int replacePassword(
            Connection transactionConnection,
            AccountKey target,
            long expectedAuthenticationVersion,
            String encodedPassword) throws SQLException {

        String sql = """
                UPDATE account_authentication
                   SET password_verifier = ?,
                       authentication_version = authentication_version + 1,
                       session_epoch = session_epoch + 1
                 WHERE tenant_id = ?
                   AND account_id = ?
                   AND authentication_version = ?
                """;

        try (PreparedStatement statement =
                     transactionConnection.prepareStatement(sql)) {
            statement.setString(1, encodedPassword);
            statement.setObject(2, target.tenantId());
            statement.setObject(3, target.accountId());
            statement.setLong(4, expectedAuthenticationVersion);
            return statement.executeUpdate();
        }
    }
}
```

Table names, UUID types, and parameter binding in the example must match the database and driver of the deployment. Appropriate uniqueness constraints for the tenant/account pair and required input data validations are needed. `encodedPassword` is a verifier generated by the server using the system's password storage mechanism, not an arbitrary value sent by the client to replace the hash.

The method does not verify tokens itself, manage transactions itself, or represent a complete recovery endpoint. It is invoked within a flow that has already checked authorization, using the same transaction connection as consuming the recovery grant and writing the required events. The calling flow must require exactly one row updated; zero rows indicates a conflict or failed precondition, not success.

A conceptual transaction flow:

```text
BEGIN
  load and lock the recovery grant and required state to check
  verify account, tenant, scope, expiration, and single-use status
  re-check current security conditions
  perform targeted update of authentication fields; require row_count = 1
  mark the recovery grant as consumed
  write event and outbox if used by the architecture
COMMIT
```

Using a single transaction requires that the data stores and operations actually participate in the same transaction boundary; simply placing them near each other in code is not enough. Revocation paths or concurrent modifications must also adhere to appropriate locking or version-checking mechanisms.

`session_epoch` only has effect if session- or token-accepting components actually check it per the architecture. Incrementing a column in the database does not automatically invalidate already-issued access tokens in services that only check signature and expiration.

The key point of the example is explicit write scope: no `UPDATE display_name`, no rewriting the avatar, no changing email, and no creating a new account ID. This is a way to preserve the profile by operational design rather than relying on backing up and fixing it afterward.

## 8. Preserving profile does not mean keeping all old security state

It is necessary to distinguish data that should be kept from data that must be replaced or disabled. If a user reports a lost phone, keeping MFA active on that device just to "avoid losing data" can maintain a dangerous access path.

Changes must follow the recovery plan:

- The old password is replaced when the request authorizes a password reset.
- Lost or suspected compromised authentication factors are revoked according to policy.
- Old sessions and tokens are handled according to incident scope.
- A suspected compromised recovery channel must not automatically be retained as a trusted channel.
- Permissions and lock states must not be restored from a snapshot simply because they once existed.

If the profile contains an email in an unverified state, do not promote it to verified simply because recovery completed. If an email change is needed, that operation must have appropriate authorization, evidence, notifications, and risk evaluation. Do not turn `pendingEmail` into the primary email via a generic profile save function.

A display name or avatar altered by an attacker is not necessarily a value that should be kept forever either. However, restoring access and repairing vandalized data are two separate decisions. If there is evidence that the profile needs repair, use an authorized repair plan specifying fields, trusted data sources, and impact; do not arbitrarily revert the entire account.

## 9. Caches, events, and data in other services

Profiles often appear in many places: the primary database, caches, search indexes, avatar services, and read projections. Preservation requires maintaining the correct authoritative source and preventing recovery events from corrupting those projections.

An example bug is emitting a generic event containing `profile: null`, where a consumer interprets null as a command to delete the profile. Another bug is sending an old user snapshot in a password reset event and having a consumer overwrite the current profile.

Use events with clear semantics:

```text
AuthenticationRecovered
  event_id
  account_id
  tenant_id
  authentication_version
  recovery_request_id
  occurred_at
```

This event notifies of an authentication change; it is not a profile update. Consumers need an explicit contract specifying which fields are allowed to change. Do not interpret absent fields as a command to set null values.

If authentication caches need updating or invalidation, process only the exact key and scope. Profile caches may not need to change if the profile did not change. If the application must reload the profile after a new login, use the stable account ID and the current data source.

Events may arrive duplicated or out of order. Consumers must be idempotent and must not use an old event to revert a newer version to an old state. Authentication version and profile version have separate meanings; an increment in authentication does not automatically authorize modifying the profile.

If avatars or profile files are stored outside the database, recovery should not change object keys or move directories merely because the password changed. Keep references and appropriate access permissions. Expired temporary links can be re-issued after authentication; there is no need to copy the file again or turn private files public for quick display.

In multi-service systems, a failed post-processing step needs to be tracked by execution ID and per-part status. Replaying an event must resume the task within the proper scope, without recreating the profile or automatically changing resource ownership.

## 10. Encrypted data and real limits of recovery

Keeping profile rows intact is not necessarily enough for the user to read their data again if decryption keys depend directly on the lost secret.

If the system encrypts data solely with a key derived from the old password and has no other valid key recovery mechanism, setting a new password does not recreate the old key. Do not promise that data will definitely be accessible again under that architecture.

For data that must be recoverable after password loss, the key management architecture must be designed upfront according to the product's security model. There may be a separate data encryption key and a controlled key-wrapping or key-recovery mechanism. Do not equate the data encryption key with the password verifier used for authentication.

Using a key management system also does not automatically solve decryption authorization. You must define who may unlock the key, at which step of the process, under what scope, and how to prevent someone holding only a limited recovery token from reading data beyond their granted authority.

Do not write keys, raw decrypted data, or recovery secrets into logs to prove that data is still there. If key re-wrapping occurs, log status and safe references; do not copy secrets into support tickets.

If an old key is suspected of compromise, the response plan must separately consider key rotation and its impact on data. Do not restore a revoked key merely to make a new login look successful.

## 11. Snapshots, backups, and data lifecycle

Backups support recovery from storage incidents, but should not be the default tool for every forgot-password request. Restoring an entire user from backup can resurrect old emails, revoked permissions, untrusted contact information, or legitimately deleted user data.

If an incident has genuinely corrupted a profile, the data recovery procedure should determine:

- Which fields or objects were affected.
- A trustworthy data point for restoration.
- Legitimate changes after the backup point that must be preserved.
- Deletion status, processing restrictions, and current permissions.
- Who has authority to approve the repair.
- How results are recorded and reconciled within scope.

Do not restore the entire database to a point before the user lost their password. That can erase legitimate changes across many other accounts and goes far beyond the scope of access recovery.

Similarly, do not automatically clear a pending-deletion or restricted account state established through a legitimate process. Being able to prove account ownership does not mean having the right to reverse every data lifecycle decision. If there is a process to cancel a deletion request or restore a closed account, execute it under a separate contract.

Store additional snapshots only when there is a clear purpose and policy. Full profile snapshots increase the number of personal data copies, protection overhead, and lifecycle management obligations. In many cases, only the account ID, version, allowed actions, and appropriate verification references are needed.

Do not treat a hash of the profile as complete proof that all data and permissions were preserved properly. Hashes can also create risk if used to match low-entropy data or if exposed outside the proper scope. Preservation verification must understand which fields, versions, and changes are permitted, rather than merely comparing a string.

## 12. Logging and notifying without exposing the profile

Logs should explain what the action changed and why it was authorized, without needing to copy the entire before-and-after profile on every recovery attempt.

An audit event might include:

```text
recovery_request_id, execution_id
account_id, tenant_id
authorized_action, policy_reference
authentication_version_before, authentication_version_after
outcome, occurred_at, actor_reference
session_action_result, follow_up_reference
```

If a separate profile repair operation is authorized, record the repair scope and appropriate decision source. Do not place passwords, single-use tokens, MFA codes, cookies, or raw identity documents in operational logs.

User notifications can state that sign-in capability has been restored and direct them to view status in the official application. If the workflow did not modify the profile, the scope of the operation can be stated clearly; do not claim that encrypted data is definitely readable if the system has not established that capability.

If a profile is found to mismatch the account ID, have lost associations, or show out-of-scope modifications, treat it as a data or access incident. Do not automatically populate a default profile and close the request as successful. Authentication recovery status and data incident status may need to be tracked separately.

## 13. End-to-end scenario

Mai has account A17, uses the Vietnamese language setting, and has an uploaded avatar. Mai loses the phone containing her MFA, but still has a valid session on her computer. Mai starts the recovery process on another device.

The system verifies identity, assesses risk, and creates a recovery grant allowing only handling the lost factor and enrolling a replacement factor. That grant is bound to A17 and the properly scoped tenant; it does not allow changing the email or editing the profile.

While waiting, Mai switches her language to English on her computer. An older recovery record may still reflect that Mai previously used Vietnamese, but this value is not used to overwrite the profile upon completion.

When the recovery grant is redeemed, the server re-checks current conditions and updates only the planned authentication data. The account ID remains A17. The current profile keeps English language, the avatar, and business data associations. Old sessions are handled according to policy; preserving the profile does not require keeping sessions that may no longer be safe.

Suppose the avatar cache does not respond immediately after Mai logs back in. The application displays an appropriate temporary state and reloads from the authoritative source. It does not delete the avatar reference or create an empty profile as a replacement.

If the email in the profile has a change pending verification, the recovery operation does not automatically approve that email. If Mai wants to change her recovery channel, the system requires a separate flow with corresponding evidence and authorization.

In another case, if Mai's private data was encrypted solely with an old lost secret without a key recovery mechanism, the system must accurately present the limitation. Recovering sign-in does not mean the decryption key has been recovered.

Profile preservation starts with identifying the right account and narrowing the write scope. When recovery operations modify only authorized fields, respect current data, and do not expand access rights, users can regain sign-in access without trading away profile integrity.
