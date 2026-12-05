# NameAwareAttributeMapper and DN-Aware Mapping in Spring LDAP

When reading LDAP, applications typically convert an entry into a DTO or domain object: extracting **uid**, **cn**, and **mail** from attributes and returning a Java object. This suffices for read-only display screens. However, when you need to update, delete, change a DN, distinguish users with the same name in different OUs, or store a link to an entry, the mapped object also needs that entry's **Distinguished Name (DN)**.

The topic **NameAwareAttributeMapper and DN-aware mapping** in the **Resolvers and Accessors** chapter covers **mapping both the DN and attributes** rather than retrieving attributes alone. With **SPRING_LDAP**, the standard approach is using **ContextMapper** and **DirContextOperations/DirContextAdapter**, or creating a custom adapter taking two parameters **(Attributes, Name)** if you want to reuse attribute-only mapper styles.

> **API Name Distinction:** In the public Javadoc of common/current Spring LDAP versions, there is no standard interface named **NameAwareAttributeMapper**. Do not import a hypothetical class such as **org.springframework.ldap.core.NameAwareAttributeMapper**. It is either a conceptual name or a project-defined interface. Spring LDAP does have **NameAwareAttribute** and **NameAwareAttributes**, but those are helper classes supporting *DN-typed attribute values* inside **DirContextAdapter**, **not** a mapper receiving the entry's DN.

## 1. Why Is AttributesMapper Not Enough When You Need the DN?

Suppose the directory contains two entries:

~~~text
uid=an,ou=engineering,ou=people,dc=example,dc=org
uid=an,ou=sales,ou=people,dc=example,dc=org
~~~

If an API only maps **uid=an**, both may become indistinguishable objects. If you need to delete an entry and the application guesses the DN from **uid**, it might pick the wrong branch.

**AttributesMapper<T>** in Spring LDAP has the signature:

~~~java
T mapFromAttributes(Attributes attributes) throws NamingException;
~~~

It receives the **Attributes** of each search result, with no DN parameter. A mapper might return:

~~~java
(AttributesMapper<String>) attrs ->
        String.valueOf(attrs.get("cn").get());
~~~

With only these parameters, however, the mapper is **not guaranteed** to know which OU the entry belongs to. A DN is **the entry's identifier in the LDAP tree**, not a regular attribute named **dn** guaranteed to appear in **Attributes**. Some directories provide operational attributes like **entryDN**, though support, ACLs, and retrieval rules vary; it should not be relied on as a general way to reconstruct the DN.

| Mapping Approach | What the Mapper Receives | When to Use |
| --- | --- | --- |
| **AttributesMapper<T>** | Entry's **Attributes** | DTO only contains attribute data; DN is not needed. |
| **ContextMapper<T>** | Context object, typically **DirContextAdapter** by default | Need **DN + attributes**, or want to use **DirContextOperations** accessors. |
| **Custom NameAwareAttributeMapper<T>** | **Attributes + Name** extracted from the context by an adapter | Want to keep attribute-based mapping logic while explicitly receiving the DN. |

Choose a mapper only after clarifying your requirements; switching from AttributesMapper to ContextMapper primarily **preserves identity metadata**, and does not automatically make a search unique or concurrency-safe.

## 2. Relative DN vs. Absolute DN Have Different Meanings

Suppose **ContextSource** is configured with base DN:

~~~text
dc=example,dc=org
~~~

The application calls **LdapTemplate.search(...)** with search base **ou=people**. A result can be represented as:

~~~text
Full DN (absolute DN):
  uid=an,ou=engineering,ou=people,dc=example,dc=org

DN relative to ContextSource base:
  uid=an,ou=engineering,ou=people

Relative search base:
  ou=people
~~~

With **DirContextOperations**, two accessors are worth remembering:

- **getDn():** returns a **javax.naming.Name** relative to the **ContextSource base LDAP path**; it is not by default just the **uid=an** part or relative to the search base **ou=people**.
- **getNameInNamespace():** returns the full DN string in the namespace according to the directory/provider context, commonly used when full LDAP identity is required, such as comparing member DNs or performing bind authentication.

Display example (assuming the ContextSource and directory above):

~~~text
ctx.getDn()               -> uid=an,ou=engineering,ou=people
ctx.getNameInNamespace()  -> uid=an,ou=engineering,ou=people,dc=example,dc=org
~~~

Do not append the base DN twice. If you need to construct a new DN, use **LdapName** or **LdapNameBuilder** instead of concatenating user-provided strings. If the **ContextSource** base changes or the environment changes, a relative DN can change meaning; clearly document which kind of DN is stored in DTOs, caches, and APIs.

## 3. Standard Example: ContextMapper Retrieving Both DN and Attributes

The snippet below uses **LdapTemplate** with **DefaultDirObjectFactory** (Spring LDAP's common default configuration). A search result is turned into a **DirContextAdapter**, exposed via the **DirContextOperations** interface. The example uses Java 17+ to represent the DTO as a **record**.

~~~java
import java.util.List;
import javax.naming.Name;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class PersonDirectory {
    private final LdapTemplate ldapTemplate;

    public PersonDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    // Keep both DN forms so callers do not have to guess the path.
    public record PersonEntry(
            Name relativeDn,
            String absoluteDn,
            String uid,
            String cn,
            String mail) { }

    private static final ContextMapper<PersonEntry> MAPPER = object -> {
        DirContextOperations entry = (DirContextOperations) object;

        // Clone Name so the DTO owns a copy and avoids mutating the adapter's Name.
        Name dn = (Name) entry.getDn().clone();

        return new PersonEntry(
                dn,
                entry.getNameInNamespace(),
                entry.getStringAttribute("uid"),
                entry.getStringAttribute("cn"),
                entry.getStringAttribute("mail"));
    };

    public List<PersonEntry> findPeople() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningObjFlag(true);
        controls.setReturningAttributes(
                new String[] {"uid", "cn", "mail"});
        controls.setTimeLimit(3000); // Per search, in ms.

        return ldapTemplate.search(
                "ou=people", // DN relative to ContextSource base
                "(&(objectClass=inetOrgPerson)(uid=*))",
                controls,
                MAPPER);
    }
}
~~~

This example returns the exact DN of **each entry**, even when searching across multiple child OUs. If results contain two people with the same **uid** in different branches, the **relativeDn** field still distinguishes them.

**How it works:**

1. **SearchControls.SUBTREE_SCOPE** allows searching inside child OUs under **ou=people**. Choose a scope appropriate for the problem; avoid searching the entire domain when only one OU is needed.
2. **setReturningObjFlag(true)** enables receiving the context object for **ContextMapper** in the search overload that accepts **SearchControls**; **DefaultDirObjectFactory** typically produces **DirContextAdapter**. If the project overrides the object factory, check the object type before casting.
3. **entry.getDn()** retrieves a name usable in subsequent **LdapTemplate** operations sharing the **ContextSource base**; **getNameInNamespace()** provides the full DN.
4. **getStringAttribute(...)** accesses single-valued attributes. The **mail** attribute may be absent, so the mapper must tolerate **null** if business rules allow it. For multi-valued attributes, use **getStringAttributes(...)** or an appropriate accessor.
5. **setReturningAttributes(...)** requests only the necessary attributes to reduce transfer overhead, and **does not remove the DN** from the context. Do not include **userPassword**, tokens, or sensitive attributes if the DTO does not need them.

**Limitation:** The mapper returns the current DN **at read time**. If the entry is renamed/moved before the API calls update/delete, the DN stored in the DTO may be stale. For critical write operations, re-verify an immutable identifier, state, and appropriate concurrency rules.

### Looking Up an Entry with a Known DN

If you already have a **Name** relative to the ContextSource base, use **lookup** with the same mapper:

Place the following method **inside the PersonDirectory class** in the example above:

~~~java
public PersonEntry findAtUid(String uid) {
    if (uid == null || !uid.matches("[a-z0-9._-]{1,64}")) {
        throw new IllegalArgumentException("Invalid uid");
    }

    Name personDn = LdapNameBuilder.newInstance()
            .add("ou", "people")
            .add("uid", uid)
            .build();

    return ldapTemplate.lookup(personDn, MAPPER);
}
~~~

This method uses **LdapNameBuilder**, which is already imported in the **PersonDirectory** class.

Here the DN is supplied prior to lookup, yet **ContextMapper** remains useful for applying a consistent mapping rule across both **search** and **lookup**. If **uid=an** actually resides under **ou=engineering,ou=people**, you must look up the exact full DN *relative to ContextSource*, rather than guessing the location.

## 4. Defining a Custom NameAwareAttributeMapper When Two Parameters Are Desired

Sometimes a project has its own DTO mapping library accepting **Attributes** and **Name**. You can create an application-level interface named **NameAwareAttributeMapper<T>** and bridge it to **ContextMapper<T>**. **This is custom application code, not an import from Spring LDAP.**

~~~java
import javax.naming.Name;
import javax.naming.NamingException;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

public final class DnAwareMapping {
    private DnAwareMapping() { }

    // Application-defined interface.
    @FunctionalInterface
    public interface NameAwareAttributeMapper<T> {
        T map(Attributes attributes, Name relativeDn)
                throws NamingException;
    }

    // Adapts the custom mapper into one supported by LdapTemplate.
    public static <T> ContextMapper<T> adapt(
            NameAwareAttributeMapper<T> mapper) {
        return object -> {
            DirContextOperations entry = (DirContextOperations) object;
            Name dn = (Name) entry.getDn().clone();
            return mapper.map(entry.getAttributes(), dn);
        };
    }
}
~~~

Usage:

~~~java
import javax.naming.directory.Attribute;
import org.springframework.ldap.core.ContextMapper;

// Application-defined record type.
record BriefPerson(String relativeDn, String cn) { }

ContextMapper<BriefPerson> mapper = DnAwareMapping.adapt(
        (attrs, dn) -> {
            Attribute cn = attrs.get("cn");
            return new BriefPerson(
                    dn.toString(),
                    cn == null ? null : String.valueOf(cn.get()));
        });

List<BriefPerson> rows = ldapTemplate.search(
        "ou=people",
        "(objectClass=inetOrgPerson)",
        mapper);
~~~

The adapter separates **extracting the DN from the context** from **mapping attributes**. Since **Attributes** does not inherently carry a DN under the **AttributesMapper** contract, the adapter must retrieve **Name** from **DirContextOperations** and must never guess the DN from **cn**, **uid**, or the search filter.

If the goal is solely to map **Attributes** into a DTO without needing the DN, native **AttributesMapper** is simpler. If you need more context information beyond the DN — such as **getStringAttributes(...)**, **getNameInNamespace()**, or referral details — using **ContextMapper** directly is usually clearer than building a custom interface.

## 5. Common Confusions Around the “NameAware” Name

The name **NameAwareAttributeMapper** is easily confused with real APIs:

| Name | Actual Role | Provides the Entry's DN to the Mapper? |
| --- | --- | --- |
| **AttributesMapper** | Maps **Attributes** returned by search/lookup. | **No DN parameter**. |
| **ContextMapper** | Maps a **context object**, typically **DirContextAdapter**. | **Can** retrieve the DN via **DirContextOperations**. |
| **DirContextAdapter** | Wraps attributes, DN, and supports attribute change tracking. | **Yes**, via **getDn()** and **getNameInNamespace()**. |
| **NameAwareAttribute** | Supports handling **Name as an attribute value**, such as a member DN. | **Not a mapper**. |
| **NameAwareAttributes** | Attribute container supporting **NameAwareAttribute**, used inside the adapter. | **Not a mapper**. |
| **LdapAttributes** | Attributes subclass adding a DN field and **getName()** API when used. | Only when the received object is actually of that type and name was assigned; **do not assume arbitrary Attributes behave this way**. |
| **LdapName / Rdn** | Parses, compares, and builds structured DNs/RDNs. | Name representation types, not mapping callbacks. |

**NameAwareAttribute** is especially helpful for the **member** attribute in LDAP groups: values **cn=An,ou=people,dc=example,dc=org** and **CN=An, OU=people, DC=example, DC=org** may represent the same DN. When modifying a group via **DirContextAdapter**, passing a **Name** (e.g., **LdapName**) rather than a raw string into **addAttributeValue(...)** allows DN values to be compared according to the adapter's rules. This is **different** from needing to know the DN of the **mapped entry**.

## 6. Parsing DNs as Structures, Not with split()

DNs use commas to separate **RDNs**, but commas can also appear *inside escaped values*. A **multi-valued RDN** also uses plus signs to join multiple AVAs in the same RDN:

~~~text
cn=An\, Binh+uid=an,ou=people,dc=example,dc=org
~~~

To extract the leaf RDN, use JNDI's **LdapName/Rdn**:

~~~java
import javax.naming.directory.Attributes;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

LdapName dn = new LdapName(
        "cn=An\\, Binh+uid=an,ou=people,dc=example,dc=org");

Rdn leaf = dn.getRdn(dn.size() - 1);
Attributes namingParts = leaf.toAttributes();

System.out.println(leaf.size());              // 2 AVAs in the leaf RDN
System.out.println(namingParts.get("cn").get());  // An, Binh
System.out.println(namingParts.get("uid").get()); // an
~~~

**Note on Java strings:** **\\,** in a string literal produces **\,** in the DN, meaning the comma belongs to the **cn** value rather than acting as an RDN separator. Avoid writing **dn.split(",")** or **dn.split("+")** yourself to extract uid/OU.

If an **Rdn** contains multiple AVAs, use **toAttributes()** to read every component. Depending on the case, **Rdn.getType()/getValue()** reflects only one AVA and is unsuitable for reading all attributes of a multi-valued RDN. Do not assume every DN has **uid** as its leaf RDN; schemas may use **cn**, **mail**, or composite RDNs.

## 7. Storing and Using the DN Properly After Mapping

DNs are very useful in DTOs, but application layers must agree on their **meaning and lifecycle**:

**When reading and displaying:** You may store **relativeDn** to call back through **LdapTemplate** using the same ContextSource, or **absoluteDn** for controlled display/logging and full LDAP references. Consider returning a separate **stable business ID** (e.g., employee ID) so the UI does not treat the DN as a permanent key.

**When updating/deleting:** Use the mapped DN as a starting point, keeping in mind **rename/move** can change the DN. Verify the true identity (e.g., **entryUUID** if supported by the server, or an immutable schema ID), permissions, and state before writing. **Lookup followed by modify** involves two LDAP operations with a race window; when atomic preconditions are needed, use server-supported mechanisms such as **Assertion Control** or appropriate concurrency rules.

**When storing group references:** The **member** attribute typically requires the full DN in the namespace, not a DN relative to ContextSource. If an entry's DN changes, group references may need updating depending on server capabilities. Do not assume every directory automatically maintains referential integrity.

**When caching:** Cache keys based on DN can become stale after a rename/move or base change. If the organization supports an immutable ID, consider caching by that ID and storing the current DN as refreshable data. Do not use **cn** or **uid** alone as a unique identifier when system-wide uniqueness is not guaranteed.

**When logging and securing:** DNs can contain personal names, emails, or organizational structures. Log only what is necessary; enforce ACLs, authentication, and **LDAPS/StartTLS** per configuration. Never accept an arbitrary DN from a client and pass it directly to **unbind(...)** or **modifyAttributes(...)**; validate the managed branch and application authorization.

## 8. Exception Handling and Limitations of Mapped Data

| Scenario | How to Handle |
| --- | --- |
| **Requested attribute not found** | Accessors may return **null**; define required vs. optional attributes, check schema and ACLs. |
| **Multi-valued attribute** | Use **getStringAttributes(...)** or object-value APIs; do not take only the first element and treat it as complete. |
| **Custom DirObjectFactory** | **ContextMapper** receives an Object other than **DirContextAdapter**; adjust the mapper/configuration before casting. |
| **Invalid DN in external input** | Use **LdapName/Rdn** and reject malformed input; distinguish DN escaping from filter escaping. |
| **Entry renamed/moved after reading** | The DN in the DTO is stale; re-lookup by durable ID or handle the conflict. |
| **Referrals or multiple naming contexts** | **getNameInNamespace()** and referral behavior depend on provider/server; verify target and permission scope. |
| **Two entries with the same uid in two OUs** | Use full DNs and/or unique business IDs; do not merge two results under a non-unique uid. |
| **Insufficient permission to read attributes** | LDAP may omit data or return ACL errors; the mapper must not infer hidden values. |

If the application uses **LdapClient** instead of **LdapTemplate**, the idea remains the same: select the **map(ContextMapper<T>)** variant to obtain the context containing the DN rather than only **map(AttributesMapper<T>)**. Exact builder APIs may vary by version; do not assume **AttributesMapper** has a DN parameter that the interface lacks.

## 9. Test Scenarios

| Scenario | Expected Outcome |
| --- | --- |
| **SUBTREE_SCOPE** search with identical uid across two different OUs | Two DTOs preserve two distinct **relativeDn/absoluteDn** values. |
| ContextSource with base **dc=example,dc=org** | **getDn()** is relative to that base; **getNameInNamespace()** reflects the full DN per provider. |
| Search base **ou=people** and entry resides in a child OU | Mapper does **not** strip **ou=engineering** from the DN. |
| **mail** attribute is absent | Mapper handles **null** per DTO contract. |
| Mapper uses **ContextMapper** with **setReturningObjFlag(true)** | Receives context from DefaultDirObjectFactory and reads DN/attributes. |
| Replaced with custom **DirObjectFactory** | Tests verify the object type passed into ContextMapper; no blind casting. |
| DN contains escaped comma and a two-AVA RDN | **LdapName/Rdn** parses every component accurately. |
| Group update uses **Name** as member value | Does not generate redundant modifications merely from DN string formatting differences, per adapter/server behavior. |
| Entry changes DN after application saves DTO | Write layer detects stale DN and handles via identity/concurrency rules. |
| LDAP returns sensitive attributes or lacks permissions | DTO contains only permitted attributes; protected data is not logged. |

Unit tests can instantiate sample **DirContextAdapter** objects to test **ContextMapper** and a custom **NameAwareAttributeMapper** adapter. Integration tests require a compatible LDAP server to verify **getNameInNamespace()**, behavior across differing base DNs, search scopes, ACLs, and actual rename/move operations.

## Key Takeaways

**DN-aware mapping** means the mapped result retains the **LDAP identifier** alongside the entry's attributes. **AttributesMapper** only receives **Attributes**; to obtain the DN of each search result in Spring LDAP, use **ContextMapper** together with **DirContextOperations.getDn()** or **getNameInNamespace()**. If you want a **NameAwareAttributeMapper** API, **define the interface and adapter yourself** with **(Attributes, Name)** inputs, as it is not a standard mapper interface published in Spring LDAP's Javadoc. Always distinguish relative DNs from full DNs, parse DN structures with **LdapName/Rdn**, and verify identity and ACLs prior to write operations.

## References

- [Spring LDAP – AttributesMapper API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/AttributesMapper.html).
- [Spring LDAP – ContextMapper API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/ContextMapper.html).
- [Spring LDAP – DirContextOperations API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/DirContextOperations.html).
- [Spring LDAP – Simplifying Attribute Access and Manipulation with DirContextAdapter](https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html).
- [Spring LDAP – NameAwareAttribute API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/NameAwareAttribute.html).
