# Creating an Entry with Object Classes and Required Attributes

In **Spring LDAP**, creating a new entry is not as simple as sending a DN and a few key-value pairs. The LDAP server validates the DN structure, the existence of the parent entry, write permissions, and especially the **schema**: which `objectClass` values the entry belongs to, which attributes are required, and which attributes are permitted. An entry missing `sn`, containing an undeclared attribute, or placed under a non-existent branch can be rejected by the server even when the Java code is syntactically valid.

The lesson **"Creating an Entry with Object Classes and Required Attributes"**, in the **Integrated Practice** chapter of **SPRING_LDAP**, walks learners through a complete exercise: preparing the LDAP directory and `ContextSource`, choosing `objectClass` values, constructing the DN, adding the entry with `LdapTemplate`, verifying via `lookup`/`search`, testing invalid-schema scenarios, and cleaning up test data. The same principles for DNs, filters, authentication, TLS, pooling, error handling, and safe testing also apply when using `LdapClient` or ODM.

## 1. Problem Statement, Expected Output, and Environment

**Context:** an employee management system needs to add user profiles to a test LDAP directory. Each profile has an identifier `uid`, surname `sn`, display name `cn`, and optionally `givenName` and `mail`. The system needs to create an `inetOrgPerson` entry under the `ou=people` branch.

Expected result:

```text
dc=example,dc=org
└── ou=people
    └── uid=an.nguyen
        ├── objectClass: top
        ├── objectClass: person
        ├── objectClass: organizationalPerson
        ├── objectClass: inetOrgPerson
        ├── uid: an.nguyen
        ├── cn: An Nguyễn
        ├── sn: Nguyễn
        ├── givenName: An
        └── mail: an.nguyen@example.org
```

**Prerequisites for practice:**

1. A **lab-only** LDAP server supporting the `inetOrgPerson` schema and the `dc=example,dc=org` base branch.
2. The parent entry `ou=people,dc=example,dc=org` already exists, and the service account has permission to add entries under this branch.
3. Compatible Java, Spring Framework, and Spring LDAP versions configured; the examples use `LdapTemplate` and APIs under `org.springframework.ldap.*`.
4. Connections use **LDAPS or StartTLS** with a proper truststore, certificate/hostname verification, and service credentials fetched from a secret store.
5. A test account with read permission for verification and, if needed, delete permission **only for fixtures created by this practice lab**.

The DNs, addresses, users, and passwords below are lab examples; never send write or delete commands directly to a production LDAP directory.

### Completion Criteria

| Requirement | Indicator of Success |
|---|---|
| Correct DN | Entry has DN `uid=an.nguyen,ou=people,dc=example,dc=org` |
| Correct classes | `objectClass` contains a class chain consistent with `inetOrgPerson` and the server schema |
| All required attributes | `cn` and `sn` have valid values |
| Consistent RDN identifier | `uid` value inside the entry matches the `uid=an.nguyen` RDN |
| Valid optional attributes | `givenName` and `mail` are stored if allowed by the schema |
| Independent verification | `lookup` by DN and `search` by `uid` return the exact entry |
| Controlled error handling | Missing `sn`, duplicate DN, insufficient permissions, and missing parent are classified |
| Safe lab cleanup | Only the test entry created by the lab is deleted after verifying its DN |

## 2. Understanding `objectClass` and `MUST`/`MAY` Attributes Before Creation

The LDAP schema defines entry types via `objectClass`. One class can **inherit** from another; required (`MUST`) and optional (`MAY`) attributes are determined from the selected class together with all parent classes. `inetOrgPerson` is a common structural object class for user profiles.

```mermaid
flowchart TD
    T["top (abstract)"] --> P["person (structural)"]
    P --> O["organizationalPerson (structural)"]
    O --> I["inetOrgPerson (structural)"]
    P --- C["MUST: cn, sn"]
    I --- M["Typical MAY: uid, givenName, mail"]
```

| `objectClass` | Inheritance / Role | What to Watch |
|---|---|---|
| `top` | Abstract root of the object class hierarchy | Usually declared on the entry |
| `person` | Structural class representing a person, inherits from `top` | **MUST:** `cn` and `sn` |
| `organizationalPerson` | Extends `person` for organizational info | Inherits all requirements from `person` |
| `inetOrgPerson` | Extends `organizationalPerson` with common user attributes | May declare `uid`, `givenName`, `mail` depending on server schema |

In this example, even though `inetOrgPerson` does not directly list `sn` in its own extension, the entry **must still include `sn`** because it inherits from `person`. Likewise, `cn` is mandatory. Here, `uid` is the identifying attribute chosen for the RDN; using `inetOrgPerson` alone does not make `uid` a `MUST` in the standard schema.

**Do not confuse three concepts:**

- **`objectClass`:** set of classes defining the entry's model and attributes.
- **Entry RDN:** relative name component, `uid=an.nguyen` in this lab. The `uid` value should match the entry name and server naming rules.
- **Base DN:** root suffix used by Spring LDAP to search and create entries, `dc=example,dc=org` here. When calling APIs with a relative DN, do not repeat the base DN.

Real-world schemas can be extended by an organization. For example, an auxiliary class may require extra custom attributes. Always **inspect the schema on the actual LDAP server** when working with other object classes or attributes instead of copying a generic `MUST`/`MAY` list across directories.

### Do Not Add Arbitrary Attributes

If you declare only `person` and try to add `mail` or `uid`, the LDAP server may reject the entry because those attributes are not permitted by the declared class combination. `inetOrgPerson` is selected to satisfy a model needing `uid`, `givenName`, and `mail`. Never add `extensibleObject` merely to bypass schema checks: it hides data-modeling mistakes and can widen the data surface unnecessarily.

## 3. Preparing the DN Tree and Write Permissions in the Test Environment

A new entry can only be added when **its parent entry already exists**. For the DN:

```text
uid=an.nguyen,ou=people,dc=example,dc=org
```

`ou=people,dc=example,dc=org` is the required parent. If it does not exist yet, the lab administrator should create the parent beforehand with appropriate privileges. Example LDIF for the parent:

```ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people
```

If the LDAP server already has `ou=people`, **do not recreate** this entry. Recreating it can trigger `entryAlreadyExists`, which must not be turned into an overwrite operation.

The application account needs `add` permission under `ou=people`, read permission to verify the entry, and delete permission if the lab cleans up afterward. Do not use a directory-wide administrator DN when operating on a single branch. LDAP permissions may depend on ACLs, entry type, attributes, and DN, and cannot be inferred merely from a successful bind.

### Standard LDIF Reference

Before writing Java code, look at the desired entry in LDIF form:

```ldif
dn: uid=an.nguyen,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyễn
sn: Nguyễn
givenName: An
mail: an.nguyen@example.org
```

Each `objectClass: ...` line is one value of the **same multi-valued attribute** `objectClass`. Do not overwrite them with four sequential `put("objectClass", ...)` calls on a single-valued attribute structure.

LDIF has specific rules for Unicode, binary data, and values starting with special characters. This example assumes the LDIF file is saved as valid UTF-8. Tools like `ldapadd`/`ldapsearch` can help verify manually in the lab, but they do not replace the Java exercise. When using them, let the tool prompt for the password interactively rather than placing secrets directly on the command line.

## 4. Configuring `LdapContextSource` and `LdapTemplate`

Spring LDAP uses `ContextSource` to create JNDI contexts. `LdapTemplate` takes a `ContextSource` and manages contexts automatically for most standard operations. Java Config example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryConfiguration {

    @Bean
    public LdapContextSource ldapContextSource(Environment environment) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(environment.getRequiredProperty("app.ldap.url"));
        source.setBase(environment.getRequiredProperty("app.ldap.base"));
        source.setUserDn(
                environment.getRequiredProperty("app.ldap.bind-dn"));
        source.setPassword(
                environment.getRequiredProperty("app.ldap.bind-password"));
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
```

Example application properties:

```properties
app.ldap.url=ldaps://directory-test.example.org:636
app.ldap.base=dc=example,dc=org
app.ldap.bind-dn=cn=entry-writer,ou=services,dc=example,dc=org
# app.ldap.bind-password is provided via secret manager or environment.
```

**Security note:** hostnames, DNs, and credentials are examples only. Always verify the LDAP server's certificate, hostname, and trust chain; never disable TLS validation to make an example work. Never put secrets in Git, logs, or exception responses. If using pooling for service operations, keep the bind identity fixed and manage context lifecycles properly; user authentication with personal passwords is a separate flow.

In this example, `source.setBase("dc=example,dc=org")` means DNs passed to `LdapTemplate.bind()` are normally **relative** to that base. The value will be `uid=an.nguyen,ou=people`, not the full DN ending in `dc=example,dc=org`.

## 5. Safely Building the DN, Populating Attributes, and Calling `bind()`

The solution should have a service class that accepts validated data, uses `LdapNameBuilder` to construct the DN, and creates `Attributes` with the appropriate object classes. The Java example below uses a Java record and Spring LDAP:

```java
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class PersonEntryService {
    private final LdapTemplate ldapTemplate;

    public PersonEntryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public record NewPerson(
            String uid, String cn, String sn,
            String givenName, String mail) {}

    public Name createPerson(NewPerson person) {
        if (person == null) {
            throw new IllegalArgumentException("Missing entry information");
        }

        // uid rule chosen for this lab; not a general LDAP syntax rule.
        if (person.uid() == null
                || !person.uid().matches("[a-z][a-z0-9._-]{2,63}")) {
            throw new IllegalArgumentException("Invalid uid");
        }
        if (person.cn() == null || person.cn().isBlank()
                || person.sn() == null || person.sn().isBlank()) {
            throw new IllegalArgumentException("Missing cn or sn");
        }

        // DN relative to dc=example,dc=org in ContextSource.
        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", person.uid())
                .build();

        Attributes attrs = new BasicAttributes(true);
        Attribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attrs.put(classes);

        // MUST attributes inherited from person.
        attrs.put("cn", person.cn());
        attrs.put("sn", person.sn());

        // RDN uses uid and the inetOrgPerson schema allows this attribute.
        attrs.put("uid", person.uid());

        if (person.givenName() != null
                && !person.givenName().isBlank()) {
            attrs.put("givenName", person.givenName());
        }
        if (person.mail() != null && !person.mail().isBlank()) {
            attrs.put("mail", person.mail());
        }

        ldapTemplate.bind(relativeDn, null, attrs);
        return relativeDn;
    }
}
```

Line-by-line explanation:

- `LdapNameBuilder` handles LDAP name syntax and separates the **RDN** cleanly. Never construct DNs by concatenating unescaped input strings; in this example the `uid` format is also constrained by lab policy.
- `new BasicAttributes(true)` creates an attribute set with case-insensitive attribute names, matching LDAP attribute naming semantics.
- `BasicAttribute("objectClass")` holds multiple values because `objectClass` is multi-valued; each `classes.add(...)` adds another class to the same attribute.
- `cn` and `sn` are set explicitly because `person` requires them; `uid` is set to match the RDN. `givenName` and `mail` are optional in this example model.
- `ldapTemplate.bind(relativeDn, null, attrs)` instructs the LDAP server to **add a new entry**; the object argument is `null` because we pass JNDI `Attributes` directly rather than binding a serialized Java object.
- If the DN already exists, `bind` will fail; do not catch the error and silently overwrite the existing entry.

Production applications typically include a DTO layer, organizational policy validation, `uid` uniqueness checks, and audit logging. **No "check-then-create" step guarantees freedom from race conditions** when two requests try to create the same DN concurrently; the LDAP add on the server remains authoritative, and duplicate-DN errors must be handled explicitly.

### Calling the Service

```java
PersonEntryService.NewPerson user =
        new PersonEntryService.NewPerson(
                "an.nguyen",
                "An Nguyễn",
                "Nguyễn",
                "An",
                "an.nguyen@example.org");

Name createdDn = personEntryService.createPerson(user);
// createdDn: uid=an.nguyen,ou=people
```

Once the operation succeeds, if `ContextSource` has base DN `dc=example,dc=org`, the entry's full DN will be `uid=an.nguyen,ou=people,dc=example,dc=org`. Do not retain a `DirContext` in a singleton field; let `LdapTemplate` acquire and close contexts at the proper time.

## 6. Reading Back the Entry and Verifying Classes and Attributes

Do not treat "Java did not throw an exception" as the sole proof. Read the entry back from LDAP and inspect what the server actually stored. Separate verification helps uncover mapping bugs, wrong DNs, or server-side normalization of values.

### Direct Lookup by DN

```java
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;

public boolean hasMandatoryAttributes(Name relativeDn) {
    return ldapTemplate.lookup(
            relativeDn,
            (AttributesMapper<Boolean>) attrs -> {
                Attribute objectClasses = attrs.get("objectClass");
                Attribute cn = attrs.get("cn");
                Attribute sn = attrs.get("sn");
                Attribute uid = attrs.get("uid");

                return objectClasses != null
                        && objectClasses.contains("inetOrgPerson")
                        && cn != null && cn.size() > 0
                        && sn != null && sn.size() > 0
                        && uid != null && uid.size() > 0;
            });
}
```

The snippet above illustrates the verification method, which can live on the service or in a verification helper taking `LdapTemplate`. Attributes like `objectClass` are usually matched case-insensitively by schema, though `Attribute.contains` may depend on the client's object representation; in strict test suites, iterate over each value and compare class names case-insensitively.

To verify the exact values sent, do not stop at `size() > 0`. Compare `uid`, `cn`, `sn`, and `mail` against the fixture expectations, and check whether the server normalized or altered them via plugins or policies.

### Searching for the Entry by Filter

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.query.LdapQuery;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery q = query()
        .base("ou=people")
        .where("uid").is("an.nguyen");

List<String> commonNames = ldapTemplate.search(
        q,
        (AttributesMapper<String>) attrs ->
                (String) attrs.get("cn").get()
);
```

With this fixture, the expected result is **one** `cn` with the value `An Nguyễn`. Never rely on result ordering if multiple entries match a filter. `LdapQueryBuilder` escapes filter values; when input comes from a user, never concatenate it manually into `"(uid=" + input + ")"`.

**Distinction:** `lookup` inspects one specific DN. `search` locates entries by filter and scope; a successful search returning multiple entries may indicate data violating the application's "unique uid" assumption.

## 7. What Happens When Required Attributes Are Missing or Invalid?

The LDAP server checks the schema before accepting an entry. In the lab, test variations using a **separate, unused** `uid` for each test case rather than modifying the valid baseline entry:

| Test Case | Change from Valid Entry | Expectation |
|---|---|---|
| Missing `sn` | Omit `attrs.put("sn", ...)` | Rejected when the server enforces the `person` schema |
| Missing `cn` | Omit `cn` | Rejected due to missing required attribute |
| Missing `objectClass` | Do not declare classes | Server cannot determine a valid schema for the entry |
| Only `person` declared | Still add `uid`, `mail` | May be rejected because attributes are not allowed by the declared class |
| Unknown attribute name | `unknownAttribute` not in schema | Rejected if server does not recognize the attribute type |
| Invalid value syntax | Data violates attribute syntax | Server may report a syntax or constraint error |
| Duplicate DN | Create the same `uid` under the same parent | Rejected with `entryAlreadyExists` |
| Missing parent | Create under non-existent `ou=missing` | Rejected because parent entry is not found |
| Insufficient ACL | Use a read-only account | Add operation rejected; no privilege escalation |
| Invalid naming DN | RDN violates server schema/naming rules | May be rejected by naming constraints |

Errors vary by server and schema configuration; do not claim every LDAP server throws the exact same **Java exception class**. When examining logs/protocol traces, use the following LDAP result codes as guidance:

| LDAP Result Code | Name | Common Interpretation |
|---|---|---|
| `17` | `undefinedAttributeType` | Attribute name is not recognized by the schema |
| `19` | `constraintViolation` | Attribute or schema constraint violated |
| `21` | `invalidAttributeSyntax` | Value does not match syntax |
| `32` | `noSuchObject` | Parent entry or referenced object does not exist |
| `50` | `insufficientAccessRights` | Bind DN lacks sufficient permissions |
| `64` | `namingViolation` | DN or naming violates rules |
| `65` | `objectClassViolation` | Missing MUST attribute or invalid class/attribute combination |
| `68` | `entryAlreadyExists` | Entry at target DN already exists |

These codes are diagnostic guides; actual codes depend on the failure and server. In Spring LDAP, JNDI exceptions may be translated into Spring exceptions. Record the **root cause**, LDAP result code if available, masked target DN, and operation type; never log passwords or entire entries.

### Sequence for Diagnosing `objectClassViolation`

1. Verify the entry has `objectClass` and a structural class supported by the server schema.
2. List all `MUST` attributes from the chosen class **and all parent classes**, not just the leaf class.
3. Verify that `cn` and `sn` values are actually present in `Attributes` when `bind()` is called.
4. Cross-check optional attributes against `MAY` of the allowed classes or auxiliary classes.
5. Verify the DN, RDN, and any server-specific naming constraints.
6. After fixing the data, retry with a **new lab DN** or clean up failed entries properly; never alter production data "to make the test pass".

## 8. Integration Testing and Safe Fixture Cleanup

Unit tests can verify helper methods that build `Attributes` and `LdapName`, but only **integration tests against an LDAP server with a real schema** prove the server accepts the object classes, MUST/MAY attributes, and ACLs. A positive test should create an entry, read it back, and delete only the entry that the test itself created.

The JUnit 5 example below is a skeleton running in a test context with `PersonEntryService` and `LdapTemplate` configured to point at the **lab** LDAP server:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.UUID;
import javax.naming.Name;
import javax.naming.directory.Attribute;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

class PersonEntryIntegrationTest {
    private PersonEntryService service; // Injected via test context.
    private LdapTemplate ldapTemplate;   // Same test LDAP server.

    @Test
    void createsPersonWithRequiredAttributes() {
        String uid = "it-" + UUID.randomUUID().toString()
                .substring(0, 8);

        Name created = null;
        try {
            created = service.createPerson(
                    new PersonEntryService.NewPerson(
                            uid, "An Nguyễn", "Nguyễn",
                            "An", "an.nguyen@example.org"));

            assertNotNull(created);

            Boolean valid = ldapTemplate.lookup(created,
                    (AttributesMapper<Boolean>) attrs -> {
                        Attribute cn = attrs.get("cn");
                        Attribute sn = attrs.get("sn");
                        Attribute id = attrs.get("uid");
                        return cn != null && sn != null && id != null
                                && "An Nguyễn".equals(cn.get())
                                && "Nguyễn".equals(sn.get())
                                && uid.equals(id.get());
                    });
            assertTrue(valid);
        } finally {
            // Delete only the DN successfully created by the test.
            if (created != null) {
                ldapTemplate.unbind(created);
            }
        }
    }
}
```

In a real project, declare the test runner and inject both dependencies using the appropriate Spring test mechanism. Test context wiring is intentionally omitted above because projects differ in setup. If a timeout occurs **after the server has added the entry but before the client receives confirmation**, `created` may remain unassigned even though the entry exists. Therefore, use unique test UIDs, check server state, and maintain a cleanup process for leftover lab data. Never delete entries automatically based on a user-supplied username.

### Negative Test with Missing `sn`

Build an `Attributes` instance like the example, but **omit** `attrs.put("sn", ...)`; use a dedicated test UID. On a server enforcing schema properly, `ldapTemplate.bind(...)` must be rejected. In the test, assert the exception type or result code actually returned by your **lab LDAP server**—for example, result code `65` `objectClassViolation`. If the server still accepts the entry, inspect its schema mode or schema-enforcement settings before concluding that `sn` is optional.

Also test missing `cn`, missing `ou=people`, duplicate DN, an account without add permission, and attributes not in the schema. Each test needs an isolated fixture, distinct DN names, and controlled cleanup.

## 9. Common Design Mistakes in Add Operations

### 9.1. Confusing Relative DNs and Absolute DNs

If `ContextSource` is configured with base `dc=example,dc=org` and code passes the full DN `uid=an.nguyen,ou=people,dc=example,dc=org` as if it were relative, the application may target the wrong location or duplicate the base depending on the API. Standardize the convention: application code works with **relative DNs** against the base managed by the context source.

### 9.2. Overlooking Inherited `MUST` Attributes

A developer sees the leaf class is `inetOrgPerson` and sets only `uid`, `mail`, and `givenName`. Yet `person` is an ancestor class, so `cn` and `sn` remain mandatory. Trace the inheritance chain and aggregate all `MUST` attributes before creating an entry.

### 9.3. Using `modifyAttributes` Instead of Add

`bind()`/LDAP add creates an entry. `modifyAttributes()` updates an **existing entry** and will not create missing parents or new entries. Avoid uncontrolled "try modify, fall back to add" logic because it can mask permission or schema errors and introduce races under concurrent requests.

### 9.4. Constructing DNs or Filters via String Concatenation

Values with commas, plus signs, backslashes, or leading/trailing spaces need proper DN escaping. `LdapNameBuilder` for DNs and `LdapQueryBuilder` for filters serve two distinct syntaxes. Never share the same escape function for both.

### 9.5. Over-relying on Client-Side Validation

Client validation prevents obvious mistakes but does not replace the LDAP server's schema. Checking "uid does not exist" before adding also does not eliminate race conditions: two requests can both read "not found" and both attempt to add. The server is authoritative for add operations; handle duplicate errors intentionally.

### 9.6. Retrying Writes Without Knowing Whether the Server Processed Them

When a socket drops or the client times out after sending an LDAP add, the server may have already created the entry while the response was lost. Never retry blindly. Open a fresh valid context to inspect the DN and attributes before deciding whether to retry or report an indeterminate state.

### 9.7. Pooling the Wrong Authentication Identity

If using a pool to add entries via a fixed service account, every reused context must retain the exact service DN and least-privilege permissions. Never place dynamic per-request user-bind contexts into a shared pool; doing so can cause writes to execute under another user's permissions. On error, the template must release the context; avoid retaining wrappers after `close()`.

## 10. Extension Exercises and Self-Assessment Table

Once you successfully create the standard entry, practice across three levels:

**Level A — schema compliance:** create another `inetOrgPerson` with a new `uid`, different `cn`/`sn`, and omit `mail` to confirm it is optional. Then omit `sn` on another lab DN to observe the schema violation.

**Level B — special data:** choose a `cn` containing a comma or Unicode characters, such as `Trần, Minh Anh`; build the DN with the builder and read the value back. If you want `uid` to contain characters outside the illustrative policy, update validation per fixture policy rather than **concatenating DNs manually**. Test searching for a `uid` containing `*` to confirm the equality filter does not expand into a wildcard.

**Level C — errors and security:** try binding with a read-only account, adding an entry under a non-existent parent, creating a duplicate DN, and restarting the lab LDAP server mid-operation to evaluate the indeterminate state. Verify logs contain no secrets, TLS is checked, and fixtures are cleaned up safely.

| Self-Assessment Question | Expected Answer |
|---|---|
| Why does adding `inetOrgPerson` require `cn` and `sn`? | Because they are `MUST` attributes inherited from `person` |
| Is `uid` a `MUST` of `inetOrgPerson`? | Not in the standard schema; this lab uses it as the RDN identifier |
| Why must `ou=people` exist before adding a user? | LDAP does not automatically create parent entries |
| Why use `BasicAttribute("objectClass")` with multiple `add()` calls? | `objectClass` is a multi-valued attribute |
| What does `bind(relativeDn, null, attrs)` do? | Instructs the LDAP server to create an entry at the relative DN |
| Why run both `lookup` and `search` after adding? | Verifies the DN, stored values, and filter searchability |
| When encountering `objectClassViolation`, what do you check first? | Classes, inherited `MUST` attributes, permitted attributes, and naming |
| Why shouldn't you auto-retry an add after a timeout? | The server may have already created the entry while the response was lost |
| Why not use an admin DN for the lab? | Principle of least privilege and blast-radius reduction |

**Conclusion:** creating a compliant LDAP entry starts from the **schema**, identifying the structural class and inherited `MUST` attributes, building a **well-formed DN**, sending valid `Attributes`, and letting the **LDAP server** enforce permissions and constraints. Spring LDAP provides `LdapNameBuilder` and `LdapTemplate.bind()` to express the client side cleanly, while server-side verification and negative tests prove the solution behaves safely.

### References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Spring LDAP Javadoc — LdapTemplate](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html)
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512)
- [RFC 4517 — LDAP Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517)
- [RFC 2798 — Definition of inetOrgPerson Object Class](https://www.rfc-editor.org/rfc/rfc2798)
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514)
