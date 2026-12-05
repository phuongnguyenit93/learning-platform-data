# Managing Schema Changes and Legacy Data Compatibility

In **Spring Data LDAP**, Java entities, repositories, and filters all depend on the schema enforced by the LDAP server. When a system needs to add an attribute, change an object class, normalize data, or deprecate a legacy attribute, that change simultaneously affects the **directory schema, existing data, and running application versions**.

A schema change can be valid for new entries while breaking old entries. For example, changing an attribute from optional (`MAY`) to required (`MUST`) renders entries without a value invalid; switching an attribute from multivalued to `SINGLE-VALUE` can cause existing data to violate the schema; renaming or deleting an attribute can prevent older application versions from reading it.

Therefore, schema migrations must be planned as data contract changes. This lesson presents the **expand–migrate–contract** strategy: expand the schema in a backward-compatible way, migrate legacy data in a controlled manner, transition applications to the new model, and only then narrow or remove legacy structures.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish backward-compatible schema changes from breaking changes.
- Differentiate changes to attribute types, object classes, cardinality, syntax, and matching rules.
- Plan migrations for existing LDAP data, not just new entries.
- Apply the **expand–migrate–contract** strategy when multiple application versions operate concurrently.
- Design idempotent backfills that can resume after errors and throttle load on the directory.
- Deploy schemas using OpenLDAP or Active Directory mechanisms.
- Update ODM entities, repositories, and `LdapTemplate` operations in stages.
- Verify data, replication, access permissions, and rollback options before contracting.
- Write integration tests proving both old and new applications remain compatible during the transition phase.

## 2. Schema Is a Contract Between the Application and Directory

An LDAP entry is not merely a bag of name–value pairs. The server validates entries against active object classes, attribute types, syntaxes, matching rules, and schema constraints.

Example user entry:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
```

Suppose the application needs to add `employeeType` to distinguish permanent employees from contractors. This change spans multiple parts:

1. The server must recognize the `employeeType` attribute type.
2. An object class attached to the entry must allow this attribute, such as via `MAY` or an appropriate auxiliary object class.
3. Legacy entries must be backfilled if business rules require a value.
4. The Java entity must map the new field.
5. Older application versions must continue functioning while entries are being updated.

If you only update the Java entity and deploy, the server may return `undefinedAttributeType` or `objectClassViolation`. If you only update the schema without migrating data, new code may read null values on legacy entries.

### 2.1. Four Layers That Must Change in Sync

| Layer | Components | Question to Answer |
| --- | --- | --- |
| Schema server | `attributeTypes`, `objectClasses`, syntax, matching rules | Will the server accept the new entries and values? |
| Directory data | Legacy entries, DNs, attributes, and values | Does existing data satisfy the new contract? |
| Java model | ODM annotations, Java types, converters | Can the entity read/write both new and legacy data properly? |
| Application | Repositories, filters, APIs, batch jobs | Can running versions coexist safely? |

A schema migration is complete only when all four layers are consistent.

## 3. Classifying Schema Changes by Compatibility Level

Not all schema changes carry the same risk. Before deploying, determine which category a change falls into.

| Change | Typical Impact | Initial Assessment |
| --- | --- | --- |
| Add a new optional attribute (`MAY`) | Legacy entries lacking the field remain valid; old apps usually ignore unknown fields. | Typically compatible if the new schema is deployed first. |
| Add an auxiliary object class with optional attributes | Legacy entries remain untouched; new entries can attach the class. | Typically compatible if the server permits that class. |
| Add a required attribute (`MUST`) | Legacy entries missing a value become invalid. | Breaking unless backfilled and all writers are updated first. |
| Change attribute from multivalued to `SINGLE-VALUE` | Entries currently holding multiple values violate the schema. | Breaking; data must be normalized beforehand. |
| Change attribute from single-valued to multivalued | Scalar Java models and legacy logic may fail to handle multiple values. | Potentially breaking at the application tier even when accepted by the server. |
| Change syntax | Legacy data may become invalid or converters may break. | High risk; usually create a new attribute and migrate. |
| Change equality/substring matching rule | Search, compare, uniqueness, and deduplication results may change. | Can alter business behavior. |
| Rename an attribute or object class | Legacy readers/writers may not recognize the new name. | Breaking unless aliases or a transition path are maintained. |
| Delete an attribute/object class | Legacy data and applications may still reference it. | Perform only after the contract phase. |
| Change structural object class | Affects entry type and valid inheritance chain. | Highly sensitive; requires dedicated design and testing. |

**Safety rule:** prefer additive changes (adding optional elements) first; avoid directly altering the semantics of an attribute already used by multiple applications.

### 3.1. Adding `MAY` Is Usually Safer Than Adding `MUST`

Given a current object class:

```text
NAME 'appPerson'
STRUCTURAL
MUST ( cn $ sn )
MAY ( mail $ telephoneNumber )
```

adding a new attribute to `MAY` usually allows legacy entries to stay valid:

```text
NAME 'appPerson'
STRUCTURAL
MUST ( cn $ sn )
MAY ( mail $ telephoneNumber $ employeeType )
```

However, adding `employeeType` to `MUST` requires every entry of this class to carry a value under the new constraint. If legacy entries have not been backfilled, the server may reject edits or entry creations that fail the schema.

A common strategy is:

1. Initially declare `employeeType` as `MAY`.
2. Deploy applications that can read the field when present while writing it for new/updated entries.
3. Backfill legacy entries.
4. Verify all target entries contain valid values.
5. Only if server-level enforcement is truly needed, consider promoting it to `MUST` via a supported, tested schema change.

Not every business rule needs a field to become `MUST` in the schema; you can keep `MAY` and validate at the application tier if some valid entry types legitimately lack a value.

### 3.2. Changing Cardinality

Suppose `mail` can currently hold multiple values:

```ldif
mail: alice@example.org
mail: alice@work.example.org
```

If the schema or Java model switches to single-valued:

- The directory may reject entries holding multiple values if the new schema sets `SINGLE-VALUE`.
- A Java `String mail` field cannot represent all legacy values.
- You must define which value is kept, which moves to another attribute, and how duplicates are handled.

Conversely, when moving from scalar to multivalued, the server may accept extra values while old code reading a `String` may not know which value to pick. That is still a breaking change at the application tier.

### 3.3. Do Not Arbitrarily Modify Syntax or Matching Rules

Syntax governs data format; matching rules govern how values are compared. Changing them can affect:

- Whether existing data remains valid.
- Whether equality/substring filters return the same result set.
- Whether previously equivalent values still match as duplicates.
- Whether directory indexes must be rebuilt or updated.
- Whether Java applications need new converters or normalizers.

When new semantics differ significantly, the safer approach is usually **creating a new attribute type with a new OID**, migrating data, and maintaining the legacy field during the transition.

## 4. OID Assignment Rules and Extending Schemas

LDAP attribute types and object classes are identified by OIDs. An OID is a stable identifier and must not be reused for a different definition merely because an old name was retired.

When creating a custom schema:

- Use an OID arc validly managed by your organization, typically based on a Private Enterprise Number.
- Document the OID, name, description, syntax, matching rules, cardinality, and inheritance relationships.
- Choose stable attribute/object class names with namespace conventions to prevent collisions.
- Never copy an illustrative OID from a blog or another organization's example as an internal OID.
- Never alter a published definition in a way that causes servers/replicas to interpret the same OID differently.

Illustrative example—**the OID below is a placeholder only and must not be deployed verbatim**:

```text
attributeTypes: (
  1.3.6.1.4.1.<enterprise-number>.10.1
  NAME 'appEmployeeType'
  DESC 'Employment classification used by the application'
  EQUALITY caseIgnoreMatch
  SUBSTR caseIgnoreSubstringsMatch
  SYNTAX 1.3.6.1.4.1.1466.115.121.1.15
)
```

Auxiliary object class:

```text
objectClasses: (
  1.3.6.1.4.1.<enterprise-number>.10.2
  NAME 'appEmployeeAux'
  SUP top
  AUXILIARY
  MAY appEmployeeType
)
```

Using an auxiliary class can be appropriate when adding application attributes without altering the existing structural class. However, verify that the server supports that class and entry rule; never attach auxiliary classes indiscriminately to every entry.

## 5. The Expand–Migrate–Contract Strategy

When an application uses rolling deployments, multiple instances, or multiple consumers accessing LDAP concurrently, you cannot assume all code upgrades simultaneously. A safe workflow divides changes into three phases.

```mermaid
flowchart TD
    A["Current schema and application"] --> B["EXPAND: add new structure as optional"]
    B --> C["Deploy reader compatible with both old and new"]
    C --> D["Deploy new writer / controlled dual-write"]
    D --> E["MIGRATE: backfill legacy data in batches"]
    E --> F["Validate: count, check invariants and errors"]
    F --> G["Switch reader to new field"]
    G --> H["Stop writing old field"]
    H --> I["CONTRACT: remove old dependencies after consumers finish"]
    I --> J["Schema and application in target state"]
```

### 5.1. Expand

The goal is introducing new storage capability without invalidating legacy entries:

1. Add the new attribute type to the schema.
2. If needed, add an auxiliary object class or add the attribute to `MAY`.
3. Keep the legacy attribute/object class intact.
4. Deploy the schema to nodes/replicas serving the application.
5. Verify every server has loaded the new schema before deploying code that writes the new field.

Older applications generally ignore unknown attributes, yet this must be tested against actual ODMs, converters, and serializers. An older version might read the entire entry and overwrite the whole attribute set, inadvertently wiping out the new field if its mapper or update logic does not preserve unmapped attributes.

### 5.2. Migrate

Transform existing data:

- Read using bounded paging/batching.
- Process entry by entry without loading the entire directory into heap.
- Derive new values from legacy data using deterministic rules.
- Write changes idempotently so runs can be repeated.
- Record checkpoints and counts of successes, skips, conflicts, and errors.
- Rate-limit writes to avoid overloading the LDAP server or replication.
- Reconcile data after backfilling.

### 5.3. Contract

Remove legacy structures only after:

- All readers have switched to the new attribute.
- All writers have stopped writing the old attribute.
- Batch jobs and external applications no longer reference the old name.
- Legacy data has been migrated or archived per policy.
- Verified backups/recovery options and an appropriate rollback plan are in place.
- The new schema is stable across replicas.

Contract is the highest-risk phase because it removes compatibility with legacy consumers.

## 6. Migration Example: From `employeeNumber` to `appEmployeeCode`

Suppose the legacy application uses:

```ldif
employeeNumber: E-10042
```

Business requirements want a new attribute `appEmployeeCode` to separate internal application codes from the directory's general employee number concept.

**Do not change the old attribute's OID or alter its syntax in place.** Create a new attribute with an OID under your organization's enterprise arc, keeping the old attribute during the transition.

### 6.1. Pre-Migration State

```text
Schema:
  employeeNumber: currently used by legacy application
  appEmployeeCode: does not exist yet

Entry:
  uid=alice
  employeeNumber=E-10042

Application:
  v1 reads/writes employeeNumber
```

### 6.2. Expand Schema

After defining the new attribute and deploying it to servers:

```text
Schema:
  employeeNumber: unchanged
  appEmployeeCode: new, optional, same data-compatible syntax
```

If a separate object class is needed, add an auxiliary class with `MAY appEmployeeCode`. Legacy entries do not need the new class attached until migration begins or new fields are written, depending on schema design and administrative workflow.

### 6.3. Deploy Forward-Compatible Applications

New readers can prefer the new field while falling back to the legacy field when data has not yet been backfilled:

```java
public String resolveEmployeeCode(Person person) {
    if (person.getAppEmployeeCode() != null
            && !person.getAppEmployeeCode().isBlank()) {
        return person.getAppEmployeeCode();
    }
    return person.getEmployeeNumber();
}
```

This is temporary compatibility logic. Add metrics to track how often the fallback is still used. Once the fallback count remains stably at 0 and is verified across all replicas/consumers, you can plan removing the legacy read path.

New writers can write both attributes in one LDAP Modify operation to keep legacy consumers working:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

public void updateEmployeeCode(
        LdapTemplate ldapTemplate,
        Name personDn,
        String employeeCode) {

    var oldValue = new BasicAttribute("employeeNumber");
    oldValue.add(employeeCode);

    var newValue = new BasicAttribute("appEmployeeCode");
    newValue.add(employeeCode);

    ModificationItem[] changes = {
        new ModificationItem(DirContext.REPLACE_ATTRIBUTE, oldValue),
        new ModificationItem(DirContext.REPLACE_ATTRIBUTE, newValue)
    };

    ldapTemplate.modifyAttributes(personDn, changes);
}
```

This example assumes both attributes are single-valued and accept the same value. If old and new attributes have different semantics, never copy blindly. One Modify request updates a single entry; migrating thousands of entries is still not a directory-wide transaction.

### 6.4. Backfilling Legacy Entries

Illustrative LDIF:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
changetype: modify
add: appEmployeeCode
appEmployeeCode: E-10042
-
```

When run multiple times, `add` can fail if the value already exists. The migration job must inspect the current state or use a replace strategy aligned with cardinality and data ownership. Never blindly ignore all `attributeOrValueExists` errors, as doing so can mask an existing value that differs from the expected one.

### 6.5. Validate and Switch Readers

After backfilling, verify:

- Number of entries having `employeeNumber` in the migration scope.
- Number of entries having `appEmployeeCode`.
- Number of entries having both values where they differ.
- Entries missing both or having invalid values.
- Uniqueness if business rules require uniqueness.
- Query results from both new and legacy applications.

Switch readers to the new field only when invariants pass and every replica the application may read has the migrated data.

### 6.6. Contract

Once no legacy consumers remain:

1. Stop dual-writing the `employeeNumber` attribute.
2. Monitor for a period to confirm no legacy readers/writers remain.
3. Back up or archive legacy data per audit requirements.
4. Remove the old attribute from entries if policy requires.
5. Remove the old definition from the schema only when no entries, applications, or admin tools still use it.

Never delete schema definitions before cleaning up data and confirming no consumers remain.

## 7. Designing Safe, Resumable Backfills

A good migration job does not depend on running cleanly in a single shot. It must be able to stop mid-run, resume after failures, and produce no bad data when re-run.

### 7.1. Idempotency

An idempotent migration produces the same end state whether run once or multiple times on the same source data.

Example rules:

```text
If appEmployeeCode is absent:
    read employeeNumber
    normalize according to approved rules
    write appEmployeeCode
If appEmployeeCode is present and equals expected value:
    skip
If appEmployeeCode is present but differs:
    record conflict for manual handling or explicit policy resolution
```

Do not overwrite a newer value updated by a user while the migration job is running. Before replacing, verify whether the legacy source is still the source of truth.

### 7.2. Paging and Load Limits

Large directories must be read in pages:

- Use the LDAP paged results control if supported by the server.
- Limit entries per page and concurrent requests.
- Request only attributes needed for migration.
- Set timeouts on searches and write operations.
- Apply delays/backoff when the server is overloaded or returns transient errors.
- Monitor latency, connection pools, replication lag, and LDAP errors.

Do not assume `countLimit` is equivalent to paging. Count limit caps total results; paged results control lets you iterate over large result sets across multiple pages.

### 7.3. Checkpointing and Retries

Checkpoints can be stored outside LDAP according to the application's operational setup:

| Field | Purpose |
| --- | --- |
| Migration ID/version | Identifies the migration run. |
| Last processed DN or cursor | Resumes from the right position. |
| Processed count | Tracks entries processed. |
| Success/skipped/conflict/error count | Tracks outcomes. |
| Started/updated timestamp | Investigates progress and runtime. |
| Error sample/reference | Looks up failing entries without logging sensitive data. |

A DN can change if an entry is renamed/moved; if the server provides an appropriate immutable identifier such as `entryUUID` or `objectGUID`, consider using it as the checkpoint identifier. Do not assume every directory shares the same identifier attribute.

Retries should apply only to transient errors such as communication failures or busy/unavailable responses per policy. Schema errors, invalid syntax, constraint violations, or data conflicts must be classified and handled separately.

### 7.4. Example of Updating a Single-Valued Attribute

The example below applies only to a new attribute confirmed single-valued in the schema. `REPLACE_ATTRIBUTE` allows re-running with the same value without creating duplicates:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

public class EmployeeCodeMigration {
    private final LdapTemplate ldapTemplate;

    public EmployeeCodeMigration(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void writeTargetValue(Name dn, String employeeCode) {
        if (employeeCode == null || employeeCode.isBlank()) {
            throw new IllegalArgumentException(
                    "employeeCode must have a value");
        }

        var target = new BasicAttribute("appEmployeeCode");
        target.add(employeeCode);

        ldapTemplate.modifyAttributes(
                dn,
                new ModificationItem[]{
                    new ModificationItem(
                            DirContext.REPLACE_ATTRIBUTE, target)
                });
    }
}
```

This is a single-entry write helper, not a complete migration runner. A runner still needs paging, checkpointing, source-value validation, a conflict policy, bounded retries, safe logging, and summary reporting.

For multivalued attributes, `REPLACE_ATTRIBUTE` overwrites the entire value set; if you only want to add a value, use `ADD_ATTRIBUTE` after reading/checking membership or follow an explicit reconciliation workflow. Never use replace on a multivalued attribute unless you own the entire set of values.

## 8. Compatibility Across Multiple Application Versions

During a rolling deployment, the following may coexist:

- App v1, knowing only the old attribute.
- App v2, knowing both old and new attributes.
- A migration job running backfills.
- Another consumer that only reads LDAP and cannot upgrade immediately.

This matrix helps evaluate compatibility:

| Schema/data state | App v1 (legacy) | App v2 (forward-compatible) |
| --- | --- | --- |
| Only legacy attribute present | Works | Reads fallback from legacy attribute. |
| New schema deployed, data not backfilled | Usually works if new schema is additive | Reads with fallback; writes both if needed. |
| Some entries have both | Reads legacy field | Prefers new field; reconciles when needed. |
| All entries backfilled | Reads legacy field | Reads new field. |
| Stopped writing legacy field | Works only while legacy field is still maintained | Works with new field. |
| Legacy field removed | No longer compatible | Works if all legacy dependencies were removed. |

**Never execute the contract phase while App v1 still exists.** An old instance may still be running in an autoscaling group, worker queue, batch job, or external consumer unseen by the deployment team.

### 8.1. Dual-Read

During the transition phase, new readers can read the new field first and fall back to the legacy field:

```java
public String employeeCode(Person person) {
    String current = person.getAppEmployeeCode();
    if (current != null && !current.isBlank()) {
        return current;
    }
    return person.getEmployeeNumber();
}
```

Dual-read is helpful while backfill is incomplete. Still, add metrics to see how often the fallback is still hit. Once the fallback count stays steadily at 0 and is verified across all replicas/consumers, you can plan removing the legacy read path.

### 8.2. Dual-Write

During the transition phase, new writers can write both the legacy field and the new field:

- Keeps legacy consumers able to read new data.
- Ensures both fields hold identical values per migration rules.
- Writes within a single LDAP Modify operation on the same entry whenever possible.
- Emits metrics if either update fails.

Do not dual-write indefinitely. Maintaining two copies creates drift risk. Establish a target date to stop writing the legacy field and enforce a single source of truth after migration.

### 8.3. Legacy Consumers Can Inadvertently Delete the New Field

A subtle risk occurs when legacy code reads an entry and writes back the full attribute set. If its mapper is unaware of the new attribute, an update operation may strip that field or alter object classes.

Before rolling out, check:

- Does repository `save`/`update` replace all attributes or only mapped fields?
- What operations are `LdapTemplate.update(...)`/`modifyAttributes(...)` performing?
- Does the mapper preserve unmapped attributes?
- Does any job overwrite whole entries from an old snapshot?

Test with an entry containing the new field and run the legacy application's update path. Confirm the new field remains intact if compatibility requires it.

## 9. Renaming or Replacing an Attribute

LDAP schemas have no safe “attribute rename” operation where renaming one attribute automatically updates all clients. An attribute type can have multiple descriptors/aliases in the schema, yet support for adding aliases and exact server semantics must be verified. Aliases do not replace updating code and checking consumers.

When you need to rename or change semantics:

1. Create a new attribute with a new OID if it is a new definition.
2. Keep the old attribute in the schema and data.
3. Have new applications read both, preferring the new field.
4. Backfill from the old attribute to the new attribute.
5. Dual-write while legacy consumers still exist.
6. Monitor fallback and legacy field usage.
7. Stop writing the old field, then stop reading the old field.
8. Clean up legacy data, and only then consider removing the schema definition.

Never reuse the old attribute's OID for a new meaning. If an old name must remain as an alias, verify that the server schema supports it and applications handle that name properly.

## 10. Changing Object Classes

Changing object classes can affect entry validity more broadly than adding an optional attribute.

### 10.1. Adding an Auxiliary Class

When adding application-specific attributes, you can define an auxiliary class with `MAY` attributes. Example:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
changetype: modify
add: objectClass
objectClass: appEmployeeAux
-
add: appEmployeeType
appEmployeeType: permanent
-
```

Deploy the schema defining `appEmployeeAux` before attaching the class to entries. If you add the class before the server knows its definition, the operation may be rejected.

### 10.2. Changing a Structural Class

Changing a structural class requires checking:

- The `SUP` chain and class kinds (`STRUCTURAL`, `AUXILIARY`, `ABSTRACT`).
- The server's structural object class rules.
- Inherited `MUST`/`MAY` attributes.
- Whether the DN and naming attributes remain valid.
- Whether applications filter on a specific `objectClass`.

Do not change a structural class merely to “add one field.” An auxiliary class or adding an optional attribute to an existing class is usually far less disruptive, if allowed by the schema and server.

## 11. Workflow Differences Between OpenLDAP and Active Directory

Schema migrations must follow each directory vendor's administrative mechanisms. Never share one schema file or rollout workflow across all servers.

| Topic | OpenLDAP | Active Directory |
| --- | --- | --- |
| Schema storage | Can use schema files or dynamic configuration `cn=config`. | Schema is stored in the schema naming context as `classSchema` and `attributeSchema` objects. |
| Extending schema | Load/register attribute types and object classes via server configuration. | Create schema objects via AD workflows, usually with appropriate schema/LDAP admin tools. |
| Replication scope | Depends on OpenLDAP topology and replication configuration. | Schema replicates forest-wide; changes involve the Schema Master and replication. |
| Modification privileges | Requires config/schema admin privileges. | Requires Schema Admins privileges and forest procedures. |
| Pre-rollout checks | Verify schema is loaded on each server serving the app. | Verify schema has replicated to the required DCs. |
| Rollback | Depends on change type and `cn=config`/schema file management. | Replicated schema objects are typically hard to reverse; requires compatible design and governance. |

### 11.1. OpenLDAP

OpenLDAP commonly manages schemas in two ways:

- **Static schema configuration:** schemas are declared via configuration files or `include` directives depending on setup.
- **Dynamic configuration (`cn=config`):** schemas are managed as configuration entries, typically using `olcAttributeTypes` and `olcObjectClasses`.

Illustrative LDIF adding a schema to `cn=config`:

```ldif
dn: cn=appEmployee,cn=schema,cn=config
objectClass: olcSchemaConfig
cn: appEmployee
olcAttributeTypes: ( 1.3.6.1.4.1.<enterprise-number>.10.1
  NAME 'appEmployeeType'
  DESC 'Application employee type'
  EQUALITY caseIgnoreMatch
  SUBSTR caseIgnoreSubstringsMatch
  SYNTAX 1.3.6.1.4.1.1466.115.121.1.15 )
olcObjectClasses: ( 1.3.6.1.4.1.<enterprise-number>.10.2
  NAME 'appEmployeeAux'
  SUP top AUXILIARY
  MAY appEmployeeType )
```

This is an illustrative structure. The OID must be replaced with your organization's valid OID; exact syntax and loading depend on version and configuration. Updating `cn=config` requires administrative privileges and should be preceded by configuration backups.

Do not assume a schema change on one node has replicated to every node. Check topology, syncrepl, and the state of each consumer endpoint.

### 11.2. Active Directory

In Active Directory, the schema is a forest-wide component. Schema objects are managed in the schema naming context and replicate to domain controllers across the forest.

Before extending the schema:

- Identify the Schema Master role holder and change approval process.
- Use valid OIDs and check for `lDAPDisplayName` collisions.
- Review `attributeSyntax`, `oMSyntax`, `isSingleValued`, `systemOnly`, `mustContain`, and `mayContain`.
- Verify Schema Admins permissions/delegation per organizational policy.
- Verify replication and schema queryability across relevant DCs.
- Assess impacts on apps using `sAMAccountName`, `userPrincipalName`, `objectGUID`, `objectSid`, `member`, and AD-specific attributes.

Do not assume an AD schema change can be rolled back by deleting created schema objects. Some schema changes are designed to be permanent or have limited reversibility. Therefore, favor additive changes and test thoroughly before release.

## 12. Updating Spring Data LDAP ODM

After expanding the schema, Java entities can add the new field. However, deployment timing depends on the migration stage.

### 12.1. Entity Compatible With Both Legacy and New Data

Example:

```java
package com.example.directory;

import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson",
        "appEmployeeAux"
    }
)
public class Person {
    @Id
    private Name dn;

    @Attribute(name = "employeeNumber")
    private String employeeNumber;

    @Attribute(name = "appEmployeeCode")
    private String appEmployeeCode;

    protected Person() { }

    public String getEmployeeNumber() { return employeeNumber; }
    public String getAppEmployeeCode() { return appEmployeeCode; }
}
```

The new field may be `null` for legacy entries not yet backfilled. Business code must handle that state intentionally; do not assume ODM fills a default value when an LDAP attribute is absent.

If `appEmployeeAux` is only attached to entries during migration, verify whether ODM can read legacy entries lacking that auxiliary class under the same repository/entity mapping. If the mapping requires that class on every entry, you may need separate profiles/entities or a rollout strategy that prevents new readers from rejecting legacy entries.

### 12.2. Do Not Force an Optional Field to Be Required in Java

While legacy data still lacks the attribute, the Java model should reflect potential absence:

```java
@Attribute(name = "appEmployeeCode")
private String appEmployeeCode; // May be null during the transition phase.
```

Do not write default constructors/getters returning dummy values that might accidentally be persisted back to the directory. If defaults exist, clarify whether they are business defaults, migration defaults, or display-only values.

### 12.3. When the Legacy Field Is Retired

Once the contract phase is complete:

- Remove the legacy field from the entity if no consumers remain.
- Remove fallback logic from services.
- Remove queries/filters referencing the legacy attribute.
- Remove dual-write logic.
- Update test fixtures and API documentation.
- Remove the schema definition only after auditing the entire directory and all consumers.

Never delete the Java field before verifying that every code path, batch job, and external integration has transitioned.

## 13. Updating Data with Spring LDAP

Spring Data LDAP repositories are convenient for entity operations; for migrations requiring per-attribute control, `LdapTemplate.modifyAttributes(...)` is usually clearer.

### 13.1. Setting the Value on the New Attribute

Example for a single-valued attribute:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

public void setEmployeeCode(
        LdapTemplate ldapTemplate,
        Name dn,
        String employeeCode) {

    var attribute = new BasicAttribute("appEmployeeCode");
    attribute.add(employeeCode);

    ldapTemplate.modifyAttributes(
            dn,
            new ModificationItem[]{
                new ModificationItem(
                        DirContext.REPLACE_ATTRIBUTE, attribute)
            });
}
```

`REPLACE_ATTRIBUTE` replaces the attribute's current value. This example is safe for migration when the target attribute is single-valued and the migration owns that value. For multivalued attributes, replace can wipe out other values; read/merge/reconcile or use `ADD_ATTRIBUTE` when appropriate.

### 13.2. Removing Legacy Values After Transition

Only after confirming the new attribute holds accurate data:

```java
var oldAttribute = new BasicAttribute("employeeNumber");
ldapTemplate.modifyAttributes(
        dn,
        new ModificationItem[]{
            new ModificationItem(
                    DirContext.REMOVE_ATTRIBUTE, oldAttribute)
        });
```

This operation destroys legacy data. Never run it during the initial backfill phase. Before removing, confirm values were migrated, backups meet requirements, and no legacy consumers remain.

### 13.3. A Single Modify Request Can Hold Multiple Changes

Adding a new field and updating an old field can be combined into one `ModificationItem[]` for a single entry. An LDAP Modify request applies modifications in request order as a single operation on the entry; however, a batch spanning thousands of entries does not become a global transaction.

If one entry fails, the job should log that entry separately and continue per policy. Never assume multiple `modifyAttributes` calls across multiple DNs commit or roll back together.

## 14. Verifying Integrity After Migration

A successful backfill does not guarantee data compatibility. Business invariants must be verified.

Example with `employeeNumber` and `appEmployeeCode`:

| Check | Expected Condition |
| --- | --- |
| Entry has legacy value | Has corresponding new value or is classified as an exception. |
| Both fields present | Values match according to defined normalization rules. |
| Entry missing both | Tracked in an action list; not silently ignored. |
| Duplicate new values | Handled per business/schema uniqueness rules. |
| Invalid syntax/format | Not written; error record created for remediation. |
| Out-of-scope entries | Untouched by the migration. |
| Multiple replicas | Reading from required endpoints yields consistent results within expected replication tolerances. |

### 14.1. Counting and Reconciliation

Record:

- Total entries in scope.
- Entries with the legacy field.
- Entries with the new field.
- Entries having both and matching.
- Entries with conflicts or insufficient data.
- Entries rejected by schema/ACLs.
- Final timestamp and checkpoint.

Use the exact same filter, base DN, scope, and read permissions when comparing before/after counts; changing search scope between counts makes numbers non-comparable.

### 14.2. Checking Replication

In replicated directories, schemas and data can arrive on replicas at different times. If applications read across multiple endpoints:

- Never route traffic to a replica lacking the new schema.
- Monitor replication lag and schema replication errors.
- Avoid concurrent backfills across multiple writable replicas unless the topology safely supports multi-master writes.
- Select a single writer/leader or orchestrated workflow matching the directory architecture.
- After migration, verify read endpoints see the new data before removing fallbacks.

Never assume every LDAP replication topology provides immediate consistency.

## 15. Rollback and Recovery

Schema migrations rarely have a simple rollback like rolling back a Java deployment. Backfilled data or replicated schemas may not be safely reversible.

### 15.1. Phase-by-Phase Rollback

| Phase | Action on Failure |
| --- | --- |
| Before expand | No directory changes; revise plan. |
| After expand, before backfill | Roll back application; additive schemas can usually remain safely. |
| During backfill | Stop job, keep checkpoint, classify errors; do not bulk-delete the new field. |
| After backfill, before reader switch | Continue using legacy reader; keep new data for investigation. |
| After reader switch, while dual-writing | Roll back app to legacy reader if old field is still written and synchronized. |
| After stopping writes to legacy field | Rolling back to old app may require restoring dual-write or reverse backfill. |
| After contract/removing legacy field | Complex rollback; requires restoring from backup or running a verified reverse migration. |

### 15.2. Additive Schemas Can Stay

If an optional attribute was added yet the application rollout fails, the new schema definition can usually remain while rolling back code, provided it does not alter legacy entry validity or introduce other risks. Immediate schema removal is unnecessary.

Deleting schema definitions may be restricted by the server once an attribute/object class has been used on entries. Before deleting, remove all references and verify server behavior.

### 15.3. Back Up Before Destructive Changes

Before:

- Deleting attributes across many entries.
- Changing cardinality.
- Removing an object class.
- Changing a structural class.
- Contracting a legacy attribute.

ensure you have a backup/LDIF export or equivalent recovery mechanism with tested restoration. Backups must include required data and metadata; an untested dump is not a complete recovery plan.

## 16. Testing Schema Migrations

Tests must cover both legacy and new data. Creating only new entries under the new schema misses compatibility bugs.

### 16.1. Test Matrix

| Case | What to Verify |
| --- | --- |
| Legacy entry missing new attribute | New app reads and handles `null`/fallback properly. |
| New entry with new attribute | ODM maps proper types and repositories query accurately. |
| Entry with both legacy and new attributes | Precedence/conflict rules are clear. |
| Backfill run twice | Does not create duplicate values or overwrite newer data unintentionally. |
| Backfill stopped mid-batch | Can resume from checkpoint. |
| Multivalued target attribute | Does not accidentally erase other values during replace. |
| Entry violating schema | Job classifies error instead of marking success. |
| Legacy app reading migrated entry | Legacy field stays compatible during transition. |
| Legacy app updating entry with new field | New field is not stripped unintentionally. |
| Replication lag | Readers do not switch before replicas meet readiness criteria. |
| App rollback | Legacy readers continue working with current-phase data. |
| Contract | No consumers still reference legacy attributes/object classes. |

### 16.2. Unit Tests for Compatible Readers

Example testing fallback logic:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class EmployeeCodeResolverTest {
    private final EmployeeCodeResolver resolver =
            new EmployeeCodeResolver();

    @Test
    void readsLegacyValueWhenNewAttributeIsAbsent() {
        var person = new PersonFixture()
                .employeeNumber("E-10042")
                .appEmployeeCode(null)
                .build();

        assertEquals("E-10042", resolver.resolve(person));
    }

    @Test
    void prefersNewValueAfterMigration() {
        var person = new PersonFixture()
                .employeeNumber("E-10042")
                .appEmployeeCode("E-10042")
                .build();

        assertEquals("E-10042", resolver.resolve(person));
    }
}
```

This is a unit test for fallback rules. Add integration tests against a real directory to confirm ODM reads entries properly with and without the attribute.

### 16.3. Integration Testing Schema Validation

Against a test directory:

1. Create entries under the legacy schema.
2. Install the extended schema.
3. Read legacy entries using the new entity.
4. Add the new attribute and read back.
5. Run the backfill a second time to verify idempotency.
6. Test an entry missing a `MUST` attribute or having invalid syntax to confirm server rejection.
7. Run legacy readers against migrated entries.
8. Run the legacy app's update path and verify the new field is preserved.

LDAP result codes can vary across servers/providers; tests should verify the expected error class/schema semantics and assert exact numeric codes only when the target environment is fixed.

## 17. Pre-Deployment Checklist

### Schema Design

- [ ] Inventory existing attributes, object classes, and consumers.
- [ ] New OIDs belong to a valid enterprise arc and do not reuse old OIDs.
- [ ] Syntax, matching rules, cardinality, and `MUST`/`MAY` are confirmed.
- [ ] Structural and auxiliary classes have been evaluated.
- [ ] Additive changes are prioritized over breaking changes.

### Data

- [ ] Baseline counts of current entries and values are captured.
- [ ] Transformation, default, and conflict rules are approved.
- [ ] Backfill includes paging, checkpointing, bounded retries, and idempotency.
- [ ] Metrics exist for successes, skips, conflicts, and errors.
- [ ] Workflow exists to remediate invalid or missing data.

### Application

- [ ] ODM entities can read both legacy and new entries.
- [ ] Reader fallback has metrics and a retirement criterion.
- [ ] Dual-write exists only for the necessary transition window.
- [ ] Legacy code does not strip the new field when updating entries.
- [ ] Repositories, filters, and APIs have been verified on the new schema.

### Operations

- [ ] Schema is deployed across required servers and replicas.
- [ ] Backups exist and restore has been tested.
- [ ] Rollout schedule, checkpoints, and stop conditions are defined.
- [ ] Separate rollback plans exist for each phase.
- [ ] Contract begins only after all legacy consumers are gone.

## 18. Practice Exercises

**Exercise 1.** An application needs to add `employeeType` to user entries. Why is adding the attribute to `MAY` usually safer than adding it directly to `MUST`?

**Answer:** Legacy entries without the new attribute remain valid when it is `MAY`. Making it `MUST` immediately can cause entries missing values to violate the schema and fail edits/writes.

**Exercise 2.** An attribute currently holds multiple values. Can you set `SINGLE-VALUE` right after changing the Java field from `Set<String>` to `String`?

**Answer:** No. You must audit and normalize entries holding multiple values, decide which value to retain, and check all legacy consumers before changing cardinality.

**Exercise 3.** Why should changing an active attribute's syntax usually be done by creating a new attribute?

**Answer:** Legacy values may become invalid, matching/filter semantics change, and legacy Java converters can break. A new attribute allows migrating data while keeping legacy readers working during the transition.

**Exercise 4.** A backfill processed 60% of entries and stopped due to a network outage. Should you wipe all new fields and start over from scratch?

**Answer:** Not by default. Use checkpoints and an idempotent migration to resume; inspect per-entry status, classify errors, and preserve already-updated valid data.

**Exercise 5.** App v1 reads only `employeeNumber`, while App v2 reads `appEmployeeCode` first and falls back. When can the legacy field be deleted?

**Answer:** After all readers, writers, batch jobs, and consumers have transitioned, fallback usage is zero, new data is verified, and a recovery plan is ready. Never contract while v1 instances remain.

**Exercise 6.** A legacy app reads an entry and replaces the entire attribute set. What can happen after a new app adds an attribute?

**Answer:** The legacy app may inadvertently delete the new attribute it does not know about. Test the legacy app's update path or ensure writers only modify attributes they own.

**Exercise 7.** An OpenLDAP schema changed on one node. Can you route all traffic to that node and consider the migration done?

**Answer:** No. Verify schema/data replication and the state of all replicas applications can read or write; topologies may experience replication lag.

**Exercise 8.** After contracting and deleting the legacy attribute, can you roll back simply by rolling back the application binary?

**Answer:** No. The old binary depends on the legacy data; you may need to restore from backup or run a reverse migration. That is why contract must be the final step after verifying consumers and recovery options.

## 19. Takeaways

- **Schema migration is a data contract change**, not just adding a field in Java.
- Adding optional attributes (`MAY`) is usually easier to keep compatible than adding `MUST`; cardinality, syntax, and matching rules can alter legacy data behavior.
- Never reuse OIDs or arbitrarily alter the semantics of published attributes.
- Use **expand–migrate–contract**: expand the schema, deploy compatible readers/writers, backfill and validate data, and only then remove legacy structures.
- Backfills require idempotency, paging, checkpoints, categorized retries, rate limiting, and conflict handling.
- Dual-read/dual-write are transitional mechanisms; add metrics and exit criteria to avoid long-term drift.
- Check whether legacy writers might accidentally wipe out new attributes when replacing whole entries.
- OpenLDAP and Active Directory have different schema and replication workflows; deploy according to the actual vendor and topology.
- Spring Data LDAP ODM must handle both legacy and new entries during transitions; new fields may be absent and must be handled explicitly.
- Contract only after no legacy consumers remain, data is verified, and backup/restore has been tested.

## References

- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html): attribute types, object classes, schemas, and definition rules.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): Modify operations and entry update semantics.
- [RFC 4517 — LDAP: Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517.html): syntaxes and matching rules.
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/3.3/odm.html): mapping entities and attributes with ODM.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): modify operations and directory access.
- [OpenLDAP Administrator's Guide — Schema Specification](https://www.openldap.org/doc/admin26/schema.html): schema definitions and schema management in OpenLDAP.
- [OpenLDAP Administrator's Guide — Configuration](https://www.openldap.org/doc/admin26/slapdconf2.html): dynamic configuration and `cn=config`.
- [Microsoft Learn — Active Directory Schema](https://learn.microsoft.com/en-us/windows/win32/ad/active-directory-schema): schema objects, attributes, and classes in AD.
- [Microsoft Learn — Schema Master](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/understand-the-active-directory-schema): managing schemas and the Schema Master role in Active Directory.
