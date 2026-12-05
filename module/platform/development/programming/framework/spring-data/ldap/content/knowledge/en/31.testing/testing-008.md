# Testing ODM, Repositories, and Multi-Valued Attributes

## 1. Why Does LDAP Testing Need a Real Directory?

A Spring LDAP entity can look like an ordinary Java object:

```java
@Entry(objectClasses = {"top", "groupOfUniqueNames"}, base = "ou=groups")
public class DirectoryGroup {
    @Id
    private Name dn;

    @Attribute(name = "cn")
    @DnAttribute("cn")
    private String name;

    @Attribute(name = "uniqueMember")
    private Set<Name> members;
}
```

Yet this object lives in a **hierarchical directory** with DNs, RDNs, `objectClass`, schemas, ACLs, and attributes capable of holding multiple values. A test that merely mocks `LdapTemplate` can confirm the service called a method, but it cannot prove:

- That ODM reads the right DN and maps `@DnAttribute`/`@Attribute` properly.
- That a multi-valued attribute like `uniqueMember` converts into `Set<Name>`.
- That the repository finds the expected entry by DN or query.
- That `save`/`update` adds or removes only the intended values without dropping other members.
- That the LDAP server accepts schema-valid entries and rejects invalid data.
- That DNs with characters requiring escaping are constructed and resolved accurately.

Therefore, this lesson pairs **unit tests for pure Java logic** with **integration tests running against an isolated LDAP server**. The hands-on examples use Spring Boot, Spring Data LDAP, Spring LDAP ODM, JUnit 5, and an embedded UnboundID LDAP server.

### Learning Objectives

After this lesson, you can:

1. Select the right test level for mappers, ODM, repositories, and the LDAP server.
2. Stand up a test LDAP directory with base DN, OUs, users, and groups using LDIF.
3. Use `@DataLdapTest` for Spring Data LDAP slice testing.
4. Author ODM entities with `@Id Name`, `@DnAttribute`, and multi-valued `Set<Name>` attributes.
5. Test CRUD, derived queries, `LdapQuery` searches, and DN lookups.
6. Test adding/removing multiple values without depending on LDAP return order.
7. Distinguish mapping errors from schema, ACL, DN, filter, and server errors.
8. Build isolated fixtures, implement explicit cleanup, and avoid order-dependent tests.

## 2. What to Test in a Spring Data LDAP Application

| Layer | Component | Testing question |
| --- | --- | --- |
| Pure mapping | DN builders, value converters, validation | Is a UID turned into the right DN? Is input dangerously concatenated? |
| ODM | `@Entry`, `@Id`, `@Attribute`, `@DnAttribute`, `@Transient` | Are LDAP entries read into accurate entities and written back per schema? |
| Multi-valued attributes | `Set<Name>`, `Set<String>`, `uniqueMember`, `member` | Are all values read, compared accurately, and updated individually? |
| Repository | `LdapRepository<T>`, CRUD, query methods | Do `findById`, `save`, `deleteById`, and queries return the right entries? |
| LDAP integration | Bind, Search, Add, Modify, Delete | Does the server accept/reject operations per schema and ACLs? |
| System behavior | Sync, concurrency, retries, paging/referrals | Can concurrent writers, timeouts, or replica lag drop memberships? |

Do not try to prove everything with a single test. For example:

- Unit tests can verify a DN helper, but cannot check whether the server holds an entry at that DN.
- Repository tests can prove derived queries work against a fixture, but cannot prove production ACLs match the test server.
- Integration tests on UnboundID verify fixture mapping and schema; they do not replace compatibility testing against a running Active Directory or OpenLDAP instance.

## 3. Choosing an LDAP Server for Tests

There are three common choices:

| Choice | When to use | Advantages | Limitations |
| --- | --- | --- | --- |
| Embedded UnboundID | Fast unit/integration tests for ODM, repositories, DNs, and standard schemas. | Runs in-process with tests; no external server install needed. | Does not emulate all vendor behaviors, ACLs, replication, or extensions. |
| Containerized OpenLDAP / Active Directory-compatible test server | Testing schemas, overlays, ACLs, referrals, or vendor behaviors. | Closer to deployment environment. | Requires Docker/CI service, startup, and cleanup. |
| Shared LDAP test environment | Smoke/contract tests with near-production settings. | Verifies TLS, bind identities, schemas, and real policies. | Must isolate data to avoid breaking other teams' tests. |

**Lesson default:** use embedded UnboundID for testing mapping and basic CRUD. When behavior depends on a specific vendor (such as OpenLDAP `memberof` overlay, AD linked attributes, range retrieval, password policies, referrals, or ACLs), add tests on that target server product.

## 4. Configuring Embedded LDAP with Spring Boot

Spring Boot can auto-configure an embedded UnboundID LDAP server when the dependency is present. The server typically starts on a random port, and Spring Boot wires the standard LDAP beans for the application/tests to use.

### 4.1. Sample Gradle Dependencies

Example for Spring Boot 3.x:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testRuntimeOnly("com.unboundid:unboundid-ldapsdk")
}
```

Use Spring Boot dependency management/BOM to select compatible versions. Avoid pinning an old UnboundID version manually when your BOM or current Spring Boot guide already manages a compatible version.

### 4.2. Test Profile Configuration

Example `src/test/resources/application.yml`:

```yaml
spring:
  ldap:
    base: dc=example,dc=org
    embedded:
      base-dn: dc=example,dc=org
      ldif: classpath:ldap-test.ldif
```

- `spring.ldap.embedded.base-dn` declares the embedded server's naming context.
- `spring.ldap.embedded.ldif` specifies the fixture loaded into the server.
- `spring.ldap.base` allows application operations to use DNs relative to `dc=example,dc=org`.
- If multiple base DNs are used, configure them as a YAML list; commas inside a single DN must stay inside one string.

If a test needs a dedicated service account, configure `spring.ldap.username`/`password` alongside the fixture account and matching permissions. For basic mapping tests, avoid adding extra credentials just to complicate the example.

### 4.3. `@DataLdapTest`

Spring Boot provides `@DataLdapTest` for Spring Data LDAP slice testing. With embedded LDAP available on the classpath, this annotation configures embedded LDAP, `LdapTemplate`, scans `@Entry` classes, and registers LDAP repositories.

Spring Boot 3.x import example:

```java
import org.springframework.boot.test.autoconfigure.data.ldap.DataLdapTest;
```

In Spring Boot 4.x, the annotation package moved to:

```java
import org.springframework.boot.data.ldap.test.autoconfigure.DataLdapTest;
```

Use the package matching your project's major version. `@DataLdapTest` is a test slice: regular `@Component` and `@ConfigurationProperties` beans are not scanned automatically; if a test needs them, import or enable the relevant configuration explicitly.

### 4.4. When Testing Against an External LDAP Server

You can exclude embedded auto-configuration from `@DataLdapTest` and point `ContextSource` at a test server. The package name of `EmbeddedLdapAutoConfiguration` also varies across Spring Boot major versions, so consult the documentation for your exact version.

For an external test server:

- Use a dedicated test hostname/port.
- Provision a dedicated suffix/base DN for the build or test run.
- Use a bind identity with only necessary permissions.
- Never use a production directory.
- Clean up fixtures via admin APIs or reset the container after tests.

## 5. LDIF Fixture: Building a Consistent Directory Tree

Create `src/test/resources/ldap-test.ldif`:

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org

dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran
mail: an@example.org

dn: uid=hoa,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: hoa
cn: Hoa Pham
sn: Pham
mail: hoa@example.org

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfUniqueNames
cn: developers
uniqueMember: uid=linh,ou=people,dc=example,dc=org
uniqueMember: uid=an,ou=people,dc=example,dc=org
```

This fixture creates:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=linh
│   └── uid=an
└── ou=groups
    └── cn=developers
        ├── uniqueMember: uid=linh,...
        └── uniqueMember: uid=an,...
```

Schema notes:

- `groupOfUniqueNames` uses `uniqueMember` and requires at least one member in standard schemas; therefore the fixture does not create an empty group.
- `inetOrgPerson` inherits the corresponding object classes and requires attributes such as `cn` and `sn`.
- Do not arbitrarily alter attribute names or object classes in LDIF just to make tests pass.
- Embedded servers typically use standard schemas; to test custom schemas, load schema extensions properly or use a test server supporting those extensions.

## 6. Writing an ODM Entity for a Group with Multiple Member DNs

Spring LDAP ODM supports mapping multi-valued DN attributes to `Set<Name>`. This is the right type for memberships because the order of values inside an LDAP attribute is not guaranteed like element order in a Java `List`.

### 6.1. `DirectoryGroup` Entity

```java
package com.example.directory.group;

import java.util.LinkedHashSet;
import java.util.Set;
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=groups",
    objectClasses = {"top", "groupOfUniqueNames"}
)
public class DirectoryGroup {

    @Id
    private Name dn;

    @Attribute(name = "cn")
    @DnAttribute("cn")
    private String name;

    @Attribute(name = "uniqueMember")
    private Set<Name> members = new LinkedHashSet<>();

    public DirectoryGroup() {
    }

    public Name getDn() {
        return dn;
    }

    public void setDn(Name dn) {
        this.dn = dn;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public Set<Name> getMembers() {
        return members;
    }

    public void setMembers(Set<Name> members) {
        this.members = new LinkedHashSet<>(members);
    }

    public void addMember(Name memberDn) {
        members.add(memberDn);
    }

    public void removeMember(Name memberDn) {
        members.remove(memberDn);
    }
}
```

Explanation:

- `@Entry` specifies the object classes and base for group entities.
- `@Id` holds the DN as `javax.naming.Name`.
- `@DnAttribute("cn")` extracts the group name from the `cn=...` RDN.
- `@Attribute(name="cn")` maps the same field to the `cn` attribute in the entry.
- `@Attribute(name="uniqueMember")` maps the multi-valued attribute to `Set<Name>`.
- `Set<Name>` represents a set of DNs; do not assume server return order.
- `LinkedHashSet` keeps Java iteration order consistent with insertion order, yet **does not** turn LDAP value order into a contract.

**Never use `Set<String>` for a DN-valued attribute if you intend to rely on DN comparison.** `Name` models a structured DN; DN comparisons should not depend on display string formatting.

### 6.2. Group Repository

```java
package com.example.directory.group;

import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryGroupRepository
        extends LdapRepository<DirectoryGroup> {

    List<DirectoryGroup> findByName(String name);
}
```

`LdapRepository<T>` defaults to `javax.naming.Name` as its ID type. Unlike some SQL repositories, Spring LDAP repositories do not support paging/sorting in the same conventional way due to protocol and implementation constraints.

### 6.3. Constructing DNs in Tests

Never concatenate DNs from input strings:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name groupDn = LdapNameBuilder.newInstance("ou=groups")
    .add("cn", "developers")
    .build();

// DN inside uniqueMember must be the full DN, including the naming context.
Name linhDn = LdapNameBuilder.newInstance("dc=example,dc=org")
    .add("ou", "people")
    .add("uid", "linh")
    .build();
```

`groupDn` is relative to `ContextSource.base=dc=example,dc=org` because it targets a repository operation. Conversely, `uniqueMember` stores a user's DN as an **attribute value**, so it must hold the full DN: `uid=linh,ou=people,dc=example,dc=org`. Do not strip the naming context from DN-valued attributes.

## 7. Testing Repositories with `@DataLdapTest`

Slice test example using JUnit 5 and Spring Boot 3.x:

```java
package com.example.directory.group;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Optional;
import javax.naming.Name;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.ldap.DataLdapTest;
import org.springframework.ldap.support.LdapNameBuilder;

@DataLdapTest
class DirectoryGroupRepositoryTests {

    @Autowired
    private DirectoryGroupRepository repository;

    private Name groupDn(String cn) {
        return LdapNameBuilder.newInstance("ou=groups")
            .add("cn", cn)
            .build();
    }

    private Name personDn(String uid) {
        // uniqueMember is a DN-valued attribute: use the full DN.
        return LdapNameBuilder.newInstance("dc=example,dc=org")
            .add("ou", "people")
            .add("uid", uid)
            .build();
    }

    @Test
    void findByIdMapsDnAndAllUniqueMembers() {
        DirectoryGroup group = repository.findById(
            groupDn("developers")
        ).orElseThrow();

        assertThat(group.getName()).isEqualTo("developers");
        assertThat(group.getDn()).isNotNull();
        assertThat(group.getMembers())
            .containsExactlyInAnyOrder(
                personDn("linh"),
                personDn("an")
            );
    }

    @Test
    void derivedQueryFindsGroupByMappedProperty() {
        List<DirectoryGroup> groups = repository.findByName("developers");

        assertThat(groups)
            .hasSize(1)
            .first()
            .extracting(DirectoryGroup::getName)
            .isEqualTo("developers");
    }
}
```

This test verifies both directions:

1. The repository retrieves the entry by DN.
2. ODM populates `name` from the RDN and `cn`.
3. ODM converts all `uniqueMember` values into `Set<Name>`.
4. The derived query uses Java property `name` mapped to LDAP attribute `cn`.

If running on Spring Boot 4.x, switch the `DataLdapTest` import to the Boot 4 package mentioned in the configuration section. Do not mix imports arbitrarily across major versions.

## 8. Testing CRUD and Multi-Valued Attributes with a Repository

LDAP does not provide relational-database-style transaction rollback per test. Tests need dedicated DNs and explicit cleanup of created entries. The example below creates a new group, reads it back, updates its member set, and deletes it:

```java
package com.example.directory.group;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;
import javax.naming.Name;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.ldap.DataLdapTest;
import org.springframework.ldap.support.LdapNameBuilder;

@DataLdapTest
class DirectoryGroupCrudTests {

    @Autowired
    private DirectoryGroupRepository repository;

    private Name groupDn(String cn) {
        return LdapNameBuilder.newInstance("ou=groups")
            .add("cn", cn)
            .build();
    }

    private Name personDn(String uid) {
        // uniqueMember is a DN-valued attribute: use the full DN.
        return LdapNameBuilder.newInstance("dc=example,dc=org")
            .add("ou", "people")
            .add("uid", uid)
            .build();
    }

    @Test
    void createReadUpdateAndDeleteMultiValuedMembership() {
        String groupName = "lab-" + java.util.UUID.randomUUID();
        Name dn = groupDn(groupName);

        DirectoryGroup group = new DirectoryGroup();
        group.setDn(dn);
        group.setName(groupName);
        group.setMembers(Set.of(
            personDn("linh"),
            personDn("an")
        ));

        boolean created = false;
        try {
            // CREATE
            repository.save(group);
            created = true;

            // READ
            DirectoryGroup loaded = repository.findById(dn)
                .orElseThrow();
            assertThat(loaded.getMembers())
                .containsExactlyInAnyOrder(
                    personDn("linh"),
                    personDn("an")
                );

            // UPDATE: add one DN, remove one DN.
            loaded.addMember(personDn("hoa"));
            loaded.removeMember(personDn("an"));
            repository.save(loaded);

            DirectoryGroup updated = repository.findById(dn)
                .orElseThrow();
            assertThat(updated.getMembers())
                .containsExactlyInAnyOrder(
                    personDn("linh"),
                    personDn("hoa")
                )
                .doesNotContain(personDn("an"));

            // DELETE
            repository.deleteById(dn);
            created = false;
            assertThat(repository.findById(dn)).isEmpty();
        } finally {
            if (created) {
                repository.deleteById(dn);
            }
        }
    }
}
```

Prerequisites for this test:

- `ou=groups` and the member user entries must exist in the fixture.
- `groupOfUniqueNames` requires `uniqueMember`; the test always retains at least one member.
- Group CNs are generated uniquely to avoid colliding with other tests' fixtures.
- If the server enforces referential integrity, member DNs must point to real entries.
- If the test fails midway, the `finally` block cleans up the created group fixture.

This demonstrates CRUD against a **test directory**, not a claim that `repository.save` is transactional. If the server times out after an Add/Modify succeeds, cleanup must re-read the DN before deciding state.

## 9. Testing ODM Set Updates by DN Equality

Spring LDAP ODM supports multi-valued attributes holding `Name` values. When calling `addMember`/`removeMember` followed by `ldapTemplate.update(group)`, ODM computes modifications using **DN equality**, not string formatting.

Example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;
import java.util.UUID;
import javax.naming.Name;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.ldap.DataLdapTest;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

@DataLdapTest
class DirectoryGroupOdmUpdateTests {

    @Autowired
    private LdapTemplate ldapTemplate;

    private Name groupDn(String cn) {
        return LdapNameBuilder.newInstance("ou=groups")
            .add("cn", cn)
            .build();
    }

    private Name personDn(String uid) {
        // uniqueMember is a DN-valued attribute: use the full DN.
        return LdapNameBuilder.newInstance("dc=example,dc=org")
            .add("ou", "people")
            .add("uid", uid)
            .build();
    }

    @Test
    void odmTracksAddedAndRemovedDnValues() {
        String cn = "lab-" + UUID.randomUUID();
        Name dn = groupDn(cn);
        DirectoryGroup group = new DirectoryGroup();
        group.setDn(dn);
        group.setName(cn);
        group.setMembers(Set.of(personDn("linh"), personDn("an")));

        boolean created = false;
        try {
            ldapTemplate.create(group);
            created = true;

            DirectoryGroup loaded = ldapTemplate.findByDn(
                dn, DirectoryGroup.class);
            loaded.addMember(personDn("hoa"));
            loaded.removeMember(personDn("an"));
            ldapTemplate.update(loaded);

            DirectoryGroup reloaded = ldapTemplate.findByDn(
                dn, DirectoryGroup.class);
            assertThat(reloaded.getMembers())
                .containsExactlyInAnyOrder(
                    personDn("linh"),
                    personDn("hoa")
                )
                .doesNotContain(personDn("an"));
        } finally {
            if (created) {
                ldapTemplate.unbind(dn);
            }
        }
    }
}
```

What the test must prove:

- `addMember` adds Hoa's DN.
- `removeMember` removes only An's DN.
- Linh remains present.
- Reloading from LDAP returns the updated state; never assert only on the in-memory Java object.

**Never call a getter and assert immediately after a setter.** That tests a Java `Set`, not whether ODM persisted changes to LDAP. Always re-read the entry with a fresh LDAP operation.

## 10. Multi-Valued Attributes: Never Depend on Order

An LDAP attribute is a set of values governed by schema/matching rules, not a stably ordered list.

### 10.1. Use `Set` When Semantics Represent Membership

```java
@Attribute(name = "uniqueMember")
private Set<Name> members;
```

Correct test:

```java
assertThat(group.getMembers())
    .containsExactlyInAnyOrder(linhDn, anDn);
```

Improper test:

```java
// Do not assume the server returns values in insertion order.
assertThat(group.getMembers())
    .containsExactly(linhDn, anDn);
```

If using a `List`, treat order strictly as Java collection iteration order after mapping, never as an LDAP server guarantee.

### 10.2. DN-Valued Attributes Differ from String-Valued Attributes

| LDAP attribute | Example value | Suggested Java mapping |
| --- | --- | --- |
| `uniqueMember` | `uid=linh,ou=people,dc=example,dc=org` | `Set<Name>` |
| `member` | Full DN of user/group | `Set<Name>` when ODM converter/schema matches |
| `memberUid` | `linh` | `Set<String>` |
| `mail` (if schema allows multiple values) | `linh@example.org` | `Set<String>` or converter-compatible collection type |
| `objectClass` | `top`, `person`, `inetOrgPerson` | Read as a string set/collection via appropriate API |

`memberUid` holds only a UID, not a DN. Never map it to `Set<Name>` because a bare UID string is not a distinguished name.

### 10.3. Comparing DNs Using `Name`

Two strings can represent the exact same DN with different formatting. Example:

```text
uid=linh,ou=people,dc=example,dc=org
UID=linh,OU=people,DC=example,DC=org
```

Never use `String.equals` on `Name.toString()` to test DN equivalence. Build DNs with `LdapNameBuilder`/`LdapName` and compare with DN semantics. Spring LDAP ODM uses DN equality when computing deltas for `Name`-typed values.

## 11. Testing with `LdapTemplate` and `DirContextAdapter`

Repositories/ODM are not the only way to read multi-valued attributes. `LdapTemplate` and `DirContextAdapter` let tests inspect raw LDAP values before or after mapping.

### 11.1. Reading All String Values

```java
import org.springframework.ldap.core.DirContextOperations;

DirContextOperations context = ldapTemplate.lookupContext(groupDn);
String[] values = context.getStringAttributes("uniqueMember");
```

For DN-valued attributes, when you need `Name` objects instead of strings, use ODM `Set<Name>` mapping or object attribute APIs and convert per verified schema/representation. Never parse a DN string array by splitting on commas: commas can appear inside escaped RDNs.

### 11.2. Inspecting the Modification Delta Before Writing

```java
import javax.naming.Name;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.support.LdapNameBuilder;

// groupDn is a relative DN; member DNs inside uniqueMember must be full.
Name hoaDn = LdapNameBuilder.newInstance("dc=example,dc=org")
    .add("ou", "people").add("uid", "hoa").build();
Name anDn = LdapNameBuilder.newInstance("dc=example,dc=org")
    .add("ou", "people").add("uid", "an").build();

DirContextOperations context =
    ldapTemplate.lookupContext(groupDn);

context.addAttributeValue(
    "uniqueMember",
    hoaDn
);
context.removeAttributeValue(
    "uniqueMember",
    anDn
);

ModificationItem[] modifications =
    context.getModificationItems();

assertThat(modifications).isNotEmpty();
ldapTemplate.modifyAttributes(context);
```

This tests at the Spring LDAP context adapter level:

- Verify the count and types of modifications generated when tests need to assert the delta.
- After submitting, re-read from LDAP to verify persisted state.
- Do not call `context.update()` to persist writes; `update()` updates the adapter's internal snapshot without sending a ModifyRequest.
- When you only want to add/remove one DN, avoid `setAttributeValues` with the full previous snapshot, as that can emit a REPLACE.

### 11.3. Attribute Projection and Read Permissions

If a query requests only selected attributes, or the bind account lacks read rights on `uniqueMember`, the result may omit that attribute. Tests must distinguish:

- Attribute truly does not exist.
- Projection did not request the attribute.
- ACL hid the attribute.
- Server returned a partial result/referral or read error.

Never treat `null` as an empty set in every scenario; when a test asserts an attribute is absent, use a bind identity with read rights and request all relevant attributes.

## 12. Testing Repository Filters and Queries

Spring Data LDAP repositories can derive queries from method names or explicit query declarations. Verify **scope**, **`objectClass`**, and escaping.

### 12.1. Derived Queries

```java
public interface DirectoryGroupRepository
        extends LdapRepository<DirectoryGroup> {

    List<DirectoryGroup> findByName(String name);
}
```

`findByName` derives from entity property `name`, mapped to LDAP attribute `cn`. Tests should create at least two group fixtures and verify the query returns the right group without returning the other.

### 12.2. Direct `LdapQuery`

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

List<DirectoryGroup> groups = repository.findAll(
    query()
        .base("ou=groups")
        .where("cn").is("developers")
);
```

Benefits of direct `LdapQuery` tests:

- Confirms the relative search base is right.
- Confirms the filter targets the real attribute.
- Prevents accidental searches across an out-of-scope subtree.
- Makes negative cases straightforward: missing group, wrong OU, or non-matching filter.

### 12.3. Checking Filter Injection

Never concatenate filter strings from input:

```java
// UNSAFE:
String filter = "(cn=" + userInput + ")";
```

Use query builders or repository query parameters encoded by Spring Data LDAP per RFC 4515/RFC 2254 for your version. With declared queries containing SpEL or property placeholders, watch closely for expression values that may not be auto-escaped; test inputs with special characters such as `*`, `(`, `)`, and `\\`.

## 13. Testing Schemas and Failure Cases

A strong test suite proves the server **rejects** invalid entries, not just happy paths.

| Case | Fixture / operation | Expectation |
| --- | --- | --- |
| Missing `uniqueMember` in `groupOfUniqueNames` | Add entry with only `cn` | Server rejects due to `MUST` violation. |
| Missing `cn` | Add group missing naming/mandatory attribute | Server rejects per schema/naming rules. |
| `uniqueMember` contains malformed DN syntax | Add non-DN value | Server/schema rejects or converter fails. |
| Non-existent member DN | Add group referencing dummy DN | Behavior depends on server/schema/overlay; never assume every LDAP server enforces referential integrity. |
| Duplicate member DN | ADD same value twice | Behavior follows equality matching rule; handle duplicates deliberately. |
| Remove non-existent member | REMOVE absent value | Server may return `noSuchAttribute`; service handles desired state. |
| Remove last member | Remove the sole value of `groupOfUniqueNames` | Server rejects if `MUST` is violated. |
| Bind identity lacks Modify rights | Add/remove member | `insufficientAccessRights`. |
| Entry does not match entity `objectClasses` | ODM read | Mapping must not treat entry as a matching entity or throws per API/version. |
| Attribute hidden by ACL | Read with restricted principal | Distinguish access denied/hidden from empty attribute. |
| DN contains escaped comma | Create/find special member DN | DN builder and ODM map accurately without splitting strings. |

### 13.1. Never Disable Schema Just to Make Tests Pass

Embedded LDAP may allow disabling validation or loading custom schemas. Disable validation only when a test specifically targets client mapping against a non-validating server. When the goal is verifying valid directory data, keep schema validation enabled and write compliant fixtures.

### 13.2. Do Not Apply `groupOfUniqueNames` Rules to Every Group Type

`groupOfNames`, `groupOfUniqueNames`, `posixGroup`, and Active Directory groups differ in schema and semantics. For example, `groupOfUniqueNames` uses `uniqueMember`; `posixGroup` commonly uses `memberUid`; Active Directory uses linked `member` attributes with specific rules. Tests must use the object class of the target system.

## 14. Testing Concurrency and Multi-Member Updates

A common bug is reading all memberships, mutating a `Set` in Java, and sending a `REPLACE` for the entire attribute. When two tests or services run concurrently, one writer can overwrite the other's changes.

### 14.1. Independent Delta Tests

Suppose a group initially has Linh and An:

```text
Initial = {Linh, An}

Writer A: add Hoa
Writer B: remove An

Expected = {Linh, Hoa}
```

When ODM uses `Set<Name>` and `addMember`/`removeMember` to compute deltas, Spring LDAP generates modifications by DN equality. Still, tests must re-read from the server after both operations complete.

### 14.2. Two Operations on the Same Member

If one writer ADDs Hoa while another REMOVEs Hoa, the outcome depends on server processing order. LDAP has no built-in "newer event wins" business rule. If the domain requires deterministic ordering, you need to:

- Serialize events per group stable ID.
- Use source version/sequence numbers to discard stale events.
- Reconcile from the authoritative membership source.
- Consider LDAP Assertion Control if the server supports it and conditional updates are needed.

### 14.3. Never Use `@Transactional` as LDAP Rollback

`@DataLdapTest` does not turn LDAP into a relational database with automatic rollback. A test calling `repository.save/delete` or `LdapTemplate.modifyAttributes` has already sent requests to the server; `@Transactional` on a test does not guarantee undoing those LDAP operations.

Use isolated DN fixtures, `@AfterEach` cleanup, embedded server resets, or fresh containers per test suite.

## 15. Test Cleanup and Test Isolation

Tests must be able to run:

- Individually.
- In arbitrary order.
- In parallel when fixtures are isolated.
- After a previous test fails.

### 15.1. Use Unique DNs for Newly Created Data

```java
String cn = "test-" + UUID.randomUUID();
Name groupDn = LdapNameBuilder.newInstance("ou=groups")
    .add("cn", cn)
    .build();
```

Never hardcode a single CN for create tests if the suite can run in parallel or re-run against an unreset server.

### 15.2. Explicit Cleanup

```java
@AfterEach
void cleanup() {
    if (createdGroupDn != null) {
        try {
            repository.deleteById(createdGroupDn);
        } catch (EmptyResultDataAccessException ignored) {
            // Fixture was already deleted before cleanup.
        }
    }
}
```

Only catch and ignore "entry no longer exists" when that is an acceptable cleanup state. Never catch all `DataAccessException` and swallow them; if cleanup fails due to ACLs, schema, or networking, the test harness needs to report it.

### 15.3. Resetting Fixtures When Tests Mutate Seed Data

If a test updates the `developers` group seeded in LDIF, you can:

- Recreate the embedded server/context for the suite.
- Snapshot initial state and restore after the test.
- Use a dedicated test group instead of mutating shared fixtures.

Never let one test adding/removing members make the next test depend on leftover state.

## 16. Testing Against OpenLDAP or Active Directory

Embedded UnboundID fits basic mapping and repository checks. Certain behaviors must be tested on vendor servers:

| Behavior | Why the corresponding server is needed |
| --- | --- |
| OpenLDAP `memberof` overlay | The overlay must be configured; UnboundID does not emulate it automatically. |
| OpenLDAP ACLs | ACL syntax and ordering depend on OpenLDAP configuration. |
| Active Directory linked `member` | AD manages linked attributes and backlinks with its own semantics. |
| Active Directory range retrieval | Large groups may require ranged attribute retrieval. |
| Referrals / multiple naming contexts | Requires real topology and server endpoints. |
| TLS, certificates, SASL/Kerberos | Requires real truststores, identities, and authentication mechanisms. |
| Password policy / lockout | Depends on overlays or vendor-specific account policies. |
| Replication lag | Requires multiple replicas or a replication-enabled test environment. |

For container integration tests:

1. Pin image versions; never use mutable tags.
2. Initialize suffix and schema fixtures.
3. Configure a least-privilege bind identity.
4. Wait for the LDAP port and a Bind/Search probe to succeed before running tests.
5. Use an isolated base DN per test run.
6. Clean up containers after the suite.

Never run destructive tests on shared or production directories.

## 17. Comprehensive Test Matrix

| Category | Test case | What to assert |
| --- | --- | --- |
| ODM DN | Read group by DN | `@Id Name` accurate, `@DnAttribute` populated accurately. |
| ODM attribute | Read `cn` | `@Attribute` mapped accurately. |
| ODM multi-value | Read `uniqueMember` | All members present in `Set<Name>`, order-independent. |
| ODM create | Create new group | DN, object classes, mandatory attributes accurate. |
| ODM update | Add/remove one member | Delta accurate, other members preserved. |
| ODM delete | Delete fixture group | DN no longer exists in test directory. |
| Repository CRUD | `save`/`findById`/`deleteById` | Server CRUD behavior accurate. |
| Repository query | `findByName`/`findAll(LdapQuery)` | Search base/filter and results accurate. |
| DN equality | Two representations of the same DN | No duplicates caused by string format differences. |
| Schema | Missing `MUST` / wrong attribute syntax | Server rejects. |
| ACL | Reader vs. writer permissions | Expected operations permitted/denied. |
| Filter | Special characters | Parameter encoding prevents filter injection. |
| Concurrency | Two deltas on different members | Both intents preserved. |
| Same-value race | ADD and REMOVE on same member | Outcome follows ordering policy, no hardcoded assumption. |
| Timeout | Response lost | Re-read/reconcile before retrying. |
| Cleanup | Test fails midway | Fixture cleaned up or cleanup failure reported. |
| Vendor | Overlays / AD linked attributes / referrals | Behavior matches target server. |

## 18. Common Testing Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` for repository | Slice did not scan the right package/repository. | Verify test packages and repository scanning; avoid adding unnecessary production config. |
| `NoSuchObjectException` | Wrong base DN/parent OU or LDIF fixture. | Verify LDIF, `spring.ldap.base`, and relative DNs. |
| `ObjectClassViolationException` | Missing object class or `MUST` attribute. | Compare schema and fixture. |
| `ConverterException` | Java field type lacks a matching converter. | Check attribute type, `Set<Name>`, and converter mapping. |
| `members` is null | Attribute missing, hidden by projection/ACL, or wrong mapping. | Read with an authorized principal and request the attribute. |
| Flaky order-dependent test | Asserting `List` order on multi-valued attribute. | Use `Set` or order-independent assertions. |
| Repository searches wrong OU | Search base too broad/narrow. | Specify base DN and filter explicitly in tests. |
| Passes alone, fails in suite | Shared fixture mutated without cleanup. | Use unique DNs, reset fixtures, clean up in `finally`/`@AfterEach`. |
| Transaction rollback test leaves entry behind | LDAP operations are not rolled back by SQL transactions. | Perform explicit LDAP cleanup. |
| Members disappear after update | Stale snapshot sent as `REPLACE` or concurrent tests mutating same fixture. | Inspect modification deltas and isolate fixtures. |
| Passes embedded, fails in production | ACL/schema/overlay/vendor differences. | Add contract tests against the target LDAP server. |
| DN string assertion fails | Comparing differently formatted DN strings. | Compare with `Name`/DN equality. |

## 19. Pre-Merge Checklist

- [ ] Tests run against an isolated LDAP server, never production.
- [ ] LDIF fixture includes schema-valid base DN, parent OUs, entries, and groups.
- [ ] Entity declares `@Entry` and `@Id Name`.
- [ ] `@DnAttribute` and `@Attribute` are tested on both reads and writes.
- [ ] DN-valued attributes map to `Set<Name>`.
- [ ] Assertions do not depend on LDAP return ordering.
- [ ] Repository tests cover CRUD and at least one properly scoped query.
- [ ] Update tests reload the entry from LDAP before asserting.
- [ ] Negative tests cover schema, DNs, and ACLs.
- [ ] Tests do not rely on `@Transactional` for LDAP rollback.
- [ ] New fixtures use unique DNs; cleanup handles both success and failure paths.
- [ ] Concurrency tests distinguish disjoint-member deltas from same-member races.
- [ ] Query parameters are safely encoded; no raw filter concatenation.
- [ ] Vendor-specific behaviors have integration tests against the right directory type.
- [ ] Spring Boot version and `@DataLdapTest` package match.

## 20. Practice Exercises

1. Set up an embedded LDAP server with base `dc=example,dc=org` and load an LDIF containing two users and one `groupOfUniqueNames` group.
2. Write entity `DirectoryGroup` with `@Id Name`, `@DnAttribute("cn")`, and `Set<Name> uniqueMember`.
3. Write `DirectoryGroupRepository extends LdapRepository<DirectoryGroup>`.
4. Test `findById` and `findByName`; explain how `name` maps to `cn`.
5. Create a new group with two members, save via the repository, and read it back from LDAP.
6. Add one member and remove another; verify the third member is not lost.
7. Write a test confirming member ordering is not assumed.
8. Create a test omitting `uniqueMember` and observe the schema violation.
9. Replace `Set<Name>` with `Set<String>`; describe differences in equality and conversion when handling DNs.
10. Create a test with a DN containing a comma in its RDN; build it with `LdapNameBuilder` and verify no manual string splitting occurs.
11. Run two parallel tests with separate group fixtures; demonstrate zero collisions.
12. Create a test simulating a timeout after `ModifyRequest` and design a reconcile-before-retry step.
13. Run the same tests on an OpenLDAP/Active Directory test server; document schema, ACL, and membership behavior differences.

## 21. References

- [Spring Boot — Testing Applications, Auto-configured Data LDAP Tests](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@DataLdapTest`, embedded LDAP, `LdapTemplate`, and repository scanning.
- [Spring Boot — Working with NoSQL Technologies, LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html): embedded UnboundID, `spring.ldap.embedded.base-dn`, and LDIF initialization.
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html): `@Entry`, `@Id`, `@Attribute`, `@DnAttribute`, and `Set<Name>` for DN-valued attributes.
- [Spring LDAP — DirContextAdapter](https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html): reading multi-valued attributes and tracking modification deltas.
- [Spring LDAP — Testing](https://docs.spring.io/spring-ldap/reference/testing.html): embedded servers, UnboundID, ApacheDS, and LDIF fixtures.
- [Spring Data LDAP — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html): `@EnableLdapRepositories`, `Name` ID type, paging/sorting limitations.
- [Spring Data LDAP — Usage](https://docs.spring.io/spring-data/ldap/reference/ldap/usage.html): ODM entities and repository CRUD.
- [Spring Data LDAP — Query Methods](https://docs.spring.io/spring-data/ldap/reference/ldap/query-methods.html): derived queries, `@Query`, and parameter encoding.
- [Oracle Java SE 17 — LdapName](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/LdapName.html): DN representation, comparison, and manipulation.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511): Search, Add, Modify, Delete, and LDAP result codes.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): attributes, `objectClass`, schemas, and matching rules.
- [RFC 4514 — Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN syntax and escaping.
- [RFC 4515 — LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515): filter syntax and value escaping.
