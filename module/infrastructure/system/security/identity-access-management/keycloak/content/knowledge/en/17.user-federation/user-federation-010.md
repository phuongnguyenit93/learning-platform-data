# Password Changes, Account Lockouts, and User Deletion from External Sources

When Keycloak links users from LDAP, Active Directory, or an external user store, the profile shown in Keycloak is not necessarily the owner of the password or account status. A "reset," "disable," or "delete" action can affect the external source, local data, login sessions, or only a subset of them.

To operate safely, answer three questions for every action: which system holds authority, where changes are written, and when applications actually stop accepting access. This lesson focuses on User federation, particularly LDAP/Active Directory, with principles applicable when evaluating other user storage providers. This is not the account administration workflow for Identity Providers connected via OIDC/SAML Identity Brokering.

## 1. Lifecycle Model: One User, Multiple States

Suppose an employee has:

- An authoritative account in LDAP.
- An imported user record linked to the provider in Keycloak.
- A password verified in LDAP, or local credentials if permitted by the model.
- An SSO session in Keycloak.
- Application sessions, refresh tokens, and access tokens held by clients.

These layers are not the same object and do not share an identical lifecycle.

```mermaid
flowchart LR
    S[(External User Source)] -->|Read, auth, or write per provider| K[Linked User in Keycloak]
    K --> P[SSO and Client Sessions]
    P --> T[Issued Tokens]
    T --> A[Applications and APIs]
    A --> L[Application Sessions or Data]
```

Locking an account at the source does not rewrite signed access tokens. Deleting a local record does not guarantee the LDAP account was deleted. Resetting a password in LDAP does not guarantee a separate local password was changed.

Therefore, lifecycle workflows must cover both identity data and active access capabilities.

## 2. Lock Authoritative Ownership Before Taking Action

A minimal ownership table:

| Component | Authoritative Source to Identify | Operational Questions |
|---|---|---|
| Password | LDAP, AD, or designated credential store | Where is it changed? Do local credentials exist? |
| Login-allowed status | External source, Keycloak, or rule-based combination | Where does disabling take effect across all login paths? |
| Federation link | Keycloak and source stable identifier | How is the account recognized after renames or OU moves? |
| Groups and roles | LDAP, Keycloak, or multiple sources | Does revoking access require multiple operations? |
| Sessions and tokens | Keycloak, clients, and applications | How do lifespans, revocation, and status checks work? |
| Business data | Applications | Does deleting an account mean deleting business data? |

For LDAP, edit mode is a critical input:

| Edit Mode | Implications for Write Path |
|---|---|
| `READ_ONLY` | Do not design flows relying on Keycloak writing changes back to LDAP |
| `WRITABLE` | Writes may succeed per provider capabilities, mappers, bind permissions, and source policies |
| `UNSYNCED` | Supported local edits do not sync back to LDAP; state may diverge from source |

This table does not claim every operation is supported in every mode. Changing passwords, writing status, or deleting objects also depends on specific provider capabilities. A custom provider may offer a different feature set than built-in LDAP.

## 3. Password Change and Password Reset Are Two Different Processes

### 3.1. User-Initiated Password Change

Password change flows usually start from an already signed-in user and may require re-authentication or proving the current password. For federated accounts, you must know the actual write target.

```text
User requests password change
→ Keycloak verifies request and permission to proceed
→ provider determines whether updates are supported
→ writes to the designated credential store
→ source enforces policies and returns result
```

If LDAP owns the password and the provider is read-only, do not offer a self-service flow that leads users to believe their corporate password was changed. Guide them to the organization-approved password portal or adjust the integration model if Keycloak must participate in writes.

### 3.2. Administrative or Recovery Password Reset

Resets typically do not rely on knowing the old password. They require a different verification and authorization mechanism: an authorized admin action or a recovery flow that verifies the requester.

Possible outcomes vary:

- A new password is written to LDAP.
- A local password is set in Keycloak in models that permit it.
- A required action forces a password change at the next login.
- An email containing an action link is sent to the user.
- The request is rejected because the provider lacks write support or the external source declines it.

Successfully sending an email or setting a required action does not prove the final write path is supported. Test the entire flow through to logging in with the new credential.

Sending recovery emails must follow admin scopes and recipient verification rules. Never grant enterprise password-reset ability merely because an administrator supports a small application.

## 4. Passwords with LDAP and Active Directory

### 4.1. Importing Users Does Not Import Passwords

In standard LDAP authentication models, Keycloak does not fetch user passwords the way it fetches profile attributes. It uses the provider's mechanism to validate credentials against the external source.

Thus, after importing users:

- Local full name or email records do not prove a local password exists.
- You cannot assume dropping LDAP connectivity lets accounts continue logging in with old passwords.
- Unlinking or migrating accounts requires a dedicated plan for credentials.

### 4.2. Writable Still Obeys Directory Permissions and Policies

Changing passwords via Keycloak can fail even with `WRITABLE` set, due to:

- The bind account lacking permission for that operation.
- The password failing source history, length, or complexity policies.
- The source distinguishing self-service password change rights from admin reset rights.
- The protocol or connection failing directory-required password transport protections.
- The account sitting in a state that disallows the intended operation.

With AD, password policies and mechanisms carry specific requirements. Do not treat passwords like ordinary LDAP text fields or build custom attribute writes to bypass the provider.

Credential transport channels must be protected by proper TLS and certificate verification. Never use disabling certificate verification as a permanent fix for password-change failures.

### 4.3. Unsynced Can Create Two Credential Stores

In an unsynced model allowing local passwords, Keycloak passwords can differ from LDAP passwords:

```text
Initially:
  Auth path uses LDAP per configuration.

After a supported local password is set:
  Keycloak holds a local credential.
  LDAP password is not changed by that local operation.
```

Verify which passwords are accepted in the running configuration, both before and after local credentials exist. Never rely on guesses about validation order or fallback behavior.

A classic operational risk is helpdesk resetting the LDAP password while the user still logs into Keycloak with a different local password. A worse risk occurs when offboarding only touches LDAP while a local authentication path stays active.

## 5. "Locking an Account" Can Mean Multiple Distinct States

| State | Goal | What to Distinguish |
|---|---|---|
| Disabled at external source | Block account usage per source policy | Does Keycloak read and enforce that status accurately? |
| Locked by external source after bad logins | Mitigate password guessing or react per source policy | Not necessarily the same mechanism as administrative disable |
| Disabled user in Keycloak | Block per Keycloak account status | Can mappers, syncs, or authoritative source interfere? |
| Temporary lockout from Keycloak brute-force protection | Throttle credential guessing at Keycloak | Does not automatically lock the LDAP account |
| Session revocation | Terminate or restrict continued session usage | Does not alter passwords or delete accounts |

A person can simultaneously be locked at the external source and restricted in Keycloak. Clearing a lock in one layer may not restore login in the other.

### 5.1. LDAP Has No Universal `enabled` Attribute Across All Directories

Do not assume every LDAP has an `enabled=true/false` field that Keycloak understands automatically. Status handling depends on directory type, schema, and mappers.

With AD, specialized mappers can bring certain account or password statuses from AD attributes into Keycloak. Verify exact supported features; disabled status, expired password, and lockout are not three names for the same flag.

With other LDAPs, organizations may use password policies or custom attributes. If the provider does not interpret that attribute, an admin flipping its value in LDAP is insufficient proof that all Keycloak login paths are blocked.

### 5.2. Local Disabling Can Conflict with Source Data

If account status is pulled from LDAP by a mapper, local changes must be evaluated alongside read and sync rules. Never build an incident response playbook assuming a local flag definitely survives every source read intact.

Conversely, if the organization maintains a separate block state in Keycloak, document how it coordinates with LDAP status and who is authorized to lift blocks.

The goal is a verified emergency block path, rather than clicking "disable," "clear failures," and "logout" on a real account until the desired outcome appears.

## 6. New Passwords and Locked Accounts Do Not Automatically End All Access

An already-issued JWT access token is data signed at a point in time. APIs validating tokens purely locally can continue accepting it until expiration unless appropriate supplemental status checks exist.

In addition:

- Application sessions can exist independently of SSO sessions.
- Refresh tokens and Keycloak sessions have separate validation mechanisms and lifecycles.
- Offline access, if used, requires separate consideration in revocation workflows.
- Application logout behavior depends on front-channel/back-channel integration or mechanisms the app actually implements.

Changing passwords due to suspected credential compromise should accompany session and token revocation assessment. Never treat a password change as sufficient proof that someone holding a valid session lost access.

Operational requirement example:

```text
Requirement: departing employee must not call APIs after deadline T.

Verify:
  - Block new logins at source and Keycloak per design.
  - Block continued token issuance from related sessions/refresh tokens.
  - Handle application sessions.
  - Bound validity of issued access tokens or apply appropriate verification mechanisms.
  - Check offline access if granted.
```

Do not just measure when the disabled flag appears in the admin UI; measure until APIs reject access as required.

## 7. Deleting Users: Specify Where Deletion Occurs

### 7.1. Deleting at the External Source

When an account is deleted from LDAP, Keycloak may still retain imported records, local role/group relations, or active sessions until corresponding mechanisms process them.

When missing/invalid users are detected and how they are handled depends on provider, query path, and configuration. Do not treat enabling a sync schedule as proof that all source deletions are immediately reconciled and cleaned up.

In particular, "changed users" sync typically relies on querying modified objects. A deleted object no longer appears as a normal object with an updated modification attribute. Verify the actual configuration's deletion-detection strategy.

If the external source is the sole password verifier, deleting the account usually breaks that login path. Still, that alone leaves sessions, issued tokens, or any existing local credentials unaddressed.

### 7.2. Deleting via Keycloak's UI or User API

For federated users, deletion must not be assumed to mean "delete only the local copy." Depending on provider and write mode, the delete may propagate to the external source or fail because the source is read-only.

Before allowing administrators to use this operation, confirm:

- Does it invoke the provider's user deletion path?
- Is the object actually removed in LDAP?
- If the source rejects it, how do Keycloak and the UI report the error?
- How are roles, groups, sessions, and related local data handled?

Do not judge semantics purely from button labels or HTTP methods. Use a test account and observe data on both sides.

### 7.3. Removing Imported Users from Local Data

Provider management actions like removing imported users serve a different purpose than deleting source accounts. If the account still exists and remains within LDAP query scope, it can be rediscovered or re-imported per configuration.

Therefore, deleting imported records is not a permanent way to block a departing employee.

It can also delete or disrupt Keycloak-only data and links using internal identifiers. Inventory impacts beforehand, especially for batch operations.

### 7.4. Unlinking and Removing a Provider Are Different Operations

Unlinking changes the relationship between a user and a provider; it does not mean deleting the source. If the user becomes a local account, determine how they authenticate and who manages their lifecycle going forward.

Removing a provider affects far more than one account. Never use removing a provider to resolve an individual user's issue.

Also do not assume deleting a user in Keycloak automatically deletes business data across all applications. Such data typically follows its own retention and handling workflows.

## 8. Avoiding Re-Granting Permissions via Account Recreation or Re-Import

Suppose account `minh.tran` is deleted and someone else is later issued the same username. Matching names do not prove it is the same identity.

Verify how the provider uses stable source identifiers to link accounts. Mutable elements include username, email, and DN; they are not guaranteed immutable identifiers.

Risks to mitigate:

- The new account accidentally inherits local roles still attached to the old identity.
- Applications mistakenly attach business profiles by recycled email or username.
- Creating a new account spawns a different Keycloak user while applications retain the old subject.
- Removing an import and re-importing alters the linkage consumed by applications.

Do not manually edit identifiers or stitch accounts together just to make screens "look the same." Reconcile identity from the authoritative source and inspect all downstream systems consuming it.

## 9. Verifiable Password Change Workflow

### Before the Operation

1. Identify the exact user and provider; avoid picking the wrong account sharing a display name.
2. Confirm whether the password is managed in LDAP or locally.
3. Verify authorization to perform the operation and the requester verification flow.
4. Determine whether existing sessions must be terminated due to a security incident.

### Execution

Use the provider-supported flow. If the source returns a policy or permission error, preserve the error state and guide fixing the root cause; never silently fall back to creating a local password just to finish the request.

### After the Operation

- Test a fresh login using the new credential in a separate browser session.
- Test the old credential under approved scenarios that do not trigger unintended account lockouts.
- If LDAP is the write target, verify the change through an appropriate source authentication path.
- Check sessions and token-issuance capabilities as required by the scenario.
- Record an audit entry noting target, actor, timestamp, destination changed, and result; never log passwords.

A successful test must prove the intended credential store changed, not just that Keycloak returned a success message.

## 10. Ordered Offboarding Workflow

A sample workflow can include:

1. **Identify exact identity and access scope.** List realms/providers, critical clients, local roles/groups, and all permitted authentication methods.
2. **Block new access issuance.** Disable the account at the authoritative source and apply needed Keycloak controls along verified blocking paths.
3. **Handle existing sessions and active access.** Revoke sessions per design, evaluate offline access, and address token/API requirements.
4. **Revoke permissions.** Remove groups/roles at the right sources, including direct or multi-path inherited grants.
5. **Verify from the application side.** Test new logins, refreshes, and API calls across relevant token states in test environments or per approved operational runbooks.
6. **Reconcile and archive evidence.** Record effective timestamps, source errors, and pending cleanup items.
7. **Delete or retain the account per policy.** Deletion may follow a disabled period if audit trails, business linkages, or incident response require retention.

Exact ordering can adapt to systems, but prioritize blocking access on time before purging data. Avoid mass deletion as a first step before understanding write paths and re-import behavior.

## 11. State-Matrix Testing

The table below is a test plan, not executed results:

| Scenario | What to Observe in Keycloak | What to Observe at Source/Applications |
|---|---|---|
| Change password in LDAP | New login and user status | Source password changed; old tokens follow own lifecycle |
| Change via Keycloak in writable | Provider result, required actions, audit | LDAP password actually changed and policy enforced |
| Reset on read-only provider | No false expectation of success | Source remains unmodified per design |
| Set local password in unsynced model | Actual credential store and login path | LDAP not accidentally modified; offboarding remains effective |
| Disable in AD/LDAP | When status is observed, new logins | Test APIs and existing sessions per requirements |
| Brute-force lock in Keycloak | Restriction status in Keycloak | Do not assume LDAP is also locked |
| Unlock at source | Whether login remains blocked in Keycloak | Distinguish source lock from Keycloak controls |
| Delete user at source | Imported record, lookup, login, local roles | Deletion detection, sessions, tokens, and app data |
| Delete user via Keycloak | Propagation to provider or rejection | Whether source object is deleted |
| Delete imported record only | Linkage and local data | Whether user reappears while still existing in LDAP |
| Delete and recreate with same username | Identifier and permissions of new user | Does not inherit old identity's data/permissions |

When measuring enforcement timing, record at least these milestones:

```text
T0: operation at source or Keycloak completes
T1: Keycloak observes the new state
T2: new logins become impossible
T3: continued token issuance from old sessions becomes impossible
T4: APIs reject access as required
```

These timestamps do not necessarily coincide. Useful test results specify the gaps and the mechanisms causing them.

## 12. Error Handling and Operational Limits

### External Source Unreachable

Do not treat connection errors as proof that a user was deleted or entered a wrong password. Separate user-lookup failures, connection errors, auth errors, and policy errors to avoid running inappropriate data-cleanup actions.

Also never promise cached data always lets logins proceed when the source fails. Profile caching and password verification are two distinct issues.

### Write Operation Failures

If reset, disable, or delete fails at the source, workflows must clearly report what succeeded and what failed. In multi-system integrations, there is no implicit atomic transaction spanning LDAP, Keycloak, and every application.

For example, revoking sessions without disabling the source account can allow the user to log back in. Conversely, disabling the source without handling access tokens can allow APIs to keep accepting old tokens.

### Sync Re-Introducing Data

If users or permissions reappear after local deletion, check whether the source still exists, provider scope, and mapper modes. Do not repeatedly delete local records as a permanent fix for externally sourced data.

### Context-Poor Audit Logs

A line reading "password reset succeeded" is insufficient if it omits which store was reset. Operational evidence should specify action, target identifier, provider, actor, timestamp, and results from each relevant system. Avoid logging passwords, live tokens, or personal data irrelevant to auditing.

A reliable lifecycle process clarifies both identity state and access state. Password changes, account lockouts, and user deletions achieve their goals only when actual impact from the external source through Keycloak to applications is confirmed.