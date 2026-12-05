# Using ODM `create`, `update`, and `delete` Operations

## 1. How Does ODM Write LDAP Entries Using Java Objects?

In **Spring Data LDAP**, an application can map directory entries to Java objects via **Object-Directory Mapping (ODM)**. Annotations describe the `objectClass`, DN, and LDAP attributes; `LdapTemplate` uses that metadata to create, read, update, or delete entries.

For example, an employee stored in the directory:

~~~ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
telephoneNumber: +84 28 1234 5678
~~~

The application can map this entry to `PersonEntry`, update the email, and call `ldapTemplate.update(person)`. Spring LDAP reads the current state and generates the necessary LDAP modifications for the mapped object.

The three main ODM write operations are:

- **Create:** creates a new entry with the declared DN and `objectClass`.
- **Update:** synchronizes the state of the mapped object with the existing entry.
- **Delete:** deletes the entry at the object's DN.

ODM reduces manual construction of `Attributes` and `ModificationItem` for common cases. However, LDAP remains a hierarchical directory with its own schemas, DNs, and linking rules. ODM operations do not turn LDAP into a relational database with cascades, upserts, or multi-entry transactions.

After this lesson, you will be able to:

1. Declare an ODM entity with `@Entry`, `@Id`, `@Attribute`, `@DnAttribute`, and `@Transient`.
2. Create entries using `LdapTemplate.create`.
3. Update attributes using `LdapTemplate.update`.
4. Delete entries using `LdapTemplate.delete`.
5. Use `LdapRepository` for DN-based CRUD.
6. Distinguish attribute updates, entry moves, and `ModifyDN` operations.
7. Handle schemas, permissions, references, and write errors safely.
8. Test the CRUD lifecycle against an LDAP directory.

> **Principle:** ODM manages object-to-entry mapping. The DN, schema, ACLs, and LDAP server behavior still govern whether an operation is valid.

## 2. The ODM Mapping Model

An ODM-managed class needs metadata so Spring LDAP knows how to create and read entries.

### 2.1. Core annotations

| Annotation | Role | Notes |
| --- | --- | --- |
| `@Entry` | Declares `objectClass` values and optional base DN | Required on ODM entities |
| `@Id` | Maps the entry's DN onto the object | Field must be `javax.naming.Name` or a subtype |
| `@Attribute` | Maps a Java field to an LDAP attribute | Used when field name differs from attribute name or type config is needed |
| `@DnAttribute` | Maps a field to an RDN component in the DN | Supports only `String` fields |
| `@Transient` | Marks a field not persisted as an LDAP attribute | Useful for computed fields or application-only data |

`@Entry` and `@Id` are the two required annotations. Unannotated fields are generally mapped by Java field name to an LDAP attribute of the same name. Therefore, never add extra fields to an entity without deciding explicitly whether they are persisted to the directory.

### 2.2. `@Entry` and `objectClass`

Example:

~~~java
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Transient;

@Entry(
    base = "ou=people",
    objectClasses = {
        "inetOrgPerson",
        "organizationalPerson",
        "person",
        "top"
    }
)
public class PersonEntry {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    @DnAttribute("uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    @Transient
    private String displayLabel;

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }

    public String getSurname() { return surname; }
    public void setSurname(String surname) {
        this.surname = surname;
    }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }

    public String getDisplayLabel() { return displayLabel; }
    public void setDisplayLabel(String displayLabel) {
        this.displayLabel = displayLabel;
    }
}
~~~

In this example:

- `@Entry` declares the object classes managed by the entity and the base `ou=people`.
- `@Id` holds the entry's DN.
- `uid` is both an LDAP attribute and an RDN component, so it carries both `@Attribute` and `@DnAttribute`.
- `displayLabel` is used only in Java and is not written to LDAP because of `@Transient`.

When creating an entry, ODM uses only the declared `objectClass` values. Those object classes and attributes must satisfy the directory schema. When reading/mapping an existing entry, all `objectClass` values on the entry must be covered by `@Entry` for the entry to match the ODM entity. Therefore, declare all object classes the entity needs to manage; do not assume ODM automatically preserves undeclared object classes when creating a new entry.

### 2.3. `@Id` and DN

The DN identifies the entry in the LDAP tree. The `@Id` field must have type `Name`:

~~~java
@Id
private Name dn;
~~~

A DN can be supplied directly:

~~~java
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "alice")
    .build();

person.setDn(dn);
~~~

This snippet assumes `ContextSource.base=dc=example,dc=org`; DNs passed to Spring LDAP are relative to that base. When configuring a different base, verify whether DNs are relative or full to avoid duplicating the suffix.

Never construct DNs by string concatenation or split them by commas. Use `LdapNameBuilder` or `LdapName` to handle escaping and RDN structure properly.

### 2.4. `@DnAttribute` and RDN values

`@DnAttribute` lets ODM read a value from the DN instead of solely from an LDAP attribute of the same name:

~~~java
@DnAttribute("uid")
private String uid;
~~~

For the DN:

~~~text
uid=alice,ou=people,dc=example,dc=org
~~~

ODM can extract `alice` from the `uid=alice` component of the DN. If no explicit DN is set in `@Id`, ODM can compute the DN from `@DnAttribute`-annotated fields; once computed, the DN is assigned back onto the object.

`@DnAttribute` supports only `String` fields. `index` can be specified when a DN has multiple RDN components to map; if `index` is specified, `name` is ignored. Indices must match how Spring LDAP orders RDNs; verify with tests against real DNs rather than guessing from how the DN string is written.

An easily overlooked detail: `@DnAttribute` does not automatically make a field transient. The field is still mapped as an LDAP attribute by default. If a field represents only a DN component and is not an attribute to persist, combine it with `@Transient`.

### 2.5. Data types and converters

ODM must convert between Java types and LDAP attribute values. Simple string fields map directly. For multi-valued, binary, or domain-specific attributes, check converters and attribute syntax.

Examples:

| LDAP Attribute | Common Java Representation | Notes |
| --- | --- | --- |
| `cn`, `sn`, `mail` | `String` | Single-valued or multi-valued string attribute per schema |
| `uniqueMember` | `Set<Name>` | Values are DNs; must preserve `Name` structure |
| `jpegPhoto` | `byte[]` | Binary data |
| `objectGUID` | `byte[]` | Binary identifier in Active Directory |
| Custom schema timestamps | Appropriate Java type or `String` | Requires consistent converter and format |

Never convert binary attributes via `String.valueOf(byte[])`. If the application needs custom Java types, register an appropriate `Converter` with `ObjectDirectoryMapper`/`ConversionService` per your version's configuration.

## 3. Configuring `LdapTemplate` and Repositories

### 3.1. `LdapTemplate`

`LdapTemplate` uses `ContextSource` to connect to the directory. It can create a default `ObjectDirectoryMapper` to process ODM annotations.

Minimal Java configuration example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryConfiguration {

    @Bean
    LdapContextSource contextSource() {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://ldap.example.org:636");
        source.setBase("dc=example,dc=org");
        source.setUserDn("uid=app-writer,ou=service-accounts,dc=example,dc=org");
        source.setPassword(System.getenv("LDAP_BIND_PASSWORD"));
        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(LdapContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
~~~

This is an illustrative example. In production, credentials should come from a secret manager or secure environment configuration; verify TLS certificates and hostnames. The writer account should only hold permissions on the required branches and attributes.

### 3.2. ODM Repository

Spring Data LDAP supports repositories over ODM-annotated entities:

~~~java
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<PersonEntry> {
}
~~~

`LdapRepository<T>` uses `Name` as its default ID type because an LDAP entity's ID is its DN. Standard CRUD methods are available:

~~~java
personRepository.save(person);
personRepository.findById(dn);
personRepository.existsById(dn);
personRepository.delete(person);
personRepository.deleteById(dn);
~~~

To pass `LdapQuery` to a repository, extend `LdapRepository` rather than only `CrudRepository`.

Spring Data LDAP uses Spring LDAP's ODM annotations, specifically `org.springframework.ldap.odm.annotations.Id`. Never substitute `org.springframework.data.annotation.Id` or JPA's `@Id` in an LDAP entity.

### 3.3. Enabling repository scanning

Repositories can be enabled with `@EnableLdapRepositories`:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@Configuration
@EnableLdapRepositories(basePackages = "com.example.directory.repository")
public class LdapRepositoryConfiguration {
}
~~~

Ensure the repository is wired to the `LdapTemplate`/`ContextSource` for the right directory. If an application connects to multiple directories or has multiple `LdapTemplate` beans, configure repositories explicitly so writes never hit the wrong directory.

## 4. Create: Creating a New Entry with ODM

### 4.1. Computing the DN from `@DnAttribute`

In `PersonEntry` above, the entity base is `ou=people` and `uid` is a DN attribute. We can let ODM compute the DN:

~~~java
import org.springframework.ldap.core.LdapTemplate;

public PersonEntry createPerson(
        LdapTemplate ldapTemplate,
        String uid,
        String commonName,
        String surname,
        String email) {

    PersonEntry person = new PersonEntry();
    person.setUid(uid);
    person.setCommonName(commonName);
    person.setSurname(surname);
    person.setEmail(email);

    ldapTemplate.create(person);

    // After create, ODM may assign the computed DN to the @Id field.
    return person;
}
~~~

With base `ou=people` and `ContextSource.base=dc=example,dc=org`, the expected DN is:

~~~text
uid=alice,ou=people,dc=example,dc=org
~~~

To avoid collisions, `uid` must comply with naming rules and be unused within the uniqueness scope. The new DN also requires the parent `ou=people` to already exist.

### 4.2. Creating with an explicit DN

If you do not want the DN computed from `@DnAttribute`, set `@Id` before calling create:

~~~java
Name dn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "alice")
    .build();

PersonEntry person = new PersonEntry();
person.setDn(dn);
person.setUid("alice");
person.setCommonName("Alice Nguyen");
person.setSurname("Nguyen");
person.setEmail("alice@example.org");

ldapTemplate.create(person);
~~~

When `@Id` already has a value, ODM uses that DN for the new entry. This is useful when the DN is determined by an explicit business rule or when the entity lacks enough `@DnAttribute` fields to compute it automatically.

Never supply both an explicit DN and conflicting RDN fields. For example, `@Id` pointing to `uid=alice` while field `uid` is `bob` creates an inconsistent object; validate before writing.

### 4.3. Conditions for `create` to succeed

Create must satisfy these key conditions:

1. The DN can be resolved from `@Id` or `@DnAttribute`.
2. The parent entry exists.
3. The DN is not already used by another entry.
4. Declared `objectClass` values exist in the schema.
5. All `MUST` attributes of those object classes have values.
6. Attribute syntax, cardinality, and naming rules are valid.
7. The bind identity has Add permission at the target parent.

For example, `inetOrgPerson` requires attributes per its schema, where `cn` and `sn` are mandatory. If omitted, the server returns a schema violation error.

### 4.4. `create` is not an upsert

`ldapTemplate.create(person)` creates a new entry. If the DN already exists, the operation fails with an entry-already-exists error; it does not fall back to an update.

Do not write logic like "call create, ignore error if it fails". Decide the business rule explicitly:

- If a new record is required, detect collisions and return a clear error.
- If updating when already present is desired, read the entry by DN and perform a controlled update.
- If create-or-update behavior is required, build a dedicated service to resolve state and handle race conditions.

Checking `existsById` before `create` is only a preflight check; another client can still create the same DN between the check and the Add operation. The LDAP server makes the final uniqueness decision.

## 5. Read: Reading Mapped Objects

ODM also provides read operations to fetch objects before update/delete.

### 5.1. Finding by DN

~~~java
import javax.naming.Name;

PersonEntry person = ldapTemplate.findByDn(dn, PersonEntry.class);
~~~

`findByDn` reads the entry at `dn` and maps it to the ODM class. The DN must point to an entry matching the `@Entry` metadata.

### 5.2. Finding by filter

~~~java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

PersonEntry person = ldapTemplate.findOne(
    query()
        .base("ou=people")
        .where("uid").is("alice"),
    PersonEntry.class
);
~~~

For dynamic input values, use the query builder for safe filter construction; never concatenate input into filter strings. When not found, handle the result per your API and library version rather than assuming an object is always returned.

### 5.3. Repository `findById`

~~~java
Optional<PersonEntry> result =
    personRepository.findById(dn);
~~~

`findById` uses the DN as ID. DNs can change if an entry is renamed or moved, so do not treat the DN as a stable business identifier if business logic must track the same object across moves.

## 6. Update: Updating Entry Attributes

### 6.1. Read and then mutate the object

A typical update workflow consists of:

1. Read the current entry.
2. Modify the needed business fields.
3. Call `ldapTemplate.update(entry)`.
4. Re-read the entry to verify.

Example:

~~~java
public PersonEntry updateEmail(
        LdapTemplate ldapTemplate,
        Name dn,
        String newEmail) {

    PersonEntry person =
        ldapTemplate.findByDn(dn, PersonEntry.class);

    person.setEmail(newEmail);

    ldapTemplate.update(person);

    return ldapTemplate.findByDn(dn, PersonEntry.class);
}
~~~

`update` uses ODM metadata to determine which attributes to write. When the DN has not changed, Spring LDAP reads the current state in the directory, computes the diffs, and executes an LDAP Modify with the corresponding `ModificationItem`s.

This relieves the application from manually creating `BasicAttribute` and `ModificationItem` for routine field edits.

### 6.2. Update synchronizes object state, not an arbitrary PATCH

Read the full object before modifying:

~~~java
PersonEntry person = ldapTemplate.findByDn(dn, PersonEntry.class);
person.setEmail("alice.new@example.org");
ldapTemplate.update(person);
~~~

Never construct a fresh object with only `dn` and `email` populated and pass it as a PATCH object unless you have explicitly designed how the remaining fields behave. ODM operates on mapped fields; null fields or empty collections can cause attributes to be modified or removed depending on mapping and current state.

If you only want to change one attribute without reading/mapping the whole entity, `LdapTemplate.modifyAttributes(...)` may fit better because the change is explicit. Distinguish the two needs:

- **ODM update:** updates a mapped object and diffs it against the existing entry.
- **Explicit attribute modification:** changes only the specifically requested attribute.

### 6.3. Multi-valued attributes

For multi-valued attributes, ODM can map to an appropriate collection. For example, a group using `uniqueMember` holding DNs:

~~~java
@Entry(
    objectClasses = {"top", "groupOfUniqueNames"},
    base = "ou=groups"
)
public class GroupEntry {

    @Id
    private Name dn;

    @Attribute(name = "cn")
    @DnAttribute("cn")
    private String name;

    @Attribute(name = "uniqueMember")
    private Set<Name> members;

    // getters/setters
}
~~~

After reading the group, you can add or remove a member:

~~~java
group.getMembers().add(memberDn);
ldapTemplate.update(group);

group.getMembers().remove(memberDn);
ldapTemplate.update(group);
~~~

ODM supports `Name`-typed attribute values; when computing diffs, DNs are compared by `Name` semantics rather than raw string formatting. This helps when textual DN formatting differs while representing the same DN.

However, `groupOfUniqueNames` requires `uniqueMember` per schema. Do not remove the last member if doing so leaves the entry schema-invalid. Also preserve `NameAndOptionalUID` syntax if the application uses the optional UID component.

### 6.4. Computed fields and `@Transient`

A display-only field must never accidentally become an LDAP attribute:

~~~java
@Transient
private String displayLabel;
~~~

If `@Transient` is omitted, ODM may map the field by Java name. When the object is updated, that field participates in the write and can cause an undefined-attribute schema error or persist unintended data.

With `@DnAttribute`, remember the field is still mapped as an LDAP attribute by default. Add `@Transient` only when that DN component should not be stored as a separate attribute.

## 7. When `update` Changes the DN

This is an important distinction in ODM.

### 7.1. Changing an RDN field can trigger a move

If a class uses `@DnAttribute` to compute the DN and the field contributing to the DN changes, the computed DN will differ from the old DN. The ODM `update` API handles this case: if the recomputed DN differs from the current DN, the implementation may perform an **unbind of the old entry followed by a bind of the new entry**.

Example:

~~~text
Old DN:
uid=alice,ou=people,dc=example,dc=org

New computed DN:
uid=alice.nguyen,ou=people,dc=example,dc=org
~~~

When the `uid` field changes, the DN computed from `@DnAttribute` changes accordingly.

### 7.2. ODM move is not identical to LDAP `ModifyDN`

Per the Spring LDAP API, the update path when the computed DN differs can be:

~~~text
unbind(old DN)
bind(new DN)
~~~

This deletes the old entry and binds a new entry from the mapping. It **differs from LDAP `ModifyDN`** executed server-side via `modrdn`.

Practical differences matter:

- Server-side referential integrity may behave differently on `ModifyDN` compared to an `unbind`/`bind` sequence.
- DN references in `member`, `uniqueMember`, `manager`, or custom attributes may need to be updated separately.
- Operational metadata, audit logs, and replication can differ.
- If the new bind fails after the old unbind succeeded, the entry may temporarily exist at neither DN.

If business logic genuinely requires rename/move under LDAP `ModifyDN` semantics, use `LdapTemplate.rename(oldDn, newDn)` and handle references per directory policy. Never mutate an `@DnAttribute` field and assume `update` always invokes `ModifyDN`.

### 7.3. When should `LdapTemplate.rename` be used?

Use explicit `rename` when:

- You need to change an RDN or parent using the server's `ModifyDN` operation.
- You want to leverage configured referential integrity / linked attributes.
- You need explicit control over `oldDn` and `newDn`.
- You want to separate moving the entry from updating other business attributes.

Example:

~~~java
ldapTemplate.rename(oldDn, newDn);
~~~

After a rename, previously loaded Java objects still hold the old DN. Re-read the entry at the new DN, verify any stable ID, and update `@Id`/internal mappings to reflect the new state.

## 8. Delete: Deleting Entries via ODM

### 8.1. Deleting a loaded object

~~~java
PersonEntry person = ldapTemplate.findByDn(dn, PersonEntry.class);

ldapTemplate.delete(person);
~~~

`LdapTemplate.delete(Object)` reads the DN from `@Id`; if no explicit DN is present, ODM can compute the DN from `@DnAttribute` fields.

Delete requires the entry to exist and the bind identity to have delete permissions. If the entry was already deleted or the DN is invalid, the server/provider returns an error.

### 8.2. Deleting via repository

~~~java
personRepository.delete(person);
personRepository.deleteById(dn);
~~~

The repository provides standard CRUD methods. `deleteById` uses the DN as ID. When pre-deletion checks are needed, perform business and authorization checks in the service layer rather than having controllers call the repository directly.

### 8.3. LDAP does not auto-cascade deletes like an ORM

If an entry has child entries, standard LDAP servers refuse to delete the parent before child entries are handled. Example:

~~~text
ou=people,dc=example,dc=org
└── uid=alice,ou=people,dc=example,dc=org
~~~

You cannot assume deleting `ou=people` automatically deletes Alice. For subtrees, establish an explicit workflow:

1. Define the subtree scope authorized for deletion.
2. List descendants and related DN references.
3. Process child entries in proper order, typically leaf-to-parent.
4. Update/remove references on other entries per policy.
5. Delete the parent once no children remain.
6. Verify the outcome and write audit logs.

Never call `deleteAll()` on a repository in an ordinary business service; it is broad in scope and can delete every entity under the repository base.

### 8.4. Delete and references from other entries

LDAP does not automatically guarantee that every attribute holding a DN is updated or removed when the target entry is deleted. Depending on the server, overlays or linked attributes may maintain some relationships; custom attributes may remain unmanaged.

Before deleting a user, inspect:

- `member` and `uniqueMember` on groups.
- `manager`, `owner`, `seeAlso`.
- Custom DN-valued attributes.
- External databases and caches.
- Integrated systems referencing DNs.

If relationships must stay consistent, remove/replace references through a verified workflow. Never assume `ldapTemplate.delete(person)` cascades across every group.

### 8.5. Hard delete or disable?

Some IAM systems do not delete entries immediately when an employee leaves. Instead, they lock the account, move its OU, revoke entitlements, or keep a tombstone per retention policy.

Account-disabling attributes vary across directory vendors. For instance, certain Active Directory account-control attributes have no direct equivalent in OpenLDAP. Use the policy and attributes suited to your server and business logic; never invent a generic attribute assuming every directory interprets it the same way.

## 9. Repository `save`: Create or Update?

### 9.1. `save` depends on the entity's new-state detection

`LdapRepository` inherits Spring Data's CRUD contract. Under the default implementation, the repository must decide whether an entity is new or existing to choose create vs. update.

Under default detection, the DN is the entity's ID:

- ID absent (`null`): entity is treated as new and `save` invokes create.
- ID present: entity is treated as existing and `save` invokes update.
- If the entity implements `Persistable`, `isNew()` controls this decision.

Watch out: ODM can compute the DN from `@DnAttribute` during create. When using `repository.save`, check how new entities are detected in your Spring Data LDAP version. When you need certainty about whether an operation is create or update, call `ldapTemplate.create(...)` or `ldapTemplate.update(...)` directly in the appropriate service method.

### 9.2. `save` is not an atomic upsert

Never treat `save` as SQL `INSERT ... ON CONFLICT DO UPDATE`. Detecting whether an entity is new and executing the LDAP operation are separate steps subject to race conditions:

~~~text
Worker A: checks entity does not exist yet
Worker B: creates entry at that DN
Worker A: calls create
LDAP server: entryAlreadyExists
~~~

When multiple writers exist, handle conflicts per business rules. Never catch every create failure and blindly call update, as doing so can update the wrong entry or overwrite another object's data.

### 9.3. `saveAll` does not create a transaction for the entire batch

`saveAll` is convenient for persisting multiple objects, yet it does not wrap all LDAP operations in an atomic transaction. If the 5th entry fails, the preceding entries may already be committed.

For large batches:

- Track success/failure status per entry.
- Use stable identifiers and idempotent handling.
- Persist progress if resumption is needed.
- Never mark an entire batch successful simply because some entries wrote cleanly.

## 10. Common Errors During ODM CRUD

| Error | Possible Cause | Resolution |
| --- | --- | --- |
| Entry already exists on create | Duplicate DN or create invoked twice | Re-read by DN/stable ID and resolve conflict |
| Cannot compute DN | Missing `@Id` and insufficient `@DnAttribute` data | Supply DN or valid RDN fields |
| Parent does not exist | Target base/OU not yet created | Create parents in order and check naming context |
| ObjectClass violation | Missing `MUST` attribute or schema-incompatible object class | Check schema and fixtures |
| Insufficient access rights | Bind identity lacks Add/Modify/Delete permission | Grant least-privilege rights on exact subtree/attributes |
| Attribute syntax error | Java type or value violates LDAP syntax | Check converters, binary, and multi-value mappings |
| Entry not found on update | Wrong DN, entry moved/deleted, or stale ID | Re-resolve via stable ID and source state |
| Delete rejected | Entry has children or ACL denies | Handle subtree/permissions per policy |
| Update unexpectedly deletes fields | Incomplete entity or misunderstood null/empty mapping | Read full entity and test null/empty semantics |
| Move breaks group references | ODM update performed unbind/bind | Use `ModifyDN` when server semantics are needed and reconcile references |
| Communication error after write | Unknown whether server committed | Re-read DN and attributes before retrying |

### 10.1. `CommunicationException` after create/update/delete

If the client loses the connection during a write, the response may be lost after the server already executed the operation. Never retry blindly.

- **Create:** look up the target DN and verify its stable ID/attributes. If the entry was already created accurately, treat create as complete.
- **Update:** re-read the entry and compare target attributes.
- **Delete:** look up the DN; confirm the entry is absent and not merely stale data from a different endpoint/replica.
- If state cannot be determined, keep the operation in an unknown state and reconcile before proceeding.

For operations affecting multiple entries, record an operation ID and per-step status. LDAP does not provide multi-entry ACID transactions by default; an application database's `@Transactional` does not encompass LDAP.

## 11. Testing ODM `create`, `update`, and `delete`

Unit tests can verify the service invokes the right methods, while integration tests against an LDAP directory are needed to verify actual schema, DNs, `objectClass`, and ACLs.

### 11.1. LDIF Fixture

A minimal fixture:

~~~ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people
~~~

The root `dc=example,dc=org` must already be created by directory bootstrap or an earlier fixture. Do not reload the root entry if the test server already has it.

### 11.2. Integration test for CRUD lifecycle

Example with `LdapTemplate`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.LdapTemplate;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class PersonOdmIntegrationTest {

    @Autowired
    LdapTemplate ldapTemplate;

    @Test
    void createReadUpdateDeleteEntry() {
        PersonEntry person = new PersonEntry();
        person.setUid("alice-test");
        person.setCommonName("Alice Test");
        person.setSurname("Test");
        person.setEmail("alice-test@example.org");

        ldapTemplate.create(person);

        assertThat(person.getDn()).isNotNull();

        PersonEntry loaded =
            ldapTemplate.findByDn(person.getDn(), PersonEntry.class);

        assertThat(loaded.getUid()).isEqualTo("alice-test");
        assertThat(loaded.getEmail())
            .isEqualTo("alice-test@example.org");

        loaded.setEmail("alice-updated@example.org");
        ldapTemplate.update(loaded);

        PersonEntry updated =
            ldapTemplate.findByDn(loaded.getDn(), PersonEntry.class);

        assertThat(updated.getEmail())
            .isEqualTo("alice-updated@example.org");

        ldapTemplate.delete(updated);

        assertThat(ldapTemplate.findAll(
            PersonEntry.class
        )).noneMatch(p -> "alice-test".equals(p.getUid()));
    }
}
~~~

This test assumes `PersonEntry` uses `@Entry(base="ou=people")`, `@DnAttribute("uid")`, and the OU fixture already exists. Use unique UIDs per test to avoid collisions. In a real suite, verify absence via specific DN lookup and handle the "not found" exception matching your Spring LDAP version.

### 11.3. Schema and collision tests

Write dedicated tests for:

- Missing required `sn` or `cn`.
- Already-existing DN.
- Non-existent parent OU.
- Unsupported `objectClass` in schema.
- Attribute value violating syntax.
- Read-only bind identity.
- DN computation from `@DnAttribute` when field is missing.
- `@Transient` field not written to directory.
- `@DnAttribute` field also mapping the attribute per annotations.

These tests catch mapping errors before deploying to shared directories.

### 11.4. Testing update behavior when the DN changes

If a class uses `@DnAttribute`, test two scenarios separately:

1. Changing only email: ODM update modifies only the attribute and preserves the DN.
2. Changing a DN-forming field: verify the implementation performs the move per ODM semantics and inspect related references.

If business logic requires server-side `ModifyDN`, tests must call `LdapTemplate.rename` and verify behavior on the actual LDAP vendor. Never use an ODM unbind/bind test result to conclude server referential integrity works.

### 11.5. Testing delete on entries with children

Create an OU containing a child entry, try deleting the parent, and verify the server rejects it per directory semantics. Then delete the child and parent in order. This prevents the application from assuming cascade deletes exist.

## 12. Security When Writing Directory Data

- Grant Add, Modify, and Delete permissions only on the specific OUs and attributes the service needs.
- Separate read bind identities from write bind identities if business and architecture require.
- Use LDAPS/StartTLS and verify certificates/hostnames.
- Never include passwords, tokens, or secret attributes in shared ODM entities.
- Validate DNs and naming attributes before create/move.
- Use filter builders for pre-write queries.
- Never log full entities or `Attributes` when sensitive data is present.
- Audit operation ID, stable ID, DN, and change type per data-protection policies.
- Gate delete and subtree-delete permissions more strictly than routine attribute updates.

ODM only handles mapping. It does not replace authorization in application services or ACLs on the LDAP server.

## 13. Pre-Production Checklist for ODM CRUD

**Mapping**

- [ ] Entity has `@Entry` and `@Id Name`.
- [ ] `objectClasses` match the schema and managed attributes.
- [ ] Fields are explicitly mapped via `@Attribute`, `@DnAttribute`, or `@Transient`.
- [ ] Binary/multi-valued attributes use appropriate Java types and converters.
- [ ] DN is computed or assigned explicitly.

**Create/update**

- [ ] Parent exists and DN does not collide.
- [ ] `MUST` attributes have values.
- [ ] Create is not mistaken for upsert.
- [ ] Update uses the full object, avoiding unintended sparse patches.
- [ ] Null/empty attribute semantics have been tested.
- [ ] If the DN changes, explicitly chose ODM move vs. LDAP `ModifyDN`.
- [ ] References and stable IDs are handled after rename/move.

**Delete**

- [ ] Verified exact entry and delete permissions.
- [ ] Checked child entries and subtrees.
- [ ] Checked DN references from groups and other entries.
- [ ] Did not rely on cascade delete.
- [ ] Appropriate auditing and recovery policies exist.

**Operations**

- [ ] Integration tests exist against the matching directory vendor/schema.
- [ ] Post-write communication errors handled with read-back/reconciliation.
- [ ] No assumption of multi-entry transactions.
- [ ] Credentials sourced from secret store and absent from logs.

## 14. Common Mistakes

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| Using JPA/Spring Data `@Id` annotation | ODM fails to recognize the DN properly | Use `org.springframework.ldap.odm.annotations.Id` |
| Missing `@Entry` or `@Id` | Entity lacks required metadata | Declare both required annotations |
| Incomplete `objectClass` declaration | ODM fails to manage fields/schema properly | Declare all required object classes |
| Assuming Java fields stay in RAM by default | Unannotated fields may be mapped as attributes | Use `@Transient` for non-persistent fields |
| Using `@DnAttribute` without `@Transient` | DN-only field may be written as an LDAP attribute | Combine annotations per intent |
| Calling create as an upsert | Entry collisions or wrong state writes | Distinguish create and update |
| Using an empty entity for update | May unintentionally delete or overwrite attributes | Read full entity then mutate |
| Treating DN-changing update as `ModifyDN` | Reference/operational behavior differs from expectations | Use `LdapTemplate.rename` when `ModifyDN` is needed |
| Deleting a parent with children | Directory rejects deletion | Process descendants first |
| Assuming delete clears group references | Dangling DN references | Reconcile references separately |
| Retrying write immediately after timeout | Duplicate writes or wrong state handling | Re-read directory before retrying |
| Using one admin bind identity for all CRUD | Increases blast radius if credentials leak | Least privilege and role separation |

## 15. Self-Check Questions

1. What problem does ODM solve in Spring LDAP?
2. Why are `@Entry` and `@Id` required?
3. What data type must the `@Id` field have?
4. How do `@Attribute` and `@DnAttribute` differ?
5. Why can an `@DnAttribute` field still be mapped as an LDAP attribute?
6. When is `@Transient` required?
7. Which `objectClass` values does Spring LDAP use when creating an ODM entry?
8. Why do schema `MUST` attributes directly affect `create`?
9. Does `LdapTemplate.create` automatically update when the DN already exists?
10. How does `LdapTemplate.update` generate LDAP Modify operations when the DN is unchanged?
11. When can an ODM update move an entry?
12. Why does an ODM unbind/bind move differ from LDAP `ModifyDN`?
13. When should `LdapTemplate.rename` be called directly?
14. Why should an update start from a fully loaded entity?
15. Based on what state does `LdapRepository.save` choose create vs. update?
16. Why is `save` not an atomic upsert?
17. Where does `LdapTemplate.delete` get the DN?
18. Why doesn't LDAP auto-cascade delete child entries?
19. Are group references automatically updated when an entry is deleted?
20. How do you test partial failures when updating multiple entries?
21. When `CommunicationException` occurs after create, what must be verified before retrying?
22. Why doesn't database `@Transactional` cover LDAP CRUD?
23. Which LDAP permissions should be separated between readers and writers?
24. Design an integration test for the create-read-update-delete lifecycle.

## 16. Summary

Spring LDAP ODM maps LDAP entries to Java objects via `@Entry`, `@Id`, `@Attribute`, `@DnAttribute`, and `@Transient`. `LdapTemplate.create`, `update`, and `delete` provide write operations driven by that metadata; Spring Data LDAP repositories add a CRUD interface using the DN (`Name`) as ID.

Create builds a new entry per DN and object classes; update reads current state and generates the necessary modifications; delete removes the entry identified by DN. Schema, parent DN, permissions, and attribute syntax must still be valid. LDAP does not automatically provide cascade deletes or multi-entry ACID transactions like relational ORMs.

In particular, when a DN computed from `@DnAttribute` changes, ODM update may move the entry via unbind/bind. When server-side LDAP `ModifyDN` semantics and directory referential integrity are required, call `LdapTemplate.rename` explicitly and verify references afterward. For production CRUD, always re-read state after writes, reconcile communication errors, test against the right vendor/schema, and enforce least privilege.

### References

- [Spring LDAP Reference — Object-Directory Mapping (ODM)](https://docs.spring.io/spring-ldap/reference/odm.html).
- [Spring LDAP API — LdapOperations (`create`, `update`, `delete`)](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html).
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html).
- [Spring LDAP Reference — Spring LDAP Repositories](https://docs.spring.io/spring-ldap/reference/repositories.html).
- [Spring Data LDAP API — LdapRepository](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/LdapRepository.html).
- [Spring Data LDAP Reference — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html).
- [RFC 4511 — LDAPv3 Protocol: Add, Modify, Delete and ModifyDN Operations](https://www.rfc-editor.org/rfc/rfc4511).
- [RFC 4512 — LDAP Directory Information Models and Schema](https://www.rfc-editor.org/rfc/rfc4512).
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514).
