# Directory Schema in IAM: Attribute Structure, Object Classes, and Identity Lifecycle Management

A **directory schema** is the set of rules defining **which objects can be stored in a directory, which attributes each object has, what data types and comparison rules apply, and which attributes are mandatory or optional**. In directories using LDAP (*Lightweight Directory Access Protocol*), the schema ensures applications, administrators, and synchronization systems agree on the meaning of users, groups, devices, organizations, and identity relationships.

The schema is foundational to a **directory service**, yet it is not the entire access management model. A schema may declare that the `member` attribute lists member DNs of a group, yet **does not prove** those members are authorized to access a sensitive API; that decision also depends on group-to-role mappings, RBAC/ABAC, application policies, timing, and context.

This lesson belongs to the **Directory service** chapter of module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`. It connects directory schemas with HR data, IdP, SSO, SCIM, account provisioning/deprovisioning, and the **Joiner–Mover–Leaver (JML)** model. The goal is to design identity data accurate enough for provisioning, lookup, reconciliation, and auditing while reducing residual access when users change roles or leave the organization.

After this lesson, you will be able to distinguish **DIT, entry, DN/RDN, attribute type, and object class**; read `MUST`/`MAY` models; design user/group entries; explain differences between generic LDAP and Active Directory; analyze schema impacts on SCIM sync and IAM lifecycles; and define safe schema extension and migration processes.

## 1. How Do Directory, Schema, and DIT Differ?

A **directory** is a service storing and looking up identity data under a structural model. The **Directory Information Tree (DIT)** is the hierarchical tree of **entries**. The **schema** defines which entry types and attributes are permitted. **Directory ACLs/application policies** govern who can read/edit data and how that data is used to grant access.

| Concept | Role | Example |
| --- | --- | --- |
| **Directory service** | System storing, searching, and serving directory data | LDAP directory, Active Directory |
| **DIT** | Organizes entries into a tree | `dc=example,dc=org` with `ou=People`, `ou=Groups` branches |
| **Entry** | A data object at a position in the tree | Employee record, access group, or organizational unit |
| **Distinguished Name (DN)** | Name distinguishing the entry's position in the tree | `uid=an.nguyen,ou=People,dc=example,dc=org` |
| **Relative Distinguished Name (RDN)** | Component naming the entry relative to its parent | `uid=an.nguyen` |
| **Attribute** | Attribute name paired with one or more values | `mail: an.nguyen@example.org`, `cn: An Nguyen` |
| **Object class** | Rule set specifying what kind of entity an entry represents | `inetOrgPerson`, `groupOfNames` |
| **Schema** | Defines attribute types, object classes, and data rules | `cn` has syntax and matching rules; `person` requires `cn`, `sn` |
| **Access control** | Protects read, modify, search, and authentication operations | Helpdesk can view certain attributes but cannot edit privileged roles |

An example tree:

```text
dc=example,dc=org
├── ou=People
│   ├── uid=an.nguyen
│   └── uid=binh.tran
├── ou=Groups
│   ├── cn=crm-readers
│   └── cn=finance-approvers
└── ou=Services
    └── uid=svc-report-sync
```

This is only an **illustrative DIT layout**; not every directory uses the same branches. A system may use `cn=` for users, OUs by organization, or another structure. **Never infer roles or permissions from OU placement by default**: permissions must be calculated from governed policies and mappings.

### Is the DN an Immutable User ID?

**Never assume a DN is an immutable identity key.** When an entry changes its RDN or moves to another OU, its DN can change—for example, from `uid=an.nguyen,ou=People,...` to `uid=an.nguyen,ou=Contractors,...` after a lifecycle change. If an application binds accounts by DN without handling renames/moves, it can create duplicate accounts or break links.

In IAM design, use a **stable identifier** provided by an authoritative system while storing mappings to IdP/app accounts. Some directories provide their own IDs such as `entryUUID` in certain LDAP implementations or `objectGUID` in Active Directory; **they are not universal attributes across all LDAP servers**, and you must understand their scope and behavior during sync/migration.

## 2. Components of an LDAP Schema

An LDAP schema typically describes definitions including **attribute types**, **object classes**, **syntaxes**, **matching rules**, and additional server-dependent rules. Standard definitions use an **Object Identifier (OID)** alongside human-readable names like `cn` or `inetOrgPerson`.

### 2.1. Attribute Type

An attribute type specifies the **meaning, syntax, comparison behavior, and constraints** of an attribute. Important elements include:

| Schema element | Purpose | Example/meaning |
| --- | --- | --- |
| **OID** | Unique identifier for the definition in an appropriate namespace | Standardized OID or one allocated to the organization |
| **NAME** | Friendly attribute name used in queries/entries | `cn`, `sn`, `mail`, `uid` |
| **DESC** | Explains the attribute's meaning | Describes employee ID or email address |
| **SYNTAX** | Valid value format and processing rules | Directory String, Integer, Boolean, Distinguished Name |
| **EQUALITY** | Equality matching rule | Case-insensitive for appropriately declared string attributes |
| **SUBSTR** | Substring search rule if supported | Searching names containing a substring |
| **ORDERING** | Ordering comparison rule if defined | Comparing numbers or strings per matching rule |
| **SINGLE-VALUE** | Limits an attribute to one value within an entry | An employee ID attribute holding only one value by design |
| **USAGE** | Classifies application attributes vs. operational attributes | Some attributes are server-managed |

**Syntax differs from matching rules.** An attribute may have a string syntax while comparisons are case-sensitive or case-insensitive depending on its definition. Applying raw application-side string comparisons and assuming that matches LDAP behavior can lead to bugs.

**`SINGLE-VALUE` does not mean globally unique across the directory.** A single-valued attribute limits only the count of values **within a single entry**, rather than preventing two distinct entries from sharing the same `employeeNumber` or `mail`. Global uniqueness requires separate enforcement per server capability and enrollment policy.

### 2.2. Object Class

Object classes describe attribute sets and inheritance relationships between entry types. In LDAP, distinguish:

| Object class kind | Role | Examples and notes |
| --- | --- | --- |
| **STRUCTURAL** | Defines the primary entity type of an entry in the directory structure | `person`, `organizationalPerson`, `inetOrgPerson`, `groupOfNames` |
| **AUXILIARY** | Supplements an entry with extra attribute groups per schema design | A specialized auxiliary class permitted for a specific purpose |
| **ABSTRACT** | Base class inherited by other classes | `top` is a familiar example |

A normal entry has a **valid structural class inheritance chain** and may include directory-permitted auxiliary classes. You cannot arbitrarily attach two unrelated structural classes and expect the server to accept the entry. Exact rules depend on the schema and additional constraints implemented by the server.

Two attribute groups on an object class:

- **`MUST`**: mandatory attributes for entries of that class, including inherited requirements.
- **`MAY`**: optional attributes permitted if meeting syntax/constraints, though not required.

Example in a user class chain:

```text
top (ABSTRACT)
  └── person (STRUCTURAL)
      └── organizationalPerson (STRUCTURAL)
          └── inetOrgPerson (STRUCTURAL)
```

Under common standard definitions, `person` requires `cn` (*common name*) and `sn` (*surname*). `inetOrgPerson` inherits those requirements and adds optional attributes for people data. **An `inetOrgPerson` entry must still satisfy all parent class requirements.**

### 2.3. Schema Does Not Define Business Policy

A schema may allow the `mail` attribute, yet does not guarantee:

1. That the email has been verified to belong to the right person.
2. That the email is unique across all organizational systems.
3. That the person holding that email is granted CRM or admin permissions.
4. That the value updated on time from HRIS.
5. That a Leaver workflow will automatically revoke all SSO sessions.

These belong to **data governance, sync rules, authentication, IAM policies, and reconciliation**. Never confuse schema-level validity with verified identity or valid authorization.

## 3. Directory Entry Examples: User and Group

LDIF (*LDAP Data Interchange Format*) is commonly used to represent entries for learning, data interchange, or appropriate administrative operations. Below is a **hypothetical** example containing no passwords:

```ldif
dn: uid=an.nguyen,ou=People,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen
givenName: An
mail: an.nguyen@example.org
employeeNumber: EMP-0102
```

Meaning:

- `dn` indicates the entry's position in the DIT; parent entries must exist per the server model.
- `objectClass` specifies the class chain that must be accepted by the server.
- `cn` and `sn` satisfy mandatory attributes from the `person` class.
- `uid`, `mail`, and `employeeNumber` are fields usable for lookup/sync when permitted by schema.
- **No password appears in this LDIF**; credential management depends on IdP/directory and policies, and should not be conflated with identity data provisioning examples.

Names are written in ASCII here to keep the LDIF example concise and readable. **Real Vietnamese names with diacritics must be preserved in source data**; when exporting LDIF, use valid LDIF representation/encoding rather than arbitrarily stripping diacritics and treating that as the legal name.

A group using `groupOfNames`:

```ldif
dn: cn=crm-readers,ou=Groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: crm-readers
member: uid=an.nguyen,ou=People,dc=example,dc=org
```

In common LDAP schemas, `groupOfNames` requires `cn` and `member`; `member` holds the **DN of the member entry**, not a bare username. The example above requires parent `ou=Groups` and the user DN to exist in a real environment. Other directories may model groups differently or have special rules for empty groups.

**A group is not automatically an application role.** If the CRM application maps `crm-readers` to `customer.read`, that mapping policy must be approved and tested. If the group is granted broader permissions in the application, the schema will not prevent over-privileging.

### Why Shouldn't DN Be the Sole Integration Key?

If a user's RDN changes from `uid=an.nguyen` to `uid=an.nguyen2`, `member` references by DN may need updating or server-side maintenance as supported. Do not assume every directory and connector automatically updates all references, caches, or target app rights when an entry is renamed or moved.

For resilient synchronization, use **immutable identifiers** and mechanisms to handle DN changes, while reconciling group members at targets after updates.

## 4. Key Attributes in the Identity Lifecycle

An IAM-ready schema needs clear data boundaries: which attributes have HR as the authoritative source, which are issued by the IdP, which serve applications only, and which must never be inferred automatically.

| Attribute / identifier | Common purpose | Lifecycle and security notes |
| --- | --- | --- |
| `cn`, `givenName`, `sn`, `displayName` | Display/name search | Can change; never use as an immutable correlation key |
| `uid` or login name | Login name in some directories | Can change or collide across namespaces; needs explicit policy |
| `mail` | Contact or login if configured | Can change or have aliases; not proof of account ownership |
| `employeeNumber` | Reference to HR record if present | Check HR namespace, stability, rehires, and read permissions |
| `manager` | Reporting relationship if schema supports it | Manager's DN can change; HR must confirm the relationship |
| `member` / group members | Group relationship in supporting schemas | Must reconcile grants and revocations per JML; avoid unintended nesting |
| Internal IAM ID | Stable key linking a subject across systems | Not necessarily a standard LDAP attribute; may live in IAM |
| Directory technical ID | Stable entry linkage per server capability | E.g., `entryUUID` or `objectGUID` by product; check during migrations |
| Employment relationship status | Basis for enabling/stopping access | May sync via dedicated attribute; not natively in every schema |
| Worker/unit classification | RBAC/ABAC conditions | Must have an authoritative source and change control |

**Not every attribute in this table exists under the exact same name across all directories.** Active Directory, standard LDAP directories, and cloud IdPs may use different schemas or names/semantics. Creating similarly named attributes with unclear semantics can cause mis-linking and unintended grants.

### Identifying Attributes vs. Mutable Attributes

Separate cleanly:

- **Stable keys:** internal `identityId` and verified source identifiers used for durable correlation.
- **Display attributes:** name, email, phone, login name; mutable per policy.
- **Business attributes:** department, manager, contract status, effective dates; changed via HR events.
- **Authorization attributes:** roles, entitlements, group memberships, approvals; require strict source control.
- **Technical attributes:** entry ID, modification timestamps, or replication metadata if platform-provided; used for sync and auditing.

A matching email or job title change **must never turn into merging two distinct identities**. Linking accounts across HRIS, directory, IdP, and SCIM requires trusted keys and conflict resolution workflows.

## 5. Matching Rules, Normalization, and Accurate Lookups

A schema defines not only whether data is a "string type" or "DN type." It also defines **how comparisons work** via matching rules. This heavily impacts logins, searches, duplicate username detection, and reconciliation.

### 5.1. String Comparison and Uniqueness Rules

Suppose an application allows creating username `An.Nguyen` while the directory searches `uid` using a case-insensitive matching rule. If the username provisioning layer treats `an.nguyen` as a distinct name, two processes can collide during provisioning.

Design rules:

1. Determine the **actual matching rules** of the attribute and target systems.
2. Normalize values under an agreed policy, especially for Unicode, diacritics, and whitespace.
3. Check uniqueness within the **proper namespace** and enforce atomic constraints where supported.
4. Do not treat naive application-side string comparisons as the "source of truth" overriding directory rules.
5. Monitor collisions and route non-unique cases to exception handling.

**Schema does not guarantee uniqueness across entries**, even when an attribute is `SINGLE-VALUE`. An attribute like `uid` requires organizational allocation rules and uniqueness checks rather than relying solely on attribute type syntax.

### 5.2. LDAP Filters and Input Safety

When querying a directory with user-entered data, **never concatenate untrusted strings directly into an LDAP filter**. Characters like `*`, `(`, `)`, `\`, and NUL carry special syntactic meaning. Escape properly per LDAP filter syntax (e.g., RFC 4515 rules) using a trusted library.

Conceptual example:

```text
Unsafe:
    filter = "(uid=" + rawUserInput + ")"

Safer:
    escaped = ldapFilterEscape(rawUserInput)
    filter = "(uid=" + escaped + ")"
    searchWithBoundParametersOrTrustedLdapLibrary(filter)
```

The snippet above is pseudocode, not standard function names across all SDKs. **Escaping values in LDAP filters differs from escaping DN/RDN components**: never mix the two mechanisms.

### 5.3. Query Optimization and Indexing

Attributes frequently used to find users, verify accounts, or inspect groups may need **indexes** as supported by the directory. Yet indexing is an operational decision, not a schema validity indicator. Poor indexing increases write and replication costs; missing indexes slow queries or overload servers.

In design, weigh read/write ratios, group sizes, cardinality, query limits, and how real filters execute. Never index every attribute simply because it looks useful.

## 6. Group Schemas, Membership, and RBAC Authorization

Groups in LDAP can be represented by **member DNs**, `memberUid` values, or platform-specific models. This is a frequent source of bugs when migrating directories or syncing to an IdP.

| Representation | Characteristics | Integration risks |
| --- | --- | --- |
| `groupOfNames` with `member` | Members are typically DNs | Entry renames/moves and DN references must be handled properly |
| `groupOfUniqueNames` with `uniqueMember` | DN-based members formatted per schema | Must understand syntax/matching rules; never substitute bare usernames |
| `posixGroup` with `memberUid` | Group model common in POSIX/NSS environments | Often uses login names instead of DNs; IAM mapping requires verification |
| AD group with `member` | Group relationships in Active Directory | Many details like nesting, scope, and related attributes are AD-specific |
| Filter/policy-based dynamic groups | Members derived from conditions, per product | May not appear entirely as statically stored `member` values |

**Never assume `memberOf` is a universally writable attribute across all LDAP servers.** On many systems, it is a reflected/backlink attribute or provided by a feature/plugin, while actual membership is updated on the group object. When integrating, verify **which system owns membership updates**.

### Nested Groups and Effective Permissions

Suppose `crm-admins` is a member of `all-operations`. If an application treats everyone in `all-operations` as authorized for sensitive data, nesting a child group can unexpectedly widen access.

Reconciliation workflows must distinguish:

- **Direct membership:** entry explicitly appears in the group.
- **Inherited/transitive membership:** access arising through nested groups per product rules.
- **Application mapping:** directory group mapped to an application role or entitlement.
- **Effective access:** actual allowed actions after APIs apply RBAC/ABAC and other conditions.

A schema-valid directory entry **does not mean effective permissions have been verified**. Excess access from nested groups, manual grants, or faulty app policies must still be detected.

## 7. Directory Schema and the Joiner–Mover–Leaver Chain

### 7.1. Joiner: Creating Entries with the Right Class and Identity

When HRIS emits an approved new-hire event, IAM must validate the **source, HR ID, status, and effective time** before creating a directory entry. Workflow:

1. Verify the HR record and stable identity ID; never match solely by name/email.
2. Select the **right object class** and required `MUST` attributes per the target directory schema.
3. Generate RDN/username per allowed rules; avoid namespace collisions and exclude sensitive info from login names.
4. Provision permitted attributes from authoritative sources; never fabricate `manager`, status, or roles.
5. Stage the account in the IdP/directory and enable sign-in only at the valid effective time.
6. Grant groups and app permissions per RBAC/ABAC, approvals, and SoD constraints.
7. Read back the entry, account, groups, and target application provisioning results.

**Schema error example:** a connector submits a `person` entry missing `sn`. The LDAP server may reject it for violating a mandatory attribute; never work around this by filling in a fake constant surname without reviewing data and business rules. Identify missing inputs, route to exception handling, and fix the source or valid mapping.

### 7.2. Mover: Updating Attributes Without Breaking Identity Linkage

When an employee transfers departments or gets a new manager, HR updates the relevant business attributes. If a system automatically moves entries across OUs by department, **the DN may change**, and every DN-dependent tool must handle renames/moves cleanly.

At the same time, IAM must:

- Recalculate roles/entitlements per new state and timestamp.
- Remove old groups/rights lacking a valid basis; grant approved new rights.
- Inspect group memberships, including nested groups and direct grants outside the directory.
- Consider revocation/grant ordering on SoD conflicts so users never hold conflicting create-and-approve rights simultaneously.
- Reconcile directory data against IdP, SCIM, and applications after synchronization.

**Never change the identity ID on a Mover** simply because display name, email, OU, or title changes. Stable keys preserve history, ownership, and audit evidence.

### 7.3. Leaver: Valid Schema Does Not Guarantee Account Deactivation

When a contract ends, an authoritative Leaver event must lead to **blocking new logins, revoking permissions, and handling residual access paths** per policy.

Directories may provide specific attributes/states to disable accounts; **there is no single universal standard disable attribute across all LDAP directories**. For instance, Active Directory uses AD-specific account status mechanisms, whereas another LDAP server may use a product-supported locking method. Never invent an arbitrary `isDisabled=true` attribute and assume the IdP/apps automatically understand and reject logins.

Steps to verify:

1. Target entry/account correlates with the right `identityId` and `effectiveAt` event.
2. Authentication paths at the IdP/directory are blocked per policy.
3. Group memberships, app roles, and entitlements without a valid basis are revoked.
4. Target accounts via SCIM/APIs, local accounts, and direct permissions are handled.
5. Sessions, refresh tokens, access tokens, and related credentials are evaluated per each system's revocation support.
6. Business data and audits are retained per policy without reopening Leaver access.

**Deleting a directory entry does not prove all permissions are revoked.** Apps may have cached groups, hold independent sessions, or accept unexpired self-contained tokens. Conversely, retaining a disabled entry for reconciliation does not mean the departed worker can still sign in.

### 7.4. Rehire: Old Accounts and New Identities Must Be Properly Distinguished

A returning former worker must be matched using source IDs and valid verification workflows. Some organizations reuse the identity/account; others create a new account per policy. In both cases, **never restore all prior groups, roles, privileged rights, sessions, or credentials** simply because `uid` or email matches the previous engagement.

In particular, an old DN can be reused if the entry was deleted and the namespace allows it. Therefore, **DN/username is never proof that two uses belong to the same subject**.

## 8. Active Directory vs. Generic LDAP: Cannot Be Treated as One Schema

**LDAP** is a protocol/directory model, whereas **Microsoft Active Directory Domain Services (AD DS)** is a directory implementation with its own schema, attributes, and security rules. A familiar AD attribute does not automatically exist in OpenLDAP or other servers.

| Aspect | Common-schema LDAP directory | AD DS |
| --- | --- | --- |
| **User entry** | May use `inetOrgPerson` per RFC/deployment | Has `user` object class and specific classes/attributes; supports others per config |
| **Technical key** | May have `entryUUID` or server-issued ID | `objectGUID` and other AD-specific IDs |
| **Login name** | `uid` or chosen schema/attribute | `sAMAccountName`, `userPrincipalName`, and related attributes |
| **Account status** | Depends on server/IdP and supported locking mechanism | Control states/bits such as `userAccountControl` as handled by AD |
| **Groups** | May use `groupOfNames`, `posixGroup`, etc. | AD groups with scope/type, nested membership, and specific mechanisms |
| **Reflected membership** | `memberOf` is not writable across all LDAP servers | `memberOf` is typically a backlink in AD's model, with read caveats |
| **Schema extension** | Depends on schema rights and server configuration | Forest-wide schema changes have broad impact and follow AD procedures |

**Do not copy a generic LDAP LDIF into AD and treat them as equivalent.** Real implementations require knowing the server schema, mandatory attributes, account provisioning methods, ACL controls, group relationships, and replication mechanisms. For example, `userAccountControl` carries AD semantics; an app connecting to a different LDAP server will not understand or enforce those bits.

## 9. How Does Directory Schema Differ from SCIM Schema?

**SCIM 2.0** is a cross-system identity management protocol typically exchanging **User**, **Group**, and attribute resources in JSON. **LDAP schema** describes entries/object classes/attribute types inside a directory. Both systems can represent the same person, yet **differ in field names, data ownership, and semantics**.

| Data concept | Directory / LDAP representation | SCIM representation | Checks needed |
| --- | --- | --- | --- |
| Login name | `uid`, `userPrincipalName`, or other attribute | `userName` | Namespace, normalization, rename, and uniqueness |
| Display name | `cn`, `displayName`, `givenName`, `sn` | `name`, `displayName` | Name structure, Unicode, source data |
| Email | `mail` or related attribute | `emails` (multi-valued possible) | Type, primary/secondary, verification, and updates |
| Account ID | Directory technical ID | SCIM `id` managed by service provider | Never match by email or guess `id` |
| Client link ID | Design-chosen ID/mapping attribute | SCIM `externalId` supplied by client | Owning source and stability |
| Group members | `member`, `memberUid`, or custom model | `Group.members` | Member IDs, nested groups, update rights |
| Active status | Directory/IdP disable mechanism | `active` when supported by target | Does `active=false` actually block login/sessions? |

**Sharing a similar attribute name does not mean sharing the same semantics.** For example, SCIM `userName` and LDAP `uid` may differ in normalization/constraints; target-issued `SCIM id` rarely equals `entryUUID`; and SCIM groups do not necessarily cover all groups used by the IdP.

### Controlled Synchronization Flow

```mermaid
flowchart LR
    HR[HRIS - HR source] --> IGA[IAM / Identity governance]
    IGA --> MAP[Mapping and schema validation]
    MAP --> DIR[LDAP / AD Directory]
    MAP --> IDP[Identity Provider]
    IDP --> SSO[SSO / user sessions]
    MAP --> SCIM[SCIM / API provisioning]
    SCIM --> APP[Target applications]
    DIR --> REC[Desired vs observed reconciliation]
    APP --> REC
    REC --> IGA
```

In practice, an IdP may read the directory directly or act as an intermediary; sync direction depends on architecture and the **authoritative source per attribute**. Target applications must not write `employmentStatus` or `manager` back to HR without approval controls, as corrupted data can propagate into erroneous permissions.

## 10. Schema Extensions: When to Create Custom Attributes or Object Classes?

An organization may need to store an attribute outside the standard schema, such as an **IAM correlation key** or **custom business classification**. However, **extending a schema is a high-impact structural change**: entries, connectors, replication, queries, indexes, admin tools, and reading applications can all be affected.

Before creating a new attribute type, ask:

1. Is there already a standard or vendor-supported extension attribute with the **right semantics**?
2. Should the data really live in the directory, or remain in IAM/HRIS to avoid unnecessary personal data sprawl?
3. Does the attribute have a clear **authoritative source**; who can write/edit it and who is read-only?
4. Should it be single-valued or multi-valued, with which syntax and matching rules, and does it need indexing?
5. Is it mandatory on all entries or only certain types? If HR data is missing, will Joiners fail en masse?
6. Does the attribute contain sensitive data; will it appear in search filters, logs, or outbound SCIM to external SaaS?
7. How will the change be rolled out, tested, monitored, and **rolled back/compensated** if errors occur?

### 10.1. OIDs and Names Must Be Governed

In an LDAP schema, **OIDs identify definitions**; an organization must never pick another entity's OID or collide with existing definitions. For custom extensions, use a **valid OID branch allocated to the organization**, maintaining an internal registry, schema documentation, and versioning.

Conceptual example describing an attribute (not ready-to-deploy schema code):

```text
Attribute type: iamSourceIdentityKey
Purpose: link entry to the IAM-managed identity ID
Syntax: Directory String per chosen policy
Cardinality: single value per entry within defined scope
Equality rule: suited for stable ID format
Owner: IAM platform
Written by: authorized IAM connector
Read by: components needing reconciliation/provisioning
OID: must be allocated from the organization's valid OID namespace
```

**Do not add `iamSourceIdentityKey` to production entries merely because this lesson mentions that name.** Actual use requires an attribute type and object class/extension definition permitted by the server, data rules, ACLs, and an approved migration plan.

### 10.2. Avoid Dumping All HR Data into the Directory

Directories generally serve identity lookup and authentication/authorization support. There is no need to place national IDs, birthdates, payroll records, or every HR change into the directory merely to "future-proof integrations." The more data stored, the more applications can misread it if ACLs are loose.

Apply **data minimization**: synchronize only attributes required for clear use cases, restrict access by system role, enforce retention/deletion schedules, and maintain appropriate audits.

## 11. Safe Schema Change Process

```mermaid
flowchart TD
    A[Propose attribute/class and purpose] --> B[Assess data source, security, privacy]
    B --> C[Check existing standards, OID, compatibility]
    C --> D[Design syntax, MUST/MAY, matching, ACL]
    D --> E[Test in isolated environment]
    E --> F{Entries and connectors compatible?}
    F -- No --> G[Fix mapping or design]
    G --> E
    F -- Yes --> H[Approve change and rollout plan]
    H --> I[Deploy sequentially and monitor]
    I --> J[Controlled data migration/backfill]
    J --> K[Reconcile IAM, IdP, SCIM, target access]
    K --> L[Close change with evidence]
```

**Step 1 — Pre-change assessment:** identify affected entries, reading/writing applications, replication load impact, and whether planned changes could break Joiner/Mover/Leaver flows.

**Step 2 — Schema and data testing:** test valid entries, missing `MUST` attributes, invalid syntax values, duplicates, Unicode, DN renames, nested groups, and search results. Test exact behavior against the **target server**, not merely a similar LDAP environment.

**Step 3 — Phased rollout:** update schemas where needed before connectors start sending new attributes; deploy mappings under change control, version them, and monitor errors. Schema changes can be hard to revert directly once data is written or schemas replicate. Recovery plans may involve **stopping use of the new attribute or fixing data/mappings**, rather than immediately deleting schema definitions.

**Step 4 — Migration and backfill:** populate existing entries from trusted sources with batching, rate limits, reconciliation, and safe restarts. Never generate new IDs for the same subject on retries.

**Step 5 — End-to-end verification:** verify IdP, SCIM, target applications, groups/roles, sessions, and effective permissions. A schema update may deploy cleanly in the directory yet cause a connector to drop fields or wrongly remove memberships if mappings break.

### Do Not Turn a Schema Migration into a False Leaver Event

Suppose HRIS renames an attribute. If IAM cannot read `employmentStatus` post-migration and defaults every account lacking `ACTIVE` to Leaver, **mass lockouts of valid accounts** can occur. Distinguish **missing data or integration errors** from **authoritative termination events**.

Depending on risk, systems should block bulk automated changes on incomplete snapshots, raise alerts, and verify sources. Meanwhile, keep the **verified emergency Leaver** path independent of broken batch jobs.

## 12. Schema Validation and End-to-End Data Reconciliation

**Schema validation** answers whether an entry is valid per directory definitions. **Account reconciliation** answers whether entries/accounts and actual permissions match IAM's expected state. Both are required.

| Check | Question | Example outcome |
| --- | --- | --- |
| **Schema validity** | Does the entry satisfy object class, `MUST`, and syntax rules? | `inetOrgPerson` has valid `cn`/`sn` |
| **Identity mapping** | Is the entry linked to the exact HR person ID/identity ID? | Never mis-link two people with the same name |
| **Data freshness** | Are attributes updated per the latest event? | `department` reflects an effective Mover |
| **Uniqueness policy** | Do usernames/IDs collide within namespace? | Never issue the same login to two separate identities |
| **Access policy** | Are groups/roles/ABAC still valid? | Transferred user no longer retains finance edit access |
| **Directory replication** | Are changes observable on relevant replicas? | Connectors do not read overly stale copies |
| **Target state** | Did SCIM/target APIs accept and apply the result? | SaaS user disabled properly after Leaver |
| **Effective access** | Do sessions/tokens/APIs still permit forbidden actions? | New logins blocked; old tokens handled per policy |

### Reference Reconciliation Pseudocode

```text
reconcileDirectoryIdentity(identityId, asOf):
    hrState = readTrustedHRState(identityId, asOf)
    expected = computeDirectoryEntryAndEntitlements(hrState, policies)
    directoryEntry = locateByStableMapping(identityId)

    if sourceIsIncomplete(hrState) or entryMappingIsAmbiguous(directoryEntry):
        recordFinding("UNKNOWN_OR_AMBIGUOUS_SOURCE")
        escalateWithoutGuessingOrBulkDeleting()
        return

    validateObjectClassesAndMandatoryAttributes(expected)
    validateAttributeSyntaxAndNormalization(expected)

    observed = readDirectoryAndTargetStateWithFreshnessMetadata(identityId)
    if observed.isIncomplete or observed.isStaleBeyondPolicy:
        recordFinding("INCOMPLETE_OBSERVATION")
        retryAndInvestigate()
        return

    diff = compareExpectedAndObserved(expected, observed)
    assessRiskAndGrantProvenance(diff)
    dispatchApprovedRemediation(diff)
    verifyTargetStateAgain()
    recordAuditWithoutSecrets()
```

This is **academic pseudocode**, not production code. Real systems must account for transactions, retries, idempotency, pagination, replicas, query permissions, conflicts, and audit storage. Never auto-delete entries simply because a cycle returned incomplete reads.

## 13. Common Directory Schema Design Mistakes

| Mistake | Consequence in IAM | Remediation |
| --- | --- | --- |
| Using email or DN as an immutable key | Mis-linked accounts, broken links on rename/move | Use stable IDs and verified mappings |
| Confusing `SINGLE-VALUE` with directory-wide `UNIQUE` | Duplicate usernames/HR IDs | Enforce namespace uniqueness, create atomically where possible |
| Missing `MUST` attributes | LDAP add/modify fails, Joiners get stuck | Validate schemas and source data quality before provisioning |
| Writing attributes disallowed by the class | Connector rejected or obscure errors | Design classes/extensions and mappings per real schema |
| Letting every app write HR attributes | Wrong titles/statuses propagate into wrong access | Enforce write ACLs by source of truth |
| Treating `memberOf` as universally writable | Membership updates fail or drift | Verify group type and attribute owning relationships |
| Revoking rights only via IdP groups | Misses direct grants, sessions, and local accounts | Reconcile entitlements and access at each target |
| Basing privileged roles on OUs | Moving entries accidentally grants high privileges | Role catalogs, approvals, SoD, and policy-based ABAC |
| Reading incomplete LDAP pages | Falsely assumes accounts vanished or user lists are empty | Verify completeness, pagination, and query permissions |
| Rolling out new schema without migration | Old entries lack data; connectors fail | Versioned backfill/rollout and readback |
| Over-privileged bind accounts | PII leaks, privileged groups altered | Least privilege, TLS, audits, and account separation |
| Storing passwords/tokens in attributes/logs | Exposed credentials, amplified breach blast radius | Use dedicated credential mechanisms; never log secrets |
| Deleting entries to "complete" Leaver | Lost audit links, unexpired tokens/sessions remain | Block accounts, revoke access, retain per policy, and reconcile |

## 14. Protecting Directories and Schemas from Unauthorized Changes

The directory is often a critical data source for the IdP and applications. If an account can modify `member` of a privileged group or alter authorization attributes, an attacker can escalate privileges **without touching application code**.

Necessary controls:

- **Least privilege for LDAP bind/service accounts:** allow reading/writing only needed attributes and branches; never use directory admin credentials for routine lookups.
- **Connection protection:** proper TLS and server authentication; never send bind passwords or sensitive data over unprotected links.
- **Separate schema-edit rights from entry-edit rights:** restrict object class/attribute definition edits to very few people through an approval workflow.
- **Attribute-level ACLs:** sensitive HR fields and privileged memberships need dedicated ACLs; do not let every app read entire entries just because it needs email.
- **LDAP injection prevention:** escape filters and DNs per context; constrain queries, result sizes, and search permissions.
- **Change monitoring:** log which user or connector modifies groups, managers, account statuses, and attribute mappings; alert on anomalies.
- **Protect replicas and backups:** control access, integrity, retention, and recovery workflows.
- **Data security principles:** minimize personal data stored in the directory and govern purpose and retention per regulation.

**A valid schema is not a complete security boundary.** If ACLs allow a technical account to add itself to `finance-approvers`, the server may view the group entry as schema-valid. Preventing privilege escalation requires **strict write permissions, approval controls, change verification, and effective-access reconciliation**.

## 15. End-to-End Scenario: Employee Changes Department, Changes DN, and Leaves

Suppose an enterprise has employee `identityId=iam-1042`, HR `EMP-0102`, and directory user `uid=an.nguyen,ou=People,dc=example,dc=org`. Initial role is customer support, with group `crm-readers` and certain app permissions.

| Stage | Event | Directory state to verify | Permission state to verify |
| --- | --- | --- | --- |
| **Joiner** | HR approves start date | Valid `inetOrgPerson` entry, complete `cn`/`sn`, accurate identity mapping | IdP account and baseline groups granted at proper time |
| **Mover** | Employee moves to audit | Business attributes updated; possible DN/OU change per policy | Revoke `crm.update`, grant `audit.read`; avoid residual old roles |
| **Rename** | Employee changes display name | Update `cn` and related attributes; preserve stable ID, check DN references | Do not create new user or assign wrong permissions |
| **Leaver** | HR ends relationship at 17:00 | Account disabled via directory/IdP mechanism; entry may remain for audit | Remove groups/roles, SCIM deprovision, handle sessions/tokens and local accounts |
| **Rehire** | Employee returns in a new role | Verify same subject via trusted source; evaluate old/new accounts | Recalculate permissions from current role; never restore old privileges |

### Failure A — Mover Changes DN, Old Group Still Points to Old DN

IAM moves the entry to a new OU, yet a connector fails to update `member` references. Applications may see the user lose valid groups or leave orphaned references behind. Reconcile **mappings by identity ID, member DNs, nested groups, and target entitlements** after changes. Never fix by creating a duplicate-named entry just to "match the group."

### Failure B — Leaver Only Deleted from Directory, CRM Keeps Session

An administrator deletes `uid=an.nguyen` and marks offboarding complete. However, CRM retains an authenticated session, and a local app holds directly assigned roles. Execute **account deprovisioning** in the IdP and every app, handle sessions/tokens per system capability, and reconcile actual permissions. Entry deletion solves only part of the problem and can erase historical lookup links.

### Failure C — Status Schema Change Causes Bulk Connector Misinterpretation

The IAM team changes a status attribute from one string format to another representation without updating mappings. A connector fails to read the new field and concludes every employee has left. Block bulk automated actions on incomplete data, restore proper mappings, and inspect change lists before execution.

## 16. Pre-Adoption Checklist for Directory Schemas in IAM

1. Have the target server, active schema, object classes, and `MUST`/`MAY` attributes been identified?
2. Do entries have suitable DIT structure, DNs/RDNs, and administrative rights?
3. Is there a stable identity ID avoiding sole reliance on mutable emails, usernames, or DNs?
4. Have syntax, equality/matching rules, Unicode, and namespace uniqueness been tested?
5. Do groups have a clear membership model; are inherited rights and app role mappings understood?
6. Are HR attributes synced from the right authoritative source with trustworthy `effectiveAt`/versions?
7. Do IdP, SSO, SCIM, and target applications map user/group/account IDs accurately?
8. Do Mover and rename flows preserve account links, update DN references, and revoke old permissions?
9. Do Leaver flows disable accounts, remove roles, handle sessions/tokens, and reconcile targets rather than merely deleting entries?
10. Do schema extensions have valid OIDs, owners, data classification, ACLs, migrations, and rollback plans?
11. Are LDAP injection, bind permissions, TLS, search limits, log protection, and secret protection verified?
12. Can you prove **desired state** matches **observed state**, and recognize when observed data is incomplete?

## 17. Self-Check Questions

**Question 1.** Does making `employeeNumber` `SINGLE-VALUE` automatically guarantee no two users share the same employee ID?

**Answer:** No. `SINGLE-VALUE` limits only the number of values within **a single entry**. Cross-entry uniqueness requires dedicated organizational policy and system enforcement/constraints.

**Question 2.** An `inetOrgPerson` has `uid` and `mail` but lacks `sn`. Why might LDAP add fail?

**Answer:** Because `inetOrgPerson` inherits from `person`, where `sn` and `cn` are mandatory attributes. Entries must satisfy inherited constraints.

**Question 3.** Why should DNs never serve as the sole immutable identifier key in IAM?

**Answer:** A DN represents an entry's position/name and can change on rename or move. Stable IDs and account mappings are needed, especially during Movers or DIT restructuring.

**Question 4.** Is updating `memberOf` directly on a user a universal approach across all LDAP servers?

**Answer:** No. `memberOf` may be a reflected attribute or plugin-provided; actual membership may be managed via the group's `member` attribute or another mechanism. Follow the specific directory's behavior.

**Question 5.** Does the directory allowing `department=finance` mean the user is authorized to approve payments?

**Answer:** No. An unverified schema-valid value is insufficient basis for permissions. IAM needs trusted HR sources, role/entitlement mappings, approvals, SoD, and RBAC/ABAC checks in applications.

**Question 6.** If a user entry is deleted from LDAP, is it certain the Leaver has no active access tokens or SaaS sessions?

**Answer:** No. Sessions, tokens, and application accounts can operate independently. Deprovisioning and verification across every access path are required.

**Question 7.** Are SCIM `active=false` and an AD account-lock attribute identical in schema and guarantees?

**Answer:** No. SCIM and AD have different models, attributes, and enforcement capabilities. Mappings and authentication/session behavior must be checked per product.

## Conclusion

**A directory schema is the structural data contract of a directory service**, defining attribute types, object classes, syntaxes, matching rules, and constraints like `MUST`/`MAY`. In IAM, schemas help store and sync users, groups, and required attributes, yet **do not guarantee authoritative data, accurate permissions, or revoked sessions**. Good design uses stable IDs instead of mutable DNs/emails, governs attribute and membership sources, distinguishes LDAP schemas from AD/SCIM, manages tested schema extensions, and enforces ACLs. Combined with IdP, SSO, RBAC/ABAC, reconciliation, and **Joiner–Mover–Leaver** workflows, the directory schema becomes a reliable foundation for granting accurate access at onboarding, adjusting during role changes, and revoking completely upon departure.
