# Binding an Entry with DirContextAdapter in Spring LDAP

## 1. The Problem: Creating a New User Entry

An account management application needs to add a new employee profile to the LDAP directory so other services can search by `uid`, read `cn`, `mail`, and look up group information. With **Spring LDAP**, one way to create an entry is to prepare a `DirContextAdapter` object with a **valid DN and attributes**, then call `LdapTemplate.bind(...)`.

For example, the goal is to create the entry:

~~~ldif
dn: uid=training-01,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: training-01
cn: Training User
sn: User
mail: training-01@example.org
~~~

This requires **adding a nonexistent entry** under the `ou=people,dc=example,dc=org` branch, not modifying an existing entry.

### Two Meanings of the Word "bind" to Distinguish

In the LDAP ecosystem, the word **bind** has two easily confused contexts:

| Context | Purpose | Example |
| --- | --- | --- |
| **LDAP Bind (authentication)** | Proving identity with credentials, establishing an authenticated connection state | Simple bind with DN + password; `ContextSource.getContext(principal, credentials)` |
| **JNDI/Spring LDAP `bind` (entry creation)** | Registering/adding a new entry at the chosen DN, semantically corresponding to LDAP **Add** | `LdapTemplate.bind(context)` |

Therefore, **calling `LdapTemplate.bind(context)` is not an operation that checks a user's login password**. It is a directory write operation and requires the connected service account to **have permission to create entries**. If a user needs to log in, the application must handle LDAP Bind/authentication through a separate workflow, such as the `authenticate` API or the appropriate Spring Security LDAP integration.

This lesson belongs to the **Binding and Creating Entries** chapter of the **Spring LDAP** module. The focus is creating entries with `DirContextAdapter`, connecting concepts of DNs, schemas, object classes, `LdapTemplate` operations, TLS, access permissions, and safe testing.

**After this lesson, you will be able to:**

- Build a DN for a new entry using `LdapNameBuilder` and understand the difference between a full DN and a relative DN.
- Initialize `DirContextAdapter` and populate `objectClass` and required/optional attributes.
- Call `LdapTemplate.bind(context)` and verify the created entry.
- Distinguish **Add**, **Modify**, **Modify DN**, and **LDAP Bind authentication** operations.
- Diagnose duplicate DN, missing parent, schema, ACL, TLS, and timeout errors.
- Test against a dedicated LDAP directory without affecting production data.

## 2. DNs and Directory Structure Determine Where Entries Are Created

Consider a sample LDAP tree:

~~~text
dc=example,dc=org
|
+-- ou=people
|   |
|   +-- uid=alice
|   +-- ou=engineering
|       |
|       +-- uid=bob
|
+-- ou=groups
|   |
|   +-- cn=developers
|
+-- ou=system
    |
    +-- cn=directory-reader
    +-- cn=directory-editor
~~~

DN of the new entry to create:

~~~text
uid=training-01,ou=people,dc=example,dc=org
~~~

In this DN:

- `uid=training-01` is the **RDN** identifying the entry within its parent OU.
- `ou=people` is the immediate parent entry, which must **exist** before creating child entries.
- `dc=example,dc=org` is the suffix of the data region in this example.

**LDAP Add does not automatically create parent OUs.** If `ou=people` does not exist yet or the account cannot create entries there, the user-creation command may be rejected.

### 2.1. Full DN vs. Relative DN in Spring LDAP

Suppose `LdapContextSource` is configured with a base:

~~~text
ContextSource base: dc=example,dc=org
~~~

Then DNs passed to many `LdapTemplate` methods are **relative** to that base:

~~~text
DN in Java:          uid=training-01,ou=people
DN on LDAP server:   uid=training-01,ou=people,dc=example,dc=org
~~~

Do not append `dc=example,dc=org` again to the DN in Java if it is already configured on the ContextSource, as mixing relative and full DNs easily leads to the wrong location.

### 2.2. Building DNs with LdapNameBuilder

**Do not** construct a DN by concatenating an untrusted UID:

~~~java
// Avoid when uid comes from an API/form:
String dn = "uid=" + uid + ",ou=people";
~~~

If the UID contains commas, plus signs, equals signs, or other special characters, the DN string may be interpreted differently from what was intended.

**Instead, use:**

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "training-01")
        .build();
~~~

`LdapNameBuilder` builds a structured DN and handles RDN escaping. However, escaping **does not replace** business validation: you still need to enforce length limits, allowed characters per organizational policy, and UID validity. DN escaping also differs from **LDAP filter** escaping used in `LdapQueryBuilder`.

## 3. Schema: `objectClass` and Attributes Must Be Valid

The **LDAP schema** defines object class types, allowed attributes, and syntax/value-count constraints. You cannot arbitrarily add an entry with only `uid` while omitting required attributes.

For a typical `inetOrgPerson` user entry:

| Attribute | Example | Role |
| --- | --- | --- |
| `objectClass` | `top`, `person`, `organizationalPerson`, `inetOrgPerson` | Defines entry structure and valid attribute groups |
| `cn` | `Training User` | Common Name; `person` requires `cn` |
| `sn` | `User` | Surname; `person` requires `sn` |
| `uid` | `training-01` | Identifier in the example, also used in the RDN |
| `mail` | `training-01@example.org` | Email; typically optional |
| `telephoneNumber` | `+84 28 1111 2222` | Telephone; can be multi-valued per schema |
| `description` | `training` | Optional description, can have multiple values |

The common inheritance chain of `inetOrgPerson` is:

~~~text
top
  |
person
  |
organizationalPerson
  |
inetOrgPerson
~~~

For an LDAP server conforming to the corresponding standard schema, `cn` and `sn` are **MUST** attributes required by parent object classes; `mail` and many other attributes are **MAY**. Extended schemas or system-specific policies may add extra requirements, so check against your target LDAP server configuration.

### 3.1. Object Class Is a Multi-Valued Attribute

In Java, set `objectClass` with a list of values rather than creating multiple arbitrary attributes with the same ID:

~~~java
context.setAttributeValues("objectClass", new String[] {
        "top",
        "person",
        "organizationalPerson",
        "inetOrgPerson"
});
~~~

**Do not set `objectClass` as a single comma-separated string** like:

~~~java
// Wrong semantics: a single String, not 4 objectClass values.
context.setAttributeValue(
        "objectClass",
        "top,person,organizationalPerson,inetOrgPerson"
);
~~~

Some LDAP servers can infer parent object classes when only the subclass is passed, but the example deliberately declares the full inheritance chain for clarity and to avoid relying on server-specific assumptions.

### 3.2. The RDN Attribute Must Be Consistent

If the DN starts with `uid=training-01`, the added entry must include the corresponding identifying data according to the server's naming/schema rules. Do not create DN `uid=training-01,...` while setting `uid=somebody-else`.

Some servers verify consistency between the value in the RDN and the entry's attribute; mismatches can cause naming or schema errors. In the example code, the same UID variable is used to build both the DN and the `uid` attribute.

### 3.3. Credentials Are Not the Same as a User Profile

An `inetOrgPerson` entry with `cn`, `sn`, and `uid` **is not necessarily able to log in**. Authentication capability also depends on credential attributes, password policies, account status, and server configuration.

Do not store plaintext passwords yourself or pick a hashing algorithm arbitrarily just because `userPassword` exists. Initial password provisioning, forced resets, policies, and authentication are separate security workflows and should use official infrastructure mechanisms.

## 4. What Is DirContextAdapter and Why Does It Fit Entry Creation?

In Spring LDAP:

- `DirContextOperations` is a convenient interface for accessing and manipulating entry attributes.
- `DirContextAdapter` is the standard implementation capable of holding a DN along with entry attributes.
- `LdapTemplate` uses `ContextSource` to send operations to the LDAP server.

For **creating an entry**, you can instantiate a new adapter:

~~~java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextAdapter;

DirContextAdapter context = new DirContextAdapter(relativeDn);

context.setAttributeValues("objectClass", new String[] {
        "top", "person", "organizationalPerson", "inetOrgPerson"
});
context.setAttributeValue("uid", "training-01");
context.setAttributeValue("cn", "Training User");
context.setAttributeValue("sn", "User");
context.setAttributeValue("mail", "training-01@example.org");
~~~

At this point, the adapter **is only a Java-side object**. It has not yet caused the LDAP server to create an entry.

You must next call:

~~~java
ldapTemplate.bind(context);
~~~

**Naming note:** `bind(context)` in Spring LDAP is used to **add an entry**. Do not interpret this call as authenticating new credentials for the connection.

### 4.1. Difference Between a New Adapter and an Adapter Read from the Server

| Case | How to obtain the adapter | Appropriate LDAP operation |
| --- | --- | --- |
| Create a new entry | `new DirContextAdapter(dn)` and set all attributes | `LdapTemplate.bind(context)` |
| Read an existing entry | `LdapTemplate.lookupContext(dn)` | Read/map |
| Modify an existing entry | `lookupContext(dn)`, update attributes on the adapter | `LdapTemplate.modifyAttributes(context)` |
| Change DN/RDN | Specify old DN and new DN | `LdapTemplate.rename(oldDn, newDn)` |
| Delete an entry | Specify target DN and business conditions | `LdapTemplate.unbind(dn)` |

A new adapter created for adding an entry **holds no snapshot of current server state**. Therefore, do not treat it as proof that the entry already exists or assume `getModificationItems()` is appropriate for updating an entry. Distinguishing Add from Modify helps prevent accidental overwrites or sending the wrong operation type.

## 5. Complete Example: Creating a User with DirContextAdapter

### 5.1. Configuring ContextSource and LdapTemplate

Example using Spring Framework Java Config and environment variables:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryConfiguration {

    @Bean
    public LdapContextSource ldapContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String password) {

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
# application.yml — illustrative values only
app:
  ldap:
    url: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    bind-dn: ${LDAP_BIND_DN}
    bind-password: ${LDAP_BIND_PASSWORD}
~~~

These `app.ldap.*` properties are configuration **defined by the example application**. With Spring Boot and the appropriate starter dependency, you can replace them with standard properties such as `spring.ldap.urls`, `spring.ldap.base`, `spring.ldap.username`, and `spring.ldap.password`. Do not create duplicate infrastructure beans without knowing which bean is injected into your repository.

The bind account in this configuration needs permission to create entries **only in the approved OU**. Passwords must never be committed to Git or logged. LDAPS connections must verify certificates and hostnames.

### 5.2. DTO for Input Data

A Java 17 `record` can represent the input for user creation:

~~~java
public record NewDirectoryPerson(
        String uid,
        String commonName,
        String surname,
        String email
) {
}
~~~

In this example, `uid`, `commonName`, and `surname` are required fields. `email` is optional. For older Java projects, you can replace the record with a DTO/POJO class and corresponding getters.

### 5.3. Entry-Creation Repository

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Repository;

@Repository
public class DirectoryPersonRepository {
    private final LdapTemplate ldapTemplate;

    public DirectoryPersonRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Name create(NewDirectoryPerson person) {
        String uid = required(person.uid(), "uid");
        String cn = required(person.commonName(), "commonName");
        String sn = required(person.surname(), "surname");

        // DN relative to ContextSource.base = dc=example,dc=org.
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        DirContextAdapter context = new DirContextAdapter(dn);

        context.setAttributeValues("objectClass", new String[] {
                "top",
                "person",
                "organizationalPerson",
                "inetOrgPerson"
        });
        context.setAttributeValue("uid", uid);
        context.setAttributeValue("cn", cn);
        context.setAttributeValue("sn", sn);

        if (person.email() != null && !person.email().isBlank()) {
            context.setAttributeValue("mail", person.email());
        }

        // Send LDAP Add via Spring LDAP.
        ldapTemplate.bind(context);
        return dn;
    }

    private static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    field + " must not be blank");
        }
        return value;
    }
}
~~~

Calling from a service:

~~~java
Name dn = repository.create(
        new NewDirectoryPerson(
                "training-01",
                "Training User",
                "User",
                "training-01@example.org"
        )
);
~~~

These illustrative snippets must be placed in a project with the Spring LDAP dependencies, bean configuration, and a compatible test LDAP directory. In a real system, you should also include domain validation, caller authorization checks, length limits, and business error handling workflows.

### 5.4. Analysis of Key Points

1. **DN is built first:** `LdapNameBuilder` handles RDN escaping for `uid`.
2. **Adapter is bound to the DN:** `new DirContextAdapter(dn)` specifies where the entry will be created.
3. **Object classes are fully declared:** helps the server validate entry structure.
4. **Required attributes are set:** `cn`, `sn`, plus `uid` for naming.
5. **Email is optional:** do not insert a blank value just to "fill the field".
6. **Only `bind` sends the creation operation:** previous setters only update the Java adapter object.

**Important:** the `create` method returns the DN used to request entry creation, but the outcome is only guaranteed per the API and server contract when **no exception is thrown**. When the connection drops after sending the request, you must verify the entry's state before asserting failure or retrying.

## 6. Creating Multi-Valued Attributes with the Adapter

Many entries have attributes containing **multiple values**, such as `telephoneNumber` or `description`. The adapter provides `setAttributeValues`:

~~~java
DirContextAdapter context = new DirContextAdapter(dn);

context.setAttributeValues("objectClass", new String[] {
        "top", "person", "organizationalPerson", "inetOrgPerson"
});
context.setAttributeValue("uid", "training-02");
context.setAttributeValue("cn", "Training Two");
context.setAttributeValue("sn", "Two");

context.setAttributeValues("telephoneNumber", new String[] {
        "+84 28 1111 2222",
        "+84 28 3333 4444"
});

context.setAttributeValues("description", new String[] {
        "training",
        "engineering"
});

ldapTemplate.bind(context);
~~~

In this snippet, `dn` must point to `uid=training-02,ou=people` (relative DN), constructed beforehand with `LdapNameBuilder`. Do not reuse `training-01`'s DN because creating a second entry with the same DN will fail.

### 6.1. Do Not Confuse a Comma-Separated String with Multiple Values

**Wrong semantics:**

~~~java
context.setAttributeValue(
        "telephoneNumber",
        "+84 28 1111 2222, +84 28 3333 4444"
);
~~~

This is **one single string**, not two LDAP values. If the schema allows multiple values, use `setAttributeValues(...)` or the appropriate value-adding API.

### 6.2. Order of Multi-Valued Attributes Is Not Business Order

Multi-valued LDAP attributes normally have no guaranteed order at the application level. When reading back two phone numbers, do not assume the first number is the "primary" one. If business logic distinguishes primary/secondary numbers, use a separate data model or attribute indicating priority.

### 6.3. SINGLE-VALUE Schema Constraints Still Apply

Some attribute types are marked `SINGLE-VALUE` in the schema. Passing two values to such an attribute may cause the LDAP server to reject the Add, even though the Java code built the adapter without error. Do not assume `setAttributeValues` bypasses the schema.

## 7. Distinguishing `bind` (Create), `modify`, and `rename`

Some application bugs stem from using the **wrong LDAP operation** even when the Java code is syntactically valid.

| Situation | Spring LDAP API to consider | Protocol meaning |
| --- | --- | --- |
| DN does not exist yet, need to create entry | `LdapTemplate.bind(context)` | LDAP Add |
| DN already exists, only changing mail or phone | `LdapTemplate.modifyAttributes(...)` | LDAP Modify |
| Changing RDN `uid=old` to `uid=new` | `LdapTemplate.rename(oldDn, newDn)` | LDAP Modify DN |
| Deleting an entry permitted for removal | `LdapTemplate.unbind(dn)` | LDAP Delete |
| Authenticating a user by password | `ContextSource.getContext(principal, credentials)` or authentication mechanism | LDAP Bind (authentication) |

### 7.1. Do Not Use `bind` to "Overwrite If Already Exists"

`LdapTemplate.bind(context)` is not an **upsert**. If an entry with the corresponding DN already exists, the server usually returns LDAP result code **68 — `entryAlreadyExists`**. The application must decide explicitly:

- Return a business conflict error.
- Check whether the existing entry already matches the requested state (when implementing an idempotent operation).
- Switch to a separate **update** workflow only after verifying identity/intent, rather than overwriting someone else's data automatically.

**Do not** catch every "already exists" error and blindly call `modifyAttributes`. The risk is overwriting an existing entry at the same DN created by another request or user.

### 7.2. A New Adapter Differs from One Returned by lookupContext

**Creating new:**

~~~java
DirContextAdapter newEntry = new DirContextAdapter(newDn);
newEntry.setAttributeValues("objectClass", objectClasses);
// ... set all required attributes ...
ldapTemplate.bind(newEntry);
~~~

**Modifying an existing entry:**

~~~java
DirContextOperations existing =
        ldapTemplate.lookupContext(existingDn);

existing.setAttributeValue("mail", "new-mail@example.org");
ldapTemplate.modifyAttributes(existing);
~~~

The second workflow uses data read from the server as the baseline so the adapter can track changes. It does not create a new entry. **Do not turn an empty adapter into an update tool without reading the required state**, as doing so can omit or corrupt existing data.

## 8. Relationship to LdapTemplate.bind Overloads Accepting Attributes

Spring LDAP also allows creating entries using `bind(...)` overloads that take a DN and `Attributes` depending on the API used. For example, given an existing DN and JNDI attributes:

~~~java
import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

Attributes attributes = new BasicAttributes(true);

BasicAttribute classes = new BasicAttribute("objectClass");
classes.add("top");
classes.add("person");
classes.add("organizationalPerson");
classes.add("inetOrgPerson");

attributes.put(classes);
attributes.put("uid", "training-03");
attributes.put("cn", "Training Three");
attributes.put("sn", "Three");

ldapTemplate.bind(dn, null, attributes);
~~~

This snippet assumes `dn` is a **relative** DN already built for `training-03`. `new BasicAttributes(true)` configures JNDI's `Attributes` object to treat attribute names case-insensitively inside the Java data structure.

Compared to the manual API:

~~~java
DirContextAdapter context = new DirContextAdapter(dn);
context.setAttributeValues("objectClass", new String[] {
        "top", "person", "organizationalPerson", "inetOrgPerson"
});
context.setAttributeValue("uid", "training-03");
context.setAttributeValue("cn", "Training Three");
context.setAttributeValue("sn", "Three");

ldapTemplate.bind(context);
~~~

**DirContextAdapter** keeps entry creation code closer to working with an object holding a DN and attributes; the `Attributes` approach works directly with JNDI data. Both approaches still require a valid schema, ACLs, and DN. Do not send **both commands** for the same DN when you only want to create one entry.

## 9. Cross-Checking LDAP Add with LDIF and ldapadd

A simple LDIF file used to **add** an entry might contain:

~~~ldif
dn: uid=training-01,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: training-01
cn: Training User
sn: User
mail: training-01@example.org
~~~

Save it as `training-01.ldif` in a test environment. If the `ldapadd` tool is installed and you have access to the test directory:

~~~bash
ldapadd -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-editor,ou=system,dc=example,dc=org" -W \
  -f training-01.ldif
~~~

Some environments use `ldapmodify` with LDIF containing `changetype: add`, but this example uses `ldapadd` for plain entry LDIF to distinguish creation from Modify.

Meaning:

- `-H`: LDAP URL over TLS.
- `-D`: bind account with permission to add entries.
- `-W`: interactive password prompt, avoiding passing the password directly on the command line.
- `-f`: LDIF file containing the new entry.

**Do not run `ldapadd` if Spring LDAP has already created the same DN.** You will encounter a duplicate-DN error, not because the two methods have different schemas.

### 9.1. Verifying with ldapsearch

After successful creation:

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-reader,ou=system,dc=example,dc=org" -W \
  -b "uid=training-01,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" dn objectClass uid cn sn mail
~~~

This command looks up **the exact entry at the DN** using `-s base`, without scanning the entire subtree. If the reader account lacks permission to view certain attributes, the returned set may be incomplete even though the entry was created.

### 9.2. Comparing Spring LDAP Code and LDIF

| LDIF file | Adapter code | Meaning |
| --- | --- | --- |
| `dn: uid=training-01,...` | `new DirContextAdapter(dn)` | Entry creation target |
| Multiple `objectClass:` lines | `setAttributeValues("objectClass", ...)` | Object class values |
| `uid: training-01` | `setAttributeValue("uid", uid)` | UID value |
| `cn:`, `sn:` | Two `setAttributeValue(...)` calls | Required attributes |
| `ldapadd ...` | `ldapTemplate.bind(context)` | Sends creation operation to server |

## 10. Verifying State After Creation with LdapTemplate.lookup

After adding an entry, the application can perform a lookup to verify:

~~~java
import javax.naming.Name;
import javax.naming.directory.Attribute;

import org.springframework.ldap.core.AttributesMapper;

String createdUid = ldapTemplate.lookup(
        dn,
        (AttributesMapper<String>) attributes -> {
            Attribute uid = attributes.get("uid");
            return uid == null ? null : String.valueOf(uid.get());
        }
);
~~~

This snippet assumes `ldapTemplate` exists and `dn` has been created. With sample data, the expected result is `training-01` if the reader account is allowed to view `uid`.

**Distinction:** `lookup` failing to return `mail` could happen because `mail` was not stored, because the query did not request the attribute, or because ACLs hide the data. Do not assume the creation failed merely because one attribute is not visible.

### 10.1. Verifying Multiple Attributes

A reliable test should check:

1. Is the full DN in the exact expected location?
2. Does `objectClass` contain the required values?
3. Does `uid` match the RDN?
4. Are `cn` and `sn` accurate?
5. Are optional attributes preserved in the expected form?
6. Do multi-valued attributes contain the complete **set of values**, regardless of order?

With `AttributesMapper`, you can use `Attribute.getAll()` and close the `NamingEnumeration` to read all values. Do not rely solely on `get()` when checking multi-valued sets.

## 11. Common Errors When Binding to Create an Entry

| LDAP result | Common name | Root causes to check |
| --- | --- | --- |
| **68** | `entryAlreadyExists` | DN already has an entry; cannot Add at the same DN |
| **32** | `noSuchObject` | Parent/base DN does not exist or is inaccessible |
| **65** | `objectClassViolation` | Missing `MUST`, disallowed attribute, or invalid object class |
| **17** | `undefinedAttributeType` | Attribute name is not defined in the schema |
| **21** | `invalidAttributeSyntax` | Value does not match the attribute type's syntax |
| **19** | `constraintViolation` | Value count or other constraint violation |
| **34** | `invalidDNSyntax` | DN is syntactically invalid |
| **50** | `insufficientAccessRights` | Bind account lacks permission to create entries in the target OU |
| **53** | `unwillingToPerform` | Server refuses per policy |
| Bind/TLS/timeout error | Varies by provider/server | Broken credentials, certificate, or connection |

These are common error codes; an LDAP server may return other messages or codes depending on policy. Spring LDAP translates many JNDI exceptions into framework exceptions for the application to handle, but **do not catch every error and interpret it as "entry already exists"**.

### 11.1. Missing Parent DN

If the parent `ou=people,dc=example,dc=org` does not exist yet, creating `uid=training-01,...` will fail. Do not automatically create batches of OU branches inside business code just to paper over a configuration mistake; creating OUs is an administrative operation with its own permissions and process.

### 11.2. Schema Disallows an Attribute

For example, adding `departmentCode` to `inetOrgPerson` when the schema does not define it will be rejected. If the enterprise needs extended attributes, follow an approved schema/object class governance process rather than trying to bypass server checks by switching Java APIs.

### 11.3. Duplicate DN and Concurrent Creation Races

Two requests arriving at the same time may both observe "does not exist" and both attempt to create the same DN. The server's LDAP Add will decide which request succeeds; the other will usually get `entryAlreadyExists`. Therefore, a lookup before Add **does not replace** duplicate-error handling and does not make "check then create" atomic.

### 11.4. Connection Drops After Sending Add

If the client sends an Add request and loses connection before receiving a response, you cannot assume the server did not create the entry. **Read back the state by DN** before retrying. If the entry already exists, check whether its data matches the request; do not overwrite or delete the entry without verifying who owns the operation.

## 12. Security When Creating Entries

Creating a new entry is a **write** operation with lasting effects in the directory. A secure design requires more than a properly escaped DN.

### 12.1. Controlling Service Account Permissions

- **Reader identity:** only has permission to search/read necessary attributes.
- **Editor identity:** only permitted to create entries in **approved OUs** and with valid attributes.
- **Admin identity:** never used as the default application account solely for creating users.

**`getReadWriteContext()` does not grant write permissions on its own.** If the bind account lacks ACLs to create entries, the LDAP server must reject the Add.

If using two `ContextSource`s and two `LdapTemplate`s for reader/editor, give the beans clear names and inject them accurately with `@Qualifier`. Never allow a read-only repository to accidentally hold administrative credentials.

### 12.2. Allow Only Approved Attribute Sets

Do not let an HTTP client send an arbitrary `attributeName → value` map and call `setAttributeValue(name, value)` for everything. That could allow writing `userPassword`, `objectClass`, group/permission attributes, or administrative fields unintended by business logic.

Instead, use a DTO with approved fields and populate the adapter via an **explicit allowlist**. Every field must be validated for type, format, length, and caller permissions.

### 12.3. TLS and Secrets

- Use **LDAPS** with verified certificates/hostnames, or **StartTLS** executed properly before sending credentials.
- `ldap://` does not enable StartTLS automatically.
- Never disable certificate verification to bypass handshake errors.
- Store service account passwords in a secure secret store; never write passwords to logs or exercise files.
- Minimize logging DNs containing personal information and never log all attributes of an entry.

### 12.4. Pooling Does Not Bypass ACLs

Pooling can reuse contexts to reduce connection/TLS overhead, but **does not** guarantee a valid Add result or grant extra permissions. Inspect bind state and context lifecycle, especially when the application uses multiple service identities or StartTLS. When using `LdapTemplate`, the template manages contexts for normal operations; if acquiring a `DirContext` directly, close resources according to the contract.

## 13. Unit and Integration Testing for Creation Operations

Testing entry creation requires two layers:

1. **Unit tests:** verify DTO/validation and attributes built on the adapter are right; can run without an LDAP server.
2. **Integration tests:** send LDAP Add to a **real test server**, verifying schema, ACLs, DNs, TLS, error codes, and reading back results.

A test that only mocks `LdapTemplate.bind(...)` **does not prove** that a real LDAP server permits the Add.

### 13.1. Checking the Adapter Before Bind

Example testing the in-memory adapter object:

~~~java
import javax.naming.Name;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.support.LdapNameBuilder;

import static org.junit.jupiter.api.Assertions.*;

class NewEntryAdapterTest {

    @Test
    void containsRequiredAttributes() {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "training-01")
                .build();

        DirContextAdapter context = new DirContextAdapter(dn);
        context.setAttributeValues("objectClass", new String[] {
                "top", "person", "organizationalPerson", "inetOrgPerson"
        });
        context.setAttributeValue("uid", "training-01");
        context.setAttributeValue("cn", "Training User");
        context.setAttributeValue("sn", "User");

        assertEquals(
                "training-01",
                context.getStringAttribute("uid")
        );
        assertEquals(
                "Training User",
                context.getStringAttribute("cn")
        );
        assertEquals(
                "User",
                context.getStringAttribute("sn")
        );
        assertEquals(4,
                context.getStringAttributes("objectClass").length);
    }
}
~~~

This is a Java test for the constructed object; it **does not** confirm that the server accepts the schema or write permissions. For multi-valued object classes, compare sets of values if the test verifies contents rather than relying on order.

### 13.2. Integration Test: Create and Read Back

Assume the project has configured `LdapTemplate` pointing to a test LDAP server, `ou=people` exists, the editor account has creation permissions, and test data uses dedicated DNs. A test skeleton:

~~~java
import javax.naming.Name;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DirectoryBindIntegrationTest {
    private final LdapTemplate template;

    // Project's fixture/Spring Test supplies the template.
    DirectoryBindIntegrationTest(LdapTemplate template) {
        this.template = template;
    }

    @Test
    void createsAndReadsTrainingEntry() {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "training-integration-01")
                .build();

        DirContextAdapter context = new DirContextAdapter(dn);
        context.setAttributeValues("objectClass", new String[] {
                "top", "person", "organizationalPerson", "inetOrgPerson"
        });
        context.setAttributeValue("uid", "training-integration-01");
        context.setAttributeValue("cn", "Integration Training");
        context.setAttributeValue("sn", "Training");

        template.bind(context);

        String actual = template.lookup(
                dn,
                (AttributesMapper<String>) attrs ->
                        String.valueOf(attrs.get("uid").get())
        );

        assertEquals("training-integration-01", actual);
    }
}
~~~

**This is an illustrative skeleton** and will not run standalone without injection configuration, an LDAP server, and setup/teardown. A good integration test must:

- Generate a **unique test DN** for each case.
- Clean up only data created by the test itself, never deleting pre-existing environment entries.
- Ensure cleanup runs in `finally` or an appropriate test fixture once entry ownership is confirmed.
- Avoid running cases sharing the same DN concurrently.
- Account for cases where Add succeeded but the test failed to read the response in time.

### 13.3. Required Test Matrix

| Test case | Condition | Expected result |
| --- | --- | --- |
| Create schema-valid entry | Parent exists, new DN, editor permitted | Add succeeds, lookup reads back accurately |
| Missing `sn` | Entry belongs to `person` | Schema rejects |
| Duplicate DN | Entry already exists | LDAP code 68 or corresponding error |
| Missing parent | `ou=missing` | Add fails, does not auto-create parent |
| Attribute not permitted by schema | Add arbitrary field | Server rejects |
| Object class as string instead of value set | Invalid adapter data | Server rejects or wrong intended data |
| Multi-valued attribute | Two valid phone numbers | Lookup returns complete value set |
| Reader attempts creation | Reader lacks write ACL | Server rejects |
| RDN containing special characters | Built with `LdapNameBuilder` | DN properly escaped, if policy permits value |
| Invalid TLS certificate | Wrong truststore/hostname | Connection fails securely |
| Connection lost after Add | Interruption after sending request | Read back DN before retrying |
| Create two consecutive entries | Two different DNs | Do not assume multi-entry transaction |

## 14. Practical Exercise: Adding a Test User

**Context:** an internal service needs to create a profile for a new employee under `ou=people` and verify that the data was stored in LDAP. No login password provisioning is required in this exercise.

1. **Prepare the directory:** create or use an approved test OU; confirm the schema supports `inetOrgPerson` and the editor account is permitted to Add under that branch.
2. **Configure Spring:** set up `LdapContextSource` with the base DN, certificate-verified LDAPS, and credentials from a secure source.
3. **Build the DN:** use `LdapNameBuilder` for `uid=training-01,ou=people`; explain why you should not concatenate the DN string from a UID.
4. **Create the adapter:** `new DirContextAdapter(dn)` then set `objectClass`, `uid`, `cn`, and `sn`.
5. **Add optional attributes:** set `mail` and two `telephoneNumber` values if supported by the schema.
6. **Send Add:** call `ldapTemplate.bind(context)` **once** and observe the result.
7. **Read back:** use `lookup` or `ldapsearch -s base` to verify the DN, object classes, RDN, and attribute set.
8. **Try duplicate Add:** create the same DN again, observe the duplicate error; do not automatically update the existing entry.
9. **Try invalid schema:** omit `sn` on another test DN, observe server rejection; perform this only in a test directory.
10. **Try insufficient permissions:** use a read-only account to add a new test entry, confirming ACLs protect the OU.
11. **Compare operations:** point out when to use `bind`, `modifyAttributes`, or `rename`.
12. **Clean up:** delete only the entries created by the exercise, write appropriate audit logs, and do not store credentials.

### Self-Check Questions

1. Is `LdapTemplate.bind(context)` an LDAP Bind for authentication or an LDAP Add to create an entry?
2. Why does `DirContextAdapter` need to know the DN before calling `bind`?
3. With `ContextSource.base = dc=example,dc=org`, which relative DN is used to create `uid=training-01` under `ou=people`?
4. Why must `objectClass` be set as a multi-valued set rather than a single comma-separated string?
5. Which attributes are required for `inetOrgPerson` per the inheritance chain in this lesson?
6. If the parent OU does not exist yet, will adding a user entry create it automatically?
7. If `bind` reports a duplicate DN, should you automatically switch to Modify? Why or why not?
8. When creating a multi-valued `telephoneNumber`, why should you not infer order from the values?
9. Why are mocked template tests insufficient to validate schema/ACL/TLS?
10. When the connection drops after sending Add, why must you read back the entry before retrying?
11. Why shouldn't you put a plaintext password into `userPassword` in the profile creation example?
12. When should you use `LdapTemplate.rename` instead of only modifying `uid`?

## 15. Summary

**Creating entries with `DirContextAdapter`** is a clear way to express an LDAP Add operation in Spring LDAP: **build DN with `LdapNameBuilder` → create `DirContextAdapter(dn)` → set `objectClass` and schema attributes → call `LdapTemplate.bind(context)` → read back the result**. Distinguish `bind` for **creating an entry** from LDAP Bind for **authentication**, and never substitute Add for Modify or Modify DN. An entry is created successfully only when **the DN is new, the parent exists, the schema is valid, and the bind account has appropriate ACLs**. For safe operation, verify TLS, manage secrets properly, restrict writable attributes, handle duplicates and timeouts, test against a dedicated directory, and clean up only data created by your exercises.
