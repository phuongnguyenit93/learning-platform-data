# Mapping Claims, Attributes, and Groups from Providers

## Objectives and Context

In **Identity brokering**, Keycloak receives authentication results from an external identity provider, creates or links a user, and then issues an identity to its applications. Beyond validating tokens/assertions, the system must decide which data enters the profile, which data can inform authorization, and which data must not be accepted.

Mapping is not merely renaming a field. A `groups` claim can carry organizational membership; an overwritten attribute can change a tenant; a role assigned from untrusted data can open administrative privileges. Therefore, mappers must be designed as a data and authorization contract between two systems.

This lesson focuses on Keycloak, OIDC/SAML, and general identity management principles, independent of application programming languages or frameworks.

After this lesson, learners will be able to:

- Distinguish mappers importing data from an IdP from mappers issuing data to a client.
- Design clear data sources, data types, and normalization rules.
- Choose appropriate sync modes and evaluate permission updates/revocation.
- Map external groups into internal groups/roles using allowlists.
- Test missing data, multiple sources, account linking, and unintended privilege escalation cases.

## 1. Three Data Layers in a Single Login

```mermaid
flowchart LR
    I[OIDC claim or SAML attribute from IdP] --> B[Identity provider mapper]
    B --> U[Profile, roles, and groups in Keycloak]
    U --> P[Client scopes and protocol mappers]
    P --> A[Token/assertion sent to application]
```

The three layers serve distinct purposes:

1. **Data from the IdP:** information issued by a specific provider in a validated transaction.
2. **Keycloak's user model:** attributes, roles, and groups stored or computed under identity management mechanisms.
3. **Data issued to applications:** selected claims/attributes tailored for a specific client and purpose.

A claim appearing in an IdP token does not automatically appear in the token Keycloak issues to an application. Conversely, adding a protocol mapper to a client does not automatically import data from an IdP into the user's profile.

| Configuration | Input | Output | Conceptual Location |
|---|---|---|---|
| Identity provider mapper | Claims/attributes provided by external IdP | Attributes, roles, groups, or broker processing data | Realm's identity provider configuration |
| Protocol mapper | Data Keycloak can supply | OIDC claims or SAML attributes for client | Client scope/client per configuration |
| User federation mapper | Data from linked user stores like directories | User model per provider | User federation configuration |

Do not substitute one mapper type for another just because they share an attribute name field. Identity brokering and user federation have different data lifecycles.

## 2. Validate the Source Before Trusting Values

Mappers should only process data received from properly validated OIDC/SAML flows. Signatures, issuer, audience, expiration, and transaction binding remain foundational; mappers cannot fix a misconfigured trust relationship.

Next, determine **what the IdP has authority to assert**. A provider may be trusted to prove a user logged in yet lack authority to determine admin roles on the learning platform.

Examples:

| Data | Potentially Suitable Source | Decision Needed |
|---|---|---|
| Display name | Corporate IdP or user per policy | Should it overwrite names edited locally by users? |
| Email | Approved identity source | Trust verification status? Use as recovery channel? |
| Organizational unit | Directory managed by organization | Can users edit that field themselves at the IdP? |
| Employee groups | Authoritative membership system | Is data complete, truncated, and governed by revocation lifecycle? |
| Platform admin roles | Controlled governance workflow | Should this ever come from that IdP at all? |

A validly signed attribute can still be self-entered by users at the source. If anyone can set `department = "Security"`, that value must not serve as proof of belonging to the security team.

## 3. Define a Mapping Contract Before Configuring

Each field needs a description of source, type, purpose, and lifecycle—not merely a pair of names "claim A to attribute B."

| Contract Field | Example |
|---|---|
| Source | IdP alias `workforce`, confirmed issuer |
| Claim/attribute name | `department_code` |
| Data type | Single string, belonging to valid unit code list |
| Target | User attribute `departmentCode` |
| Authority | Corporate IdP is the authoritative source |
| Normalization | Trim leading/trailing whitespace per contract; do not arbitrarily alter codes |
| When missing | Grant no new permissions; handle profile per chosen policy |
| When changed | Update on eligible broker logins |
| Who may edit locally | Authorized admins only, or read-only per policy |
| Receiving clients | Only clients with a business need for this field |

Separate display attributes from attributes driving authorization. A human-readable group name can change, whereas an organization-managed external group ID is usually better suited for stable rules.

### Do Not Use Email as the Default Linking Key

In OIDC, `sub` is meaningful within the issuer's context. Emails can change, be recycled, or remain unverified. In SAML, agree on a NameID or identifier attribute with appropriate stability.

Mapping email into a profile does not authorize automatically merging two users sharing an email. First login and account linking policies must be designed separately, with required proof of account control.

## 4. Reading Data Types Properly from OIDC and SAML

### 4.1. OIDC: Claims Can Be Scalars, Arrays, or Objects

Example data from an IdP:

```json
{
  "iss": "https://idp.example.net/realms/workforce",
  "aud": "learning-broker",
  "sub": "external-subject-019",
  "name": "Nguyen Thi Lan",
  "email": "lan@example.net",
  "email_verified": true,
  "department_code": "TRAINING",
  "external_groups": [
    "grp-instructors",
    "grp-catalog-editors"
  ]
}
```

`external_groups` here is a claim agreed upon by both sides. There is no universal meaning for claims named `groups` across all IdPs.

Check whether data resides in the ID token, UserInfo, or whichever source the broker actually reads. Seeing a claim in an IdP's access token does not prove Keycloak's mapper reads it from there. Requested scopes toward the IdP and client configuration registered at the IdP can dictate which claims are issued.

For arrays and nested structures, check the syntax supported by the mapper type. Do not assume dotted names act as JSONPath, do not assume string comparisons iterate every element, and do not join arrays into comma-separated strings to treat as permission lists.

### 4.2. SAML: Distinguish Attribute Names and Values

An assertion can hold attributes with `Name`, `FriendlyName`, and multiple `AttributeValue` entries. Keycloak mappers must select the right name field per configuration type; a readable `FriendlyName` is not always the identifier the mapper actually uses.

A multi-valued attribute like groups should not accidentally take only the first value. Test:

- Missing attribute.
- Attribute present with no matching values.
- Single or multiple values.
- Values with namespaces, DNs, or full paths.
- Type and format variations across user populations.

Avoid overly broad substring matching. `CN=CourseEditors,OU=Groups,...` and `CN=CourseEditors-Archive,OU=Groups,...` may imply different permissions; use explicit matching rules rather than looking for `CourseEditors` anywhere in the string.

## 5. Creating Mappers in Keycloak

In the Admin Console, select the right realm, open the identity provider, and navigate to **Mappers**. Mapper type names, input fields, and supported modes can vary by version/protocol/provider; verify against your deployment's capabilities.

Common types include importing attributes from claims/attributes, assigning fixed attributes or roles, and assigning roles conditionally based on incoming data. Group mapping may have dedicated mapper types depending on version/provider. Do not assume every OIDC mapper has an exact SAML counterpart with identical semantics.

Procedure for each mapper:

1. Pick a clear, purposeful name such as `workforce-department-to-profile`.
2. Select the mapper type matching the source and target.
3. Enter the exact claim or SAML attribute name.
4. Select the prepared target attribute/role/group.
5. Choose a sync mode supported by the mapper.
6. Test with valid, missing, wrong-type, and disallowed values.
7. Inspect the effective profile and permissions after login—not merely that the form saved successfully.

For role mappers, distinguish realm roles from client roles; identical names across both namespaces do not make them the same role. If a mapper assigns a composite role, inspect every permission pulled in by that composite.

### Hardcoded Assignments Need Proper Understanding

A hardcoded role may suit a baseline permission label for all users from an approved IdP. However, hardcoding an admin role for every user of a provider can turn account-creation rights at that IdP into platform admin rights.

Any fixed assignment must reflect actual trust scope, never the assumption that "logging in at a corporate system grants all internal permissions."

## 6. Choosing a Sync Mode

Keycloak provides identity provider sync modes and per-mapper overrides where supported. Common names include `IMPORT`, `FORCE`, `LEGACY`, and inheriting the provider-level mode.

| Mode | Directional Meaning | What Still Needs Verification |
|---|---|---|
| `IMPORT` | Imports data during user import per broker lifecycle | How existing/linked users are handled; whether data updates later |
| `FORCE` | Updates per IdP data on broker logins processed by the mapper | Specifically what the mapper updates, adds, or removes when values are missing/changed |
| `LEGACY` | Preserves legacy compatibility behavior of the mapper | No uniform semantics replacing testing the specific mapper |
| Inherit | Uses provider-level mode if supported by mapper | Which mappers are impacted by changing the provider setting |

Do not interpret `FORCE` as real-time synchronization. It usually operates during a processed broker login, not as a continuous stream watching every IdP change. A user simply refreshing a Keycloak token or continuing an application session may not trigger external IdP mappers.

Nor assume `FORCE` always means "replace all groups with the exact new list." Removal, retention, or update behavior depends on mapper type and version. Test separately for single attributes, multi-valued attributes, roles, and groups.

### A Crucial Question: Who Retains Edit Rights?

If the IdP is authoritative for `departmentCode`, letting users edit it locally can cause conflicts or privilege escalation paths. If users are allowed to customize their display name in Keycloak, forced overwrites from the IdP on every login can erase valid edits.

Configure attribute edit permissions in User Profile and admin UIs per policy. Do not rely on hiding a field in one form if APIs or other update paths still allow edits.

## 7. Mapping External Groups to Internal Groups

Groups in Keycloak organize memberships and can carry role mappings. Adding someone to a group can therefore indirectly grant multiple permissions.

A safe design uses a finite mapping table:

| Accepted External Group ID | Target Group in Keycloak | Intended Permissions |
|---|---|---|
| `grp-instructors` | `/Learning/Instructors` | Instructor permissions per the group's roles |
| `grp-catalog-editors` | `/Learning/CatalogEditors` | Approved catalog editor client role |
| Any other value | Do not auto-create groups / grant no permissions | No extra permissions from this rule |

Paths in the table are illustrative design names. During implementation, select the exact group object and control name/path changes per mapper support.

### Do Not Import Every Group into Every Permission

Avoid a generic rule like:

```text
For each groups value from IdP:
    find or create a group with the same name in Keycloak
    add user to that group
```

Such a rule can create unwanted groups, collide with existing groups, and accidentally drop users into high-privilege structures. If business needs require dynamic group provisioning, design separate namespaces, ownership, allowlists, count limits, and deletion rules; that is lifecycle governance, not mere claim renaming.

### Implementation Options by Version Capability

If your version/provider supports a suitable claim/attribute-to-group mapper, create explicit conditional rules targeting existing groups. If not supported, use governed provisioning or supported extensions, or model permissions via role mappers when that accurately fits business needs.

Assigning a role is not equivalent to creating group membership. If applications rely on groups to organize data, reporting, or scope control, do not treat roles as an equivalent replacement without updating the business contract.

## 8. Evaluate Effective Permissions, Not Only Direct Assignments

Groups can sit inside hierarchies and inherit associated role mappings per Keycloak's model. Composite roles can contain other roles. Default permissions can also be granted outside mappers.

Hence, checking that "the mapper only assigns one group" does not prove a narrow permission scope.

Verify:

- Direct user roles.
- Roles from groups and related hierarchies.
- Roles pulled in via composites.
- Default roles/default groups at user creation.
- Client roles issued per scopes and client config.
- Final authorization decisions by the application.

Specifically restrict mapping from external IdPs into realm admin roles or user/client management permissions. An admin role can appear indirectly inside groups/composites; blocking just the string `admin` is not enough.

For instance, `/Learning/CatalogEditors` should hold only approved catalog editing permissions. If someone later adds an admin role to that group, the existing mapper could elevate all synced users. Thus, changing target groups/roles requires impact review just like changing mappers.

## 9. Missing, Empty, Partial, and Invalid Attributes

These four states are not equivalent:

| State | Example | Risk if Mishandled |
|---|---|---|
| Claim absent | Token lacks `external_groups` | Could stem from missing scope, config drift, or no data |
| Empty list | `external_groups: []` | May confirm zero group memberships if contract specifies so |
| Partial list | IdP caps group count or requires supplementary queries | Could falsely revoke or under-grant if treated as complete |
| Wrong type / invalid | `external_groups: "all-users,admins"` when contract expects array | Could be misparsed into unintended permissions via naive string splitting |

The contract must specify when a group set is complete and what happens when complete data cannot be fetched. For sensitive permissions, never grant new privileges simply because data could not be verified. Retaining old privileges versus denying access during failures must be decided explicitly by risk level, not left to accidental mapper behavior.

Do not equate "claim not seen" with "user was removed from all groups" unless the source guarantees that contract. Conversely, do not keep admin permissions forever because every failure is interpreted as needing no update.

Test and monitor to detect schema, scope, or provider limit changes before they become widespread authorization bugs.

## 10. Permission Revocation and Limits of Login-Time Sync

Suppose an instructor is removed from `grp-catalog-editors` at the IdP at 10:00. If the mapper runs only on broker login, this change may not reach Keycloak immediately. Already-issued application tokens and local sessions are separate layers as well.

Understand the timeline:

```text
Membership change at IdP
    -> next qualifying broker login / sync
    -> Keycloak roles/groups updated per mapper
    -> new token or permission data reaches application
    -> application enforces new authorization decision
```

A Keycloak token refresh does not guarantee the external IdP is queried again. A user continuing an SSO session does not guarantee mappers processed fresh data either.

If rapid revocation is required, supplementary designs include provisioning, lifecycle events, administrative permission/session revocation, or appropriate permission checks. Choices must match real deployment capabilities.

Self-contained tokens already issued may continue being accepted by resource servers until expiration if systems check only signatures and timestamps. Align token lifetimes, session mechanisms, and revocation requirements with applications instead of expecting a group change to propagate everywhere instantly.

## 11. Multiple Sources and Ownership Conflicts

A Keycloak user may link multiple IdPs or also have admin-edited data. If two mappers write to the same attribute, the result can depend on the most recent login and sync mode.

For example:

```text
Enterprise IdP A -> departmentCode = TRAINING
Partner IdP B    -> departmentCode = PARTNER
```

Without a precedence policy, a user could alter organizational context simply by picking a different login route.

Ways to reduce conflicts:

- Pick one authoritative source per critical attribute.
- Separate attribute names by purpose when retaining multiple sources is genuinely needed.
- Never use a user-editable attribute as input for sensitive roles/groups.
- Define policies for adding or removing IdP links.
- Test both newly created users and pre-existing users linked later.

### Role/Group Ownership Is Not Self-Evident

A role can be assigned directly by an admin, via a group, or by a mapper. Do not assume every assignment source carries a separate tag that mappers respect during removal.

If the same role/group is managed by both mappers and admins, an update mode might strip locally granted permissions or retain permissions meant to be revoked. Specific behavior depends on the mapper and role/group relations.

Separate management scopes using dedicated intermediate groups/roles with clear update rules. Also test granting permissions locally and logging back in via the broker. Do not rely purely on names like `managed-by-idp` if no mechanism actually enforces that ownership.

## 12. Mapping Example for a Learning Platform

The platform has corporate IdP `workforce`. The goal is updating display info and granting only approved learning permissions.

Design contract:

| Source | Target | Policy |
|---|---|---|
| `name` | Display name per profile model | Managed by corporate source; restrict local edits |
| `department_code` | `departmentCode` | Accept only valid unit codes |
| `email` | User email | Separate email policy; no auto-merging accounts |
| `email_verified` | Verification status per broker trust config | Trust only when IdP and verification flow meet standards |
| `external_groups` contains `grp-instructors` | `/Learning/Instructors` | Map only allowlisted values |
| `external_groups` contains `grp-catalog-editors` | `/Learning/CatalogEditors` | Group holds only approved business client roles |
| Other values | No extra permissions | Do not create arbitrary roles/groups |

This table describes policy, not a guarantee that every row uses the same built-in mapper type. Choose appropriate mapper types or provisioning mechanisms per version.

Implementation steps:

1. Create target groups/roles and verify effective permissions.
2. Confirm actual claims using test accounts both inside and outside each group.
3. Create attribute mappers and role/group mappers per supported features.
4. Select sync modes per data type; avoid one-size-fits-all defaults.
5. Test first login, repeat login, and pre-existing accounts after linking.
6. Remove a user from an external group and verify when permissions are revoked per design.
7. Verify clients receive only needed claims; do not leak all external group IDs unnecessarily.

If a user carries `external_groups: ["realm-admin"]`, the system does not auto-grant admin rights. Only explicitly declared external group IDs take effect.

## 13. Issuing Data to Applications After Mapping

Once data is in Keycloak, review client scopes and protocol mappers. Do not send every user attribute, group, and role to every client.

Questions to answer:

- Which client needs `departmentCode` and why?
- Are group names needed, or only normalized business permissions?
- Do claims belong in the ID token, access token, UserInfo, or SAML assertion per config?
- Do group formats use full paths, and do applications parse them properly?
- Do multi-valued attributes preserve array types or get flattened into strings?
- Which values could expose personal data or organizational structure?

An application needing the `catalog-editor` role does not necessarily need every corporate IdP group. Normalizing permissions inside Keycloak reduces coupling to external names and structures.

Never treat absent claims as a reason to skip authorization checks. Applications must maintain clear contracts and default-deny business operations when required permission evidence is missing.

## 14. Testing Mappers Across the Lifecycle

### Data and Conditions

- Valid, missing, empty, wrong-type, and multi-valued claims/attributes.
- Values with casing differences, whitespace, delimiters, or special characters.
- Group IDs similar to but not exactly matching allowlisted values.
- Data located in ID token/UserInfo or SAML attributes differing from assumptions.
- Group lists truncated or requiring extra retrieval per IdP mechanisms.

### Sync and Linking

- Brand-new users, pre-existing Keycloak users, and users linking an additional IdP.
- First login and subsequent logins under each sync mode.
- Changing, deleting, or adding claims at the source and logging in again.
- User editing attributes locally before logging back in via broker.
- Same account logging in via two IdPs with differing values.
- Unlinking an IdP and verifying which attributes/permissions remain per policy.

### Permissions and Revocation

- Groups with inherited/composite roles and default roles.
- Locally assigned roles/groups overlapping with mapper targets.
- Disallowed external groups or groups named like admin privileges.
- User removed from source group while retaining old sessions and tokens.
- Clients receiving exact data types and permission sets post-mapping.

Record Keycloak version, provider, mapper type, sync mode, inputs, and effective permissions for each test. A mapper saving cleanly or appearing in a list is not proof that it handles the lifecycle properly.

## 15. Operations and Change Management

Mappers are configurations affecting authorization. Track changes on both sides: IdP schemas/scopes/groups and Keycloak mappers/groups/roles.

Before modifying an active rule:

1. Identify users and clients potentially impacted.
2. Test in a suitable environment with representative test data.
3. Compare effective attributes and permissions before and after.
4. Determine whether users who have not logged in again need updates.
5. Prepare configuration rollback and remediation for already-altered data/permissions.

Rolling back an old mapper does not automatically undo every role/group already assigned or removed. Know the data impact and keep a separate remediation plan.

Logs should include correlation IDs, provider aliases, and necessary result types while avoiding raw tokens/assertions or personal group lists in routine logs. On widespread failures, first check whether source schemas, scopes, or group feeds changed rather than temporarily loosening mapper conditions.

## 16. Principles to Remember

- IdP mappers, user federation mappers, and protocol mappers are three distinct mechanisms.
- Validly signed claims are insufficient for granting permissions; the source must hold authority over that data.
- Mapping needs contracts for types, sources, normalization, missing data, and edit permissions.
- Use allowlists to translate external groups into internal groups/roles; avoid importing arbitrary names as permissions.
- Sync modes do not provide real-time synchronization and do not share identical remove/retain semantics across all mapper types.
- Inspect effective permissions from groups, composite roles, and defaults—not solely direct assignments.
- Revocation at the IdP, updating Keycloak, and invalidating application permissions are separate steps.
- When multiple sources write data, define clear authoritative sources and ownership scopes.
