# Directory schema — Data schema of an identity directory

## 1. What problem does a directory schema solve?

An IAM system needs to store users, groups, and information such as names, emails, or internal identifiers. If each application invents arbitrary names and formats, the same principal can appear under incompatible structures.

Application A sends `department=Finance`, application B sends `departmentNumber=FIN`, and application C tries to write an attribute not yet defined by the directory. Without a clear contract, clients struggle to know what to read and the server struggles to control which data is accepted.

A **directory schema** is the set of definitions and rules describing the data structure managed by a directory: attribute types, object classes, value syntaxes, comparison rules, and related constraints.

This lesson uses the LDAP model to explain. A directory can be part of an identity store, but schema does not replace authentication, authorization, or account provisioning workflows.

An appropriate schema helps the system:

- Consistently represent entry types.
- Validate allowed attributes and required attributes.
- Query with accurate comparison semantics.
- Extend data while maintaining interoperability.
- Manage structural changes throughout the identity lifecycle.

## 2. Concepts to keep separate

| Concept | Role | Example |
| --- | --- | --- |
| Entry | A record in the directory | Linh's profile |
| Attribute | A property of an entry | `cn`, `sn`, `mail` |
| Attribute type | Definition of an attribute kind and its rules | Data type, matching rule, multiplicity |
| Object class | Specifies entry kind and related attributes | `inetOrgPerson`, `groupOfNames` |
| Schema | Structural contract and data rules | Definitions published by the directory |
| DIT | How entries are organized into a tree | People, groups, and organizational branches |
| DN | Distinguished name of an entry in the tree | `uid=linh,ou=people,dc=example,dc=com` |

An entry can carry multiple `objectClass` values. That does not mean it is multiple accounts; the classes together describe one entry's kind and capabilities.

Schema and directory tree are not the same thing. Adding an `ou=people` branch does not automatically define a new attribute. Defining an attribute also does not automatically create any entry in the tree.

LDAP terminology and information models are described in [RFC 4512](https://www.rfc-editor.org/rfc/rfc4512.html).

### 2.1. Comparison with relational databases

You can picture an entry as roughly similar to a record, an attribute to a field, and an object class to a structural contract. However, object classes should not be mechanically mapped to SQL tables.

LDAP allows an entry to combine a chain of structural classes along with suitable auxiliary classes. An attribute can hold multiple values without clients treating it as a comma-separated string.

LDAP schema also carries attribute comparison semantics. Choosing syntax and matching rules affects how the server interprets search conditions.

## 3. Attribute type: a field name is not the whole definition

An attribute type typically needs to be examined across these aspects:

| Component | Meaning |
| --- | --- |
| OID | Identifier of the schema element |
| Name | Descriptive name commonly used by clients |
| Syntax | Data format of each value |
| Matching rule | How equality, ordering, or substring comparisons work when defined |
| Cardinality | Single or multiple values |
| Inheritance | Whether characteristics are inherited from another attribute type |
| Intended usage | Application data or directory operational data |

Some familiar names:

```text
cn    — common name
sn    — surname
uid   — user identifier per schema and deployment policy
mail  — email address per schema in use
```

Do not infer uniqueness, immutability, or usage rights merely from a field name. `uid` does not automatically become a non-reassigned global key. `mail` does not automatically mean the mailbox has been verified.

### 3.1. Single-valued vs. multi-valued

An attribute with `SINGLE-VALUE` allows at most one value on an entry. If the attribute is also required by applicable rules, it must have one valid value.

Multi-valued attributes are represented as separate values:

```ldif
mail: linh@example.com
mail: linh.personal@example.net
```

This does not imply every specific schema permits all email styles or the same multiplicity; clients must check the actual definition in effect.

One should not store two addresses as a single value like:

```text
mail = "linh@example.com,linh.personal@example.net"
```

if the contract requires each value to be one address.

A set of LDAP values is not a priority-ordered list. If an application needs a primary email, a model expressing that choice is needed rather than picking the first element the server returns.

### 3.2. SINGLE-VALUE is not UNIQUE

Two different entries can still share the same value for a single-value attribute unless an appropriate uniqueness constraint mechanism is present.

To prevent duplicate subject IDs within a chosen scope, creation and update controls along with a uniqueness mechanism actually supported by the platform are required. Simply adding `SINGLE-VALUE` does not allow concluding two duplicate records cannot be created.

Similarly, a schema allowing writes to an attribute does not mean every client has permission to edit that attribute.

## 4. Syntax and matching rules are two different parts

Syntax defines value format. Matching rules define how the server compares an assertion against stored data.

For example:

| Data format or rule | Question addressed |
| --- | --- |
| Directory String | String value formatted per directory syntax |
| Integer | Value formatted as integer per corresponding syntax |
| DN syntax | Value representing a distinguished name |
| Equality matching | Does the assertion match the value? |
| Ordering matching | How are values compared in order? |
| Substring matching | How are substring conditions interpreted? |

The distinction between syntax and matching rules is specified in [RFC 4517](https://www.rfc-editor.org/rfc/rfc4517.html).

### 4.1. Both are strings, yet comparison can differ

A field using `caseIgnoreMatch` has different semantics from one using `caseExactMatch`. One should not apply `String.equals()` or lowercase everything in the client and consider it a complete simulation of LDAP matching.

Even `caseExactMatch` does not mean every byte must match identically in every string representation: LDAP string preparation rules may still participate. Matching rule names are no substitute for reading the actual definition.

For application identifiers, a managed canonical representation should be chosen—for example ASCII characters without whitespace—and format checked at appropriate boundaries. Generic string schemas do not automatically restrict values to the exact code format the application desires.

### 4.2. Do not assume every search operation carries the same meaning

Storing an attribute does not mean the server supports every form of comparison on it. Lacking an appropriate matching rule can prevent a filter type from evaluating as intended.

Indexing is also a separate issue. Defining equality matching does not automatically guarantee the server has an index for large-scale queries.

When designing fields to be used for login or membership lookups, filter types, matching, and search scope must be defined from the outset.

## 5. Object class: required, allowed, and inherited

Object classes specify attributes required or permitted on an entry, and can inherit from other classes.

`MUST` expresses required attributes; `MAY` expresses optional attributes permitted by the class definition. These words are not user read or write permissions.

Examples of common user classes:

```text
top
 └── person
      └── organizationalPerson
           └── inetOrgPerson
```

`person` requires attributes `cn` and `sn`; `inetOrgPerson` inherits through `organizationalPerson` and adds attributes describing users. See [RFC 4519](https://www.rfc-editor.org/rfc/rfc4519.html) and [RFC 2798](https://www.rfc-editor.org/rfc/rfc2798.html).

A required attribute from a parent class does not become optional merely because the child class does not repeat it in its direct definition.

### 5.1. Structural, auxiliary, and abstract

- Structural classes define the structural kind of an entry.
- Auxiliary classes supplement sets of attributes per applicable rules.
- Abstract classes serve as bases in the inheritance hierarchy.

An entry may list multiple structural classes within the same inheritance chain. That differs from arbitrarily combining two unrelated structural classes, such as treating one entry as both a person and an independent group.

When needing to add an application linking ID to a user profile, a separate auxiliary class is usually clearer to organize than modifying standard classes or adding an unrelated structural class.

Server subschema and rules may also limit accepted auxiliary classes. Therefore, looking solely at an `objectClass` list in an example is insufficient to conclude the entry will be accepted by every directory.

## 6. Reading an LDIF entry

Example user entry when the server supports the relevant schemas:

```ldif
dn: uid=linh,ou=people,dc=example,dc=com
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.com
```

The `objectClass` lines represent a compatible class chain. `cn` and `sn` satisfy inherited requirements; `uid` is the value used in the example's RDN.

Distinguish:

| Component | Meaning in the example |
| --- | --- |
| `dn` | Entry name in the directory tree |
| `objectClass` | Classes describing the entry's structure |
| `uid` | An attribute used to name the entry |
| `cn`, `sn` | Name attributes per schema |
| `mail` | Stored email data |

This is illustrative data, not a deployment package. Parent entries, required schemas, and write permissions must exist appropriately before creating the entry.

### 6.1. Structural validity does not mean content trustworthiness

The server may accept `mail` per schema without knowing whether the mailbox has been verified. A department value may be syntactically valid yet supplied by an unauthorized party.

Schema controls data shape and part of data semantics. Authoritative sources, verification evidence, and update permissions must be managed by other mechanisms.

"Entry write succeeded" should not be used as evidence that the user has been authenticated or granted permissions.

## 7. DN, RDN, and stable identifiers

With DN:

```text
uid=linh,ou=people,dc=example,dc=com
```

The entry-level RDN is `uid=linh`; the remainder points to the branch containing the entry. Naming values must comply with applicable attributes and rules.

An illustrative tree model:

```text
dc=example,dc=com
├── ou=people
│   └── uid=linh
└── ou=groups
    └── cn=report-readers
```

Trees support organization, lookup scoping, and administration. An OU named after a tenant does not isolate tenants on its own if ACLs and queries still allow crossing boundaries.

### 7.1. DNs can change

When renaming or moving an entry to another branch, the DN can change. Another entry can also be created later at a previously used DN.

Therefore, business data should not assume DN is an immutable key representing the same principal forever.

Some directories support `entryUUID`, a server-assigned operational attribute to identify objects more independently of renames. This purpose is described in [RFC 4530](https://www.rfc-editor.org/rfc/rfc4530.html).

Clients need to check server capabilities and lifecycle policies. Deleting an entry and creating a new one with the same DN must not be assumed to definitely be the same old object.

Applications can maintain a mapping:

```text
(directoryConnectionId, stableDirectoryObjectId)
    -> internalSubjectId
```

Do not just store the DN and automatically transfer all old permissions to whichever entry currently occupies that name.

### 7.2. DN escaping differs from filter escaping

When embedding a name value into a DN, DN handling must be used. When constructing an assertion in a search filter, filter handling must be used.

The two contexts have separate representations, described in [RFC 4514](https://www.rfc-editor.org/rfc/rfc4514.html) and [RFC 4515](https://www.rfc-editor.org/rfc/rfc4515.html) respectively.

Do not use a custom function that replaces a few characters and apply it to both. Appropriate DN and filter builder libraries should be used, while keeping base DN and search scope clear.

Having a schema does not prevent LDAP injection if the application concatenates input directly into query expressions.

## 8. Group schema and membership relationships

Group example:

```ldif
dn: cn=report-readers,ou=groups,dc=example,dc=com
objectClass: top
objectClass: groupOfNames
cn: report-readers
member: uid=linh,ou=people,dc=example,dc=com
```

`groupOfNames` requires `cn` and `member`. Consequently, removing the last member may cause the entry to no longer satisfy this schema. The definition is presented in [RFC 4519, Section 3.5](https://www.rfc-editor.org/rfc/rfc4519.html#section-3.5).

If business logic needs empty groups, a suitable model or platform capability must be chosen. Do not arbitrarily add a dummy user as a member just to bypass structural checks, especially when membership is used to grant permissions.

### 8.1. DNs in member do not automatically guarantee referential integrity

`member` values representing DNs do not mean every server automatically updates them when a member entry is renamed, or automatically cleans up all links when an entry is deleted.

Referential integrity features and actual configuration must be checked. If absent, provisioning or reconciliation jobs must handle orphaned relationships.

For applications using stable internal subject keys, mappings and reconciliation can be maintained between directory relationships and application memberships.

### 8.2. Directory groups are not automatically application roles

A group named `report-readers` is insufficient to conclude every application must grant permission to read all reports.

A managed mapping from source groups to roles or permissions is required, along with tenant and resource scope. Whether nested groups count must also follow specific capabilities and policies, not be inferred from class names.

Permission to add members to a group can become permission to grant indirect access. Group modification ACLs must be evaluated alongside permission lifecycles.

## 9. Extending schema for IAM linking

Suppose an application needs to store an internal subject code on user entries. Requirements include:

```text
Attribute: x-exampleIamSubjectId
Illustrative value: usr-1042
At most one value per entry
Case-sensitive per chosen matching
Not user-editable
Uniqueness enforced within managed scope
```

These are application design requirements. Not every part of them is enforced solely by defining the attribute type.

### 9.1. Choosing OIDs and names

Each new element needs a managed OID; names should use a distinct prefix to limit collisions. [OpenLDAP's schema extension guide](https://www.openldap.org/doc/admin26/schema.html) explains managing OIDs, names, and additional definitions.

The example below uses branch `1.3.6.1.4.1.32473` for documentation. Enterprise Number 32473 is reserved for examples per [RFC 5612](https://www.rfc-editor.org/rfc/rfc5612.html); do not use this sample branch as an actual allocation for production systems.

### 9.2. Defining the attribute

Illustrative attribute type description:

```text
( 1.3.6.1.4.1.32473.1.1
  NAME 'x-exampleIamSubjectId'
  DESC 'Application subject identifier'
  EQUALITY caseExactMatch
  SYNTAX 1.3.6.1.4.1.1466.115.121.1.15
  SINGLE-VALUE )
```

In the example:

- `NAME` is the name used by clients.
- `EQUALITY` selects the matching rule enabling equality comparison.
- `SYNTAX` points to Directory String.
- `SINGLE-VALUE` restricts the number of values on one entry.

Directory String syntax does not by itself enforce `usr-...` formatting rules, system-wide uniqueness, or whether the editor is permitted to reassign account links.

If the code must strictly follow a character set and canonical form, the business layer must enforce those rules consistently with how the directory compares values.

### 9.3. Defining the auxiliary class

```text
( 1.3.6.1.4.1.32473.2.1
  NAME 'x-exampleIamIdentityLink'
  DESC 'Application identity association'
  SUP top
  AUXILIARY
  MUST x-exampleIamSubjectId )
```

This class adds the requirement to have a subject code for entries carrying it. It does not replace the `inetOrgPerson` structure.

After the appropriate schema is loaded and permitted to apply, the illustrative entry becomes:

```ldif
dn: uid=linh,ou=people,dc=example,dc=com
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
objectClass: x-exampleIamIdentityLink
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.com
x-exampleIamSubjectId: usr-1042
```

These description snippets are not universal schema-loading commands for every product. Packaging, schema modification permissions, and deployment checks depend on the server.

### 9.4. Permission to edit link codes

If users can edit `x-exampleIamSubjectId` themselves to someone else's code, the application could be led to link the wrong account if it trusts only this field.

Write permissions must be restricted to controlled linking workflows, verifying the target principal and preserving change history. Link codes must be established with appropriate evidence, not client-declared strings.

Adding a field to schema only helps the server understand the field; it does not prove content accuracy or that the writer has identity authority.

## 10. Reading the active schema

Clients should not assume every directory has the same classes, attributes, or extension configurations.

To discover the subschema governing an entry, LDAP provides the `subschemaSubentry` operational attribute on that entry. After obtaining the referenced DN, the client performs a base search on the subschema with filter `(objectClass=subschema)` and requests the schema attributes to read. See [RFC 4512, Section 4.4](https://www.rfc-editor.org/rfc/rfc4512.html#section-4.4).

Illustrative query intent, not deployment commands:

```text
Step 1:
    base: uid=linh,ou=people,dc=example,dc=com
    scope: base
    filter: (objectClass=*)
    requested attributes:
        subschemaSubentry

Step 2:
    base: DN received from subschemaSubentry
    scope: base
    filter: (objectClass=subschema)
    requested attributes:
        attributeTypes
        objectClasses
        matchingRules
        ldapSyntaxes
```

Do not assume the schema DN is always `cn=schema`, or that schema published at the root DSE necessarily governs every entry.

Reading schema also depends on permissions and server capabilities. Published info, integration contracts, and testing on the actual platform must be combined; do not infer every visible schema can be used in every way.

### 10.1. Operational attributes

Fields such as creation time, modification time, or server-managed UUIDs typically serve operational purposes.

They may need to be explicitly requested when reading and are subject to access restrictions. A response omitting a field does not prove that field does not exist; the client may not have requested it or may lack read permission.

Do not take an entry's `modifyTimestamp` as the email verification time or confirmation time of an individual attribute. Editing a display name can also update the entry modification timestamp.

Similarly, do not turn server-managed metadata into self-service data. Users should not be able to edit source evidence or link identifiers merely because a profile API accepts a multi-field object.

## 11. Schema and authorization protect two different aspects

| Requirement | What schema can participate in | Mechanism still needed |
| --- | --- | --- |
| Entry must have subject code when using auxiliary class | Checking required attribute | Process to establish accurate code |
| Field has only one value | Attribute cardinality | Uniqueness across entries when needed |
| A syntactically valid value | Syntax check | Business semantics validation |
| Users edit only their own profiles | Not a function of MUST/MAY | Authentication and ACL or corresponding authorization |
| Group members can read resources | Representing group and members | Permission mapping and resource checks |
| Tenant A cannot read tenant B | Can assist organizing data | Search scope, ACLs, and application checks |
| Suspended accounts cannot access | Can have status-representing field | Lifecycle, session, and permission enforcement mechanisms |

`MAY` does not mean "any caller can write." `MUST` does not mean "everyone must be allowed to read." Those are structural constraints, distinct from operation permissions.

### 11.1. A standard schema does not automatically define IAM status

Do not assume every user entry has a universal standard attribute named `enabled` or `suspended` with the same semantics across all directories.

Account status, authenticator locks, and membership suspension may be represented by mechanisms specific to the product or application. Actual capabilities must be read and mapped clearly.

Deleting or changing a password field is not a universal account-disabling method. Lifecycle operations must consider active authentication paths and remaining valid sessions.

### 11.2. Data scope affects IAM

An application might look up `uid` properly yet use an overly broad base DN, causing two tenants sharing a username to produce ambiguous results.

One should not pick the first entry when multiple results appear and treat it as the right person. Proper namespaces, search scopes, and uniqueness rules are required.

Stable identifiers must remain unchanged per policy; display names, tree positions, and email addresses can change without transferring permissions to another person.

## 12. Designing schema for real needs

Before adding an attribute, determine:

1. What does the value represent in business logic?
2. Is there already a standard attribute matching the semantics?
3. Which source has authority to create or edit it?
4. Is single or multiple value needed?
5. What are the comparison and lookup methods?
6. Where do uniqueness or immutability scopes sit?
7. Do clients and target systems understand that field?
8. How are read, write, and data lifecycle enforced?

### 12.1. Do not reuse attributes merely for convenience

Do not cram all roles, tenants, and statuses into one `description` string and ask services to parse it themselves.

For example:

```text
description = "tenant-a:admin;tenant-b:reader;active=true"
```

That approach loses data types, individual semantics, and the ability to manage each relationship separately. An inconsistent delimiter or value can cause consumers to interpret it differently.

If complex relational data does not fit the current field model, separate relationship entries or storage in the application's permission store may be needed. Not every IAM structure needs to be forced into the same user entry.

### 12.2. Do not alter the meaning of standard classes to fit local needs

Changing the definition of a standard OID in one environment can make clients believe they are using the same schema while the meaning has changed.

Extensions should use separate managed elements or choose an already supported suitable structure. Maintain mapping documentation and versions so connectors know the active contract.

A well-extended schema does not just "let the server write," it also lets parties understand the same value in the same way.

### 12.3. Avoid using relaxation mechanisms as a default solution

Using `extensibleObject` or turning off schema checking to handle every error can hide flaws in the model.

`extensibleObject` does not turn every undefined field name into a valid attribute and does not remove required attributes from other classes. Exact platform-supported mechanisms must be understood before use.

If a client sends an unfamiliar field, the proper approach is to check contracts, mappings, and extension needs instead of unconditionally opening up write permissions or data structures.

## 13. Phased schema changes

A seemingly small change can affect existing data, connectors, filters, and access permissions. For instance, adding `MUST` can cause old entries or update requests to fail the contract.

A design process may include:

| Phase | Work to do |
| --- | --- |
| Discovery | Read schema, clients, and data currently in use |
| Design | Choose OID, name, syntax, matching, cardinality, and ACLs |
| Compatibility check | Evaluate legacy data and integration points |
| Extension | Add definitions and read mechanisms tolerant of missing data |
| Backfill data | Populate from authoritative sources, check conflicts |
| Switch usage | Move lookups or decisions to new data within controlled scope |
| Reconciliation | Check replicas, consumers, and referential relationships |
| Cleanup | Remove old parts only when no dependencies remain and rollback plan exists |

This is an illustrative planning process, not a requirement that every product supports dynamic schema changes in the same way.

### 13.1. Example: migrating from DN to a stable link code

A legacy application stored DNs as user keys. To adopt a dedicated subject code, one can:

```text
1. Define suitable field and auxiliary class.
2. Establish evidence-backed mapping between existing entries and subjects.
3. Write the code and auxiliary class using operations satisfying valid states.
4. Check for no duplicates and no mis-linked accounts.
5. Switch clients to look up by the managed key.
6. Test entry rename, move, deletion, and recreation.
```

If the auxiliary class requires a field, do not deploy in steps that leave entries temporarily missing required attributes. Operations and ordering fitting server capabilities must be chosen.

Do not automatically infer mappings solely from matching email or name. Badly ingested data at this stage can transfer permissions between two accounts.

### 13.2. Changing matching or cardinality

Switching from multi-valued to single-valued requires handling entries that currently have multiple values first. Do not let the server drop the remaining values without a business decision.

Changing comparison rules can create groups of values treated as equivalent or alter results of existing queries. Data and related uniqueness rules must be analyzed, not just checking whether the new schema is syntactically valid.

### 13.3. Consistency across nodes

In multi-node deployments, clients write to one place yet read or fail over to another. One must verify that required schema and data are present at all serving points per platform mechanisms.

Do not assume changing schema on one node synchronizes all replicas immediately. Schema distribution mechanisms, update order, and rollback capabilities must be checked separately.

Schema rollback is also not just deleting a definition. Entries or clients may already depend on the new attribute; a plan is needed to handle that data and those references.

## 14. Testing with structure and IAM behavior

| Scenario | What to verify |
| --- | --- |
| Entry has complete classes and required attributes | Accepted in the configured environment |
| Missing inherited required attribute | Does not pass checks merely because subclass omits repeating it |
| Sending undefined attribute | Handled accurately per schema, does not auto-create field |
| Writing multiple values into single-value field | Not stored violating cardinality |
| Two entries share subject code | Uniqueness mechanism beyond cardinality operates per scope |
| User tries to edit link code themselves | Rejected per update permissions |
| Values differing in case | Results match chosen matching and normalization rules |
| Special characters in names or filters | Handled in exact context without altering query structure |
| User's DN changes | Application links still follow stable identifier |
| Delete then recreate entry with same DN | Does not automatically receive old entry's data and permissions |
| Removing last member from group | Fits group schema and business workflow |
| Moving or deleting member | Group references are updated or reconciled |
| Connector sends semantically wrong field | Not used to grant permissions just because server saved it |
| Client reads on replica | Schema and required data satisfy design |
| Schema change then rollback | Does not orphan entries, clients, or dependent permissions |

Schema testing does not replace permission testing. Valid writes must run under appropriate actors; rejected cases must prove the intended boundary is protecting it, not just that the server went down.

Both data changes and application impact should be tested: which identity is resolved, which memberships are used, and which permissions change. That helps uncover mapping bugs invisible to syntax checks.

## 15. Diagnosing errors at the right layer

| Symptom | Investigation direction |
| --- | --- |
| Server does not recognize attribute name | Is schema loaded, are name or OID correct |
| Entry violates object class | Required attributes, permitted attributes, and inheritance chain |
| Invalid syntax value | Data type and encoding per actual schema |
| Single-value field written with multiple values | Input data and update operation |
| Parent or base entry not found | DN, existing tree, and operation scope |
| Insufficient access permissions | Connection identity and ACLs for exact entry/attribute |
| Write succeeds yet search fails | Matching, filter, base DN, cache, and mapping |
| Data present on this node yet missing on another | Deployment and synchronization state |
| Valid schema yet application grants wrong permissions | Attribute source, subject links, and IAM policy |

Do not fix every error by using admin accounts or disabling schema checks. Doing so may make operations pass in tests while masking model or permission bugs.

When investigating, keep sufficient error info while avoiding logging bind passwords, secrets, or unnecessary full personal data.

## 16. Applying in identity systems

Directory schema is the data representation contract. It helps servers and clients agree on entry types, attributes, syntaxes, and comparison methods.

An IAM design must also keep stable identifiers, authoritative sources, and data edit permissions clear. Schema-valid groups, emails, or subject codes become trustworthy inputs only with corresponding governance processes.

When modifying schema, check the impact chain from entries to connectors, caches, account links, and access decisions. This perspective keeps the identity directory both well-structured and supportive of the accurate permission lifecycle of users and workloads.
