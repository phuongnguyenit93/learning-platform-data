# Testing the Object Lifecycle Through the Directory in Spring LDAP ODM

## 1. Why Test the Full Object Lifecycle?

When using **Spring LDAP Object-Directory Mapping (ODM)**, an application works with a Java entity instead of manually constructing every `Attributes` or `ModificationItem` object. A common example is an employee profile stored as an `inetOrgPerson` LDAP entry. A developer might call `create(person)`, `findByDn(dn, Person.class)`, `update(person)`, and then `delete(person)`.

However, Java calls returning without throwing an exception **are not enough to prove the entire mapping works properly**. You must verify state directly in the LDAP directory: whether the DN and object classes are right, whether attributes were persisted, whether the re-read object carries the expected values, whether updates preserve unrelated fields, and whether deletion genuinely removes the target entry.

A typical lifecycle test:

~~~text
Test data with dedicated DN
           |
           v
    Build ODM entity
           |
           v
        CREATE
           |
           v
   READ BACK FROM LDAP
           |
           v
  UPDATE MAPPED ATTRIBUTE
           |
           v
    READ BACK AGAIN
           |
           v
        DELETE
           |
           v
 VERIFY ENTRY IS ABSENT
           |
           v
  CLEANUP / AUDIT RESULT
~~~

This topic belongs to the **ODM operations** chapter of the **Spring LDAP** module. Related knowledge includes DN/RDN, schema and object classes, filters/search scope, `LdapTemplate` or `LdapClient`, `ContextSource` configuration, TLS, pooling, ACLs, and LDAP error classification.

**Learning objectives:**

1. Accurately describe the **Create → Read → Update → Delete** lifecycle of an LDAP ODM entity.
2. Distinguish **unit tests for Java mapping** from **integration tests against a real directory**.
3. Write an entity using `@Entry`, `@Id`, `@Attribute`, and `@Transient` and verify round-trip behavior.
4. Use dedicated DNs and controlled fixture data to avoid modifying or deleting unrelated accounts.
5. Verify data directly in LDAP rather than only comparing objects in memory.
6. Analyze failures caused by schema, access permissions, duplicate DNs, connection/TLS issues, and concurrent changes.
7. Clean up test entries strictly by ownership and design repeatable tests.

> **Scope:** Examples in this lesson target a **test LDAP server or container**; never run create/update/delete operations against a production directory. Integration tests need accounts restricted to a dedicated test OU.

## 2. Preparing the Directory and Sample Data

Suppose the test LDAP server has the tree:

~~~text
dc=example,dc=org
|
+-- ou=people
|   |
|   +-- uid=alice                (existing test entry)
|   +-- uid=bob                  (existing test entry)
|
+-- ou=groups
|   +-- cn=developers
|
+-- ou=system
    +-- cn=directory-reader
    +-- cn=directory-editor
~~~

Creating new users requires the parent entry `ou=people,dc=example,dc=org` **to already exist**. Never assume LDAP Add automatically creates parent OUs.

A sample `inetOrgPerson` entry:

~~~ldif
dn: uid=odmtest01,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: odmtest01
cn: ODM Test User
sn: User
mail: odmtest01@example.org
description: spring-ldap-odm-lifecycle-test
~~~

### 2.1. Choosing Relative DN vs. Full DN

If `ContextSource.base` is configured as:

~~~text
dc=example,dc=org
~~~

then the relative DN passed by the application to most `LdapTemplate` APIs is:

~~~text
uid=odmtest01,ou=people
~~~

The full DN on the LDAP server is:

~~~text
uid=odmtest01,ou=people,dc=example,dc=org
~~~

Do not append `dc=example,dc=org` to the Java DN when it is already configured as `ContextSource`'s base; doing so can target the wrong location during searches or writes.

**Build DNs using a structured API:**

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "odmtest01")
        .build();
~~~

Never concatenate DNs from external UID strings because commas, plus signs, and special characters carry meaning in DNs. `LdapNameBuilder` handles RDN escaping, though it does not replace UID validation rules.

### 2.2. Testing Without Fixed UIDs Across Runs

If every test creates `uid=odmtest01`, subsequent runs can hit LDAP result code **68 — entryAlreadyExists** merely because a previous run failed to clean up. Two parallel jobs would also collide.

Generate a unique UID per run:

~~~java
import java.util.UUID;

String uid = "odm-it-"
        + UUID.randomUUID().toString()
                .replace("-", "")
                .substring(0, 12);
~~~

The UID might look like `odm-it-5fa1c8d42eab`. This identifier is **strictly for tests**, not how real employee UIDs are provisioned.

Even though UUID collision probability is tiny, safe tests still handle existing-DN errors and **must never delete entries not confirmed as owned by the test**.

### 2.3. Defining "Success" for Each Step

| Step | Java Signal | Evidence from LDAP Directory |
| --- | --- | --- |
| Create | `ldapTemplate.create(entity)` returns normally | Entry exists at expected DN with accurate object classes and attributes |
| Read | `findByDn(...)` returns object | Mapped fields receive exact server values |
| Update | `ldapTemplate.update(entity)` returns normally | Re-reading from server shows new values and preserved fields remain intact |
| Delete | `ldapTemplate.delete(entity)` returns normally | Authorized search/lookup confirms target entry is absent |
| Cleanup | Job succeeds or fails | No test entries left behind by the job, or an actionable record exists |
| Failed/Unknown | Exception/timeout occurs | Do not jump to conclusions on state before verifying |

When **connectivity drops after sending an LDAP Add/Modify/Delete**, the application may not know whether the server applied the operation. This is an **UNKNOWN** state, not a guaranteed failure.

## 3. An ODM Entity Must Map Accurately

Use a clear Java entity with Spring LDAP annotations:

~~~java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Transient;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class DirectoryPerson {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    @Attribute(name = "description")
    private String description;

    @Transient
    private String displayLabel;

    public DirectoryPerson() {
        // No-arg constructor for ODM.
    }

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

    public String getDescription() { return description; }
    public void setDescription(String description) {
        this.description = description;
    }

    public String getDisplayLabel() { return displayLabel; }
    public void setDisplayLabel(String displayLabel) {
        this.displayLabel = displayLabel;
    }
}
~~~

### 3.1. What Do the Annotations Mean?

| Annotation | ODM Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| `@Entry` | Associates entity with base and object classes | Does not auto-create OU or grant write rights |
| `@Id` | Entry DN field | Not an auto-incrementing SQL database ID |
| `@Attribute(name="uid")` | Maps Java UID ↔ LDAP `uid` | Does not guarantee subtree-wide uniqueness |
| `@Attribute(name="cn")` | Maps commonName ↔ `cn` | Server still validates syntax/MUST |
| `@Attribute(name="sn")` | Maps surname ↔ `sn` | Does not override `person` schema |
| `@Attribute(name="mail")` | Maps email ↔ `mail` | Does not verify the email can receive mail |
| `@Attribute(name="description")` | Marks ownership/test fixture label | Not a security token or sole proof |
| `@Transient` | Excludes field from LDAP mapping | Does not automatically hide field from JSON or logs |

In standard schemas, `inetOrgPerson` inherits from `person`, requiring `cn` and `sn`. Organizations may also deploy extended schemas, naming rules, or differing ACLs; tests must target the **actual target server schema**, not rely solely on Java annotations.

### 3.2. Why Include a `description` Field?

Tests set a distinct description value, for example:

~~~text
description = "spring-ldap-odm-lifecycle-test:5fa1c8d42eab"
~~~

This helps operators recognize test entries and supports ownership checks prior to cleanup. Still, **`description` must not be treated as a trusted authentication key**: another account could modify the attribute. Combine dedicated test DNs, a dedicated OU, restricted ACLs, fixture tokens, and verification steps before calling Delete.

### 3.3. `@Transient` to Verify Mapping Does Not Write by Mistake

`displayLabel` is solely for display, derived from `commonName` and `uid`. It is **not** an LDAP attribute during ODM Create/Update and is not populated from LDAP during ODM Find.

Do not confuse Spring LDAP's `org.springframework.ldap.odm.annotations.Transient` with the Java `transient` keyword, JPA's `@Transient`, or Jackson's `@JsonIgnore`. Different mechanisms serve different purposes and require matching imports.

## 4. Lifecycle Model and Real State

In ODM, the lifecycle of a **Java object** is not the lifecycle of the **server entry**:

~~~text
new DirectoryPerson()
      |
      | setDn, setUid, setCommonName, ...
      v
New entity in RAM only
      |
      | ldapTemplate.create(entity)
      v
Entry created in LDAP (if server accepts)
      |
      | ldapTemplate.findByDn(dn, DirectoryPerson.class)
      v
Fresh entity loaded from LDAP
      |
      | edit mail / description on loaded entity
      v
Modified Java object in RAM
      |
      | ldapTemplate.update(entity)
      v
LDAP entry updated (if server accepts)
      |
      | findByDn again
      v
Entity re-read from server state
      |
      | ldapTemplate.delete(entity)
      v
LDAP Deletes entry at DN
      |
      | query confirms entry absence
      v
End of test entry lifecycle
~~~

**All field setter calls happen in RAM.** They do not automatically send LDAP Modify requests. The distinction between "object modified" and "directory updated" must be reflected clearly in tests.

### 4.1. Do Not Confuse Create, Update, and Delete

| Task | Spring LDAP ODM API | LDAP Meaning |
| --- | --- | --- |
| Create new entry | `ldapTemplate.create(person)` | Add |
| Read by DN | `ldapTemplate.findByDn(dn, DirectoryPerson.class)` | Appropriate Lookup/Search |
| Persist mapped field changes | `ldapTemplate.update(person)` | Modify (per ODM mechanism) |
| Delete entry from entity | `ldapTemplate.delete(person)` | Delete |
| Direct attribute operation | `modifyAttributes(...)` | Modify bypassing entity mapping |
| Change DN/RDN | Corresponding rename/Modify DN API | Do not treat as a simple attribute edit |

`create` **is not an upsert**, and `delete` **does not delete all child entries**. Verify DN layout, schema, and permissions before testing.

### 4.2. Unit Tests Do Not Replace Integration Tests

A unit test can verify `DirectoryPerson` annotations and setters **without an LDAP server**. It cannot prove the server accepts `inetOrgPerson`, preserves `mail` after Modify, or enforces ACLs.

An integration test must connect to a real LDAP directory or a dedicated test LDAP server using proper object classes, permissions, and connection settings. If you only mock `LdapTemplate`, the test only proves **Java code called the expected methods**, not that data was created, updated, or deleted.

## 5. Configuring Spring LDAP for the Test Environment

Java Config example reading URL, base, and credentials from properties:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapTestConfiguration {

    @Bean
    public LdapContextSource ldapContextSource(
            @Value("${test.ldap.url}") String url,
            @Value("${test.ldap.base}") String base,
            @Value("${test.ldap.bind-dn}") String bindDn,
            @Value("${test.ldap.bind-password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource ldapContextSource) {
        return new LdapTemplate(ldapContextSource);
    }
}
~~~

~~~yaml
# application-test.yml — illustrative configuration for LDAP tests
test:
  ldap:
    url: ${LDAP_TEST_URL:ldaps://ldap-test.example.org:636}
    base: dc=example,dc=org
    bind-dn: ${LDAP_TEST_BIND_DN}
    bind-password: ${LDAP_TEST_BIND_PASSWORD}
~~~

The `test.ldap.*` group in this example is **application-defined**, not default Spring Boot properties. When using Spring Boot LDAP auto-configuration, use the `spring.ldap.*` properties matching your dependencies; avoid manually declaring beans that conflict with auto-configured beans without knowing which gets injected.

### 5.1. Keeping Tests Truly Safe

- Use a **test directory** isolated from production or a dedicated sandbox OU with appropriate ACLs.
- Grant the writer account Add/Modify/Delete rights **only on entries in the test area**.
- Grant the reader account Search/Lookup permissions needed to inspect state.
- Use LDAPS with trusted certificates and hostname verification, or StartTLS properly before simple bind.
- Load passwords from a secret manager/environment variables; never commit or log them.
- Verify truststore and certificates; never disable TLS verification for convenience.
- Prevent tests from falling back to production settings if test environment variables are missing.

**`ContextSource.getReadWriteContext()` does not grant write permissions.** The LDAP server enforces ACLs based on the bind identity.

### 5.2. Watch Out for Caching and Pooling

If the app or tests use connection pooling, calling `close()` per framework lifecycle may return the context to the pool rather than immediately closing the TCP socket. That does not alter Create/Update/Delete test outcomes.

Never use an LDAP context bound as an admin identity to test reader-account behavior. With StartTLS and pooling, verify compatibility and ensure session/credential state is never improperly reused.

## 6. Create Step: Verifying on the Server After Writing

Instantiate an entity with a new DN and required fields:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String uid = "odm-it-5fa1c8d42eab";

Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", uid)
        .build();

DirectoryPerson person = new DirectoryPerson();
person.setDn(dn);
person.setUid(uid);
person.setCommonName("ODM Test User");
person.setSurname("User");
person.setEmail(uid + "@example.org");
person.setDescription("spring-ldap-odm-lifecycle-test:5fa1c8d42eab");
person.setDisplayLabel("LOCAL PREVIEW");

ldapTemplate.create(person);
~~~

### 6.1. What Must Be Verified After Create?

**Do not merely** assert that `create(person)` threw no exception. Read back directly by DN:

~~~java
import org.springframework.ldap.core.DirContextOperations;

DirContextOperations created =
        ldapTemplate.lookupContext(dn);

String actualUid = created.getStringAttribute("uid");
String actualCn = created.getStringAttribute("cn");
String actualMail = created.getStringAttribute("mail");
String actualDescription =
        created.getStringAttribute("description");
~~~

Cross-check:

- `uid` matches the UID used to construct the RDN.
- `cn` and `sn` exist and match input data.
- `mail` matches, unless schema/server applies documented normalization rules.
- `description` contains the test marker that was set.
- `objectClass` contains expected values, compared as a **set**, not by order.
- `displayLabel` **was not automatically written by ODM as an LDAP attribute**.

If an attribute cannot be read back, check ACLs and returning attributes; never jump to the conclusion that Create failed just because the read account cannot see a field.

### 6.2. Checking Outside ODM to Avoid Testing the Same Faulty Assumption

`ldapTemplate.findByDn` uses the same ODM mechanism; using it for both writing and verification can mask a mapping bug. Include at least one assertion **independent of the ODM entity** via `lookupContext` or `ldapsearch`. The goal is inspecting **real data on the server**.

Read with a read-only identity when proving downstream systems can observe the entry after Create, rather than only the writer account seeing it.

## 7. Read Step: Verifying Mapping into a Fresh Entity

After Create, use ODM Find:

~~~java
DirectoryPerson loaded =
        ldapTemplate.findByDn(dn, DirectoryPerson.class);

if (loaded == null) {
    throw new IllegalStateException("Entry was not loaded");
}

String loadedUid = loaded.getUid();
String loadedName = loaded.getCommonName();
String loadedEmail = loaded.getEmail();
~~~

Items to verify:

1. The entity was genuinely **read back from the server**, not just a reference to the `person` object just constructed.
2. `loaded.getUid()` equals the initial UID and matches the DN.
3. `commonName`, `surname`, and `email` match the readable LDAP values.
4. `getDn()` locates the exact entry according to ODM DN semantics verified for your version.
5. `displayLabel` is `null` if not enriched by a service, since `@Transient` does not load from LDAP.

**Note:** `findByDn`'s contract for missing entries depends on overload/version; some call paths return null while others throw exceptions. Production tests should handle `NameNotFound` and network/ACL errors properly rather than treating everything as "account absent".

### 7.1. Do Not Use Transient Fields as Proof of Persistence

~~~java
person.setDisplayLabel("LOCAL PREVIEW");

// Any object can still retain LOCAL PREVIEW in RAM.
assert "LOCAL PREVIEW".equals(person.getDisplayLabel());
~~~

This assertion **proves nothing about the directory**. Load a **fresh object** via ODM and verify the transient field is unpopulated, alongside direct LDAP attribute inspection.

### 7.2. Comparing Single-Valued and Multi-Valued Attributes Properly

`uid` and `sn` are single-valued text attributes in the sample model. `objectClass` is multi-valued. For `objectClass`, read all values:

~~~java
import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;

Set<String> classes = Arrays.stream(
        created.getStringAttributes("objectClass")
).map(String::toLowerCase).collect(Collectors.toSet());

boolean hasInetOrgPerson = classes.contains("inetorgperson");
~~~

LDAP attribute names and `objectClass` values have corresponding matching rules; lowercasing here serves illustrative class-name comparison in tests, not as a general LDAP comparator.

Never assume the order of `objectClass` or multi-valued attributes stays stable across lookups.

## 8. Update Step: Modifying Mapped Data and Re-Reading

To verify ODM Update truly works, use the entity **read back from the server** in the previous step rather than assuming a newly created object reflects live state.

Example:

~~~java
DirectoryPerson loaded =
        ldapTemplate.findByDn(dn, DirectoryPerson.class);

String previousName = loaded.getCommonName();
String previousSurname = loaded.getSurname();

loaded.setEmail("odmtest01.updated@example.org");
loaded.setDisplayLabel("Preview only");

ldapTemplate.update(loaded);
~~~

Then perform a **fresh** read:

~~~java
DirectoryPerson afterUpdate =
        ldapTemplate.findByDn(dn, DirectoryPerson.class);

if (!"odmtest01.updated@example.org"
        .equals(afterUpdate.getEmail())) {
    throw new AssertionError("Email was not persisted");
}

if (!previousName.equals(afterUpdate.getCommonName())) {
    throw new AssertionError("Unexpected cn change");
}

if (!previousSurname.equals(afterUpdate.getSurname())) {
    throw new AssertionError("Unexpected sn change");
}

if (afterUpdate.getDisplayLabel() != null) {
    throw new AssertionError("Transient field was unexpectedly restored");
}
~~~

Here `displayLabel` is `@Transient`: setting it before Update **does not mean the directory stores it**. If a test only checks `loaded.getDisplayLabel()` without re-reading a fresh object, the test can pass even when LDAP data failed to update properly.

### 8.1. Independent Verification with `lookupContext`

An additional check:

~~~java
DirContextOperations afterUpdateRaw =
        ldapTemplate.lookupContext(dn);

String serverMail = afterUpdateRaw.getStringAttribute("mail");
String serverCn = afterUpdateRaw.getStringAttribute("cn");

if (!"odmtest01.updated@example.org".equals(serverMail)) {
    throw new AssertionError("LDAP mail does not match");
}

if (!"ODM Test User".equals(serverCn)) {
    throw new AssertionError("Unrelated cn was modified");
}
~~~

`@Attribute` fields map bidirectionally via ODM, though the server can still normalize values or reject updates for schema/ACL reasons. Java error messages should be classified rather than turning every exception into "invalid email".

### 8.2. Modifying a Java Field Does Not Auto-Write LDAP

~~~java
loaded.setEmail("not-saved-yet@example.org");

// Only modifies an object in RAM. No LDAP Modify yet.

DirectoryPerson independentRead =
        ldapTemplate.findByDn(dn, DirectoryPerson.class);
~~~

`independentRead` reflects server state read at that moment, **not** picking up changes merely because another Java variable was modified. However, if code introduces service-level caching or shared references, tests must verify reads come from real LDAP rather than a cache.

### 8.3. Do Not Assume ODM Update Writes Only One Field

How ODM builds LDAP Modify operations from an entity varies by API and version; calling `loaded.setEmail(...)` does not guarantee only `mail` is touched in all configurations. When editing exactly one attribute or guarding against concurrent modifications, consider `LdapTemplate.modifyAttributes(dn, ModificationItem[])` and appropriate LDAP controls.

Therefore tests should **re-read required fields that must remain intact** such as `uid`, `cn`, `sn`, or other important model attributes.

### 8.4. Atomicity and Concurrency

An LDAP Modify request on a single entry has atomic semantics across that request's modification list. Yet the `findByDn → update` lifecycle is a multi-step sequence over time and **does not automatically provide isolation**. Another client could update the entry between the two steps.

If business rules require "update only if data version is unchanged", design conditions/assertions/locking per server capabilities. `@Id` does not replace a relational ORM's optimistic locking.

## 9. Delete Step: Verifying the Right Entry Was Removed

Once the test has verified Update, execute Delete on the **test-owned entry**:

~~~java
DirectoryPerson current =
        ldapTemplate.findByDn(dn, DirectoryPerson.class);

ldapTemplate.delete(current);
~~~

This is the ODM Delete API for an entity identified by DN, not deleting all entries in `ou=people`.

### 9.1. Do Not Trust Stale In-Memory Objects

The `current` object can remain in memory after LDAP Delete succeeds. That **does not mean the LDAP entry still exists**.

Conversely, clearing Java references or setting `current = null` **does not delete** the LDAP entry. Deletion happens only when the request is sent to the server and accepted.

### 9.2. Verifying Absence with a Clearly Scoped Search

After Delete, search for the UID in the target OU:

~~~java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery searchForDeletedUid = query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .attributes("uid")
        .where("uid").is("odmtest01");

List<String> found = ldapTemplate.search(
        searchForDeletedUid,
        (AttributesMapper<String>) attrs ->
                String.valueOf(attrs.get("uid").get())
);

if (!found.isEmpty()) {
    throw new AssertionError("Entry still visible after delete");
}
~~~

**Conditions for a valid conclusion:**

- The test knows the **DN and OU** used during creation.
- The search uses the right base/scope covering the entry.
- The read account had permission to see the entry and attribute before Delete.
- The search completes without errors or limits hiding results.
- Do not read from an unsynchronized replica and assume it reflects the latest Delete.
- Interpret empty results in the context of LDAP ACLs rather than as absolute proof outside controlled test conditions.

With a fixture-unique UID and `ONELEVEL` under `ou=people`, the search targets the exact newly created entry, provided OU and DN are designed properly.

### 9.3. Deleting Entries with Children

Standard LDAP Delete does not recursively delete a subtree. If the target DN has child entries, the server typically returns **66 — notAllowedOnNonLeaf**. Lifecycle tests for `inetOrgPerson` normally delete only **leaf entries** and must never attempt deleting an OU containing other users.

### 9.4. A Second Delete Does Not Always Succeed

After a successful Delete, a second Delete usually encounters `noSuchObject` (code 32) or an equivalent exception. Verify this behavior in API tests; **do not assume Delete is idempotent at the response level** merely because the target state is "entry absent" either way.

An HTTP deprovisioning endpoint can define business-level idempotency, provided it verifies ownership and actual LDAP state.

## 10. End-to-End Integration Test with JUnit 5 and Spring Test

Below is a **relatively complete integration test skeleton**: create an entry with a unique UID, read via ODM, update email, read via direct LDAP API, delete, and verify absence from the OU.

The test uses `@ExtendWith(SpringExtension.class)` and `@ContextConfiguration`, avoiding assuming Spring Boot is required. Dependencies needed are Spring LDAP, Spring Test, JUnit 5, and a test LDAP server with matching schema/ACLs.

### 10.1. Imports and Fixture

~~~java
import java.util.List;
import java.util.UUID;

import javax.naming.Name;
import javax.naming.directory.Attribute;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.test.context.ContextConfiguration;
import org.springframework.test.context.junit.jupiter.SpringExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

@ExtendWith(SpringExtension.class)
@ContextConfiguration(classes = LdapTestConfiguration.class)
class DirectoryPersonLifecycleIT {

    @Autowired
    private LdapTemplate template;

    private List<String> searchUids(String uid) {
        LdapQuery q = query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .attributes("uid")
                .where("uid").is(uid);

        return template.search(q,
                (AttributesMapper<String>) attrs -> {
                    Attribute value = attrs.get("uid");
                    return value == null
                            ? null
                            : String.valueOf(value.get());
                });
    }

    // Main test method is in the next code block.
}
~~~

This is an illustrative skeleton; it will not compile as a single file if you copy **both blocks** without placing the test method inside the class. `LdapTestConfiguration` is the configuration from section 5; Spring Test resolves the class from your project's package.

### 10.2. Create → Read → Update → Delete Test Method

Place the following method inside `DirectoryPersonLifecycleIT` above:

~~~java
@Test
void lifecyclePersistsAndRemovesExactlyOneTestEntry() {
    String suffix = UUID.randomUUID().toString()
            .replace("-", "").substring(0, 12);
    String uid = "odm-it-" + suffix;
    String marker = "spring-ldap-odm-lifecycle-test:" + suffix;

    Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();

    DirectoryPerson initial = new DirectoryPerson();
    initial.setDn(dn);
    initial.setUid(uid);
    initial.setCommonName("ODM Test User");
    initial.setSurname("User");
    initial.setEmail(uid + "@example.org");
    initial.setDescription(marker);
    initial.setDisplayLabel("NOT PERSISTED");

    boolean createAttempted = false;
    boolean deleteAcknowledged = false;

    try {
        createAttempted = true;
        template.create(initial);

        // Readback via direct API to avoid testing only the old entity.
        DirContextOperations raw = template.lookupContext(dn);
        assertEquals(uid, raw.getStringAttribute("uid"));
        assertEquals("ODM Test User",
                raw.getStringAttribute("cn"));
        assertEquals(marker,
                raw.getStringAttribute("description"));
        assertNull(raw.getStringAttribute("displayLabel"));

        // Readback via ODM to verify mapping.
        DirectoryPerson loaded =
                template.findByDn(dn, DirectoryPerson.class);
        assertNotNull(loaded);
        assertEquals(uid, loaded.getUid());
        assertEquals("User", loaded.getSurname());
        assertNull(loaded.getDisplayLabel());

        // Update mapped field + modify transient in RAM.
        String newEmail = uid + ".updated@example.org";
        loaded.setEmail(newEmail);
        loaded.setDisplayLabel("ONLY JAVA");
        template.update(loaded);

        // Re-read from LDAP rather than asserting loaded getters.
        DirContextOperations rawAfter = template.lookupContext(dn);
        assertEquals(newEmail,
                rawAfter.getStringAttribute("mail"));
        assertEquals("ODM Test User",
                rawAfter.getStringAttribute("cn"));
        assertEquals(marker,
                rawAfter.getStringAttribute("description"));
        assertNull(rawAfter.getStringAttribute("displayLabel"));

        DirectoryPerson updated =
                template.findByDn(dn, DirectoryPerson.class);
        assertEquals(newEmail, updated.getEmail());
        assertNull(updated.getDisplayLabel());

        // Delete via ODM.
        template.delete(updated);
        deleteAcknowledged = true;

        // Verify absence in OU with an appropriate read identity.
        assertTrue(searchUids(uid).isEmpty());

    } finally {
        if (createAttempted && !deleteAcknowledged) {
            // Clean up only if entry is visible and matches the test marker.
            LdapQuery ownershipQuery = query()
                    .base("ou=people")
                    .searchScope(SearchScope.ONELEVEL)
                    .attributes("description")
                    .where("uid").is(uid);

            List<String> markers = template.search(
                    ownershipQuery,
                    (AttributesMapper<String>) attrs -> {
                        Attribute description =
                                attrs.get("description");
                        return description == null ? null
                                : String.valueOf(description.get());
                    });

            if (markers.size() == 1
                    && marker.equals(markers.get(0))) {
                template.delete(initial);
            }
        }
    }
}
~~~

### 10.3. Explaining the Test's Design Decisions

1. **Unique UID:** prevents concurrent test runs from colliding on DN.
2. **Unique marker:** verifies the entry was created by this fixture instead of deleting any entry sharing a UID.
3. **`createAttempted` set before Create:** if Add was sent and the response was lost, the test still checks whether a test entry needs cleanup.
4. **Readback via `lookupContext`:** verifies server state independently of ODM.
5. **Readback via `findByDn`:** verifies entity mapping.
6. **Update from freshly read entity:** mirrors a realistic object lifecycle.
7. **Readback after Update:** confirms the new email while preserving `cn` and the ownership marker.
8. **Delete via ODM entity:** verifies the Delete API.
9. **Re-search by UID:** verifies absence with the proper base/scope.
10. **Conditional cleanup:** deletes only when the matching fixture marker is observed.

**Test limitations:** this is illustrative integration code needing adaptation to your package/classes, beans, and real server. Since `description` can be multi-valued in LDAP, using `get()` in cleanup assumes the fixture stored exactly **one** description value. If the server adds another description value, read all values from `Attribute.getAll()` and compare sets. Checking the marker also does not replace a sandbox OU and ACLs.

### 10.4. Do Not Let Cleanup Mask the Primary Failure

If Update throws an exception, `finally` executes. Yet if cleanup also hits a network/ACL error, the cleanup exception can obscure the original failure. In production test suites, use controlled `@AfterEach`/fixture cleanup logging that records both **primary failure and cleanup failure**, or call `Throwable.addSuppressed(...)` to preserve context.

Also establish a **scheduled sweep for orphan test entries** in the sandbox OU under defined retention and ownership policies, since a process may be killed before `finally` runs.

### 10.5. Where to Assert That Delete Succeeded

`deleteAcknowledged = true` is set only after `template.delete(updated)` returns. If the server deleted the entry but the response was lost, this flag remains false; cleanup code checks for the marker before deleting so it never deletes blindly.

Conversely, if Delete was acknowledged yet `searchUids(uid)` still finds the entry, the assertion fails. In that event investigate replica consistency, ACLs, caches, or changes from another client rather than assuming Delete rolled back.

## 11. Additional Unit Tests for ODM Entities

Not every check requires starting an LDAP server. Unit tests catch wrong annotation imports, missing mappings, and DN-building bugs before integration tests run.

### 11.1. Reflection Test Checking Metadata

~~~java
import java.lang.reflect.Field;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Transient;

import static org.junit.jupiter.api.Assertions.*;

class DirectoryPersonMetadataTest {

    @Test
    void dnAndMappedFieldsHaveExpectedAnnotations()
            throws Exception {

        Field dn = DirectoryPerson.class.getDeclaredField("dn");
        Field email = DirectoryPerson.class.getDeclaredField("email");
        Field label = DirectoryPerson.class
                .getDeclaredField("displayLabel");

        assertTrue(dn.isAnnotationPresent(Id.class));
        assertTrue(email.isAnnotationPresent(Attribute.class));
        assertEquals("mail",
                email.getAnnotation(Attribute.class).name());

        assertTrue(label.isAnnotationPresent(Transient.class));
        assertFalse(label.isAnnotationPresent(Attribute.class));
    }
}
~~~

This test verifies **exact annotation packages** and field mappings; it does not prove data exists on the server.

### 11.2. Unit Testing Input Validation and DNs

~~~java
import javax.naming.Name;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.support.LdapNameBuilder;

import static org.junit.jupiter.api.Assertions.*;

class DirectoryPersonDnTest {

    @Test
    void buildsExpectedRelativeDn() {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "odmtest01")
                .build();

        assertEquals("uid=odmtest01,ou=people", dn.toString());
    }
}
~~~

If the system accepts UIDs from requests, add domain validation for characters, length, reserved-name blocklists, and DN escaping. `LdapNameBuilder` prevents DN syntax bugs, yet **does not prove a UID complies with organizational policy**.

## 12. Negative Tests: Broken Lifecycles Must Fail Properly

A solid integration suite tests more than the happy-path Create/Read/Update/Delete chain. Typical failure modes:

### 12.1. Re-Creating the Same DN

After creating successfully in the test directory, call `create` a second time with the exact same DN. The server normally returns LDAP result code **68 — entryAlreadyExists**.

Expectations:

- The second call **does not overwrite** the existing entry.
- It does not silently fall back to Update.
- It does not delete the entry after receiving the conflict unless ownership is proven.
- Afterward, readback still shows the original entry's data.

### 12.2. Missing a `MUST` Attribute

For example, `inetOrgPerson` inherits from `person`, requiring `cn` and `sn`. Trying to create a **dedicated test** DN with `surname` set to `null` can make the server return code **65 — objectClassViolation**.

Expectation: Add fails and the schema-invalid entry **does not exist**. Never alter production schema to make a negative test pass.

### 12.3. Updating or Deleting a Non-Existent DN

Pick a test-only DN and ensure it does not exist. Depending on Spring LDAP/LDAP server APIs, the operation may throw `noSuchObject` (code **32**) or exhibit other specific behavior.

Do not hard-code assumptions that `findByDn` always returns null or `delete` always succeeds silently when an entry is absent: check your version and API contract.

### 12.4. Insufficient ACLs

Using a reader identity with only Search/Lookup permissions, try updating or deleting a prepared test entry. The server must reject it per ACL, typically returning code **50 — insufficientAccessRights**.

Expectation: the entry remains in its prior state; never switch to admin credentials to "make the test pass". Use dedicated fixtures and permissions rather than testing on real profiles.

### 12.5. Changing the RDN via the UID Field

If a test modifies `uid` in the Java entity, do not assume `update(person)` is equivalent to LDAP Modify DN. Changing an RDN requires a proper `rename`/Modify DN flow and understanding its impact on group memberships.

In particular, never let a test accidentally alter an entry's identifier and then clean up using the old DN while assuming cleanup succeeded.

### 12.6. Side Effects and Multiple Entries

If a workflow both creates a user and adds them to a group, those are **multiple LDAP operations** with no built-in shared transaction. A failure partway through can leave the user created without the group membership.

A single-entity integration test does not prove an entire provisioning/deprovisioning workflow is atomic. When needed, add checkpoint, idempotency, and compensation tests for each step.

## 13. LDAP Errors and Uncertain States in the Lifecycle

When Create, Update, or Delete throws an exception, the question to answer is **did the server reject the request or did the client lose the response after sending?** Both cases require different handling.

| LDAP Code or Failure | Name / Category | Scenarios to Check |
| --- | --- | --- |
| **68** | `entryAlreadyExists` | DN already exists; Create is not an upsert |
| **32** | `noSuchObject` | Base/parent/entry DN does not exist or is invisible |
| **34** | `invalidDNSyntax` | Malformed DN/RDN syntax |
| **65** | `objectClassViolation` | Missing MUST attribute or invalid object classes |
| **17** | `undefinedAttributeType` | Attribute not defined in schema |
| **21** | `invalidAttributeSyntax` | Value violates attribute type syntax |
| **19** | `constraintViolation` | Violates server constraint, e.g., single-valued rule |
| **50** | `insufficientAccessRights` | Bind account lacks permission for operation |
| **66** | `notAllowedOnNonLeaf` | Attempted to delete an entry with children |
| TLS/bind error | Connectivity and auth | Wrong truststore, certificate, hostname, or credentials |
| Timeout/connection reset | Outcome **UNKNOWN** | Request may have applied before response was lost |

Spring LDAP translates many JNDI exceptions into framework exceptions; exact names and diagnostics depend on the LDAP provider/server. Tests should never catch every `RuntimeException` and assume "user does not exist".

### 13.1. Lost Response After Create

~~~text
Client                           LDAP server
   |                                   |
   +------------ LDAP Add ----------->|
   |                                   +-- May already have created entry
   X <----------- Response -----------|
       Client disconnects before receiving
~~~

If `create(entity)` hits a socket error, **never claim the server did not create the entry**. Search by DN in the test directory with a read-authorized account, verify UID and ownership marker. Never blindly retry Create and interpret code 68 as a fresh request that definitely failed.

### 13.2. Lost Response After Update

A timed-out `update(entity)` call may have already changed `mail`. Do not trust getters on the entity sitting in RAM; re-read `mail` and critical fields from LDAP. If unreadable due to network or ACLs, keep state **UNKNOWN** and record it for reconciliation.

Data read from a replica may not yet reflect a request just sent to the writer server; when strong verification is needed, account for infrastructure read-after-write/replication policies.

### 13.3. Lost Response After Delete

If the server executed Delete but the response was lost, a subsequent Delete may return code 32. This could mean the earlier operation succeeded, or the DN was wrong/deleted by another actor. Tests should verify state by DN and marker if an entry remains, rather than catching every error and declaring Delete succeeded.

### 13.4. No Infinite Retries

Bound timeouts, retry counts, and wait intervals. For write operations, retry only after verifying state and evaluating idempotency. Workflows spanning multiple entries or updating both SQL and LDAP require checkpoints and compensation; a single-entity integration test does not prove cross-system transactions.

## 14. Independent Verification with `ldapsearch` and LDIF

Sometimes you need to verify directory state **without going through the same ODM mapper**. Using CLI tools and a test directory:

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap-test.example.org:636" \
  -D "cn=directory-reader,ou=system,dc=example,dc=org" -W \
  -b "uid=odmtest01,ou=people,dc=example,dc=org" \
  -s base "(objectClass=*)" \
  dn objectClass uid cn sn mail description
~~~

`-H` selects the LDAPS endpoint; `-D` specifies the bind DN; `-W` prompts interactively for the password; `-b` is the full base DN for the search. `-s base` restricts inspection to that exact entry.

Output after Create and before Update may look like:

~~~ldif
dn: uid=odmtest01,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: odmtest01
cn: ODM Test User
sn: User
mail: odmtest01@example.org
description: spring-ldap-odm-lifecycle-test
~~~

Actual output may vary in attribute order or include operational attributes depending on server; never rely on line order in assertions.

### 14.1. After Update

Re-run the base search. Confirm `mail` changed as requested while `uid`, `cn`, `sn`, and the test marker remain intact. If an attribute is multi-valued, compare **value sets** rather than just `Attribute.get()`.

### 14.2. After Delete

Use the same DN and an appropriate read account to confirm the entry is gone. Never treat a connection error, missing ACL, or stale replica result as proof the entry was deleted.

### 14.3. Do Not Mix CLI Commands with Running Integration Tests

Once ODM creates a DN, **do not** run `ldapadd` for the same DN; the server will report a conflict. Never run `ldapdelete` manually while a test is updating/reading, as this introduces a third actor and makes tests non-reproducible.

## 15. Ensuring Repeatable Tests and Safe Cleanup

A strong integration test suite preserves **isolation**, **ownership**, and failure observability:

1. **Unique DN per test:** use dedicated UIDs; never share `uid=alice` across parallel tests.
2. **Sandbox OU:** confine test accounts to an approved branch; never point at production.
3. **Identifying marker:** use a policy-compliant descriptive marker/identifier to aid reconciliation.
4. **Real readback:** verify directory state after Create/Update/Delete instead of in-memory objects.
5. **Guarded cleanup:** delete only when DN and marker match and ownership is verified.
6. **Never swallow cleanup errors:** if cleanup fails, report leftover data and preserve diagnostic details.
7. **Order-independent assertions:** compare sets of verified UIDs/DNs instead of relying on default ordering.
8. **Protect secrets:** never log passwords, tokens, full entries, or sensitive raw LDAP diagnostics.
9. **Separate writer/reader:** when testing visibility to real users, use a distinct read-only identity.
10. **Compare environments:** document differences in schema, ACLs, TLS, and replication between test and production.

### 15.1. Delete Only Owned Test Entries

Never use a broad filter like `(uid=odm*)` for bulk deletion when cleaning up a single entry. Names could accidentally match a valid account. Delete only the **exact created DN** after verifying the marker and sandbox scope; verify before running cleanup in any environment.

### 15.2. When Cleanup Also Fails

An LDAP Delete inside `finally` can throw an exception, masking the main exception from Create/Update. Production tests should preserve both errors, either logging cleanup failures separately or attaching them to the primary error via `addSuppressed`.

If a process is killed before `finally` runs, cleanup will not execute. Therefore consider an audited orphan-test-entry sweep job with retention limits and ownership verification.

### 15.3. Completeness of Search Results

When verifying multiple entries with LDAP Search, consider base DN, scope, filter, requested attributes, paging/size limits, ACLs, and result ordering. Never treat an empty list caused by a request timeout or ACL-hidden data as proof of successful deletion.

## 16. ODM Lifecycle Test Matrix

| Scenario | Preconditions | Expected Verification |
| --- | --- | --- |
| Create succeeds | Parent exists, new DN, valid schema/ACL | Lookup shows accurate uid/cn/sn/mail and DN |
| Read via ODM | `findByDn` after Create | Entity fields hold exact server values |
| Transient field | Set displayLabel before Create/Update | Not written as LDAP attribute; re-read object does not restore old value |
| Update succeeds | Edit email on read entity | New mail persisted; cn/sn/uid preserved |
| Java object edited only | Change field without calling Update | Server state unchanged |
| Delete succeeds | Delete leaf test entry | Entry absent in Search with exact DN/scope |
| Create duplicate DN | Re-add same DN | Conflict; original entry not overwritten |
| Missing parent | Create under wrong OU | Add fails; parent not auto-created |
| Missing `sn` | `person` entry lacks MUST | Schema rejects |
| Invalid attribute for schema | Field disallowed by object class | LDAP Add/Modify rejects |
| Reader attempts Update/Delete | Identity has read-only ACL | Server denies; data unchanged |
| DN with special characters | Use `LdapNameBuilder` | Does not corrupt DN structure |
| Delete non-existent DN | Uncreated dedicated DN | Error/contract classified properly |
| Delete OU with children | Sandbox OU has child | Server typically rejects with code 66 |
| Concurrent Update | Two clients edit same entry | Strategy exists to handle lost updates |
| Timeout after Create | Lost response after Add | Readback before retry; no blind delete |
| Timeout after Delete | Lost response after Delete | Reconcile state; do not assume guaranteed failure |
| Slow replica | Read from another server after write | Do not misdiagnose replication lag |
| Cleanup fails | ACL or network error | Test reports leftover data or flags reconciliation |
| Invalid TLS/certificate | Wrong hostname/truststore | Connection fails safely |

### 16.1. PASS Must Rest on Real State

A test checking only Java setters or verifying mocks called `create/update/delete` is insufficient. For integration tests, PASS requires evidence from a **real directory**:

- Entry at exact DN after Create.
- Readback data from LDAP matches required and mapped fields.
- Fresh entity loaded via ODM maps accurately.
- Update is visible on the server on a fresh read.
- Delete is verified via lookup/Search with appropriate permissions and scope.
- No unexpected test fixtures remain, or cleanup errors are clearly reported.

### 16.2. ACLs Can Affect Assertions

If the read account lacks permission to see `mail`, a `null` value on lookup does not prove the entry has no mail. Tests must account for reader ACLs. Likewise, if a writer account creates an entry that a reader account cannot see, that may be a read-permission misconfiguration rather than a Create failure.

### 16.3. Splitting Suites by Goal

For large applications, split into:

- **Unit tests:** annotations, validation, DN builders, DTO mapping.
- **ODM mapping integration tests:** Create/Find/Update/Delete and readback.
- **Security integration tests:** writer vs. reader, TLS, ACLs.
- **Reliability tests:** timeouts, concurrent Updates, retries, and cleanup/orphan handling.
- **Workflow tests:** user + group + SQL with explicit checkpoints/compensation.

This separation pinpoints whether failures stem from Java mapping, schema, infrastructure, or concurrency.

## 17. Practice Exercise: ODM Entity CRUD Against Test LDAP

**Context:** an internal platform uses Spring LDAP ODM to manage user profiles under `ou=people`. You need to prove Create, Read, Update, and Delete work accurately on the server without impacting non-test accounts.

1. **Setup:** prepare an isolated test LDAP directory with `ou=people`, `inetOrgPerson` schema, and reader/editor identities with proper ACLs.
2. **Configuration:** configure `LdapContextSource`, base DN, LDAPS/truststore, and credentials from a secret manager/environment variables.
3. **Entity:** write `DirectoryPerson` with `@Entry`, `@Id`, `@Attribute` for `uid`, `cn`, `sn`, `mail`, and `@Transient` for a display label.
4. **Fixture:** generate a unique UID/DN per run using `UUID`; place an identifying marker in `description` if schema permits.
5. **Create:** call `ldapTemplate.create(person)`, read back via `lookupContext`, and verify DN/attributes/objectClasses.
6. **ODM Read:** call `findByDn`, verify accurate mapping, and confirm the transient field is not restored.
7. **Update:** change `mail` on the loaded object, call `update`, and re-read from the server. Verify `cn`, `sn`, and UID remain unchanged.
8. **Unpersisted edit:** edit a field on the Java object without calling LDAP; confirm re-reading from the server still shows old data.
9. **Delete:** delete the entry with `ldapTemplate.delete`, search again by exact UID, base, and scope to confirm absence.
10. **Duplicate:** attempt creating the same DN again in a separate test; verify the server reports conflict and the old entry is not overwritten.
11. **Schema:** try omitting `sn` or using an incompatible object class on another test DN; verify server rejection.
12. **ACL:** use the reader identity to attempt Update/Delete and verify the server blocks it.
13. **Concurrency:** have two clients read the same entry and update it; analyze lost updates and required safeguards.
14. **Unknown result:** simulate a lost response after Create/Update/Delete and design readback before retrying.
15. **Cleanup:** delete only entries matching both DN and marker; never delete non-fixture accounts.
16. **Report:** present server evidence after each step, including incomplete states if network/cleanup fails.

### Self-Check Questions

1. Why test the full Create → Read → Update → Delete cycle instead of merely mocking `LdapTemplate`?
2. What roles do `@Entry`, `@Id`, and `@Attribute` play in mapping?
3. With base `dc=example,dc=org`, what is the relative DN for `uid=odmtest01` under `ou=people`?
4. Why is `LdapNameBuilder` better than concatenating DNs from UID strings?
5. Why should tests avoid creating the same fixed DN across repeated runs?
6. Does `create` auto-create parent OUs or upsert duplicate DNs?
7. Why use `lookupContext` or `ldapsearch` after Create succeeds?
8. If you change email on a Java object without calling Update, has the server changed?
9. Why re-read unrelated fields after Update?
10. Are `@Transient` fields loaded or written by ODM?
11. Why cannot ODM annotations block raw `modifyAttributes` calls?
12. When confirming Delete, why do Search base/scope and ACLs matter?
13. Why can a second Delete fail even though the entry is already absent?
14. When a timeout occurs after Add, why can you not be sure the entry was not created?
15. Does `@Id` automatically prevent lost updates between two clients?
16. Why can cleanup without an ownership marker cause severe consequences?
17. How do metadata unit tests differ from LDAP integration tests?
18. Do TLS, pooling, and schema/ACLs affect outcomes even when Java mapping is correct?

## 18. Summary

**Testing the object lifecycle through the directory** in **Spring LDAP ODM** requires proof that create, read, update, and delete operations actually change the **LDAP server**, not merely Java fields in RAM. A reliable workflow is **entity with dedicated DN → Create → direct readback → Find via ODM → Update → readback → Delete → verify absence**.

Annotations declare mapping intent, yet the server still governs schema, DNs, ACLs, and write outcomes. For trustworthy tests, use isolated fixtures, unique UIDs, least-privilege permissions, TLS verification, fresh directory reads to confirm new values, never delete unfamiliar entries, and handle **UNKNOWN** states when responses are lost. Unit tests protect Java code; integration tests, negative tests, and cleanup reconciliation are what prove the ODM lifecycle is accurate, safe, and repeatable.
