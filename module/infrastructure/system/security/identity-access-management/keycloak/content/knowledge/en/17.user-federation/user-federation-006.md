# User Import with Identifier and Attribute Mapping

In user federation, Keycloak can use users residing in LDAP or Active Directory without turning Keycloak into the authoritative origin for all data. Depending on configuration, Keycloak creates a local user record linked to the directory source, or accesses users through the provider without importing them into local user records in that manner.

Enabling import is only the first step. A proper design must maintain a stable link to the directory account, define which system manages which attribute, and prevent mis-mapping from causing wrong identity recognition or improper privilege grants. This lesson presents those principles in Keycloak, independent of the language and framework of applications using centralized login.

## 1. What Does Importing Users Actually Mean?

With LDAP federation, when user import is enabled, Keycloak can create a local record when accessing a user or running a configured sync. This record remains linked to the LDAP provider and the object's identifier at the source.

```mermaid
flowchart LR
    L[User Object in LDAP] -->|Source Identifier and Attributes| P[LDAP Federation Provider]
    P -->|Import and Mapping| K[User Record in Keycloak]
    K -->|Authentication Info and Claims per Config| A[Application]
    K -.->|Link Back to Source Object| L
```

Do not interpret import as exporting all accounts out of LDAP and transferring ownership to Keycloak. Nor interpret import as copying passwords from the directory into the Keycloak database. In typical federation setups, password verification can still be delegated to LDAP; where each credential type is stored and verified depends on the provider, edit mode, and configured authentication flows.

For example, Keycloak can hold an imported profile from LDAP while simultaneously managing a local MFA factor enrolled for the user. Directory passwords and MFA credentials are two data types with distinct lifecycles.

### 1.1. With Import vs. Without Import

| Aspect | Import Enabled | Import Disabled |
|---|---|---|
| User representation | Local record linked to source per federation mechanism | Provider supplies user representation without importing into a local record under the same mechanism |
| Profile data | Can be stored locally and updated via mappers, access, or sync | Depends on provider reachability and data-serving capabilities |
| Local management capability | Often more convenient for supplemental data and certain admin operations | Must verify specific capabilities and limitations of the provider |
| LDAP dependency | May still require LDAP for searches, password checks, or attribute reads | Still depends on provider and cache policy; usually requires careful query load evaluation |
| Risks to manage | Stale profiles, broken links, local data diverging from source | Performance, availability, and feature compatibility |

Do not treat this table as a promise that all Keycloak features work identically in both modes. Capabilities such as searching, user counting, profile editing, storing extra attributes, or managing credentials must be tested on the actual version and provider.

## 2. Multiple Layers of Identifiers Exist

A person can appear under several distinct identifier values:

| Layer | Illustrative Example | Role |
|---|---|---|
| Directory object identifier | `entryUUID` in some LDAPs or `objectGUID` in Active Directory | Stably identifies an object at the source |
| Distinguished Name, abbreviated DN | `uid=linh,ou=employees,dc=corp,dc=example` | Current location of the object in the directory tree |
| Username | `linh.nguyen` | Value humans use to search or log in to an account |
| Email | `linh.nguyen@corp.example` | Contact address and potentially a login value per policy |
| Keycloak user identifier | An ID managed by Keycloak | Identifies the user in the realm and binds local data |
| Subject in token | Claim `sub` of an OIDC token | Identifier received by applications per token issuance config |

These values do not share the same stability and must not be substituted for one another implicitly.

### 2.1. Usernames and Emails Can Change

An employee changes their surname, transfers departments, or gets a username change. If linking relies solely on username or email, the system might create a new account, mistakenly attach to an old account, or lose permissions tied to the current record.

Emails can also be recycled for someone else after an employee leaves. Therefore, matching emails are insufficient to conclude two records belong to the same person.

### 2.2. DN Is an Address in the Tree, Not Necessarily an Immutable Identifier

An LDAP object can move from one OU to another or change its RDN. When that happens, the DN changes even though the object remains the same account.

Example:

```text
Before: uid=linh,ou=engineering,dc=corp,dc=example
After:  uid=linh,ou=platform,dc=corp,dc=example
```

If the directory preserves the object's UUID, this may still be the same identity. A design that uses the full DN as the sole link key will struggle with such moves.

### 2.3. Source Identifiers Must Be Understood Within Provider Scope

A structurally sound link key typically takes the form:

```text
(directory source / federation provider, immutable identifier at source)
```

Do not use a bare UUID string while ignoring which source issued it. Two independent directories or data domains may have different identifier rules and reuse workflows.

Keycloak manages the link between an imported user and its federation provider along with source object identification info. Internal fields representing links should not be edited directly in the database or treated as a stable API for applications.

### 2.4. `sub` Is Not the LDAP Username

Applications should not infer that `sub` always equals the directory UUID, username, or email. The subject value issued by Keycloak depends on the user identity and related configurations; a clear contract is required for clients.

In OIDC applications, the account identification key typically relies on the properly validated issuer and subject pair, `(iss, sub)`. If you wish to provide an employee ID or business identifier, map it as a dedicated claim with appropriate access policy. Do not replace subject with email just for readability.

## 3. Choosing User Identification Attributes in LDAP

The LDAP provider needs to know which attribute serves as username and which serves as source object identifier. These two choices solve two different problems.

Illustrative examples:

| Source Type | Possible Login Attribute | Possible Object Identifier Attribute |
|---|---|---|
| A common-schema LDAP | `uid` | `entryUUID` if provided and kept stable by source |
| Active Directory | `sAMAccountName` or `userPrincipalName` per design | `objectGUID` |

Do not copy these values while ignoring the actual schema. Verify that the attribute exists, is readable, has a provider-supported format, and maintains desired stability.

Specifically, `objectGUID` has a binary representation and specific display formats. Use the provider's appropriate Active Directory support rather than grabbing a display string from a tool and arbitrarily transforming it into a key. Different representations of the same data can cause broken links if handled inconsistently.

### 3.1. Four Questions Before Choosing a Key

1. Is the value unique within the provider's search scope?
2. Does the value stay unchanged when username, email, or OU changes?
3. When an account is deleted and recreated, does the value reflect that it is a new object?
4. How do directory backup, restore, and migration mechanisms affect that value?

An attribute named `employeeId` does not automatically meet these conditions. Employee IDs may be managed by another system, absent on some accounts, or reused under organizational procedures.

## 4. Designing an Attribute Mapping Table

Before creating mappers, build a table specifying where data comes from, what it is used for, and who may modify it.

| Target Data | Illustrative Source | Authoritative Management Place | Rules to Decide |
|---|---|---|---|
| Username | `uid` or chosen AD attribute | Directory | Is renaming allowed; how are collisions handled |
| Email | `mail` | Directory or approved system of record | Missing values, multi-valued entries, and verification status |
| First name | `givenName` | Directory | Whitespace and Unicode normalization |
| Last name | `sn` | Directory | May be missing depending on user naming policy |
| Employee ID | Agreed internal attribute | HR system via directory | Sensitivity, uniqueness, and need in tokens |
| Department | `department` or equivalent attribute | Directory | Single or multi-valued; whether used for authorization |
| UI preferences | Local attribute | Keycloak or application | Must not be overwritten by source sync |

LDAP attribute names must be based on the actual schema. `department` in one directory does not mean every LDAP uses or interprets it identically.

### 4.1. Mappers Need Clear Responsibilities

A mapper is not just column renaming. Determine:

- Which attribute is read from LDAP.
- Whether data is read at import time, sync time, or user access time.
- Whether the value is stored in Keycloak.
- Whether LDAP is always read preferentially or local values are used in certain situations.
- Whether changes in Keycloak are permitted to write back to LDAP.
- If the source lacks or cannot read the attribute, whether old values are cleared or retained.

Keycloak provides mapper types and options governing LDAP attributes, read modes, or write modes. Exact option names and valid combinations must be checked against the running version. Do not assume all mappers share identical sync behavior or write-back support.

### 4.2. Avoid Multiple Mappers Owning the Same Value

If two mappers both write `email`, the outcome can depend on configuration or processing order that administrators never intended as policy.

Ambiguous example:

```text
Mapper A: LDAP mail          → Keycloak email
Mapper B: LDAP alternateMail → Keycloak email
```

A better design selects one canonical source, explicit precedence rules, or stores alternate addresses in a separate attribute when needed. Do not use mapper collisions to implement business rules.

## 5. Handling Missing Values, Multi-Valued Attributes, and Normalization

### 5.1. Missing Differs from Empty and Differs from Unreadable

There are at least three scenarios:

```text
Source lacks the attribute
Source has the attribute but the value is unsuitable
Client lacks permission to read the attribute
```

If all three are treated identically as an empty string, the system could wipe a user's email simply because the bind account's ACL was just altered.

Policy must separate operational errors from genuinely missing data. At deployment, use the actual bind account to confirm attribute read permissions and observe mapper behavior when data is absent.

### 5.2. Multi-Valued Attributes Need a Selection Rule

LDAP can supply multiple values for a single attribute. Destinations in Keycloak or application claims may accept only a single value.

Do not treat "the first element received" as the primary address unless the schema guarantees it. Define an explicit source rule or dedicated attribute for the primary value. For array claims, define normalization, deduplication, maximum length, and sensitivity before issuance.

### 5.3. Normalization Must Not Merge Two People

Operations such as lowercasing, stripping diacritics, stripping domain parts, or removing special characters can turn two distinct values into one.

Example:

```text
an@tenant-a.example
an@tenant-b.example
```

If a mapper strips everything after `@`, both become `an`. In a system using one realm for multiple sources, this can cause collisions or mis-import users.

Define an appropriate username policy before bulk import. Check uniqueness of normalized values, not just uniqueness of raw source data.

## 6. Edit Mode and Data Ownership

The LDAP provider's edit mode affects where data modifications are processed. Common modes in Keycloak are `READ_ONLY`, `WRITABLE`, and `UNSYNCED`, though concrete effects also depend on mappers, credentials, and source capabilities.

| Mode | Directional Meaning | Points to Verify |
|---|---|---|
| `READ_ONLY` | Source-owned data is treated as read-only | Which attributes are locked, which local data can still be managed |
| `WRITABLE` | Certain changes can be written back to LDAP | Actual ACLs, schema, mappers, and write operation support |
| `UNSYNCED` | Allows keeping certain local changes without syncing back to LDAP | Which data diverges from source and how subsequent syncs affect it |

Do not interpret `READ_ONLY` as meaning the entire account cannot hold any local data. Nor interpret `WRITABLE` as Keycloak inherently having permission to write every attribute: the LDAP side must still grant permission and support the operation.

Exercise particular caution with passwords. Do not deduce where passwords are verified or stored solely from the behavior of a profile mapper. When changing provider modes, separately test login, password change, password reset, and active local credentials.

### 6.1. Ownership Assignment Example

An organization might choose:

```text
LDAP manages:
  - username
  - full name
  - work email
  - employee ID

Keycloak manages:
  - MFA credentials enrolled in Keycloak
  - certain approved local account settings

Application manages:
  - application UI preferences
  - application-specific business data
```

Under this assignment, users must not be able to edit their employee ID via their profile and then use that ID to gain application permissions. User Profile configuration, administrative rights, and mappers must jointly enforce data ownership rules.

## 7. Through Which Paths Do Import and Sync Occur?

### 7.1. On-Demand Import on User Access

Depending on flow and configuration, Keycloak can locate a user via the provider upon login or user lookup operations and create a local record if import is enabled.

Test using an account that has never appeared in Keycloak to observe true behavior. A previously imported account can mask read permission errors, mapper errors, or new-user creation failures.

### 7.2. Full Sync

Full sync can bring the user population within the provider's scope into Keycloak and update data per configuration.

Before running on large datasets:

- Check Users DN, filters, and search scope.
- Estimate user counts and directory pagination capabilities.
- Check for duplicate values or missing mandatory attributes.
- Pick an appropriate window and monitor both LDAP and Keycloak database load.
- Define how creations, updates, and errors are logged.

Do not broaden base DN from a test OU to the domain root just to import a few missing people. Doing so can pull in service accounts, system accounts, and users outside the realm's scope.

### 7.3. Changed Users Sync

Changed users sync typically relies on modification timestamps or provider-supported mechanisms. Verify change-tracking attributes, read permissions, and how sync checkpoints are determined.

Do not treat changed sync as a complete log of all lifecycle events. Object deletions, moves outside search scope, or ACL changes may not be reflected the same way as an edited record within scope. Test separately and maintain reconciliation mechanisms.

### 7.4. Re-Reading Attributes and Caching

Even when data is updated in LDAP, users, existing sessions, or issued tokens may still reflect old data according to their own lifecycles.

```text
Change in LDAP
  → Provider or sync observes change
  → Keycloak profile and cache reflect change
  → New token issued per configuration
  → Application receives and uses new data
```

An already-issued access token does not rewrite its contents when LDAP changes. For attributes impacting authorization, design acceptable staleness windows and revocation or supplemental evaluation mechanisms when needed.

## 8. Handling Duplicates and Multiple User Sources

A realm can contain local users and multiple federation providers. This increases the likelihood of username or email collisions.

Suppose:

```text
Employee source:   username = minh
Partner source:    username = minh
Local account:     username = minh
```

Provider search priority can affect how Keycloak finds a user, but it is not a rule proving these three accounts belong to the same person. Do not use reordering providers as an account-merging strategy.

Choose among strategies based on requirements:

- Use namespaced usernames distinguishing sources stably.
- Use separate realms when separate administrative and identity boundaries are needed.
- Keep one canonical identity source and eliminate overlap through source data workflows.

Each approach affects login UX, issuer URLs, clients, and operational models. Decide before issuing many accounts to applications.

### 8.1. Do Not Manually Link Accounts by Email

An administrator seeing an LDAP email match a local Keycloak account's email does not mean they may directly edit source links to merge them.

Linking or migrating accounts requires owner verification and affects credentials, sessions, groups, roles, and application data. For sensitive accounts, identity proofing must match the privileges the account holds.

### 8.2. User Deleted and Recreated

Suppose an old account had username `linh.nguyen` and source UUID `U1`. After deletion, a new object is created with the same username but UUID `U2`.

```text
Old: (provider-A, U1) → Keycloak record K1
New: (provider-A, U2) → distinct source object
```

This must be treated as an identity change requiring deliberate handling, not a continuation of the old account simply because the username matches. Automatically binding to `K1` can pass the previous owner's roles, local credentials, or business permissions to the new account.

Actual conflict behavior must be tested. Do not assume Keycloak resolves it automatically according to your organization's HR rules.

## 9. Mapping Attributes Does Not Mean Putting Attributes in Tokens

There are two distinct configuration layers:

```text
LDAP attribute
    ↓ LDAP federation mapper
User attribute in Keycloak
    ↓ Protocol mapper and client scope
Claim sent to application
```

An imported attribute does not mean every client automatically receives it in tokens. Conversely, token mappers can read data per configuration that designers must understand clearly.

For example, `employeeNumber` may be needed by an internal app but not by an external partner portal. Issue claims only to clients and scopes that need them; do not dump every LDAP attribute into tokens for development convenience.

### 9.1. Identity Data and Authorization Data Require Different Standards

A display name used for UI can tolerate short update delays. An attribute indicating payment approval authority needs stricter policies on authoritative source, edit rights, freshness, and auditing.

Do not map a user-editable attribute to privileged roles or claims. When using an attribute for access decisions, identify who can edit it in LDAP, in Keycloak, and through any related profile interfaces.

### 9.2. Syntactically Valid Email Does Not Mean Verified

Importing an address from the `mail` attribute does not prove the user controls that mailbox. If the organization treats LDAP emails as verified, source policies and processes must guarantee that before issuing the corresponding verification status.

Do not automatically mark `email_verified` as true solely because the address ends in the corporate domain. A matching suffix does not replace controls over attribute creation or modification in the directory.

## 10. Pilot Rollout Workflow Before Scaling

### Step 1: Select a Test User Set

Use a limited OU or filter covering key scenarios:

- A user with a complete profile.
- A user missing an optional attribute.
- A user with Unicode characters in their full name.
- A user with multiple values in a mapped attribute.
- A user whose username is similar to or collides with another source.
- A user who will be renamed or moved between OUs during testing.

### Step 2: Lock the Identity and Ownership Contract

Document provider, UUID attribute, username, normalization policy, and mapping table. Specify which fields only LDAP modifies and which are supplemented locally.

Do not bulk import first and choose a long-term link key later. Fixing that decision after accounts hold credentials, sessions, and application data is far harder.

### Step 3: Verify First-Time Import

For a user with no existing local record, confirm:

1. Only the intended source object is found.
2. The Keycloak record is created per design.
3. Provider and source object links are accurate.
4. Target attributes have expected values and formats.
5. The user receives no out-of-scope roles or groups.
6. Login along with required authentication factors works properly.

### Step 4: Test Updates and Negative Scenarios

| Scenario | What to Observe |
|---|---|
| Change display name in LDAP | When Keycloak and new tokens reflect the change |
| Rename username while keeping source UUID | Whether link holds or conflicts/new records appear |
| Move OU while keeping object | Whether provider still finds user; how DN scope behaves |
| Delete email attribute | Whether old value is kept or cleared per policy |
| Lose read permission on an attribute | Whether a clear error appears or it is misinterpreted as empty data |
| Create new account with same username after deleting old one | Does not wrongly inherit old identity's links and permissions |
| Edit source attribute from Keycloak UI | Blocked, written locally, or written to LDAP per chosen mode |
| Re-run the same sync batch | Does not create duplicate users due to key or normalization bugs |
| LDAP temporarily unavailable | Login and profile-read behavior matches actual configuration |

Testing username renames or OU moves is a verification requirement, not a guarantee every mapper config handles them automatically. Results must be observed on your specific deployment configuration.

### Step 5: Expand and Reconcile

After pilot tests pass, expand scope incrementally. Compare expected user counts against created, updated, and failed counts; spot-check samples by source identifier rather than relying only on totals.

Two datasets with identical record counts can still contain different people. Reconciliation requires stable keys, search scope, and documented exceptions.

## 11. Changing Configuration After Import

The following changes can have major impacts:

- Changing the provider's UUID or username attribute.
- Replacing a provider with a new one even if pointing to the same server.
- Migrating users to a different directory.
- Changing username normalization rules.
- Switching import mode or edit mode.
- Changing a mapper from using local data to always reading source.

Do not assume toggling an option safely converts all existing users. A new provider may represent a different source for linking purposes even if the URL matches the old one.

A change procedure must include:

1. A list of current objects and links within migration scope, collected via supported administrative mechanisms.
2. Environment-appropriate backups and rollback plans.
3. Testing with a representative sample, including accounts with MFA, roles, groups, and active sessions.
4. Rules for handling conflicts, missing accounts, and recreated accounts.
5. Evidence that applications still recognize the right identities without creating unintended business profiles.

Avoid deleting all imported users and re-syncing as a way to fix mappers. Deleting and recreating can alter IDs, lose local data, or leave broken links in applications. Use supported administrative or migration workflows and test impact beforehand.

## 12. Real-World Scenario

An organization enabled import for 8,000 employees. Username came from `sAMAccountName`, while the source identifier used `objectGUID`. Full name and email were managed by Active Directory; Keycloak additionally managed MFA credentials.

An employee changed their surname, so username and email changed, while the Active Directory object kept the same GUID. The business requirement was to preserve the Keycloak account and application links while updating the profile per sync policy. The deployment team tested the rename flow to confirm the actual configuration met this requirement.

Later, an old account was deleted and a new person was assigned the same username. The new GUID differed from the old GUID. Operations handled it as a new source account, checking conflicts and the old account's lifecycle, without transferring roles or MFA credentials to the new person.

In the same rollout, the accounting application needed employee IDs while the external support portal needed only display names. The employee ID attribute was imported in a controlled manner into Keycloak, and then issued solely to the accounting client via appropriate claim configuration.

This scenario shows three decisions must work together: linking by stable source object, managing attributes by accountable owner, and issuing data scoped strictly to application needs.

## 13. Completion Criteria

A ready import and mapping configuration requires evidence of the following:

- The chosen source identifier is unique and its lifecycle is well understood.
- Username, email, DN, and local ID are not treated as the same type of key.
- Each attribute has a canonical source, read/write rules, and missing-value handling.
- Mappers do not compete to write the same field without an explicit policy.
- Accounts across multiple sources have a deduplication strategy.
- Renames, OU moves, and delete-recreate cases have been tested.
- Data placed into tokens is scoped by client and usage need.
- Sync reconciliation and post-import config change workflows exist.

Proper import lets Keycloak bridge centralized identity sources and applications while maintaining identity continuity, clear data ownership, and control over account lifecycle changes.