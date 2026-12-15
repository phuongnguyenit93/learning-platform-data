# Integrating a User Directory and Verifying Synchronization

This hands-on lab connects Keycloak to a test LDAP directory, imports user records, maps attributes, and verifies how directory changes propagate into Keycloak. You will test additions, attribute modifications, group membership updates, renames, and deletions rather than stopping at a successful connection check.

Examples use OpenLDAP and a one-way model: the directory is the source of truth for identities and passwords; Keycloak handles OIDC/SAML sign-in, session management, and claim distribution to applications. The concepts apply independently of application programming languages.

## 1. Lab Objectives and Scope

After completing this lab, you must prove that:

- The bind account holds only the permissions needed to search and read attributes required for integration.
- Keycloak discovers the intended user set without importing out-of-scope service accounts.
- Users authenticate using passwords managed by LDAP.
- Attributes synchronize from the intended source in the intended direction.
- A stable LDAP identifier preserves account linkage across renames and DN moves.
- Membership changes reflect in permissions after explicit operations and expected timing.
- Disabling or deleting a user is not mistaken for instant revocation of all active sessions and tokens.
- You have evidence distinguishing network, TLS, bind, search, mapper, and cache failures.

This lab uses no real data. The LDAP commands below use OpenLDAP CLI tools running in a Bash environment with `ldapsearch`, `ldapadd`, `ldapmodify`, `ldappasswd`, and `ldapwhoami`. When running tools from a container or helper host, ensure they share the appropriate network path and CA trust with Keycloak.

## 2. Understanding the Model Before Configuring

```mermaid
flowchart LR
    A[LDAP: users, passwords, groups] -->|Search and read attributes over TLS| B[Keycloak LDAP provider]
    B -->|Import and mappers| C[User record in Keycloak]
    D[User login] --> B
    B -->|Verify credentials via provider| A
    C --> E[SSO sessions and access tokens]
    E --> F[Application or API]
```

In standard import configurations, Keycloak maintains a local record linked to LDAP. That does not mean Keycloak copies LDAP passwords into local credentials. This lab design continues delegating password verification to LDAP.

There are at least four distinct layers of state:

| State | Where It Lives | Why Distinguish It |
|---|---|---|
| Authoritative attributes and credentials | LDAP | Source of truth for selected fields |
| Linked user record | Keycloak database | Holds internal ID and imported or local supplementary data |
| User and membership caches | Keycloak and provider layer | May delay visibility of recent directory changes |
| Sessions, refresh tokens, access tokens | Keycloak and applications | Have independent lifecycles; do not vanish when an LDAP attribute changes |

A single successful sync does not guarantee all four layers updated simultaneously.

## 3. Preparing the Test Directory

Prepare a dedicated OpenLDAP instance with suffix `dc=lab,dc=example`, a directory admin account, and working TLS. Pin specific Keycloak and LDAP versions and record configuration and deployment mechanics for reproducibility. Never use copies of real HR data in the lab.

Lab conventions:

| Component | Value |
|---|---|
| Keycloak realm | `directory-lab` |
| LDAP URL | `ldap://ldap.lab.example:389` with mandatory StartTLS |
| Base DN | `dc=lab,dc=example` |
| Users DN | `ou=people,dc=lab,dc=example` |
| Groups DN | `ou=groups,dc=lab,dc=example` |
| Bind DN | `uid=keycloak-reader,ou=services,dc=lab,dc=example` |
| Login attribute | `uid` |
| UUID attribute | `entryUUID` |
| User object class | `inetOrgPerson` |

`ldap.lab.example` is an illustrative hostname. Configure name resolution and a certificate covering that name in your environment. Do not switch to an IP address lacking certificate coverage and disable certificate verification to bypass errors.

If using LDAPS instead of StartTLS, use the matching URI and port, configure proper trust, and do not blindly apply StartTLS flags. This lab standardizes on StartTLS for command consistency.

### 3.1. Creating OUs, Users, and Groups

Assuming the root suffix exists, create `seed.ldif`:

```ldif
dn: ou=people,dc=lab,dc=example
objectClass: organizationalUnit
ou: people

dn: ou=groups,dc=lab,dc=example
objectClass: organizationalUnit
ou: groups

dn: ou=services,dc=lab,dc=example
objectClass: organizationalUnit
ou: services

dn: uid=keycloak-reader,ou=services,dc=lab,dc=example
objectClass: inetOrgPerson
uid: keycloak-reader
cn: Keycloak Reader
sn: Reader

dn: uid=alice,ou=people,dc=lab,dc=example
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
givenName: Alice
mail: alice@lab.example

dn: uid=bob,ou=people,dc=lab,dc=example
objectClass: inetOrgPerson
uid: bob
cn: Bob Tran
sn: Tran
givenName: Bob
mail: bob@lab.example

dn: uid=carol,ou=people,dc=lab,dc=example
objectClass: inetOrgPerson
uid: carol
cn: Carol Le
sn: Le
givenName: Carol
mail: carol@lab.example

dn: cn=expense-readers,ou=groups,dc=lab,dc=example
objectClass: groupOfNames
cn: expense-readers
member: uid=alice,ou=people,dc=lab,dc=example
member: uid=bob,ou=people,dc=lab,dc=example

dn: cn=expense-reviewers,ou=groups,dc=lab,dc=example
objectClass: groupOfNames
cn: expense-reviewers
member: uid=carol,ou=people,dc=lab,dc=example
```

There are no plaintext passwords in the LDIF. Use the directory's password-setting tool so the server stores hashes under configured policy.

Export tool variables, replacing the CA path with your actual path:

```bash
export LAB_LDAP_URI='ldap://ldap.lab.example:389'
export LAB_LDAP_BASE='dc=lab,dc=example'
export LAB_LDAP_ADMIN='cn=admin,dc=lab,dc=example'
export LAB_LDAP_READER='uid=keycloak-reader,ou=services,dc=lab,dc=example'
export LDAPTLS_CACERT='/path/to/lab-ca.pem'
```

Load the seed data using the test directory admin account:

```bash
ldapadd -x -H "$LAB_LDAP_URI" -ZZ \
  -D "$LAB_LDAP_ADMIN" -W -f seed.ldif
```

If an entry already exists, inspect state before rerunning; do not blindly delete data just to make the command succeed.

Set passwords interactively for each account. For example:

```bash
ldappasswd -x -H "$LAB_LDAP_URI" -ZZ \
  -D "$LAB_LDAP_ADMIN" -W -S \
  'uid=alice,ou=people,dc=lab,dc=example'
```

Repeat for `bob`, `carol`, and `keycloak-reader` with distinct passwords. `-W` prompts for the bind password; `-S` prompts for the new password. Never pass plaintext passwords as CLI flags where they may appear in shell history or process listings.

### 3.2. Granting Least Privilege to the Bind Account

Configure directory ACLs so `keycloak-reader` can search users under `ou=people`, read required attributes, and read groups under `ou=groups`. In this lab's authentication design, this account does not need full directory admin rights, attribute write access, or read access to `userPassword`.

Exact ACL syntax depends on directory implementation, rule ordering, and password policy. Never paste an isolated ACL snippet into production without checking its impact on existing rules.

Verify both directions:

- The bind account can read `uid`, name, email, UUID, and timestamp attributes needed for sync.
- The bind account cannot modify users, add groups, or read restricted password hashes.

Perform negative write tests strictly against designated lab entries. If an unauthorized write succeeds, fix the ACL before integrating Keycloak.

### 3.3. Testing from the Actual Network Path

Search using the bind account:

```bash
ldapsearch -x -H "$LAB_LDAP_URI" -ZZ \
  -D "$LAB_LDAP_READER" -W \
  -b 'ou=people,dc=lab,dc=example' \
  '(objectClass=inetOrgPerson)' \
  uid cn sn givenName mail entryUUID modifyTimestamp
```

Expect the three business users and all requested attributes. `entryUUID` and `modifyTimestamp` are operational attributes; request them explicitly and verify ACLs permit reading them.

Test user binding:

```bash
ldapwhoami -x -H "$LAB_LDAP_URI" -ZZ \
  -D 'uid=alice,ou=people,dc=lab,dc=example' -W
```

Retry once with an incorrect password and confirm rejection. A successful reader bind does not prove `alice`'s password is set or authenticable.

If Keycloak runs in a container, `localhost` inside that container is neither the LDAP server nor the host machine. Verify DNS, routing, and CA trust from an environment matching the Keycloak process.

## 4. Creating the LDAP Provider in Keycloak

Create realm `directory-lab`, then add an LDAP user federation provider inside it. Never integrate application directories into `master`.

Configure according to these semantics; field names may differ by version:

| Setting | Value or Requirement |
|---|---|
| Vendor | `OpenLDAP` or `Other` appropriate to version |
| Connection URL | `ldap://ldap.lab.example:389` |
| StartTLS | On, enforcing TLS on this connection |
| Bind DN | `uid=keycloak-reader,ou=services,dc=lab,dc=example` |
| Bind credential | From prepared secrets; exclude from screenshots or repos |
| Users DN | `ou=people,dc=lab,dc=example` |
| Search scope | Subtree if nested OUs must be included |
| Username LDAP attribute | `uid` |
| RDN LDAP attribute | `uid` |
| UUID LDAP attribute | `entryUUID` |
| User object classes | `inetOrgPerson` |
| Import Users | On |
| Edit Mode | `READ_ONLY` |
| Sync Registrations | Off |

Configure Keycloak's truststore to trust the LDAP CA via the mechanism supported by your running version. Do not assume a CA trusted by the operator's workstation is automatically trusted inside the Keycloak container.

### 4.1. Testing Connection and Authentication Separately

Run the provider's connection test, then its authentication test. These validate different things: you can reach the TCP/TLS socket yet fail bind credentials, or bind successfully yet have search bases or ACLs hiding users.

You must still test searching/importing and actual user login afterward. A "Test authentication successful" result for the bind account does not prove the full user login flow works.

### 4.2. Why Choose `READ_ONLY` and `Import Users`?

`READ_ONLY` reflects that the directory is the source of truth and prevents the lab from writing provider-scoped changes back to LDAP. `Import Users` creates linked records in Keycloak, enabling management of related attributes and functions under the federation model.

Do not assume every field on a Keycloak user record is managed by LDAP. Locally assigned roles, required actions, memberships, or custom attributes may come from other sources depending on mappers and design. Identify the authoritative source per data category.

Do not switch to `UNSYNCED` or `WRITABLE` merely to silence an edit error. Each mode changes storage expectations and authentication behavior; design write-back deliberately if truly required.

## 5. Inspecting Mappers and Attribute Contracts

Providers typically create default mappers. Inspect them before adding new mappers to avoid duplicates or conflicts.

| Keycloak Attribute | LDAP Source | Lab Direction |
|---|---|---|
| Username | `uid` | LDAP to Keycloak |
| First name | `givenName` | LDAP to Keycloak |
| Last name | `sn` | LDAP to Keycloak |
| Email | `mail` | LDAP to Keycloak |
| Identity linkage | `entryUUID` via provider mechanism | Stable per entry |
| Modification timestamp | `modifyTimestamp` or provider equivalent | Supports changed-user sync |

For each mapper, document behavior during initial import, scheduled sync, and user lookup. Options like "Always Read Value From LDAP" or mandatory flags affect whether local data gets overwritten and how missing attributes behave.

Do not automatically mark emails as verified solely because LDAP holds a `mail` attribute. Email trust decisions should reflect how attributes are governed at the source and application risk.

### 5.1. UUID Differs from Username and DN

`uid=alice` is the login name, the DN is the entry's tree location, and `entryUUID` is a stable identifier maintained by the LDAP server for that entry. Renaming or moving across OUs changes the DN without altering the UUID. Deleting an entry and creating a new entry with the same name normally produces a new UUID.

In this lab, never use `mail` or `uid` as the UUID. Emails and usernames can be renamed or recycled. A new person receiving an old email is no grounds to link them to the previous identity and leftover privileges.

If multiple providers or local accounts share colliding usernames, define precedence and conflict-handling rules before deployment. Never merge accounts on a guess after an import error.

## 6. Initial Full Sync and Saving a Baseline

Run the provider's full user synchronization. Record timestamp, provider, scope, duration, and added/updated/failed counts reported by the tool.

Expected baseline:

| Check | Result |
|---|---|
| Business users | `alice`, `bob`, `carol` present |
| Bind account | Not imported (outside Users DN) |
| Federation link | Users point to the exact LDAP provider |
| Names and emails | Match LDAP data |
| Duplicate users | No unexpected duplicate records |
| Admin privileges | No platform admin roles granted |

Record Keycloak user IDs and LDAP UUIDs to prepare for rename testing. Never manually edit internal linkage attributes just to force two accounts to "match."

Sign in as `alice` through a test OIDC client configured with Authorization Code and PKCE or a valid test app. Test both correct and incorrect LDAP passwords to separate profile import from real authentication.

To confirm the password is actually challenged, use a clean session or enforce re-authentication. An existing SSO session can let a user enter the app without triggering a new LDAP bind.

## 7. Testing Attribute Edits and Changed-User Sync

Create `change-alice-mail.ldif`:

```ldif
dn: uid=alice,ou=people,dc=lab,dc=example
changetype: modify
replace: mail
mail: alice.updated@lab.example
```

Apply using the directory admin account:

```bash
ldapmodify -x -H "$LAB_LDAP_URI" -ZZ \
  -D "$LAB_LDAP_ADMIN" -W -f change-alice-mail.ldif
```

Verification sequence:

1. Search LDAP to confirm the new value and updated `modifyTimestamp`.
2. Before running sync, inspect Keycloak data to observe cache and direct-read mapper effects.
3. Run changed-users sync on the provider.
4. Re-inspect the user in Keycloak.
5. Obtain a fresh token from the application to check the claim if the client maps email.

Never use a stale access token to conclude email sync failed. An issued JWT holds a snapshot of claims from issuance time and does not mutate when profile data changes.

Changed-user sync relies on timestamp attributes, query filters, ACLs, and provider support. If timestamps are unreadable or mis-mapped, fix the root cause; repeatedly running full sync only masks the bug without proving incremental sync works.

## 8. Testing Adding a New User

Create `add-dan.ldif`:

```ldif
dn: uid=dan,ou=people,dc=lab,dc=example
objectClass: inetOrgPerson
uid: dan
cn: Dan Pham
sn: Pham
givenName: Dan
mail: dan@lab.example
```

Load the entry, set an individual password, and run the appropriate sync:

```bash
ldapadd -x -H "$LAB_LDAP_URI" -ZZ \
  -D "$LAB_LDAP_ADMIN" -W -f add-dan.ldif
```

Verify only one linked record exists for `dan`, no privileged roles are attached, and the user authenticates with their LDAP password. If configuration permits on-demand lookup/import on first login, note explicitly whether the user appeared via login or via the sync job; those two paths are not identical evidence.

## 9. Group Mapping and Permission Verification

User profile sync and group sync are related operations, not automatically a single step. Add an LDAP group mapper modeled as:

| Mapper Property | Value or Requirement |
|---|---|
| LDAP groups DN | `ou=groups,dc=lab,dc=example` |
| Group name attribute | `cn` |
| Group object class | `groupOfNames` |
| Membership attribute | `member` |
| Membership value type | DN |
| Data direction | LDAP to Keycloak; no write-back in lab |

Group mapper modes control whether memberships import once, re-read from LDAP, or merge with local groups. Select the mode suited to your version and LDAP-authoritative needs, and document tested behavior. Never assume `READ_ONLY` on the user provider alone fully defines how the group mapper synchronizes memberships.

Use the mapper's "sync LDAP groups to Keycloak" action if provided. Do not use Keycloak-to-LDAP group sync in this lab.

Create a sample business client `expense-api` with client roles `expense-read` and `expense-approve`. Assign:

- Group imported from `expense-readers`: `expense-read`.
- Group imported from `expense-reviewers`: `expense-read`, `expense-approve`.

Audit parent groups and local roles to ensure no extra permission sources exist. Verify initial state: `alice` and `bob` can read; `carol` can read and approve.

### 9.1. Membership Revocation

Create `remove-alice-membership.ldif`:

```ldif
dn: cn=expense-readers,ou=groups,dc=lab,dc=example
changetype: modify
delete: member
member: uid=alice,ou=people,dc=lab,dc=example
```

The group still retains `bob`, satisfying `groupOfNames` non-empty member requirements. Removing the last member requires handling per directory schema; do not assume every directory allows empty groups.

After updating LDAP:

1. Search the group to confirm the member is gone at the source.
2. Execute the sync or membership refresh matching the mapper mode.
3. Inspect effective memberships in Keycloak, handling cache per lab procedure if needed.
4. Obtain a fresh token and confirm the group-granted read role is absent.
5. Call the protected API and confirm the request is denied.

If the role persists, check direct roles, other groups, composite roles, and default roles before concluding the LDAP mapper is broken. Never fix this by deleting roles randomly in Keycloak when LDAP remains the designed authority.

## 10. Testing Renames and Identity Continuity

Record `alice`'s current Keycloak ID and `entryUUID`. Create `rename-alice.ldif`:

```ldif
dn: uid=alice,ou=people,dc=lab,dc=example
changetype: modrdn
newrdn: uid=alice.renamed
deleteoldrdn: 1
```

Apply via `ldapmodify` using the lab admin account. Inspect LDAP to confirm the new DN and `uid`, while `entryUUID` remains unchanged.

If the directory lacks referential integrity for renames, `member` values referencing the old DN may not update automatically. Update references per directory procedure and recheck. Group breakage caused by a stale DN is not evidence that the user's UUID changed.

After appropriate sync and lookups, check:

- Does the Keycloak record remain linked to the same LDAP entry?
- Were any duplicate users created?
- Did the displayed username update per mapper and username-edit policy?
- Which login name is accepted after the change?
- Were roles or groups unintentionally retained or lost?

Do not assume every setup updates local usernames immediately when LDAP changes `uid`. Username synchronization depends on mappers, import mode, and username-mutability settings. If organizational requirements call for keeping a stable ID while allowing username renames, verify exact support and behavior on your running version.

If behavior does not match expectations, halt the test and document the discrepancy. Never delete and recreate the Keycloak user merely to stop the UI from showing the old name, as doing so changes internal IDs and breaks application data relationships.

## 11. Testing Locking, Deletion, and Revocation

### 11.1. Do Not Assume LDAP Has a Uniform `enabled` Field

`inetOrgPerson` does not define a universal account-lock attribute across all directories. OpenLDAP may use password policies or custom mechanisms; Active Directory uses distinct account-status flags and mappers.

Therefore, do not invent an arbitrary `enabled: false` attribute in LDAP expecting Keycloak to understand it. Identify your directory's real locking mechanism, how it affects LDAP binds, and which mapper reflects the required status.

### 11.2. Deleting an Entry Does Not Clear All Related State

On lab data, choose `dan` as the deletion test user after saving ID and baseline. Delete via directory admin tools per your workflow, then verify each layer separately:

| Layer | What Must Be Checked |
|---|---|
| LDAP | Entry gone; bind with old credentials fails |
| Keycloak user | Is the linked user still listed or purged per configuration? |
| Sync | What did the job report, and does it handle entries missing from source? |
| Fresh login | An actual password authentication attempt must reject the deleted user |
| Existing sessions | Do they remain valid per session policy? |
| API | Until what time are previously issued access tokens still accepted? |

Do not assume full sync reconciles and deletes every record missing from LDAP. Orphaned-user detection, lookup eviction, and sync deletion behavior depend on version and provider configuration. Record actual observed behavior.

A user with a valid SSO session may not trigger a new LDAP bind when entering an application. Signed access tokens verified locally by APIs may remain valid until `exp`. Deleting an LDAP entry does not by itself prove SSO sessions, refresh tokens, offline sessions, or app sessions were revoked.

### 11.3. Offboarding Workflows Require Multiple Steps

Real-world offboarding must coordinate source status, blocking new authentication, updating linked records, revoking required sessions, and cleaning up leftover local permissions. When urgent access cutoff is needed, do not rely solely on periodic profile sync jobs without supplementary controls.

Never convert a federated user into a local account or set a local password to bypass an LDAP lock. Unlinking or changing identity sources is a separate change requiring audit of leftover privileges and identity history.

## 12. Caches, Sync Schedules, and System Load

Once manual steps work, configure full sync and changed sync schedules as needed. For example, a lab might use a short changed-sync interval for observation and a longer full-sync interval; verify time units on each field.

Cache settings alter observation timing. If using a cache with a ~1-minute max lifespan in the lab, record exact values and units. During controlled testing, you may use version-supported cache clearing; never treat continuous cache clearing as a long-term operational strategy.

Record distinct timestamps:

```text
T0: LDAP receives the change
T1: Sync job or lookup reads the change
T2: Keycloak user record or membership reflects the change
T3: New token carries the updated claim
T4: API or application enforces the new permission
```

Delays between milestones have different causes. Measuring only from T0 until the sync job reports success tells you nothing about how long users can still use old tokens.

At scale, monitor entry counts, search page sizes, timeouts, directory limits, job durations, error rates, and schedule overlap. In clustered Keycloak, verify how sync jobs are coordinated; never trigger the same manual job concurrently across every replica to "sync faster."

## 13. Fault Injection to Test Diagnostic Paths

Apply one change at a time in the lab, with an explicit rollback step:

| Fault Scenario | Expected Behavior and Diagnosis |
|---|---|
| Wrong bind account password | Authentication test or search fails; never broaden ACLs to fix |
| CA untrusted by Keycloak | TLS error; fix truststore and hostname, never disable certificate checks |
| Wrong Users DN | Search finds zero users or fails base check; test with exact bind account |
| ACL blocks `entryUUID` | Missing stable identifier; halt before bulk import |
| ACL blocks `modifyTimestamp` | Incremental sync fails to behave as expected |
| LDAP temporarily unavailable | Distinguish new logins from existing sessions; inspect logs and timeouts |
| Username collides with local account | Detect collision and handle per defined policy |
| Membership changed but role remains | Check mappers, cache, direct grants, and stale tokens |

During LDAP outage tests, never assume everyone gets logged out immediately or every login continues via cache. Outcomes depend on flow, session state, and provider. However, there must never be a fallback allowing a directory-revoked user to authenticate as a local user outside design.

Never log bind credentials, user passwords, or tokens in diagnostic logs. When raising log levels temporarily, constrain duration, storage, and access permissions, and redact content before sharing.

## 14. Acceptance Matrix

| Test Case | Evidence to Retain |
|---|---|
| TLS connection and reader bind | Timestamp, endpoint, secret-redacted result |
| Least-privilege ACL | Successful search and rejected write attempt |
| Initial full sync | User count, errors, and provider linkage |
| User authentication | Valid password accepted, invalid rejected in clean session |
| Email modification | Values in LDAP, Keycloak, and fresh token |
| User addition | No duplicates, right source, no unexpected privileges |
| Group revocation | Source membership, effective permissions, and fresh token lacking role |
| Rename | Unchanged UUID, linkage, and documented username behavior |
| Deletion or lock | New logins blocked; existing sessions and tokens measured separately |
| LDAP or TLS fault | No out-of-design fallbacks; diagnostic signals visible |

The final report should document versions, secret-redacted provider and mapper configs, sync schedules, cache policies, per-case results, and observed discrepancies. Never present expected behavior as though it had already been tested on a real system.

A directory integration meets requirements when you can explain not just how users appear, but which source owns which data, which state layers changes traverse, and how long access revocation actually takes.