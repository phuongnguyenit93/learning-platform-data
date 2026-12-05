# Validating Query Methods at Startup

A development team adds `findByMailAddress(String email)` to `PersonRepository`. The application compiles cleanly, yet when Spring initializes the repository, the context halts with an error stating that entity `Person` has no property `mailAddress`. In LDAP, the `mail` attribute exists and holds data; the issue is that derived queries use **Java property names**, not LDAP attribute names directly. Another common mistake is misspelling `findBySurname` as `findBySurnmae`: this error can be caught right when the repository is created, before the very first HTTP request arrives.

Spring Data LDAP parses repository query methods to construct the corresponding queries. When repositories are initialized eagerly by default, the framework validates method name structure, resolves properties on the entity, and catches many definition errors during startup. That way, programming mistakes surface before the application receives live traffic.

In the **Repository Queries** chapter of the **SPRING_DATA_LDAP** module, this lesson explains the repository creation lifecycle, query-method validation layers, how to read startup errors, query lookup strategies, and how to write tests verifying repository initialization. It also distinguishes errors detectable from Java metadata from errors that only appear when queries actually hit the LDAP server.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe when Spring Data LDAP parses query methods and creates repository proxies.
2. Distinguish Java property names from LDAP attribute names mapped via ODM.
3. Read `find...By...` structure, `And`/`Or` conditions, operators, and property paths.
4. Spot common bugs such as wrong properties, misspelled method names, misusing `findById`, and using operators unsupported by LDAP.
5. Understand `CREATE`, `USE_DECLARED_QUERY`, and `CREATE_IF_NOT_FOUND`.
6. Distinguish startup metadata validation from server-side filter, schema, ACL, and matching-rule checks.
7. Write tests to fail fast when a repository declares invalid query methods.
8. Diagnose root-cause exceptions when Spring reports repository creation failures.

## 2. Why Validate Query Methods at Startup?

A query method is declared on a Java interface:

~~~java
public interface PersonRepository extends LdapRepository<Person> {

    List<Person> findBySurname(String surname);

    Optional<Person> findByEmployeeNumber(String employeeNumber);
}
~~~

Spring Data must parse the method name to determine:

- `find` is the query action.
- `By` marks where the condition criteria begin.
- `Surname` is the property to search on the domain class.
- The return type `List<Person>` or `Optional<Person>` defines how results are collected.
- Method parameters supply values for those conditions.

If `Surname` is not a property on `Person`, the framework cannot construct a valid query. This is a repository definition bug, not an LDAP data issue. Letting this failure surface only when a user first hits an endpoint increases detection and remediation time.

### 2.1. Three Stages to Distinguish

~~~mermaid
flowchart TD
    A["Spring scans repository packages"] --> B["Creates LdapRepositoryFactoryBean"]
    B --> C["Initializes repository factory and proxy"]
    C --> D["Resolves query for each method"]
    D --> E["Parses method name and Java properties"]
    E --> F{"Are metadata and query definition valid?"}
    F -- "No" --> G["Repository creation error\nApplicationContext fails to start"]
    F -- "Yes" --> H["Repository proxy ready"]
    H --> I["Application invokes query method"]
    I --> J["Builds filter and sends LDAP request"]
    J --> K{"Does LDAP server accept it?"}
    K -- "No" --> L["Runtime error: filter, schema, ACL, TLS..."]
    K -- "Yes" --> M["Maps results to entities"]
~~~

Under eager repository initialization, query-method parsing occurs when Spring creates the repository bean. A property error can prevent the `ApplicationContext` from finishing startup.

Later, when the application actually calls the method, Spring LDAP executes the search against the directory. Only then can the server verify whether attributes exist in the schema, matching rules fit, the bind account holds search permissions, and the base DN is valid.

**Successful startup does not mean every query has been validated by the LDAP server.** These are two distinct verification layers requiring two distinct kinds of tests.

## 3. Query Methods Use Java Properties, Not LDAP Attribute Names

This is the single most common source of errors.

Suppose an entity is mapped as follows:

~~~java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
        base = "ou=people",
        objectClasses = {
                "top",
                "person",
                "organizationalPerson",
                "inetOrgPerson"
        })
public class Person {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String username;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String emailAddress;

    @Attribute(name = "employeeNumber")
    private String employeeNumber;

    // Constructor, getters, and setters as required by ODM.
}
~~~

Java property names and LDAP attribute names:

| Java Property | LDAP Attribute |
| --- | --- |
| `dn` | Entry DN, marked with `@Id`. |
| `username` | `uid`. |
| `surname` | `sn`. |
| `emailAddress` | `mail`. |
| `employeeNumber` | `employeeNumber`. |

Valid repository:

~~~java
import java.util.List;
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<Person> {

    List<Person> findBySurname(String surname);

    List<Person> findByEmailAddress(String emailAddress);

    Optional<Person> findByEmployeeNumber(String employeeNumber);
}
~~~

`findByEmailAddress` is valid because `emailAddress` is a Java property. ODM maps this property to the LDAP attribute `mail`.

The following method is invalid unless the entity actually has a Java property named `mail`:

~~~java
// Wrong if Person only has property emailAddress mapped to LDAP "mail".
List<Person> findByMail(String mail);
~~~

Having a `mail` attribute on the LDAP server does not make the query method valid. Spring Data resolves properties against domain-class metadata before generating filters. Keep Java property names consistent and use `@Attribute(name = "...")` to declare the directory attribute name.

### 3.1. `@Entry`, `@Attribute`, and `@Id` Must Align

Spring LDAP ODM uses Spring LDAP's annotations:

- `@Entry` describes the entity's object classes and base DN.
- `@Attribute` maps a Java property to an LDAP attribute name.
- `@Id` marks the property holding the DN.

Spring Data LDAP requires ODM entities to use a DN as their ID; the default repository ID type is `javax.naming.Name`. Use `org.springframework.ldap.odm.annotations.Id`, not `org.springframework.data.annotation.Id` by mistake.

If the entity is not mapped properly for ODM, errors may occur when building mapping metadata or creating the repository, even if query method names look fine.

## 4. How Spring Parses Method Names

A derived query typically has two parts:

~~~text
find...By<Property><Operator><Property><Operator>...
~~~

The prefix before `By` describes the operation type and may include descriptive text. The part after `By` defines the actual predicate.

Examples:

~~~java
List<Person> findBySurnameAndEmailAddress(
        String surname,
        String emailAddress);

List<Person> findBySurnameOrUsername(
        String surname,
        String username);
~~~

The framework parses:

- `findBySurnameAndEmailAddress`: two conditions combined with AND.
- `findBySurnameOrUsername`: two conditions combined with OR.

Every property in the predicate must resolve on the domain class. If any property does not exist, query derivation fails.

### 4.1. Keywords Supported by Spring Data LDAP

The Spring Data LDAP documentation lists a specific set of keywords for query methods. Do not assume every keyword in Spring Data JPA or Spring Data Commons works in LDAP.

| Keyword | Example | Filter Meaning |
| --- | --- | --- |
| No operator | `findBySurname(String value)` | `(surname=value)` |
| `And` | `findBySurnameAndUsername(...)` | Both conditions hold. |
| `Or` | `findBySurnameOrUsername(...)` | Either condition holds. |
| `StartingWith` | `findBySurnameStartingWith(String prefix)` | `(surname=prefix*)` |
| `EndingWith` | `findBySurnameEndingWith(String suffix)` | `(surname=*suffix)` |
| `Containing` | `findBySurnameContaining(String part)` | `(surname=*part*)` |
| `Like` | `findBySurnameLike(String value)` | Matches per Spring LDAP `Like` expression. |
| `NotLike` / `IsNotLike` | `findBySurnameNotLike(String value)` | Negates the `Like` condition. |
| `Not` | `findBySurnameNot(String value)` | Negates equality match. |
| `IsNull` / `Null` | `findByEmailAddressNull()` | Attribute is absent. |
| `IsNotNull` / `NotNull` | `findByEmailAddressNotNull()` | Attribute is present. |
| `LessThanEqual` | `findByAgeLessThanEqual(Integer age)` | Less-than-or-equal per LDAP matching rules. |
| `GreaterThanEqual` | `findByAgeGreaterThanEqual(Integer age)` | Greater-than-or-equal per LDAP matching rules. |

Method names must follow keyword structure accurately. For instance, `findBySurnameStartingWith` uses property `surname` and operator `StartingWith`; `findByStartingWith` is parsed differently and does not refer to `surname`.

`LessThanEqual` and `GreaterThanEqual` also depend on attribute syntax and server schema matching rules. Successfully parsing the method does not prove the server provides an ordering matching rule for that attribute.

### 4.2. Do Not Extrapolate JPA Keywords to LDAP

Spring Data Commons recognizes additional keywords like `Between`, `In`, `IgnoreCase`, `OrderBy`, or `Pageable` parameters. That does not mean Spring Data LDAP supports all of them. Spring Data LDAP documentation explicitly states that paging and sorting are unsupported on repositories due to LDAP protocol characteristics. Stick to predicates documented in Spring Data LDAP's query-methods reference and test against your target server.

### 4.3. Checking Parameter Counts

Every condition requiring an argument must have a corresponding parameter:

~~~java
// Two properties, two parameters.
List<Person> findBySurnameAndUsername(
        String surname,
        String username);

// Presence check predicate, needs no parameter.
List<Person> findByEmailAddressNotNull();
~~~

Invalid declaration:

~~~java
// Wrong: predicate references two properties but takes only one parameter.
List<Person> findBySurnameAndUsername(String surname);
~~~

Spring Data can detect parameter-count mismatches during query-method creation or query preparation, depending on query kind and version. Inspect the deepest root cause in the exception rather than stopping at the outer `BeanCreationException` line.

### 4.4. Nested Property Paths and Underscores

Spring Data Commons supports resolving nested property paths. For example:

~~~java
List<Person> findByAddressZipCode(String zipCode);
~~~

The framework first looks for a direct property `addressZipCode`; if missing, it can split into `address.zipCode`. When property names create ambiguity, use an underscore to mark boundaries:

~~~java
List<Person> findByAddress_ZipCode(String zipCode);
~~~

This path is valid only if the domain class actually has `address.zipCode` and your application's mapping supports that model. **OU/DN hierarchy in LDAP does not automatically become nested Java property paths.**

To avoid ambiguity, use standard camelCase for Java properties and reserve underscores in method names strictly for disambiguating property segments.

## 5. Special Method Names That Cause Confusion

### 5.1. `findById` Is Reserved for Repository IDs

In Spring Data LDAP, an entity's ID is its DN (`javax.naming.Name`). Hence:

~~~java
Optional<Person> findById(Name dn);
~~~

is the inherited/reserved method for looking up by DN ID. It does not automatically mean searching a Java property named `id`.

If an entity also has a Java property named `id` and you want to query by that property, insert a descriptive noun before `By` to avoid colliding with the reserved method:

~~~java
Optional<Person> findPersonById(String id);
~~~

Similarly, reserved methods like `existsById` and `deleteById` target the repository ID. Check inherited method signatures before declaring derived queries with the same name.

### 5.2. Words in the Descriptive Prefix Are Not Properties

Example:

~~~java
List<Person> findActivePeopleBySurname(String surname);
~~~

`ActivePeople` sits between `find` and `By` and is purely descriptive method naming. The predicate still contains only property `surname`.

To add a status condition, declare the property and operator inside the predicate:

~~~java
List<Person> findBySurnameAndEmploymentStatus(
        String surname,
        String employmentStatus);
~~~

This is valid only if the entity has an `employmentStatus` property mapped consistently with the LDAP schema.

## 6. Query Lookup Strategies During Repository Creation

Spring Data LDAP supports three `QueryLookupStrategy` modes:

| Strategy | Behavior |
| --- | --- |
| `CREATE` | Always builds queries by parsing method names. |
| `USE_DECLARED_QUERY` | Looks for a declared query; repository initialization fails if none is found for a method. |
| `CREATE_IF_NOT_FOUND` | Checks for a declared query first; falls back to deriving from method name if absent. This is the default. |

Configuring the strategy:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.repository.query.QueryLookupStrategy;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@Configuration
@EnableLdapRepositories(
        basePackageClasses = PersonRepository.class,
        queryLookupStrategy =
                QueryLookupStrategy.Key.CREATE_IF_NOT_FOUND)
class LdapRepositoryConfiguration {
}
~~~

Normally, keeping the default `CREATE_IF_NOT_FOUND` works well. Methods with `@Query` or a named query use the declared query; methods without one are derived from their names.

If you choose `USE_DECLARED_QUERY`, every query method must have a declared query. Missing declarations are configuration errors caught during repository initialization. This enforces explicit query declarations across a team, provided every method has `@Query` or a configured named query.

### 6.1. Queries Declared with `@Query`

Example:

~~~java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.data.ldap.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends LdapRepository<Person> {

    @Query("(&(objectClass=inetOrgPerson)(mail=:emailAddress))")
    List<Person> findPeopleByMailFilter(
            @Param("emailAddress") String emailAddress);
}
~~~

`@Query` specifies the LDAP filter directly. Spring Data LDAP supports named parameters like `:emailAddress` and positional parameters like `?0`. Named parameters reduce mistakes when refactoring method signatures.

Under `USE_DECLARED_QUERY`, this query method has an explicit declaration. If a query method lacks `@Query` or a matching named query, repository creation fails under that strategy.

### 6.2. Checking Parameter Encoding

Spring Data LDAP encodes string-based query parameters according to LDAP filter rules (documented as RFC 2254 in Spring Data LDAP docs). You can choose a custom encoder per parameter using `@LdapEncode`.

Example:

~~~java
import java.util.List;
import org.springframework.data.ldap.repository.LdapEncode;
import org.springframework.data.ldap.repository.Query;
import org.springframework.data.repository.query.Param;

@Query("(&(objectClass=inetOrgPerson)(mail=:emailAddress))")
List<Person> findByMailWithCustomEncoding(
        @LdapEncode(MyMailEncoder.class)
        @Param("emailAddress") String emailAddress);
~~~

`MyMailEncoder` is an application-defined encoder tailored to the target filter context. Do not copy this example without defining the desired encoding behavior.

Important detail: `@LdapEncode` applies to directly bound query-method parameters; it does not automatically apply to derived queries, SpEL expressions, or property placeholders. Values supplied via SpEL/property placeholders are not automatically RFC 2254-escaped. If you use those mechanisms, explicitly ensure proper encoding and test special characters like `*`, `(`, `)`, backslashes, and NUL.

### 6.3. A Valid Query Method Does Not Mean the LDAP Server Accepts the Filter

A `@Query` method may pass Java metadata validation yet its filter can still:

- Miss or have extra parentheses.
- Reference attributes absent from the schema.
- Rely on matching rules unsupported by the server.
- Target the wrong naming context or base DN.
- Be rejected due to ACLs or bind account permissions.

Startup does not prove the server accepts the filter string or schema. Test declared queries against a test directory matching the target server type and version. Spring successfully creating a repository proxy never replaces integration tests.

## 7. When Does Spring Validate Query Methods?

Spring Data LDAP enables repositories via `@EnableLdapRepositories` or XML namespaces. This scans packages, discovers repository interfaces, and registers an `LdapRepositoryFactoryBean` for each repository. The factory bean implements `InitializingBean`; upon initialization, it builds the repository factory and proxy per the Spring Data lifecycle.

Because singletons initialize eagerly by default, repository creation happens during `ApplicationContext` startup. Query methods are resolved during repository creation, so property typos in derived queries fail startup immediately.

### 7.1. Eager vs. Lazy Configuration

In Spring, standard singleton beans are created eagerly. If a repository bean is marked lazy or global lazy initialization is enabled, repository creation can be deferred until the bean is first requested or invoked. In that case, query-method errors surface much later.

Do not turn on lazy initialization just to speed up startup and assume query methods were still checked. If failing fast is the goal, ensure repositories initialize during tests and startup validation.

LDAP-specific note: `@EnableLdapRepositories` provides `queryLookupStrategy`, package scanning, `ldapTemplateRef`, and other repository attributes; it **does not have a `bootstrapMode` attribute like `@EnableJpaRepositories`**. Do not copy `bootstrapMode` settings from Spring Data JPA examples into Spring Data LDAP.

### 7.2. What Is Checked at Startup

Typically, repository creation catches:

- Repository interfaces not properly configured or scanned.
- Missing `LdapTemplate` or required dependent beans.
- Invalid ODM entity or ID metadata.
- Unparseable query method names.
- Non-existent property paths on the domain class.
- Missing declared queries under the configured lookup strategy.
- Certain method/parameter structural mismatches during query creation.

### 7.3. What Requires Testing Against LDAP

Startup does not prove:

- The LDAP server is running and reachable.
- TLS certificates and hostnames are valid.
- The base DN and naming context exist.
- LDAP attributes are declared in the server schema.
- `objectClass` and matching rules are compatible.
- The bind account has search/read permissions.
- `@Query` filters are accepted by the server.
- Referrals, size limits, time limits, and entity mapping behave as expected.

That is why both **repository bootstrap tests** and **LDAP integration tests** are essential.

## 8. Diagnosing Repository Initialization Failures

The outermost exception is often `BeanCreationException` or a bean dependency error. Look for the deepest cause relating to the repository or query method.

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `No property 'surnmae' found for type 'Person'` | Typo in Java property name. | Fix method name to `findBySurname`. |
| `No property 'mail' found for type 'Person'` | Used LDAP attribute name instead of Java property. | Use `findByEmailAddress` if `emailAddress` maps to `mail`. |
| `No property 'department' found for type 'Person'` | Entity lacks the referenced property or path. | Check the entity and actual property path. |
| Property path resolved unexpectedly | Ambiguous camelCase matching another property. | Use `_` to mark boundaries, e.g., `findByAddress_ZipCode`. |
| `findById` searches the wrong data | Confused reserved DN ID method with `id` property. | Use `findPersonById` for a Java property named `id`. |
| Query has no declared definition | `USE_DECLARED_QUERY` active, but method lacks `@Query`/named query. | Declare the query or adjust lookup strategy. |
| Filter rejected at execution time | Malformed `@Query` syntax or server-incompatible filter. | Test filter on an LDAP test server; inspect result code. |
| Filter/schema error from LDAP server | Attribute missing, wrong matching rule, or invalid filter. | Inspect schema, attribute names, and server diagnostics. |
| `InsufficientAccessRights` | Bind account lacks privileges. | Fix ACLs rather than altering method names to mask permission errors. |

Spring Data Commons uses `QueryCreationException` when it cannot create a query from a method. This exception is often wrapped by Spring's bean creation exceptions. For property errors, the message typically names the missing property and corresponding domain type.

### 8.1. Stack Trace Reading Workflow

1. Locate the repository interface and method name in the message.
2. Read the first property reported as not found.
3. Compare it against Java properties on the ODM entity, not directly against LDAP attribute names.
4. Check `@Attribute(name = "...")` and `@Id`.
5. Inspect everything after `By`, `And`, `Or`, operators, and parameter counts.
6. Check the query lookup strategy if the error states no declared query was found.
7. If the repository initialized yet calls fail at runtime, check filter, base DN, schema, ACLs, and the directory server.

Never catch and ignore startup exceptions to let the application boot anyway. An uninitialized repository leaves dependent services broken and causes requests to fail later.

## 9. End-to-End Bug-Fix Walkthrough

Entity:

~~~java
@Entry(base = "ou=people", objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
})
public class Person {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String username;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String emailAddress;
}
~~~

Broken repository:

~~~java
public interface PersonRepository extends LdapRepository<Person> {

    List<Person> findBySurnmae(String surname);

    List<Person> findByMail(String mail);
}
~~~

There are two issues:

1. `Surnmae` is misspelled; the Java property is `surname`.
2. `mail` is the LDAP attribute mapped from Java property `emailAddress`, not a Java property on the entity.

Fix:

~~~java
public interface PersonRepository extends LdapRepository<Person> {

    List<Person> findBySurname(String surname);

    List<Person> findByEmailAddress(String emailAddress);

    List<Person> findBySurnameAndUsername(
            String surname,
            String username);
}
~~~

When Spring creates the repository, it resolves properties `surname`, `emailAddress`, and `username` on the domain class. Once metadata is valid, the repository proxy is built. When `findByEmailAddress` runs, ODM uses the mapping from `emailAddress` to LDAP attribute `mail`.

If the query still errors at runtime, verify that real entries have matching `objectClass` values, `mail` exists in the schema, and `ou=people` aligns with the server's naming context.

## 10. Writing Tests to Catch Errors Before Deployment

Split tests into two groups: verifying the repository can be created, and verifying queries actually work against a directory.

### 10.1. Repository Bootstrap Test

A simple Spring context test:

~~~java
import static org.junit.jupiter.api.Assertions.assertNotNull;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PersonRepositoryBootstrapTest {

    @Autowired
    private PersonRepository personRepository;

    @Test
    void repositoryIsCreatedWithValidQueryMethods() {
        assertNotNull(personRepository);
    }
}
~~~

With default eager singletons, Spring must instantiate the repository before the test runs. If any derived query references an invalid property, the context fails right during startup before reaching assertions.

This test verifies repository structure and metadata without needing to execute an LDAP search. However, if lazy initialization is enabled or the repository is marked lazy, merely injecting the bean may not trigger repository creation yet. For fail-fast tests, use eager configuration and avoid global lazy initialization.

### 10.2. Testing a Repository with an Invalid Method

You can define an isolated repository interface inside a test fixture with an intentionally broken method:

~~~java
interface BrokenPersonRepository extends LdapRepository<Person> {

    List<Person> findBySurnmae(String surname);
}
~~~

Register this interface alone inside a dedicated test application context. Expect context startup to fail with a root cause pointing to missing property `surnmae` on `Person`. Never place intentionally broken repositories inside production component-scan packages.

The goal is proving your bootstrap pipeline catches property typos. You do not need to invoke the method against an LDAP server to verify this error.

### 10.3. LDAP Integration Test

Use a test LDAP server, embedded directory, or Testcontainers with test-managed fixtures. Load an entry:

~~~ldif
dn: uid=lan.nguyen,ou=people,dc=example,dc=com
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan.nguyen
sn: Nguyen
mail: lan.nguyen@example.com
~~~

Then invoke the repository:

~~~java
@Test
void derivedQueryUsesMappedLdapAttribute() {
    List<Person> result =
            personRepository.findByEmailAddress("lan.nguyen@example.com");

    assertEquals(1, result.size());
    assertEquals("lan.nguyen", result.get(0).getUsername());
}
~~~

This single test verifies:

- The repository method parsed successfully.
- Java property `emailAddress` mapped to LDAP attribute `mail`.
- Base DN and search scope align.
- The server accepted the filter and the bind account had permissions.
- The LDAP result mapped into `Person`.

For `@Query`, write equivalent integration tests verifying declared filters. When testing special characters, verify parameter encoding and never use production data.

### 10.4. Recommended Test Matrix

| Test Type | Scenario | Expected Result |
| --- | --- | --- |
| Bootstrap | Valid Java property. | Repository is created. |
| Bootstrap | Misspelled property. | Context fails, reporting missing property. |
| Bootstrap | LDAP attribute name differs from Java property. | Method must use Java property name. |
| Bootstrap | `findById` collides with reserved method name. | Query targets DN ID; not confused with `id` property. |
| Bootstrap | `USE_DECLARED_QUERY` active without declared query. | Repository initialization fails. |
| Bootstrap | Ambiguous property path. | Use `_` to mark boundaries. |
| Integration | Attribute exists and ACLs permit read. | Query returns the right entry. |
| Integration | Attribute missing from schema. | Server returns error or no match per server rules. |
| Integration | Bind account lacks permissions. | Search is denied or results restricted by ACLs. |
| Integration | Invalid `@Query` filter. | Query fails upon execution. |
| Integration | Special characters in parameters. | Values are properly encoded without unintended filter expansion. |
| Integration | Base DN does not exist. | Server error/result; do not assume startup validated the base. |

## 11. Pre-Merge Review Checklist

- [ ] Repository interface is in a package scanned by `@EnableLdapRepositories`.
- [ ] Repository extends `LdapRepository<Entity>` or an appropriate repository type.
- [ ] Entity is mapped using Spring LDAP ODM (`@Entry`, `@Attribute`, `@Id`).
- [ ] Entity ID is a DN of type `javax.naming.Name`.
- [ ] Every property in derived queries exists on the Java domain class.
- [ ] Method names use Java properties, not LDAP attribute names by mistake.
- [ ] `By`, `And`, `Or`, and operators are written accurately.
- [ ] Parameter count and types match the predicate.
- [ ] `findById` is understood as querying by DN ID.
- [ ] Generic JPA operators unsupported by Spring Data LDAP are not used.
- [ ] Repository paging/sorting is not assumed to work like other stores.
- [ ] `queryLookupStrategy` matches use of derived vs. declared queries.
- [ ] `@Query` uses clear named/positional binding and encoding is tested.
- [ ] Repository bootstrap tests run with eager configuration.
- [ ] LDAP integration tests verify filters, schema, ACLs, base DN, and mapping.

## 12. Case-Study Exercise

An employee management app defines an entity:

~~~java
@Entry(base = "ou=employees",
       objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"})
public class Employee {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String username;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String emailAddress;

    @Attribute(name = "employeeNumber")
    private String employeeNumber;
}
~~~

Repository:

~~~java
public interface EmployeeRepository extends LdapRepository<Employee> {

    List<Employee> findBySn(String surname);

    List<Employee> findByEmail(String email);

    Optional<Employee> findById(String id);

    List<Employee> findByEmployeeNumberAndSurnmae(
            String employeeNumber,
            String surname);
}
~~~

The app halts at startup with a query creation error. The team suspects an LDAP server issue because `sn`, `mail`, and `employeeNumber` all exist in the schema.

**Questions:**

1. Identify which methods use wrong Java property names.
2. Why are `findBySn` and `findByEmail` invalid even though `sn` and `mail` exist in the LDAP schema?
3. Which property does `findById` target in Spring Data LDAP?
4. Rewrite the repository properly for the given entity.
5. Which annotation lets you write a custom filter directly against LDAP attribute `mail`?
6. With `USE_DECLARED_QUERY`, what happens to methods lacking `@Query` or a named query?
7. What does a repository bootstrap test prove? What does it *not* prove?
8. Which integration tests are needed to verify actual filters and mappings?
9. If global lazy initialization is enabled, why might method errors appear late?
10. Why should you never fix the error by catching and ignoring repository creation exceptions?

**Suggested Answers:**

- The entity declares Java properties `surname`, `emailAddress`, `username`, and `employeeNumber`; it has no `sn` or `email` property.
- `@Attribute` maps Java properties to LDAP attributes. Derived queries use Java property names.
- `findById` is reserved for the DN ID (`Name`), not a regular `id` property.
- A valid repository can use `findBySurname`, `findByEmailAddress`, and `findByEmployeeNumberAndSurname`.
- `@Query` lets you declare filters directly; parameters can be named or positional.
- `USE_DECLARED_QUERY` requires declared queries on methods; missing declarations fail repository bootstrap.
- Bootstrap tests verify repository/query metadata can be constructed; they do not prove LDAP schemas, ACLs, TLS, or filters are accepted by the server.
- Integration tests must run against a test directory with fixtures, base DNs, and matching bind identities.
- Lazy initialization can defer repository creation until first use.
- Ignoring exceptions masks configuration bugs and pushes failures into live user requests.

## 13. Key Takeaways

**Spring Data LDAP validates query methods against domain metadata when repositories are created.** Derived queries must use Java property names on the ODM entity; `@Attribute` maps those properties to LDAP attributes. With default eager repository initialization, property or query-definition errors cause the Spring context to fail fast at startup.

`CREATE_IF_NOT_FOUND` is the default query lookup strategy; `CREATE` always derives from method names; `USE_DECLARED_QUERY` requires declared queries. Read the root-cause exception, fix property paths, parameters, and mappings. Then run LDAP integration tests to verify filters, schemas, ACLs, base DNs, and matching rules against a real server. Successfully creating a repository proxy proves query metadata is valid; it does not yet prove the directory will execute queries successfully.

### References

- [Spring Data LDAP — Query Methods](https://docs.spring.io/spring-data/ldap/reference/ldap/query-methods.html)
- [Spring Data LDAP — Defining Query Methods](https://docs.spring.io/spring-data/ldap/reference/repositories/query-methods-details.html)
- [Spring Data LDAP — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
- [Spring Data LDAP — EnableLdapRepositories API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/config/EnableLdapRepositories.html)
- [Spring Data LDAP — LdapRepositoryFactoryBean API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/support/LdapRepositoryFactoryBean.html)
- [Spring Data Commons — QueryCreationException API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/repository/query/QueryCreationException.html)
- [Spring Data Commons — PartTree source](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/repository/query/parser/PartTree.java)
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html)
- [RFC 4515 — LDAP Search Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515)
