# Limiting JNDI Object Reconstruction from Untrusted Directory Data

## Lesson Objectives

In **Spring Data LDAP**, a Java application can use repositories to map LDAP entries to Java objects or use **LdapTemplate** to search and read attributes directly. At a lower level, however, **JNDI (Java Naming and Directory Interface)** is also capable of returning **Java objects** reconstructed from data stored in a naming/directory service. If the application allows this execution path to operate on LDAP data controlled by untrusted parties, reading from the directory can go beyond mere data retrieval.

This lesson in the **Data Security** chapter explains the **risk of JNDI object reconstruction** and how to restrict that capability in Spring LDAP applications.

After studying this lesson, you will be able to:

- Distinguish between **reading Attributes** and **reconstructing Java objects** through JNDI.
- Understand the forms of LDAP data related to Java object references, object factories, or serialized data.
- Identify the conditions under which untrusted directory data becomes dangerous input for object instantiation mechanisms.
- Use **LdapTemplate + AttributesMapper** or **Spring Data LDAP ODM** to map a predefined set of attributes to application Java types.
- Apply restrictions to LDAP endpoints, referrals, remote code loading, Java deserialization, schema write permissions, and DN access.
- Design tests for abnormal LDAP data without constructing an exploit payload.

## 1. Why Can Directory Data Be Untrusted?

LDAP organizes entries in a DN tree. For example:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   └── uid=binh
└── ou=service-accounts
    └── uid=svc-app
~~~

The application connects to LDAP using a service account, looks up a user by **uid**, and displays **cn** and **mail**. At first glance, this is just a read operation. However, entries or attributes in the directory can be modified by multiple sources:

- Users have permission to edit certain attributes in their own profile.
- An HR synchronization tool or data import pipeline writes content from external sources.
- An admin group is granted broader write permissions than necessary.
- The directory has misconfigured ACLs, has been compromised, or has a referral pointing to another server.

Therefore, **connecting to a valid LDAP server does not guarantee that every value in LDAP is trustworthy**. Even over LDAPS, a user-writable value remains data from a lower trust level than the Java application.

**Threat to prevent:** the application intends to read data, yet inadvertently instructs JNDI to interpret that data as instructions for a Java class, object factory, reference, or serialized object stream. Consequences depend on the JDK, libraries, configuration, and available gadgets/classes; not every entry containing a class name automatically causes code execution.

## 2. Reading Attributes and Reconstructing Objects Are Two Different Things

Consider two ways of using JNDI with a DN:

~~~java
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;

// Read attribute data to inspect and map it explicitly.
Attributes attrs = dirContext.getAttributes(
        "uid=an,ou=people,dc=example,dc=org",
        new String[] {"uid", "cn", "mail"});

// General lookup call: the result type is Object.
// Avoid using this path for entries controlled by untrusted sources.
Object value = dirContext.lookup(
        "uid=an,ou=people,dc=example,dc=org");
~~~

With **getAttributes**, application code receives the set of LDAP attributes and decides which values to read and convert. With **JNDI's general lookup**, the provider can participate in object reconstruction, depending on the entry's contents, provider configuration, and JDK safeguards.

This is a difference in **trust boundaries**:

| Purpose | Approach | Security implication |
| --- | --- | --- |
| Read user profile | **getAttributes** with an explicit attribute list | Application actively checks data types and values |
| Search users by criteria | **SearchControls** returning attributes only, or **LdapTemplate.search** with **AttributesMapper** | Does not request returning provider-reconstructed Java objects |
| Build object from name/JNDI reference | General **Context.lookup/DirContext.lookup**, object factory | Introduces mechanisms to interpret data and instantiate objects |
| Restore object from byte stream | Java deserialization, e.g., **ObjectInputStream** | Carries risk due to uncontrolled object types and object graphs |

In Spring LDAP, **LdapTemplate.lookup(dn, AttributesMapper)** is used to map *Attributes* into a developer-defined type. Do not confuse this method with JNDI's general **DirContext.lookup(...)** call. When using the API, always check the exact overload and the data type received by the callback.

### 2.1. LDAP Attributes Related to Java Object Mechanisms

Some JNDI LDAP implementations recognize specialized descriptions for Java objects, for example:

| Attribute name or concept | Possible role in JNDI LDAP mechanisms |
| --- | --- |
| **javaClassName** | Java class name described in the entry |
| **javaSerializedData** | Serialized Java object data |
| **javaFactory** | Object factory name that can be used to create an object |
| **javaCodeBase** | Codebase location associated with finding the factory class under historical mechanisms |
| **javaReferenceAddress** | Address/parameter data in a Java Reference |
| **javaSerializedObject**, **javaNamingReference** | Specialized objectClasses of the Java object schema in JNDI LDAP |

These names are **data specific to Java object mapping mechanisms**, not basic attributes of an **inetOrgPerson** entry. A normal profile entry only needs attributes like **uid**, **cn**, **sn**, and **mail** per its schema.

The mere presence of **javaClassName** or a Java objectClass in an entry does not by itself prove a vulnerability. Risk arises when **a call path in the application or provider** uses that metadata to instantiate objects, load classes, invoke factories, or deserialize through potentially dangerous mechanisms.

## 3. Risk Model: Data Becoming Instructions to Instantiate Objects

A risky path can be illustrated as follows:

~~~mermaid
flowchart TD
    A["Untrusted source modifies LDAP entry"] --> B["Application reads DN/entry"]
    B --> C{"Which API path?"}
    C -->|AttributesMapper / getAttributes| D["Extract only allowed fields"]
    D --> E["Validate type, length, and content"]
    E --> F["Create application-defined DTO"]
    C -->|JNDI object reconstruction| G["JNDI interprets Java object metadata"]
    G --> H["Factory / reference / serialized object depending on config"]
    H --> I["Risk depends on JDK, classpath, and app privileges"]
~~~

Hypothetical example: a directory service only needs to retrieve a user's **cn**. An entry has extra Java object attributes designed to influence JNDI. If the Java code reads **Attributes** and only accepts **cn** as a string, the extra attributes have no meaning to that mapper. If the code calls a **lookup** path that supports object reconstruction, the scope of execution can be much broader.

Common scenarios discussed include:

1. **Remote codebase loading:** on older JDK environments or insecure configurations, JNDI mechanisms may attempt to locate a factory class via a codebase provided by reference data. Updated JDK releases have tightened these capabilities; do not rely on assuming every JDK shares the same defaults.
2. **Local object factory:** even when remote code loading is prohibited, a factory already present on the classpath may be referenced and invoked if configuration/APIs permit. Thus, blocking remote codebases **does not mean all object reconstruction paths are disabled**.
3. **Java serialized object:** data containing a Java object byte stream can pose risks if deserialized. Deserialization policies and filters also depend on the JDK version; legitimate use cases must be explicitly audited.
4. **Referrals to other LDAP servers:** if the application follows referrals automatically, data may be fetched from an endpoint outside the established trust boundary.

There is no single simple step like "just block one attribute" to replace controlling call paths and data permissions. The primary goal is **not letting LDAP data decide which Java class/factory gets instantiated**.

## 4. Safe Data Reading Pattern with LdapTemplate

In Spring Data LDAP, the commonly used APIs are repositories and **LdapTemplate**. When only a user profile is needed, you can define a small **DTO**, map from **Attributes**, and validate the required attributes.

Suppose the directory contains:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran
mail: an@example.org
~~~

In the Spring LDAP configuration, **base DN = dc=example,dc=org**. Sample Java 17+ service:

~~~java
package org.example.directory;

import java.util.List;
import java.util.Optional;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

record PersonView(String uid, String fullName, String email) {}

@Service
public class SafePersonDirectory {

    private static final String PEOPLE_BASE = "ou=people";

    private static final AttributesMapper<PersonView> PERSON_MAPPER =
            SafePersonDirectory::toPersonView;

    private final LdapTemplate ldapTemplate;

    public SafePersonDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Optional<PersonView> findByUid(String uid) {
        // Business data rule; do not accept raw DN/filter from client.
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }

        List<PersonView> result = ldapTemplate.search(
                query().base(PEOPLE_BASE)
                        .attributes("uid", "cn", "mail")
                        .where("objectClass").is("inetOrgPerson")
                        .and("uid").is(uid),
                PERSON_MAPPER
        );

        if (result.size() > 1) {
            throw new IllegalStateException("Multiple entries share the same uid");
        }
        return result.stream().findFirst();
    }

    // Package-private to test the mapper independently.
    static PersonView toPersonView(Attributes attributes)
            throws NamingException {
        return new PersonView(
                requiredString(attributes, "uid", 64),
                requiredString(attributes, "cn", 256),
                optionalString(attributes, "mail", 320)
        );
    }

    private static String requiredString(
            Attributes attributes, String name, int maxLength)
            throws NamingException {
        String value = optionalString(attributes, name, maxLength);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + name);
        }
        return value;
    }

    private static String optionalString(
            Attributes attributes, String name, int maxLength)
            throws NamingException {
        Attribute attribute = attributes.get(name);
        if (attribute == null || attribute.size() == 0) {
            return null;
        }
        if (attribute.size() != 1) {
            throw new IllegalArgumentException(
                    "Attribute must be single-valued: " + name);
        }

        Object raw = attribute.get();
        if (!(raw instanceof String value)
                || value.length() > maxLength) {
            throw new IllegalArgumentException(
                    "Invalid type or length: " + name);
        }
        return value;
    }
}
~~~

This example makes deliberate security choices:

1. **Search only under ou=people**, never allowing requests to freely change the base DN or traverse the entire directory.
2. **LdapQueryBuilder** escapes LDAP filter values instead of concatenating condition strings from input.
3. **attributes("uid", "cn", "mail")** requests returning only attributes needed by business logic.
4. **AttributesMapper** extracts the values and constructs the application's **PersonView** directly, without inferring Java classes from directory attributes.
5. **instanceof String**, length limits, and value-count checks block abnormal types or data structures right at the boundary.
6. The code does not call **ObjectInputStream**, does not use **javaClassName** to load classes, does not pass directory contents into **Class.forName**, and does not invoke JNDI object factories.

**Note on limits:** length limits and regex here are only examples for this user interface. They do not replace specification-compliant field validation (email, Unicode, locale limits...) or anti-abuse query policies. If searching for multiple results, add appropriate result limits, timeouts, and pagination.

### 4.1. With a Known DN, You Can Still Map Attributes

Once a relative DN has been safely built, such as **uid=an,ou=people**, you can use the `LdapTemplate` overload that takes a mapper:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name personDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "an")
        .build();

PersonView person = ldapTemplate.lookup(
        personDn, SafePersonDirectory::toPersonView);
~~~

Here, Spring LDAP's **lookup** is called with an **AttributesMapper**, so the result is a DTO built by the application from `Attributes`. It does not behave like a general **DirContext.lookup(dn)** call that returns arbitrary objects. Nevertheless, evaluate any API or custom mapper that automatically reconstructs Java objects from untrusted attributes.

### 4.2. When Using Spring Data LDAP Repositories

Spring Data LDAP **Object-Directory Mapping (ODM)** maps entries to a fixed Java class:

~~~java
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
    private String cn;

    @Attribute(name = "mail")
    private String mail;

    public PersonEntry() {}
    // Getters/setters as needed by the application.
}
~~~

Repository example:

~~~java
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
}
~~~

In this model, **PersonEntry** is a type defined by application code. Spring LDAP annotations guide field mapping; they **are not directives to take a class name from an LDAP entry and load it arbitrarily into the JVM**. However, if the application writes custom converters, custom repositories, custom ContextMappers, or calls general JNDI to reconstruct objects, those code paths must be audited. A standard ODM class does not automatically protect JNDI calls made outside the repository.

## 5. Establishing Trust Boundaries for JNDI/LDAP

### 5.1. Fixing Endpoints, Securing Connections, and Write Permissions

Spring Boot example:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-read,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

In production systems:

- **Fix the LDAP URL and port** via trusted configuration; do not accept an arbitrary **ldap://...** URL from a request and pass it into JNDI.
- **Use LDAPS or StartTLS** with CA/certificate and hostname verification. TLS protects data in transit and authenticates the server, but does not by itself verify that every entry's contents are safe.
- **Scope service account permissions:** an account that only reads profiles does not need permission to create/edit `objectClass` or attributes containing Java object metadata. Restrict read scope by branch and attributes when possible.
- **Protect the bind password** in a secret manager or environment variables; never write it into source code, logs, or response payloads.
- **Restrict schema management permissions** and data ingestion pipelines. Only authorized accounts should modify schemas or JNDI-specific data if the system has a legitimate need.

If user data is synchronized from multiple sources, clearly identify which source can edit each field and how it is validated and audited. A properly authenticated LDAP server can still hold entries created by lower-trust accounts.

### 5.2. Never Let Data Decide Java Classes or Factories

Coding rules:

- Map only **defined attributes** to known Java classes in the codebase.
- Never call **Class.forName(valueFromLdap)** or instantiate classes from names stored in **javaClassName**, **javaFactory**, or similar data fields.
- Never create an **ObjectInputStream** from **javaSerializedData** or byte arrays retrieved from untrusted LDAP data.
- Never enable loading object factories from a remote codebase as a "workaround" for JNDI errors.
- Never use general JNDI **Context.lookup(...)** to read user profiles when only LDAP attributes are needed.
- Never let a custom deserializer/converter turn LDAP data into arbitrary Java object types upon external request.

If a legacy application **truly requires** Java objects stored in the directory, treat it as a dedicated protocol with an approved class/factory allowlist, format and write-permission restrictions, runtime/version auditing, and a migration plan to plain data. Avoid reconstructing objects directly from data writable by users or partners.

### 5.3. Understanding JDK Safeguards Correctly

Some JDKs provide system properties that restrict loading classes from remote LDAP codebases or handling Java serialized objects. For instance, **com.sun.jndi.ldap.object.trustURLCodebase** is a vendor/JDK-version-specific setting governing trust in object factory codebase paths.

Points to remember:

1. **Never set trustURLCodebase=true** as a trick to make an LDAP application work.
2. Check the **defaults and support scope of the exact JDK version** deployed. Modern releases tighten or change JNDI behavior; do not assume a system property behaves identically across all JDKs.
3. Blocking remote codebases **does not eliminate** risks from local object factories, deserialization, or application code instantiating objects from directory data.
4. **ObjectInputFilter** (Java's deserialization filtering mechanism) is an additional defense layer if the application must handle serialized data; it **does not replace** avoiding deserializing untrusted data.

Therefore, **prioritize eliminating object reconstruction paths** in LDAP read workflows. JVM flags, container hardening, and patching are vital defense-in-depth layers, but should never be the sole control.

### 5.4. Restricting Referrals and Redirect Endpoints

An **LDAP referral** can point to another LDAP endpoint. This is an LDAP mechanism independent of Java object references, yet it still changes where the application fetches data from.

If cross-directory queries are not needed, configure JNDI not to follow referrals automatically. In JNDI, you can use:

~~~java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.directory.InitialDirContext;

Hashtable<String, Object> env = new Hashtable<>();
env.put(Context.INITIAL_CONTEXT_FACTORY,
        "com.sun.jndi.ldap.LdapCtxFactory");
env.put(Context.PROVIDER_URL,
        "ldaps://ldap.example.org:636/dc=example,dc=org");
env.put(Context.REFERRAL, "throw");

// Missing authentication/truststore config: this only illustrates referral policy.
InitialDirContext ctx = new InitialDirContext(env);
~~~

**Context.REFERRAL = "throw"** makes the provider report a referral instead of silently following it; the application must handle that case according to its policy. The snippet above only illustrates referral policy in plain JNDI, not a complete connection configuration. In Spring LDAP, configure the same policy on the **ContextSource/JNDI environment** in use.

When business requirements truly demand following referrals, maintain an allowlist of permitted endpoints, proper TLS, hostname/certificate verification, redirect hop limits, and access controls. Never follow arbitrary addresses returned by the directory automatically.

## 6. Common Misconceptions

| Claim | What to understand |
| --- | --- |
| "We already use LDAPS, so every entry is trustworthy." | TLS protects the transport channel; entries can still hold data written by low-trust accounts. |
| "The application only reads LDAP, so nothing bad can happen." | A read API can trigger object reconstruction if it uses a JNDI path capable of instantiating objects. |
| "Disabling remote codebase loading means complete safety." | Local factories/classes and deserialization still require review. |
| "Every Spring LDAP lookup is dangerous." | **LdapTemplate.lookup(dn, AttributesMapper)** maps Attributes, unlike general **DirContext.lookup(dn)**. |
| "Adding an objectClass=inetOrgPerson filter disables all JNDI objects." | Filters narrow results, but do not control how mappers/factories process values or replace ACLs. |
| "Blocking the javaSerializedData attribute is enough." | You must eliminate object reconstruction paths and inspect factories/references, custom converters, and referrals as well. |
| "LDAP injection and JNDI object reconstruction are the same bug." | LDAP injection alters filter/DN semantics; object reconstruction concerns turning data into Java objects. |

Both **LDAP injection** and **JNDI object reconstruction** can occur together if an application lets input determine a DN/filter and then invokes an object-reconstructing API, but mitigating them requires **two separate control layers**: safe DN/filter construction **and** keeping LDAP data strictly as data.

## 7. Data Boundary Testing Example

A useful unit test confirms that the mapper reads only approved fields and ignores attributes unrelated to the business object.

~~~java
package org.example.directory;

import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttributes;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class SafePersonDirectoryTest {

    @Test
    void ignoresUnknownJndiMetadata() throws Exception {
        Attributes attrs = new BasicAttributes(true);
        attrs.put("uid", "an");
        attrs.put("cn", "An Tran");
        attrs.put("mail", "an@example.org");

        // Test metadata only: contains no executable factory or payload.
        attrs.put("javaClassName", "example.UnexpectedClass");
        attrs.put("javaCodeBase", "https://untrusted.invalid/classes/");

        PersonView person = SafePersonDirectory.toPersonView(attrs);

        assertEquals("an", person.uid());
        assertEquals("An Tran", person.fullName());
        assertEquals("an@example.org", person.email());
    }

    @Test
    void rejectsUnexpectedAttributeType() {
        Attributes attrs = new BasicAttributes(true);
        attrs.put("uid", "an");
        attrs.put("cn", new byte[] {1, 2, 3});

        assertThrows(IllegalArgumentException.class,
                () -> SafePersonDirectory.toPersonView(attrs));
    }
}
~~~

This test verifies **mapper logic**, not that every JNDI path in the application is safe. In integration tests, ensure that entry reads genuinely go through the audited **LdapTemplate/AttributesMapper** or ODM path, rather than bypassing into general **DirContext.lookup**.

### 7.1. Integration Test Matrix

Prepare a test directory with **dc=example,dc=org**, **ou=people**, the **inetOrgPerson** schema, a restricted read account, and verified TLS connections. Run against isolated test data without creating executable payloads or running untrusted code.

| Test case | Input / action | Expected outcome |
| --- | --- | --- |
| Valid profile | Entry with string uid/cn/mail | Mapped into PersonView |
| Extra attributes | Additional attribute names outside the allowlist | Mapper ignores them; output data unchanged |
| Unexpected type | cn returned as byte[] instead of String | Validation rejects it |
| Missing required attribute | Missing uid or cn | Mapper rejects it; no partial object created |
| Multi-valued single field | cn has multiple values | Mapper rejects rather than picking arbitrarily |
| Out-of-scope search | uid exists outside ou=people | Fixed-base query does not return out-of-scope entries |
| Special filter input | uid contains control/filter characters | Validation or filter builder handles it without expanding query |
| Abnormal reference data | Entry contains unrelated Java metadata | Does not trigger object reconstruction in audited flow |
| Untrusted referral | Server returns an LDAP referral | Follows **throw/ignore** policy; does not connect to unlisted endpoints |
| Connection security | Invalid server certificate | Connection fails; TLS verification is not disabled |
| Authorization | Bind account only has profile read rights | Cannot modify entries or Java-object-specific data |

During testing, inspect application-layer logs, actual LDAP requests, and the JDK version to confirm **which API path was invoked**. Do not print full Attributes or sensitive data to logs. Version-specific JNDI protection checks must run in a controlled environment; never place remote code-loading URLs or unverified serialized streams into a production directory.

## 8. System Implementation Checklist

1. **Inventory all JNDI calls** in use: `Context.lookup`, `DirContext.lookup`, searches requesting Java objects, `ObjectFactory`, custom deserializers, converters; identify which flows read LDAP entries that users can modify.
2. **Migrate data-only use cases** to `LdapTemplate` with `AttributesMapper` or fixed ODM classes. Return only necessary attributes; validate types, cardinality, and length.
3. **Prevent input from affecting endpoints and syntax**: keep LDAP URL/base DN in trusted configuration; build DNs with `LdapNameBuilder` and filters with `LdapQueryBuilder`.
4. **Audit write permissions** on entries with Java metadata, specialized `objectClass`es, and queried branches; also inspect external synchronization pipelines.
5. **Verify actual JDK and library versions**: apply patches, keep remote codebase trust disabled, avoid Java deserialization from LDAP, and use filters if strictly required.
6. **Restrict referrals**; allow only verified endpoints when cross-directory lookups are needed.
7. **Test read flows** with abnormal data to ensure no Java object instantiation occurs from LDAP class names; add monitoring and selective logging.

## 9. Summary and Self-Check Questions

Limiting JNDI object reconstruction from untrusted directory data means **keeping LDAP data as `Attributes`**, mapping it solely to known types required by business logic, and **preventing that data from driving Java object creation mechanisms**. The standard approach in **Spring Data LDAP** is using repositories/ODM with fixed classes or **LdapTemplate + AttributesMapper**, combined with controls over DNs, filters, LDAP permissions, TLS, referrals, and JDK versions.

Distinguish between **"the directory returns data"** and **"JNDI interprets data to construct an object"**. Java metadata in an entry alone does not automatically create a vulnerability; actual risk depends on the API path invoked and capabilities enabled at runtime. Therefore, auditing execution paths and removing unnecessary mechanisms is more effective than merely blacklisting a single dangerous attribute name.

**Self-check questions:**

1. Why does general **DirContext.lookup(dn)** have a different trust boundary than **LdapTemplate.lookup(dn, AttributesMapper)**?
2. Why does **trustURLCodebase=false** not prove a system is safe from all forms of object reconstruction?
3. Under what conditions does an entry containing **javaClassName** and **javaCodeBase** become dangerous? What happens if the mapper only reads **uid** and **cn**?
4. If users are allowed to edit certain LDAP attributes themselves, why is LDAPS still insufficient to trust all returned values?
5. How would you test to ensure an LDAP query flow neither follows out-of-scope referrals nor constructs Java objects from entry metadata?

### References

- [Oracle Java — JNDI Objects](https://docs.oracle.com/javase/tutorial/jndi/objects/) — fundamentals of objects in JNDI, references, and object factories.
- [Oracle Java — JNDI LDAP Provider](https://docs.oracle.com/javase/8/docs/technotes/guides/jndi/jndi-ldap.html) — LDAP provider capabilities and configuration (verify against the Java version in use).
- [OpenJDK JEP 290 — Filter Incoming Serialization Data](https://openjdk.org/jeps/290) — deserialization data filtering mechanism.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) — `LdapTemplate`, `AttributesMapper`, LDAP queries.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — repositories and Object-Directory Mapping.
