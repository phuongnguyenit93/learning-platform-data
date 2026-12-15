# Creating, Searching, Updating, and Disabling Users

Managing users in Keycloak means managing part of the identity lifecycle: onboarding accounts, locating the right principal, modifying data, and suspending usability when needed. Operations that seem straightforward can affect login, account recovery, external source synchronization, and the access rights of applications currently holding tokens.

This lesson walks through the workflow using the Admin Console and the corresponding form of the Admin REST API. The content applies to any application using Keycloak, regardless of language or framework.

## 1. Identify the Realm and Data Source First

Users are managed within a realm context. Before taking action, determine:

- Which realm contains the account?
- Is the account stored locally or linked to a source such as LDAP?
- Who has permission to create, view, edit, or disable that account?
- Which attributes are managed by Keycloak, and which are determined by another source?
- When suspending the account, which applications and sessions need to be affected?

The examples in this lesson use the `workforce-lab` realm and a synthetic account:

```text
Username: learner01
First name: Minh
Last name: Nguyen
Email: learner01@lab-mail.example
Purpose: lab test user
```

Replace the email with an actually controlled lab mailbox if you will send emails. Do not use real passwords or real personal data to test bulk operations.

## 2. Distinguish User Identifiers

| Value | Role | What Not to Assume |
| --- | --- | --- |
| User ID in Admin API | Identifies the object for administration | Do not parse its structure or assume it is always a UUID |
| Username | Login identifier per realm policy | Do not treat it as immutable across all configurations |
| Email | Contact, login, or recovery per configuration | Do not assume it is unique or verified by default |
| Display name | Helps humans recognize the account | Do not use it as the sole reliable lookup key |
| `(iss, sub)` in token | Subject identifier per issuer and token contract | Do not substitute email or username on your own |

The administrative object and the subject in a token are related according to Keycloak configuration, but integrating systems should not assume every value is interchangeable. Some mapping mechanisms can cause the subject representation to differ from the ID used by administrative tools.

Once you locate the right account, retain the User ID for subsequent operations. Do not repeatedly search by a mutable email address and update the first result.

If you delete a user and recreate one with the same username, that can be a new identity object. Applications should not automatically inherit all old data and permissions simply because the login name is the same.

## 3. Administrative Permissions Must Match the Operation

Permissions to list, search, and modify users are not necessarily identical. Administrative roles such as `query-users`, `view-users`, or `manage-users` have scopes and relationships that must be verified against the version and administrative model in use.

Do not grant full realm or platform administrative privileges just so a tool can look up an account. Conversely, do not assume a role with a user-related name only permits changing a single field.

For automated tools:

- Use a dedicated identity for the task.
- Grant permissions in the target realm according to need.
- Protect administrative credentials and tokens.
- Maintain traceability of which tool performed the change.

Returned lists may be constrained by permissions. Not seeing a user in the results is not enough to conclude the account does not exist.

## 4. Creating Users via the Admin Console

### 4.1. Basic Steps

1. Sign in to the Admin Console with an authorized account.
2. Select the `workforce-lab` realm.
3. Open the Users management section.
4. Choose to create a user.
5. Enter the username and required user profile attributes.
6. Set the enabled or disabled state according to the account onboarding stage.
7. Save, then reopen the user details to confirm.

Do not create application users in `master` simply because the UI happens to be open on that realm. Check the realm selector before saving.

### 4.2. Being Enabled Does Not Mean Ready to Log In

A user with `enabled = true` may still be unable to log in because:

- There is no suitable credential yet.
- There is a required action to complete.
- Required profile data is still missing.
- Login policies or the identity source do not allow it.
- The user is blocked by temporary brute-force protection after failed attempts.

After creation, choose how to set up credentials: set a temporary password, send an action for the user to configure their own, or use a linked authentication source according to your organization's workflow.

Do not mark an email as verified just to make an account look complete. That status requires corresponding evidence or a trusted source.

### 4.3. Adding Roles and Groups as a Separate Step

Creating a user does not inherently grant business permissions. If the workflow includes groups or roles, perform that as an explicit step and verify the inherited permissions.

Do not assign administrative roles to solve a normal login error. An account with an invalid credential will not have its root cause fixed by granting extra privileges.

## 5. Creating Users via the Admin REST API

The administrative endpoint path has the form:

```text
POST /admin/realms/{realm}/users
```

An illustrative request:

```http
POST /admin/realms/workforce-lab/users HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-access-token>
Content-Type: application/json

{
  "username": "learner01",
  "enabled": true,
  "firstName": "Minh",
  "lastName": "Nguyen",
  "email": "learner01@lab-mail.example",
  "emailVerified": false
}
```

This is a communication format for reading and understanding, and does not contain usable real credentials. Required fields depend on the user profile and realm policies.

Upon successful creation, the API typically returns `201 Created` along with a `Location` header containing the address of the new object. Tools should extract and retain the User ID from the valid response rather than immediately performing an ambiguous lookup by display name.

### 5.1. Handling Conflicts

If the username or an attribute with a uniqueness constraint collides, the request may be rejected. Do not treat every conflict error as proof that the existing account belongs to the person currently being onboarded.

A sound handling approach:

1. Read the HTTP status code and actionable error message.
2. Look up within the proper scope using known identifiers.
3. Cross-check against the onboarding source and organizational policy.
4. Update only after confirming the exact principal.

Do not use a rule like "if creation fails, update the first account with the same email." Duplicate emails or inaccurate source data can cause an operation to affect the wrong person.

### 5.2. Credentials Are Not Ordinary Profile Fields

Resetting passwords and sending account actions have dedicated supported administrative operations. Do not design integration code to read passwords out as a user data field.

If you need to set a temporary password via API, protect the request and logs as you would when handling secrets. With an appropriate workflow, you can let the user set their own via a time-limited action once SMTP and related controls are prepared.

## 6. Searching for the Right Target

### 6.1. Searching in the Admin Console

Select the realm, then search by username, email, or conditions supported by the UI. Open the details and cross-check additional information before making changes.

Similar display names or emails are not enough for sensitive operations. In particular, be careful with lookalike characters, whitespace, or data synchronized from multiple sources.

### 6.2. Searching by Username via API

Example:

```http
GET /admin/realms/workforce-lab/users?username=learner01&exact=true&first=0&max=20 HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-access-token>
```

Parameters must be properly URL-encoded. `exact=true` requests exact matching according to the endpoint's capabilities, though you still need to understand the normalization or matching rules of the data source in use.

A search result is typically a list, not a single object. Tools must check the count and identity of the results rather than habitually taking the first element.

If the User ID is already known, read it directly:

```http
GET /admin/realms/workforce-lab/users/<user-id> HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-access-token>
```

The User ID should be treated as an opaque identifier and placed into the path using appropriate encoding.

### 6.3. Pagination and Data Mutation

When iterating over many accounts, use pagination parameters supported by the endpoint, such as `first` and `max`. Do not assume a single call returns all users.

The list can change while paginating. A bulk administrative job should:

- Reconcile by User ID.
- Include safeguards against duplicate processing.
- Detect when data has changed or an account no longer exists.
- Avoid treating pages read at different points in time as an immutable snapshot unless the endpoint guarantees it.

Searching in federated sources may also behave differently from local accounts. Permission limits or search capabilities of the provider must be factored into diagnostics.

## 7. Updating User Data

### 7.1. Updating via the UI

1. Select the right realm and user.
2. Verify the User ID or identifying markers accepted by the procedure.
3. Check the authoritative source of the attribute to be edited.
4. Change only the fields within the scope of the task.
5. Save and read back the details.
6. Test related behavior if the change impacts login or recovery.

For example, changing first or last name may mainly affect display. Changing email can affect login, verification, or sending actions. Changing username can affect systems that depend on it.

### 7.2. Updating via the API

The object endpoint has the form:

```text
PUT /admin/realms/{realm}/users/{user-id}
```

A partial update representation might include:

```json
{
  "firstName": "Minh An",
  "lastName": "Nguyen"
}
```

Use the API according to the contract of the deployed version. Do not assume `PUT` acts as an arbitrary JSON Patch or that every omitted field is handled identically across all data types.

For automation:

- Read the necessary current state before making changes.
- Include only editable fields allowed in the update logic.
- Preserve related data according to the rules of the API and user profile.
- Read back after updating.
- Check for and handle concurrent modifications according to the system's capabilities.

Do not take a stale user representation, modify one field, and send the entire object back to overwrite without checking whether other data has recently changed.

### 7.3. Custom Attributes Must Align with the User Profile

If you need to add an employee ID or organizational attribute, define the schema, data type, validation, and who is allowed to edit it beforehand.

Depending on configuration, an unmanaged or undeclared attribute may be rejected or fail to appear as expected. Do not add data to `attributes` and assume the UI, tokens, and federated sources will automatically use it properly.

Exposing an attribute in a token requires an appropriate mapper and issuance scope. Data existing in a profile does not mean every client should receive that data.

## 8. When Users Come from LDAP or Federated Sources

Federated accounts may have read-only fields or data synchronized in a specific direction. Editing in the Admin Console may be rejected, propagated to the external source, or overwritten by the next sync, depending on the provider and configuration.

Before editing:

```text
Which source is authoritative for this attribute?
Is Keycloak allowed to write back?
If edited locally, what will the next sync do?
How do the enabled state in Keycloak and the external source state relate?
```

Do not use repeated manual edits to fight a sync source designed to be the source of truth. Fix data or policies at the authoritative source.

Similarly, suspending an enterprise account may require acting on both Keycloak and the external identity source. Follow the procedure chosen by the organization and verify the related login paths.

## 9. Disabling Differs from Deleting and Temporary Lockout

| State or Operation | Meaning | Things to Keep in Mind |
| --- | --- | --- |
| `enabled = false` | User is disabled by account status | Object and data remain for administration |
| Temporary lock by brute-force protection | Policy prevents further attempts under specific conditions | Does not mean the enabled field changed |
| Required action | Must complete a step such as changing password | Does not necessarily mean the account is disabled |
| Delete user | Removes the object via deletion operation | Can affect data references and is hard to recover |
| End session | Terminates session state within supported scope | Does not automatically replace enabled status or all API token checks |

When a user cannot log in, identify the true state before making changes. Re-enabling `enabled` does not necessarily resolve a temporary lockout or required action, and may reverse an intended account suspension.

## 10. Workflow for Disabling Users

### 10.1. Via the Admin Console

1. Identify the right realm, user, and reason for suspending the account.
2. Turn off the user's enabled status.
3. Save and read back to confirm.
4. Handle existing sessions according to access revocation requirements.
5. Verify critical access paths.
6. Record the task and timestamp per operational procedures.

Practice using lab users, leaving accounts that support environment administration and recovery intact.

### 10.2. Via the Admin REST API

Common status update format:

```http
PUT /admin/realms/workforce-lab/users/<user-id> HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-access-token>
Content-Type: application/json

{
  "enabled": false
}
```

Then read back the same User ID and confirm `enabled` is `false`. Also handle profile or provider checks according to the actual behavior of the version in use.

If the procedure requires ending the user's sessions, Keycloak provides an administrative operation of the form:

```http
POST /admin/realms/workforce-lab/users/<user-id>/logout HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-access-token>
```

The impact on applications depends on the associated sessions and configured logout mechanisms. Check clients with backchannel logout, application-specific sessions, and any offline sessions or tokens if present in the architecture.

### 10.3. Disabling Does Not Guarantee APIs Immediately Reject Old Tokens

An API performing local JWT verification may continue accepting a valid access token if it has no mechanism to receive or query account suspension status.

```mermaid
flowchart TB
    Disable[Disable user in Keycloak]
    NewLogin[Login or token issuance per Keycloak status checks]
    Existing[Already-issued access token]
    LocalAPI[API performing local JWT verification]
    Policy[Lifetime and revocation mechanism enforced by the API]
    Disable --> NewLogin
    Existing --> LocalAPI
    Policy --> LocalAPI
```

Therefore, a requirement like "block all access within two minutes" needs explicit design: token lifetimes, status check mechanisms, introspection caching if used, and policies at the resource level. Do not rely solely on a status toggle in the UI.

Refresh, introspection, and other flows must also be verified against the actual configuration. Do not assume all paths observe the change at the same time.

## 11. Re-enabling an Account Requires Checking Conditions

A user can be re-enabled through an authorized procedure, but you must know why they were previously disabled. An account suspended due to offboarding differs from a lab user turned off for testing.

When restoring usability:

- Verify the owner and justification for reactivation.
- Check whether credentials need to be rotated or revoked.
- Verify whether groups, roles, and indirect permissions are still appropriate.
- Synchronize external federated source status if applicable.
- Test a fresh login and confirm the exact access scope.

Re-enabling `enabled` does not restore all old sessions as they were, nor does it guarantee previously held permissions remain appropriate for current duties.

## 12. Handling Errors and Retries

| Situation | Resolution |
| --- | --- |
| `401` from Admin API | Check administrative credential or token and its validity |
| `403` | Check permission scope, realm, and administrative boundaries |
| User not found | Check realm, ID, visibility permissions, and concurrent changes |
| Conflict during create or update | Cross-check identifiers and data constraints; do not switch to another user |
| Attribute rejected | Check user profile, validation, and authoritative source |
| Timeout during user creation | Check actual outcome before recreating to avoid duplicates |
| Data reverts to old value after update | Check external source sync or another overwriting job |

A timeout does not prove the server failed to execute the operation. Automation should reconcile against the source identifier and User ID before retrying.

For multi-user jobs, report per-object success, failure, or reconciliation needed. Do not mark an entire batch successful simply because the last request did not error.

## 13. Logging and Protecting Personal Data

Admin events and observability systems can help identify who created, edited, or suspended an account. Configure event recording appropriately; do not assume all events are automatically stored for the desired retention period.

Useful information includes:

```text
Acting principal or tool
Target realm and User ID
Operation type
Timestamp
Outcome and correlation/trace ID
Business reason if required by governance
```

Do not log passwords, admin tokens, cookies, or full profile data unnecessarily. If storing detailed representations for investigation, evaluate access permissions, retention periods, and the personal data contained within.

Reports exporting user lists are also data that must be protected. Permission to read many accounts can be sensitive even when modification is not allowed.

## 14. Lab Exercise and Completion Criteria

On the lab realm:

1. Create `learner01` and record the User ID.
2. Read the user back by ID and by exact search.
3. Update the display name within allowed fields.
4. Read back to confirm the right user was updated and related data was not unintentionally altered.
5. Complete credential setup and test a login.
6. Disable the user and verify the status.
7. Test a new login, refresh, and API call per the existing architecture.
8. Handle sessions if the revocation goal requires it.
9. Re-enable only if that is a planned lab step, then verify current permissions.

| Item | Evidence of Completion |
| --- | --- |
| Creation | Valid User ID and accurate data in the lab realm |
| Search | Matched the right target and handled list results |
| Update | Read back exact changes without mixing up principals |
| Credential | User completed the planned authentication flow |
| Disabling | Status persisted and new behavior restricted per policy |
| Sessions and tokens | Understood which paths stop immediately and which follow lifetimes or revocation mechanisms |
| Traceability | Captured necessary operational information without exposing secrets |

Effective user management begins with finding the right person in the right realm and right data source. When creation, updates, and disabling are executed as reconcilable steps, the identity lifecycle aligns with real application access behavior rather than merely reflecting the state of an administrative record.