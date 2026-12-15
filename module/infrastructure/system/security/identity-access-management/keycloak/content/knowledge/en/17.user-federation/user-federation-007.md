# LDAP Mappers for Name, Email, Groups, and Roles

A successful LDAP connection only proves Keycloak can reach the directory. For applications to receive accurate identities and permissions, Keycloak must also know which attribute is full name, which attribute is email, which objects represent groups, and which membership relationships convert into permissions. LDAP mappers perform that interpretation within User federation.

This lesson explains how to design and verify mappers for name, email, groups, and roles in Keycloak. The scope is centralized identity management, independent of the programming language or platform of applications using OIDC/SAML.

## 1. Placing LDAP Mappers in the Architecture

A typical data flow has three layers:

```mermaid
flowchart LR
    L[(LDAP or Active Directory)] -->|LDAP Mapper| U[Users, Attributes, Groups, and Roles in Keycloak]
    U -->|Protocol Mapper and Client Config| T[OIDC Token or SAML Assertion]
    T --> A[Application Checks Identity and Permissions]
```

LDAP mappers belong to the User Federation provider. They map the directory model into Keycloak's user model, or support write-back when configuration allows.

Protocol mappers belong to client/client-scope protocol configuration. They determine which Keycloak data goes into tokens or assertions. Therefore:

- An email appearing on a Keycloak profile does not prove applications receive the email claim in every token type.
- Synced groups do not mean tokens automatically contain full group paths.
- A role existing in the realm does not mean every client receives that role.
- Having a role claim in a token does not replace applications verifying signatures, issuer, audience, expiration, and appropriate permissions.

When troubleshooting, inspect each layer sequentially to determine whether data is wrong in LDAP, wrong in Keycloak, or merely missing from tokens.

## 2. Design from Schema and Data Ownership

Do not start by copying mappers from another environment. First, determine the actual schema and the scope permitted for synchronization.

A sample design table:

| Business Meaning | Common LDAP Attribute | Target Field in Keycloak | Questions to Answer |
|---|---|---|---|
| Username | `uid`, or `sAMAccountName` in many AD setups | Username | Is it unique within provider/realm scope? Can it change? |
| Given name | `givenName` | First name | Is it mandatory, does it support Unicode? |
| Surname | `sn` | Last name | Does data follow organizational conventions? |
| Email | `mail` | Email | Can it be multi-valued? Who may edit it? |
| Group name | `cn` of group object | Mapped group or role | Could name scopes collide? |
| Group membership | `member`, `uniqueMember`, `memberUid`, or user-side membership info | User–group/user–role relation | Are values DNs or identifier names? Are there nested groups? |

These are common examples, not a mandatory schema. A directory may use custom attributes or different naming conventions.

Also distinguish three concepts:

- **Username** is the value users enter and may change per policy.
- **DN** is the object's location/distinguished name in the LDAP tree; moving OUs or renaming can change DN.
- **Stable object identifier** helps the provider link the same user across reads. Keycloak has LDAP identifier settings per directory type; do not replace it with email or full name merely because those values are human-readable.

LDAP mappers for names are not tools to redefine a user's stable identity.

## 3. Attribute Mappers for Names and Email

### 3.1. Reading a User Attribute Mapper

For mappers mapping user attributes, key decisions typically include:

| Decision | Meaning |
|---|---|
| LDAP Attribute | Source field name, such as `givenName` or `mail` |
| User Model Attribute | Target field, such as first name, last name, or email |
| Read Only vs. Writable | Whether the mapper participates in updating LDAP |
| Always Read Value From LDAP | When reading profiles, whether to read live from LDAP rather than relying solely on local stored values |
| Is Mandatory in LDAP | Whether the directory requires the attribute to exist when writing/creating objects |

Exact labels and options depend on version and mapper type. Read them alongside the provider's edit mode, import config, and LDAP schema. You cannot simply toggle a switch on a mapper to bypass a read-only provider or restricted LDAP permissions.

### 3.2. Separate `givenName` and `sn` Instead of Guessing from `cn`

Suppose LDAP contains:

```ldif
 dn: uid=linh.nguyen,ou=people,dc=example,dc=org
 uid: linh.nguyen
 givenName: Linh
 sn: Nguyễn
 cn: Nguyễn Linh
 mail: linh.nguyen@example.org
```

Leading spaces in the example are purely for presentation; this is illustrative data, not a ready-to-import file.

Desired mapping design:

```text
LDAP givenName  → Keycloak first name = Linh
LDAP sn         → Keycloak last name  = Nguyễn
LDAP mail       → Keycloak email      = linh.nguyen@example.org
```

Do not assume splitting `cn` on spaces reliably derives first and last names. Personal names can have multiple parts, varying orderings, or non-ASCII characters. If the directory only provides full name, define a clear rule; a full-name mapper must also be verified against real data and intended write directions.

After creating a provider, inventory the pre-created mappers. Adding extra mappers writing to the same field can cause unpredictable behavior or leave operators unsure which mapper dictates the final value.

### 3.3. Email Needs Value and Trust Policies

The `mail` attribute may be missing, multi-valued, or non-unique depending on schema and data quality. Before using email for login or account recovery, determine:

- Which value to choose if the attribute holds multiple values.
- Whether duplicate emails are permitted across users in the realm.
- Whether email can be edited by users themselves or a broad admin group.
- When an employee changes name or unit, which workflow updates email.
- Whether applications identify users by stable subject or mutable email.

An email sourced from LDAP does not prove the address is verified per every application's requirements. Email trust policy and email-verified status must reflect how the organization provisions, controls, and confirms addresses. Do not force verified status just to get past a failing login flow without reviewing the data source.

### 3.4. Write Paths Depend on Both Provider and Mappers

For example, the organization wants HR to always govern email:

```text
Authoritative source: LDAP
Provider: READ_ONLY
Mapper mail: read-only; read option aligned with update requirements
Actions in Keycloak: disallow editing LDAP email via self-service flows
```

If switching to writable to allow editing phone numbers, do not open every profile field for writing as a side effect. Maintain separate policies for email, username, and sensitive attributes.

If using unsynced, local edits can differ from LDAP. However, mappers configured to prioritize LDAP reads can still affect displayed values. Verify the combined configuration rather than inferring from the edit mode name alone.

## 4. Group LDAP Mapper: Mapping Membership Relationships

A group mapper needs to know both where to find groups and how to identify members. Knowing only group name `cn` is insufficient.

### 4.1. Two Common Membership Models

**Groups storing member DNs:**

```text
Group DN: cn=finance,ou=groups,dc=example,dc=org
Object class: groupOfNames
Name attribute: cn
Membership attribute: member
Member value:
  uid=linh.nguyen,ou=people,dc=example,dc=org
```

Here, `member` contains a DN. The mapper must understand that value type to match it to users.

**Groups storing member identifier names:**

```text
Group DN: cn=linux-users,ou=groups,dc=example,dc=org
Object class: posixGroup
Membership attribute: memberUid
Member value: linh.nguyen
User comparison attribute: uid
```

Here, `memberUid` contains an identifier value, not a DN. Configuring the mapper for DN mode can allow users to import normally while receiving no groups at all.

Another model is `groupOfUniqueNames` with `uniqueMember`. With Active Directory, relationships typically involve group objects, the `member` attribute, and `memberOf` info on the user side. You cannot rename attributes arbitrarily and assume identical semantics.

### 4.2. Settings That Must Align Together

| Component | Example | Failure When Misconfigured |
|---|---|---|
| Groups DN | `ou=groups,dc=example,dc=org` | Groups not found or scanned too broadly |
| Group object classes | `groupOfNames`, `posixGroup`, `group` | Wrong object types matched or groups missed |
| Group name attribute | `cn` | Empty names, wrong names, or collisions |
| Membership attribute | `member`, `uniqueMember`, `memberUid` | Groups exist, but zero members |
| Membership attribute type | DN or identifier value | Users fail to match groups |
| Membership user LDAP attribute | e.g. `uid` when members store UIDs | Members misidentified |
| Scope/filter | Only groups for target apps or units | Over-importing and increased authorization risk |
| Target group location in Keycloak | A dedicated branch, e.g. `/directory` | Collisions with Keycloak-managed groups |

Logical illustrative configuration:

```text
Mapper: ldap-corporate-groups
Group source: ou=groups,dc=example,dc=org
Object class: groupOfNames
Group name: cn
Membership: member
Membership type: DN
Keycloak target branch: /directory
LDAP write permission: disallowed
```

This is not a raw REST payload to send directly. Actual values must match your schema, version, and admin UI.

### 4.3. Nested Groups Require Explicit Semantics

Suppose:

```text
finance-readers
└── member is group finance
    └── member is user linh.nguyen
```

There are at least three distinct questions:

1. Is the user a direct member of `finance-readers`?
2. Are they an indirect member when considering nested relationships?
3. Will Keycloak represent that relationship as a group tree or as derived memberships?

The answer depends on LDAP structure, query strategy, and mapper choices. A single `memberOf` attribute does not automatically supply all transitive relationships. In AD, some relationships like primary group are also not represented like standard `memberOf` lists.

If enabling recursive resolution or preserving nested group hierarchy, verify both accuracy and query cost. Deeply nested structures, circular references, or large groups can increase latency and directory round-trips.

Do not assume a group sitting under a particular OU in LDAP automatically makes it a child of a corresponding OU in Keycloak's group tree. Object organization structure and membership relationships are two distinct concepts.

## 5. Role LDAP Mapper: Turning Directory Data into Permissions

A role mapper uses LDAP data to associate users with roles in Keycloak. A common pattern uses LDAP groups to represent permissions, then maps those objects or relationships to roles.

Distinguish between:

- **Keycloak groups** organize users and can carry attributes and role mappings.
- **Realm roles** represent roles at realm scope.
- **Client roles** belong to a specific client, suitable when permissions have meaning specific to that application.

Importing an LDAP group does not automatically create a role of the same name. Choose one of two clear designs.

### 5.1. Mapping LDAP Group → Keycloak Group → Application Role

Example:

```text
LDAP group: app-billing-viewers
        ↓ group mapper
Keycloak group: /directory/app-billing-viewers
        ↓ role mapping configured by authorization admin
Client role of billing-api: invoice-view
```

The advantage is decoupling organizational directory structure from exact application permission names. One group can hold multiple roles per approved policy. Renaming an application role does not necessarily require changing LDAP schemas or group names.

When using this model, both links must be managed: LDAP membership and role mappings on the Keycloak group. A group with accurate members but missing role mappings still leaves the application without expected permissions.

### 5.2. Mapping LDAP Data Directly to Roles

Logical example:

```text
Source: groups under ou=billing-access,ou=groups,dc=example,dc=org
Source role name: cn attribute
Membership: member containing DN
Target: client roles belonging to billing-api
```

Role mappers must target the right role scope: realm or target client. Do not confuse the client displayed in the UI with a free-form role name. Identical role names under two clients do not make them the same permission.

The direct model removes a mapping layer, but can tightly couple LDAP naming and management workflows to application permissions. It also opens a major privilege-granting path: anyone who can alter source group membership can influence permissions Keycloak issues.

### 5.3. Blocking Unintended Privilege Grants

Do not map all enterprise groups to application roles merely for convenience. In particular, never let uncontrolled group names dictate realm administrative privileges.

Example of a clearly scoped design:

| LDAP Source | Keycloak Target | Who May Manage Membership |
|---|---|---|
| `app-billing-viewers` in designated branch | `billing-api:invoice-view` | Billing access administration team |
| `app-billing-approvers` in same branch | `billing-api:invoice-approve` | Accountable authorization approval workflow |
| General department groups | Organizational groups in Keycloak, if needed | Directory administration per policy |

Do not infer that finance department members automatically have invoice approval rights unless that policy exists. Organizational attributes and transactional permissions must be connected through deliberate authorization decisions.

## 6. Reading Mapper Modes Together with Provider Edit Mode

Group and role mappers may offer modes such as `LDAP_ONLY`, `READ_ONLY`, or `IMPORT`, depending on mapper type and version. These are mapper-level settings, not the three provider-level edit modes `READ_ONLY`, `WRITABLE`, and `UNSYNCED`.

Meanings to review:

| Mapper-Level Management Approach | Behavioral Model to Understand |
|---|---|
| LDAP stores membership relationships | Relationships are read from LDAP; edits may write back to LDAP if the entire configuration permits |
| Read LDAP merged with local data | Can merge external source memberships with Keycloak local ones; adding local permissions does not mean LDAP changed |
| Import memberships into local data | Relationships are brought into Keycloak via supported import/sync flows; define when source data is re-read |

In a read-only mode that merges data, deleting a local relationship cannot guarantee removing a permission still coming from LDAP. Conversely, removing a member in LDAP does not necessarily remove a role assigned directly in Keycloak.

Example:

```text
User holds invoice-view from:
  1. Group mapped from LDAP
  2. Role assigned directly in Keycloak

Remove user from LDAP group
→ permission source #1 disappears once update is observed
→ permission source #2 remains
```

When revoking permissions, inventory all grant sources: direct roles, groups, composite roles, and mappers. Checking only a single LDAP group can lead to false conclusions.

Do not select modes with LDAP write paths if provider, bind permissions, or governance processes forbid it. Enabling write permission in one layer does not ensure remaining layers are compatible.

## 7. Import, Sync, Cache, and Tokens Create Distinct Timelines

A change in LDAP passes through multiple milestones:

```text
T0: LDAP changes group membership
T1: Keycloak reads or syncs the change
T2: Effective user/permission data in Keycloak reflects the change
T3: New token issued with corresponding claims
T4: Application receives and checks the new token
```

These timestamps may be close together or far apart depending on configuration. Never promise "removing a group revokes access immediately" without measuring the entire path.

Points to distinguish:

- Syncing the list of groups/roles and updating a user's memberships are not always the exact same operation.
- Imported users may need to be read or synced via appropriate mechanisms for source changes to appear.
- Mappers may query LDAP on access or rely on local data, depending on mode.
- Caching causes results to temporarily differ from the latest LDAP data.
- Already-issued tokens hold claims as of issuance time; editing LDAP does not alter signed tokens.

For sensitive permissions, combine token policies, sessions, and access revocation workflows. Syncing LDAP mappers is one part of the workflow, not the entire revocation mechanism.

## 8. Step-by-Step Deployment Workflow

### Step 1: Select Test Accounts with Representative Data

Prepare cases:

- User with Vietnamese characters and full name.
- User missing email or having policy-invalid email data.
- User belonging to a direct group.
- User belonging to nested groups if the organization uses them.
- User belonging to no permission groups.
- User belonging to two identically named groups in different LDAP branches, if the directory permits that situation.

Do not use production admin accounts to test unverified permission mappings.

### Step 2: Lock the Mapping Contract

Document for each mapper:

```text
Mapper name:
Mapper type:
Source DN/scope:
Object class and filter:
Source attribute:
Target field or scope:
Membership relation and value type:
Authoritative source:
Write permitted or not:
Update mechanism and latency requirement:
```

A short contract like this lets LDAP and Keycloak administrators align on one model rather than comparing UI screenshots.

### Step 3: Configure Attributes First, Permissions Second

Start with full name and email to verify the right users are found. Then add groups in a narrow scope. Only map roles after confirming accurate membership relationships.

If using local data alongside LDAP, dedicate a clear group branch for the directory source to reduce naming collisions or accidental edits to Keycloak-managed groups.

### Step 4: Inspect Data Inside Keycloak

Inspect the test account's profile, group memberships, and effective roles. Do not stop upon seeing groups or roles created: verify the right users receive the right relationships.

For roles, distinguish directly assigned roles from roles inherited via groups or composites. This is especially critical when testing permission revocation.

### Step 5: Verify Protocol and Application

Fetch a new token or assertion through a properly configured test client. Verify claims against actual intent:

```json
{
  "given_name": "Linh",
  "family_name": "Nguyễn",
  "email": "linh.nguyen@example.org",
  "resource_access": {
    "billing-api": {
      "roles": ["invoice-view"]
    }
  }
}
```

This is an illustrative snippet of an OIDC token payload. Claims appear only if client scopes, protocol mappers, and token issuance configs allow; it is not a guaranteed structure for every token. SAML uses corresponding attribute/assertion settings.

Applications must consume the right token type and check permissions belonging to the right client, rather than searching for an arbitrary role string anywhere in JSON.

### Step 6: Test Changes and Revocation

Rename, change email, and add then remove LDAP memberships. Measure time until Keycloak and new tokens reflect changes. Also test temporary LDAP unreachability and insufficient read rights to observe how errors surface.

## 9. Mapper Verification Matrix

The table below is a verification plan, not executed results:

| Scenario | Outcome to Verify |
|---|---|
| `givenName` and `sn` contain Unicode | Name in profile and token is not reversed or garbled |
| Empty `mail` | Import/login/profile flows behave per chosen policy |
| Multi-valued `mail` | Used value is the agreed one, not relying on ordering assumptions |
| Two mappers targeting email | Conflict caught and clean source design preserved |
| Group with DN `member` | Correct user gets group; no confusion with users sharing display name |
| Group with `memberUid` | Comparison attribute matches; UID not parsed as DN |
| Nested groups | Direct and indirect permissions match policy |
| Same group name in two branches | No out-of-scope privilege grants or target collisions |
| Remove an LDAP member | Permission drops within measured timeframe; verify local grants too |
| Profile edit in read-only | No policy-violating LDAP writes occur |
| Edit in writable lacking LDAP permissions | Clear failure, no fake update success reported |
| Group present in Keycloak, missing from token | Inspect protocol mappers/client scopes separately |
| Old token still holds role | Distinguish updated data from issued token lifecycle |

Record results by test case, relevant config, operation timestamp, and observations per layer. Keep passwords, live tokens, and unnecessary personal data out of test reports.

## 10. Troubleshooting by Symptom

| Symptom | Hypotheses to Check First |
|---|---|
| User exists but lacks name/email | Wrong attribute name, missing source data, duplicate or mis-targeted mapper |
| Group exists but user is not a member | Wrong membership attribute, wrong DN/UID type, or query scope |
| Only direct groups appear | Query strategy does not resolve nested relationships as required |
| Too many groups or roles imported | Groups/Roles DN and filters too broad |
| Edited in Keycloak and old value came back | LDAP source still takes precedence, read-only mapper, or sync overwrote source data |
| User retains permissions after leaving LDAP group | Cache, sync timing, old token, or another grant source |
| Role exists in Keycloak but missing in token | Client scope, protocol mapper, role scope, or token type |
| Renaming/moving object spawns a new user | Check stable identifier config and federation links, not just name mappers |

Do not bulk-modify mappers simultaneously before isolating the failing layer. One small change can impact login, profile info, and permissions across multiple applications.

## 11. Long-Term Operational Principles

Mappers are part of security configuration and must be governed like other authorization decisions:

- Limit bind account permissions to the read/write scope actually needed.
- Scope branches and filters so an entire directory is not accidentally pulled into the realm.
- Monitor query errors, sync failures, latency, and anomalous spikes in user/group/role counts.
- Benchmark performance with large groups and nested hierarchies before expanding scope.
- Re-verify mappers after schema changes, vendor switches, edit mode changes, or system upgrades.
- Maintain a permission-source table so revocation never relies on an administrator's memory.

A correct LDAP mapper does more than populate a few profile fields. It preserves identity semantics, accurately models memberships, and delivers permissions to the right applications from a clearly defined authoritative source.