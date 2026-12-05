# Building a Small DIT to Reproducibly Verify Bugs

In **Spring LDAP**, an entry search or update failure often involves multiple factors simultaneously: **DN**, search base, filter, schema, object classes, ACLs, TLS connection, selected server, and existing data. If you only retry against a real directory containing tens of thousands of entries, distinguishing Java code bugs from data or configuration bugs is very difficult.

An effective debugging method is to build a **small, isolated, deterministic DIT (Directory Information Tree)** and reproduce **one failure at a time**. That way, you know clearly which request was sent, which result code the server returned, and whether the entry actually changed. The goal is not to build a clone of all of production, but to create a **minimal reproducible example (MRE)** that can be re-run, measured, and shared safely.

This lesson belongs to the **Debugging** chapter of the **SPRING_LDAP** module, focusing on organizing test data, operating with the LDAP CLI and `LdapTemplate`, reading logs, and writing verifiable integration tests. The same principles apply to `LdapClient` and LDAP ODM when they share the same schema and directory.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain a DIT's structure in terms of base DN, OUs, entries, and RDNs.
2. Create a small, schema-valid **LDIF fixture** supporting verifiable Add/Search/Modify operations.
3. Distinguish **baseline valid data for verification** from **intentionally invalid data added per test**.
4. Reproduce schema errors, duplicate members, wrong search bases, and permission errors with controlled checks.
5. Record complete **preconditions – action – LDAP result code – post-state**.
6. Configure `LdapContextSource`, use `LdapTemplate`, and write JUnit integration tests against real data.
7. Keep tests repeatable and clean up safely without touching production directories.

## 2. What Is a DIT, and Why Keep It Small?

A **DIT** is the directory's tree of entries. Each entry has a **Distinguished Name (DN)**; a DN is composed of **Relative Distinguished Names (RDNs)** separated by commas in string representation.

In this example:

```text
dc=example,dc=org
├── ou=people
│   └── uid=an
└── ou=groups
    └── cn=editors
```

| Component | Full DN | Meaning |
|---|---|---|
| Base | `dc=example,dc=org` | Naming context used for the fixture |
| People OU | `ou=people,dc=example,dc=org` | Branch containing accounts |
| User | `uid=an,ou=people,dc=example,dc=org` | An entry of type `inetOrgPerson` |
| Groups OU | `ou=groups,dc=example,dc=org` | Branch containing groups |
| Group | `cn=editors,ou=groups,dc=example,dc=org` | An entry of type `groupOfNames` |

If Spring LDAP's `LdapContextSource` already configures `base = dc=example,dc=org`, the DN argument passed to `LdapTemplate` is normally **relative to the base**, e.g., `uid=an,ou=people`. Conversely, values of a group's `member` attribute typically store the user's **full DN**.

### Why Is This Structure Sufficient for Debugging?

The tree has the exact elements needed for testing:

- **One naming context** to verify base DN and proper DN concatenation.
- **Two OUs** to separate user branches from group branches.
- **One valid user** to test Search/Modify.
- **One valid group** to test `member` attributes and duplicate-value errors.
- **One failing entry created per test case** to inspect server responses without corrupting the baseline fixture.

Do not import an entire production directory, passwords, real groups, or personal data just to reproduce a schema bug. A small DIT lets you predict expected outcomes before running, avoiding noise from stale data.

## 3. Principles for Building a Verifiable MRE

A good test not only "makes the error happen again", but also proves **what caused the error**.

| Requirement | How to Implement |
|---|---|
| **Isolated** | Dedicated LDAP server/container/in-memory directory for testing, never production |
| **Minimal** | Keep only entries and attributes relevant to the hypothesis under test |
| **Schema-valid** | Seed baseline valid data first; enable schema validation when testing schema errors |
| **Deterministic** | Fixed UID in a resettable environment or unique UID per test |
| **One variable at a time** | Compare valid fixture and failing fixture differing in exactly one condition |
| **Observable** | Record operation ID, endpoint, DN, error code, and post-operation Search results |
| **Repeatable** | Re-seed initial state before every test case |
| **Safe cleanup** | Delete only entries created by the test, inside a designated test subtree |

Do not rely on standard JPA/JDBC rollback to "clean up LDAP data": LDAP does not automatically participate in SQL transactions. Even if using Spring LDAP compensating operations, the reverse operation can fail; **test fixtures must have dedicated verification and cleanup steps**.

### Testing Workflow Model

```mermaid
flowchart TD
    A["Isolated LDAP test server"] --> B["Seed valid LDIF"]
    B --> C["Verify initial state"]
    C --> D["Apply exactly one failing change"]
    D --> E["Collect LDAP result code + server logs"]
    E --> F["Search/lookup to read back state"]
    F --> G{"Does outcome match hypothesis?"}
    G -->|Yes| H["Save reproducible evidence bundle"]
    G -->|No| I["Check schema, ACL, endpoint, leftover data"]
    I --> C
    H --> J["Clean up test-specific entries / reset server"]
```

## 4. Preparing the Test LDAP Server

You can use an instance of **OpenLDAP**, **ApacheDS**, or **UnboundID In-Memory Directory Server**, depending on your stack. Each product differs in how it declares naming contexts, admin accounts, schemas, and logs. This lesson **assumes** you have set up a test instance meeting these conditions:

- The naming context supports `dc=example,dc=org` or allows creating this base entry.
- There is a test bind account with sufficient read/write permissions **within the fixture scope**.
- Standard schema includes `organizationalUnit`, `inetOrgPerson`, and `groupOfNames`.
- **Schema validation is enabled** if the goal is reproducing schema violations.
- An LDAP endpoint protected by **LDAPS** or **StartTLS** with certificates trusted by the client.
- Appropriate access to server logs; if testing solely with an in-memory LDAP server, identify the corresponding mechanism to inspect requests/results.

The `ldapadd`, `ldapmodify`, `ldapsearch`, and `ldapwhoami` commands below use common **OpenLDAP command-line tools** syntax. They are examples for machines with those tools installed, not code to run directly inside a Java program.

**Safety boundary:** run only against an approved test instance or dedicated naming context. Do not run recursive delete commands against your organization's base DN. Do not disable TLS certificate verification; if you encounter truststore errors, fix the trust configuration first.

### Testing Connectivity Before Seeding

```bash
ldapwhoami -x \
  -H "ldaps://ldap-test.example.org:636" \
  -D "cn=test-writer,ou=service-accounts,dc=example,dc=org" -W
```

`-W` prompts for the password interactively, avoiding placing passwords directly on the command line and in shell history. This command verifies binding, **not** schema or Search. If it fails, resolve connectivity/TLS/credentials before proceeding.

If the server only exposes `ldap://...:389` with StartTLS, pass the `-ZZ` flag per tool documentation and configure valid certificates. Never downgrade `ldaps://` to unencrypted `ldap://` as a "fix".

## 5. LDIF Fixture: Exactly One User and One Group

**LDIF (LDAP Data Interchange Format)** represents LDAP entries and changes in plain text. Create a test file named, for example, `seed-dit.ldif` with the following contents.

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: dcObject
objectClass: organization
dc: example
o: Example Test Directory

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Nguyen
sn: Nguyen
displayName: An Nguyen
mail: an@example.org

dn: cn=editors,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: editors
member: uid=an,ou=people,dc=example,dc=org
```

### Explaining Attribute Choices

- The base entry uses `dcObject` and `organization` to declare `dc` and `o` in a common combination. Exact definitions and whether a base entry can be added depend on server configuration.
- OUs use `organizationalUnit` with matching `ou`.
- The user uses `inetOrgPerson`, which inherits `organizationalPerson` and `person`; `cn` and `sn` are required from `person`. The `uid` attribute fits the example and serves as the RDN.
- The group uses `groupOfNames`, requiring `cn` and at least one `member` value in typical schemas; the `member` value is written using An's **full DN**.

Some directory products or organizational policies use custom schemas, permitting only specific OUs/object classes or disallowing base entry creation this way. In such cases, **adapt the fixture to the verified schema**, while preserving the principles of minimal entries and one failure at a time.

### Seeding an Empty Server

```bash
ldapadd -x \
  -H "ldaps://ldap-test.example.org:636" \
  -D "cn=test-writer,ou=service-accounts,dc=example,dc=org" -W \
  -f seed-dit.ldif
```

Parent entries must be created before child entries. This command fits when the naming context is empty and permissions allow creating the base. **If the base/OUs already exist**, do not re-run the entire file and mistake `entryAlreadyExists (68)` for an application bug; instead use a fixture tailored to the existing server or reset the test instance to a clean state.

### Verifying the Seed with Search

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap-test.example.org:636" \
  -D "cn=test-writer,ou=service-accounts,dc=example,dc=org" -W \
  -b "dc=example,dc=org" -s sub \
  "(objectClass=*)" dn objectClass uid cn sn member
```

A successful fixture must contain **5 entries**: the base, two OUs, one user, and one group. If the server returns more or fewer, explain the difference before using the dataset as a baseline. For the user, confirm `sn=Nguyen`; for the group, confirm `member` points to An's exact DN.

Inspect the two entries individually to reduce noise:

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap-test.example.org:636" \
  -D "cn=test-writer,ou=service-accounts,dc=example,dc=org" -W \
  -b "uid=an,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" objectClass uid cn sn

ldapsearch -LLL -x \
  -H "ldaps://ldap-test.example.org:636" \
  -D "cn=test-writer,ou=service-accounts,dc=example,dc=org" -W \
  -b "cn=editors,ou=groups,dc=example,dc=org" -s base \
  "(objectClass=*)" cn member
```

These commands query only the attributes under observation; they **do not prove all attributes are visible** if ACLs restrict read access.

## 6. Repro Case 1: Missing `sn` Attribute

Hypothesis: an Add `inetOrgPerson` operation is rejected because it lacks the mandatory `sn` attribute defined by parent object class `person`.

Create a separate file `bad-missing-sn.ldif` with **only one failing entry**, leaving the baseline `uid=an` untouched:

```ldif
dn: uid=an-bad,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an-bad
cn: An Bad
```

Run Add against the test server:

```bash
ldapadd -x \
  -H "ldaps://ldap-test.example.org:636" \
  -D "cn=test-writer,ou=service-accounts,dc=example,dc=org" -W \
  -f bad-missing-sn.ldif
```

On a server enforcing standard schema, the typical expectation is **`objectClassViolation (65)`** because `sn` is missing. Exact message wording varies by product.

**Critical verification step:** After Add is rejected, entry `uid=an-bad` **must not exist**. Read back by searching the OU:

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap-test.example.org:636" \
  -D "cn=test-writer,ou=service-accounts,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s one \
  "(uid=an-bad)" dn cn sn
```

Assuming ACLs allow viewing entries, the expected outcome for the failure case is **no entry matching the filter**. If Add unexpectedly succeeds, check whether schema enforcement is enabled on the server, which schema applies to the naming context, and whether the entry already existed; **do not jump to concluding that RFCs do not require `sn` on `person`**.

### Control Check

Create an identical entry but add:

```ldif
sn: Bad
```

When running the control check, use another UID or reset data to avoid duplicate DN errors. If the valid entry succeeds, this test pair provides strong evidence that **only the `sn` difference affected the outcome**.

| Control Variable | Valid Request | Failing Request |
|---|---|---|
| Parent DN | `ou=people,...` | Same OU |
| Object classes | `inetOrgPerson` and parent classes | Identical |
| `cn` | Present | Present |
| `sn` | Present | **Missing** |
| Expectation | Add succeeds | Rejected by schema |
| Post-state | Entry exists | Failing entry does not exist |

## 7. Repro Case 2: Adding an Already Existing `member` Value

Hypothesis: the application fails when adding a user to a group because the member DN is already in the group.

The fixture already contains:

```ldif
dn: cn=editors,ou=groups,dc=example,dc=org
objectClass: groupOfNames
cn: editors
member: uid=an,ou=people,dc=example,dc=org
```

Create `bad-duplicate-member.ldif`:

```ldif
dn: cn=editors,ou=groups,dc=example,dc=org
changetype: modify
add: member
member: uid=an,ou=people,dc=example,dc=org
```

Execute:

```bash
ldapmodify -x \
  -H "ldaps://ldap-test.example.org:636" \
  -D "cn=test-writer,ou=service-accounts,dc=example,dc=org" -W \
  -f bad-duplicate-member.ldif
```

With standard schema and permissions, the typical result is **`attributeOrValueExists (20)`**: the `member` value already exists. Re-read the group to verify membership was neither duplicated nor accidentally removed.

**Distinguishing causes:** if you receive `insufficientAccessRights (50)`, the current failure may be an ACL issue, lacking evidence to conclude duplicate membership. If you receive `noSuchObject (32)`, check the group DN and endpoint. Do not treat every Java exception as implying the exact same root cause.

### Why Is This Case Useful in Spring LDAP?

In a provisioning service, an operation like:

```java
ModificationItem addMember = new ModificationItem(
    DirContext.ADD_ATTRIBUTE,
    new BasicAttribute(
        "member", "uid=an,ou=people,dc=example,dc=org"));

ldapTemplate.modifyAttributes(groupDn,
        new ModificationItem[] { addMember });
```

can fail when retried after a timeout or when the operation was already processed earlier. Inspecting group state before retrying helps check whether the DN is already present; however, **read-then-write does not provide isolation by itself**, as another client can modify the group between the two operations. For workflows needing strong conflict protection, consider conditional updates if supported by the server/client.

## 8. Repro Case 3: Wrong Search Base and Search Scope

Hypothesis: a user lookup returns empty or reports entry not found because the **search base does not cover the target user**, not because data was never seeded.

### Case A: Right Base, Non-Matching Filter

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap-test.example.org:636" \
  -D "cn=test-writer,ou=service-accounts,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s one \
  "(uid=khong-ton-tai)" dn uid cn
```

The request can succeed with **0 matching entries**. This is **not synonymous** with the server reporting `noSuchObject`.

### Case B: Base Points to Groups, Which Contains No Users

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap-test.example.org:636" \
  -D "cn=test-writer,ou=service-accounts,dc=example,dc=org" -W \
  -b "ou=groups,dc=example,dc=org" -s sub \
  "(uid=an)" dn uid
```

The search runs inside the groups branch, so it does not return `uid=an,ou=people,...`. The tree has data, yet the search area is wrong.

### Case C: Base DN Does Not Exist

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap-test.example.org:636" \
  -D "cn=test-writer,ou=service-accounts,dc=example,dc=org" -W \
  -b "ou=not-found,dc=example,dc=org" -s base \
  "(objectClass=*)" dn
```

In a standard directory, a Search on a non-existent base entry can return **`noSuchObject (32)`**. Observe both the server response and the principal's permissions, because ACLs or policies can conceal entry existence.

### Three Outcomes to Distinguish

| Result | Meaning | How to Handle |
|---|---|---|
| Search succeeds, **0 entries** | Filter/scope does not match visible data | Inspect filter, search base, scope, ACLs |
| `noSuchObject (32)` | Target base/object does not exist or is unreachable per server | Inspect DN, base, routing, and permissions |
| Client/server filter error | Filter has invalid syntax or is rejected | Use builder/parameterization, check escaping |

Do not translate "no results" into "LDAP server failed" in your API when the request actually succeeded.

## 9. From LDIF Fixture to Spring LDAP

### 9.1. Configuring `LdapContextSource` Consistently with Tests

Spring Java configuration example using the same fixture base DN:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class TestDirectoryConfig {

    @Bean
    public LdapContextSource ldapContextSource(Environment env) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(env.getRequiredProperty("test.ldap.url"));
        source.setBase("dc=example,dc=org");
        source.setUserDn(env.getRequiredProperty("test.ldap.bind-dn"));
        source.setPassword(env.getRequiredProperty("test.ldap.bind-password"));
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource source) {
        return new LdapTemplate(source);
    }
}
```

Test configuration example:

```properties
test.ldap.url=ldaps://ldap-test.example.org:636
test.ldap.bind-dn=cn=test-writer,ou=service-accounts,dc=example,dc=org
# test.ldap.bind-password: supply via secret manager/environment variable
```

Do not commit real passwords into versioned files, do not use unencrypted `ldap://` for binds with real credentials, and do not disable hostname/certificate verification to bypass TLS errors.

**Common pitfall:** Once `source.setBase("dc=example,dc=org")` is set, calling `ldapTemplate.lookup("uid=an,ou=people,dc=example,dc=org")` can cause incorrect base combination. Use **relative** DNs in the template, such as `uid=an,ou=people`, and check how your provider handles `Name`/`String` in the version in use.

### 9.2. Searching with the Builder Instead of Manual Filter Concatenation

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public class PersonLookup {

    private final LdapTemplate ldapTemplate;

    public PersonLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCnByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .where("uid").is(uid);

        return ldapTemplate.search(
                query,
                (AttributesMapper<String>) attrs -> {
                    if (attrs.get("cn") == null) {
                        return null;
                    }
                    return (String) attrs.get("cn").get();
                });
    }
}
```

With the seeded fixture, `findCnByUid("an")` is expected to return one result `"An Nguyen"`. `findCnByUid("khong-ton-tai")` is expected to return an empty list, assuming search permissions allow.

Use `LdapQueryBuilder` to build conditions rather than concatenating filter strings from user input. Do not log filters containing personal information beyond what is strictly needed. When filters fail to match, also check schema, search scope, and ACLs.

### 9.3. Java Add of an Intentionally Schema-Invalid Entry

```java
import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class SchemaReproduction {

    private final LdapTemplate ldapTemplate;

    public SchemaReproduction(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void addPersonWithoutSurname(String uid) {
        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        Attributes attrs = new BasicAttributes(true);
        BasicAttribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");

        attrs.put(classes);
        attrs.put("uid", uid);
        attrs.put("cn", "Schema Bad");
        // Intentionally OMIT "sn" -> violates MUST of person.

        ldapTemplate.bind(relativeDn, null, attrs);
    }
}
```

From this, you can compare:

- **Both LDAP CLI and Java are rejected** → server/schema rules are likely the shared cause.
- **CLI succeeds while Java fails** → inspect the actual payload, base DN, principal, endpoint, filters/mapping, `Attributes` representation, and exception.
- **Java unexpectedly succeeds** → verify schema enforcement, whether you hit the right server, and whether test data truly differs from the baseline fixture.

Do not conclude "LDAP is broken" solely from a Java exception without knowing which request reached the server and the actual server state.

## 10. Writing Integration Tests with State Assertions

The goal of a test is not merely catching an exception. For a rejected Add failure, verify **the entry does not exist after the error**. For a duplicate-member Add error, verify **group data was not unexpectedly altered**.

Below is a JUnit 5 skeleton for the missing `sn` case; assume the Spring test context configures `LdapTemplate` against an **isolated, resettable directory with schema enforcement enabled**:

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQueryBuilder;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class DirectorySchemaIntegrationTest {

    @Autowired
    private LdapTemplate ldapTemplate;

    @Test
    void addWithoutSnIsRejectedAndEntryIsAbsent() {
        String uid = "schema-bad-test-001";
        SchemaReproduction reproduction =
                new SchemaReproduction(ldapTemplate);

        // Fixture must ensure this UID does not exist before the test.
        RuntimeException failure = assertThrows(
                RuntimeException.class,
                () -> reproduction.addPersonWithoutSurname(uid));

        assertNotNull(failure);

        List<String> matches = ldapTemplate.search(
                LdapQueryBuilder.query()
                        .base("ou=people")
                        .where("uid").is(uid),
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("uid").get());

        assertTrue(matches.isEmpty(),
                "Rejected entry must not appear on the server");
    }
}
```

**Points to refine before adding to a real test suite:**

- Create the fixture/reset the instance before each case, ensuring `schema-bad-test-001` does not already exist.
- Tests should verify **LDAP result code 65** from the response/server log or the verified exception class for the version in use, rather than asserting overly broad `RuntimeException`.
- Use search/lookup over an **independent connection** if you want to prove server state after the request; the same template can also read it, yet an independent connection rules out context or cache confusion.
- Do not use JDBC rollback or `@Transactional` on test methods as a way to clean up LDAP data.
- Clean up test entries if the test fails unexpectedly or the server accepts a malformed entry; delete only DNs within the permitted fixture scope.

### Testing Duplicate Group Members

Another test skeleton should:

1. Read the current `member` values of `cn=editors`.
2. Execute `ADD_ATTRIBUTE member=uid=an,ou=people,dc=example,dc=org`.
3. Capture the expected returned error (typically code 20).
4. Re-read the group.
5. Assert `member` values remain intact with no side effects.

Do not rely on display order of multi-valued attributes; compare **sets of values after appropriate normalization** and according to the schema's matching rule.

## 11. Reading LDAP Result Codes and Server Logs Properly

An MRE needs **evidence from both sides**:

- **Client:** request, DN, endpoint, timestamp, exception type, and LDAP result code if available.
- **Server:** operation, DN, error code, connection/operation ID, and specific cause (if log configuration permits).

### Quick Diagnostic Table

| LDAP Result Code | Typical Meaning | Scenario in Small DIT |
|---:|---|---|
| **0** | `success` | Valid seed, matching Search |
| **65** | `objectClassViolation` | Add `inetOrgPerson` missing `sn` |
| **20** | `attributeOrValueExists` | Re-adding the same `member` value |
| **32** | `noSuchObject` | Lookup/Search on a non-existent base entry |
| **68** | `entryAlreadyExists` | Re-seeding entries without resetting |
| **17** | `undefinedAttributeType` | Using custom attribute not defined in schema |
| **21** | `invalidAttributeSyntax` | Value violates attribute type syntax |
| **50** | `insufficientAccessRights` | Principal lacks Add/Modify permission |
| **49** | `invalidCredentials` | Invalid bind principal/password |
| **34** | `invalidDNSyntax` | Unparseable DN |
| **53** | `unwillingToPerform` | Server refuses due to local policy/state |

**There is no absolute one-to-one mapping:** the same request can violate multiple constraints, and different directory products prioritize error reporting differently. If a principal lacks permissions, the server may withhold schema details. Diagnose using **actual returned codes, server state, and request-matched logs**.

### Illustrative Log (Not a Standard Product Format)

```text
2026-11-27T10:20:15Z server=ldap-test
  conn=42 op=8 ADD dn="uid=an-bad,ou=people,dc=example,dc=org"
2026-11-27T10:20:15Z server=ldap-test
  conn=42 op=8 RESULT err=65
  detail="required attribute sn missing"
```

This is a **hypothetical** example. In OpenLDAP, 389 Directory Server, Active Directory, or managed directory services, log structure and detail capabilities differ. When investigating:

1. Identify the exact **server** receiving the request, not just the load balancer hostname.
2. Correlate **timestamp + server + connection ID + operation ID + DN**; op IDs may not be unique cluster-wide.
3. Read the error code and use detail text only if the actual logs provide it.
4. Compare the secret-scrubbed payload against the schema and pre-operation entry.
5. Record Search results after the failing request.
6. Turn off elevated debug logging when finished; never include bind passwords, `userPassword`, or real personal data in reports.

**If no Add/Modify log appears:** first check whether the client connected successfully, whether TLS/bind failed, whether the request reached the right server, and whether the logging level captures that operation. Do not rush to blame schema when the request never reached the server.

## 12. When Tests Fail to Reproduce a Production Bug

This happens very often. A small fixture may omit an important condition even when DNs and attributes look accurate.

| Why test differs from production... | How to check |
|---|---|
| Different schema enforcement | Compare schemas, object classes, attribute types, verify validation on test server |
| Different ACLs | Reproduce with a test principal having equivalent rights, not admin to mask errors |
| Different base DN or naming context | Log full DN, check `ContextSource.setBase` and endpoint |
| Different parent OU or group | Seed exact existence conditions and initial membership |
| Different search scope | Compare `BASE`, `ONELEVEL`, and `SUBTREE` |
| Different filter escaping | Use `LdapQueryBuilder` and inspect effective conditions |
| Different LDAP server version | Record product/version, schema, policies |
| Proxy/load balancer present | Identify the actual server receiving requests, avoid reading stale replicas |
| Leftover data from earlier runs | Reset fixture, use test-specific UIDs |
| Schema caching or replication lag | Read from the same writer endpoint; check sync status |
| Different pooling/TLS | Verify connection, bind identity, truststore, and connection policies |
| ODM emitting extra attributes | Compare actual request/LDIF, `@Entry`/`@Attribute` mappings, and null values |

The right way to expand an MRE is to **add one missing condition at a time** (for instance, add a group, switch principals, change search base), capturing observational evidence at each step. Do not import the entire production database or replay thousands of requests right away.

### "Gradual Reduction" Technique

Suppose a failure occurs when the application provisions a user with 30 attributes:

1. Create a fixture with only `objectClass`, `uid`, `cn`, and `sn`.
2. Confirm Add succeeds.
3. Add suspect groups of attributes incrementally.
4. When the error appears, split that group into smaller subsets.
5. Inspect the minimal failing attribute/combination and corresponding server logs.

Sometimes a bug occurs only when **two attributes interact** or an extra object class alters the `MUST`/`MAY` set. Therefore, do not stop the moment removing one attribute makes the error disappear; run a control check to confirm the hypothesis.

## 13. Shareable Team MRE Report Template

A good report needs enough information for teammates to reproduce it, while **containing no secrets or real data**.

| Field | Example |
|---|---|
| Case ID | `LDAP-MRE-003` |
| Goal | Confirm Add user missing `sn` is rejected by schema |
| Directory/server | LDAP test instance, product/version explicitly recorded |
| Base DN | `dc=example,dc=org` |
| Seed | 5 entries: base, 2 OUs, user, group |
| Principal | Role name `test-writer`, **without password** |
| Endpoint | LDAP test writer, verified TLS |
| Preconditions | `uid=an-bad` does not exist; schema validation enabled |
| Request | `Add uid=an-bad` with `inetOrgPerson` missing `sn` |
| Expectation | Typical result code is 65; entry does not exist |
| Observation | Actual error code, server logs, post-error Search result |
| Control measure | Add `sn` on another UID and test Add |
| Conclusion | `person` schema requires `sn` in the test environment |
| Cleanup | No test entries left outside the fixture |

Record **actual observed values** whenever they differ from expectations, and note why they were checked. A report saying "test succeeded" without error codes or read-back state is only a note, not evidence.

### Two States That Must Stay Separate

**Expectation:** "Add missing `sn` will be rejected."

**Observation:** "The test server returned code 65 for DN X at time Y; subsequent Search did not find entry X."

Never record an expectation as an empirical result without running the command. This is especially critical for incidents involving differing LDAP server versions, custom schemas, or ACLs.

## 14. Cleaning Up and Re-Running Safely

A fixture becomes untrustworthy if a failed run leaves unexpected entries behind. Prefer **tearing down and recreating the test instance/container** or deleting **only entries with the operation ID/test prefix** created by the test.

If cleaning up manually:

1. Read back the target DN and confirm it lies inside the test subtree.
2. Confirm the entry belongs to the test, not pre-existing data.
3. For child entries, check for group or entry dependencies.
4. Delete each test entry with appropriate privileges; read back to verify.
5. Re-seed the fixture to baseline state and compare DN lists.

Never use commands like recursively deleting the base DN just because it is convenient locally. Naming conventions for tests should be clear, e.g., `uid=mre-...` under `ou=people` in a dedicated instance. If using UUIDs to avoid collisions, log the actual UID in test logs for traceability.

### "Reset Verified" Checklist Before Running the Next Case

- Base, `ou=people`, `ou=groups`, `uid=an`, and `cn=editors` exist.
- User An has `cn` and `sn`.
- Group `editors` contains the exact expected `member` value.
- No `uid=an-bad` or extra test UIDs remain.
- No background asynchronous LDAP/replication jobs are mutating the fixture.
- The test targets the right URL, bind identity, and base DN.

**Only when the baseline matches** are results from the next case valid for comparison.

## 15. Hands-On Exercises

Build a 5-entry test DIT as in section 5 and complete the following tasks:

1. Seed the valid LDIF set, draw the DIT, and read back the user and group.
2. Create an `inetOrgPerson` entry missing `sn`, record the actual error code, and read back to prove the entry does not exist.
3. Re-add a DN already in the `editors` group's `member`, record the error code, and verify membership did not change.
4. Run a Search from `ou=groups` with filter `(uid=an)`; explain why An is not found even though the server works normally.
5. Change the search base to a non-existent DN; distinguish `noSuchObject` from a successful Search returning 0 entries.
6. Write a Spring LDAP service using `LdapQueryBuilder` to look up users by UID; check results for `an` and a non-existent UID.
7. Write an integration test using `LdapTemplate.bind` that triggers a missing `sn` error; add assertions checking LDAP state after the error.
8. Use server logs to correlate a request with its error code, stripping sensitive information before writing the report.
9. Reset the fixture, re-run all tests, and compare results between the two runs.
10. If a bug happens only in production, build a table of differences in schema, ACLs, endpoints, TLS, connection pooling, and data that need to be reproduced in test.

**Completion criteria:** valid seed LDIF exists, each failure intentionally alters a single condition, error codes and read-back results are recorded, tests are repeatable after reset, no production data is used, and root causes are not guessed from a single exception.

## 16. Common Misconceptions

**"An exception means I reproduced the exact bug."** Not enough. You must confirm **error type**, result code, request, server, and post-state. A TLS exception is still an exception, yet it does not prove a schema bug.

**"Search returning empty means the entry does not exist."** Not certain. Search base, scope, filter, ACLs, and replica lag can all keep an entry from appearing to the current principal/endpoint.

**"Using an admin account in tests mirrors production."** False when the real app uses a restricted service account. An admin test can hide ACL errors. Use a test principal with equivalent privileges in an isolated scope.

**"Fixture `ldapadd` error 68 means schema is wrong."** No. `entryAlreadyExists (68)` usually means the DN already exists; reset or avoid duplicate imports.

**"The closer the dataset is to production, the better."** Rich datasets help performance/system testing, but **root-cause debugging needs minimal fixtures**. Never copy real user data unnecessarily or without authorization.

**"One passing test run means the bug is definitely gone."** You need control checks, repeatability after reset, and verification that the real server, schema, and ACLs match the conditions where the bug occurred.

## 17. Takeaways

To debug Spring LDAP effectively, start with a **small, deterministic DIT**: one base DN, two OUs, one valid user, and one valid group. From that baseline, vary one condition at a time to reproduce each failure, then **cross-check client outcomes against server logs and read-back data**.

A reproduction is **verifiable** when it has clear preconditions, an exact request, an observed result code, post-operation state, a control check, and a safe reset/cleanup process. This discipline distinguishes schema, DN, filter, ACL, TLS, and connectivity issues before modifying `LdapTemplate`, `LdapClient`, or ODM code.

### References

- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): DIT, entries, DNs, object classes, and schemas.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): Add, Modify, Search, and LDAP result codes.
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN representation and escaping.
- [RFC 2798 — Definition of the inetOrgPerson LDAP Object Class](https://www.rfc-editor.org/rfc/rfc2798): definition of `inetOrgPerson`.
- [Spring LDAP — Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, `LdapTemplate`, queries, DNs, ODM, and testing.
- Documentation and logs for the **exact LDAP server/version of your test environment**: schema enforcement rules, naming context setup, ACLs, and logging configuration.
