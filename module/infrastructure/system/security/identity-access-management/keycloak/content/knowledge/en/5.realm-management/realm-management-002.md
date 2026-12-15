# Creating, Configuring, Disabling, and Deleting a Realm

A realm is an identity management scope in Keycloak. It groups users, clients, roles, groups, authentication policies, and related configurations. A realm-level change can simultaneously affect many applications; therefore, realm management operations must be understood in terms of both stored configuration and the behavior users actually experience.

This lesson belongs to the **Realm Management** chapter, walking through the lifecycle from creation to modification, suspension, and deletion. Examples use a dedicated realm `acme-lifecycle-lab` and apply to identity systems serving OIDC/SAML applications on any platform.

## 1. Objectives and Scope

After this lesson, learners can:

- Create a realm with an intentional name and initial state.
- Distinguish realm name, display name, and internal ID.
- Modify configuration via the Admin Console or Admin REST API and read it back to confirm.
- Understand the impact and limits of setting `enabled=false`.
- Preserve a usable administrative path to re-enable the realm.
- Prepare for realm deletion based on dependencies, data retention needs, and recoverability.
- Distinguish deleting a realm from logout, token revocation, or infrastructure cleanup.

Hands-on exercises require a dedicated environment and appropriate permissions. Do not practice disabling or deleting `master`, production realms, or shared realms just to observe the result.

## 2. Lifecycle Model

Operations can be organized along the following lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Preparing
    Preparing --> Active: Create and enable after preparation
    Active --> Active: Verified configuration change
    Active --> Disabled: enabled=false
    Disabled --> Active: enabled=true and verified
    Disabled --> PendingDeletion: Decommission review
    PendingDeletion --> Disabled: Deletion criteria not met
    PendingDeletion --> Deleted: Confirmed realm deletion
    Deleted --> [*]
```

`Preparing` and `PendingDeletion` are workflow states defined by the operations team, not default Keycloak enum values. The enabled/disabled states are represented by the `enabled` attribute; deletion is a resource removal operation.

| Action | Does the realm still exist? | Are configuration and data preserved? | Goal |
|---|---|---|---|
| Change configuration | Yes | Yes, with saved changes | Adjust behavior |
| Disable | Yes | Not a data deletion operation | Temporarily suspend usability via realm mechanism |
| Re-enable | Yes | Reuses preserved state | Restore operation after verification |
| Delete | That realm resource no longer exists | Scoped data is removed on the target system | End the realm lifecycle |

Do not use realm deletion as a maintenance toggle. If a temporary pause is needed, choose an appropriate measure with a clear rollback path.

## 3. Three Types of Identifiers to Distinguish

Consider a simplified realm representation:

```json
{
  "id": "illustrative-realm-id",
  "realm": "acme-lifecycle-lab",
  "displayName": "Acme Lifecycle Lab",
  "enabled": true
}
```

| Value | Role | Implications to Know |
|---|---|---|
| `realm` | Realm name | Typically appears in protocol paths and the Admin REST API |
| `displayName` | Display name | For UI presentation, not an alternate routing key |
| `id` | Internal identifier | Helps match the exact object, especially if recreated |

With the base URL `https://sso.example.com`, the realm above has the expected OIDC issuer:

```text
https://sso.example.com/realms/acme-lifecycle-lab
```

Changing the display name does not change the issuer. Changing the realm name can alter paths and integration contracts, so do not treat it as an equivalent cosmetic change.

The `{realm}` path parameters in the Admin REST API use the **realm name**, not the internal ID. [Admin REST API Reference](https://www.keycloak.org/docs-api/latest/rest-api/).

### 3.1. Choosing Names to Minimize Changes

Choose stable names with clear conventions, such as lowercase letters, numbers, and hyphens following internal standards. Avoid embedding deployment dates or physical machine names in long-lived realms if those values will change frequently.

Also separate environments using hostnames and appropriate management processes. A realm named `acme` in staging and a realm `acme` in production are not the same resource just because their names match.

### 3.2. Recreating with the Same Name Does Not Restore Old Identities

After deleting and recreating `acme-lifecycle-lab`, the URL may look the same as before, but the new realm can have a different ID, signing keys, user IDs, and configuration. Applications holding user links or key caches will not automatically treat this as a valid replacement for all prior state.

Do not use "same name" as proof that identity data has been restored.

## 4. Pre-Operation Preparation

Document four pieces of information for every change:

```text
Target server/environment
Observed realm name and ID
Acting principal and required permissions
Expected outcome and verification method
```

For disabling or deleting, add:

- Clients and applications depending on the realm.
- The administrative path to use once the realm can no longer log in as before.
- Data that must be retained, storage location, and retention duration.
- Automation sources that might overwrite or recreate the realm.
- The corresponding rollback or recovery plan.

The list of realms visible to an account may be filtered by permissions. Do not conclude a realm does not exist on the server simply because it does not appear in the menu of a restricted account.

The administrative token must still be valid and authorized to perform the specific action. Read permission on a realm does not prove permission to modify or delete it.

## 5. Creating a Realm via the Admin Console

In the lab environment:

1. Log into the Admin Console with an account authorized to create realms.
2. Confirm the correct hostname and environment.
3. Use the create realm function.
4. Enter the name `acme-lifecycle-lab` and choose the planned initial state.
5. Create it and check the currently selected realm context.
6. Open general settings to read back the realm name, display name, and status.

Keycloak provides realm creation and switching in the Admin Console; visibility and management permissions depend on the account. [Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/).

### 5.1. Creation Does Not Mean Ready for Applications

A new realm still needs preparation for its intended use, such as:

- Valid clients and callbacks.
- User, group, and role models.
- Login, credential, and MFA policies.
- Federated identity sources, if any.
- Email configuration and account actions, if used.
- Session/token lifespans and events to monitor.

Do not point real applications at a new realm just because discovery returns JSON. Discovery is a protocol configuration check, not a substitute for testing application flows.

### 5.2. Preparing While Disabled

Under an appropriate workflow, a realm can be created in a disabled state for preparation and enabled at an agreed time. Verify that the administrative path remains usable from an authorized principal and define post-enable tests beforehand.

Do not use the disabled state to indefinitely store secrets or data that no longer serve a purpose; disabling does not replace a data lifecycle policy.

## 6. Creating a Realm via the Admin REST API

The following requests illustrate the API contract. Token placeholders are not usable credentials; never place real tokens in documentation or shared logs.

Example of creating a lab realm in a disabled state:

```http
POST /admin/realms HTTP/1.1
Host: sso-lab.example.com
Authorization: Bearer <privileged-admin-token>
Content-Type: application/json

{
  "realm": "acme-lifecycle-lab",
  "displayName": "Acme Lifecycle Lab",
  "enabled": false,
  "registrationAllowed": false
}
```

`POST /admin/realms` accepts a realm representation to create/import; the realm name must be unique. Success is typically indicated by `201`; a duplicate name may return `409`. Consult the documentation for the running version to verify all conditions and responses. [Create Realm API](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

Then read it back:

```http
GET /admin/realms/acme-lifecycle-lab HTTP/1.1
Host: sso-lab.example.com
Authorization: Bearer <privileged-admin-token>
Accept: application/json
```

Record only the necessary subset of fields, and do not dump all data publicly. The ID read at this step is useful for verification before later disabling or deleting.

### 6.1. Handling Interrupted Requests

If the tool times out after a create request, do not immediately resend and conclude `409` is a total failure. The first request may have created the realm while the response failed to reach the client.

Read back the exact realm on the exact server, and cross-check configuration and change logs if available. Do not proceed to modify or delete a realm with a matching name without confirming it belongs to this operation.

## 7. Making Scoped Configuration Changes

In the Admin Console, select the right realm and open the configuration group to change. Tab names and control locations may vary across versions; follow the semantic meaning of settings rather than screenshots alone.

Common changes:

| Group | Example | Impact to Assess |
|---|---|---|
| General UI | Display name | Displayed on screens that use that value |
| Account policies | Registration, password reset, email verification | User journeys and email requirements |
| Authentication | Flows, methods, and MFA | Who can log in and which steps are required |
| Sessions/tokens | Lifespans and related policies | Access lifecycle and user experience |
| Integrations | SMTP, providers, and user sources | External realm dependencies |
| Protocols/published URLs | Realm name or related URL settings | Issuer, endpoints, and action links |

Change only the parts necessary for the goal. Do not bundle changing the display name, disabling registration, and replacing the entire authentication flow into one small test if coordination is not needed.

### 7.1. Updating via API

Example of updating the display name and enabling the prepared realm:

```http
PUT /admin/realms/acme-lifecycle-lab HTTP/1.1
Host: sso-lab.example.com
Authorization: Bearer <privileged-admin-token>
Content-Type: application/json

{
  "displayName": "Acme Training Lab",
  "enabled": true,
  "registrationAllowed": false
}
```

Keycloak describes this endpoint as updating top-level realm information. Nested user, role, or client data inside the representation is not processed as a full update of those resources. [Update Realm API](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

Therefore, do not stuff a `users` or `clients` array into the request above and assume all resources were synchronized. Those resources have their own APIs and management lifecycles.

Likewise, do not infer from this Keycloak example that every `PUT` API in every system behaves identically with a partial body. When building tooling, follow the exact contract and field structure supported by the target version.

### 7.2. Reading Before and After Changes

A verifiable cycle:

```text
Read current state
→ select subset of fields to change
→ send update
→ read back those fields
→ verify related behavior
→ record results
```

Do not resubmit an entire old configuration snapshot just to change one small field. If someone else modified settings in the meantime, the tool could overwrite them unintentionally. Coordinate changes, diff before applying, and restrict writers appropriately.

Do not assume the API has concurrency locks or ETags protecting every update. Rely only on mechanisms documented and verified in your environment.

### 7.3. Saved Configuration and Correct Behavior Are Two Layers

After enabling the realm, `GET` returning `enabled=true` only confirms stored configuration state. To conclude clients work, a test client login round-trip is still required.

Similarly, changing a token lifespan does not retroactively modify previously issued token strings. When assessing impact, distinguish existing state from objects created after the change.

## 8. Treat Realm Name Changes as Integration Changes

If the goal is only to change the text shown on the login page, prefer updating the display name. Changing the realm name can impact:

- The OIDC issuer and discovery URL.
- Authorization, token, UserInfo, and JWKS endpoints.
- SAML integration metadata and identifiers as configured.
- Broker callbacks containing the realm name.
- Action links or URLs sent to users.
- Application configurations, admin scripts, and path-based network policies.

Do not assume Keycloak creates a permanent URL alias for the old name. Do not disable issuer validation in applications just to make the new name "work".

A name change requires an integration inventory, cutover schedule, and corresponding verification. In many systems, a planned migration to a new realm may be an option worth evaluating; do not decide solely based on the name field being editable in the UI.

## 9. Disabling a Realm

### 9.1. Purpose and Scope

Setting `enabled=false` stops a realm from being usable under Keycloak's status checks while preserving resources for management or re-enabling. This is a realm-wide change that can affect multiple clients simultaneously.

Other actions must be distinguished:

```text
Disable one user    → targets a single account
Disable one client  → targets a single integration
Disable whole realm → targets a broader identity scope
Stop server         → affects realms on the corresponding instance or cluster
Delete realm        → terminates the resource rather than pausing it
```

If only one lab application needs to stop, disabling the entire realm may exceed the necessary scope.

### 9.2. Keeping an Administrative Path to Re-Enable

Before disabling, ensure an appropriate administrative principal remains accessible via an active context, such as a `master` account granted permissions for the target realm in your model.

Do not rely solely on an account that only logs in within the realm about to be disabled. An already-open console session is also not a reliable recovery plan if the token expires or re-authentication is required.

Test this administrative path in the lab before making impactful changes. Disabling `master` is outside the scope of this exercise.

### 9.3. Execution and Verification

In the realm settings, toggle Enabled to off and save via the supported UI. Via API, an illustrative request:

```http
PUT /admin/realms/acme-lifecycle-lab HTTP/1.1
Host: sso-lab.example.com
Authorization: Bearer <privileged-admin-token>
Content-Type: application/json

{
  "enabled": false
}
```

After reading back the status, test the appropriate lab journeys:

- A new login attempt via a test client.
- Using a previously existing browser session.
- Refresh token usage if the lab has a prepared test for it.
- Administrative access via the separately preserved path.

Record errors and actual behavior of the running version. Do not expect every endpoint to return the exact same status code or error page just because the realm is disabled.

### 9.4. Do Not Treat Disabling a Realm as Removing Tokens from All APIs

APIs may verify JWTs locally using cached keys without calling Keycloak on every request. Therefore, do not promise that toggling a realm on/off immediately invalidates every active access token everywhere.

If the goal is incident response or access termination, design session policies, credential revocation, resource server behavior, and necessary controls together. The `enabled` attribute is only one part of the desired outcome.

Disabling also does not delete personal data, logs, exports, or backups. Retained data must continue to have appropriate access controls and retention limits.

## 10. Re-Enabling a Realm

To re-enable, confirm the reason for suspension has been resolved, then set `enabled=true` using an active administrative principal.

Then verify:

1. Re-read configuration shows the enabled state.
2. Discovery and issuer still match the expected contract.
3. The test client logs in and receives appropriate tokens.
4. Related claims/permissions remain accurate.
5. Callbacks, IdPs, and critical action emails were not unexpectedly altered.
6. No recurring errors or unusual load spikes appear as clients reconnect.

Do not assume re-enabling restores all terminated sessions or tokens revoked by other operations. Those states have their own lifecycles.

## 11. Deleting a Realm: Pre-Command Preparation

Deleting a realm affects a large identity scope. Before executing, confirm:

| Item | Question |
|---|---|
| Target | Have the exact server, realm name, and ID been verified? |
| Ownership | Is the realm completely within scope authorized for termination? |
| Applications | Which clients still use this issuer or metadata? |
| Data | Are there users, credentials, or configurations that must be retained? |
| External sources | How are IdPs, user sources, application DBs, and SMTP involved? |
| Automation | Will imports, seeds, Operators, or GitOps recreate the realm? |
| Recovery | Is there an appropriate backup and has the restore process been tested? |
| Timing | Have dependent stakeholders been handled according to process? |

It is not mandatory to create a backup containing every secret for every lab using synthetic data. Choose data to retain based on purpose; backups also increase the number of artifacts that must be protected.

### 11.1. Export and Backup Are Not Identical

Configuration export is useful in supported workflows, but is not by default a complete recovery backup for all state. A backup plan must include relevant data and secrets according to the actual architecture.

If multiple realms share a database, restoring the entire database to an earlier point in time can affect realms that were not deleted. Plan isolated recovery or appropriate procedures rather than treating a full DB restore as a single-realm operation.

Inspect export contents before storing them in a repository or sharing them. JSON files may contain sensitive information depending on export method and options.

### 11.2. Disabling Before Deleting Is an Operational Strategy

A disabled phase can be used to verify dependencies before deletion. This is a process choice, not a technical prerequisite of every delete API.

A waiting period is only meaningful with observation and clear criteria: no valid clients still depend on it, data has been handled, and no unplanned recreation source exists. Waiting an arbitrary amount of time does not itself prove the realm is unused.

## 12. Executing Deletion and Verification

### 12.1. Via the Admin Console

1. Log in from a still-active administrative context.
2. Select the target lab realm.
3. Read back the name and ID if provided by the UI or workflow.
4. Use the version's realm deletion action.
5. Read the confirmation prompt and verify the exact target.
6. Afterward, return to the appropriate administrative context and verify the resource state.

Do not click confirm just because the display name looks familiar; use the hostname and realm name as primary verification facts.

### 12.2. Via API

The following example applies only to a lab realm confirmed eligible for deletion:

```http
DELETE /admin/realms/acme-lifecycle-lab HTTP/1.1
Host: sso-lab.example.com
Authorization: Bearer <privileged-admin-token>
```

The realm deletion endpoint uses the realm name, with success documented as `204`. [Delete Realm API](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

Before sending, re-read the target resource and compare the ID against the finalized impact list. If the realm name has already been deleted and recreated by someone else, do not proceed to delete a new resource simply because the name still matches.

### 12.3. Post-Deletion Checks

Verify using a principal with appropriate read permissions:

- The realm no longer appears when querying the target resource on the exact server.
- Old client flows can no longer perform new logins as before.
- Other realms or applications continue working.
- Import/seed/controller sources do not unexpectedly recreate the realm.
- Application data and external integrations are handled per separate decisions.
- Export files, logs, and backups have clear retention/deletion status.

Do not draw conclusions from a single `404`: the request could have hit the wrong server, wrong path, or had the resource masked by a proxy layer. Combine operation responses, authoritative queries, and exact deployment context.

Deleting a realm does not automatically delete business data in applications, real accounts in external IdPs, or every backup copy. Nor should it be assumed that APIs with cached keys will immediately stop accepting old tokens; handle this under access lifecycle policies.

## 13. Automating the Realm Lifecycle

A realm management tool should reconcile desired state rather than blindly sending a sequence of commands:

```text
If realm does not exist → create per approved configuration
If it already exists    → verify ownership and state
If differences exist    → update only managed fields
If disable requested    → preserve admin path and verify behavior
If delete requested     → verify resource identity and termination criteria
```

Do not automatically turn a `403` error into a request for system-wide permissions. Do not delete and recreate a realm when an update fails; that alters data and identities far beyond the goal of fixing configuration.

Key tool requirements:

- Explicit target configuration with safeguards against targeting production by mistake.
- Explicit allowlist of managed fields.
- Never print tokens or secrets when logging requests/responses.
- Handle timeouts by reading back state before retrying.
- Never overwrite concurrent changes with stale snapshots.
- Distinguish permission errors, not-found errors, and data errors.
- Record the acting principal along with verifiable results.

If resources are managed declaratively, manual Console actions should be reflected back into the corresponding management source to avoid being overwritten on the next sync.

## 14. Common Errors

| Symptom | What to Check |
|---|---|
| Create realm returns `409` | A realm with that name already exists, or the prior request succeeded while the client timed out |
| Admin user cannot see the realm | Visibility permissions and target environment, not just the realm name |
| PUT succeeds but users/clients did not change | Are nested resources being sent to an endpoint that only updates realm-level fields? |
| Renamed realm causes apps to report wrong issuer | URL contract and client configuration were not migrated as planned |
| Disabled realm prevents Console login | Is the admin path located inside the disabled realm itself? |
| Business APIs still accept old tokens | Check local JWT validation, expiration, and API revocation policies |
| Re-enabled realm did not bring back old sessions | Sessions/tokens were handled separately, not solely via `enabled` |
| Deleted realm reappears | An import, seed, or declarative config source is recreating it |
| Recreated with same name but users differ | New identifiers and data are not the old realm's state |
| Restoring one realm lost changes in another | An entire shared DB was restored rather than an appropriate scope |

Read status codes in context. `401` usually points to caller authentication; `403` points to permissions; `404` requires checking target and path; data errors require checking the representation and version configuration. Do not apply a blanket rule to fix everything by loosening permissions.

## 15. Full Lifecycle Lab Exercise

Use a dedicated realm with synthetic data only:

1. Record the target server and administrative account used.
2. Create `acme-lifecycle-lab` in a disabled state with self-registration turned off.
3. Read back and record realm name, ID, display name, and enabled state.
4. Change the display name, enable the realm, and confirm by reading back.
5. If a test client is prepared, perform a login round-trip.
6. Compare the issuer before and after changing only the display name.
7. Verify an independent administrative path, then disable the lab realm.
8. Observe new logins and any session states prepared for testing.
9. Re-enable and verify the client journey.
10. Review data, dependencies, and recreation sources, then delete the dedicated realm when the lab ends.
11. Confirm the realm is gone and out-of-scope realms remain functional.

There is no need to rename the realm in this exercise to prove that it affects URLs. If you want to test renaming, create a separate integration test with clear callback/issuer scope and rollback plan.

Result log template:

```text
Environment/server:
Keycloak version:
Initial realm name and ID:
State at creation:
Modified configuration fields:
Issuer before/after display name change:
Test results while disabled:
Admin path used to re-enable:
Results after re-enabling:
Confirmed deletion criteria:
Deletion and verification results:
Retained data or copies:
```

Do not include admin tokens, client credentials, or real profile data in the report.

## 16. Self-Check Questions

1. For what purposes are realm name, display name, and internal ID used?
2. Why do changing display name and changing realm name have different integration impacts?
3. Does a `GET` realm returning data prove the caller can delete that realm?
4. Why does `PUT /admin/realms/{realm}` not replace user or client management APIs?
5. When disabling a realm, what administrative path must be prepared to re-enable it?
6. Why is disabling a realm insufficient to guarantee all JWTs across all APIs immediately become invalid?
7. What is missing when recreating a realm with the same name for it to be considered restoring the old realm?
8. What data outside Keycloak remains to be handled separately after deleting a realm?
9. Why can a full DB restore exceed the scope of restoring a single realm?

Realm lifecycle management combines configuration state, administrative permissions, and application contracts. Reading back data confirms saved changes; testing the actual journeys confirms those changes produce the expected behavior.