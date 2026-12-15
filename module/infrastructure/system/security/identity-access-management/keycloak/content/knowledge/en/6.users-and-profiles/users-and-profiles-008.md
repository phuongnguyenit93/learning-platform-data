# Account Lifecycle from Registration to Deprovisioning

An account in Keycloak does not finish its administrative journey the moment a user logs in successfully for the first time. Over its lifetime, an account may be verified, granted permissions, updated, recovered for credentials, suspended, transferred across units, deprovisioned, and eventually deleted according to data retention policies.

Account lifecycle management means coordinating these transitions so that access rights always reflect the user's real-world state. Keycloak serves as the central identity and authentication hub, while applications, external identity providers, and business systems must still execute their respective responsibilities.

## 1. Goals and Scope

After this lesson, you will be able to:

- Design account stages and transition conditions.
- Choose an appropriate account creation path: self-registration, admin creation, import from another system, or login via an identity provider.
- Combine email verification, profile completion, credentials, MFA, roles, and groups for controlled account activation.
- Distinguish account disabling, session termination, permission revocation, and data deletion.
- Build recovery, offboarding, and automatable evidence-checking workflows.

Examples use Keycloak as an identity platform for diverse applications regardless of language or framework. The illustrative system comprises a `workforce` realm, a task management application, and an HR system supplying employee work status.

## 2. Business Lifecycle and Technical State Are Two Separate Layers

A business model may consist of the following stages:

| Business Stage | Meaning | Possible Technical Representation in Keycloak |
|---|---|---|
| Pending onboarding | Account request exists, not yet approved | User not yet created or created with `enabled=false` |
| Pending completion | Onboarded but missing mandatory steps | Required actions, incomplete profile, unverified email |
| Active | Eligible to log in and receive permissions | `enabled=true`, satisfies auth policies, holds appropriate permissions |
| Suspended | Access halted temporarily | `enabled=false`, associated sessions and permissions handled |
| Deprovisioned | Service relationship has ended | Disabled, permissions revoked, sessions ended, retention scheduled |
| Deleted | Deletion step executed per policy | Keycloak record deleted; external data handled separately |

This is an organization-designed model, not a built-in Keycloak enum. Keycloak provides attributes, credentials, required actions, roles, groups, sessions, and events to implement that model.

`enabled=true` only indicates the account is not disabled via this flag. It does not prove the email is verified, the profile is complete, MFA is enrolled, or the user is permitted to perform all business tasks.

Similarly, `emailVerified=true` only reflects email address verification under the active mechanism. It does not create proof of employment contracts, age, authority to represent an org, or access to a tenant.

### Components to Manage Independently

| Component | Question to Answer |
|---|---|
| Account identifier | Which account is this in which realm? |
| Profile | Which attributes have been provided, validated, and are editable? |
| Credentials | Does the user prove identity via password, OTP, passkey, or external provider? |
| Permissions | What can the user do in which applications and tenants? |
| Sessions | Which users or devices maintain active access sessions? |
| Business status | Is the service relationship still valid? |
| Retention data | Which data must be deleted, retained, or restricted after the account stops operating? |

Separating these questions avoids designing a single `status` field that every system interprets differently.

## 3. Design Invariants Before Opening Registration

A solid workflow needs conditions that hold true even if a sync step is delayed or retried.

Example for a workforce realm:

1. Accounts receive business roles only after HR confirms an active employment relationship.
2. Users who have not completed mandatory verification cannot be given paths that bypass it.
3. Every privileged role change must record the request source and acting person or service.
4. During offboarding, login-blocking states must apply before potentially long cleanup steps.
5. Re-running an offboarding job must never accidentally re-enable the account or restore permissions.
6. Never use email as an immutable key joining business data.

Applications should store stable identifier references, such as the issuer and subject pair received from OIDC under the agreed contract. Subjects must be interpreted within issuer scope; if pairwise subjects or custom mappers are deployed, verify actual linking rules. For administrative tasks, use the realm's exact user ID rather than inferring IDs from username or email.

Usernames and emails can change. An account deleted and recreated may share an email yet carry a new identifier. Automatically reconnecting old data and permissions solely because emails match can grant access to the wrong person.

## 4. Onboarding and Account Creation Stage

### 4.1. Self-Registration

Self-registration fits services where users are permitted to create their own identities. Before enabling it, determine:

- Which realm accepts registration and whether users may select a tenant.
- Which attributes are required, who can edit them, and which need separate verification.
- Password rules and required authentication methods.
- How automated signups, spam, and resource abuse are mitigated.
- Default permissions for new accounts.

Registration flows should start with minimal privileges. Default roles or groups may be assigned during user creation, so inspect the realm's default configuration before opening public registration.

Never let users enter attributes like `isAdmin=true`, `tenantOwner=true`, or `departmentApproved=true` and directly use those values to grant permissions. Self-asserted attributes and authoritatively confirmed attributes require distinct write permissions.

### 4.2. Administrators or Provisioning Services Creating Accounts

In enterprise systems, admins or provisioning services may create accounts once an HR record exists. A workflow may include:

1. Receiving a request containing an employee code and approved status.
2. Checking whether an account already exists via a managed correlation ID to avoid duplicates.
3. Creating the account in the right realm initially without sensitive business permissions.
4. Sending an invitation or credential setup request via an appropriate mechanism.
5. Completing verification and granting permissions only once all onboarding conditions pass.

Do not email fixed passwords shared across multiple people. If a temporary password is required, enforce a password change and protect the handover channel. Another option is sending an action email with an appropriate validity window after verifying email configuration and related flows.

### 4.3. Creation on Identity Provider Login

When identity brokering is configured, a user's first login from an external identity provider can result in creating or linking an account in Keycloak, depending on the configured flow.

What must be decided is not just "allow login or not," but also:

- Which attributes from the external provider are trusted.
- Whether verified-email assertions from that source are accepted.
- Who is permitted to link to an existing account.
- Which default permissions are granted after first login.
- If the user is locked or deleted at the source, how quickly internal systems must reflect the change.

Never auto-link accounts based solely on matching emails without proving account ownership and evaluating source trust. Mistakes here can turn onboarding into an account takeover vector.

### 4.4. Users from User Federation

For sources like an enterprise directory, distinguish users linked or imported into Keycloak from the master record in the directory. Read, write, sync, and delete behavior depend on the provider and its configuration mode.

Do not assume deleting a record in Keycloak always deletes the directory user, or that changes in the directory immediately terminate all issued sessions. Procedures must state which system is authoritative for each data type.

## 5. Completing Onboarding and Activation

### 5.1. Required Actions Are Steps to Complete

Required actions can ask users to verify email, change passwords, update profiles, or configure OTP, depending on enabled capabilities and deployment configuration.

For example, a new employee may need to:

- Confirm control of their work email address.
- Set a personal password or complete an organization-mandated login method.
- Fill in missing profile fields.
- Enroll MFA if required for their group.

Required actions do not replace business approval. Completing email verification does not automatically make someone an employee, administrator, or member of a claimed tenant.

Nor can you assume a required action applies uniformly across all authentication flows. If a system uses browser, broker, API, or separately enabled grant flows, verify that no path bypasses onboarding requirements.

### 5.2. Completing Profiles Under Write Permissions

User Profile configuration should capture at minimum:

| Attribute Category | Example | Write Source to Control |
|---|---|---|
| User-maintained info | Display name, UI language | User, within validation limits |
| Contact info needing verification | Email | User updates via verification workflow |
| Organizational info | Employee code, unit, employment status | HR service or authorized admin |
| Permission-affecting attributes | Approved tenant, admin scope | Authoritative authorization system |

Validation checks format and data constraints; it does not verify real-world accuracy. An employee code matching a regex may still not belong to the logged-in user.

When a user changes their email, assess impacts on verification status, notifications, account recovery, and applications using email for contact. Never let an email change implicitly transfer ownership of business data.

### 5.3. Granting Permissions Once Eligible

Groups can manage sets of users by unit or organizational role, with roles attached to groups to reduce repetitive work. For individual applications, client roles model application-scoped permissions; realm roles suit realm-wide concepts.

However, choosing realm roles vs. client roles does not solve authorization on its own. Determine:

- Who may assign and revoke roles.
- Which groups confer inherited roles.
- Which composite roles pull in additional roles.
- Which permissions apply only within a single tenant.
- How applications check a resource's tenant.

Do not infer access to all realm data simply from an account's presence in the realm. In multi-tenant systems, tokens represent one input; applications must still check user, tenant, and resource relationships.

## 6. Active Stage: Profile, Permission, and Login Method Changes

Active accounts need ongoing governance. Common changes include unit transfers, temporary assignments, email changes, adding MFA devices, or linking new identity providers.

### Unit Transfers or Role Changes

Suppose an employee moves from accounting to support:

1. Receive the change event from the authoritative source.
2. Recompute required permissions for the new state.
3. Revoke accounting permissions no longer appropriate, including direct and inherited rights.
4. Assign approved support permissions.
5. Handle sessions or require re-authentication depending on change sensitivity.
6. Verify applications apply the new permission state.

Do not simply "add the new group" while keeping all old groups. Privileges accumulate across job changes and become hard-to-detect excess permissions.

### Credential Changes

Allow users to manage passwords, OTPs, passkeys, or other credentials through appropriate UIs while protecting sensitive actions with sufficiently strong authentication policies.

Deleting a credential removes one way of proving identity. It does not mean the account is locked, as the user may have another credential or external provider login.

Similarly, unlinking an identity provider does not guarantee access is lost if the user still has a password or another link. Every procedure must account for all available login paths.

### Periodic Access Reviews

A useful review checks:

- Does the account still belong to a user or process with valid business need?
- Have privileged permissions been re-approved?
- Are direct permissions still needed where groups exist?
- Do long-inactive accounts need re-verification?
- Do users hold disallowed credentials or identity links?

Do not delete an account solely because a "last login" field lacks data. The system may not have collected full events, the user may use another flow, or stats retention may be shorter than the review window.

## 7. Account Recovery for Forgotten Passwords or Lost MFA

Account recovery is a high-sensitivity authentication flow: if made too easy, attackers can bypass all protections of normal login.

### Forgotten Password

Self-recovery flows typically need working email delivery, time-bound links, and messaging that avoids unnecessarily disclosing whether an email has an account.

Also check cases where users only authenticate via an external provider. Such accounts may have no local password; recovery guidance must direct them to the actual credential authority unless policy permits adding local login in Keycloak.

Resetting a password does not mean all already-issued access tokens immediately lose validity across all applications. If credential compromise is suspected, combine resets with session termination and appropriate revocation measures.

### Lost MFA Device

A support workflow can include:

1. Receiving the request through an organization-accepted channel.
2. Verifying identity with evidence strong enough for the account's privilege level.
3. Recording the handler, reason, and verification method while avoiding storing unneeded secrets.
4. Deleting or disabling the lost credential per policy.
5. Requiring re-enrollment of MFA on the next login.
6. Handling active sessions if device or account compromise is possible.
7. Notifying of the change via an independent channel if the organization supports one.

Do not treat knowing a date of birth, department name, or email address as strong enough proof for admin accounts. Such data may be public or leaked elsewhere.

## 8. Account Suspension and Brute-Force Lockouts

Distinguish two situations:

| Situation | Purpose | Primary Handling |
|---|---|---|
| Brute-force lockout | Limit abuse of login flows | Investigate cause, inspect protection settings, and define unlock conditions |
| Administrative suspension | Halt usability due to business decision or incident | Disable account, handle sessions, and coordinate with apps |

Brute-force protection does not replace offboarding. Toggling `enabled` also does not replace investigating anomalous logins, rotating compromised credentials, or blocking attack sources.

For suspended accounts, record the reason and reactivation conditions in an appropriately access-controlled governance system. Do not put sensitive reasons into claims broadcast to every application.

Re-enabling an account is an explicit approval step. Before setting `enabled=true`, confirm old permissions remain suitable, credentials are safe, and no other offboarding process is underway.

## 9. Deprovisioning: Blocking New Logins and Handling Existing Access

Deprovisioning typically arises when an employee leaves, a customer terminates service, a member exits a tenant, or an account is confirmed compromised.

A practical sequence is:

1. Confirm exact account, realm, tenant, and effective revocation time.
2. Record the offboarding task in the orchestrator so stale events do not reopen the account.
3. Disable the account to block new logins under that account.
4. Terminate Keycloak sessions and handle remaining valid access paths.
5. Revoke roles, group memberships, or application permissions per offboarding scope.
6. Coordinate locking at external identity sources when authoritative.
7. Transfer ownership of business data and revoke external secrets outside Keycloak.
8. Verify results across critical apps and store completion evidence.

### 9.1. Operations Are Not Equivalent

| Operation | Primary Effect | Do Not Assume |
|---|---|---|
| Set `enabled=false` | Disables account in Keycloak | All apps immediately reject previously issued tokens |
| Terminate Keycloak sessions | Ends sessions and session continuation per mechanism | All app-managed local sessions have ended |
| Revoke roles or remove from groups | Changes granted permissions | Old tokens automatically update role claims |
| Delete credential | Removes one auth method | Account has no other login paths |
| Delete user | Deletes account record in Keycloak per source mechanism | Business data, backups, and external source accounts are deleted |

Access tokens may be validated locally by an API using signature and expiration. If the API does not check revocation or session status at use time, unexpired tokens can still be accepted after the account is disabled.

Therefore, offboarding completion SLAs must be designed upfront: access token lifetimes, verification methods, refresh policies, app session handling, and client logout support all affect real revocation latency.

For OIDC or SAML, test logout configuration and notification receipt on each application. A logout setting existing in Keycloak does not prove every application implements it properly.

### 9.2. Offline Sessions and External Secrets

If deployments allow offline access, inventory and revoke offline sessions or offline tokens per the active version and configuration. Do not assume all long-lived sessions expire simply because the user closed their browser.

Additionally, a user may hold app-issued API keys, SSH keys, third-party tool tokens, or external provider credentials. These secrets must be managed in their respective systems; deleting the Keycloak user does not automatically revoke them.

## 10. Example Deprovisioning Calls via Admin REST API

The example below illustrates two separate admin actions on an account in the `workforce` realm: disabling the account and requesting session termination for that account.

Assume:

- `KC_URL` is the deployed Keycloak base URL, including context path if any.
- `ADMIN_TOKEN` is a short-lived management token issued via an appropriate mechanism.
- `USER_ID` has been reconciled against authoritative identity data.
- The calling service holds least-privilege management rights scoped to this realm.

```bash
export KC_URL="https://sso.example.internal"
export REALM="workforce"
export USER_ID="<verified-user-id>"

# 1. Disable the account.
curl --fail-with-body --silent --show-error \
  --request PUT \
  --header "Authorization: Bearer ${ADMIN_TOKEN}" \
  --header "Content-Type: application/json" \
  --data '{"enabled":false}' \
  "${KC_URL}/admin/realms/${REALM}/users/${USER_ID}"

# 2. Terminate the user's sessions in Keycloak.
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer ${ADMIN_TOKEN}" \
  "${KC_URL}/admin/realms/${REALM}/users/${USER_ID}/logout"
```

This is illustrative shell syntax; placeholders must be replaced with real values. Never commit admin tokens to repositories, shared command logs, or support tickets.

Automated tasks must check the outcome of each command rather than blindly running the next step after a failure. After updating, read back the user representation to verify `enabled=false`, then verify sessions and application access results per the operations plan.

HTTP success on those two calls only proves the admin actions were accepted. It does not prove all old access tokens, offline access, or application sessions are invalidated. Those paths require separate verification.

Do not use a platform-wide superuser account for a service that only needs to onboard and offboard users within a narrow scope. Lifecycle service permissions should be reviewed, rotated, and monitored like any other privileged account.

## 11. Account Deletion and Post-Offboarding Data Handling

Deletion typically follows offboarding rather than replacing the entire offboarding workflow.

Before deleting, determine:

- Does the account own projects, documents, tasks, or assets needing transfer?
- Do retention obligations or processing restrictions apply?
- Which data lives in Keycloak versus applications, event stores, support tools, or backups?
- Should a minimal reference be kept to reconcile past activity, and who may access it?
- Might federation or an identity provider recreate the account on the next login or sync?

Retention policies must reflect organizational context and actual obligations. Do not impose a single uniform retention period on every data type simply because they relate to one user.

Deleting a user can prevent apps from querying the former principal's display name or email. Applications should design historical record rendering upfront rather than letting business transactions depend entirely on the Keycloak account still existing.

A new account with the same email must not automatically inherit old permissions and data. If restoring business relationships is genuinely required, run an explicit linking workflow with ownership verification.

## 12. Lifecycle Automation and Partial Failure Handling

Real-world workflows span multiple systems, so the entire process cannot be treated as a single database transaction.

For instance, Keycloak disables the user while an app fails to revoke an API key due to service downtime. Accurate status must reflect "partially blocked, pending steps remaining" while retrying missing steps.

### Sample Orchestration Record

```json
{
  "requestId": "offboarding-2026-0417",
  "realm": "workforce",
  "userId": "<verified-user-id>",
  "reasonCode": "EMPLOYMENT_ENDED",
  "requestedAt": "2026-11-30T08:00:00Z",
  "steps": {
    "accountDisabled": "DONE",
    "keycloakSessionsEnded": "DONE",
    "applicationAccessRevoked": "RETRY_PENDING",
    "ownershipTransferred": "PENDING"
  }
}
```

This is illustrative orchestrator data, not a standard Keycloak representation. Do not store detailed termination reasons or personal evidence in the record when a reason code suffices.

### Principles to Apply

- **Idempotency:** re-running a request with the same ID must not create duplicate accounts or restore revoked permissions.
- **State reconciliation:** after issuing commands, read back or verify actual results rather than trusting queue status alone.
- **Fail closed on access:** if data transfer fails, never re-enable the account just to roll the process back.
- **Ordering control:** an older "employee active" event must never overwrite a newer offboarding event.
- **Manual escalation path:** persistent failures must create actionable tasks for the right owner, showing completed scope.
- **Periodic reconciliation:** detect accounts still active when business sources show terminated, or vice versa.

In high-availability Keycloak clusters, admin calls can also time out even when parts of the operation succeeded. Orchestrators must reconcile outcomes before retrying, especially during account creation or identity link changes.

## 13. Observability and Capturing Evidence

Keycloak provides user events and admin events for auditing depending on enabled settings. Configure event collection, retention, and export to match operational needs rather than assuming all activity is already logged completely.

Activities worth tracking include:

- User creation, email verification, and onboarding completion.
- Anomalous login failures and credential recovery.
- Credential or identity provider link changes.
- Role assignments/revocations and group changes.
- Account disabling, re-enabling, and deletion.
- Configuration changes affecting registration, authentication, or recovery flows.

Do not enable logging of all sensitive contents just for debugging convenience. Tokens, passwords, OTPs, action links, and unneeded profile data should stay out of logs. When storing full representations in admin events, evaluate what gets logged and who has log access.

Completion evidence for an offboarding should answer: who requested it, for which exact person, effective timestamp, which systems blocked access, whether any step failed, and who owns remediation.

## 14. Full-Lifecycle Lab Scenario

Use a test realm and an application with clear authorization checks. Create two users: `employee-a` with standard permissions and `employee-b` with a privileged role.

| Step | Action | Outcome to Observe |
|---|---|---|
| 1 | Create `employee-a` with minimal rights and appropriate required actions | User has not yet passed onboarding checks |
| 2 | Complete verification and profile | Can proceed to log in per designed policy |
| 3 | Assign work group after approval | Application permits only authorized actions |
| 4 | Move user to another group and remove old rights | Compare old tokens vs. new tokens |
| 5 | Open login sessions on two browsers | Multiple sessions exist to inventory |
| 6 | Disable the account | New logins blocked; check existing access separately |
| 7 | End sessions and trigger app-side revocation | Measure actual time until all paths are blocked |
| 8 | Simulate API key revocation failure in one app | Workflow stays incomplete and retries the right step |
| 9 | Verify retention rules then delete test user | App still renders historical records properly |
| 10 | Create a new account with the same email as deleted user | Does not auto-inherit old permissions or data |

With `employee-b`, also practice the lost-MFA recovery workflow and verify support steps do not become an identity-verification bypass. If the system uses brokering, federation, offline access, or SAML, add corresponding branches to the test plan.

Do not measure success solely by the login button disappearing in the UI. Test real API calls, application sessions, and independent tokens or keys issued prior to offboarding.

## 15. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Treating self-registration as granting business permissions | Outsiders receive out-of-scope access | Separate identity creation from permission approval |
| Using email as a fixed ID | Email changes or reuse mislink accounts | Use stable identifiers within issuer scope and explicit linking rules |
| Letting users edit permission-affecting attributes | Self-escalation or tenant switching | Restrict write rights and check authoritative sources |
| Only adding permissions on job transfer | Permissions accumulate over time | Recompute required permission set and revoke old rights |
| Only setting `enabled=false` on offboarding | Tokens or app sessions may still work | Coordinate login blocking, session handling, and app revocation |
| Deleting immediately to finish everything | Broken data references; missed rights elsewhere | Run offboarding, ownership transfer, and retention policies |
| Assuming Keycloak delete always deletes federation source | State drift or account recreated | Verify sync direction and provider behavior |
| Support recovery relying on personal questions | Attackers can take over victim accounts | Verify proportional to privilege and log evidence |
| Stale sync jobs re-enabling accounts | Offboarding reversed | Enforce event versioning/ordering and reconciliation |

## 16. Self-Assessment Questions

1. Why are `enabled=true`, `emailVerified=true`, and holding a business role three distinct conditions?
2. How can realm default permissions affect a newly self-registered account?
3. When an employee transfers units, how do you uncover lingering permissions via groups or composite roles?
4. Why might an API keep accepting an access token after the account is disabled?
5. Where should an account that only logs in via an external provider recover credentials?
6. Why is recreating a user with the same email not restoring the same identity?
7. If Keycloak locking succeeds but API key revocation fails, how should the workflow store state and continue?
8. What evidence proves offboarding completed across critical applications?

A well-governed account lifecycle always maintains clear stage transition rules, authoritative data sources, and verification where permissions are enforced. Keycloak provides the central mechanisms for identity, authentication, and sessions; lifecycle completeness depends on how those mechanisms coordinate with applications and organizational workflows.