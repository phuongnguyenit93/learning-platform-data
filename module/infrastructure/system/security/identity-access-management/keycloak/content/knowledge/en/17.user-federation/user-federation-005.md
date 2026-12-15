# Read-Only, Writable, and Unsynced by Integration Model

In User federation, the critical decision is not merely whether Keycloak can connect to LDAP or Active Directory. You must determine which system has authority to modify data, where changes are stored, and which value the next read will return. The three edit modes `READ_ONLY`, `WRITABLE`, and `UNSYNCED` of LDAP User Federation represent different choices regarding write permissions and the relationship between local data in Keycloak and the external directory.

This lesson focuses on Keycloak's LDAP User Federation. For other User Storage providers, check each provider's specific contract; do not automatically apply all LDAP behaviors to a custom database or identity service. These are also not three modes of Identity Brokering via OIDC/SAML.

After this lesson, learners can choose an edit mode based on identity ownership, distinguish edit mode from import and sync, predict the path of a change, and build a verification plan before putting a configuration into operation.

## 1. Start with the Question: Who Owns Each Type of Data?

Suppose an organization has an LDAP employee directory and uses Keycloak as its centralized login platform:

- LDAP holds employee accounts, usernames, full names, and employment status.
- Keycloak issues tokens to multiple applications in a realm.
- Application roles are managed in Keycloak.
- Some groups come from LDAP, while some groups exist only in Keycloak.

Asking "can users edit their profiles?" is not specific enough. Split it into:

1. Which attribute is the user editing: email, full name, username, or password?
2. Does the action occur in Keycloak or directly in the directory?
3. Will Keycloak write to LDAP, save locally, or reject it?
4. Do mappers allow reading or writing that attribute?
5. Will the next sync or next read preserve the change?

An ownership table might look like this:

| Data | Authoritative Source | Where Edits Are Permitted | Desired Policy |
|---|---|---|---|
| Employee ID | HR system/LDAP | HR workflow | Do not edit in Keycloak |
| Full name, corporate email | LDAP | LDAP or approved self-service portal | Choose an explicit write path |
| Corporate password | LDAP or designated credential store | Approved password-change flow | Do not accidentally create two passwords |
| Application roles | Keycloak | Keycloak administration per authorization | Can remain local |
| Department groups | LDAP if corresponding mappers are configured | Directory management workflow | Verify mapping rules |
| Application-optional attributes | Keycloak if designed as such | Authorized UI or API | Do not mistakenly write to LDAP |

Edit mode is one part of this design. It does not replace the ownership table, mapper configuration, or administrative permissions.

## 2. What Do the Three Edit Modes Mean?

| Edit Mode | Changes to User Data Managed by LDAP | Primary Write Direction | Suitable Model |
|---|---|---|---|
| `READ_ONLY` | Keycloak does not allow modifying LDAP data via the provider's write path | No write-back to LDAP | LDAP is the identity source; Keycloak serves login and application authorization |
| `WRITABLE` | Keycloak can update LDAP data if mappers, permissions, and directory allow | Keycloak → LDAP | Keycloak acts as a management UI or self-service portal for LDAP identities |
| `UNSYNCED` | Local changes are stored in Keycloak instead of syncing back to LDAP | Keycloak → local data | Intentionally allows Keycloak data to diverge from LDAP data |

These values typically appear with labels Read Only, Writable, and Unsynced in the UI. Field names or UI locations may vary across versions; what must stay consistent is the configuration's read/write contract.

### 2.1. READ_ONLY: LDAP Is Where Authoritative Data Is Modified

In this model, Keycloak reads accounts from LDAP and uses the provider for authentication. LDAP data such as username, email, or full name cannot be modified via LDAP write paths in Keycloak. Password change flows for LDAP accounts must also match the read-only constraint; do not configure a required action forcing users to perform an operation the provider cannot write.

Example:

```text
LDAP:      email = an.nguyen@corp.example
Keycloak:  reads email from LDAP data/corresponding mapping path

User requests email change in Keycloak
→ LDAP attribute write is rejected or unsupported
→ user must update it through the designated identity management workflow
```

"Read-only" does not mean users in the realm are completely immutable. Keycloak-owned data can still be managed if the storage model and mappers allow, such as assigning local application roles. Nor does it mean LDAP is frozen: LDAP admins can still edit directly, and changes are seen by Keycloak according to configured read, sync, and cache mechanisms.

This is the right choice when the organization already has separate HR and account governance workflows, or does not want to grant identity modification rights to the service account Keycloak uses to connect to LDAP.

### 2.2. WRITABLE: Keycloak Participates in the Write Path to LDAP

With `WRITABLE`, Keycloak can write user changes back to LDAP. Feasibility of each operation still depends on:

- Bind account permissions on the exact LDAP branch and attributes.
- Directory schema and constraints such as required attributes or uniqueness.
- Mapper configuration and write capability of each mapper.
- Password policy, password-change policy, and LDAP/Active Directory specifics.
- Secure connectivity, directory reachability, and service health.

Example:

```text
User edits email through Keycloak
→ Keycloak checks permissions and profile rules
→ mapper identifies target LDAP attribute
→ Keycloak requests LDAP update
→ LDAP checks permissions/schema/constraints
→ operation succeeds or returns an error
```

Selecting `WRITABLE` does not create write permissions in LDAP. If the bind account only has read permissions, updates still fail. Conversely, granting overly broad write permissions to the bind account expands the blast radius if connection credentials leak or administrative paths are abused.

Also distinguish editing existing users from creating new accounts. Registering new users into LDAP involves registration settings, target DNs, schemas, and object creation rights. Do not assume "every account created in the realm is created in LDAP" solely from the edit mode.

This model fits when Keycloak is approved as a self-service portal or management UI for part of LDAP identities, and operations can govern write errors, auditing, and least privilege.

### 2.3. UNSYNCED: Allowing Local Values to Diverge from LDAP

`UNSYNCED` allows user changes to be stored locally in Keycloak instead of writing back to LDAP. It is typically considered in models with imported users where part of the profile or credentials should be manageable in Keycloak.

Simple example of a profile attribute configured to use a local value:

```text
Initially:
  LDAP email      = an.nguyen@corp.example
  Keycloak email  = an.nguyen@corp.example

After editing in Keycloak:
  LDAP email      = an.nguyen@corp.example
  Keycloak email  = an.personal@example.net
```

This is intentional data divergence. You must determine which email applications receive in tokens, which email is used for notifications and account recovery flows, and which source is used for reporting or reconciliation.

The name `UNSYNCED` should not be read as "Keycloak never contacts LDAP again." The user still retains a federation relationship; account lookups, authentications lacking an appropriate local credential, mappers, or sync operations can still involve LDAP. Additionally, mappers configured for direct reads or prioritizing LDAP as the source can affect observed values. Do not extrapolate from a single email example to assume all attributes behave identically.

For passwords, the unsynced model can allow setting and using a local password in Keycloak without changing the LDAP password. You must verify the authentication path before and after a local password exists in the running configuration. Two password stores can yield two different login outcomes: changing the password in the directory does not mean the local password has been changed or removed.

`UNSYNCED` fits when the organization accepts and can govern data divergence. It is not the default choice merely because "we don't want to grant LDAP write rights"; if LDAP must remain the authoritative source for profiles and passwords, `READ_ONLY` usually reflects that requirement more accurately.

## 3. Edit Mode Differs from Import Users, Sync, and Caching

These four concepts are often conflated:

| Concept | Question It Answers | What Not to Infer |
|---|---|---|
| Edit mode | How may Keycloak modify data, and where is it written? | Does not determine sync schedule |
| Import Users | Does Keycloak create a local user record when finding a federated user? | Import is not migrating the entire identity or copying LDAP passwords |
| User synchronization | When and how does Keycloak update lists/data from the provider? | Not a mechanism to write all local changes back to LDAP |
| Cache | How long or under what conditions may Keycloak reuse read data? | Clearing cache does not change provider write permissions |

When import is enabled, Keycloak holds a local record linked to the directory user. The local record does not automatically turn that user into an account completely independent of LDAP. When import is disabled, do not design workflows assuming the same local data layer exists; check support for the corresponding edit mode and mappers in the deployed version.

"Full sync" or "sync changed users" in the LDAP → Keycloak direction is not a mechanism to push local `UNSYNCED` edits back to LDAP. Nor should sync be treated as a two-way merge strategy capable of resolving conflicts automatically.

```mermaid
flowchart LR
    U[User or Administrator] --> K[Keycloak]
    K --> D{Edit Mode and Mappers}
    D -->|READ_ONLY| R[Reject LDAP data write path]
    D -->|WRITABLE| L[(LDAP)]
    D -->|UNSYNCED| C[(Keycloak Local Data)]
    L -->|Read or sync per configuration| K
```

The diagram depicts typical write paths for supported attributes. It does not represent the entirety of authentication paths, specialized mappers, or account lifecycles.

## 4. Mappers Determine Behavior per Attribute

Edit mode is a provider-level policy; mappers carry that policy down to individual data fields. A user attribute mapper can configure the LDAP attribute, the Keycloak user attribute name, and options for reading, writing, or prioritizing LDAP values. Group and role mappers have their own rules.

Therefore, when choosing `WRITABLE`, test every critical field rather than testing a single full-name edit. One field may be writable while another is read-only or rejected by LDAP schema.

Similarly, when using `UNSYNCED`, determine which mappers continue pulling values from LDAP. If a mapper always reads LDAP as the authoritative source, the expectation that "editing locally means always seeing that value" may fail for that attribute.

Keycloak can generate initial mappers based on choices made during provider creation. Changing edit mode later does not mean all existing mappers automatically reconfigure appropriately. Inspect mappers again after changing modes.

A useful inventory table:

| Attribute/Function | Desired Read Source | Desired Write Target | What to Verify |
|---|---|---|---|
| Email | LDAP or approved local | LDAP/local/block writes | Mappers, email verification, token claims |
| Username | Chosen identifier source | Usually tightly controlled | Uniqueness, renaming, user linking |
| Full name | Per profile policy | Per edit mode and mappers | Values after re-login and after sync |
| Password | Chosen credential store | LDAP or local | Password verification path, policies, and reset |
| LDAP groups | LDAP | Per mapper capabilities | Membership relations, collisions with local groups |
| Application roles | Keycloak or designed mapper | Role owning source | Avoid overwriting or misinterpreting LDAP permissions |

For email, the impact goes beyond profile display. If applications use the email claim to identify accounts or Keycloak uses email for recovery actions, changing the email source can directly affect account security.

## 5. Three Typical Integration Models

### 5.1. Enterprise Keeps LDAP as Centralized Identity Source

Requirements:

- HR and directory admins manage employee profiles.
- Corporate passwords are changed via a dedicated portal.
- Keycloak manages centralized login, MFA per design, and application roles.

The usually suitable choice is `READ_ONLY`. Keycloak needs guidance directing users to the right place to change profiles or passwords, avoiding self-service flows that promise unperformable actions. The bind account only needs query permissions within the designed scope.

Local roles still require provisioning and revocation workflows. Read-only in LDAP does not automatically ensure a departing employee's application roles are removed on time.

### 5.2. Keycloak Serves as Self-Service Portal for LDAP Accounts

Requirements:

- Employees can edit certain profile fields and passwords through Keycloak.
- Services reading LDAP directly need to see the same values after changes.
- Directory policies remain mandatory constraints.

The choice is `WRITABLE` for supported operations, paired with least-privilege LDAP rights and explicit mappers. For example, allowing phone number updates does not justify giving the bind account rights to alter membership of every privileged group.

Design clear error messages. If the directory rejects a password per policy, the UI must not report success and leave the user proceeding under a false assumption.

### 5.3. Transitioning to Profiles or Passwords Managed by Keycloak

Requirements:

- Use the LDAP user list as an initial source.
- Part of the data is allowed to evolve independently in Keycloak.
- Operations accepts managing two sources during the transition period.

`UNSYNCED` can fit, but ownership cutover milestones must be defined per data item. For example, once a local password is set, helpdesk workflows must know where to reset it; do not continue treating an LDAP reset as guaranteed to fix every Keycloak login issue.

This alone is not a complete identity migration plan. You still must address federation links, local passwords, offboarding, sync schedules, and reconciliation before retiring the LDAP source.

## 6. Passwords, Account Lockouts, and Sessions Need Dedicated Design

Not every security behavior can be inferred from edit mode.

### 6.1. Passwords Are Not Ordinary Profile Fields

Importing users does not mean Keycloak downloads LDAP passwords the way it downloads emails. In LDAP-backed authentication, Keycloak checks credentials via the provider's mechanism. Password changes in Keycloak under writable mode must be permitted by the directory and satisfy connectivity requirements as well as directory policies.

In unsynced mode, if local passwords emerge, clearly answer:

- When does Keycloak start using the local password?
- Is the LDAP password still accepted under any circumstances?
- Where do administrators reset passwords to achieve the intended result?
- When the transition period ends, which credentials are kept or removed?

Answers must be verified with test accounts rather than discovering authentication paths using real users.

### 6.2. Disabling in LDAP Does Not Replace the Full Offboarding Process

Whether LDAP status is reflected in Keycloak depends on vendor, mappers, authentication methods, and provider config. Local passwords in a divergent data model make verifying this requirement even more critical.

Furthermore, SSO sessions, refresh tokens, and issued access tokens have independent lifecycles. Changing status or password at the source does not alter the contents of signed tokens already held by applications. Offboarding processes should specify how accounts are disabled, sessions revoked when needed, and token lifespans tailored to applications.

### 6.3. Do Not Use UNSYNCED as a Fallback Mode When LDAP Fails

LDAP disconnecting does not automatically switch all accounts to local login. Whether users can log in still depends on credentials, provider, cache, and session state. Choosing unsynced solely because you want "login to still work when LDAP breaks" easily creates false availability expectations.

If the requirement is service availability when an LDAP node fails, design high availability for the directory service and test real dependency paths.

## 7. Choosing a Mode via a Decision Chain

1. **Is LDAP the mandatory source for profiles and passwords?** If yes and Keycloak must not participate in writes, favor `READ_ONLY`.
2. **Do users or admins need to write back to LDAP through Keycloak?** If yes, evaluate `WRITABLE`, mappers, LDAP permissions, and error-handling workflows.
3. **Is it acceptable for values in Keycloak to differ from LDAP?** If yes, evaluate `UNSYNCED` along with a local data governance model.
4. **Who is accountable when the two sources differ?** If unanswered, do not deploy a divergent model yet.
5. **Do reset, offboarding, and audit flows reflect the chosen option?** Deploy to production only after these flows align.

A short decision record might look like:

```text
Provider: employee directory
Edit mode: READ_ONLY
Full name/email/password source: LDAP
Application roles: Keycloak
Password change path: enterprise identity portal
Access revocation path: account disable per workflow + Keycloak session handling
Mandatory verification: profile sync, LDAP outage, account lockout, active tokens
```

If choosing writable or unsynced, add the list of editable attributes, storage location, policy approver, and reconciliation method.

## 8. Pre-Deployment Verification Matrix

The table below is a test plan for a test environment, not executed results. Specific results must be recorded alongside Keycloak version, directory type, import settings, and mappers.

| Scenario | READ_ONLY | WRITABLE | UNSYNCED |
|---|---|---|---|
| Edit email in Keycloak | Verify LDAP data write path is blocked | Verify LDAP value changes when permissions and mappers allow | Verify local storage target and that LDAP value is unmodified |
| Edit email directly in LDAP | Measure when Keycloak observes the new value | Measure observation time and cache effects | Verify interaction with local values and mappers |
| Change password via Keycloak | Verify operation is not falsely promised | Verify new password takes effect in LDAP | Verify local password and LDAP per exact model |
| Run user sync | Verify data read per config | Verify data read per config | Verify impact on locally modified values |
| LDAP denies write permission | No LDAP write path permitted | Operation fails clearly, no false success reported | Verify local operation does not depend on LDAP write permission |
| Lock account in LDAP | Test new logins and old sessions | Test new logins and old sessions | Test including when local password exists |
| LDAP unreachable | Test actual behavior and error messages | Test read, auth, and write | Test each auth path, do not assume fallback exists |

Re-read data from both sides after each operation: the test account in LDAP and the corresponding user in Keycloak. Log in again using a fresh browser session to avoid drawing conclusions from an existing SSO session. For token claims, acquire a new token; old tokens still reflect data at issuance time.

## 9. Changing Edit Mode Is Changing the Data Model

Switching modes on a provider already serving users requires a concrete plan:

1. Inventory attributes, mappers, imported users, and any local credentials that may exist.
2. Determine which value wins if LDAP and Keycloak currently differ.
3. Test on an environment replica with suitable data; keep passwords and sensitive info out of test reports.
4. Re-examine mappers instead of merely changing the edit mode value.
5. Run profile, password, sync, and offboarding flows in the verification matrix.
6. Prepare appropriate reconciliation and data recovery mechanisms before wide rollout.

Specifically, switching from unsynced to writable is not a command to "push all local data up to LDAP." Switching to read-only also does not automatically reconcile diverged local values or remove existing local passwords. Explicitly define migration actions and verify outcomes.

Do not use mass-deleting imported users or unlinking federation as a quick test workaround. Those actions can disrupt account links, roles, attributes, and application access; they require their own lifecycle planning.

## 10. Pitfalls to Avoid

- **"Read-only means roles cannot be assigned to users."** Separate LDAP data from Keycloak-owned roles or data and check corresponding mappers.
- **"Writable enables two-way sync."** It provides write capability per provider and mappers, not a tool to merge all data conflicts.
- **"Unsynced means LDAP is gone."** Federation links and read/authentication paths must still be accounted for.
- **"Import Users brings LDAP passwords into Keycloak."** Importing profiles does not mean copying directory credentials.
- **"Enabling writable allows editing every attribute."** LDAP permissions, schema, and mappers continue restricting individual operations.
- **"Changing mode is enough to change the integration model."** Mappers, existing data, passwords, sessions, and operational processes must also be addressed.

A sound configuration lets every stakeholder answer the same question: when a user edits data or has access revoked, which system changes, where does the change take effect, and what evidence confirms it. The three edit modes only deliver value when placed within a clear data ownership and identity lifecycle model.