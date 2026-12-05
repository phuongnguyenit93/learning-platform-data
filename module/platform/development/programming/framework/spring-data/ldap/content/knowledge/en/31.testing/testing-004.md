# Loading Deterministic Schemas and LDIF Data to Test Spring Data LDAP

When building a **Spring Data LDAP** application, a mock-based unit test can verify that a service calls the expected repository or `LdapTemplate` method. However, it cannot prove that the directory actually accepts an entry under `objectClass`, maps `@Attribute` accurately, validates DNs, or evaluates filters against the schema. To verify those behaviors, you need **integration tests against a directory loaded with known schema and data**.

The standard approach is to spin up a dedicated test LDAP server, **load the schema first**, and then **load entries from fixed LDIF files** (*fixtures*). Every test run begins from the exact same state, making results reproducible, easy to debug, and independent of production environment data.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **schema**, **LDIF data**, **root/parent entries**, **test fixtures**, and the **directory environment**.
- Author LDIF containing entries with valid DNs, `objectClass`, required `MUST` attributes, and optional `MAY` attributes.
- Explain the order: **start server → load schema → create parent entries → load child entries → run tests**.
- Distinguish loading data using standard schemas from adding custom schemas into OpenLDAP `cn=config`.
- Load, inspect, and isolate fixtures via LDAP commands; configure `LdapTemplate`/repositories to read the test directory.
- Write integration tests verifying queries, ODM, presence-attribute filters, and schema errors while ensuring tests never touch production.

## 2. Why Must Test Data Be Deterministic?

Suppose a test asserts:

```java
List<PersonEntry> people = repository.findByEmailIsNotNull();
assertEquals(1, people.size());
```

If run against a shared directory, a colleague adding a user with `mail` can cause the test to fail even when the code is right. Conversely, a deleted entry can trigger failures unrelated to code changes. Deterministic fixtures solve this by locking down the **LDAP tree and input dataset**.

Example desired directory state:

```text
dc=org
└── dc=example
    └── ou=people
        ├── uid=alice    cn=Alice Nguyen, sn=Nguyen, mail=alice@example.org
        └── uid=bob      cn=Bob Tran, sn=Tran, no mail
```

In the real tree, DNs are written from **leaf to root**:

```text
uid=alice,ou=people,dc=example,dc=org
```

From here, you can verify that querying `uid=alice` returns Alice, searching for presence of `mail` returns only Alice, and `ONELEVEL` search scope at `ou=people` inspects only direct children.

### Components in an Integration Test

| Component | Role | Example |
| --- | --- | --- |
| Test directory | Dedicated LDAP server for testing only. | A standalone OpenLDAP container or embedded LDAP. |
| Schema | Defines object classes, attributes, value syntaxes, and matching rules. | `person`/`inetOrgPerson`; optionally custom classes. |
| Parent entries | Structural tree required before child entries can exist. | `dc=example,dc=org`, `ou=people,...` |
| LDIF fixture | Fixed entry descriptions and values. | Alice has `mail`; Bob has no `mail`. |
| Test application | Connects and operates through Spring Data LDAP. | `LdapRepository`, `LdapTemplate`, JUnit 5. |
| Assertions | Verify real directory data rather than mock assumptions. | Exactly two `uid`s; only Alice has `mail`. |

## 3. Choosing a Directory Strategy for the Test Environment

There are several ways to stand up a test LDAP server:

| Strategy | Advantages | Things to watch |
| --- | --- | --- |
| **LDAP container initialized from a pinned image** | Close to real environment; supports the chosen directory product's schema and ACLs. | Requires container runtime; must pin image version and know bootstrap mechanics. |
| **Embedded/in-memory LDAP** | Fast startup; easy lifecycle isolation per test suite. | Schema, extensions, matching rules, and ACLs may differ from production OpenLDAP/AD. |
| **Dedicated managed test server** | Can be shared across jobs. | Vulnerable to cross-job data pollution; requires isolated naming contexts and reliable resets. |

**Rule of thumb:** if your app runs on OpenLDAP and needs specific schema/ACL checks, maintain at least one integration test tier on a **matching OpenLDAP version**. In-memory LDAP suits fast tests, yet passing on an in-memory server does not automatically guarantee behavior across other directories.

Prefer a **fresh directory per suite or pipeline**. Never load fixtures into a directory serving real users. Addresses, admin DNs, and test passwords must be kept strictly separate from production configuration.

## 4. What Is LDIF and Which Rules Must It Follow?

**LDAP Data Interchange Format (LDIF)** is a text format representing LDAP entries or modification operations, defined in RFC 2849.

A basic LDIF entry looks like:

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

Rules to remember:

- `dn:` defines the entry's full **Distinguished Name**. RDNs are comma-separated per LDAP DN syntax.
- Each `attributeName: value` line represents one value. Multi-valued attributes typically use **multiple lines with the same attribute name**, such as multiple `objectClass` lines.
- A **blank line** separates two LDIF records. Omitting the blank line can cause loaders to misparse records.
- Values must be LDIF-encoded: UTF-8 values not safe as plain text can use **base64 `::`** syntax; never manually encode arbitrary Unicode into Java escape sequences.
- LDIF supports **line folding**: a physical line beginning with a single space continues the previous line. When editing fixtures, preserve valid unfolded content.
- `dn`, `objectClass`, and attribute names must match the schema; valid LDIF syntax alone **does not guarantee** the directory will accept the entry.

Do not confuse the two LDIF formats:

| LDIF Type | Content | When used |
| --- | --- | --- |
| **Entry data** | Blocks starting with `dn:` and attribute lists; no `changetype`. | Seeding an empty directory or importing a snapshot. |
| **Change operations** | `dn:` with `changetype: add/modify/delete/moddn` and operation directives. | Applying mutations via `ldapmodify` or equivalent tools. |

In this lesson, the user fixtures are **plain entry LDIF**, suited for importing into a fresh test directory.

## 5. Loading Fixtures Using Standard LDAP Schema

Most LDAP directories ship with standard classes like `top`, `domain`, `organizationalUnit`, `person`, `organizationalPerson`, and `inetOrgPerson`. For these classes, you typically **do not need** to create new schema definitions; simply verify that the corresponding schemas are enabled on the server.

Illustrative fixture layout:

```text
src/test/resources/ldap/
├── 01-base.ldif
├── 02-people.ldif
└── 03-persons.ldif
```

These are illustrative paths **inside a learner's Java project**, not files generated by the lesson itself. Splitting by group helps control load order and makes it easy to pinpoint which entry caused an error.

### 5.1. Step 1 — Root Entry: `01-base.ldif`

For a test directory that **does not yet have** the naming context `dc=example,dc=org` and is configured to allow creating it:

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example
```

**Important note:** many LDAP images/containers **auto-create** the suffix/naming context at startup. When the server already has `dc=example,dc=org`, **do not re-import** this entry, as it may fail with `entryAlreadyExists`. The proper fix is to distinguish **servers that auto-create root** from **servers requiring root seeding**, rather than forcing identical steps across every LDAP product.

### 5.2. Step 2 — Parent Entry: `02-people.ldif`

Once the naming context exists:

```ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people
```

The `ou=people` entry must be created **before** importing `uid=alice` and `uid=bob` below. If the parent entry is missing, servers typically return `noSuchObject`; they will not "auto-create every parent" just because a child DN specifies the full path.

### 5.3. Step 3 — User Entries: `03-persons.ldif`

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

dn: uid=bob,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: bob
cn: Bob Tran
sn: Tran
```

Make fixture intent explicit:

- **Alice** has `uid`, `cn`, `sn`, and `mail`.
- **Bob** has `uid`, `cn`, and `sn`, but **no `mail`**. This is intentional data for testing **attribute presence/absence** queries, not an accidental omission.
- `cn` and `sn` are `MUST` attributes inherited from `person`. `uid` and `mail` are included as needed by the app; `mail` is normally `MAY` in `inetOrgPerson`.
- Do not store real passwords in fixtures. If tests need authentication, create dedicated test accounts with isolated credential policies and keep secrets out of the repository.

Both entries use distinct DNs, so they can be added to the same test directory. Names, emails, and UIDs should remain fixed, clear, and non-overlapping with data created in other tests.

### 5.4. Checking Schema and Data Before Import

Before loading:

1. Confirm the directory **has enabled** `domain`, `organizationalUnit`, and `inetOrgPerson`.
2. Confirm the suffix `dc=example,dc=org` is configured on the server.
3. Verify **path and ordering**: root (if needed) → `ou=people` → user entries.
4. Verify LDIF files are saved in UTF-8, have blank lines between entries, and contain no duplicate DNs.
5. Verify the LDAP account used for loading has write permissions at the test DNs.

## 6. When Must You Load a Custom Schema?

If tests require an attribute **absent from standard schemas** such as `employeeCode`, you cannot simply add `employeeCode: E-1001` to an `inetOrgPerson` entry and expect the server to accept it. The directory needs an **attribute type** and an **object class allowing that attribute**.

Below is a custom schema example for **OpenLDAP using dynamic `cn=config`**. This is **OpenLDAP-specific**, not a schema LDIF that loads verbatim into ApacheDS, Active Directory, or every embedded server.

### 6.1. `schema-training.ldif` for OpenLDAP `cn=config`

```ldif
dn: cn=training,cn=schema,cn=config
objectClass: olcSchemaConfig
cn: training
olcAttributeTypes: ( 1.3.6.1.4.1.32473.1.1 NAME 'employeeCode' DESC 'Demo employee code' EQUALITY caseIgnoreMatch SUBSTR caseIgnoreSubstringsMatch SYNTAX 1.3.6.1.4.1.1466.115.121.1.15 SINGLE-VALUE )
olcObjectClasses: ( 1.3.6.1.4.1.32473.2.1 NAME 'trainingAux' DESC 'Demo auxiliary class' SUP top AUXILIARY MUST employeeCode )
```

Explanation:

- `olcAttributeTypes` defines the `employeeCode` attribute, Directory String syntax, equality/substring matching rules, and `SINGLE-VALUE` constraint.
- `olcObjectClasses` defines the auxiliary class `trainingAux` with `MUST employeeCode`.
- The OID arc `1.3.6.1.4.1.32473` is reserved for **documentation examples**; **do not** copy it as a production OID. Real systems must use an officially assigned OID arc.
- Long lines in the example still represent **one LDIF attribute value**. If wrapping lines, follow LDIF line-folding rules so schema syntax remains intact.

Load this definition into the **configuration database**, not into the `dc=example,dc=org` data suffix. In many OpenLDAP setups, the regular suffix admin account **does not** have permission to modify `cn=config`.

Example against an OpenLDAP test container with **LDAPI** and appropriate admin access enabled:

```bash
ldapadd -Y EXTERNAL -H ldapi:/// \
  -f src/test/resources/ldap/schema-training.ldif
```

This command applies only when SASL EXTERNAL over the local socket is configured and the caller has permission to update `cn=config`. If the container does not support this, use the **schema bootstrap mechanism supported by that image/server** or an authorized config account; do not attempt to use a regular user LDAP account to alter schema.

**Required order:** install/enable the schema before creating entries using `trainingAux` or `employeeCode`. Attempting to load entries first causes the server to report an unrecognized object class/attribute type or schema violation.

### 6.2. Fixture Using the Custom Schema

In a **separate suite** with `trainingAux` enabled, Alice can be represented as:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
objectClass: trainingAux
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
employeeCode: E-1001
```

**Do not load both** Alice from `03-persons.ldif` and Alice from this example into the same directory: they share the **same DN**. Pick **one of the two fixtures**, or apply an update using `changetype: modify` syntax after the schema is loaded.

In a negative schema test, an entry with `objectClass: trainingAux` **but missing `employeeCode`** must be rejected by the test directory due to the auxiliary class's `MUST` constraint. That is a valuable test: it proves the custom schema is genuinely enforced, rather than just proving the app can read a string from LDIF.

## 7. Loading and Verifying Fixtures with LDAP Tools

The examples below assume a **test** OpenLDAP server listening on `ldap://127.0.0.1:1389`; the data admin is `cn=admin,dc=example,dc=org` and the suffix already exists. Port, account, and configuration must match your running test server.

### 7.1. Loading in the Right Order

```bash
# If the server auto-created dc=example,dc=org, skip 01-base.ldif.
# Use 01-base.ldif only if the server has no root yet and allows creating it.
# ldapadd -x -H ldap://127.0.0.1:1389 \
#   -D "cn=admin,dc=example,dc=org" -W \
#   -f src/test/resources/ldap/01-base.ldif

ldapadd -x -H ldap://127.0.0.1:1389 \
  -D "cn=admin,dc=example,dc=org" -W \
  -f src/test/resources/ldap/02-people.ldif

ldapadd -x -H ldap://127.0.0.1:1389 \
  -D "cn=admin,dc=example,dc=org" -W \
  -f src/test/resources/ldap/03-persons.ldif
```

`-W` prompts interactively for the password, avoiding embedding passwords in commands. `ldapadd` performs **add** operations; re-running the full fixture against an unreset directory typically fails with `entryAlreadyExists`. Do not mask that by ignoring all errors.

In TLS environments, configure the truststore/certificates and matching URL. The `ldap://127.0.0.1:1389` URL above is solely for illustrating **localhost access to an isolated test server**; never use plaintext connections over real networks.

### 7.2. Verifying Parent Entries and Contents

```bash
ldapsearch -x -LLL -H ldap://127.0.0.1:1389 \
  -D "cn=admin,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" \
  -s one "(objectClass=inetOrgPerson)" uid cn sn mail
```

Expect the query to return **exactly two entries**, `uid=alice` and `uid=bob`, with no other users under `ou=people`. Alice has `mail`; Bob does not. `-s one` inspects only direct child entries so it omits the parent OU. `-LLL` produces cleaner LDIF output.

To verify a single entry by DN:

```bash
ldapsearch -x -LLL -H ldap://127.0.0.1:1389 \
  -D "cn=admin,dc=example,dc=org" -W \
  -b "uid=alice,ou=people,dc=example,dc=org" \
  -s base "(objectClass=*)" uid cn sn mail
```

Results may be normalized in representation by the directory. Tests should assert **values and expected entry sets**, without depending on attribute ordering in the LDIF response.

## 8. Configuring Spring Boot to Point to the Test Directory

Example **`test` profile** configuration when the directory is started before running tests:

```yaml
spring:
  ldap:
    urls: ${LDAP_TEST_URL:ldap://127.0.0.1:1389}
    base: dc=example,dc=org
    username: ${LDAP_TEST_BIND_DN:cn=admin,dc=example,dc=org}
    password: ${LDAP_TEST_BIND_PASSWORD}
```

Save this in `src/test/resources/application-test.yml` of the **example project** and set environment variables in your test runner. The URL/DN/password above are **exclusively for the test directory** so the application never connects to production by accident. Against real test directories, prefer least-privilege accounts: a read-only account for query tests and a dedicated test account for write cases.

Because `spring.ldap.base` is already `dc=example,dc=org`, the search base passed to `LdapTemplate` is typically:

```java
query().base("ou=people")
```

Do not pass `ou=people,dc=example,dc=org` redundantly when `ContextSource` already has that base and the API expects a relative DN.

### Embedded Configuration Differs from OpenLDAP `cn=config`

Some Spring Boot versions support embedded LDAP and LDIF loading via `spring.ldap.embedded.*` properties. Check your Spring Boot version, embedded provider, and fixture paths. **Do not assume** an embedded provider can directly parse OpenLDAP `olcSchemaConfig` LDIFs, as schema configuration formats and bootstrap mechanics can differ.

If your tests only need repositories, filters, and ODM on standard schemas, embedded LDAP may suffice. If you need to verify OpenLDAP schema syntax, ACLs, or ordering/matching rules, use an OpenLDAP test instance.

## 9. ODM Entity and Repository Reading the Fixture

To test entry mapping, example `PersonEntry.java`:

```java
package com.example.directory;

import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class PersonEntry {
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

    protected PersonEntry() {
        // Constructor for ODM instantiation.
    }

    public Name getDn() { return dn; }
    public String getUid() { return uid; }
    public String getCommonName() { return commonName; }
    public String getSurname() { return surname; }
    public String getEmail() { return email; }
}
```

Repository `PersonRepository.java`:

```java
package com.example.directory;

import java.util.List;
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    Optional<PersonEntry> findByUid(String uid);
    List<PersonEntry> findByEmailIsNotNull();
}
```

In this example, Java property `email` maps to LDAP attribute `mail` via `@Attribute(name="mail")`. Derived query methods use **Java property names**, not LDAP attribute names when the two differ.

## 10. Integration Testing with JUnit 5

The example below assumes the test server has been reset and loaded with the **standard `01/02/03` fixture** before tests start, and the app has component/repository scanning configured properly. It does not spin up a container itself; server lifecycle management belongs in suite or pipeline setup.

```java
package com.example.directory;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.SearchScope;
import org.springframework.test.context.ActiveProfiles;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@SpringBootTest
@ActiveProfiles("test")
class SeededDirectoryIT {
    @Autowired PersonRepository repository;
    @Autowired LdapTemplate ldapTemplate;

    @Test
    void repositoryMapsSeededEntries() {
        PersonEntry alice = repository.findByUid("alice").orElseThrow();
        PersonEntry bob = repository.findByUid("bob").orElseThrow();

        assertEquals("Alice Nguyen", alice.getCommonName());
        assertEquals("Nguyen", alice.getSurname());
        assertEquals("alice@example.org", alice.getEmail());
        assertNull(bob.getEmail()); // Bob has no mail in the fixture.
    }

    @Test
    void presenceFilterFindsOnlyAlice() {
        Set<String> withMail = repository.findByEmailIsNotNull()
                .stream()
                .map(PersonEntry::getUid)
                .collect(Collectors.toSet());
        assertEquals(Set.of("alice"), withMail);
    }

    @Test
    void oneLevelSearchFindsExactlyTwoPeople() {
        var q = query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .attributes("uid")
                .where("objectClass").is("inetOrgPerson");

        List<String> ids = ldapTemplate.search(q,
                (AttributesMapper<String>) attrs ->
                        String.valueOf(attrs.get("uid").get()));

        assertEquals(2, ids.size());
        assertEquals(Set.of("alice", "bob"), Set.copyOf(ids));
    }
}
```

Assertions are chosen to verify the **real loaded data**:

- `repository.findByUid("alice")` verifies derived queries and ODM mapping.
- `findByEmailIsNotNull()` verifies presence filter semantics: Alice has `mail`, Bob does not.
- `LdapTemplate` with `ONELEVEL` and attribute projection `uid` verifies branch, scope, and projection together.

LDAP does not guarantee default result ordering. Therefore, the example checks **sets of UIDs** alongside size to detect unexpected extra entries. If fixtures change, update **test contracts** deliberately rather than letting new data make tests non-deterministic.

## 11. Testing Schema and Expected Errors

Beyond happy paths, include **negative cases** verifying server-side schema enforcement.

| Scenario | Data / action tested | Expected outcome |
| --- | --- | --- |
| Missing `MUST` attribute | `inetOrgPerson` entry without `sn`. | Server rejects due to object class/schema violation. |
| Missing parent | Try adding `uid=unknown,ou=missing,...` when `ou=missing` does not exist. | Server returns missing parent object error. |
| Duplicate DN | Re-add Alice on an unreset directory. | Server rejects with `entryAlreadyExists`. |
| Attribute not permitted by schema | Add `employeeCode` without the corresponding schema/class. | Server rejects or reports unrecognized attribute type. |
| Missing `MUST` in custom schema | Entry has `trainingAux` without `employeeCode`. | Server rejects once custom schema is active. |
| Missing `MAY` attribute | Bob has no `mail`. | Entry is valid unless another server policy requires `mail`. |
| Insufficient permissions | Read-only account calls `bind` to create an entry. | Server rejects per ACL. |

Example test intentionally omitting `sn`:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import org.springframework.ldap.support.LdapNameBuilder;

Name invalidDn = LdapNameBuilder.newInstance()
        .add("ou", "people")
        .add("uid", "missing-sn-case")
        .build();

BasicAttributes invalidAttrs = new BasicAttributes(true);
BasicAttribute classes = new BasicAttribute("objectClass");
classes.add("top");
classes.add("person");
classes.add("organizationalPerson");
classes.add("inetOrgPerson");
invalidAttrs.put(classes);
invalidAttrs.put("uid", "missing-sn-case");
invalidAttrs.put("cn", "Missing Surname");
// Intentionally OMIT sn to verify directory-side schema validation.

// In a negative test, assert bind is rejected by schema,
// and verify invalidDn was not created in the directory.
ldapTemplate.bind(invalidDn, null, invalidAttrs);
```

This final snippet is **not a happy path and should not be run as a standalone method**: the `bind` call is designed to fail. In JUnit, wrap the operation in `assertThrows(...)` with the Spring LDAP exception type for your version; also verify the entry does not exist and clean up if needed. Never write a test that catches broad `RuntimeException` and treats any connection/ACL error as proof of schema enforcement.

**Important:** a test using a Java validator that blocks missing `sn` upfront does not test the server. For schema testing, send the real payload to the **test directory** and observe the server's response.

## 12. Ensuring Repeatability and Environment Isolation

A "deterministic fixture" is not just using a fixed LDIF filename. It requires controlling **server lifecycle, load order, stale data, and neighboring tests**.

Recommended workflow:

```text
1. Start a fresh test directory with pinned version/policy
2. Confirm naming context and standard schema are present
3. Load custom schema (only in suites needing extensions)
4. Create/load root if not auto-created by the server
5. Load parent entries, e.g. ou=people
6. Load the exact user fixture set
7. Run a quick ldapsearch check, then JUnit tests
8. Stop and destroy the test directory so no state leaks across suites
```

If a suite needs to **create/update/delete** entries, two common options exist:

- **Reinitialize the directory** before each test group needing clean state; works well with automated containers or embedded servers.
- **Use a dedicated test branch or controlled random UIDs**, cleaning up only test-created entries in `finally`/`@AfterEach`; never wipe a shared branch indiscriminately.

Do not run concurrent write tests against **the same fixed-name fixture** if they modify or delete Alice/Bob. Read-only tests can share immutable fixtures, while write tests need isolated data or isolated directories to avoid order dependencies.

### Pinning Versions and Input Sources

- Pin the LDAP image/embedded provider version; avoid `latest` tags when repeatability matters.
- Version-control LDIF fixtures and sample schema definitions alongside test code; review fixture changes like API changes.
- Verify the test pipeline actually imports the files; do not simply drop LDIFs in `src/test/resources` and assume Spring automatically loads them into every LDAP server.
- Never use a production connection string as a fallback when test environment variables are missing. Configuration should **fail fast** if no test directory is available.
- Use localhost addresses or isolated test networks, TLS where appropriate, and least-privilege accounts.

## 13. Troubleshooting LDIF Loading or Test Failures

| Symptom | Likely cause | Resolution |
| --- | --- | --- |
| `entryAlreadyExists` when loading root | Server/container already created `dc=example,dc=org`. | Skip the root fixture or use a clean directory; do not import twice. |
| `noSuchObject` when adding Alice | `ou=people` or suffix does not exist yet. | Load parent entries first; check DN and naming context. |
| `objectClassViolation` when adding `inetOrgPerson` | Missing `cn`/`sn` or invalid `objectClass` chain. | Check inherited `MUST` attributes and actual payload. |
| `undefinedAttributeType` or unknown object class | Custom schema not loaded or malformed definition. | Load schema first; verify config database and server schema. |
| `insufficientAccessRights` | Fixture loader account lacks write rights on target branch. | Grant test permissions or use test admin; never loosen production ACLs. |
| Fixture has Alice yet `findByUid` returns empty | `spring.ldap.base`, `@Entry(base)`, DN, or `objectClass` mismatch. | Compare full server DN with relative application base. |
| Email presence test also returns Bob | Bob accidentally has `mail`, or directory was not reset. | Inspect with `ldapsearch` and check fixture state, not just repository code. |
| Vietnamese characters read incorrectly | File not UTF-8 or improperly LDIF-encoded. | Ensure valid Unicode; consider `::` base64 for values where needed. |
| First run passes, second run fails | Stale data left behind, fixture imported twice. | Provision a fresh directory per run or reset deterministically. |
| Order-dependent tests | Multiple tests mutate Alice/Bob or assume ordered LDAP results. | Isolate write tests and assert sets of DNs/UIDs. |
| Loading OpenLDAP schema into embedded server fails | Provider does not use `olcSchemaConfig` format. | Use schema bootstrap syntax compatible with your provider. |

### Short Debug Checklist

1. **Is the server running?** Verify connection URL/port and test credentials.
2. **Is the schema present?** Inspect object classes, attribute types, and matching rules on that directory.
3. **Are naming context and parent entries right?** Compare full DNs against configured base.
4. **Which record failed during import?** Read the error code and corresponding LDIF block.
5. **What exact data is currently in the directory?** Run `ldapsearch` before blaming the repository.
6. **Do tests mutate the fixture?** Disable parallelism or assign dedicated naming contexts to write tests.

## 14. Practice Exercises

**Exercise 1.** `03-persons.ldif` defines Alice/Bob under `ou=people,dc=example,dc=org`, yet the directory does not have `ou=people`. Will loading users first succeed? What is the fix order?

**Answer:** Usually no, because the parent entry is missing. Create the suffix/root (if the server lacks it), add `ou=people`, and then load Alice/Bob.

**Exercise 2.** A container already auto-created `dc=example,dc=org`. Why does loading `01-base.ldif` fail and how do you handle it?

**Answer:** Two entries share the same DN, so the server rejects with `entryAlreadyExists`. Skip root loading, seed only child branches, or use a consistent bootstrap mechanism.

**Exercise 3.** Alice has `mail`, Bob does not. Write a repository query verifying only Alice has an email.

**Answer:** Map `@Attribute(name="mail") private String email;` and declare `findByEmailIsNotNull()`. Assert the returned `uid` set equals `{"alice"}` after loading the fixture into a clean directory.

**Exercise 4.** Why would a fixture using `employeeCode` be rejected by OpenLDAP despite valid LDIF syntax?

**Answer:** The server may not know that attribute type yet, or the entry lacks an object class permitting it. Load the custom schema into `cn=config` via OpenLDAP's mechanism first, include `trainingAux`/`employeeCode` on the entry, and verify the schema.

**Exercise 5.** A test using a mock `LdapTemplate` verifies `bind(...)` was called. Has it proven `sn` is required by the schema?

**Answer:** No. Mocks do not enforce schema. Attempt to create an `inetOrgPerson` entry missing `sn` against a test directory with real schema and verify the server rejects it.

**Exercise 6.** One test modifies Alice and leaves data behind for the next test. Why is it hard to call this a deterministic fixture?

**Answer:** Test outcomes depend on execution order/parallelism and leftover state. Use a fresh directory, reset fixtures per run, or isolate write data and clean up only test-created entries.

## 15. Takeaways

- **Schema defines valid entries**, **LDIF defines initial data**, and the **test directory** enforces real LDAP rules that mocks cannot replace.
- With existing standard schemas, loading LDIF fixtures is usually enough; with custom attributes/object classes, **load the schema before data using it**.
- **Parent before child:** suffix/root (if absent) → parent OU → child entries. DNs and `objectClass` values must be valid.
- Keep fixtures **fixed, UTF-8, free of duplicate DNs**, with explicit purpose per entry—such as Alice having `mail` and Bob omitting it.
- Verify with `ldapsearch`, then test `LdapRepository`, `LdapTemplate`, ODM mapping, and schema constraints via assertions on entry sets.
- Isolate, reset, and manage the test directory lifecycle; **never use production** to seed data or run create/delete tests.
