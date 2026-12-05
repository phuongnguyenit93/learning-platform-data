# Declaring Filters with @Query

In **Spring Data LDAP**, an **LdapRepository** typically locates LDAP entries using derived methods named like **findByUid(...)** or **findByCommonName(...)**. While convenient for simple conditions, some cases require an explicit LDAP filter: searching by **uid or mail**, selecting only people with a present attribute, excluding entries marked with a given status, or restricting a query to a specific **DN** subtree. In those cases, **org.springframework.data.ldap.repository.Query** lets you declare an **LDAP search filter** directly on the repository method.

This lesson belongs to the **Repository Queries** chapter of the **SPRING_DATA_LDAP** module: accessing LDAP directory services via repositories and mapping hierarchical entries to Java objects. Topics include LDAP filter syntax, **@Query** with **:name / ?0** parameters, **AND/OR/NOT** searches, **presence/substring** queries, **base/searchScope/countLimit/timeLimit** options, input escaping to prevent **LDAP filter injection**, limitations compared to **Spring Data JPA**, equivalent **LdapTemplate** operations, verification with **ldapsearch**, and integration testing against a directory.

> **Key takeaway:** **Spring Data LDAP's @Query does not hold SQL, JPQL, or MongoDB JSON queries.** Its value is an **LDAP search filter** in LDAP syntax, such as **(&(objectClass=inetOrgPerson)(uid=:uid))**. This filter does not replace **DN**, **ACL** permissions, schemas, or connection authentication steps.

## 1. What Problem Does @Query Solve?

Suppose a user is represented by the LDAP entry:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@lab.example
description: Engineer
~~~

The application wants to retrieve the entry with **uid=linh**. With a derived repository method:

~~~java
Optional<DirectoryPerson> findByUid(String uid);
~~~

Spring Data LDAP can generate a query on the mapped **uid** property. However, if a caller supplies an identifier that may be a uid **or** an email, the filter needs an OR condition:

~~~text
(&(objectClass=inetOrgPerson)(|(uid=linh)(mail=linh)))
~~~

Reading from the inside out:

| Component | Meaning |
| --- | --- |
| **(objectClass=inetOrgPerson)** | Entry must be of type inetOrgPerson per directory matching |
| **(uid=linh)** | Attribute uid matches value linh |
| **(mail=linh)** | Attribute mail matches value linh |
| **(\| A B)** | OR: either A or B holds |
| **(& A B)** | AND: all conditions hold |

With **@Query**, the repository method declares the filter transparently, with a clear name and parameters. That makes it easy during code review to inspect **which attributes are searched** rather than guessing the entire filter from a long method name.

~~~mermaid
flowchart TD
    A["Service calls repository method"] --> B["@Query: filter template + method args"]
    B --> C["Spring Data LDAP binds parameters"]
    C --> D["LdapTemplate / ContextSource"]
    D --> E["LDAP SearchRequest: base + scope + filter + limits"]
    E --> F["LDAP server: schema/index/ACL"]
    F --> G["SearchResultEntry"]
    G --> H["Spring LDAP ODM maps to DirectoryPerson"]
~~~

Unlike **LdapTemplate**, a repository automatically returns ODM-mapped entities; however, **@Query does not bypass schemas/ACLs** and does not turn LDAP into a relational database.

## 2. Distinguishing LDAP Filter, DN, and objectClass

An LDAP SearchRequest typically requires independent parameters:

| Parameter | Example | Purpose |
| --- | --- | --- |
| **Server / connection** | ldaps://ldap.lab.example:636 | Selects directory, TLS, and bind identity |
| **Base DN** | ou=people,dc=lab,dc=example | Starting point in the directory tree |
| **Scope** | SUBTREE | Searches at the base and all descendant entries |
| **Filter** | (&(objectClass=inetOrgPerson)(uid=linh)) | Selects entries matching the criteria |
| **Attributes** | uid,cn,mail | Attributes to retrieve |
| **Size/time limit** | 100 entries / 3000 ms | Bounds search resources |

A filter **does not contain a DN path** the way SQL queries contain table names. These are two distinct layers:

~~~text
DN:
  uid=linh,ou=people,dc=lab,dc=example

Search base:
  ou=people,dc=lab,dc=example

Search filter:
  (&(objectClass=inetOrgPerson)(uid=linh))
~~~

If the search base is too narrow, e.g., **ou=contractors** instead of **ou=people**, results will be empty even with an accurate filter. If the bind account lacks **search/read** permissions, the server may hide entries or specific attributes. **@Query only controls the search declaration**, and never grants access rights on its own.

### 2.1. Using objectClass to Restrict Entry Types

An LDAP branch may contain **person**, **groupOfNames**, **organizationalUnit**, and organization-defined classes. When searching for users, adding **(objectClass=inetOrgPerson)** clarifies intent and avoids accidentally matching another entry type that happens to share the **cn** attribute.

Depending on the server, the `objectClass` attribute uses case-insensitive matching rules. However, **never assume all LDAP attributes are case-insensitive**: each attribute's matching rule is defined by the schema.

## 3. Data and Configuration Prepared for This Lesson

The examples use a lab directory:

~~~text
dc=lab,dc=example
├── ou=people
│   ├── uid=linh
│   ├── uid=an
│   └── uid=binh
└── ou=groups
    └── cn=developers
~~~

Sample entries under **ou=people**:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@lab.example
description: Engineer

dn: uid=an,ou=people,dc=lab,dc=example
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran
mail: an@lab.example
description: Engineer

dn: uid=binh,ou=people,dc=lab,dc=example
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: binh
cn: Binh Le
sn: Le
description: Intern
~~~

Test group (optional for the membership filter section):

~~~ldif
dn: cn=developers,ou=groups,dc=lab,dc=example
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=people,dc=lab,dc=example
member: uid=an,ou=people,dc=lab,dc=example
~~~

**Note:** Suffixes and parent OUs must be created beforehand; do not re-import existing entries. **groupOfNames** usually requires at least one **member**, so the sample LDIF includes two members. These examples use synthetic data; never commit real passwords, real user DNs, or production dumps into a learning repository.

One way to configure the Spring Boot connection:

~~~yaml
spring:
  ldap:
    urls: "ldaps://ldap.lab.example:636"
    base: "dc=lab,dc=example"
    username: "uid=reader,ou=services,dc=lab,dc=example"
    password: "${LDAP_BIND_PASSWORD}"
    base-environment:
      "[com.sun.jndi.ldap.connect.timeout]": "3000"
      "[com.sun.jndi.ldap.read.timeout]": "5000"
~~~

The **reader** account must exist and have read/search permissions in the lab; the server's TLS certificate must be trusted by the JVM. The **ContextSource base** is **dc=lab,dc=example**, so **ou=people** in Spring LDAP search base configuration is typically a DN relative to this suffix.

### 3.1. Spring LDAP ODM Entity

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

    @Attribute(name = "mail")
    private String email;

    @Attribute(name = "description")
    private String description;

    // No-args constructor, getters, and setters omitted.
}
~~~

ODM rules worth remembering:

- **@Entry** describes the base and objectClass set of entries mapped by the Java class.
- **@Id** in Spring LDAP is a **DN** of type **javax.naming.Name**, not a Long ID as in JPA.
- **@Attribute(name = "cn")** maps Java field **commonName** to LDAP attribute **cn**. **@Query** filters use **LDAP attribute names** inside the filter, not Java field names.
- LDAP enforces schemas: **cn** and **sn** are typically MUST attributes for person; attributes like **mail** may be absent.
- Do not arbitrarily add Java fields to an ODM class without checking objectClass, MUST/MAY attributes, and ACLs.

### 3.2. Repository with the Right Annotation Package

~~~java
import java.util.List;
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.data.ldap.repository.Query;
import org.springframework.data.repository.query.Param;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    Optional<DirectoryPerson> findByUid(String uid);

    @Query("(&(objectClass=inetOrgPerson)(mail=:email))")
    List<DirectoryPerson> findByEmail(
        @Param("email") String email
    );
}
~~~

The right annotation here is **org.springframework.data.ldap.repository.Query**, **not org.springframework.data.jpa.repository.Query** or another SQL annotation. **LdapRepository** takes only the **entity class** generic parameter; the LDAP ID type is **javax.naming.Name** via ODM mapping.

## 4. Declaring @Query with Named Parameters

Basic syntax:

~~~java
@Query("(&(objectClass=inetOrgPerson)(uid=:uid))")
Optional<DirectoryPerson> findOneByUidFilter(
    @Param("uid") String uid
);
~~~

This method sits inside **DirectoryPersonRepository**. When called:

~~~java
Optional<DirectoryPerson> person =
    repository.findOneByUidFilter("linh");
~~~

Spring Data LDAP resolves **:uid** in the filter template, extracts the value from the method argument, encodes directly bound values, and generates the search filter. With input **linh**, the effective filter looks like:

~~~ldap
(&(objectClass=inetOrgPerson)(uid=linh))
~~~

**@Param("uid")** makes parameter binding explicit without depending on whether the Java compiler preserves parameter names via the **-parameters** flag. Using meaningful parameter names helps prevent bugs when refactoring methods.

### 4.1. Finding a Person by uid or mail

~~~java
@Query(
    "(&(objectClass=inetOrgPerson)(|(uid=:identity)(mail=:identity)))"
)
List<DirectoryPerson> findByUidOrEmail(
    @Param("identity") String identity
);
~~~

This is an **AND** between the object type and an **OR** group:

~~~text
(&
  (objectClass=inetOrgPerson)
  (|
    (uid=linh)
    (mail=linh)
  )
)
~~~

Both occurrences of **:identity** use the same value. If the directory has multiple entries sharing an email or if `uid` is not guaranteed unique within the search scope, the query can return **multiple results**; hence **List** is safer when uniqueness is not server-enforced.

**Authentication warning:** Never treat finding an entry by mail or uid as proving the caller's identity is authenticated. Authentication requires proper bind/password/Spring Security LDAP mechanisms and separate authorization checks.

### 4.2. Two Parameters with Different Names

~~~java
@Query(
    "(&(objectClass=inetOrgPerson)(sn=:surname)(description=:role))"
)
List<DirectoryPerson> findBySurnameAndRole(
    @Param("surname") String surname,
    @Param("role") String role
);
~~~

With **surname = Nguyen** and **role = Engineer**, the query requires both **sn=Nguyen** and **description=Engineer**. **description** is a freeform descriptive attribute and does not inherently represent an authorization "role"; the example only demonstrates binding two parameters. For actual authorization, use appropriate schemas/attributes and a dedicated authorization system.

## 5. Positional Parameters ?0, ?1

Spring Data LDAP supports **zero-based** positional parameters:

~~~java
@Query(
    "(&(objectClass=inetOrgPerson)(sn=?0)(description=?1))"
)
List<DirectoryPerson> findBySurnameAndDescription(
    String surname,
    String description
);
~~~

| Placeholder | Java Parameter |
| --- | --- |
| **?0** | First parameter: surname |
| **?1** | Second parameter: description |
| **?2** | Third parameter, if present |

This is not the **?1 = first parameter** syntax seen in some JPQL contexts. **Spring Data LDAP @Query uses ?0 starting from 0**, per official documentation.

Over time, methods with multiple positional parameters become error-prone if arguments are reordered, especially when all fields are `String`. Prefer **:surname** and **:role** with **@Param** whenever a filter has multiple criteria.

### 5.1. Never Concatenate Input Directly into Annotations

Java annotations must be compile-time constant values; you cannot build filter expressions via runtime string concatenation inside an annotation like:

~~~java
// Invalid / wrong approach:
// @Query("(uid=" + userInput + ")")
~~~

The static filter lives inside **@Query**; dynamic input goes through **method arguments**. When conditions or attribute names must vary dynamically at runtime, use **LdapQueryBuilder** or a custom repository/service instead of stuffing everything into an annotation string.

## 6. LDAP Filter Syntax to Master Before Using @Query

LDAP filters under RFC 4515 use parentheses, comparison operators, and logical groups. Examples:

| Filter | Meaning | Use Case |
| --- | --- | --- |
| **(uid=linh)** | Equality: uid equals linh | Login lookup |
| **(mail=*)** | Presence: mail attribute exists | Find entries with email |
| **(!(mail=*))** | NOT: no mail attribute | Find entries missing email |
| **(cn=Lin*)** | Substring: starts with Lin | Prefix name search |
| **(cn=*Nguyen)** | Substring: ends with Nguyen | Suffix search |
| **(cn=*inh*)** | Substring: contains inh | Substring search |
| **(&(sn=Nguyen)(mail=*))** | AND of two conditions | Surname Nguyen with email |
| **(\|(uid=linh)(uid=an))** | OR of two conditions | uid is linh or an |
| **(!(description=Intern))** | NOT of one condition | Does not hold value Intern |
| **(employeeNumber>=1000)** | Greater-or-equal if syntax/matching rule supports it | Schema-attribute comparison |
| **(cn~=Linh)** | Approximate match, if server supports it | Server matching-rule dependent |

In compound filters, **do not insert arbitrary spaces into filter structure** unless you understand how the server parser handles them. Multi-line expressions formatted for readability in documentation usually become a **single continuous string** in Java annotations.

**Schema dependency:** Not every attribute supports ordering **>=**, **<=** or approximate matching **~=**. For instance, **mail** has different matching rules from **entryUUID**, **objectGUID**, or integer attributes. Never assume **>=** always means numeric comparison if actual syntax/matching rules differ.

### 6.1. Combining AND, OR, and NOT Properly

Find people who **have mail** and **do not have description=Intern**:

~~~java
@Query(
    "(&(objectClass=inetOrgPerson)(mail=*)(!(description=Intern)))"
)
List<DirectoryPerson> findPeopleWithMailExcludingInterns();
~~~

Find people whose **uid or mail** matches an input and who have **sn=Nguyen**:

~~~java
@Query(
    "(&(objectClass=inetOrgPerson)(sn=Nguyen)"
  + "(|(uid=:identity)(mail=:identity)))"
)
List<DirectoryPerson> findNguyenByUidOrMail(
    @Param("identity") String identity
);
~~~

The Java compiler joins those two string literals into one filter. This **+** operator concatenates only **compile-time string constants**, never user input, so it introduces no filter injection.

### 6.2. Missing Attributes Differ from Empty Attributes

**(!(mail=*))** finds entries **without a mail attribute** (within the data the server can evaluate). It is not equivalent to a JSON string **mail: ""**, SQL **mail IS NULL** in every system, or a Java `Optional.empty()` after ACL filtering. Empty LDAP attributes, hidden attributes, and non-existent attributes must be distinguished per schema/provider.

## 7. @Query with base, searchScope, countLimit, and timeLimit

The Javadoc for **org.springframework.data.ldap.repository.Query** defines these elements:

| Element | Type | Default | Meaning |
| --- | --- | --- | --- |
| **value** | String | Empty string | LDAP filter template |
| **base** | String | **""** | Search base passed to LdapQueryBuilder, supports parameter binding |
| **searchScope** | SearchScope | **SUBTREE** | OBJECT, ONELEVEL, or SUBTREE |
| **countLimit** | int | **0** | Entry count limit; 0 means no limit at this layer |
| **timeLimit** | int | **0** | Search time limit in milliseconds; 0 means no limit at this layer |

Example scoping a query by branch and resources:

~~~java
import org.springframework.ldap.query.SearchScope;

@Query(
    value = "(&(objectClass=inetOrgPerson)(description=:role))",
    base = "ou=people",
    searchScope = SearchScope.SUBTREE,
    countLimit = 100,
    timeLimit = 3000
)
List<DirectoryPerson> findPeopleByRoleUnderPeople(
    @Param("role") String role
);
~~~

Place this method inside **DirectoryPersonRepository** and import **SearchScope** in the same file. With ContextSource base **dc=lab,dc=example**, **base="ou=people"** intends to search under **ou=people,dc=lab,dc=example**. Because **@Entry(base="ou=people")** also describes entity scope, verify the **actual search base** of the repository in your Spring Data LDAP version; avoid accidentally duplicating suffixes or **ou=people** across configuration layers.

**Never pass a DN received straight from an HTTP request into `@Query(base = ...)`** without validating allowed bases. Search base defines access scope, not an arbitrary filter for end users to customize freely.

### 7.1. OBJECT, ONELEVEL, SUBTREE

Suppose the tree is:

~~~text
dc=lab,dc=example
└── ou=people
    ├── uid=linh
    └── ou=contractors
        └── uid=mai
~~~

If the base is **ou=people**:

| Scope | Which Entries Can Be Evaluated? |
| --- | --- |
| **OBJECT** | Only the **ou=people** entry itself |
| **ONELEVEL** | Direct children such as **uid=linh** and **ou=contractors** |
| **SUBTREE** | The base entry plus all descendants, including **uid=mai** |

With filter **(objectClass=inetOrgPerson)**, OU entries do not match even when within scope. Choosing ONELEVEL prevents scanning deeper than needed, though if users move into child OUs, ONELEVEL searches will stop finding them.

### 7.2. countLimit Is Not Pagination

**countLimit=100** only caps how many entries a search may return; it **does not provide page 1 / page 2**, does not sort by uid, and does not guarantee returning the "first 100 entries" in any fixed order. When server or client size limits are hit, you may encounter **sizeLimitExceeded**, partial sets, or provider-specific behavior.

The Spring Data LDAP guide explicitly notes that **paging and sorting are not supported for Spring LDAP repositories** via relational mechanisms. If you need **LDAP paged results control**, inspect **LdapTemplate/JNDI LDAP Controls** or a server-compatible LDAP client instead of adding **Pageable/Sort** assuming LDAP pagination.

### 7.3. timeLimit Differs from Connection Timeouts

| Limit | Where Configured | What It Bounds |
| --- | --- | --- |
| **@Query(timeLimit=3000)** | Method annotation | Search duration at the LDAP query layer |
| **com.sun.jndi.ldap.connect.timeout** | JNDI environment | TCP open / native pool wait in certain cases |
| **com.sun.jndi.ldap.read.timeout** | JNDI environment | Time waiting for an LDAP response |
| **HTTP/job deadline** | API/application | Total budget of a business operation |

A request can take longer due to pool acquisition, DNS/TLS handshakes, retries, or multiple queries. **@Query timeLimit is not a hard timeout for the entire HTTP request.**

### 7.4. @Query Has No attributes Option

The annotation Javadoc in the reference version includes **value, base, searchScope, countLimit, and timeLimit**, with **no attributes element** to select returned attributes. When you need a **projection fetching only cn/mail**, custom mapping, or special controls, **LdapTemplate** with **LdapQueryBuilder.attributes("cn","mail")** is often a better fit.

## 8. Filter Escaping: Preventing LDAP Injection When Binding Parameters

LDAP filters use special syntax characters. If HTTP input is concatenated into a filter:

~~~java
// Wrong: never insert unescaped input directly into an LDAP filter.
String dangerousFilter = "(uid=" + userSuppliedUid + ")";
~~~

A user could send closing parentheses, wildcards, or LDAP operators, altering filter semantics, broadening searches, or causing parse errors. That is **LDAP filter injection**—distinct from **SQL injection**, yet the same class of vulnerability caused by mixing untrusted input into query syntax.

With **@Query** and directly bound parameters:

~~~java
@Query("(&(objectClass=inetOrgPerson)(uid=:uid))")
List<DirectoryPerson> findMatchingUid(
    @Param("uid") String uid
);
~~~

Spring Data LDAP applies **parameter encoding** to String-based queries. Per official docs, the default mechanism escapes special characters according to LDAP filter rules (historically citing **RFC 2254**; modern LDAP filter syntax is standardized in **RFC 4515**).

### 8.1. Key Special Characters

| Character in Value | Octet Escape in Filter |
| --- | --- |
| Asterisk **\*** | **\2a** |
| Opening parenthesis **(** | **\28** |
| Closing parenthesis **)** | **\29** |
| Backslash **\** | **\5c** |
| NUL byte | **\00** |

Example where input contains an asterisk:

~~~text
Input meant for EXACT match:
  linh*

Value in LDAP equality filter after escaping:
  (uid=linh\2a)
~~~

In the final filter, **\2a** represents an asterisk as part of the **value**, not a wildcard. Using **(uid=linh*)** instead turns it into a **prefix search** and may return multiple accounts.

**Never double-escape manually.** If the application escapes input by hand and passes it to **@Query** with default parameter binding, the encoder can escape the backslash itself again, causing the filter to search for the wrong value. Pick one clear encoding path and test it.

### 8.2. Filter Escaping Differs from DN Escaping

Two commonly confused examples:

~~~text
LDAP filter:
  (uid=linh\2a)

LDAP distinguished name:
  uid=linh\,an,ou=people,dc=lab,dc=example
~~~

**LDAP filters** follow RFC 4515, whereas **DNs/RDNs** follow RFC 4514. When constructing a DN from input, use **javax.naming.ldap.LdapName** and **Rdn**; never build RDNs from filter-escaped strings. When querying with **@Query**, keep **base DN** and filter values separate.

### 8.3. Safe Filters Do Not Replace Authorization

A legitimate user might enter someone else's uid or email. Even with every character escaped, a filter can still return any entry the bind account is allowed to read. Therefore:

- Verify **which data the API caller is authorized to look up**.
- Grant least-privilege **LDAP ACLs** to the application's bind identity.
- Avoid returning more sensitive attributes than business needs require.
- Never treat search results as proof of identity authentication.
- Set **base, scope, and count/time limits** to prevent overly broad queries.

## 9. Wildcards and Substrings: What Is Static Structure vs. Data?

LDAP uses **\*** in filters to express substring searches. Because the default encoder escapes asterisks inside **parameter values**, passing **"Lin*"** into **(cn=:name)** searches for **names containing a literal asterisk**, not all names starting with Lin.

### 9.1. Placing Static Wildcards in the Filter Template

If the business requirement is finding names **starting with a user-supplied prefix**, keep the wildcard **fixed inside @Query**:

~~~java
@Query("(&(objectClass=inetOrgPerson)(cn=:prefix*))")
List<DirectoryPerson> findByCommonNamePrefix(
    @Param("prefix") String prefix
);
~~~

If the user enters **Lin**, the intended filter is:

~~~text
(&(objectClass=inetOrgPerson)(cn=Lin*))
~~~

If they enter **Lin***, the asterisk inside **:prefix** should be escaped as a literal character of the value, while the trailing asterisk **outside the placeholder** stays a developer-controlled wildcard. Verify binding syntax and results against a server or repository integration test in your Spring Data LDAP version.

Similarly, expressions like **(cn=*:part*)** model contains searches, though consider performance since leading wildcards typically prevent standard index usage.

**Do not turn a generic search box into an unrestricted query.** If the prefix is empty, the filter can become a presence query **(cn=*)**; enforce minimum lengths and result limits at the service layer.

### 9.2. @LdapEncode and LdapEncoder.LikeEncoder

In Spring Data LDAP versions supporting **@LdapEncode** (Javadoc **Since 3.5**), you can customize encoding for a **directly bound parameter**. Spring Data LDAP provides **LdapEncoder.LikeEncoder**, which preserves asterisks as wildcards while escaping other special characters.

~~~java
import org.springframework.data.ldap.repository.LdapEncode;
import org.springframework.data.ldap.repository.LdapEncoder;

@Query("(&(objectClass=inetOrgPerson)(cn=:pattern))")
List<DirectoryPerson> findByApprovedNamePattern(
    @Param("pattern")
    @LdapEncode(LdapEncoder.LikeEncoder.class)
    String pattern
);
~~~

Given **pattern = "Lin*"**, the filter becomes **(cn=Lin*)** with like semantics. However, **LikeEncoder preserves wildcards intentionally**, so **pattern** is no longer an ordinary exact-match input. Never accept arbitrary unvalidated patterns from HTTP to scan the whole directory. Allow only a strictly defined search grammar (e.g., prefix of at least 2–3 characters, one trailing wildcard) and enforce entry limits.

**@LdapEncode applies only to parameters bound directly to the query method.** It **does not apply automatically to derived queries** or to values from **SpEL or property placeholders**. In older Spring Data LDAP projects, confirm your version provides this annotation before using it.

### 9.3. When LdapQueryBuilder Is Better

If users pick **exact**, **prefix**, or **contains** at runtime, do not cram every case into one @Query string accepting client-supplied wildcards. Use a dedicated service/implementation with **LdapQueryBuilder** and the API tailored to the desired filter mode:

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class PersonSearchService {
    private final LdapTemplate ldapTemplate;

    public PersonSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findExactUids(String uid) {
        return ldapTemplate.search(
            query().base("ou=people")
                   .attributes("uid")
                   .where("objectClass").is("inetOrgPerson")
                   .and("uid").is(uid),
            (AttributesMapper<String>) attrs ->
                (String) attrs.get("uid").get()
        );
    }
}
~~~

This performs an **exact match** and lets the builder handle values safely. For prefixes/wildcards, pick the appropriate like API after validating patterns. Never call **query().filter(hardcodedUserString)** when the filter string concatenates HTTP input: the raw-filter overload does not escape values.

## 10. SpEL and Property Placeholders: Powerful Capabilities, Different Risks

Spring Data LDAP supports **Value Expressions** in @Query, including **SpEL** and **Spring property placeholders**. These can be handy when reading current user context or configuration values.

Syntactic example (illustrative only):

~~~java
// Values resolved via SpEL are not auto-escaped like :uid.
@Query("(&(objectClass=inetOrgPerson)(uid=?#{[0]}))")
List<DirectoryPerson> unsafeSpelBinding(String uid);
~~~

If **uid** comes from an untrusted source, this risks injecting LDAP syntax characters into the filter because **SpEL output is not auto-escaped per RFC 2254/4515**. Even annotating a method parameter with **@LdapEncode** does not process SpEL expressions.

Preferred pattern:

~~~java
@Query("(&(objectClass=inetOrgPerson)(uid=:uid))")
List<DirectoryPerson> safeDirectBinding(
    @Param("uid") String uid
);
~~~

### 10.1. Property Placeholders Must Also Be Treated as Input

An example property placeholder as supported by Spring Data LDAP:

~~~java
// Syntax illustration: 'stage' from config is not automatically filter-escaped.
@Query("(&(objectClass=inetOrgPerson)(uid=?0)(description=:?${directory.stage:dev}))")
List<DirectoryPerson> findInConfiguredStage(String uid);
~~~

This snippet illustrates syntax only. **description** is a freeform attribute, not a standard environment field; if used for environment stages in a real system, establish proper schema/data rules. More importantly, **values injected from configuration properties are not auto-encoded**. Use them only with controlled configuration sources or explicit contextual escaping.

### 10.2. Never Use SpEL to Build Attribute Names from Requests

Design anti-pattern:

~~~text
HTTP input:
  field = arbitraryAttribute
  value = arbitraryValue

Intent:
  build filter (field=value) via SpEL without an allowlist
~~~

Attribute names are part of filter syntax and cannot be made safe merely by escaping values. If users may pick search fields, map **an allowlisted set of fields** such as **uid**, **cn**, and **mail** to fixed LDAP attribute names in code, then bind values safely. For highly dynamic queries, use a carefully validated custom repository or LDAP query builder.

### 10.3. Priority Order for Choosing Binding Approaches

| Need | Approach | Reason |
| --- | --- | --- |
| Exact equality from HTTP input | **:name** or **?0** | Automatic encoding for bound values |
| Fixed prefix | Static wildcard in @Query + bound value | Users cannot alter filter structure |
| User-chosen wildcard patterns | **@LdapEncode(LikeEncoder)** + strict validation | Only when business logic genuinely requires patterns |
| Values from SpEL/properties | Explicit escaping/validation | Not auto-encoded like direct binding |
| Runtime-selected filters and fields | **LdapQueryBuilder/custom repository** | Easier to allowlist, test, and bound |

## 11. Querying by LDAP Group Membership

Not every entry is an **inetOrgPerson**. An LDAP group often has **objectClass=groupOfNames** and a multi-valued **member** attribute storing **full DNs** of its members.

Example group entity:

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
    private String commonName;

    @Attribute(name = "member")
    private Set<Name> memberDns;

    // No-arg constructor, getters/setters omitted.
}
~~~

Repository with a member filter:

~~~java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.data.ldap.repository.Query;
import org.springframework.data.repository.query.Param;

public interface DirectoryGroupRepository
        extends LdapRepository<DirectoryGroup> {

    @Query(
        value = "(&(objectClass=groupOfNames)(member=:memberDn))",
        base = "ou=groups"
    )
    List<DirectoryGroup> findContainingMember(
        @Param("memberDn") String memberDn
    );
}
~~~

Example input:

~~~text
uid=linh,ou=people,dc=lab,dc=example
~~~

**member** expects a DN, not bare **linh** or **uid=linh**. Use **LdapName/Rdn** to build DNs from dynamic parts, then pass the string form to the filter's bound parameter. The LDAP server determines the matching rule for **member** (typically DN syntax/matching rules), so verify DN formatting/normalization against the real server.

### 11.1. Do Not Confuse Group Lookup with Authentication or Authorization

Finding a group entry containing a DN does not prove the HTTP caller logged in as that entry. Authorization systems must account for **identity mapping**, **nested groups**, dynamic groups, replication, account status, and dedicated permission policies.

If groups use another `objectClass` such as **groupOfUniqueNames**, **posixGroup**, or AD **group** with different attributes/semantics, the filter above cannot be copied blindly. Inspect **the server schema** and group structure before writing @Query.

### 11.2. Nested Groups Are Not Traversed Recursively by Default

Filter **(member=DN)** on **groupOfNames** checks a direct member value per server matching. It **does not traverse nested groups** and does not automatically perform AD transitive membership resolution. Extended AD matching rules (if used) require dedicated filters and server-specific testing—never apply them assuming OpenLDAP supports them by default.

## 12. Comparing @Query, Derived Queries, and LdapTemplate

| Scenario | Derived Repository Method | **@Query** | **LdapTemplate** |
| --- | --- | --- | --- |
| Simple equality on uid | Good | Works | Works |
| Nested AND/OR/NOT filters | Method names get long/hard to read | **Clear** | Clear via builder |
| Lookup member by DN | Possible depending on property mapping | Good when filter is fixed | Good |
| Runtime-selected filters/fields | Inflexible | Limited by static annotation | **Better suited** |
| Fetching only selected LDAP attributes | Depends on mapping/projection support | Annotation lacks **attributes** option | **LdapQueryBuilder.attributes** |
| Special SearchControls/LDAP controls | Limited | Basic search scope/limits attributes | More flexible via API and JNDI |
| Mapping to ODM entities | Yes | Yes | Possible via mappers/ODM |
| Escaping normal input | Handled by query derivation | Yes for direct-bound string params | Yes with query builder/bound params |
| Conditions from SpEL/properties | Implementation-dependent | **Requires manual escaping** | Safe APIs directly in code |

**Same intent across three approaches:**

~~~java
// 1. Derived query: declared in the repository.
List<DirectoryPerson> findByUid(String uid);

// 2. @Query: explicit filter declared in the repository.
@Query("(&(objectClass=inetOrgPerson)(uid=:uid))")
List<DirectoryPerson> findByUidUsingFilter(
    @Param("uid") String uid
);
~~~

~~~java
// 3. LdapTemplate: method inside a service holding an ldapTemplate field.
List<String> uids = ldapTemplate.search(
    query().base("ou=people")
           .attributes("uid")
           .where("objectClass").is("inetOrgPerson")
           .and("uid").is(uid),
    (org.springframework.ldap.core.AttributesMapper<String>)
        attrs -> (String) attrs.get("uid").get()
);
~~~

The LdapTemplate snippet requires static-importing **org.springframework.ldap.query.LdapQueryBuilder.query** and **java.util.List**. It returns **List<String>** rather than entities because the mapper extracts only uid. Both repository methods belong in an interface importing **@Query**, **@Param**, and the entity.

Choose the API based on real needs:

- For simple exact matches on entity fields: derived queries are usually clearest.
- For complex fixed filters reused through a named method: **@Query** states intent cleanly.
- For dynamic runtime conditions, attribute projections, search controls, or custom mapping: **LdapTemplate** fits best.

### 12.1. Never Use @Query Like SQL UPDATE/DELETE

**@Query** here is strictly for **LDAP search queries**, not **UPDATE ... SET ...** statements. For LDAP CRUD:

- Add entry: **repository.save(...)** for a new entity or **LdapTemplate.bind(...)**.
- Update attributes: **repository.save(...)** or **LdapTemplate.modifyAttributes(...)** depending on needs.
- Rename DN: **LdapTemplate.rename(...)** or the corresponding ModifyDN operation.
- Delete entry: **repository.delete(...)** or **LdapTemplate.unbind(...)**.

These operations must obey directory **schemas**, **ACLs**, **DNs**, and concurrency. A **@Query** selecting the right person does not automatically provide an atomic conditional update for a subsequent **save**.

## 13. Repository Results: List, Optional, and Uniqueness

A @Query method may return **List<DirectoryPerson>** when multiple entries are expected, or **Optional<DirectoryPerson>** when the business rule/query is designed for at most one result.

~~~java
@Query("(&(objectClass=inetOrgPerson)(uid=:uid))")
Optional<DirectoryPerson> findOneByUid(
    @Param("uid") String uid
);

@Query("(&(objectClass=inetOrgPerson)(description=:role))")
List<DirectoryPerson> findAllByRole(
    @Param("role") String role
);
~~~

There is no universal guarantee that **uid** or **mail** is unique across all OUs or naming contexts unless an organization enforces its own rules. If a method declares a single result while the filter matches multiple entries, Spring Data may throw **IncorrectResultSizeDataAccessException** or an equivalent exception instead of arbitrarily picking the first entry.

**Do not rely on List order** when the LDAP server uses no sort control; search results are not inherently sorted by uid, DN, or creation time. Never use **list.get(0)** to determine a login identity if the filter could match multiple entries.

### 13.1. Use countLimit Only to Bound Resources, Not to Prove Uniqueness

A query capped with **countLimit=1** returns at most one entry even when several entries match the filter. Thus **never use countLimit=1** to detect or rule out duplicate UIDs/emails.

If business logic requires uniqueness:

1. Restrict the search base to the exact region governed by uniqueness rules.
2. Rely on schema/naming constraints or directory authoritative identity mechanisms where available.
3. When uncertain, retrieve enough results to distinguish **0 / 1 / many** before picking one.
4. Never treat "found one entry" as proof that it is the only matching entry.

### 13.2. When Searches Return Empty

An **empty List** can have many causes:

- Valid filter, but no matching data exists.
- Base DN points to the wrong branch or searchScope misses the entry.
- Bind account ACLs hide the entry or attribute.
- Query uses **Java field** names instead of **LDAP attribute** names (e.g., **commonName** instead of **cn**).
- Parameter encoded differently than expected (e.g., an input wildcard was properly escaped as a literal asterisk).
- Query hit an out-of-sync replica or a different LDAP server.

When diagnosing failures, log **logical endpoint, base, scope, filter/template name, ACL status**, and safe error codes; never immediately assume a user does not exist simply because one query returned 0 results.

## 14. Spring Boot Configuration and Enabling LDAP Repositories

In a Spring Boot project with a compatible starter, illustrative Maven dependency:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-ldap</artifactId>
    </dependency>
</dependencies>
~~~

Equivalent in Gradle Groovy:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-ldap'
}
~~~

These examples assume versions are managed via **Spring Boot BOM / Gradle dependency management**; do not mix incompatible manual versions of Spring Data LDAP, Spring LDAP, and Spring Framework.

Spring Data LDAP repositories can be enabled via auto-configuration or **@EnableLdapRepositories** in JavaConfig:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@Configuration(proxyBeanMethods = false)
@EnableLdapRepositories(
    basePackages = "org.example.directory.repository"
)
public class LdapRepositoryConfiguration {
}
~~~

This uses a placeholder package name. If Spring Boot already auto-discovers repositories and configures beans, avoid redundant duplicate scanning. You need an **LdapTemplate** wired to a **ContextSource** with valid URL, base DN, bind identity, and TLS settings.

### 14.1. Multiple LdapTemplates in One Application

If an application connects to two directories (e.g., **corporate AD** and **OpenLDAP lab**), never assume a repository automatically picks the right directory based on a **@Query** filter. **@Query** does not select the LDAP server; the repository uses whichever **LdapTemplate** it is configured/registered with.

With explicit configuration:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@Configuration(proxyBeanMethods = false)
@EnableLdapRepositories(
    basePackages = "org.example.corp.repository",
    ldapTemplateRef = "corporateLdapTemplate"
)
class CorporateLdapRepositoryConfiguration {
}
~~~

This example assumes **corporateLdapTemplate** is defined and points to the target directory; it will not run without declaring that bean. With multiple templates, cleanly separate repository packages, credentials, and search bases. A valid filter sent to the wrong LDAP server still yields wrong results or schema errors.

### 14.2. ContextSource Base and @Entry/@Query Base

Suppose:

~~~text
ContextSource base: dc=lab,dc=example
Entity @Entry base: ou=people
Query @Query base: ou=people
Full LDAP search base to observe: ou=people,dc=lab,dc=example
~~~

**Do not specify the full DN once in @Entry and again in ContextSource** when the framework already resolves relative paths. Whenever upgrading Spring Data LDAP or reorganizing repositories, write integration tests verifying the **actual search base** instead of trusting paper configuration. A path mistake can yield **noSuchObject (32)** or an empty list depending on API/error handling.

## 15. Verifying Filters with ldapsearch Before Running Java

**ldapsearch** is a handy tool to verify filters at the LDAP protocol level. It does not execute Spring Data LDAP, yet quickly reveals whether filters, DNs, search scopes, and ACLs work on the directory.

Set environment variables and enter the password interactively:

~~~bash
export LDAP_URI='ldaps://ldap.lab.example:636'
export BASE_DN='dc=lab,dc=example'
export PEOPLE_DN='ou=people,dc=lab,dc=example'
export READER_DN='uid=reader,ou=services,dc=lab,dc=example'
~~~

Search by uid:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$READER_DN" -W \
  -b "$PEOPLE_DN" -s sub \
  '(&(objectClass=inetOrgPerson)(uid=linh))' \
  dn uid cn sn mail
~~~

Find people who have mail and are not interns:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$READER_DN" -W \
  -b "$PEOPLE_DN" -s sub \
  '(&(objectClass=inetOrgPerson)(mail=*)(!(description=Intern)))' \
  dn uid cn mail description
~~~

Find people by **uid or mail** using a static filter:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$READER_DN" -W \
  -b "$PEOPLE_DN" -s sub \
  '(&(objectClass=inetOrgPerson)(|(uid=linh)(mail=linh@lab.example)))' \
  dn uid cn mail
~~~

When translating from **:identity / ?0** annotation syntax to **ldapsearch**, substitute **valid RFC 4515 escaped values**; `ldapsearch` knows nothing about @Query Java parameters.

### 15.1. Checking Equivalent Search Scopes

| @Query.searchScope | ldapsearch |
| --- | --- |
| **SearchScope.OBJECT** | **-s base** |
| **SearchScope.ONELEVEL** | **-s one** |
| **SearchScope.SUBTREE** | **-s sub** |

For instance, if a user resides deeper under **ou=contractors,ou=people**, **-s one** from **ou=people** skips that user; **-s sub** covers them if ACLs permit.

### 15.2. Comparing Using the Same Bind Account

When `ldapsearch` as admin sees data while the repository as `reader` returns empty, that is **not proof that @Query is wrong**. Run **ldapsearch with the exact same bind DN as the application**, plus identical endpoint, base, scope, filter, and attributes; only afterward investigate Java mapping.

If LDAPS fails due to untrusted certificates, fix the **truststore, CA, and hostname**—never disable TLS verification or switch to unencrypted simple bind.

### 15.3. Common Mistakes Typing Filters in the Shell

Wrap filters in **single quotes** in Bash/PowerShell where appropriate so the shell does not expand **\***, parentheses, or special characters. For octet-escaped filters, keep **backslash + hex digits** intact without letting the shell interpret or alter backslashes.

## 16. Writing Integration Tests for @Query

A unit test mocking a repository only proves the service called the expected Java method; it **does not verify the actual filter generated by Spring Data LDAP**, parameter encoding, or server schema/ACL rules. Test against an embedded LDAP server or lab directory with controlled data.

### 16.1. Fixture Dataset and Assumptions

Before tests run, the directory must contain the three sample users from section 3:

| uid | cn | sn | mail | description |
| --- | --- | --- | --- | --- |
| **linh** | Linh Nguyen | Nguyen | linh@lab.example | Engineer |
| **an** | An Tran | Tran | an@lab.example | Engineer |
| **binh** | Binh Le | Le | None | Intern |

Assumptions:

- Server publishes **inetOrgPerson**, **person**, and **organizationalPerson** schemas allowing sample attributes.
- **ou=people** exists and ContextSource base is configured consistently.
- Reader has **search/read** rights on the tested entries/attributes.
- No duplicate-uid entries exist in the test suffix; fixtures reset between runs.
- Tests use **LDAPS** or an embedded directory with explicit TLS settings.

### 16.2. JUnit 5: Exact uid and OR Queries

Suppose the repository declares:

~~~java
@Query("(&(objectClass=inetOrgPerson)(uid=:uid))")
List<DirectoryPerson> findMatchingUid(
    @Param("uid") String uid
);

@Query("(&(objectClass=inetOrgPerson)(|(uid=:identity)(mail=:identity)))")
List<DirectoryPerson> findByUidOrEmail(
    @Param("identity") String identity
);

@Query("(&(objectClass=inetOrgPerson)(!(mail=*)))")
List<DirectoryPerson> findWithoutMail();
~~~

Tests can be written as:

~~~java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
class RepositoryQueryIntegrationTest {
    @Autowired
    DirectoryPersonRepository repository;

    @Test
    void findsOneUserByUid() {
        List<DirectoryPerson> persons =
            repository.findMatchingUid("linh");
        assertEquals(1, persons.size());
        assertEquals("linh", persons.get(0).getUid());
    }

    @Test
    void matchesUidOrEmail() {
        List<DirectoryPerson> persons =
            repository.findByUidOrEmail("linh@lab.example");
        assertEquals(1, persons.size());
        assertEquals("linh", persons.get(0).getUid());
    }

    @Test
    void findsPersonWithoutMail() {
        List<DirectoryPerson> persons =
            repository.findWithoutMail();
        assertTrue(
            persons.stream()
                .anyMatch(p -> "binh".equals(p.getUid()))
        );
    }
}
~~~

To compile, the entity needs **getUid()**, **DirectoryPersonRepository** must declare the methods above, and the project needs Spring Boot test dependencies plus lab directory config. This is an **integration test template**, not a test already executed in your workspace.

### 16.3. Testing That Dangerous Characters Do Not Become Wildcards

A crucial test passes inputs containing special characters:

~~~java
@Test
void doesNotTreatAsteriskAsWildcardInUid() {
    // Requires repository.findMatchingUid declared in the test class.
    List<DirectoryPerson> matches =
        repository.findMatchingUid("lin*");

    // No uid in fixtures contains a literal asterisk.
    assertTrue(matches.isEmpty());
}
~~~

If the filter failed to escape, **(uid=lin*)** could match **linh**. When encoded properly, the input asterisk is literal and matches no fixture user. This test catches simple filter injection / wildcard expansion bugs.

Add another test with **(**, **)**, and **backslash** inputs to verify the filter neither morphs into different syntax nor throws unexpected filter syntax errors.

### 16.4. Testing Controlled Wildcards

With **findByCommonNamePrefix("Lin")**, fixtures should include **Linh Nguyen**. Verify all of the following:

- Input **"Lin"** returns Linh.
- Input **"L*"** does not let users widen wildcards when policy allows only literal prefixes.
- Empty or overly short inputs are rejected by the service before querying.
- **countLimit/timeLimit** are enforced according to framework version and provider.

Do not merely assert that the Spring context starts up. Run **actual LDAP searches** and verify returned **DNs and uids**.

### 16.5. Testing Base/Scope and ACLs

Temporarily move a fixture user into **ou=contractors,ou=people**, then:

1. With **SearchScope.ONELEVEL** from `ou=people`, results exclude the deeper user.
2. With **SUBTREE**, results include that user if ACLs allow.
3. Run the same filter under a restricted reader account to verify real behavior rather than assuming every entry is visible.
4. Move the fixture back or clean up test data so other cases remain order-independent.

**Never move or delete real production data** just to test search scope.

## 17. Troubleshooting When @Query Returns Wrong or Empty Results

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Query compiles but returns empty | Wrong base DN, insufficient scope, or ACL hides entries | Compare with `ldapsearch` using the same bind DN |
| **@Query** is ignored | Wrong package imported or repository not scanned | Check **org.springframework.data.ldap.repository.Query**, `@EnableLdapRepositories` |
| Input is valid yet nothing matches | Filter uses Java field **commonName** instead of LDAP attribute **cn** | Inspect `@Attribute` and schema |
| Named param fails to bind | Mismatched **:email**, **@Param**, or parameter name config | Use explicit `@Param` and bootstrap tests |
| Used **?1** for first parameter | LDAP `@Query` positional params start at **?0** | Re-index from 0 |
| Input **Lin*** fails to match prefix as expected | Default encoder escapes asterisks | Place static wildcard outside placeholder or use controlled `LikeEncoder` |
| SpEL output breaks filter / causes injection | SpEL output is not auto-escaped | Switch to direct parameter binding |
| Group query returns empty | Passed `uid` instead of full DN to `member`, or wrong `objectClass` | Verify group schema/type and DN syntax |
| Method expects one entry but multiple match | No uniqueness within scope | Fix method return contract and uniqueness rules |
| **sizeLimitExceeded (4)** | Exceeded client/server limit | Narrow filter/base; check indexes and limits |
| **timeLimitExceeded (3)** | Search took too long | Analyze filter, indexes, scope, LDAP server capacity |
| **noSuchObject (32)** | Search base does not exist or context base duplicated | Compare relative DN vs. full DN |
| **invalidCredentials (49)** | Bind failed | Check secret and bind identity, not the filter |
| **insufficientAccessRights (50)** | Lacks search/read rights or blocked by policy | Inspect ACLs for the exact bind identity |
| Invalid query filter | Unbalanced parentheses or wrong matching operator | Validate against RFC 4515, test with `ldapsearch` |
| LDAP returns entries but mapper fails | Missing MUST/field or different `objectClass` | Check `@Entry`/`@Attribute`, schema, DN |
| Query on AD behaves differently from OpenLDAP | Different attributes, matching rules, or schemas | Write server-specific tests |
| Query sees stale data | Reading an out-of-sync replica | Check endpoints and replication lag |

### 17.1. 8-Step Diagnostic Workflow

~~~mermaid
flowchart TD
    A["Repository @Query returns wrong result"] --> B["Check @Query package and method args"]
    B --> C["Inspect bound filter, avoid logging sensitive data"]
    C --> D["Verify ContextSource URL/base/bind identity"]
    D --> E["Run ldapsearch with same endpoint, base, scope, ACL"]
    E --> F{"Does filter match in CLI?"}
    F -->|No| G["Fix schema, filter, DN, scope, ACL, or data"]
    F -->|Yes| H["Check @Entry/@Attribute mapping and library version"]
    G --> I["Add integration regression test"]
    H --> I
~~~

Proceed in order:

1. Check **annotation/import name**: `@Query` must come from **Spring Data LDAP**.
2. Check **placeholder counts and names**, especially **:param** and **?0**.
3. Verify whether parameters use **direct binding** or **SpEL/property** expressions; handle escaping accordingly.
4. Check **ContextSource base**, **@Entry base**, **@Query base**, `searchScope`, and active endpoint.
5. Run **ldapsearch** with the application's **exact bind identity** to isolate filter/ACL issues.
6. Verify **objectClass**, attribute names, matching rules, and actual directory data.
7. Check **count/time limits, referrals, read timeouts, and pool exhaustion** if results fail or drop entries.
8. Add an integration test confirming the fix.

Never "try granting admin privileges" or disable TLS validation just to make all LDAP queries succeed. Those shortcuts mask bugs and introduce security risks.

## 18. Performance, Indexing, and Operational Limits

**@Query is a search filter; it does not create LDAP indexes.** The LDAP server evaluates the filter across the requested DN/scope; performance depends on server storage, schema, indexes, caches, and ACLs.

### 18.1. Avoid Scanning Overly Broad Subtrees

Example:

~~~text
Search base: dc=lab,dc=example
Scope: SUBTREE
Filter: (cn=*an*)
~~~

On very large directories, substring filters with leading wildcards can consume heavy resources, especially without matching substring indexes. When searching only for users, narrow **base = ou=people**, include **objectClass=inetOrgPerson**, set sensible count/time limits, and review indexes on heavily queried attributes.

### 18.2. AND/OR May Require Different Indexes

Filter:

~~~text
(&(objectClass=inetOrgPerson)(|(uid=linh)(mail=linh@lab.example)))
~~~

may need proper indexes on **uid**, **mail**, and common predicates, though exact indexing configuration depends on **OpenLDAP or Active Directory** capabilities and workload. Do not assume **raising pool maxTotal** speeds up unindexed searches; sometimes it just pushes higher load onto the server.

### 18.3. Handling Large Result Sets

LDAP repositories do not provide universal paging/sorting like JPA repositories. If a feature must export **tens of thousands of entries**, choose a server-supported **paged results control** or dedicated synchronization strategy, while managing:

- **ACLs and personal data** permitted for reading.
- **LDAP paged results controls** and actual server-side limits.
- **Search scope and filters** that do not pull overly broad sets.
- **Job timeouts** and resume capability after failures.
- **Replica synchronization policies**, avoiding assumptions that directory-wide reads represent an atomic transactional snapshot.
- **JVM memory**: loading all entries into one `List` can exhaust heap.

Never loop calling **@Query(countLimit=100)** repeatedly assuming each call returns the "next page." Without a paging control/cookie, repeated searches may simply return the same subset or inconsistent ordering.

### 18.4. Connection Pools and Concurrent Queries

When concurrent requests run searches, contexts are borrowed from the application's **ContextSource/pool**. Slow filters hold connections longer, raising **active** counts and **waiters**. Coordinate filter/index tuning with pool settings, **connect/read timeouts**, request concurrency, and LDAP server limits.

## 19. Practice Exercises

**Exercise 1 — Reading filters:** Break down every pair of parentheses in:

~~~ldap
(&(objectClass=inetOrgPerson)(|(uid=linh)(mail=linh@lab.example)))
~~~

Explain what is being ANDed and where the OR sits. Then modify the filter to match only entries that have **mail**.

**Exercise 2 — Named parameters:** Create a repository method accepting **surname** and **description**, using **@Query** with two **@Param** parameters. Test with **Nguyen/Engineer**, ensuring you do not accidentally filter by Java property **surname** instead of LDAP attribute **sn**.

**Exercise 3 — Positional parameters:** Rewrite Exercise 2 using **?0** and **?1**. Intentionally swap the two Java parameter positions in a test to observe why positional binding is fragile during refactoring.

**Exercise 4 — Presence:** Declare a filter finding people with mail and a filter finding people missing mail. Using the fixtures above, compare Linh, An, and Binh. Distinguish an absent attribute from an entry hidden by ACLs.

**Exercise 5 — Scope:** Create **ou=contractors** under **ou=people** and move one lab entry into it. Compare **SearchScope.ONELEVEL** vs. **SUBTREE**; explain why the same filter returns different entry counts.

**Exercise 6 — Injection:** Call a **@Query("(uid=:uid)")** method with inputs containing **\***, **(**, **)**, and **backslash**. Verify the query does not transform into another filter logic. Compare against a raw string concatenation in test code, while **never deploying that raw concatenation to production**.

**Exercise 7 — Wildcards:** Write a method finding **cn** starting with a prefix. Enforce a minimum prefix length, keep the wildcard inside the filter template, and verify user-supplied asterisks cannot expand scope beyond policy.

**Exercise 8 — Membership:** Create a `groupOfNames` in the lab and find groups containing DN **uid=linh,...**. Try passing a bare `uid` and explain the difference between a member DN and a `uid`.

**Exercise 9 — Limits:** Configure **countLimit=2/timeLimit=3000**. Insert more than two matching entries and observe server behavior, exceptions, and why `countLimit` does not produce a second page.

**Exercise 10 — LdapTemplate:** Convert a fixed `@Query` into **LdapTemplate.search** using **LdapQueryBuilder**, requesting only **uid/cn** and returning DTOs. Analyze when to choose each API.

## 20. Review Questions, Summary, and References

### 20.1. Review Questions

1. How does Spring Data LDAP's **@Query** differ from Spring Data JPA's **@Query**?
2. Why are an LDAP filter and a DN/search base two distinct parts of a `SearchRequest`?
3. How do **:uid** and **?0** bind parameters? Why is **?0** the first parameter?
4. How do you express AND, OR, NOT, and presence in an LDAP filter?
5. Why does **@Attribute(name="cn")** require filters to use **cn** instead of the Java field **commonName**?
6. When a user enters an asterisk in an exact-match parameter, how does the default encoder handle it?
7. Why must **@LdapEncode(LikeEncoder)** be paired with pattern validation?
8. Are values from **SpEL/property placeholders** automatically filter-escaped?
9. What do **base**, **searchScope**, **countLimit**, and **timeLimit** on `@Query` control?
10. Why does **countLimit=10** not create a paginated page of results?
11. Does the filter **(member=:dn)** require a bare `uid` or a member's full DN?
12. When the same filter works in `ldapsearch` yet `@Query` returns empty, which layers should you check?
13. Why does a repository query finding a person entry not prove the caller has been authenticated?
14. When should you use **LdapTemplate** instead of forcing every query into `@Query`?

### 20.2. Summary

**@Query** in Spring Data LDAP lets you attach a **static LDAP search filter** to a repository method and bind **dynamic values** using **:namedParameter** or **?0**. Filters use LDAP syntax such as **(&...)**, **(|...)**, **(!...)**, equality, presence, and substring—**not SQL/JPQL**. The annotation also provides **base**, **searchScope**, **countLimit**, and **timeLimit**, though these do not replace LDAP pagination or overall application deadlines.

**For security**, distinguish **bound String params** (escaped per filter syntax) from **SpEL/property placeholder values** (not auto-escaped). User-supplied asterisks must be handled properly: exact matches must keep them literal; wildcard searches should be enabled only intentionally with strict validation and limits. **@LdapEncode** can customize parameter encoding in supported versions, but never replaces authorization or ACLs.

**For operations**, always restrict searches to the proper **DN/scope**, check **objectClass/schema**, test filters with **ldapsearch** under the exact bind identity, and verify via **integration tests**. Use derived methods for simple criteria, **@Query** for complex fixed filters, and **LdapTemplate** when filters, attribute projections, or controls must vary at runtime.

### References

- [Spring Data LDAP — Query Methods](https://docs.spring.io/spring-data/ldap/reference/ldap/query-methods.html): **@Query**, named/positional binding, parameter encoding, **@LdapEncode**, SpEL, and property placeholders.
- [Spring Data LDAP — @Query API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/Query.html): **value/base/searchScope/countLimit/timeLimit** elements.
- [Spring Data LDAP — @LdapEncode API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/LdapEncode.html): per-parameter encoding options and limitations.
- [Spring Data LDAP — LdapEncoder API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/LdapEncoder.html): default encoder, LikeEncoder, and NameEncoder.
- [Spring Data LDAP — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html): ODM, **LdapRepository**, **ldapTemplateRef**, and paging/sorting limitations.
- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): **LdapQueryBuilder**, filter criteria, search base/scope, hardcoded filters, and escaping.
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html): **@Entry**, **@Attribute**, **@Id**, and entry mapping.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): search/lookup methods, resource management, and mappers.
- [RFC 4515 — LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html): filter syntax, substring/presence, and escape octets.
- [RFC 4514 — LDAP Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html): Distinguished Name representation and escaping.
- [RFC 4511 — LDAPv3 Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): SearchRequest, SearchResult, limits, and result codes.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html): schemas, objectClass, attributeTypes, and DIT.
