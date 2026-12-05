# Reading Single-Valued or Multi-Valued Attributes

In **Spring Data LDAP**, search results are LDAP directory **entries**, mapped to Java objects using **repositories** and Spring LDAP's Object-Directory Mapping (ODM) mechanism. Not every LDAP attribute corresponds to a single string: the same entry may have one **uid** value, multiple **mail** values, multiple **objectClass** values, or a **member** set containing the DNs of group members. If an application reads only the first value, it can drop data or misinterpret query results.

This lesson belongs to the **Result Mapping** chapter and focuses on distinguishing single-valued and multi-valued attributes; safely reading them using JNDI **Attributes/Attribute**, Spring LDAP **AttributesMapper/DirContextOperations**; and mapping them to **String**, **List**, **Set**, or **Set<Name>** in Spring Data LDAP. The examples use an illustrative LDAP tree and explain missing attributes, ACL restrictions, binary types, value ordering, and testing against a real directory.

## 1. What is an LDAP attribute?

LDAP organizes data into a tree of entries called the **Directory Information Tree (DIT)**. Each entry is identified by a **Distinguished Name (DN)** and contains attribute name/value pairs. Attributes belong to the LDAP schema, not SQL columns.

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=linh
│   └── uid=an
└── ou=groups
    └── cn=developers
~~~

An example employee entry in **LDIF** format:

~~~ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
mail: linh.work@example.org
~~~

And a group entry:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=people,dc=example,dc=org
member: uid=an,ou=people,dc=example,dc=org
~~~

In the data above, the user entry has **one uid value** and **two mail values**; the group entry has **two member values**. **objectClass** is also a multi-valued attribute. The **member** attribute of **groupOfNames** holds **full DNs**, unlike a simple uid identifier.

### 1.1. Distinguishing "currently has one value" from "SINGLE-VALUE"

The fact that an attribute currently has only one value in an entry **does not prove that the schema enforces it as single-valued**. The schema may allow adding more values. Conversely, an attribute declared **SINGLE-VALUE** in the schema can store at most one valid value per entry.

| Case | Interpretation | Java Representation |
| --- | --- | --- |
| One value currently present | For example **uid: linh**; check the schema before concluding whether more values can be added | **String**, if business logic only needs one |
| Multiple values currently present | For example two **mail** lines for one person | **List<String>**, **Set<String>**, or array |
| Multiple DNs | Two **member** lines of a group | **Set<Name>**, **Set<String>**, or list of parsed DNs |
| Attribute not returned | **mail** missing from search results | Could be missing data, not requested, blocked by ACL, or a mapping bug |
| Binary value | For example **jpegPhoto** | **byte[]**, do not cast to **String** |

**The schema** defines syntax, matching rules, which objectClasses may use an attribute, **MUST/MAY** attributes, and single-value vs. multi-value constraints. **ACLs** determine which attributes a bind identity is allowed to search or read. Thus, what gets read into a list depends not only on the Java class, but also on LDAP server configuration.

## 2. Three layers of result mapping in a Spring application

~~~mermaid
flowchart TD
    A["LDAP SearchResult: DN + attributes"] --> B["JNDI Attributes / Attribute"]
    B --> C["Spring LDAP: AttributesMapper, ContextMapper, DirContextOperations"]
    C --> D["Spring Data LDAP: @Entry, @Attribute, @Id"]
    D --> E["Java domain object: String, Set<String>, Set<Name>"]
    F["Schema + ACL + requested attributes"] -. "Determines returned values" .-> A
~~~

| Layer | Common APIs | Purpose |
| --- | --- | --- |
| **JNDI** | **javax.naming.directory.Attributes**, **Attribute**, **NamingEnumeration** | Reading attribute names, single values, or enumerating all values |
| **Spring LDAP** | **LdapTemplate.search(...)** with **AttributesMapper** | Explicitly controlling how **Attributes** are converted into DTOs |
| **Spring LDAP** | **ContextMapper**, **DirContextOperations** | Reading attributes via helpers while also retrieving the DN |
| **Spring Data LDAP / ODM** | **@Entry**, **@Attribute**, **@Id**, **LdapRepository** | Mapping multiple entries into Java entities through a repository |

**JNDI** is part of the JDK (**java.naming** module). Even in Spring Framework 6+ and modern Spring Boot, its package remains **javax.naming**, not **jakarta.naming**. The proper ODM annotations belong to **org.springframework.ldap.odm.annotations**, even if a project also uses other Spring Data modules.

## 3. Reading attributes with JNDI: Attributes and Attribute

For an entry found via **DirContext.search(...)**, **SearchResult.getAttributes()** provides an **Attributes** object. Each attribute inside is an **Attribute**:

~~~java
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

// 'result' is a SearchResult obtained from a JNDI query.
Attributes attributes = result.getAttributes();
Attribute uid = attributes.get("uid");
Attribute mails = attributes.get("mail");
~~~

Distinctions:

- **Attributes.get("uid")** returns an **Attribute**, or **null** if that name is not present in the returned attribute set.
- **Attribute.get()** returns one of the attribute's values; for an unordered multi-valued attribute, this is **not "the primary value"**.
- **Attribute.size()** counts the number of values in one attribute; **Attributes.size()** counts the number of **attributes** in the set.
- **Attribute.getAll()** returns a **NamingEnumeration<?>** containing the values; **Attributes.getAll()** is an enumeration of **Attribute** objects.
- **Attribute.isOrdered()** describes ordering according to the attribute's representation. Many common LDAP attributes have no meaningful order.

### 3.1. Helper to read a single String value

~~~java
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

public final class LdapValues {
    private LdapValues() {}

    public static String firstString(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        if (attribute == null || attribute.size() == 0) {
            return null;
        }

        Object value = attribute.get();
        if (!(value instanceof String text)) {
            throw new IllegalArgumentException(
                "LDAP attribute is not textual: " + name);
        }
        return text;
    }
}
~~~

Example:

~~~java
String uid = LdapValues.firstString(attributes, "uid");
String oneMail = LdapValues.firstString(attributes, "mail");
~~~

Reading **uid** this way makes sense if business logic expects exactly one value. For **mail** with two values, **oneMail** captures only one value and drops the other on the Java side. If a "primary email" is genuinely required, the application must have its own business rule or a dedicated attribute; do not implicitly treat the first value of **mail** as the primary address.

The helper above proactively checks the type before casting. For binary attributes, JNDI may return **byte[]**; casting directly to **String** causes a type error or corrupts the content.

### 3.2. Helper to read **all** String values

~~~java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

public final class MultiValueReader {
    private MultiValueReader() {}

    public static List<String> allStrings(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        if (attribute == null) {
            return List.of();
        }

        List<String> values = new ArrayList<>();
        NamingEnumeration<?> cursor = attribute.getAll();
        try {
            while (cursor.hasMore()) {
                Object value = cursor.next();
                if (!(value instanceof String text)) {
                    throw new IllegalArgumentException(
                        "LDAP attribute is not textual: " + name);
                }
                values.add(text);
            }
        } finally {
            cursor.close();
        }
        return List.copyOf(values);
    }
}
~~~

Example:

~~~java
List<String> emails = MultiValueReader.allStrings(attributes, "mail");
// May contain: ["linh@example.org", "linh.work@example.org"].
// Do not rely on the order of the two elements.
~~~

**NamingEnumeration** may hold resources and should be closed in a **finally** block. **List.copyOf(...)** returns an unmodifiable copy of the read values, preventing accidental mutation of a DTO list. The code uses **Java 17+** for **instanceof** pattern matching; on older Java versions, cast after checking the type.

The helper returns an empty list if the attribute is absent from **Attributes**. That only means **no values were observed in the received result**, not that the entry in the directory definitely lacks this attribute: the search may not have requested it, or an ACL may hide it.

### 3.3. Checking value count and detecting anomalies

A business field that requires exactly one value can be validated:

~~~java
Attribute attr = attributes.get("uid");
if (attr == null || attr.size() != 1) {
    throw new IllegalStateException(
        "Expected exactly one visible uid value");
}
String uid = (String) attr.get();
~~~

This is an **application-level check on observed data**. Whether an attribute is single-valued or multi-valued at the LDAP level is still governed by **the server's schema**. If a required attribute is hidden by ACLs, the application should raise a clear data/permission error rather than filling in a fake value.

## 4. LdapTemplate with AttributesMapper: turning Attributes into DTOs

**AttributesMapper<T>** fits well when the application only needs a few attributes and wants exact control over DTO creation. Below is an example looking up a user by uid and collecting **all** email addresses.

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public record PersonContact(
    String uid,
    String commonName,
    List<String> emails
) {}

public class PersonLookupService {
    private final LdapTemplate ldapTemplate;

    public PersonLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonContact> findByUid(String uid) {
        return ldapTemplate.search(
            query().base("ou=people")
                   .where("uid").is(uid),
            (AttributesMapper<PersonContact>) attrs ->
                new PersonContact(
                    LdapValues.firstString(attrs, "uid"),
                    LdapValues.firstString(attrs, "cn"),
                    MultiValueReader.allStrings(attrs, "mail")
                )
        );
    }
}
~~~

Assuming **ContextSource** has its base set to **dc=example,dc=org**, **query().base("ou=people")** is a relative DN. **query().where("uid").is(uid)** builds a filter with properly escaped values; do not concatenate user input directly into an LDAP filter string.

In this example, **LdapTemplate.search(...)** returns a list of DTOs, even when only one entry is expected. Never assume uid is unique across the entire directory: DN uniqueness, search scope, and uid uniqueness policies are separate concerns. If business logic requires exactly one result, explicitly handle **0**, **1**, or **more than 1** entry.

**Note:** The **LdapValues**, **MultiValueReader**, **PersonContact**, and **PersonLookupService** blocks illustrate types in the same Java package; in an actual project, separate those top-level types into their own files or organize them as nested classes per project conventions.

### 4.1. When to use AttributesMapper?

| Scenario | Is AttributesMapper suitable? |
| --- | --- |
| API only needs uid, cn, and all mail values | Very suitable: concise DTO mapping, easy to control |
| Want to handle missing attributes per business rules | Suitable: decide fallback values or errors yourself |
| Need to work with the result's DN | Use **ContextMapper** to access context details |
| Want CRUD operations on domain entities with repositories | Consider ODM and Spring Data LDAP |
| Binary attributes or specialized conversion needed | Can use a custom mapper with explicit type checking |

## 5. ContextMapper and DirContextOperations: reading one or many strings

**ContextMapper<T>** receives the entry's context, typically represented as **DirContextOperations**. This API provides convenient helpers:

| API | Result and limitations |
| --- | --- |
| **getStringAttribute("cn")** | A single **String**; if multiple values exist, returns only the first, with no guarantee it is primary |
| **getStringAttributes("mail")** | A **String[]** array containing all values; returns **null** if the attribute is absent |
| **getObjectAttribute("jpegPhoto")** | A single **Object** value; must be handled with the right type |
| **getObjectAttributes("jpegPhoto")** | An array of Object values, or **null** if the attribute does not exist |
| **getAttributeSortedStringSet("mail")** | A sorted Set of Strings for presentation/comparison; **null** if the attribute is missing |
| **getDn()** | The entry's DN **relative to the base path** managed by ContextSource |

Example using ContextMapper to retrieve a group's name and all member DNs:

~~~java
import java.util.Arrays;
import java.util.List;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public record GroupView(
    String relativeDn,
    String commonName,
    List<String> memberDns
) {}

public class GroupLookupService {
    private final LdapTemplate ldapTemplate;

    public GroupLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<GroupView> findDevelopers() {
        return ldapTemplate.search(
            query().base("ou=groups")
                   .where("cn").is("developers"),
            (ContextMapper<GroupView>) context -> {
                DirContextOperations entry =
                    (DirContextOperations) context;
                String[] rawMembers = entry.getStringAttributes("member");
                List<String> members = rawMembers == null
                    ? List.of()
                    : List.copyOf(Arrays.asList(rawMembers));

                return new GroupView(
                    entry.getDn().toString(),
                    entry.getStringAttribute("cn"),
                    members
                );
            }
        );
    }
}
~~~

**GroupView.memberDns** keeps all **member** values, while **getStringAttribute("cn")** fits when a group entry is designed to have one display cn. Because LDAP group membership is inherently a set of DNs, do not use array position to infer member priority. **getDn()** is typically a DN relative to ContextSource, whereas **member** values contain full DNs of user entries.

**Null warning:** Per the Spring LDAP API, **getStringAttributes(...)** may return **null** when the attribute is absent; check for null before creating a List/Set. If you want to distinguish between "attribute absent" and "attribute present with no value in the Java representation", also check **entry.attributeExists("mail")**. However, LDAP servers typically do not return empty attributes in search results.

## 6. Repository mapping: String and Set<String>

For applications using **Spring Data LDAP Repository**, Spring LDAP ODM lets you declare mappings directly on the entity:

~~~java
import java.util.Set;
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

    @Attribute(name = "mail")
    private Set<String> emails;

    // No-arg constructor, getters and setters omitted.
}
~~~

~~~java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
    List<DirectoryPerson> findByUid(String uid);
}
~~~

In this entity:

- **@Id** marks the entry's **DN**; use **javax.naming.Name**, not an auto-increment numeric ID. This is the **org.springframework.ldap.odm.annotations.Id** annotation.
- **@Attribute(name = "uid")** maps the LDAP **uid** value into a Java **String**.
- **@Attribute(name = "mail")** maps multiple LDAP **mail** values into a **Set<String>**, representing a set of emails and avoiding ordering assumptions.
- **@Entry** declares the **ou=people** branch relative to the **ContextSource** base and the objectClasses matching person entries.

When an entry has only one mail, **emails** will contain one element; when it has multiple mails, **emails** will contain multiple elements. **Set** is useful when business logic treats values as an unordered set. If an API returns JSON and needs deterministic ordering for display or testing, sort **at the presentation layer** by an explicit rule instead of assuming the server guarantees order.

**Do not take the first element from a Set** and treat it as the primary email. A set has no concept of a "primary element". If storing a single primary email is required, design a dedicated attribute or logic based on the schema and business rules.

### 6.1. Missing data and domain constraints

Some attributes may be missing or blocked by ACLs. Depending on the mapper and entity state, the corresponding Java field may be **null** or an empty collection. The software must clearly specify:

1. Which attributes are **business-required** even if the LDAP schema only marks them as MAY.
2. Which fields are optional and whether the API returns **null**, an empty list, or omits them.
3. When to raise a **read permission** error or an **invalid data** error.
4. Whether to keep immutable copies in DTOs so managed entities are not accidentally mutated.

**Do not equate "attribute not visible" with "attribute does not exist on the server".** Updating an entity without reading all its information risks overwriting or deleting hidden values, depending on the mapping/update mechanism. For sensitive updates, explicitly scope the modifiable fields and enforce concurrency control.

## 7. Multi-valued attributes holding DNs: using Set<Name>

The **member** attribute of **groupOfNames** holds member **DNs**. Using **Set<Name>** lets the Java object represent values as structured LDAP names, making DN comparisons more reliable than manual string concatenation.

~~~java
import java.util.Set;
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=groups",
    objectClasses = {"top", "groupOfNames"}
)
public class DirectoryGroup {
    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String cn;

    @Attribute(name = "member")
    private Set<Name> members;

    // Constructor, getters/setters omitted.
}
~~~

When you need to safely build a member value from input, use the DN API:

~~~java
import javax.naming.Name;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

LdapName userDn =
    new LdapName("ou=people,dc=example,dc=org");
userDn.add(new Rdn("uid", userInput));

Name memberDn = userDn;
// Example value: uid=linh,ou=people,dc=example,dc=org
~~~

This snippet sits inside a method that has a **userInput** variable. **Rdn** escapes the name value according to DN syntax, avoiding direct concatenation of user data into a DN. Do not use LDAP **filter** escaping for DNs because the two contexts have different escaping rules.

Spring LDAP ODM supports **Set<Name>** properties for DN values. When Spring LDAP computes diffs for **Name** values, it can use DN equality rather than purely textual formatting comparisons. However, using Set<Name> **does not automatically guarantee** membership authorization, existence of the referenced entry, or safety against two concurrent writers modifying the group.

For **groupOfNames**, standard schemas require at least **one** member value. To remove the last member, the application must implement a clear group policy; the server may reject updates that violate the schema. Having a **member** entry in a group also does not guarantee the member entry will have a **memberOf** attribute: that reverse attribute depends on server configuration or overlays.

## 8. Reading a multi-valued attribute does not mean overwriting the whole set

This lesson focuses on **reading and mapping**, but data type choices directly impact update strategies.

Suppose two requests concurrently read a group with:

~~~text
member = {Linh}

A reads {Linh} and wants to add An
B reads {Linh} and wants to add Binh

A writes REPLACE member = {Linh, An}
B writes REPLACE member = {Linh, Binh}

Final state: {Linh, Binh}; An is lost.
~~~

This is a **lost update**: two requests use stale snapshots to replace the entire multi-valued attribute. Using **Set<String>** or **Set<Name>** in Java does not prevent this issue.

If the operation only intends to **add a single member**, prefer a targeted LDAP Modify operation:

~~~java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

ModificationItem addition = new ModificationItem(
    DirContext.ADD_ATTRIBUTE,
    new BasicAttribute(
        "member",
        "uid=an,ou=people,dc=example,dc=org"
    )
);

ldapTemplate.modifyAttributes(
    "cn=developers,ou=groups",
    new ModificationItem[]{addition}
);
~~~

This snippet assumes it is inside a method with **ldapTemplate** and **ContextSource base=dc=example,dc=org**. **ADD_ATTRIBUTE** sends a request to add a single value; it does not force the client to REPLACE all members from an old snapshot. Removing a single value can use **REMOVE_ATTRIBUTE** with the specific value. **REPLACE_ATTRIBUTE** fits when you intentionally want to replace the whole set and have conflict control in place.

**Reminder:** A single LDAP Modify is atomic on a single entry, yet a **read -> modify copy -> write** sequence spanning multiple operations can still race. If you must write an entire set from a snapshot, consider optimistic concurrency with server-supported mechanisms such as the Assertion Control if implemented by the LDAP server.

## 9. Differences between strings, DNs, and binary data

Not every LDAP value should be coerced into a **String**. The following table helps choose the right type:

| Illustrative attribute | Appropriate representation | Things to verify |
| --- | --- | --- |
| **uid**, **cn**, **sn** | **String** when one specific value is expected | Schema and business logic may permit multiple values |
| **mail** | **Set<String>** or **List<String>** | No default primary email ordering |
| **objectClass** | **Set<String>** when checking entry classes | Compare per schema; usually no need to expose in public APIs |
| **member**, **uniqueMember** | **Set<Name>** or parsed DN set | Values are DNs; handle DN syntax properly |
| **jpegPhoto**, **userCertificate;binary** | **byte[]** or an appropriate byte container | Never decode arbitrary bytes as a UTF-8 String |
| **userPassword** | Typically **not read** in business applications | ACLs must protect it; never log or return via API |

For binary data, provider behavior depends on the schema, attribute syntax, and JNDI/Spring LDAP configuration. In some cases you must inform the provider that a specific attribute name should be treated as binary. If mapping bytes manually, check **instanceof byte[]**, cap payload size, and return data via an appropriate API—never use **Object.toString()** or arbitrary charset decoding.

For DNs, raw string comparisons can produce spurious mismatches due to escaping, casing, or formatting differences. **LdapName** is useful for parsing and working with structured names. Still, specific equality rules must align with the schema and server; do not treat every string that looks like a DN as a valid DN.

## 10. Security when reading LDAP data

A query retrieving multiple values can inadvertently read large payloads or sensitive values. Key rules:

1. **Transport:** use **LDAPS** or **StartTLS** with certificate verification. A successful bind alone does not prove data is transmitted over a protected connection.
2. **Authorization:** the application bind account should only have permissions needed to search/read required attributes; server-side ACLs dictate which attributes are returned.
3. **Data minimization:** request only attributes needed by the DTO, and restrict the base, search scope, size/time limits, and consider paging for large entry lists.
4. **Safe filters:** use **LdapQueryBuilder** or JNDI filter parameters. Never concatenate raw input directly into an LDAP filter expression.
5. **Sensitive data:** do not log passwords, userPassword, photos, certificates, real emails, or an organization's full member list without a valid need.
6. **Size and cardinality:** multi-valued attributes can hold a huge number of values, especially group membership lists. Enforce business limits before returning everything in an HTTP response.
7. **Distinguish missing data:** null or empty sets resulting from unreturned attributes must be handled per business rules; never silently conclude a user "has no email".

If an **AttributesMapper** is configured to return only **uid** and **cn**, it cannot read **mail** even if the server stores that attribute. Similarly, if an ACL allows searching **uid** but denies reading **mail**, the application can find the entry without seeing the email.

## 11. Verifying data with ldapsearch before changing Java code

When mapping behaves unexpectedly, start by inspecting an entry's actual values with the **ldapsearch** tool. Example using the OpenLDAP client:

~~~bash
export LDAP_URI='ldaps://ldap.example.org:636'
export BIND_DN='uid=reader,ou=services,dc=example,dc=org'
export PERSON_DN='uid=linh,ou=people,dc=example,dc=org'
export GROUP_DN='cn=developers,ou=groups,dc=example,dc=org'
~~~

The illustrative commands use **-W** to prompt for the password interactively instead of putting passwords on the command line:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$BIND_DN" -W \
  -b "$PERSON_DN" -s base \
  '(objectClass=*)' dn uid cn sn mail
~~~

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$BIND_DN" -W \
  -b "$GROUP_DN" -s base \
  '(objectClass=*)' dn cn member
~~~

If the server stores two **mail** values and the account has read permission, the output typically shows **two mail: lines**. Multiple **member** entries appear as multiple **member: lines**. LDAP clients may list lines in varying order; do not use line order to determine the "first" value.

### 11.1. Checklist when Java only receives one element

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| LDAP returns two **mail** values, DTO has one | Used **Attribute.get()** or **getStringAttribute()** | Use **getAll()**, **getStringAttributes()**, or Set mapping |
| LDAP shows two values, Java fails to cast | Attribute returns **byte[]** or mapper casts to wrong type | Pick the proper type; do not cast binary data to String |
| DTO has an empty list | Attribute not requested, unreadable, or absent | Check requested attributes and ACLs using the same bind DN |
| Array order changes between queries | Attribute has no guaranteed order | Compare as a Set; sort explicitly for display |
| Repository fails to map mail properly | Wrong **@Attribute(name=...)**, base, objectClass, or repository scan | Compare **LdapTemplate** against ODM on the same context |
| Member DNs mishandled | Member treated like a uid or manually concatenated as DN string | Use **Name/LdapName/Rdn** appropriately |
| API reports "no email" even though LDAP has one | ACL hides mail or search only requested a few attributes | Distinguish lack of visibility from missing data on the server |

### 11.2. Choosing the right base DN in Spring

Suppose:

~~~yaml
spring:
  ldap:
    urls: "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
    username: "uid=reader,ou=services,dc=example,dc=org"
    password: "${LDAP_BIND_PASSWORD}"
~~~

Then **LdapTemplate** uses **query().base("ou=people")** when searching entries under **ou=people,dc=example,dc=org**. Do not append **dc=example,dc=org** again inside an API that treats the base as relative, as this easily produces a duplicated DN suffix.

In **ldapsearch -b** commands, conversely, use the **full DN**. Mixing up relative vs. full DNs can lead to empty results or **noSuchObject (32)**, which may be mistaken for a multi-value mapping bug.

## 12. Testing single-valued and multi-valued attribute mapping

Test against a **directory populated with known LDIF data**, because mocking a mapper alone does not validate schema, objectClass, DNs, permissions, or provider behavior.

### 12.1. Test data

At a minimum, the test directory should contain:

- An **inetOrgPerson** entry with **uid=linh**, **cn**, **sn**, and **two mail values**.
- Another **inetOrgPerson** entry with **uid=an**, **cn**, **sn**, and **no mail** (if the schema permits).
- A **groupOfNames** group with **cn=developers** and **two member values** pointing to the respective DNs.
- A read-only account allowed to read the attributes under test but denied access to sensitive attributes.

You can use the LDIF example from the start of this lesson to seed the entries (add parent entries before child entries). **mail** values are optional in the standard **inetOrgPerson** schema, though you should check your test directory's actual schema.

### 12.2. Required test cases

| Test case | Action | Expected outcome |
| --- | --- | --- |
| Single value | Read Linh's **uid** and **cn** | Exact strings returned |
| Multi-value | Read Linh's **mail** via **getAll()** or **getStringAttributes()** | **Both** addresses received |
| Missing attribute | Read An's **mail** | Absent/null or empty set per mapper contract |
| Multiple DNs | Read **member** of developers group | Two DNs received as a set, independent of order |
| Repo mapping | Call **DirectoryPersonRepository.findByUid("linh")** | Entity has **emails.size() == 2** and correct DN |
| Requested attributes | Request only uid,cn | Do not assume the mapper can see mail |
| ACL | Bind with an account lacking read permission for mail | Mapping handles missing mail per policy |
| Binary | Read a binary attribute from a test entry | Not mistakenly cast to String |
| Safe filter | Search a uid with special characters via query builder | Value is escaped; filter structure remains intact |

Example verifying order-independent behavior with **LdapTemplate** (inside an integration test configured with ContextSource and LDAP test data):

~~~java
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

class PersonMultiValueIntegrationTest {
    @Autowired
    LdapTemplate ldapTemplate;

    @Test
    void readsAllMailValues() {
        List<List<String>> results = ldapTemplate.search(
            query().base("ou=people").where("uid").is("linh"),
            (AttributesMapper<List<String>>) attrs ->
                MultiValueReader.allStrings(attrs, "mail")
        );

        assertEquals(1, results.size());
        assertEquals(
            Set.of("linh@example.org", "linh.work@example.org"),
            new HashSet<>(results.get(0))
        );
    }
}
~~~

The test snippet above is designed to live in a **Spring test context** (such as a Spring Boot test or an appropriate LDAP test slice for your version), with an **LdapTemplate** bean and loaded LDIF data. To run it, configure the corresponding Spring test extension/context and JUnit dependencies; the minimal class snippet alone is not a complete application.

For multi-valued cases, compare **Sets** instead of asserting **List** order. If business rules allow duplicate values under special representations, rely on the schema/matching rules and LDAP server specification rather than automatically deduplicating every data type.

## 13. Pitfalls to avoid

**Pitfall 1 — "An LDAP value is always a single string."** Many attributes can hold multiple values; some values are DNs or bytes. Java types must reflect the actual value types.

**Pitfall 2 — "Attribute.get() returns the highest-priority value."** For unordered attributes, get() simply returns one value and does not define a "primary" one.

**Pitfall 3 — "Not seeing mail means the employee has no email."** The search might not have requested mail, the account might be restricted by ACLs, or the mapping might be wrong.

**Pitfall 4 — "The List has two mails in server order so index 0 is the primary mail."** For attributes without ordering semantics, this assumption is invalid; an explicit business rule is needed.

**Pitfall 5 — "@Id is the uid field on the entity."** In LDAP ODM, **@Id** represents the entry's **DN**. A **uid** may be an attribute and part of the RDN, but it does not replace the full DN.

**Pitfall 6 — "Replacing the entire Set and saving has no risk."** Two writers can read a stale snapshot and cause lost updates. Depending on business logic, use **ADD/DELETE** deltas or proper conditional updates.

**Pitfall 7 — "Building DNs by concatenating Strings is good enough."** DNs have escaping and structure; use **LdapName/Rdn** or equivalent APIs when accepting dynamic input.

## 14. Review questions and summary

1. What is the difference between **Attributes.getAll()** and **Attribute.getAll()**?
2. Why are **Attribute.get()** or **getStringAttribute("mail")** unsuitable when the application needs every email address?
3. When should you use **Set<String>**, **List<String>**, and **Set<Name>**?
4. What does **getStringAttributes(...)** return if the attribute is absent? Why does that not necessarily prove the attribute is missing on the server?
5. Is **@Id** in Spring LDAP ODM used for uid or DN? What is the annotation's correct package?
6. Why does a group having two **member** values not automatically prove each member entry has **memberOf**?
7. How can you write a test to catch a mapper that accidentally reads only one of two mail values?
8. Why should you avoid using a **REPLACE** operation on the entire member set when only adding one person?

**Remember:** An LDAP entry is a set of attributes; each attribute can contain one or more values depending on the schema. When only one value is needed, verify your assumptions and handle nulls/data types. When all values are needed, use **Attribute.getAll()**, **DirContextOperations.getStringAttributes()**, or **Set/List** mappings in Spring Data LDAP. For DNs, prefer **Name**; for binary data, use appropriate byte types. Always check **schema, ACLs, base DN, filters, and requested attributes**, and compare sets of values in integration tests.

## References

- [Java JNDI — Attribute API](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/Attribute.html): how to read one or all values, ordered/unordered concepts.
- [Java JNDI — Attributes API](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/Attributes.html): an entry's attribute set.
- [Spring LDAP — LdapDataEntry API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/LdapDataEntry.html): **getStringAttribute**, **getStringAttributes**, **getObjectAttributes**, and **getDn**.
- [Spring LDAP — DirContextOperations API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/DirContextOperations.html): reading values from an entry's context.
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html): **@Entry**, **@Attribute**, **@Id**, mapping **Set<Name>** collections.
- [Spring Data LDAP — Reference](https://docs.spring.io/spring-data/ldap/reference/): repository model over LDAP entries.
