# Using LdapTemplate for Read and Write Operations

## Lesson Objectives

In Java applications, **Spring Data LDAP** supports accessing LDAP directory services with repositories and mapping entries in the directory tree to Java objects. Alongside repositories, **LdapTemplate** (from Spring LDAP) provides a lower-level API to work directly with distinguished names (DNs), entry attributes, and LDAP filters. This lesson focuses on using LdapTemplate to **read, search, create, update, and delete entries** in a controlled manner.

After this lesson, you will be able to:

- Explain the roles of DN, base DN, relative DN, objectClass, schema, and access permissions when calling LdapTemplate.
- Choose the right operation among **lookup**, **search**, **bind**, **modifyAttributes**, **rename**, and **unbind**.
- Map entry attributes to Java objects and perform CRUD with concrete examples.
- Build safe queries and DNs from input data; handle common errors.
- Configure secure connections and verify behavior against an LDAP directory for development/testing.

## 1. Placing LdapTemplate in the LDAP Model

LDAP stores data as a **tree of entries**, where each entry has a unique DN in the tree and a set of attributes constrained by a schema. An example directory tree:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=alice
│   └── uid=bob
└── ou=service-accounts
    └── uid=svc-app
~~~

Alice's full DN is **uid=alice,ou=people,dc=example,dc=org**. If the application configures **base DN = dc=example,dc=org**, the DN passed to LdapTemplate is typically **uid=alice,ou=people**, i.e., the relative DN with respect to the base. Conversely, a search operation can choose base **ou=people** to limit to a single branch. You should not accidentally append the base DN a second time to a relative DN.

A user entry following a common schema may contain:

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
~~~

The objectClasses define the entry type and valid attributes. For example, **person** requires **cn** and **sn**, while **inetOrgPerson** is an extension class commonly used for person profiles. **uid** in the example is both an attribute and an RDN component of the entry. You cannot arbitrarily add an attribute if the directory schema or ACL does not allow it.

LdapTemplate uses **ContextSource** to create JNDI connections, execute operations, and translate many JNDI exceptions into Spring LDAP exceptions. Use it when you need direct control over DNs, search filters, or attribute modifications. Repositories remain suitable when the application already has mapped entity classes and needs repository-style access methods; both approaches can coexist.

| Need | Commonly Used API | Result |
| --- | --- | --- |
| Read an exact known DN | **lookup(dn, mapper)** | One entry, or an error if the DN does not exist |
| Find multiple entries by attributes | **search(query, mapper)** | List of matching entries |
| Create an entry at a new DN | **bind(dn, null, attributes)** | New entry; error if the DN already exists |
| Modify specific attributes | **modifyAttributes(dn, items)** | Attribute changes on the entry |
| Change an entry's DN/RDN | **rename(oldDn, newDn)** | Move/rename depending on server capabilities |
| Delete an entry | **unbind(dn)** | Deletes the entry; may be rejected if child entries exist |

## 2. Preparing the Connection and Directory Tree

In a Spring Boot application already using Spring Data LDAP, you can declare the Gradle dependency:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
}
~~~

Example connection configuration in an environment with LDAPS and a dedicated directory:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-app,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

In this configuration, username is the **DN used for authentication (bind DN)**, while **base** is the root for application operations; the two values serve different purposes. The service account needs appropriate read/write permissions on the **ou=people** branch. The password is obtained from an environment variable or secret store, never hardcoded in source code.

When Spring Boot has auto-configured **LdapTemplate**, it can be injected directly into services. In a project that configures Spring LDAP manually, you need to register **ContextSource** and **LdapTemplate** accordingly. An LDAPS connection is only truly secure if the application verifies the server certificate via a trusted truststore/CA; do not disable TLS verification to work around certificate errors.

Before running the example, the directory must have **dc=example,dc=org** and **ou=people**. Minimal initialization LDIF for a test directory without root data may include:

~~~ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people
~~~

Depending on the LDAP server configuration, the suffix may already exist; only import entries that do not exist yet and ensure the test account has the required permissions.

## 3. Service Example: Mapping Entries and CRUD

The example below uses Java 17 or higher, Spring LDAP, and a user branch **ou=people**. To focus on LdapTemplate, data is mapped using **AttributesMapper** without annotated entities. The **Person** object is a Java record, not an automatic LDAP entry.

~~~java
package org.example.directory;

public record Person(
        String uid,
        String fullName,
        String lastName,
        String mail
) {}
~~~

Complete service:

~~~java
package org.example.directory;

import java.util.List;
import java.util.Optional;
import javax.naming.Name;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class PersonDirectoryService {

    private static final String PEOPLE_BASE = "ou=people";

    private static final AttributesMapper<Person> PERSON_MAPPER = attrs ->
            new Person(
                    value(attrs, "uid"),
                    value(attrs, "cn"),
                    value(attrs, "sn"),
                    value(attrs, "mail")
            );

    private final LdapTemplate ldapTemplate;

    public PersonDirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    // Read by exact DN: not found -> exception from LDAP.
    public Person lookupByUid(String uid) {
        return ldapTemplate.lookup(personDn(uid), PERSON_MAPPER);
    }

    // Search by filter: no results -> Optional.empty().
    public Optional<Person> findByUid(String uid) {
        validateUid(uid);
        List<Person> matches = ldapTemplate.search(
                query().base(PEOPLE_BASE)
                        .where("objectClass").is("inetOrgPerson")
                        .and("uid").is(uid),
                PERSON_MAPPER
        );

        if (matches.size() > 1) {
            throw new IllegalStateException(
                    "Multiple entries with duplicate uid in ou=people: " + uid);
        }
        return matches.stream().findFirst();
    }

    // Find all people in the branch; limit result count in production.
    public List<Person> listPeople() {
        return ldapTemplate.search(
                query().base(PEOPLE_BASE)
                        .where("objectClass").is("inetOrgPerson"),
                PERSON_MAPPER
        );
    }

    // Create a new entry following the inetOrgPerson schema.
    public void create(Person person) {
        if (person == null
                || person.fullName() == null || person.fullName().isBlank()
                || person.lastName() == null || person.lastName().isBlank()) {
            throw new IllegalArgumentException("cn and sn are required");
        }
        validateUid(person.uid());

        Attributes attrs = new BasicAttributes(true);
        BasicAttribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attrs.put(classes);
        attrs.put("uid", person.uid());
        attrs.put("cn", person.fullName());
        attrs.put("sn", person.lastName());

        if (person.mail() != null && !person.mail().isBlank()) {
            attrs.put("mail", person.mail());
        }

        ldapTemplate.bind(personDn(person.uid()), null, attrs);
    }

    // Update only mail without replacing other attributes.
    public void updateMail(String uid, String mail) {
        if (mail == null || mail.isBlank()) {
            throw new IllegalArgumentException("mail must not be blank");
        }
        ldapTemplate.modifyAttributes(
                personDn(uid),
                new ModificationItem[] {
                        new ModificationItem(
                                DirContext.REPLACE_ATTRIBUTE,
                                new BasicAttribute("mail", mail))
                }
        );
    }

    // Delete entry by DN.
    public void deleteByUid(String uid) {
        ldapTemplate.unbind(personDn(uid));
    }

    private static Name personDn(String uid) {
        validateUid(uid);
        return LdapNameBuilder.newInstance(PEOPLE_BASE)
                .add("uid", uid)
                .build();
    }

    private static void validateUid(String uid) {
        if (uid == null || !uid.matches("[a-zA-Z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid format");
        }
    }

    private static String value(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        return attribute == null ? null : (String) attribute.get();
    }
}
~~~

Explanation of key points in the code:

1. **AttributesMapper** reads the returned attributes and creates **Person**. The optional **mail** attribute may be **null**. In more complex models, LDAP allows multi-valued attributes, so you should read all values instead of only calling **get()**.
2. **personDn(uid)** builds the relative DN **uid=alice,ou=people** using **LdapNameBuilder**. The builder handles syntax/escaping of DN components; manual string concatenation can easily corrupt the DN or allow input to alter the DN structure.
3. **search(query, mapper)** uses **LdapQueryBuilder** to build the filter. **where(...).is(...)** expresses an exact match and handles LDAP filter value escaping.
4. **BasicAttributes(true)** creates an attribute set with case-insensitive attribute names. **bind** creates an entry with objectClass and required schema attributes.
5. **modifyAttributes** uses the JNDI operation code **REPLACE_ATTRIBUTE**; there is no need to fetch the entire entry and overwrite it. **unbind** deletes only the exact DN specified.

This is a training example and therefore omits pagination, result limits, system-wide uid uniqueness checks, email format policies, or an HTTP error mapping layer. Those parts should be added according to your directory and real application requirements.

## 4. Reading Data: How Do lookup and search Differ?

### lookup: Exact DN Is Known

When Alice's relative DN is already known, call:

~~~java
Person alice = personDirectoryService.lookupByUid("alice");
System.out.println(alice.fullName());
~~~

LdapTemplate directly accesses **uid=alice,ou=people** under base **dc=example,dc=org**. If no entry exists at this DN, the operation raises an LDAP-mapped exception. **lookup** is appropriate for a known identifier/DN; no search filter needs to be constructed.

### search: Conditions Are Known, DN Is Not

When you need to find a person by attributes, use **search**:

~~~java
Optional<Person> alice = personDirectoryService.findByUid("alice");
List<Person> people = personDirectoryService.listPeople();
~~~

In the example, the filter corresponding to **findByUid** means:

~~~ldap
(&(objectClass=inetOrgPerson)(uid=alice))
~~~

Practical difference: **search** returns a list, so an empty result does not mean a connection error. Each LDAP directory may differ on uniqueness rules for **uid**; do not assume **uid** is unique across the entire tree without business constraints or data controls. The example checks for multiple records in the same branch and throws an error.

By default, a search may return more entries than expected. For large datasets, specify **search scope** (object/one-level/subtree), result/time limits, pagination if supported by the server, and request only the attributes needed. Broad searches or entries with many binary attributes significantly increase read and data transfer costs.

## 5. Creating Entries: bind and Schema Checks

Call the service:

~~~java
personDirectoryService.create(
        new Person("alice", "Alice Nguyen", "Nguyen", "alice@example.org")
);
~~~

The **bind** command sends the entry to DN **uid=alice,ou=people**. The operation succeeds only when:

- **ou=people** already exists and DN **uid=alice,ou=people** does not yet exist.
- The connection account has permission to add entries in the target branch.
- The **objectClass** values and attributes conform to the schema; for example, **cn** and **sn** are non-empty.
- The RDN value and entry data are consistent with server rules.

If the DN already exists, do not treat **bind** as an update. When modifying an existing entry, use an explicit update operation. Do not attempt to create and automatically overwrite on a duplicate DN error: that may indicate a data error or concurrent operation that needs to be resolved at the business layer.

## 6. Updating: modifyAttributes, rename, and rebind

When only the email needs to change, call:

~~~java
personDirectoryService.updateMail("alice", "alice.new@example.org");
~~~

**DirContext.REPLACE_ATTRIBUTE** replaces the value of the **mail** attribute; attributes such as **uid**, **cn**, **sn**, and **objectClass** are unaffected by this request. JNDI also supports two other operations:

| Operation Code | Purpose | Key Considerations |
| --- | --- | --- |
| **ADD_ATTRIBUTE** | Add an attribute or value | May be rejected if the value already exists or schema disallows it |
| **REPLACE_ATTRIBUTE** | Replace attribute values | May remove other values on multi-valued attributes |
| **REMOVE_ATTRIBUTE** | Remove an attribute or value | Cannot remove required attributes or protected values |

To delete only the optional **mail** attribute, you can use:

~~~java
ldapTemplate.modifyAttributes(
        personDn("alice"),
        new ModificationItem[] {
                new ModificationItem(
                        DirContext.REMOVE_ATTRIBUTE,
                        new BasicAttribute("mail"))
        }
);
~~~

The snippet above must be inside the service where **ldapTemplate** and **personDn** are available. If **mail** does not exist, the server may return an error depending on how it handles the request. For multi-valued attributes such as **memberOf** or **telephoneNumber**, you must decide whether to replace the entire value set or add/remove a specific value.

**rename(oldDn, newDn)** is used when changing the RDN or DN. For example, changing **uid=alice,ou=people** to **uid=alice2,ou=people**. This is a change to the entry's identity, not a simple update to the **cn** attribute. You must check server behavior regarding the old RDN attribute, referential links, move permissions, and parent-change restrictions.

**rebind** re-writes the binding of an entry with the supplied object/attributes. It has broader replacement semantics, making it easy to unintentionally overwrite unread or directory-managed attributes. When updating individual fields of an existing entry, **modifyAttributes** is usually clearer and safer.

## 7. Deleting Entries: unbind

~~~java
personDirectoryService.deleteByUid("alice");
~~~

The **unbind** command deletes the entry at the specified DN. Unlike SQL, this is not a command to delete all matching rows in a table; it acts on a specific node in the LDAP tree. Servers typically disallow deleting an entry if it still has child entries beneath it. ACLs, concurrent operations, and references from other systems can also affect whether deletion is valid.

In business APIs, clearly define delete permissions, target user confirmation, and record retention policies. If you only need to disable an account, use the attribute/workflow appropriate for your schema and directory rather than deleting the entry by default.

## 8. Preventing LDAP Injection and Malformed DNs

LDAP has **two syntax contexts requiring separate escaping**:

| Data | Where Used | How to Construct |
| --- | --- | --- |
| Value of an RDN, such as **uid** | Entry DN | **LdapNameBuilder** or **LdapName/Rdn** API |
| Value in a search condition | LDAP search filter | **LdapQueryBuilder**, or Spring LDAP's **Filter** builders |

Do not build filters by directly concatenating request data into a string like **(uid= + input + )**. Special characters *****, **(**, **)**, backslash, and NUL have escaping rules in filters. For exact-match queries, use:

~~~java
ldapTemplate.search(
        query().base("ou=people").where("uid").is(uidFromRequest),
        PERSON_MAPPER
);
~~~

Similarly, do not concatenate DNs with **"uid=" + uidFromRequest + ",ou=people"**. DNs also have special characters and RDN ordering rules. **LdapNameBuilder** represents DNs structurally. Restricting the **uid** format in the example is an additional business rule, not a substitute for building DNs and filters with safe APIs. You also need to fix/control the search branch according to user permissions; proper escaping does not ensure an overly broad query is appropriate.

If substring or prefix matching is needed, clearly separate the wildcard characters intentionally added by the application and escape the user-supplied value according to filter rules. Never let free-form user input dictate filter structure.

## 9. Error Handling and Consistency

LdapTemplate translates common LDAP/JNDI errors into Spring LDAP exceptions. You should distinguish **not found**, **data violation**, **insufficient permissions**, and **infrastructure failure**, rather than returning a generic message like "LDAP failed".

| Scenario | Possible Symptom | How to Handle |
| --- | --- | --- |
| lookup on a nonexistent DN | Name not found error | Translate to "account does not exist" if business logic allows |
| search returns no matches | Empty list | Return an empty list or Optional.empty() |
| bind on a duplicate DN | Already bound/entry already exists error | Handle identity conflict; do not automatically overwrite |
| Missing **cn/sn** or wrong objectClass | Schema violation | Review data and schema; do not retry infinitely |
| Missing add/modify/delete permission | Insufficient access rights | Check ACLs and bind DN permissions |
| Wrong credentials, TLS, server unavailable | Authentication/communication failure | Check configuration, certificates, timeouts, and directory health |
| Overly broad search | Size/time limit or truncated results | Narrow base/filter, use limits and pagination |

LDAP generally does not provide multi-entry transactions like relational databases. A sequence of **bind → modify → unbind** across multiple entries is not an atomic transaction by default. When a business process must update multiple systems, design idempotent operations, compensation mechanisms, and state tracking rather than assuming cross-system rollback.

Calling **findByUid** followed by **create** does not prevent race conditions: another process could still create the DN between the two calls. Treat the "entry already exists" error from **bind** as the final write-time check.

## 10. Security When Reading and Writing LDAP

- **Protect connections:** use LDAPS or StartTLS when supported by the server; verify CA/certificates and hostname, and avoid sending credentials over plain LDAP on untrusted networks.
- **Least privilege:** the service account should only read necessary attributes and write only to allowed branches. Separate accounts/policies as needed if read and write operations require different privilege levels.
- **Protect secrets:** configure passwords from a secret manager/environment variables; do not log DNs with passwords, sensitive values, or full Attributes.
- **Limit data:** control which fields are editable; do not accept arbitrary attribute names from clients and turn them directly into ModificationItems.
- **Protect searches:** use filter builders, restrict base and search scope, timeouts, and result limits; consider query rate limiting.
- **Change control:** audit create/modify/delete operations with the actor and target DN, without storing passwords or secret attributes.

Do not arbitrarily update **userPassword** as a plain text field: each directory has its own rules for password hashing, password policies, change permissions, and related extended operations. Use the password management mechanism supported by the server.

## 11. Testing Against an LDAP Directory

A meaningful integration test should run against a test directory with schema and permissions close to the target environment. You can use OpenLDAP in a container or an in-memory LDAP server dedicated to tests; note that results with an in-memory server may not fully reflect the ACLs, TLS, or schema of a real system.

Prepare **dc=example,dc=org**, **ou=people**, a bind account with test permissions, and independent seed data for each test case. Run the following steps and verify actual entries using an LDAP client tool or an independent lookup/search:

| Test Case | Action | Expected Result |
| --- | --- | --- |
| Create new | create Alice | DN exists with valid objectClass, uid, cn, sn, mail |
| Read by DN | lookupByUid("alice") | Person fields match the entry |
| Search by filter | findByUid("alice") | One result; another uid returns empty |
| List | listPeople() | Returns only people in the chosen branch and objectClass |
| Modify attribute | updateMail("alice", ...) | mail changes; cn and sn remain unchanged |
| Delete entry | deleteByUid("alice") | Subsequent lookup reports entry not found |
| Duplicate DN | create twice with same uid | Second call is rejected; existing data is not overwritten |
| Invalid schema/permissions | Missing sn or bind DN lacks write permission | Server rejects with the appropriate reason |
| Unusual input | uid containing asterisks, commas, parentheses | Validation or filter/DN builder handles safely without broadening query scope |
| Insecure connection | Wrong certificate or wrong credentials | Connection/authentication fails; application does not bypass TLS verification |

Short walkthrough example:

~~~java
Person initial = new Person(
        "alice", "Alice Nguyen", "Nguyen", "alice@example.org");

personDirectoryService.create(initial);

Person loaded = personDirectoryService.lookupByUid("alice");
assert loaded.fullName().equals("Alice Nguyen");

personDirectoryService.updateMail("alice", "alice.new@example.org");
assert personDirectoryService.lookupByUid("alice")
        .mail().equals("alice.new@example.org");

personDirectoryService.deleteByUid("alice");
assert personDirectoryService.findByUid("alice").isEmpty();
~~~

The snippet above illustrates the verification sequence, not a standalone JUnit test: Java **assert** runs only when assertions are enabled, and real tests need setup/teardown, framework assertions, and an isolated directory initialization mechanism. In projects, use JUnit with fixtures/LDIF and clean up data after tests; do not run create/delete tests against a production directory.

## 12. Summary and Exercises

The flow of an LDAP operation is: **configure ContextSource/base DN → build DN or filter → LdapTemplate calls server → LDAP checks schema/ACL → map results or handle exceptions**. For a known DN, use **lookup**; for attribute conditions, use **search**; for a new entry, use **bind**; update partial attributes with **modifyAttributes**; change a DN with **rename**; delete an entry with **unbind**.

For self-practice, add to the service a method to search by **mail** using the filter builder, a method to update **cn** while keeping **sn** unchanged, and a test case that intentionally creates a duplicate DN. Then inspect the results with an LDAP client, explain why **search** returns an empty list whereas **lookup** on a nonexistent DN throws an exception, and demonstrate that a read-only account cannot call **bind** or **modifyAttributes** successfully.
