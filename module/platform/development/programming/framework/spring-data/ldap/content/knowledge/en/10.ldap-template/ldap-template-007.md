# Accessing Base Path Information with BaseLdapPathAware When Needed

> **Chapter:** LdapTemplate  
> **Module:** SPRING_DATA_LDAP — accessing LDAP directory services via Spring Data LDAP, mapping hierarchical entries to Java objects, and querying and performing CRUD with `LdapRepository`/`LdapTemplate`.

When configuring Spring LDAP, you normally declare a **base DN** on `ContextSource`, such as `dc=example,dc=org`. From then on, `LdapTemplate` and mapping classes in the application can work with **relative DNs** like `uid=lan,ou=people` instead of repeating the `dc=example,dc=org` suffix on every operation.

However, some business flows still need the **full DN**, for example when writing a `member` value for a `groupOfNames` group:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=lan,ou=people,dc=example,dc=org
~~~

If the code only knows `uid=lan,ou=people`, it needs the base DN to construct the right `member` value. Spring LDAP provides a mechanism to inject the configured base DN into beans: the legacy API is **`BaseLdapPathAware`**, while the recommended API in modern versions is **`BaseLdapNameAware`**.

> **Important version note:** `org.springframework.ldap.core.support.BaseLdapPathAware` has been **deprecated since Spring LDAP 2.0** and accepts the legacy `DistinguishedName` type. New projects should use `org.springframework.ldap.core.support.BaseLdapNameAware` with `javax.naming.ldap.LdapName`. Do not confuse these two interfaces even though both declare a method named `setBaseLdapPath`.

This lesson explains when knowing the base is necessary, how Spring injects the base into beans, how to construct absolute DNs safely, configuration options, and how to test so you avoid duplicating or misassembling DNs.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the role of `base` in `ContextSource` and the difference between a relative DN and a full DN.
2. Know **when** an `LdapTemplate` operation only needs a relative DN and when an LDAP attribute value requires an absolute DN.
3. Distinguish the legacy `BaseLdapPathAware` API from the modern `BaseLdapNameAware`.
4. Register `BaseLdapPathBeanPostProcessor`, receive `LdapName` in a service, and construct full DNs with `LdapNameBuilder`.
5. Handle multiple `ContextSource`s, empty bases, environment changes, and misconfigured bases.
6. Write tests for DN composition, mapping, and group operations involving `member`.
7. Apply escaping, data scope limits, and ACLs without treating base DN retrieval as an authorization mechanism.

## 2. What Is the Base DN and How Does It Affect LDAP Operations?

Consider a simple directory tree:

~~~text
dc=example,dc=org                          ← configured base DN
├── ou=people
│   ├── uid=lan
│   └── uid=binh
└── ou=groups
    └── cn=developers
~~~

If `spring.ldap.base=dc=example,dc=org` is configured:

| Concept | Example Value | Where Is It Used? |
|---|---|---|
| **Base DN** | `dc=example,dc=org` | Root to which `ContextSource` LDAP operations are relative |
| **DN relative to base** | `uid=lan,ou=people` | Parameter to `LdapTemplate.lookup(...)`, `bind(...)`, `modifyAttributes(...)`, etc. |
| **Full DN** | `uid=lan,ou=people,dc=example,dc=org` | Complete name in the directory; `member` value referencing a user |
| **Relative search base** | `ou=people` | Specifies where to search within the base when calling `LdapTemplate.search(...)` |
| **RDN** | `uid=lan` | Single naming component of an entry |

An operation such as:

~~~java
Name relativeDn = LdapNameBuilder
        .newInstance("ou=people")
        .add("uid", "lan")
        .build();

Person person = ldapTemplate.lookup(relativeDn, mapper);
~~~

passes only `uid=lan,ou=people` to `LdapTemplate` (above, `mapper` is a `ContextMapper<Person>` or `AttributesMapper<Person>` matching the intended overload).

`ContextSource` knows the base and therefore resolves the entry corresponding to full DN `uid=lan,ou=people,dc=example,dc=org`. If you pass **that full DN directly** to an API expecting a DN relative to the base, processing can produce an invalid DN—for example, appending the base twice—or fail with entry not found.

**Practical rule:** use relative DNs for `LdapTemplate` operations anchored to `ContextSource`; build full DNs only when a business contract or attribute requires them.

## 3. When Do You Actually Need to Know the Base DN?

In many CRUD features, the application **does not need to retrieve the base** because `ContextSource` handles it. Cases requiring a full DN usually appear at system boundaries:

| Scenario | Need to Retrieve Base? | Reason |
|---|---|---|
| Reading `uid=lan,ou=people` with `lookup` | Usually no | `ContextSource` already knows the base |
| Searching people under `ou=people` | Usually no | Search base only needs to be relative |
| Updating `mail` at a relative DN | No | `modifyAttributes` operates relative to context base |
| Writing `member` on `groupOfNames` | **Yes** | Attribute value is the full DN of the member |
| Writing `uniqueMember` on `groupOfUniqueNames` | **Yes** | Attribute syntax requires a DN reference |
| Providing a reference DN to another system | Possibly | External contracts may expect a full DN |
| Displaying a human-readable path to administrators | Possibly | Must distinguish absolute vs. relative DNs |
| Reading a full DN from a `DirContextOperations` that already returns it | Not necessarily | Do not append base again if the value is already absolute |

Retrieving the base DN **does not replace designing the OU structure**, does not place a DN inside an authorized branch, and does not verify the entry actually exists. Building a full DN produces only a **syntactically valid name**; searching, permissions, and referential integrity are separate responsibilities.

## 4. Two Easily Confused APIs: BaseLdapPathAware and BaseLdapNameAware

The lesson title mentions `BaseLdapPathAware`, so it is important to know its history.

| API | Parameter Type | Status | Where to Use? |
|---|---|---|---|
| `BaseLdapPathAware` | `org.springframework.ldap.core.DistinguishedName` | **Deprecated** since Spring LDAP 2.0 | Only for reading and maintaining legacy code |
| `BaseLdapNameAware` | `javax.naming.ldap.LdapName` | Recommended modern API | New Spring LDAP projects |
| `BaseLdapPathSource` | Getter `getBaseLdapName()` | Base provider interface | When reading directly from the context source |
| `BaseLdapPathContextSource` | Combines `ContextSource` and `BaseLdapPathSource` | Interface for base-aware context sources | When wiring the context source object directly |

The **legacy API** signature is:

~~~java
import org.springframework.ldap.core.DistinguishedName;
import org.springframework.ldap.core.support.BaseLdapPathAware;

@Deprecated
class LegacyPersonService implements BaseLdapPathAware {

    private DistinguishedName basePath;

    @Override
    public void setBaseLdapPath(DistinguishedName basePath) {
        this.basePath = basePath;
    }
}
~~~

This example is for recognizing legacy code, **not a recommendation to write new services** with `DistinguishedName`. Classes and methods tied to `DistinguishedName` are deprecated. In new projects, replace it with `BaseLdapNameAware` and use `LdapNameBuilder`.

**Modern API:**

~~~java
import javax.naming.ldap.LdapName;
import org.springframework.ldap.core.support.BaseLdapNameAware;

public class PersonDnService implements BaseLdapNameAware {

    private LdapName basePath;

    @Override
    public void setBaseLdapPath(LdapName basePath) {
        this.basePath = (LdapName) basePath.clone();
    }
}
~~~

Note: both interfaces declare a method named **`setBaseLdapPath`**, yet the parameters have different types. `javax.naming.ldap.LdapName` is a standard Java JNDI type; **there is no `jakarta.naming.ldap.LdapName` package**.

## 5. How Spring Injects the Base into Beans

Having a service implement `BaseLdapNameAware` **is not enough** to receive the base automatically. Spring LDAP requires a **`BaseLdapPathBeanPostProcessor`** in the ApplicationContext to detect beans and invoke `setBaseLdapPath(...)`.

~~~mermaid
sequenceDiagram
    autonumber
    participant APP as Spring ApplicationContext
    participant CS as LdapContextSource
    participant BPP as BaseLdapPathBeanPostProcessor
    participant SVC as PersonDnService

    APP->>CS: Create ContextSource with LDAP base
    APP->>BPP: Register BeanPostProcessor
    APP->>SVC: Create Spring-managed service
    BPP->>CS: Get base via BaseLdapPathSource
    CS-->>BPP: LdapName base
    BPP->>SVC: setBaseLdapPath(LdapName)
    APP-->>SVC: Bean ready to serve requests
~~~

There are **two requirements**:

1. The receiving bean must be a **Spring-managed bean** (e.g., `@Service` or declared via `@Bean`) and implement `BaseLdapNameAware`.
2. The ApplicationContext must contain a `BaseLdapPathBeanPostProcessor`. The post-processor retrieves the base from a `BaseLdapPathSource`, typically `LdapContextSource`.

Do not instantiate `new PersonDnService()` outside Spring and expect the post-processor to run. When multiple context sources exist, configure which **base source** to use rather than leaving base resolution ambiguous.

### Example Registration via Java Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.BaseLdapPathBeanPostProcessor;

@Configuration(proxyBeanMethods = false)
public class LdapBaseInjectionConfig {

    @Bean
    public static BaseLdapPathBeanPostProcessor
            baseLdapPathBeanPostProcessor() {
        return new BaseLdapPathBeanPostProcessor();
    }
}
~~~

Declaring the post-processor as `static @Bean` avoids instantiating the configuration class early solely to create the post-processor. Some projects already register the post-processor via XML/namespace or existing configuration; check first to avoid duplicate registration.

This example assumes the `ApplicationContext` has exactly **one** matching `BaseLdapPathSource`. If multiple sources exist, see the multi-directory section below.

## 6. Spring Boot Configuration and the Base DN

In Spring Boot with Spring LDAP / Spring Data LDAP dependencies, you can configure:

~~~yaml
spring:
  ldap:
    urls: ${LDAP_URL}
    base: ${LDAP_BASE_DN}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

Test values:

~~~text
LDAP_URL=ldaps://ldap-test.example.org:636
LDAP_BASE_DN=dc=example,dc=org
LDAP_BIND_DN=uid=svc-reader,ou=services,dc=example,dc=org
LDAP_BIND_PASSWORD=<provided-by-secret-manager>
~~~

With standard properties like `spring.ldap.base`, Spring Boot can create the corresponding `LdapContextSource` when auto-configuration applies. The post-processor reads the **effective base of the context source**, eliminating the need to hardcode `dc=example,dc=org` in services.

Notes:

- If the service actually writes groups, a bind account like `svc-reader` must be replaced with an account granted appropriate ACLs for permitted operations; the name `svc-reader` confers no write privileges.
- Connections over LDAPS or StartTLS must verify certificates; never disable TLS verification.
- Dev/test/prod environments may use different bases; the key is that services receive the base from the **context source backing their operations**.
- If no base is configured, the base getter returns an empty LDAP name; DNs passed to `LdapTemplate` must then reflect the corresponding root without arbitrarily appending an assumed suffix.
- Changing secrets or base properties externally does not automatically update running beans unless a proper refresh/recreation mechanism exists. Normally a rollout/restart per operational procedures is needed.

## 7. Complete Example: Building Full DNs with BaseLdapNameAware

The following service is responsible solely for **building DNs**. It does not connect to LDAP directly and can be unit tested independently.

~~~java
package org.example.directory;

import javax.naming.Name;
import javax.naming.ldap.LdapName;

import org.springframework.ldap.core.support.BaseLdapNameAware;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class PersonDnService implements BaseLdapNameAware {

    private LdapName baseLdapPath;

    @Override
    public void setBaseLdapPath(LdapName baseLdapPath) {
        if (baseLdapPath == null) {
            throw new IllegalArgumentException(
                    "Base LDAP path must not be null");
        }

        this.baseLdapPath = (LdapName) baseLdapPath.clone();
    }

    public Name relativePersonDn(String uid) {
        validateUid(uid);

        return LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();
    }

    public Name absolutePersonDn(String uid) {
        if (baseLdapPath == null) {
            throw new IllegalStateException(
                    "Base LDAP path has not been injected");
        }

        return LdapNameBuilder.newInstance(baseLdapPath)
                .add(relativePersonDn(uid))
                .build();
    }

    private static void validateUid(String uid) {
        if (uid == null
                || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }
    }
}
~~~

Example when the base is `dc=example,dc=org` and UID is `lan`:

| Call | Resulting DN |
|---|---|
| `relativePersonDn("lan")` | `uid=lan,ou=people` |
| `absolutePersonDn("lan")` | `uid=lan,ou=people,dc=example,dc=org` |

Here, `LdapNameBuilder.newInstance(baseLdapPath).add(relativePersonDn(uid))` **avoids manual string concatenation**. It operates structurally on the DN and handles RDN representation automatically. `validateUid` enforces the sample application's identifier policy, while the builder handles DN escaping. Real systems may adopt a broader UID policy once identity boundaries are defined.

**Lifecycle note:** the service receives the base after Spring post-processes the bean, not inside the constructor. Do not call `absolutePersonDn(...)` in the service's constructor. If you need the base immediately while initializing an immutable object, consider injecting `BaseLdapPathContextSource` directly and reading the base in the constructor (section 11).

## 8. Classic Use Case: Assigning `member` for `groupOfNames`

In standard LDAP schemas, `groupOfNames` has a `member` attribute holding full DNs of its members. Thus, when adding `lan` to a group, you **use two different DN forms**:

- The group's **relative** DN when calling `LdapTemplate.modifyAttributes(...)`.
- The user's **full** DN as the **value** of `member`.

~~~java
package org.example.directory;

import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class GroupMembershipService {

    private final LdapTemplate ldapTemplate;
    private final PersonDnService personDnService;

    public GroupMembershipService(
            LdapTemplate ldapTemplate,
            PersonDnService personDnService) {

        this.ldapTemplate = ldapTemplate;
        this.personDnService = personDnService;
    }

    public void addMember(String groupCn, String uid) {
        if (groupCn == null
                || !groupCn.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid group name");
        }

        Name groupDn = LdapNameBuilder.newInstance("ou=groups")
                .add("cn", groupCn)
                .build();

        String fullMemberDn =
                personDnService.absolutePersonDn(uid).toString();

        ModificationItem addition = new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("member", fullMemberDn));

        ldapTemplate.modifyAttributes(
                groupDn, new ModificationItem[] { addition });
    }
}
~~~

When calling `addMember("developers", "lan")`:

~~~text
Modify operation DN:
  cn=developers,ou=groups
  (relative to dc=example,dc=org)

Value added to member:
  uid=lan,ou=people,dc=example,dc=org
  (full DN)
~~~

This is an **LDAP Modify operation**, not creating a new group. Group `cn=developers` must already exist, have the proper objectClass, allow modifying `member` under ACLs, and not already contain a duplicate member value.

LDAP may return `attributeOrValueExists (20)` when adding an already existing value. For APIs needing idempotent behavior, design explicit handling for "already a member" per policy rather than catching and ignoring every exception.

### Removing One Specific Member DN

~~~java
ModificationItem removal = new ModificationItem(
        DirContext.REMOVE_ATTRIBUTE,
        new BasicAttribute(
                "member",
                personDnService.absolutePersonDn("lan").toString()));

ldapTemplate.modifyAttributes(
        LdapNameBuilder.newInstance("ou=groups")
                .add("cn", "developers")
                .build(),
        new ModificationItem[] { removal });
~~~

The snippet above assumes `ldapTemplate` and `personDnService` are available in the service.

With `groupOfNames`, `member` is a **MUST** attribute in the standard schema. If you remove the last member leaving no `member` values, a schema-enforcing server may reject the operation. Never send `REMOVE_ATTRIBUTE` with no value to wipe all `member` values when you only intend to remove one person.

## 9. DN Ordering and Escaping

LDAP DNs are ordered **most specific RDN first, root portion last**:

~~~text
uid=lan,ou=people,dc=example,dc=org
^ entry  ^ branch  ^ base
~~~

Code should use the builder:

~~~java
Name absolute = LdapNameBuilder
        .newInstance("dc=example,dc=org")
        .add("ou", "people")
        .add("uid", "lan")
        .build();
~~~

And avoid:

~~~java
String unsafe = "uid=" + uid + ",ou=people," + baseString;
~~~

Because commas, plus signs, equals signs, backslashes, and special characters can appear in RDN values, raw string concatenation risks invalid syntax or altering DN structure. `LdapNameBuilder.add("uid", uid)` treats `uid` as the RDN **value** and escapes it when formatting the DN.

**DN escaping differs from LDAP filter escaping.** For example, `(uid=lan*)` is a substring filter, whereas `uid=lan*` is a naming component with its own rules. Use `LdapQueryBuilder` or Spring LDAP's filter APIs when building search criteria from user values; never substitute `LdapNameBuilder` for a filter builder.

### Rules to Avoid Duplicating the Base

Before combining parts, classify the current value:

| Input | Append Base? | Example |
|---|---|---|
| RDN `uid=lan` | Yes, plus relative branch | `uid=lan,ou=people,dc=example,dc=org` |
| Relative DN `uid=lan,ou=people` | Yes, **once** | `uid=lan,ou=people,dc=example,dc=org` |
| Full DN `uid=lan,ou=people,dc=example,dc=org` | **No** | Keep as is |
| DN read from a `member` attribute | Usually **no** if schema stores full DNs | Parse/validate before use |
| Search base `ou=people` for `LdapTemplate.search` | Do not append when context already has base | Use relative search base |

During DN migrations, a user may change OUs or RDNs. A full DN constructed from a UID and an assumed OU layout **does not prove** the entry actually lives there. When an application has multiple OUs or multiple entries with the same UID, use explicit entry lookup, boundary validation, and uniqueness handling.

## 10. Returning Absolute or Relative DNs When Reading Entries?

An `AttributesMapper<T>` receives only `Attributes`, which suits reading `cn`, `mail`, and `uid` but **does not provide the DN automatically**:

~~~java
ldapTemplate.search(
        query().base("ou=people")
                .where("uid").is("lan"),
        (AttributesMapper<String>) attrs ->
                (String) attrs.get("cn").get());
~~~

If you need the DN, use a context-aware mapper or appropriate ODM mapping, such as `ContextMapper<T>` with `DirContextOperations`; verify which method returns the relative name vs. full name in your library version.

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

ContextMapper<Name> dnMapper = context -> {
    DirContextOperations entry =
            (DirContextOperations) context;
    return entry.getDn();
};
~~~

`DirContextOperations.getDn()` is typically used to obtain the entry's DN **relative to the context base**. When you need the full DN, rely on the corresponding Spring LDAP API contract or combine with the known base **exactly once**. Never swap `getDn()` and `getNameInNamespace()` interchangeably without verifying how each behaves in your version.

For an `@Entry` entity:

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
public class DirectoryPerson {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    public DirectoryPerson() {
    }

    // Getters/setters per application and ODM requirements.
}
~~~

Do not rely solely on `@Id Name dn` to assume whether an entity holds a full DN or relative DN in every context. Check the ODM documentation and verify with a test entry when implementing DN-referencing APIs.

## 11. Alternative: Reading Base Directly from ContextSource

If you prefer not to rely on a `BeanPostProcessor`, a service can depend on `BaseLdapPathContextSource` to receive the base in its constructor:

~~~java
package org.example.directory;

import javax.naming.ldap.LdapName;

import org.springframework.ldap.core.support.BaseLdapPathContextSource;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectBaseDnService {

    private final LdapName base;

    public DirectBaseDnService(
            BaseLdapPathContextSource contextSource) {

        this.base = (LdapName)
                contextSource.getBaseLdapName().clone();
    }

    public LdapName fullPersonDn(String uid) {
        return (LdapName) LdapNameBuilder
                .newInstance(base)
                .add("ou", "people")
                .add("uid", uid)
                .build();
    }
}
~~~

In this example, `LdapContextSource` typically implements `BaseLdapPathContextSource`. This approach fits well when dependencies are already explicit and the service does not need an aware interface. You still must **restrict/validate the UID**, control the OU, and ensure the actual context source matches the interface; the concise snippet above focuses on retrieving the base.

### Comparing the Two Modern Approaches

| Criterion | `BaseLdapNameAware` + post-processor | `BaseLdapPathContextSource.getBaseLdapName()` |
|---|---|---|
| Receives base | Setter invoked by framework after bean creation | Service constructor or method |
| Requires registering post-processor | **Yes** | No |
| Service depends directly on ContextSource | No | Yes |
| Ease of instantiating for unit tests | Call setter in test | Pass test/mock context source |
| Multiple context sources | Specify base source in post-processor | `@Qualifier` or explicit wiring to the right source |
| Primary risk | Forgetting post-processor, leaving base uninjected | Injecting the context source of the wrong directory |

Neither approach turns the base DN into an access control mechanism. Whether retrieved via setter or getter, callers must still be constrained by OU, `objectClass`, allowed operations, and ACLs.

## 12. Multiple ContextSources: Choosing the Right Base

An application sometimes connects to multiple directories or naming contexts:

~~~text
peopleContextSource:
  base=dc=people,dc=example,dc=org

partnersContextSource:
  base=dc=partners,dc=example,dc=net
~~~

When multiple `BaseLdapPathSource` beans exist in the ApplicationContext, `BaseLdapPathBeanPostProcessor` may not know which source to pick. Specify the appropriate context source bean name using `setBaseLdapPathSourceName(...)`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.BaseLdapPathBeanPostProcessor;

@Configuration(proxyBeanMethods = false)
public class PeopleBaseConfig {

    @Bean
    public static BaseLdapPathBeanPostProcessor
            baseLdapPathBeanPostProcessor() {

        BaseLdapPathBeanPostProcessor processor =
                new BaseLdapPathBeanPostProcessor();

        processor.setBaseLdapPathSourceName(
                "peopleContextSource");

        return processor;
    }
}
~~~

`peopleContextSource` must be the **actual bean name** providing the LDAP base, not a magic auto-detected Spring Boot string. Verify bean names in your application's Spring configuration.

**Additional design consideration:** a single post-processor configured with `peopleContextSource` supplies that base to **every `BaseLdapNameAware` bean** it processes. If an application simultaneously has services needing bases from **different directories**, one global source cannot distinguish each service's intent. In that case, use constructor injection with `@Qualifier`, or separate factories/services bound to each context source.

### Example Constructor Injection with Qualifier

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;

public PartnerDnService(
        @Qualifier("partnersContextSource")
        BaseLdapPathContextSource partnerContext) {

    this.base = (LdapName)
            partnerContext.getBaseLdapName().clone();
}
~~~

This is an **illustrative constructor snippet** for a `PartnerDnService` class with field `private final LdapName base;`; add the `LdapName` import and concrete methods when implementing. When multiple `LdapTemplate` beans exist, ensure the **base used to build DNs** comes from the exact `ContextSource` used by that business flow's template, not merely a similarly named bean.

## 13. Empty Base, Changing Base, and Different Data Regions

Not every configuration has a fixed base.

### Empty Base Case

If `ContextSource` is configured with no base, `getBaseLdapName()` returns an empty `LdapName`. Then:

~~~text
base = ""
relativePersonDn("lan") = uid=lan,ou=people
absolutePersonDn("lan") = uid=lan,ou=people
~~~

Note that "absolute" here is only the result of combining `base + relativeDN` in the application. If the actual directory has naming context `dc=example,dc=org` and requires DNs beneath it, configure the base/branch properly; never assume `uid=lan,ou=people` is the full DN of a production entry.

### Changing Base Across Environments

For example:

~~~text
Dev:  dc=dev,dc=example,dc=org
Test: dc=test,dc=example,dc=org
Prod: dc=example,dc=org
~~~

If you hardcode `dc=example,dc=org` into `member` or DN-building code, the application in the test environment could write references pointing to a **different** naming context. Using `BaseLdapNameAware` or the context source getter lets services pick up the effective environment base, reducing duplicated configuration.

However, if the application serves multiple directories or tenants with different bases **inside the same process**, a single fixed base field captured at bean initialization cannot serve every request. Route to the proper context source and base per tenant in your design, rather than mutating a singleton's setter from concurrent threads/requests.

### Runtime Configuration Refresh

`setBaseLdapPath(...)` is normally invoked by the post-processor during bean initialization, **not as a live base-update channel**. If the base or topology changes after startup, coordinate bean refresh/recreation along with related pools/templates or restart per deployment policy. Updating a string in a secret manager does not automatically update an `LdapName` cached inside an already-initialized singleton.

## 14. LdapRepository, @Entry, and Base Path

Spring Data LDAP provides ODM with `@Entry` and repositories:

~~~java
@Entry(
    base = "ou=people",
    objectClasses = { "top", "person",
            "organizationalPerson", "inetOrgPerson" }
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

    // Appropriate constructors/getters/setters.
}
~~~

Here:

- `spring.ldap.base` sets the **ContextSource root**, e.g., `dc=example,dc=org`.
- `@Entry(base="ou=people")` describes the entity's branch within the context base.
- `@Id` represents the entry's DN under ODM.
- `LdapRepository<PersonEntry>` operates using the corresponding repository and context source configuration.

Do not equate the `@Entry` base with the `ContextSource` base. In the example, the person's full DN is:

~~~text
uid=lan,ou=people,dc=example,dc=org
         ^ @Entry   ^ ContextSource base
~~~

When an entry needs a `member` value as a full DN, you must account for both **the entry's branch** and **the context base**, not just call `getBaseLdapName()` and omit `ou=people`.

### When Is a Repository Enough, and When Do You Need LdapTemplate?

Repositories fit reading and writing entities using a designed ODM mapping. `LdapTemplate` is often more convenient when modifying a single value in a multi-valued attribute, writing `member` directly, loading only a few attributes, or controlling DNs precisely.

Do not call `repository.save(...)` on a partially loaded entity and expect all other attributes to remain untouched. When managing `member` or `telephoneNumber`, use deliberate `ModificationItem` operations and test multi-valued data carefully.

## 15. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `baseLdapPath == null` in service | Forgot `BaseLdapPathBeanPostProcessor` or instantiated service with `new` | Register post-processor, use a Spring-managed bean, or inject context source directly |
| `ClassCastException` with base type | Confused `DistinguishedName` and `LdapName` | Use `BaseLdapNameAware` with `LdapName` |
| `NoSuchObject (32)` on lookup | Passed full DN to an API expecting a relative DN; duplicated base | Check effective DN and how `ContextSource` applies base |
| Group rejects member | `member` holds relative DN missing suffix | Build full DN from base + relativeDN |
| Adding group member fails | Duplicate value, ACL, invalid DN, or wrong group schema | Check `member`, `groupOfNames`, permissions, and LDAP code |
| Works in dev, fails in test | Base hardcoded in service | Read effective base from context source |
| Multiple LDAP sources, wrong base picked | Post-processor source not specified | Configure `setBaseLdapPathSourceName` or `@Qualifier` |
| Unit tests pass, integration tests fail | Unit tests only compare DN strings without hitting server | Test reads/Modifies against an isolated real directory |
| Full DN has two `dc=...` suffixes | Base appended twice | Distinguish relative vs. full DN; test resulting string |
| Error with names containing commas or special chars | Raw string concatenation for DN | Use `LdapNameBuilder.add(attribute, value)` |
| Failure after OU change or rename | Member DN references in groups did not update automatically | Follow a DN change workflow and update references |
| Service gets new base while template uses old base | Unsynchronized configuration refresh | Recreate context/template/service consistently |

**Diagnostic order:** verify `spring.ldap.base` → verify the `BaseLdapPathSource` bean → verify the DN value and type passed to the method → verify objectClass/ACL → test against a test directory. Avoid catching all exceptions and assuming `NoSuchObject` always means the entry does not exist.

## 16. Unit Testing DN Composition

The most important unit test proves that **base + relative DN** is structured properly, never duplicated, and environment-independent.

~~~java
import javax.naming.Name;
import javax.naming.ldap.LdapName;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PersonDnServiceTest {

    @Test
    void combinesBaseAndRelativeDnExactlyOnce() throws Exception {
        PersonDnService service = new PersonDnService();
        service.setBaseLdapPath(
                new LdapName("dc=example,dc=org"));

        Name relative = service.relativePersonDn("lan");
        Name absolute = service.absolutePersonDn("lan");

        assertEquals(
                new LdapName("uid=lan,ou=people"),
                relative);

        assertEquals(
                new LdapName(
                        "uid=lan,ou=people,dc=example,dc=org"),
                absolute);
    }

    @Test
    void rejectsInvalidUid() throws Exception {
        PersonDnService service = new PersonDnService();
        service.setBaseLdapPath(
                new LdapName("dc=example,dc=org"));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.absolutePersonDn("lan,ou=admins"));
    }

    @Test
    void failsFastWhenBaseWasNotInjected() {
        PersonDnService service = new PersonDnService();

        assertThrows(
                IllegalStateException.class,
                () -> service.absolutePersonDn("lan"));
    }

    @Test
    void usesTestEnvironmentBase() throws Exception {
        PersonDnService service = new PersonDnService();
        service.setBaseLdapPath(
                new LdapName("dc=test,dc=example,dc=org"));

        assertEquals(
                new LdapName(
                    "uid=lan,ou=people,dc=test,dc=example,dc=org"),
                service.absolutePersonDn("lan"));
    }
}
~~~

`LdapName.equals(...)` compares name structure using JNDI semantics rather than custom string concatenation. This test does not connect to LDAP and verifies only Java composition/validation; **it does not prove the entry exists, that the server accepts the DN, or that group membership was updated**.

If the application allows UIDs with valid commas or Unicode characters, add round-trip escaping tests with `LdapNameBuilder`. The example uses a strict regex to separate policy validation from RDN encoding.

## 17. Integration Testing: Bean Injection and Group Membership

An integration test suite should verify **both base injection and real LDAP operations**. Environment layout:

~~~text
dc=test,dc=example,dc=org
├── ou=people
│   └── uid=lan
└── ou=groups
    └── cn=developers
~~~

Required data:

- User `uid=lan` with `objectClass: inetOrgPerson` and schema-required MUST attributes `cn`/`sn`.
- Group `cn=developers` with `objectClass: groupOfNames` and at least one schema-valid `member`.
- `ContextSource` configured with base `dc=test,dc=example,dc=org` and a bind account with required ACLs.
- `BaseLdapPathBeanPostProcessor` registered in the Spring context.

### Verifying Base Injection on a Spring Bean

~~~java
import javax.naming.ldap.LdapName;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
@ActiveProfiles("test")
class BasePathInjectionIntegrationTest {

    @Autowired
    private PersonDnService personDnService;

    @Test
    void buildsFullMemberDnFromConfiguredBase()
            throws Exception {

        assertEquals(
                new LdapName(
                    "uid=lan,ou=people,dc=test,dc=example,dc=org"),
                personDnService.absolutePersonDn("lan"));
    }
}
~~~

This test requires the bean to be Spring-managed and the `test` profile to use the matching base. If the Spring context defines multiple context sources, specify the target source or switch to direct injection as shown in section 12.

### Verifying `member` Is Actually Written

After running `GroupMembershipService.addMember("developers", "lan")`, call `LdapTemplate.lookup(...)` on the group's **relative** DN to read `member` and verify it contains the **full DN**. If the group already had members from other fixtures, verify those values are still present; adding one value must not turn into a full attribute REPLACE.

Additional test matrix:

| Scenario | Input | Expected Outcome |
|---|---|---|
| Single base | Only one `LdapContextSource` | Injected properly |
| Post-processor not registered | Service implements `BaseLdapNameAware` | Base is not injected automatically; fails fast per code |
| Multiple bases | Two context sources | Explicitly selects the right source |
| Empty base | No base configured | Intentional DN policy applied |
| Relative DN | `uid=lan,ou=people` | `LdapTemplate.lookup` finds the entry under base |
| Full DN as `member` | DN includes base exactly once | Server accepts value per schema/ACL |
| Add duplicate member | Value already exists | Error or idempotent response per contract |
| Remove last member | `groupOfNames` with one member left | Server may reject due to MUST |
| Renamed DN | Member DN changed | Group references must be updated per chosen mechanism |
| Missing ACL | Bind account cannot modify group | Operation fails; privileges not silently broadened |

**Never run Add/Remove tests against a production directory.** In staging, use isolated fixtures and credentials; always use LDAPS/StartTLS with certificate verification and minimal permissions.

## 18. Data Safety and Security Boundaries

Retrieving the base DN is not an authorization mechanism. A service could still construct a DN under `ou=admins` if it accepts arbitrary OUs from clients, even with the right base. Therefore:

1. **Fix or allowlist valid branches.** For example, `ou=people` for users and `ou=groups` for groups; never let requests pick arbitrary absolute DNs.
2. **Use DN builders.** Never concatenate commas or equals signs from untrusted input.
3. **Align ACLs.** The service account should only have permissions needed on the respective OUs. Passing a valid DN to `LdapTemplate` does not bypass ACLs.
4. **Limit exposed API data.** Full DNs can reveal organizational/OU structure; return them only when genuinely required by the contract and authorized for the caller.
5. **Never log secrets.** Never write bind passwords or sensitive raw `Attributes` to traces. DNs and UIDs may also constitute personal data and must be protected per policy.
6. **Protect transport.** Bind and perform data operations over LDAPS or StartTLS with TLS verification.
7. **Verify entry existence when required.** Formatting a full DN string does not prove the user/group exists in the directory; if business rules require valid references, verify with lookup/scope/ACL accordingly.
8. **Never mutate a singleton's base per request.** For multi-tenant apps, use explicit context/factory routing per data region with thorough tests.
9. **Never use an empty base to bypass scope limits.** Select the directory naming context and search scope per business requirements.

When combining with Spring Security LDAP, distinguish the **service account's bind DN** from the DN of the user being authenticated. A full DN constructed for `member` does not grant permissions or prove the user has authenticated.

## 19. Practice Exercise

**Context:** a Spring Data LDAP application stores users under `ou=people` and groups under `ou=groups`, with different `ContextSource` bases in dev/test/prod. The development team must add employees to `groupOfNames` without hardcoding the `dc=...` suffix.

Perform the following:

1. Configure `spring.ldap.base` via environment properties, using a test LDAP directory with base `dc=test,dc=example,dc=org`.
2. Create a `PersonDnService` bean implementing `BaseLdapNameAware`.
3. Register `BaseLdapPathBeanPostProcessor`; explain why implementing the interface alone is insufficient.
4. Implement `relativePersonDn("lan")` and `absolutePersonDn("lan")` with `LdapNameBuilder`; compare the outputs.
5. Write unit tests for different dev/test/prod bases and for the uninjected-base case.
6. Use `LdapTemplate.lookup(relativeDn, ...)` to read the user from the test directory.
7. Use `GroupMembershipService.addMember(...)` to write the full DN into `member`, read it back, and verify existing members are preserved.
8. Intentionally trigger an error by passing a full DN to an operation expecting a relative DN; observe how the API/provider responds and explain why a clear contract matters.
9. Define two `ContextSource` beans in a Spring test context and configure `baseLdapPathSourceName`; explain why a singleton post-processor is unsuitable when different services need different bases.
10. Replace the implementation with constructor injection of `BaseLdapPathContextSource` and compare pros and cons.
11. Add a test for DNs with special characters using `LdapNameBuilder`, distinguishing DN escaping from LDAP filter escaping.
12. Remove a `member` value in the test directory and verify `groupOfNames` policy prevents removing the MUST attribute completely.
13. Explain when an API should return a full DN, when it should return a stable UID, and the risks when a DN changes due to rename/move.

**Completion criteria:** you retrieve the base from the right `ContextSource`, distinguish relative vs. full DNs, use the full DN properly in `member`, avoid duplicating base, avoid unsafe DN/filter string concatenation, and verify operations against a test directory.

## 20. Summary and References

**`BaseLdapPathAware` is the historical API for Spring to inject the base DN into beans, now deprecated; modern applications should use `BaseLdapNameAware` with `LdapName`.** For automatic injection to work, the bean must be Spring-managed and `BaseLdapPathBeanPostProcessor` must be registered. If you prefer explicit wiring, obtain the base from `BaseLdapPathContextSource.getBaseLdapName()`.

For most `LdapTemplate` operations, **keep DNs relative** because `ContextSource` already knows the base. Construct **full DNs** only when data or external systems require them, such as `member` in `groupOfNames`. Use `LdapNameBuilder`, enforce OU boundaries, validation, ACLs, and schemas, and avoid duplicating the base or treating a full DN as authorization.

Official references:

- [Spring LDAP — Configuration / Obtaining a Reference to the Base LDAP Path](https://docs.spring.io/spring-ldap/reference/configuration.html): explains relative DNs, `BaseLdapNameAware`, and `BaseLdapPathBeanPostProcessor`.
- [BaseLdapPathAware API (deprecated)](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/BaseLdapPathAware.html): legacy interface using `DistinguishedName`.
- [BaseLdapNameAware API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/BaseLdapNameAware.html): `setBaseLdapPath(LdapName)`.
- [BaseLdapPathSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/BaseLdapPathSource.html): `getBaseLdapName()` and other getters.
- [BaseLdapPathContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/BaseLdapPathContextSource.html): base-providing context source.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): ODM, `@Entry`, `LdapRepository`, and mapping limits.
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN representation and escaping.
- [RFC 4515 — LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515): filter escaping, distinct from DNs.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511): Search, Modify, and entry identification.
