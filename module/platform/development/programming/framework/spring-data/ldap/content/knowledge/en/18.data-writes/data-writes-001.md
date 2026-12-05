# Creating an Entry Using `bind` of `LdapTemplate`

In **Spring Data LDAP**, an entry is a data object residing in the LDAP directory tree (*Directory Information Tree*, DIT). To add users, groups, or organizational units, an application must specify the **Distinguished Name (DN)** of the new entry and provide attributes conforming to the LDAP schema. `LdapTemplate` from **Spring LDAP** provides the `bind(...)` method to perform entry creation directly; this is the foundational write mechanism alongside operating through Spring Data LDAP repositories.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish `LdapTemplate.bind(...)` for **creating an entry** from the LDAP **Bind** operation for authenticating a connection.
- Determine the DN of a new entry, the DN of its parent entry, and their relationship with the `base` of `ContextSource`.
- Declare `objectClass`, required attributes, and build valid `Attributes` before writing.
- Use two approaches to create an entry: `LdapTemplate.bind(Name, Object, Attributes)` and `LdapTemplate.bind(DirContextOperations)`.
- Verify an entry after creation, recognize common errors, and design safe data-write tests.

## 2. What Does `bind` Mean in the Context of Data Creation?

The term **bind** appears in LDAP in two easily confused contexts:

| Context | Purpose | Example |
| --- | --- | --- |
| LDAP **Bind operation** on the protocol | Authenticate or establish an identity for a connection session to the directory. | Connecting with a service account that has write permissions. |
| `LdapTemplate.bind(...)` in Spring LDAP | Create and attach a **new entry** at a DN in the directory; via JNDI, this corresponds to adding an LDAP entry. | Creating `uid=alice,ou=people,dc=example,dc=com`. |

`LdapTemplate.bind(...)` is **not** a call to verify a user's login password. It creates an entry with the attributes passed in. A connection must still be established and authenticated by `ContextSource` before the server allows writing.

An entry creation operation consists of four components:

1. **DN:** uniquely identifies the entry's location in the LDAP tree.
2. **Parent entry:** the parent branch of the new DN must exist, unless the operation itself is creating the appropriate root entry for the directory.
3. **`objectClass`:** specifies the schema classes that the entry conforms to.
4. **Attributes:** contain the values required by the schema, the RDN, and the application.

For example, to add Alice under the `ou=people` branch:

```text
dc=com
└── dc=example
    └── ou=people                (parent entry must exist)
        └── uid=alice            (new entry)
```

The full DN will be `uid=alice,ou=people,dc=example,dc=com`. The RDN is `uid=alice`; the order of the DN components must not be arbitrarily swapped.

## 3. Preparing the Directory and `LdapTemplate`

Assume the directory already contains the entries `dc=example,dc=com` and `ou=people,dc=example,dc=com`. The Spring Boot application uses Spring LDAP/Spring Data LDAP, has an `LdapTemplate` bean, and has an account granted permission to **add entries** under the `ou=people` branch.

Example configuration for a learning environment:

```yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldap://127.0.0.1:1389}
    base: dc=example,dc=com
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

The values `LDAP_BIND_DN` and `LDAP_BIND_PASSWORD` are credentials of the **service account**, not attributes of the entry being created. The URL above is only an address for a directory running in a test environment. In production deployments, use TLS (`ldaps://` or StartTLS depending on server configuration), certificate validation, and secure secret management.

**Important rule about base:** with `spring.ldap.base = dc=example,dc=com`, names passed to the standard LDAP methods of `LdapTemplate` are **DNs relative to the base**. To create the full entry:

```text
uid=alice,ou=people,dc=example,dc=com
```

we construct the relative name:

```text
uid=alice,ou=people
```

Do not append `dc=example,dc=com` again to the relative name when passing it to an `LdapTemplate` configured with that base, as this can duplicate the path. If the application does not configure a base or sets up `ContextSource` differently, you must review the name format expected by the API and the actual environment.

## 4. Creating an Entry with `bind(Name, Object, Attributes)`

This approach clearly expresses the two primary inputs: **entry name** and **attribute set**. The code below creates a user following the `inetOrgPerson` schema.

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class PersonDirectoryWriter {

    private final LdapTemplate ldapTemplate;

    public PersonDirectoryWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Name createPerson(String uid, String fullName, String surname) {
        if (uid == null || uid.isBlank()
                || fullName == null || fullName.isBlank()
                || surname == null || surname.isBlank()) {
            throw new IllegalArgumentException(
                    "uid, fullName, and surname must not be blank");
        }

        // Name relative to spring.ldap.base = dc=example,dc=com.
        Name relativeDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("uid", uid)
                .build();

        // true: attribute ID names are case-insensitive.
        BasicAttributes attributes = new BasicAttributes(true);

        BasicAttribute objectClasses = new BasicAttribute("objectClass");
        objectClasses.add("top");
        objectClasses.add("person");
        objectClasses.add("organizationalPerson");
        objectClasses.add("inetOrgPerson");
        attributes.put(objectClasses);

        attributes.put("uid", uid);
        attributes.put("cn", fullName);
        attributes.put("sn", surname);

        // obj = null: write only the directory entry and attributes.
        ldapTemplate.bind(relativeDn, null, attributes);

        return relativeDn;
    }
}
```

Invocation:

```java
Name createdDn = personDirectoryWriter.createPerson(
        "alice", "Alice Nguyen", "Nguyen");

System.out.println(createdDn);
// uid=alice,ou=people  (relative to the configured base)
```

When executed successfully, the directory contains an entry equivalent to the following LDIF:

```ldif
dn: uid=alice,ou=people,dc=example,dc=com
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
```

The LDIF above describes the **expected** data; operational attributes such as creation timestamp, creator, or server-generated IDs vary depending on the directory and configuration.

### Why are `objectClass`, `cn`, and `sn` required?

`objectClass` binds the entry to schema rules. In this example, `inetOrgPerson` extends the ancestor classes `organizationalPerson`, `person`, and `top`. The `person` class requires attributes such as `cn` and `sn`; `uid` is used here as the RDN and is also an attribute of the entry. If a required attribute is omitted or an attribute not permitted by the schema is used, the server may reject the operation for a schema violation.

Each directory's schema and configuration may have specific requirements, such as additional structural classes, naming rules, passwords, or write-permission policies. You cannot conclude that an entry is valid simply because the Java code compiles.

### Why use `LdapNameBuilder`?

DNs have their own escaping syntax. If `uid` or `cn` is used as an RDN value and contains special characters such as commas, plus signs, or backslashes, direct string concatenation easily produces an invalid DN. For example:

```text
cn=Doe\, Jane,ou=people,dc=example,dc=com
```

In this DN, `Doe, Jane` is **one** `cn` value, not two RDNs. Using a builder to specify the **attribute type** and **value** handles escaping according to LDAP name syntax; the application must still validate business constraints on the value's content and length. Escaping a DN and escaping an LDAP search filter are two separate tasks.

## 5. Alternative Approach: `DirContextAdapter` and `bind(context)`

Spring LDAP also provides `DirContextAdapter` (which implements `DirContextOperations`) to construct an entry by setting attributes individually. This approach aligns closely with code flows that later use `lookupContext()` and `modifyAttributes()` to update the entry.

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class PersonContextWriter {

    private final LdapTemplate ldapTemplate;

    public PersonContextWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void createPerson(String uid, String fullName, String surname) {
        Name relativeDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("uid", uid)
                .build();

        DirContextAdapter context = new DirContextAdapter(relativeDn);
        context.setAttributeValues("objectClass", new String[] {
                "top", "person", "organizationalPerson", "inetOrgPerson"
        });
        context.setAttributeValue("uid", uid);
        context.setAttributeValue("cn", fullName);
        context.setAttributeValue("sn", surname);

        ldapTemplate.bind(context);
    }
}
```

Both approaches aim to **create a new entry** at a specified DN. Choose `Attributes` when you want to construct a JNDI attribute set directly; choose `DirContextAdapter` when the application already uses Spring's LDAP context model. There is no need to call both approaches for the same DN.

> Note: `bind` is an **insert** operation, not an *upsert*. Calling `bind` again for a DN that already has an entry typically causes the server to return an *entry already exists* error. To change attributes of an existing entry, use an appropriate update operation such as `modifyAttributes(...)`; to change the DN, use a rename or move operation instead of creating a duplicate.

## 6. Verifying the Result After `bind`

After writing, you can read the entry back with `LdapTemplate.lookup(...)` to confirm it appears with the expected attributes. Example using `AttributesMapper`:

```java
import javax.naming.Name;
import org.springframework.ldap.core.AttributesMapper;

Name relativeDn = personDirectoryWriter.createPerson(
        "alice", "Alice Nguyen", "Nguyen");

String actualName = ldapTemplate.lookup(
        relativeDn,
        (AttributesMapper<String>) attrs ->
                attrs.get("cn").get().toString()
);

System.out.println(actualName); // Alice Nguyen
```

`lookup` reads by **DN**, unlike queries that filter by attribute. When verifying multiple attributes, the mapper can extract `uid`, `cn`, `sn`, and `objectClass` into a DTO. Make sure to check that `get(...)` does not return `null` if an attribute might be omitted or modified by the server.

If reading from a replica rather than the server that received the write, synchronization lag may occur depending on the system. For integration tests, read from a consistent directory configuration and verify the actual data rather than inferring success solely because `bind` did not throw an exception.

## 7. Conditions and Errors When Creating an Entry

| Scenario | Common Symptom | Resolution |
| --- | --- | --- |
| Entry already exists at the same DN | LDAP result code `68` (*entryAlreadyExists*). | Choose a different DN or use an update flow; do not overwrite by default. |
| Parent entry does not exist yet | LDAP result code `32` (*noSuchObject*). | Create the parent entry chain in order, verify base and DN. |
| Missing required attribute or invalid `objectClass` | LDAP result code `65` (*objectClassViolation*) or other schema error. | Check against the actual schema and add the right `objectClass`/attributes. |
| Connection account lacks write permission | LDAP result code `50` (*insufficientAccessRights*). | Check ACLs, DN location, and service account permissions. |
| Malformed DN syntax or duplicated base | LDAP result code `34` (*invalidDNSyntax*) or parent not found. | Use a DN builder and verify how `ContextSource` handles the base. |
| Connection failure, TLS, or certificate error | Communication, TLS handshake, or authentication error. | Check URL, trust store, credentials, and directory status. |

`LdapTemplate` translates JNDI exceptions into Spring LDAP's unchecked exception hierarchy. Error-handling code should distinguish between **duplicate DN**, **missing parent**, **schema error**, **insufficient permissions**, and **infrastructure issues** to return appropriate messages. Avoid catching all exceptions and generically reporting that the user already exists.

In workflows where requests may be retried, creation operations must be designed for *retry* scenarios: a prior call might have added the entry successfully while the response was lost. Checking for existence before creating can be helpful for surfacing errors early, but it **does not eliminate race conditions** between the check and the write. The directory remains the authority enforcing DN uniqueness at the time of `bind`.

## 8. `LdapTemplate.bind` or Spring Data LDAP Repository?

Both levels of abstraction can coexist in the same application:

| Approach | Characteristics | Suitable When |
| --- | --- | --- |
| `LdapTemplate.bind(Name, null, Attributes)` | Manually manages DN and LDAP attribute pairs. | Exact control over the LDAP payload is needed when adding an entry. |
| `LdapTemplate.bind(DirContextOperations)` | Creates an LDAP context and sets attributes via Spring LDAP API. | Already using `DirContextAdapter` to manipulate entries. |
| Spring Data LDAP repository with `@Entry`, `@Id`, `@Attribute` entities | Maps entries to Java objects and operates via repositories. | Most domain-driven applications needing Java-model CRUD. |

For example, a repository can map `uid`, `cn`, `sn`, and the DN to a `PersonEntry`; at a lower level, `LdapTemplate.bind` requires the code to explicitly build `Attributes`. Whichever approach is chosen, the **LDAP schema, DN, write permissions, and base** remain server-enforced constraints.

## 9. Writing Safely to the Directory

- **Least privilege:** the service account should only have add/read/modify permissions within required branches; clearly separate permissions for end users.
- **Secure connections:** use TLS and verify certificates, especially when transmitting credentials or sensitive attributes.
- **Do not hardcode passwords in source code:** use environment variables or a secret manager suitable for the runtime environment.
- **Validate data before writing:** check required fields, formats, and business rules; a builder only handles DN syntax and does not enforce all schema rules.
- **Do not concatenate DNs/filters directly from external input:** use `LdapNameBuilder` for DNs; when querying by attributes, use a query/filter builder with proper escaping.
- **Limit scope of impact:** do not allow external input to arbitrarily determine `base`, target `ou`, or `objectClass` if the business rule only permits creating users under a fixed branch.
- **Log necessary data and messages:** log the DN or correlation ID for troubleshooting, while avoiding logging passwords, secrets, and unnecessary sensitive attributes.

A single `bind` call writes **one entry**. Creating multiple entries concurrently or adding a parent and child across multiple calls does not automatically have an atomic transaction across them. If a data creation workflow involves multiple steps, the application needs appropriate coordination and error-handling mechanisms.

## 10. Integration Testing with the Directory

Testing `bind` realistically requires a dedicated test directory with the same schema and parent tree as the target environment. A unit test that only mocks `LdapTemplate` does not prove that the created entry is valid on the server.

Example integration test using JUnit 5 in a Spring Boot application configured to connect to a test LDAP server:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.UUID;
import javax.naming.Name;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

@SpringBootTest
class PersonDirectoryWriterIT {

    @Autowired PersonDirectoryWriter writer;
    @Autowired LdapTemplate ldapTemplate;

    @Test
    void createsEntryAndReadsBackAttributes() {
        String uid = "test-" + UUID.randomUUID();
        Name dn = writer.createPerson(uid, "Test User", "User");

        try {
            String actualUid = ldapTemplate.lookup(
                    dn,
                    (AttributesMapper<String>) attrs ->
                            attrs.get("uid").get().toString()
            );
            assertEquals(uid, actualUid);
        } finally {
            // Only delete the newly created test entry in the dedicated test directory.
            ldapTemplate.unbind(dn);
        }
    }
}
```

Prerequisites: the test directory contains `dc=example,dc=com` and the corresponding `ou=people`, connection details are valid, the schema allows `inetOrgPerson`, and the test account has add/read/delete permissions. To test insufficient permissions or a missing parent, use separate appropriate fixtures and accounts to avoid impacting data outside the test scope.

Additional scenarios to verify: creating a valid entry; duplicate DN; missing required attribute; RDN value containing characters that require escaping; non-existent parent DN; rejected write permission. Inspecting `objectClass` and DN directly from the directory helps catch discrepancies between expected and actual data.

## 11. Practice Exercises

**Exercise 1.** An application has `spring.ldap.base = dc=example,dc=com`. To create the entry `uid=linh,ou=people,dc=example,dc=com`, which DN should be passed to `LdapTemplate.bind` with a `ContextSource` configured with that base?

**Answer:** `uid=linh,ou=people`. This is the name relative to the base; the branch `ou=people,dc=example,dc=com` must already exist.

**Exercise 2.** You create an entry with `objectClass=inetOrgPerson` but only pass `uid` and `cn`. Why might the operation be rejected?

**Answer:** `sn` is missing, which is a required attribute inherited from the `person` class. All required attributes according to the directory schema must be provided.

**Exercise 3.** Will calling `ldapTemplate.bind(relativeDn, null, attributes)` twice with the same DN create two separate records?

**Answer:** No. LDAP does not allow two entries to exist at the same DN in a tree. The subsequent creation attempt will typically be rejected with *entryAlreadyExists*; `bind` is not an update operation.

**Exercise 4.** When an application needs to store a user whose RDN contains a comma, why should you not use `"cn=" + inputName + ",ou=people"`?

**Answer:** A comma in the value could be interpreted as an RDN separator. Use `LdapNameBuilder` to construct the name from the attribute type and value, and validate business constraints on the input.

## 12. Key Takeaways

- `LdapTemplate.bind(...)` is used to **create a new entry**, distinct from an LDAP Bind used to authenticate a connection session.
- A new entry requires a properly positioned DN, an existing parent, valid `objectClass` values, and all required schema attributes.
- When `spring.ldap.base` is configured, construct DNs **relative to the base** for the corresponding `LdapTemplate` calls.
- You can write using `Attributes` or `DirContextAdapter`; both remain subject to schema validation and write permissions enforced by the directory.
- Duplicate DN creation does not overwrite; use dedicated update/rename operations for existing entries.
- Verify results with `lookup`, test against a real directory, and protect credentials and connection settings.
