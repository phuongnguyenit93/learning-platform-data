# Parameter Encoding Mechanisms and Limitations of Dynamic Expressions

When a repository method receives an email, username, or search term from a user, that value may become part of an **LDAP search filter**. If the input string is concatenated straight into the filter, special characters can alter the condition structure, causing the query to return more entries than intended or causing **LDAP injection**. You must therefore understand what the framework encodes, which dynamic expressions are protected automatically, and what the developer must control explicitly.

In **Spring Data LDAP**, repositories support queries derived from method names as well as queries declared with **@Query**. For string-based queries, directly bound parameters have an encoding mechanism; the **@LdapEncode** annotation lets you pick a custom encoder. However, **SpEL** and **Property Placeholders** are Value Expressions and are not automatically escaped according to LDAP filter rules. **Spring LDAP's LdapQueryBuilder** also provides ways to construct filters with safe value encoding.

This lesson belongs to the **Repository Queries** chapter of the **SPRING_DATA_LDAP** module. You will learn **RFC 4515**, distinguish filter-value encoding from DN escaping, use named/positional parameters, choose an **LdapEncoder**, constrain wildcards, control dynamic expressions, build queries with **LdapQueryBuilder**, protect attributes/base/scope, and test against injection and Unicode edge cases.

> **Core principle:** Encode **assertion values** for the filter context. Never encode an entire filter as a value, never use DN escaping in place of filter escaping, and never let untrusted data choose attributes, operators, AND/OR structure, base DNs, or search scope.

## 1. Why Do LDAP Parameters Need Encoding?

LDAP search filters have their own syntax. For example:

~~~text
(&(objectClass=inetOrgPerson)(mail=linh@example.test))
~~~

The application wants to find an entry by email. If the value is concatenated directly into the string:

~~~java
String filter =
    "(&(objectClass=inetOrgPerson)(mail=" + email + "))";
~~~

then an input containing syntax characters can close the current assertion and inject another condition. For example, a crafted input:

~~~text
*)(|(objectClass=*)
~~~

When concatenated, the filter becomes:

~~~text
(&(objectClass=inetOrgPerson)(mail=*)(|(objectClass=*)))
~~~

The query meaning changed: instead of matching an exact email, the filter can match huge numbers of entries. This is **LDAP injection**. Its impact depends on the bind identity's read permissions and accessible directory data.

### 1.1. Encoding Protects Syntax Boundaries

The goal is for input data to always be interpreted as **a value**, never turning into an operator or new filter branch. For instance, a literal asterisk must be represented differently from a substring wildcard:

~~~text
User-supplied value:    linh*admin
Escaped filter value:   linh\2aadmin

Filter:
(uid=linh\2aadmin)
~~~

The server compares against a value containing a literal asterisk in the attribute. It does not interpret that asterisk as a wildcard.

### 1.2. Encoding Is Not Authorization

A properly encoded filter can still search too broadly if the application picks an inappropriate base DN or scope. Encoding protects only value syntax; read permissions are still governed by **LDAP ACLs**, bind identity, and application authorization.

## 2. LDAP Search Filter Escaping Rules

Filter string representation is specified in **RFC 4515** (current Spring Data LDAP documentation still refers to encoding compatible with RFC 2254, the predecessor of RFC 4515). Inside an assertion value, special octets must be represented by a backslash followed by two hex digits:

| Character / Octet | Filter Representation |
| --- | --- |
| Asterisk **\*** | **\2a** |
| Left parenthesis **(** | **\28** |
| Right parenthesis **)** | **\29** |
| Backslash **\\** | **\5c** |
| NUL **0x00** | **\00** |

Example:

~~~text
Input:
  a*(b)\c

Filter assertion value:
  a\2a\28b\29\5cc

LDAP filter:
  (uid=a\2a\28b\29\5cc)
~~~

For Unicode characters requiring escaping, RFC 4515 requires handling their **UTF-8 octets**, rather than turning a multi-byte Unicode character into a single hex code. Use the library's encoder rather than writing custom `replace` functions unless you have a specialized requirement.

### 2.1. Literal Asterisks vs. Intentional Wildcards

Inside a filter, an asterisk can carry two meanings:

- **Literal asterisk**: an actual character in the value; must be encoded as **\2a**.
- **Substring wildcard**: a filter wildcard operator; intentionally preserved at pattern positions.

You cannot distinguish the two cases simply by inspecting the input string if the API does not define a pattern contract. For example, finding the exact string **a*b** differs from finding all values starting with **a** and ending with **b**.

### 2.2. Never Double-Encode

If an already filter-encoded value is passed through an encoder a second time, backslashes in the escape sequences can be re-encoded into **\5c**. As a result, the filter searches for a different string than intended.

Choose one layer responsible for encoding: **repository parameter binding**, **LdapQueryBuilder**, or an explicit helper for Value Expressions. Never manually encode before calling a repository and also rely on the framework to encode again.

## 3. Distinguishing Filter Escaping from DN Escaping

LDAP filters and Distinguished Names have two separate grammars:

| Context | Standard / Utility | Purpose |
| --- | --- | --- |
| Assertion value in search filter | RFC 4515; **LdapEncoder.filterEncode(...)** | Keep data inside a filter value |
| RDN/DN | RFC 4514; **LdapEncoder.nameEncode(...)** or JNDI Name API | Escape names in the directory tree |
| LDIF attribute value | RFC 2849 | Represent data in LDIF files |

Example of a username containing a comma:

~~~text
RDN:
uid=linh\,nguyen

Filter finding attribute uid whose value contains a comma:
(uid=linh\2cnguyen)
~~~

The two escaped strings differ because they belong to different contexts. Do not use **nameEncode** to escape assertion values, and do not use **filterEncode** to build DNs.

When constructing DNs dynamically, prefer **LdapNameBuilder** or JNDI **LdapName/Rdn** to build each RDN. Never assemble DNs by concatenating arbitrary input strings.

If a filter's assertion value is itself a DN (such as the value of the **member** attribute), two context layers apply: first construct a valid DN using the Name API / RFC 4514; then encode the full DN string as **a filter assertion value** per RFC 4515. Inner DN escaping does not replace outer filter escaping.

## 4. Two Ways to Declare Queries in Spring Data LDAP

Repository query methods generally fall into two categories:

| Category | How It Is Defined | When to Use |
| --- | --- | --- |
| **Derived query** | Spring parses method names like `findByLastnameAndFirstname` | Common criteria using supported keywords |
| **Declared query** | Uses **@Query** with an explicit LDAP filter | Custom filter structures or compound conditions |

Derived query example:

~~~java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<Person> {

    List<Person> findByLastname(String lastname);

    List<Person> findByLastnameAndFirstname(
        String lastname,
        String firstname
    );
}
~~~

**LdapRepository** takes only the entity type; the default ID is **javax.naming.Name**, because Spring LDAP ODM uses the DN as the entry identifier.

The method name is parsed into predicates over entity properties. For example, two conditions can produce a filter equivalent to:

~~~text
(&(objectclass=person)
  (lastname=Nguyen)
  (firstname=Linh))
~~~

Derived queries are not an arbitrary expression language. They only support properties and operators implemented by Spring Data LDAP. When requirements do not fit supported keywords or need finer filter control, use **@Query** or **LdapQueryBuilder**.

## 5. Named and Positional Parameters in @Query

Spring Data LDAP supports two ways to bind parameters to filters in **@Query**:

- **Named parameter**: parameter name prefixed with a colon, e.g., **:emailAddress**.
- **Positional parameter**: zero-based index, e.g., **?0**.

Named parameter example:

~~~java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.data.ldap.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository
        extends LdapRepository<Person> {

    @Query("(&(objectClass=inetOrgPerson)(mail=:emailAddress))")
    Optional<Person> findByMail(
        @Param("emailAddress") String emailAddress
    );
}
~~~

Named parameters are easier to read when methods take multiple arguments and are safer when refactoring argument order.

Positional parameter example:

~~~java
@Query("(&(objectClass=inetOrgPerson)(sn=?0)(cn=?1))")
List<Person> findBySurnameAndCommonName(
    String surname,
    String commonName
);
~~~

Here **?0** is `surname` and **?1** is `commonName`. When adding or reordering parameters, review the query carefully since positions are not self-describing.

### 5.1. Directly Bound Parameters Are Encoded

According to Spring Data LDAP documentation, parameters of **String-based queries** are encoded according to RFC 2254/RFC 4515 rules. This protects values when the framework substitutes parameters into the filter string.

That does not mean the query string itself can come from input. **The @Query structure must be a filter written and reviewed by developers**; only parameter values are bound and encoded.

### 5.2. Never Add Parentheses or Wildcards Around Parameters by Concatenating Strings

Keep the filter template static and bind values. When substring searches are needed, choose operators/encoders designed for wildcards instead of concatenating user input into a full filter.

## 6. @LdapEncode and Choosing an Encoder

**@LdapEncode** lets you specify an encoder for a query method parameter. When omitted, Spring Data LDAP uses a default encoder based on filter encoding equivalent to **org.springframework.ldap.support.LdapEncoder.filterEncode(String)** for directly bound parameters in String-based queries.

Spring Data LDAP's **LdapEncoder** API is a strategy interface for encoding filter values. Built-in options include:

| Encoder | Meaning |
| --- | --- |
| **LdapEncoder.filterEncode(...)** (Spring LDAP helper) | Escapes filter values; encodes literal asterisks |
| **LdapEncoder.LikeEncoder** (Spring Data LDAP) | Escapes special characters while preserving asterisks for LIKE patterns |
| **LdapEncoder.NameEncoder** (Spring Data LDAP) | Applies name encoding rules; meant only for appropriate DN contexts |
| Custom encoder | Custom encoding rules; author must ensure injection safety |

**NameEncoder** follows DN encoding rules, not general filter-value encoding. For a DN placed inside an assertion value, ensure both the inner DN and outer filter layer are encoded properly; do not pick `NameEncoder` merely because a value looks like a name.

Example preserving wildcards in a query pattern:

~~~java
import org.springframework.data.ldap.repository.LdapEncode;
import org.springframework.data.ldap.repository.LdapEncoder;
import org.springframework.data.ldap.repository.Query;
import org.springframework.data.repository.query.Param;

@Query("(&(objectClass=inetOrgPerson)(cn=:pattern))")
List<Person> findByCommonNamePattern(
    @LdapEncode(LdapEncoder.LikeEncoder.class)
    @Param("pattern") String pattern
);
~~~

If passed **Linh***, the encoder keeps the trailing wildcard to find names starting with Linh. Other special filter characters must still be encoded.

### 6.1. Wildcards Must Be Part of the API Contract

**LikeEncoder** preserves asterisks in values. Therefore, never pass arbitrary user-supplied strings without pattern validation. If an endpoint allows only prefix search, construct the pattern in the service from a validated literal string and restrict wildcards per business rules.

For example, the API can accept **prefix** and the service builds **prefix + "*"**; clients are not allowed to insert wildcards in the middle or at the start of the string.

### 6.2. Custom Encoders Must Have a No-Arg Constructor

Spring Data LDAP documentation requires **LdapEncoder** implementations to provide a no-arg constructor so they can be instantiated during repository initialization. An encoder must:

- Completely encode special characters per RFC 4515.
- Preserve wildcards only if the API explicitly permits them.
- Handle `null` per framework contracts.
- Avoid relying on mutable state or `ThreadLocal`.
- Have unit tests for ASCII, Unicode, backslashes, NUL, and attack payloads.

**@LdapEncode** and the **LdapEncoder** strategy were introduced in Spring Data LDAP **3.5**. On older versions, inspect the available APIs and use supported safe filter-building techniques; do not copy annotations from newer examples into older dependencies.

Never write a homemade encoder that only replaces **(** and **)**; doing so can still miss asterisks, backslashes, or NUL bytes.

## 7. Encoding Limitations with Derived Queries

Derived queries are generated from method names and entity properties. Common keywords include:

| Keyword | Example | Filter Semantics |
| --- | --- | --- |
| No keyword | **findByFirstname(name)** | Equality |
| **StartingWith** | **findByFirstnameStartingWith(name)** | Prefix |
| **EndingWith** | **findByFirstnameEndingWith(name)** | Suffix |
| **Containing** | **findByFirstnameContaining(name)** | Substring |
| **Like** | **findByFirstnameLike(pattern)** | Pattern per store keyword rules |
| **Not** | **findByFirstnameNot(name)** | Negation |
| **IsNull / IsNotNull** | **findByFirstnameNull() / findByFirstnameNotNull()** | Attribute absent/present per query semantics |
| **GreaterThanEqual** | **findByAgeGreaterThanEqual(age)** | `>=` comparison |
| **LessThanEqual** | **findByAgeLessThanEqual(age)** | `<=` comparison |

**@LdapEncode does not apply to derived query methods.** Do not attach this annotation expecting it to swap the encoder for queries derived from method names. When exact encoder/wildcard control is needed, switch to String-based **@Query** with an appropriate encoder or build the query with **LdapQueryBuilder**.

Do not extrapolate keywords from Spring Data JPA to LDAP. Operators, data types, and matching rules depend on the store and LDAP schema. A method name valid in another repository is not guaranteed to be supported by Spring Data LDAP.

According to current Spring LDAP Repositories documentation, LDAP repositories do not support paging and sorting the way relational stores do due to LDAP protocol characteristics. Use query **countLimit/timeLimit** to bound single searches. For iterating large datasets, use appropriate Spring LDAP APIs such as paged-results controls rather than assuming repository `Pageable` will work.

## 8. SpEL in @Query: Expressions Do Not Auto-Escape

Spring Data LDAP allows **SpEL Value Expressions** to access parameters by index/name or call bean methods. Example:

~~~java
@Query("(&(objectClass=inetOrgPerson)(mail=?#{[0]}))")
List<Person> findByMailUsingExpression(String mail);
~~~

The value **?#{[0]}** is evaluated via SpEL. **Values returned by SpEL are not automatically escaped under RFC 2254/RFC 4515.** This is a crucial difference from directly bound parameters like **:mail** or **?0**.

### 8.1. Encode Explicitly Inside the Expression

If you need SpEL, invoke the filter encoder helper before the value enters the filter:

~~~java
@Query(
    "(&(objectClass=inetOrgPerson)"
    + "(mail=?#{T(org.springframework.ldap.support.LdapEncoder)"
    + ".filterEncode([0])}))"
)
List<Person> findByMailWithEncodedExpression(String mail);
~~~

This example uses Spring LDAP's static **LdapEncoder.filterEncode** method. Check expression syntax and your project's Spring Data LDAP version when implementing. When SpEL features are not needed, prefer direct parameter binding to reduce the surface area you must manage manually.

### 8.2. SpEL Can Invoke Bean Methods

SpEL can access arguments and bean methods per Value Expressions configuration. While useful for reading the principal or configuration variables, that does not turn an expression into a safe automatic parameter-binding mechanism. Every final value entering an assertion value must still be encoded properly.

Never allow users to submit raw SpEL strings for evaluation. Expressions inside annotations are developer-controlled configuration; inputs should only be plain data passed through controlled handling.

## 9. Property Placeholders: Configuration Values Also Need Verification

Property Placeholders allow queries to vary by environment configuration:

~~~java
@Query(
    "(&(objectClass=inetOrgPerson)"
    + "(stage=:?${myapp.directory.stage:dev}))"
)
List<Person> findPeopleAtConfiguredStage();
~~~

The property value is resolved from the Spring `Environment`. Per Spring Data LDAP documentation, values provided by Property Placeholders are **not automatically escaped per RFC 2254**.

Properties in config files may be considered trusted configuration if only operators can modify them. Even so, validate format/allowlists so a misconfigured property cannot accidentally corrupt the filter or widen a query.

### 9.1. Use Allowlists for Finite Configuration Values

If `stage` only accepts **dev**, **test**, and **prod**, convert it to an enum or validate against an allowed set before inserting it into a query. Never use property placeholders to carry request data, tenant names, or user-entered content.

### 9.2. Do Not Confuse Property Placeholders with Parameter Binding

Property placeholders resolve from the `Environment` during query creation; they do not share the same contract as directly bound method parameters. Do not rely on **@LdapEncode** on a method parameter thinking a placeholder value is also encoded.

## 10. LdapQueryBuilder for Safe Dynamic Filters

When conditions must vary per request, **LdapQueryBuilder** is generally preferable to assembling filter strings. The builder lets you configure base, scope, attributes, and time/count limits before declaring filter criteria.

~~~java
import static org.springframework.ldap.query.LdapQueryBuilder.query;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

LdapQuery findPersonByMail(String mail) {
    return query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("uid", "cn", "mail")
        .countLimit(100)
        .timeLimit(2000)
        .where("objectClass").is("inetOrgPerson")
        .and("mail").is(mail);
}
~~~

The builder encodes unsafe characters in filter values. It does not require the service to escape `mail` manually before calling **is(mail)**.

### 10.1. Parameterized Filter Format

When an explicit filter is needed, use the **filter(String format, Object... params)** overload:

~~~java
LdapQuery query = query().filter(
    "(&(objectClass=inetOrgPerson)(mail={0}))",
    mail
);
~~~

This overload uses **MessageFormat** for the filter template and encodes the parameters. The template must be a fixed string controlled by the application; only values passed via `params` are dynamic data.

### 10.2. filter(String) Does Not Encode

The overload:

~~~java
LdapQuery query = query().filter(
    "(&(objectClass=inetOrgPerson)(mail=" + mail + "))"
);
~~~

neither validates nor escapes the filter string. Spring LDAP warns against calling **filter(String hardcodedFilter)** with direct input or concatenated strings. Use it only when the entire filter is a pre-written, reviewed trusted literal.

Do not mix **filter(...)** with **where(...)** on the same builder; the API requires choosing one filter-declaration style.

## 11. Attribute Names and Operators Are Not Value Parameters

Parameter encoding protects only **assertion values**. It does not turn every part of a filter into a safe parameter. For example:

~~~text
(mail={value})
^    ^
|    +-- assertion value can be encoded
+------- attribute description is filter structure
~~~

Never build queries that take an attribute name straight from a request and concatenate it into a filter:

~~~java
import org.springframework.ldap.support.LdapEncoder;

// Unsafe: attributeName is untrusted data.
String filter = "(" + attributeName + "="
    + LdapEncoder.filterEncode(value) + ")";
~~~

Filter encoding does not validate attribute names. If users may search across multiple fields, map their choice through an **allowlist**:

~~~java
enum PersonSearchField {
    EMAIL,
    COMMON_NAME
}

String attributeFor(PersonSearchField field) {
    return switch (field) {
        case EMAIL -> "mail";
        case COMMON_NAME -> "cn";
    };
}
~~~

The service accepts a parsed/validated enum, selects a fixed attribute name, and passes the value to **LdapQueryBuilder.where(attribute).is(value)**. Never accept arbitrary LDAP attribute names from clients.

### 11.1. Operators Must Also Be Decided by the Application

Never let requests supply **=**, **>=**, **~=**, **~**, or **AND/OR/NOT** fragments directly into a filter. Convert operator choices to an enum and map to predefined builder branches. For example, allow only **EXACT**, **PREFIX**, or **CONTAINS**, each with its own query-construction path.

### 11.2. Filter Structure Cannot Be Parameterized via Value Binding

Named/positional parameters in **@Query** are for values—not attribute names, operators, parentheses, search scopes, or returned attribute lists. When structure must vary per request, use code to select among vetted query branches or use a builder to compose valid criteria.

## 12. Base DN, Search Scope, and Returning Attributes Also Need Allowlists

Filters are not the only factor shaping data scope. **Base DN**, **search scope**, attribute lists, and result limits determine which directory subtree is searched and what data comes back.

| Component | What Not to Do | How to Control |
| --- | --- | --- |
| **base DN** | Accept arbitrary DNs from requests | Map tenant/organization IDs to provisioned DNs |
| **search scope** | Let clients pick BASE/ONELEVEL/SUBTREE unrestricted | Choose scope per use case and authorization |
| **attributes** | Let clients request every attribute, including sensitive ones | Allowlist returned attributes |
| **countLimit** | Leave unbounded when queries could match an entire subtree | Set sensible limits |
| **timeLimit** | Let searches run indefinitely | Set appropriate deadlines |
| **controls** | Accept arbitrary control OIDs from clients | Enable only application-supported controls |

The **@Query** annotation also provides **base**, **searchScope**, **countLimit**, and **timeLimit**. `base` supports parameter binding per the API, yet its value is a DN rather than a filter assertion value: validate DNs/tenants against an allowlist and use the Name API / proper DN escaping. Search scope is a bounded selection and should not come from arbitrary client strings.

The query builder example in section 10 limits base, scope, attributes, count, and time. Those bounds help control load and reduce accidental exposure of sensitive data, though **they do not replace ACLs on the LDAP server**.

### 12.1. Never Build Tenant DNs via String Concatenation

In a multi-tenant system, map tenant keys to stored/validated DNs. Never take a tenant string from a request and append it onto a base DN. When constructing a DN from an RDN value, use **LdapNameBuilder** or the JNDI Name API to encode according to DN grammar, while still verifying the tenant is authorized to access that branch.

## 13. LIKE, Substring Search, and Wildcard Controls

Wildcards are useful for prefix or substring searches, though they can make queries costlier and broader:

| Need | Filter Logic | API Example |
| --- | --- | --- |
| Equality | **(cn=Linh Nguyen)** | **is(value)** |
| Prefix | **(cn=Linh*)** | **StartingWith** or **like** with pattern |
| Suffix | **(cn=*Nguyen)** | **EndingWith** |
| Contains | **(cn=*Linh*)** | **Containing** |
| Presence | **(cn=*)** | **isPresent() / NotNull** |

For equality, asterisks in input must be escaped. For prefix/contains, wildcards are added intentionally by the application. Never let users turn every query into **\*value\*** when an endpoint only needs equality.

### 13.1. Prefix Searches Are Usually Easier to Control Than Contains

Directory servers can optimize matching rules/indexes for equality or prefix searches depending on configuration. Substring filters with leading wildcards often force the server to scan far more entries without specialized indexes. Check indexing and query performance against a real directory; never assume all filters have identical cost.

### 13.2. Limit Input Length and Result Counts

Validate input length, restrict wildcards, and set **countLimit/timeLimit**. For large directories, consider paged results and page limits. An injection-free filter can still become a denial-of-service vector if it permits unrestricted broad queries.

## 14. What Are the Limits of Dynamic Expressions?

A query method can vary **values** at runtime, yet not every part of a filter is an expression parameter. The table summarizes:

| Mechanism | Dynamic Values? | Auto-Encoded? | Notes |
| --- | --- | --- | --- |
| Derived query parameter | Yes | Per store query derivation | Does not apply custom **@LdapEncode** |
| **@Query** named/positional parameter | Yes | Yes, per RFC 2254 for String-based queries | For direct values |
| **@LdapEncode** | Selects encoder for direct parameter | Yes, per chosen encoder | Does not apply to derived queries or Value Expressions |
| **SpEL Value Expression** | Can access arguments/beans | **No** | Must encode explicitly |
| **Property Placeholder** | Can read from Environment | **No** | Validate/allowlist or encode explicitly |
| **LdapQueryBuilder.where().is(...)** | Yes | Yes | Ideal for dynamic value queries |
| **LdapQueryBuilder.filter(format, params)** | Yes | Yes for params | Template must be static and use `MessageFormat` |
| **LdapQueryBuilder.filter(String)** | Arbitrary filter string | **No** | Use only with trusted literals |

### 14.1. Expressions Are Not Prepared Statements

The LDAP protocol transmits a constructed filter inside the search request; it has no prepared statements like JDBC. Spring Data LDAP binds/encodes parameters at the query-builder layer to preserve filter boundaries. Do not describe this mechanism as a server-side prepared statement bound separately over the wire protocol.

### 14.2. Dynamic Expressions Should Not Choose Access Scope

Never use SpEL or property placeholders to pick root DNs, sensitive attributes, ACLs, bind identities, or authorization filters from user input. Those belong to security configuration and policy—they must be determined by the application and policy, not by client-controlled query strings.

## 15. Comparing Three Ways to Handle the Same Email Lookup

Suppose an application looks up a person by user-supplied email:

### Approach A — Repository `@Query` with Named Parameter

~~~java
@Query("(&(objectClass=inetOrgPerson)(mail=:mail))")
Optional<Person> findByMail(@Param("mail") String mail);
~~~

The **mail** parameter is bound directly and encoded by the String-based query mechanism. This is usually simplest when the filter structure is fixed.

### Approach B — SpEL Expression

~~~java
@Query(
    "(&(objectClass=inetOrgPerson)"
    + "(mail=?#{T(org.springframework.ldap.support.LdapEncoder)"
    + ".filterEncode([0])}))"
)
Optional<Person> findByMailExpression(String mail);
~~~

Expression outputs do not auto-encode. Here the code calls **filterEncode** explicitly. If you omit the helper call, do not assume **@LdapEncode** will handle the expression automatically.

### Approach C — `LdapQueryBuilder`

~~~java
LdapQuery query = query()
    .base("ou=people")
    .where("objectClass").is("inetOrgPerson")
    .and("mail").is(mail);

return ldapTemplate.search(
    query,
    new PersonAttributesMapper()
);
~~~

The builder encodes condition values. This approach shines when a service composes predicates dynamically from validated choices.

### 15.1. Which Should You Choose?

- Use **derived queries** for standard, simple conditions supported by the store.
- Use **@Query** when filters have fixed structure and belong right next to repository methods.
- Use **LdapQueryBuilder** when assembling dynamic predicates in Java code.
- Use **SpEL** only when you genuinely need Value Expressions/bean access, and encode the expression output explicitly.
- Use **filter(String)** strictly for static, reviewed literal filters.

## 16. Compound AND/OR Filters Must Be Built from Trusted Branches

For instance, a user can choose to search by email or common name. Translate that choice into query branches in code:

~~~java
LdapQuery queryByEmail(String email) {
    return query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("mail").is(email);
}

LdapQuery queryByName(String name) {
    return query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("cn").is(name);
}
~~~

The service decides which method to call after validating an enum and permissions. If an OR across predicates is needed, use `LdapQueryBuilder`'s condition combinators or build a **Filter** object from fixed components.

Never accept a full filter string like **(&(objectClass=*)(|(mail=...)(cn=...)))** from a client. Clients send only search data; the application controls the filter structure.

### 16.1. `LdapQueryBuilder` Does Not Make Every Input String Safe

The builder escapes **filter values** when using criteria APIs or parameterized filter formats. However, attribute names, base DNs, scope, query format strings, and controls still come from the caller. If the caller derives them from untrusted input, validate and allowlist them separately.

## 17. Encoding Errors and Fixes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Cannot find string containing literal asterisk | Asterisk got double-encoded or treated as wildcard | Pick equality encoder and test literals |
| LIKE returns no results | Default encoder escaped the asterisk | Use `LikeEncoder` or a matching builder pattern |
| Results are overly broad | Client-controlled wildcards or string-concatenated filters | Bound patterns, bind values, review filters |
| Filter invalid syntax | Unencoded parentheses/backslash/NUL | Use `filterEncode`/builder |
| Search returns many users | Filter injection or overly broad base/scope | Inspect final filter, base, scope, and ACLs |
| DN with comma fails | Used `filterEncode` on a DN | Use `LdapNameBuilder`/JNDI Name API |
| SpEL alters filter structure | Expression value was not escaped | Call `filterEncode` explicitly |
| Placeholder corrupts filter | Property value contains syntax characters | Validate/allowlist and encode contextually |
| Double-encoded query fails to match | Escape backslashes got escaped a second time | Encode strictly once |
| Attribute name gets injected | User input placed as attribute name | Map enum to an allowlist |
| Filter runs too slowly | Contains/leading wildcard, overly broad base | Restrict scope, time/count limits, check indexes |

### 17.1. Never Log Full Sensitive Data

When debugging, log the query template or a redacted version masking assertion values. Never log emails, phone numbers, user identifiers, or sensitive directory values without business justification and policy approval. When investigating injection attempts, log request IDs, operation type, and validation status rather than raw inputs that might contain PII.

## 18. Testing Encoding and LDAP Injection

A unit test suite for an encoder should cover:

| Input | What to Verify |
| --- | --- |
| **alice** | Normal values remain unchanged unnecessarily |
| **a*b** | Literal asterisk is escaped in equality |
| **a(b)** | Both parentheses are escaped |
| **a\b** | Backslash is escaped |
| String with NUL | NUL is represented per RFC 4515 or rejected per contract |
| Vietnamese / Unicode | Values round-trip intact |
| ***)(|(objectClass=*)** | Cannot break out of the assertion value |
| Very long string | Bounded by application policy |
| Pattern with wildcards | Preserves only API-permitted wildcards |

### 18.1. Testing Repositories Directly

In integration tests against an isolated LDAP server:

1. Create a fixture entry whose mail contains special characters if schema/test server permits.
2. Call repository methods with strings containing **\***, parentheses, and backslashes.
3. Verify only exact matching entries return.
4. Call methods with sample injection payloads.
5. Verify queries do not return the whole subtree or unrelated entries.
6. Test SpEL/placeholder methods that have proper encoding helpers.
7. Test LIKE with valid patterns and verify disallowed patterns are rejected per allowlist.

### 18.2. Testing Generated Filters and Server Behavior

Encoder unit tests verify escaped bytes/strings, while integration tests prove the LDAP server interprets the filter properly. Whenever possible, test all of:

- The filter string built at the framework layer.
- Actual server results.
- Base DN and scope.
- Search count/time limits.
- Bind identity ACLs.

Do not assert only an internal filter string and conclude injection is prevented; prove payloads cannot alter the returned result set.

### 18.3. Controlled Fuzz Testing

You can generate strings containing **\0**, **\***, **(**, **)**, **\\**, Unicode, combining marks, and long strings to test encoders. Run fuzz tests in isolated test environments—never against production directories or real accounts, since payloads can trigger wide queries and heavy load.

## 19. Repository Query Design Checklist

~~~text
[ ] Query templates are application-controlled, never raw filters from requests
[ ] Directly bound values use named/positional parameters
[ ] SpEL values are explicitly passed through filterEncode
[ ] Property placeholders are validated/allowlisted and encoded if needed
[ ] @LdapEncode is used only on directly bound parameters of String queries
[ ] LikeEncoder preserves wildcards strictly per the API contract
[ ] Derived queries use keywords supported by Spring Data LDAP
[ ] Attribute names map from an allowlist/enum
[ ] AND/OR/NOT operators are constructed by the application
[ ] Base DN and search scope are constrained by authorization
[ ] Returning attributes exclude unnecessary sensitive data
[ ] Count/time limits fit the use case
[ ] Filter values are never double-encoded
[ ] DN escaping and filter escaping are kept strictly separate
[ ] Encoder unit tests and LDAP injection integration tests have run
[ ] LDAP ACLs are configured independently of encoding
~~~

## 20. Practice Exercises, Review Questions, and Takeaways

### 20.1. Practice Exercises

Create a **PersonRepository** for the lab directory and complete the following:

1. Write derived queries searching by surname, firstname, and email.
2. Write **@Query** methods with named parameters and positional parameters; compare readability during refactoring.
3. Find entries whose email contains **+**, **\***, or parentheses in fixture data.
4. Write a test proving a literal **\*** filter and a substring wildcard yield different results.
5. Test payload ***)(|(objectClass=*)** against concatenated filter code in an isolated test; observe the altered filter.
6. Replace string concatenation with **@Query** direct binding and verify the results.
7. Create a method using **@LdapEncode(LdapEncoder.LikeEncoder.class)** for prefix/contains patterns; add validation restricting wildcards.
8. Create a SpEL-based method; first observe that the expression does not auto-escape, then add **LdapEncoder.filterEncode**.
9. Create a query using a property placeholder and verify config values are allowlisted.
10. Build the same condition with **LdapQueryBuilder.where().is(...)** and **filter(format, params)**.
11. Write a search-field enum mapped to an allowlist of attributes; reject arbitrary attribute names.
12. Constrain base DN, scope, attributes, countLimit, and timeLimit.
13. Write integration tests for Unicode, NUL, backslashes, parentheses, and injection payloads.
14. Write a short note recording the exact Spring Data LDAP version in use and the encoding APIs available in that version.

### 20.2. Review Questions

1. Why can concatenating user input into an LDAP filter cause LDAP injection?
2. Which special octets does RFC 4515 require escaping?
3. Why does a literal asterisk differ from a substring wildcard?
4. How does filter escaping differ from DN escaping?
5. What is the syntax for named parameters and positional parameters in `@Query`?
6. How are directly bound parameters of a String-based `@Query` encoded?
7. Does `@LdapEncode` apply to derived queries?
8. Why can the default filter encoder affect LIKE queries?
9. Which character does `LikeEncoder` preserve, and how must inputs be constrained?
10. Why are SpEL and Property Placeholders not auto-escaped?
11. How do you invoke `filterEncode` inside SpEL?
12. What is the difference between `LdapQueryBuilder.filter(String)` and `filter(String, Object... params)`?
13. Why can value parameters not substitute for attribute names or operators?
14. How do base DN, search scope, and returning attributes affect data scope?
15. How do you prove an integration test blocks LDAP injection payloads?

### 20.3. Key Takeaways

**LDAP filters are a language with dedicated syntax.** User data must stay confined inside assertion values via **RFC 4515** escaping. Spring Data LDAP supports named/positional parameters in **@Query**; directly bound parameters of String-based queries are encoded. **@LdapEncode** lets you choose an encoder for direct parameters, though it does not apply to derived queries or Value Expressions. SpEL and Property Placeholders do not auto-escape, so encode explicitly or enforce allowlists.

**LdapQueryBuilder.where().is(...)** and **filter(format, params)** build dynamic filters with encoded values; **filter(String)** neither validates nor escapes. Wildcards must only be preserved intentionally; attribute names, operators, base DNs, scopes, returning attributes, and controls must be controlled by the application. Finally, filter encoding never replaces ACLs, authorization, query limits, or integration tests against a real directory.

## References

- [Spring Data LDAP — Query Methods](https://docs.spring.io/spring-data/ldap/reference/ldap/query-methods.html): derived queries, `@Query`, named/positional binding, parameter encoding, `@LdapEncode`, SpEL, and property placeholders.
- [Spring Data LDAP — LdapEncode API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/LdapEncode.html): parameter encoding scope and Value Expressions limitations.
- [Spring Data LDAP — LdapEncoder API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/LdapEncoder.html): encoder strategy, `LikeEncoder`, and `NameEncoder`.
- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): `LdapQueryBuilder`, filter criteria, and hardcoded filters.
- [Spring LDAP — LdapQueryBuilder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/LdapQueryBuilder.html): `filter(String)`, `filter(format, params)`, `where`, `base`, `scope`, and limits.
- [Spring LDAP — LdapEncoder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapEncoder.html): `filterEncode` and `nameEncode`.
- [RFC 4515 — LDAP String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html): filter syntax and assertion value escaping.
- [RFC 4514 — LDAP Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html): DN/RDN representation and escaping.
- [OWASP — LDAP Injection](https://owasp.org/www-community/attacks/LDAP_Injection): risks and prevention of LDAP injection.
- [CodeQL — Java LDAP Injection](https://codeql.github.com/codeql-query-help/java/java-ldap-injection/): detecting user input concatenation into LDAP queries and recommending helpers/builders.
