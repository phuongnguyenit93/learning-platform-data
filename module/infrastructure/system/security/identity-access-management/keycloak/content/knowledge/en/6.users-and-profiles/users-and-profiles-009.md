# Deleting Users and Handling Impacts on Sessions, Links, and Data

In a system using Keycloak as its centralized identity management platform, deleting a user affects multiple components: the realm profile, authentication credentials, SSO sessions, issued tokens, links to identity providers, and data owned by applications. Successfully deleting the user record is not enough to assert that the account has lost all access or that personal data has been fully processed.

This lesson belongs to the **Users and Profiles** chapter, focusing on designing and operating controlled deletion workflows in Keycloak. The principles apply to web apps, APIs, mobile apps, and systems using OIDC or SAML, regardless of programming language or application security framework.

## 1. Desired Outcomes of a Deletion

Before acting, answer four questions clearly:

1. **Which identity is being deleted?** Pin down exact environment, realm, tenant, and user ID.
2. **Which access must stop?** Distinguish new logins, token refreshes, unexpired access tokens, and application-local sessions.
3. **Which links must be removed?** Include links to IdPs, LDAP or other user sources, app accounts, and provisioning systems.
4. **Which data needs follow-up processing?** Separate Keycloak-managed profile data from business data, logs, backups, and analytics copies.

A workflow is complete only when evidence exists for each stated requirement. Urgency determines action order: compromised accounts need immediate access blocking, while normal account closures may require transferring assets before deletion.

## 2. Disabling, Logging Out, Unlinking, and Deleting Are Different Operations

| Operation | Primary Purpose | What Is Not Guaranteed by That Operation Alone |
|---|---|---|
| Mark user inactive | Prevent continued account use per admin state | All issued JWTs and app cookies immediately lose validity |
| Log out or revoke sessions | Terminate sessions within operation scope | Deleting profiles, business data, or covering all offline session types |
| Unlink IdP | Remove relation between realm account and external identity | Deleting the IdP account or preventing IdP recreation on next login |
| Remove role or group | Alter permissions or membership | Permissions inside old tokens changing immediately |
| Delete user | Remove account within affected user store scope | Deleting all traces in other systems |
| Delete or anonymize app data | Process app-owned profiles and data | Automatically ending Keycloak or external IdP sessions |

Do not use user deletion as a substitute for account lifecycle management. For an employee on leave or an account under investigation, disabling may fit better because it preserves relationships, history, and recoverability. For confirmed closure requests, deletion is one step in a broader workflow.

## 3. Identify the Exact Target Before Deleting

### 3.1. Lock Down Realm and User ID

An email address can appear in multiple realms. Usernames can change or be reused. Therefore, a deletion request must carry at least:

- Target environment, such as production or staging.
- Realm and tenant per deployment model.
- `user-id` used in the Admin REST API.
- Request ID and justification verifying requester identity.
- Source system if the account is linked or synchronized externally.

Searching by email helps locate candidates, yet results must be verified before acting. Never automatically delete the first element of a search list, and never bulk-delete based on fuzzy email matching.

### 3.2. Distinguish Administrative IDs from Protocol Identifiers

In OIDC, applications should identify principals by the **issuer and subject** pair—`iss` and `sub`—within the appropriate tenant context. Do not use email as the data ownership key. Do not assume `sub` always equals `user-id` in the Admin API: mappers or subject configuration can make the client-visible identifier differ from the admin ID.

For SAML, how apps identify users depends on issuer, `NameID`, format, and configured mapping policies. Inventory actual mappings rather than copying OIDC rules verbatim.

For example, a training application might store:

```text
internal_customer_id: customer-8421
identity_provider: company-sso
issuer: https://sso.example.com/realms/learning
subject: opaque-subject-value
keycloak_admin_user_id: 742c...9f12
```

During deletion, `keycloak_admin_user_id` drives administrative actions; `issuer` and `subject` locate the account link in the app. `internal_customer_id` lets courses, invoices, and assets be processed regardless of whether the login account still exists.

## 4. Local Users, Linked Users, and Federated Users

Deletion behavior depends on where identity ownership actually resides.

### 4.1. Local Users

For accounts managed by Keycloak's local user store, deleting the user removes the account and Keycloak-managed dependent data according to the storage mechanism in use. Role mappings, group memberships, credentials, and identity links cease to be usable relationships for that user.

This does not delete shared role, group, or client **definitions**. Removing a member from an organization does not delete the organization. Historical records written to logs or exported to analytics also need separate retention handling.

### 4.2. Linked Logins via IdP

Users signing in via Google, Microsoft Entra ID, or another IdP typically have a corresponding realm account linked to the external identity. Deleting the Keycloak account does not delete the upstream identity at the IdP.

If the next login is still allowed to auto-create accounts via the broker flow, that person may reappear with a fresh record. Decide explicitly:

- Close only the current account while allowing re-registration.
- Prevent recreation in that realm or tenant.
- Revoke access at the source system before handling the Keycloak account.

To prevent recreation, enforce policy at the authoritative point: HR source, IdP, provisioning system, account import rules, or tested login flows. Simply deleting a local link does not establish a durable login ban.

### 4.3. User Federation and LDAP

With User Federation, inspect the provider, storage mode, edit mode, synchronization, and deletion capabilities implemented by the provider. Do not infer that an Admin Console action touches only Keycloak's database, nor assume it will definitely delete the LDAP user.

Some configurations or providers may reject deletion, mutate the external source, or re-import the user during the next sync. Custom providers have their own behavior. Before rolling out a production workflow, test on an equivalent setup with a synthetic account and verify both source and Keycloak states.

| Check Question | Workflow Implication |
|---|---|
| Which source is the authoritative identity store? | Determines where account closure decisions must execute |
| Does the provider support deletion? | Avoids marking done when requests are rejected or partial |
| Is the user imported or synced periodically? | Controls risk of reappearing |
| Is auto-creation allowed on broker login? | Controls risk of recreation via IdP |
| Is there an external provisioning system? | Must update provisioning state to avoid re-issuance |

In this model, design the sequence with the identity source owner. Never automatically delete a shared corporate LDAP account used across other systems just because one application requested closure.

## 5. Impact on Sessions and Tokens

### 5.1. Multiple Independent Session Layers Exist

A user may simultaneously hold:

- An SSO session in Keycloak.
- Client sessions tied to application logins.
- Session cookies managed by the application itself.
- Refresh tokens or offline tokens stored on devices or backends.
- Sessions at an external IdP.
- Sessions at a SAML Service Provider.

Deleting a user stops the account from functioning as an existing identity in the realm. However, distributed systems also involve logout notifications, caches, and previously issued tokens. Verify every access layer rather than only checking the Admin Console user list.

### 5.2. Signed JWTs Do Not Mutate Automatically

Consider an API validating access tokens locally:

```text
Verify signature
→ verify issuer and audience
→ verify expiration
→ extract permissions from claims
→ handle request
```

This API may be unaware the user was deleted. An issued JWT retains its signature, claims, and expiration time. Deleting the record in Keycloak does not edit JWTs sitting in client memory.

Example:

```text
10:00:00  Keycloak issues access token expiring at 10:05:00
10:01:00  Admin deletes user
10:02:00  Client sends old access token to API
10:05:00  Token expires by timestamp
```

If the API validates JWTs locally without extra status checks, the request at 10:02 may still succeed. That is an inherent property of self-contained token verification.

Mitigations to shrink this window include:

- Sizing access token lifetimes to service sensitivity.
- Using online status checks or system-supported revocation for fast-reaction operations.
- Propagating account-closure events to apps and blocking closed identities at authorization enforcement points.
- Clearing app-local sessions and handling authorization decision caches.

If using introspection, verify behavior for your version, token type, and actual configuration. Caching introspection results also introduces latency. An API doing signature-only checks does not automatically benefit from introspection configured on a different service.

### 5.3. Refresh Tokens and Offline Tokens

Once an account is deleted, the system should not allow issuing new tokens for the old identity. Test previously issued refresh tokens and observe the actual outcome.

Offline sessions require separate verification whenever `offline_access` is permitted. Do not infer from an empty regular session list that no offline sessions remain. Nor should you assume a single logout call covers every token type across all versions and configs.

A thorough check includes:

1. Related sessions are processed per the session types used by the system.
2. Old refresh tokens cannot mint new tokens after deletion finishes.
3. Old offline tokens cannot mint new tokens after deletion finishes.
4. Applications do not keep using cached auth data to open fresh sessions.

### 5.4. Back-Channel Logout and SAML Logout

If applications support back-channel logout and are properly configured, they can receive notifications to end local sessions. This is a helpful part of the design, though you must test client receipt, endpoint reachability, message verification, and failure handling.

In SAML, Single Logout depends on party participation and configured bindings. Deleting a user does not guarantee every Service Provider session terminates immediately.

Do not treat deletion as a promise that external IdPs logged the user out. If policy demands upstream session termination, add a dedicated coordination step suited to that IdP's capabilities.

## 6. Which Links and Data Must Be Handled?

### 6.1. Responsibility Matrix

| Component | Typical Owner | What to Confirm |
|---|---|---|
| Profiles, credentials, and relations stored by Keycloak | IAM team | Account and dependent relations handled in store within proper scope |
| Shared roles, groups, and clients | IAM and app admins | Definitions remain valid; only closed user's links change |
| Identity at IdP or LDAP | Identity source admin team | Source state matches requirement; no unintended re-sync or re-provisioning |
| Customer profile, course progress, assets | Application team | Deleted, transferred, or anonymized per approved policy |
| Tokens, cookies, and local sessions | Applications and devices | Terminated or bounded from continued access |
| Events, logs, and analytics data | Operations and data teams | Appropriate retention periods and access controls applied |
| Backups and recovery snapshots | Storage ops team | Retention policy and process preventing accidental reactivation |

Table rows represent responsibilities to assign, not a guarantee Keycloak performs all of them automatically.

### 6.2. Do Not Blindly Cascade-Delete Business Data

A user may own courses, shared documents, or billing records. Blanket foreign-key cascade deletion can destroy assets that must be preserved or disrupt other users.

Before deleting, classify:

- **Private data to delete:** data with no remaining retention purpose under internal policy.
- **Data to transfer:** organizational resources currently owned by the closed account.
- **Data retained with restricted info:** business records or audit evidence kept under defined retention policies.
- **Aggregated data:** verify individuals cannot be re-identified before treating data as anonymized.

Replacing a name with `deleted-user` while leaving email, external identifiers, and linkable fields intact does not produce anonymized data.

### 6.3. Prevent Mislinking Data on Re-Registration

If the same email is used to register a new account, do not assume it is the previous person. New users must get fresh identity links and pass authenticated linking or recovery workflows if policy permits reclaiming data.

Dangerous example:

```text
Account A is deleted
→ email is reused for Account B
→ app looks up profile by email
→ B receives A's learning history and private documents
```

The fix is decoupling business entity IDs from emails and explicitly tracking identity link status. Re-registration must never restore ownership solely via matching email strings.

## 7. Controlled Deletion Workflow

### Step 1: Create Request and Check Preconditions

Verify target identity, authorized requester, realm/tenant scope, and data-handling goals. Check for special accounts such as admins, org owners, or service accounts.

For client service accounts, lifecycle and governance belong to the client itself. Do not sweep machine accounts into end-user deletion batches just because they show up in a query.

Record assets requiring transfer and participating systems. If legal holds or processing restrictions apply, follow decisions confirmed by responsible owners.

### Step 2: Prevent New Access

Set appropriate restriction states, update provisioning sources, and prevent sync or login flows from recreating the account. Inside applications, mark business accounts closed or pending deletion to curb new data creation.

During security incidents, access blocking and session revocation must execute immediately per incident response procedures; do not wait for every data cleanup task to finish.

### Step 3: Revoke Sessions and Handle Active Permissions

End sessions within needed scope, handle offline sessions if used, and broadcast account-closure notices to relevant apps. Evaluate the remaining window during which old access tokens might still be accepted.

Never rotate realm-wide signing keys just to handle a single user. That is a broad-impact change affecting every client and every user.

### Step 4: Transfer Ownership and Process Related Data

Run tasks needing the old identity key, such as locating resources and transferring ownership. Store minimal orchestration metadata before deleting the account so async jobs can still identify target data.

Do not cache passwords, tokens, or full profiles just for cleanup convenience. Orchestration data also needs access control and retention limits.

### Step 5: Delete the Target Account

Execute the operation under an admin identity with appropriate permissions. Record outcomes from Keycloak and from external sources if included in scope.

### Step 6: Verify and Finalize

Read back status, test old tokens per design, verify app sessions, and confirm downstream systems completed processing. Close the request only when criteria are met; if async steps remain pending, keep an in-progress status with actionable errors.

```mermaid
sequenceDiagram
    participant O as Lifecycle Orchestrator
    participant S as Identity Source
    participant K as Keycloak
    participant A as Applications
    O->>S: Close provisioning access if in scope
    O->>K: Restrict account and handle sessions
    O->>A: Close account, block access, transfer assets
    A-->>O: Confirm each task
    O->>K: Delete by confirmed realm and user-id
    K-->>O: Operation result
    O->>K: Verify post-deletion state
    O->>A: Verify data and session handling
    A-->>O: Results and pending items
```

The diagram illustrates responsibilities and reference ordering. For urgent incidents, prioritize blocking access; for federated sources, sequence steps according to tested provider behavior.

## 8. Execution via Admin Console and Admin REST API

### 8.1. Admin Console

Select the right realm, open the Users list, and inspect the target profile. Button names and placement vary across versions. Before confirming deletion, cross-check user ID and linked source info against the approved request.

Afterward, search again by identifier and verify related steps. A UI success toast only reflects the specific operation the UI just requested.

### 8.2. Admin REST API

The requests below illustrate API shape; replace placeholders with confirmed values. URLs must reflect actual host and context path. Realm names and user IDs must be properly URL-encoded in paths.

Read user before deletion:

```http
GET /admin/realms/{realm}/users/{user-id} HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Read user's regular sessions when inventorying:

```http
GET /admin/realms/{realm}/users/{user-id}/sessions HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Log out sessions per endpoint capabilities and active configuration:

```http
POST /admin/realms/{realm}/users/{user-id}/logout HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
```

Delete user:

```http
DELETE /admin/realms/{realm}/users/{user-id} HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
```

Successful deletion typically returns `204 No Content`. Next, read back the same identifier to confirm absence. `401` or `403` indicates authentication or authorization errors; never interpret them as proof the account was deleted. On `404`, distinguish an absent account from calling the wrong realm, path, or target ID.

If DELETE times out, the outcome is unknown: the server may have deleted the user while the response was lost. Read back the exact target before retrying and update the orchestration ledger. Retries must stay bound to the confirmed user ID—never search again by email and delete a newly created account by mistake.

Language-agnostic orchestration logic example:

```text
request = loadDeletionRequest(requestId)
assert request.targetRealm is approved
assert request.targetUserId is fixed

user = readUser(request.targetRealm, request.targetUserId)
if user exists:
    verifyExpectedIdentity(user, request)
    verifySourcePolicy(user, request)
    restrictAccessAndProcessSessions(request)
    processApplicationDependencies(request)
    deleteUser(request.targetRealm, request.targetUserId)

verifyUserAbsent(request.targetRealm, request.targetUserId)
verifyNoUnexpectedReprovisioning(request)
verifyApplicationTasks(request)
recordOutcome(request)
```

This is not an atomic transaction across Keycloak and applications. Between checking and deleting, concurrent modifications can occur; orchestrators need appropriate business locks or processing states. Do not assume the delete API offers optimistic concurrency checks just because the app read the profile earlier.

Admin identities used for automation require least privilege under the active admin permission model. Never use end-user tokens in place of admin rights, and never log management tokens in job output.

## 9. Asynchronous Orchestration and Partial Failure Handling

A deletion can span multiple services, so persist progress durably. Example:

```text
REQUESTED
→ ACCESS_RESTRICTED
→ DEPENDENCIES_PROCESSED
→ IDENTITY_DELETED
→ DATA_PROCESSING
→ COMPLETED
```

Each step may fail and be retried. Do not mark `COMPLETED` upon receiving `204` if application data processing still remains.

When emitting events, payloads should include `event_id`, request ID, timestamp, tenant scope, and correlation identifiers. Include personal data only when strictly necessary. Consumers must deduplicate and track progress so redelivered messages do not transfer assets or delete data twice erroneously.

Admin events and event listeners provide management signals, yet do not replace durable queues, retries, and acknowledgments from every application. If using an outbox in the orchestrator, the outbox guarantees consistency only within that service's database transaction; it does not put Keycloak deletion into the same database transaction.

| Incident | Resolution |
|---|---|
| Keycloak deletion succeeded, app failed | Keep workflow pending, retry using old ID, never recreate account to recover |
| Apps transferred assets, Keycloak deletion failed | Keep restricting access, diagnose provider or permission error, retry safely |
| Logout notice missed an app | Use that app's blocking or session cleanup mechanism; monitor latency |
| Sync recreated the user | Fix policy at source or provisioner; handle new account via separate workflow |
| Data job received event twice | Consumer recognizes event ID or processed state and returns stable result |

## 10. Operating in High-Availability Clusters

In a Keycloak cluster, deletion verification must traverse the actual load balancer and caching layers. Avoid concluding from a single node while applications hit other nodes or caches.

Monitor:

- Admin operation failures and federated provider errors.
- Notification delivery latency and app acknowledgments.
- Tokens still being refreshed after completion time.
- Unexpected account recreation via brokering or sync.
- Pending deletion request counts and failure reasons.

Never edit Keycloak database tables directly for "fast deletion." Doing so bypasses provider logic, foreign relationships, caches, and events. Use supported admin UIs or APIs and rate-limit bulk runs.

Account deletion is also not an undoable action. Creating a new user with the same username generally yields a new identity. Restoring an entire database just to recover one account can roll back other users' data and permissions. Backup/restore procedures must reconcile deletion requests logged after the backup timestamp.

## 11. Complete Example: Closing a Learner Account

A learner requests account closure in the `learning` realm. They hold a web session, a mobile app storing a refresh token, an external IdP login link, and a course eligible for transfer to their organization.

An appropriate workflow may be:

1. Verify the request and map the business account to realm, admin ID, and protocol identifier.
2. Mark the app account closed; block creation of new data.
3. Restrict the account and handle Keycloak sessions; instruct web and mobile apps to terminate local sessions per deployment capabilities.
4. Transfer the course to the organizational owner, deleting private data and retaining records per defined policy.
5. Delete the Keycloak account; confirm whether the external IdP account falls outside or inside scope per recorded decision.
6. Ensure subsequent IdP logins do not recreate the account if policy prohibits re-registration.
7. Test old refresh tokens and check APIs with old access tokens against defined revocation criteria.
8. Close the request only once applications confirm processing and verification evidence exists.

If the request only closes the learning-platform account, deleting the corporate IdP account exceeds scope. If immediate access cutoff is mandatory, an API still accepting old access tokens for several minutes must be addressed via designed revocation or status-check mechanisms—not merely noting that the Keycloak profile is gone.

## 12. Verification Criteria and Practice

A deletion meets requirements when you can prove:

- The right identity and right scope were processed.
- The account no longer exists in the target store and is not unexpectedly reprovisioned.
- Login, refresh, and offline token capabilities match desired outcomes.
- The window during which old tokens may still work is bounded and meets system requirements.
- App-local sessions are handled per chosen policy.
- Business assets and data were transferred, deleted, or retained per each system's responsibility.
- Admin and async workflow evidence suffices for debugging without retaining excessive personal info.

Practice using a test realm and a user with no real data. Log in on two clients, retain an access token and refresh token for controlled testing, then run the deletion workflow. Separately observe behavior in Keycloak, in an API doing local JWT verification, and in an app maintaining its own cookies. If the system uses federation or offline access, include those scenarios as well.

The key takeaway is distinguishing three outcomes: **the account is deleted**, **access has stopped as required**, and **related data has been processed**. A complete IAM design clarifies all three and supplies evidence for each.