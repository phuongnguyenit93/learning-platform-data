# Positional Parameter Binding and Named Parameter Support Across Versions

In **Spring Data LDAP**, a repository method can generate an LDAP query from its method name or use a custom filter declared via `@Query`. When a filter needs to accept a surname, email, or DN supplied by the application, those values must be **bound to method parameters** explicitly. Spring Data LDAP supports **positional** binding and, in versions that provide it, **named** binding.

- **Positional:** `?0`, `?1`, ... reference method parameters using a zero-based index.
- **Named:** `:surname`, `:emailAddress`, ... reference parameters by name.

Spring Data LDAP 3.5.8 and 4.1.1 documentation publish both forms. Do not infer this capability solely from the Spring Framework or Spring Data Commons version: check the **exact `spring-data-ldap` artifact version** running in your project. This lesson also distinguishes `@Query` placeholders from `{0}` in `LdapQueryBuilder.filter(format, ...)`, since they belong to two different APIs.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **derived query methods** from **declared `@Query` filter methods**.
- Write filters using positional parameters `?0`, `?1` and understand zero-based indexing.
- Write filters using named parameters `:surname`, `:emailAddress` in supported versions.
- Explain the benefits of named parameters when refactoring methods or reordering arguments.
- Use `@Param` to map parameter names explicitly.
- Distinguish `@Query` placeholders from `LdapQueryBuilder.filter(String, String...)`, which uses `MessageFormat`.
- Understand how Spring Data LDAP encodes parameter values to prevent LDAP filter injection.
- Know when `@LdapEncode`, `LdapEncoder.LikeEncoder`, SpEL, or property placeholders are needed.
- Write integration tests verifying parameters bind properly and special characters are handled safely.

## 2. Context: From Java Methods to LDAP Filters

Suppose an application manages users under the naming context `dc=example,dc=org`:

```text
dc=example,dc=org
└── ou=people
    ├── uid=alice
    │   ├── sn: Nguyen
    │   ├── givenName: Alice
    │   └── mail: alice@example.org
    └── uid=bob
        ├── sn: Tran
        ├── givenName: Bob
        └── mail: bob@example.org
```

A method might search by two criteria:

```text
surname = "Nguyen"
givenName = "Alice"

LDAP filter:
(&(objectClass=inetOrgPerson)(sn=Nguyen)(givenName=Alice))
```

Do not splice input into a filter via string concatenation. The framework must know **which part is fixed filter structure** and **which part is data value** so it can encode values appropriately for the context.

## 3. Two Ways to Define Query Methods in a Repository

Spring Data LDAP supports two main approaches:

1. **Derived query:** the framework parses the method name and builds criteria from Java property names.
2. **Declared query:** the method is annotated with `@Query` to specify an explicit LDAP filter.

Derived query example:

```java
public interface PersonRepository extends LdapRepository<Person> {
    List<Person> findBySurname(String surname);

    List<Person> findBySurnameAndGivenName(
            String surname, String givenName);
}
```

The framework relies on the entity's property names to construct the corresponding filter. In the second method, the two parameters supply values for `surname` and `givenName` respectively. The author does not have to number placeholders inside a filter.

Use `@Query` when the filter needs to be written explicitly:

```java
@Query("(&(objectClass=inetOrgPerson)(sn=?0)(givenName=?1))")
List<Person> findByNameWithCustomFilter(
        String surname, String givenName);
```

## 4. Preparing the Entity and Repository

Suppose an LDAP entry looks like:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
givenName: Alice
mail: alice@example.org
```

Corresponding ODM entity:

```java
package com.example.directory;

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
public class Person {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "givenName")
    private String givenName;

    @Attribute(name = "mail")
    private String mail;

    protected Person() { }

    public Name getDn() { return dn; }
    public String getUid() { return uid; }
    public String getSurname() { return surname; }
    public String getGivenName() { return givenName; }
    public String getMail() { return mail; }
}
```

Repository:

```java
package com.example.directory;

import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<Person> {
    List<Person> findBySurnameAndGivenName(
            String surname, String givenName);
}
```

`LdapRepository<Person>` is the specialized Spring Data LDAP repository; the ODM entity ID is a DN of type `javax.naming.Name`. In applications with multiple Spring Data modules, configure repository scanning appropriately so the interface is recognized as an LDAP repository.

## 5. Positional Parameter Binding in `@Query`

Positional parameters are written as `?0`, `?1`, `?2`, ... **The first index is 0**, not 1.

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.data.ldap.repository.Query;

public interface PersonRepository extends LdapRepository<Person> {

    @Query("(&(objectClass=inetOrgPerson)(sn=?0)(givenName=?1))")
    List<Person> findBySurnameAndGivenName(
            String surname,
            String givenName);
}
```

When invoked:

```java
List<Person> people =
        repository.findBySurnameAndGivenName("Nguyen", "Alice");
```

The framework binds:

| Placeholder | Method Parameter | Illustrative Value |
| --- | --- | --- |
| `?0` | First parameter | `Nguyen` |
| `?1` | Second parameter | `Alice` |

Logical filter after binding:

```ldap
(&(objectClass=inetOrgPerson)(sn=Nguyen)(givenName=Alice))
```

### 5.1. Pros and Cons

**Pros:** concise syntax, convenient for queries with few parameters, and easy to match method argument order against placeholders.

**Cons:** long queries force readers to count positions; reordering method parameters can silently bind values to the wrong filter slots while still compiling cleanly.

Example:

```java
// Initially:
@Query("(&(sn=?0)(givenName=?1))")
List<Person> findPeople(String surname, String givenName);

// If method parameter order is changed without updating the filter:
@Query("(&(sn=?0)(givenName=?1))")
List<Person> findPeople(String givenName, String surname);
```

The filter still sends `?0` to `sn` and `?1` to `givenName`, even though the method parameter meanings swapped.

## 6. Named Parameter Binding

In Spring Data LDAP versions supporting named parameter binding, parameter names in the filter are prefixed with a colon:

```java
@Query("(&(objectClass=inetOrgPerson)(sn=:surname)(givenName=:givenName))")
List<Person> findByName(
        String surname,
        String givenName);
```

`:surname` references the parameter named `surname`; `:givenName` references `givenName`. The declaration order of method parameters no longer dictates which value goes where.

To make parameter names explicit and resilient, use Spring Data's `@Param` annotation:

```java
package com.example.directory;

import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.data.ldap.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends LdapRepository<Person> {

    @Query("(&(objectClass=inetOrgPerson)(sn=:surname)(givenName=:givenName))")
    List<Person> findByName(
            @Param("surname") String familyName,
            @Param("givenName") String firstName);
}
```

The Java parameter names in the method can be `familyName` and `firstName`; `@Param` explicitly defines the mapping to the filter names. This avoids depending on whether the compiler retains parameter names in bytecode.

### 6.1. Reordering Parameters Without Altering Filter Semantics

```java
@Query("(&(objectClass=inetOrgPerson)(sn=:surname)(givenName=:givenName))")
List<Person> findByName(
        @Param("givenName") String firstName,
        @Param("surname") String familyName);
```

The method still binds accurately:

| Name in Filter | Annotation | Java Variable |
| --- | --- | --- |
| `:surname` | `@Param("surname")` | `familyName` |
| `:givenName` | `@Param("givenName")` | `firstName` |

### 6.2. Naming Rules

- The name after `:` must match the name discovered by the framework or the value in `@Param`.
- Do not include spaces inside parameter names.
- Do not use an LDAP attribute name as a placeholder unless the method parameter has a matching mapping.
- Do not confuse `:surname` with property placeholders or parameter syntax from other libraries.

## 7. Capabilities by Spring Data LDAP Version

Do not assume every version of Spring Data LDAP supports the exact same parameter syntax. Check the actual artifact version in dependency management and its corresponding API documentation.

| Version / Reference Document | What the Docs Publish | How to Use It |
| --- | --- | --- |
| Spring Data LDAP 3.1.11 Reference | The query methods section covers derived queries from method names; it does not present `@Query` binding syntax. | Do not infer named binding from this doc; inspect your exact release API or use derived queries. |
| Spring Data LDAP 3.4.0 API | Includes `@Query`, though its Javadoc does not explicitly document positional/named placeholder variants. | Do not rely on newer syntax without verifying the exact artifact. |
| Spring Data LDAP 3.5.8 API | Explicitly documents positional binding `?0` and named binding `:someParam`. | Both forms can be used per the API docs. |
| Spring Data LDAP 4.0.6/4.1.1 Reference | Explicitly covers both named and positional binding; recommends named parameters for readability and refactoring safety. | Prefer named binding for multi-parameter queries on supporting versions. |

**Compatibility takeaway:** explicit documentation for both forms appears in the 3.5.x line (3.5.8 API) and 4.x. If your project uses an older release, do not copy newer examples assuming they work. Check the Javadoc for your exact version, BOM-managed dependencies, and integration tests when upgrading.

### 7.1. Checking Which Version Your Application Uses

With Gradle:

```bash
./gradlew dependencyInsight \
  --dependency spring-data-ldap \
  --configuration runtimeClasspath
```

With Maven:

```bash
mvn dependency:tree -Dincludes=org.springframework.data:spring-data-ldap
```

Do not check only versions declared directly in build files: the Spring Boot BOM or Spring Data BOM can govern the effective version. Avoid upgrading a single Spring Data module independently without checking release train compatibility.

### 7.2. If Your Version Has Not Confirmed Named Binding Support

1. Use derived queries when conditions can be expressed cleanly via method names.
2. Inspect the exact version's API and write a small integration test for `@Query`.
3. If a custom filter is needed without relying on named binding, use positional binding only if your version confirms support.
4. Move the query to `LdapTemplate`/`LdapQueryBuilder`, using the format overload with encoded parameters.
5. If your application requires named binding and the current version lacks it, plan an upgrade along a compatible release train.

Never replace named parameters with manual string concatenation to work around version limits.

## 8. Distinguishing Three Kinds of Placeholders

| Context | Example Placeholder | Meaning |
| --- | --- | --- |
| `@Query` positional | `?0`, `?1` | Zero-based positional method parameter. |
| `@Query` named | `:surname` | Named method parameter, if supported by the version. |
| `LdapQueryBuilder.filter(format, params)` | `{0}`, `{1}` | `MessageFormat` string format parameter. |
| Spring Data Value Expressions / SpEL | `?#{[0]}`, `:?#{principal.emailAddress}` | Expression accessing arguments or runtime context. |
| Property placeholder | `:?${app.ldap.stage:dev}` | Value resolved from Spring Environment/configuration. |

### 8.1. `?0` Is Not `{0}`

In `@Query`:

```java
@Query("(sn=?0)")
List<Person> findBySurname(String surname);
```

In `LdapQueryBuilder.filter(String, String...)`:

```java
LdapQuery ldapQuery = query()
        .filter("(sn={0})", surname);
```

The two syntaxes belong to two different processors. Never swap `?0` for `{0}` inside `@Query` or vice versa expecting the framework to figure it out.

### 8.2. Do Not Confuse Named Parameters with Attribute Names

```java
@Query("(&(objectClass=inetOrgPerson)(sn=:surname))")
List<Person> findBySurname(@Param("surname") String value);
```

- `sn` is the **LDAP attribute** name.
- `surname` is the **query parameter** name.
- `value` is the Java variable name, mapped to `surname` by `@Param`.

## 9. `LdapQueryBuilder.filter(format, params)` Is a Different API

When working directly with `LdapTemplate`, Spring LDAP provides the overload:

```java
filter(String filterFormat, String... params)
```

This overload uses `MessageFormat` and **encodes parameters** when inserting them into the filter:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery ldapQuery = query()
        .base("ou=people")
        .filter(
                "(&(objectClass=inetOrgPerson)(sn={0})(givenName={1}))",
                surname,
                givenName);
```

Here `{0}` receives `surname` and `{1}` receives `givenName`. Never use `String.format` or string concatenation to construct filters manually.

Another overload is:

```java
LdapQuery unsafe = query()
        .filter("(sn=" + rawSurname + ")");
```

A hardcoded filter passed directly is neither modified nor encoded. If `rawSurname` comes from a user, this pattern introduces LDAP filter injection risk.

**Rule:** when using `LdapQueryBuilder.filter(...)`, pick the overload accepting `filterFormat` and `params` so values are encoded. When using `where("sn").is(surname)`, the query builder constructs criteria cleanly rather than splicing raw filters.

## 10. Parameter Encoding and LDAP Filter Injection

LDAP filters have dedicated syntax. Special characters inside assertion values can alter filter structure unless properly encoded:

- `*` — wildcard in substring/presence filters.
- `(` and `)` — open/close filter expressions.
- `\` — escape character.
- NUL — null byte.

Never write:

```java
// UNSAFE
String filter = "(uid=" + username + ")";
```

If input contains filter syntax, a user can change the query logic rather than merely supplying a `uid` value.

### 10.1. Default `@Query` Encoding

Spring Data LDAP documentation states that parameters in string-based queries are encoded according to LDAP filter rules (citing RFC 2254). This ensures special characters in parameter values are treated as **data**, not filter syntax.

If `surname` contains `*`, default encoding treats it as a literal character. Hence input `"Nguyen*"` does not mean "every surname starting with Nguyen." If business logic requires wildcards, pick an appropriate API or encoder.

### 10.2. Using `@LdapEncode` to Customize the Encoder

Spring Data LDAP provides `@LdapEncode` to specify an encoder for **a specific parameter** of a repository query method.

Example preserving `*` wildcards for substring search:

```java
import org.springframework.data.ldap.repository.LdapEncode;
import org.springframework.data.ldap.repository.LdapEncoder;
import org.springframework.data.ldap.repository.Query;
import org.springframework.data.repository.query.Param;

@Query("(&(objectClass=inetOrgPerson)(cn=:pattern))")
List<Person> findByCommonNamePattern(
        @Param("pattern")
        @LdapEncode(LdapEncoder.LikeEncoder.class)
        String pattern);
```

`LdapEncoder.LikeEncoder` preserves wildcards per the encoder's semantics while escaping other required characters. Use it **only when** the application intentionally supports pattern search; never slap this encoder onto every username/email parameter.

`@LdapEncode` applies to parameters bound directly to string-based queries. It **does not automatically apply** to derived queries or parameters passed via Value Expressions such as SpEL or property placeholders.

### 10.3. DN Escaping Differs from Filter Escaping

A parameter may be a DN:

```text
uid=alice,ou=people,dc=example,dc=org
```

When a DN is passed into a filter:

```java
@Query("(member=:memberDn)")
List<GroupEntry> findGroupsContaining(
        @Param("memberDn") String memberDn);
```

The framework encodes the **filter value** for LDAP filter context. That does not mean it constructs a new DN or verifies the DN exists. When building a DN from input RDNs, use `LdapNameBuilder`/`LdapName` to handle DN syntax; when passing a DN into a filter, use filter parameter binding.

Never use a single escaping function for both DNs and filters.

## 11. SpEL and Property Placeholders in `@Query`

Spring Data LDAP also supports Value Expressions for queries depending on context or configuration.

### 11.1. Accessing Method Parameters with SpEL

Example accessing the first parameter by index:

```java
@Query("(&(objectClass=inetOrgPerson)(sn=?#{[0]}))")
List<Person> findBySurnameUsingExpression(String surname);
```

Example accessing principal details:

```java
@Query("(&(objectClass=inetOrgPerson)(mail=:?#{principal.emailAddress}))")
List<Person> findForCurrentPrincipal();
```

These are **SpEL expressions**, not regular named parameters. Spring Data LDAP documentation warns that values produced by SpEL are **not automatically RFC 2254-encoded**. If an expression returns input containing special filter characters, encode it explicitly, such as via `org.springframework.ldap.support.LdapEncoder` or a suitable SpEL extension.

### 11.2. Property Placeholders

Environment configuration can be embedded in a filter:

```java
@Query("(&(objectClass=inetOrgPerson)(sn=?0)(department=:?${app.ldap.department:engineering}))")
List<Person> findBySurnameAndConfiguredDepartment(String surname);
```

`${app.ldap.department:engineering}` reads the property value, defaulting to `engineering` if absent. Property placeholders are not method parameters and are **not automatically encoded like bound parameters**. Never feed user data directly into properties just to populate filters.

### 11.3. Choosing the Right Mechanism

| Need | Suitable Approach |
| --- | --- |
| Querying by attributes and clear parameters | Derived query or `@Query` with `?0`/`:name`. |
| Filter depending on current user | SpEL, while explicitly ensuring value encoding. |
| Filter depending on environment config | Property placeholder; use only trusted config values and encode if needed. |
| Preserving wildcards inside search parameters | `@LdapEncode(LdapEncoder.LikeEncoder.class)` or `LdapQueryBuilder.like(...)`. |
| Building dynamic filters in Java | `LdapQueryBuilder`, using criteria API or format overload with parameters. |

## 12. Parameter Data Types

Per the Spring Data LDAP `@Query` API, non-`String` parameters are converted via `toString()` when placed into filters.

| Java Type | Example | Notes |
| --- | --- | --- |
| `String` | `"Nguyen"` | Fits string attributes given matching schema/matching rules. |
| `Integer`/`Long` | `42` | Converted to string; must match the attribute's numeric syntax. |
| `UUID` | `toString()` | Use only if the directory stores UUIDs in the same format. |
| `Name`/DN | `LdapName.toString()` | Check full vs. relative DN and the attribute's matching rule. |
| `LocalDate`/`Instant` | ISO date/timestamp | Align LDAP format and timezone; never rely on default locale. |
| Enum | `ACTIVE` | Explicitly define stored LDAP values to avoid breaking on enum renames. |

For complex types, format them into `String` following an agreed business contract before calling the repository. Never pass a DTO's default `toString()` as a filter value.

## 13. Complete Example: Positional and Named Binding in the Same Repository

```java
package com.example.directory;

import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.data.ldap.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends LdapRepository<Person> {

    // Derived query: parameters bind to properties in the method name.
    List<Person> findBySurnameAndGivenName(
            String surname, String givenName);

    // Positional: ?0 is the first parameter, ?1 is the second parameter.
    @Query("(&(objectClass=inetOrgPerson)(sn=?0)(givenName=?1))")
    List<Person> searchByPosition(
            String surname, String givenName);

    // Named: parameter names explicitly specified via @Param.
    @Query("(&(objectClass=inetOrgPerson)(sn=:surname)(givenName=:givenName))")
    List<Person> searchByName(
            @Param("surname") String familyName,
            @Param("givenName") String firstName);

    // Named binding: search by mail.
    @Query("(&(objectClass=inetOrgPerson)(mail=:emailAddress))")
    Person findOneByEmail(
            @Param("emailAddress") String email);
}
```

When invoked:

```java
List<Person> positional =
        repository.searchByPosition("Nguyen", "Alice");

List<Person> named =
        repository.searchByName("Nguyen", "Alice");

Person alice =
        repository.findOneByEmail("alice@example.org");
```

The first two methods produce equivalent LDAP conditions using different binding mechanisms. `findOneByEmail` is only appropriate when email is unique within the search scope; if the directory returns multiple entries, a single-result return type can raise a result-size error. When uniqueness is not guaranteed, return `List<Person>`.

## 14. Testing Parameter Binding

A unit test checking only the filter string in source code does not prove the repository proxy actually binds values properly. Write integration tests against a test directory with clear fixtures.

### 14.1. Test Fixtures

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
givenName: Alice
mail: alice@example.org

dn: uid=bob,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: bob
cn: Bob Nguyen
sn: Nguyen
givenName: Bob
mail: bob@example.org
```

Fixtures must be loaded into a **test directory** that already has `dc=example,dc=org` and `ou=people`. Never run test seeding or writes against a production directory.

### 14.2. JUnit 5 Integration Test

```java
package com.example.directory;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("test")
class PersonRepositoryQueryBindingIT {
    @Autowired PersonRepository repository;

    @Test
    void positionalAndNamedQueriesBindSameValues() {
        Set<String> positional = repository
                .searchByPosition("Nguyen", "Alice")
                .stream()
                .map(Person::getUid)
                .collect(Collectors.toSet());

        Set<String> named = repository
                .searchByName("Nguyen", "Alice")
                .stream()
                .map(Person::getUid)
                .collect(Collectors.toSet());

        assertEquals(Set.of("alice"), positional);
        assertEquals(positional, named);
    }
}
```

This test assumes the `test` profile connects to a test directory with fixtures loaded. When using `@Param`, the test also verifies the mapping between filter placeholders and annotations.

### 14.3. Testing Ordering and Refactoring

For positional binding:

- Verify the first parameter is actually bound to `?0`.
- Verify the second parameter is actually bound to `?1`.
- Whenever reordering the method signature, audit and update the query.

For named binding:

- Reorder method parameters while keeping `@Param` intact.
- Confirm the filter still binds the right values.
- Intentionally introduce a typo like `:surnameTypo` to verify configuration/query errors surface during startup or execution.

### 14.4. Testing Special Characters

Create a fixture whose surname contains schema-valid special characters, such as `O*(Brien)`. Query using string-based binding:

```java
List<Person> matches =
        repository.findBySurnameAndGivenName(
                "O*(Brien)", "Casey");
```

Results must reflect the **literal value**, without interpreting `*` or parentheses in the input as filter syntax. Add test inputs with `*`, `(`, `)`, `\`, and wildcard-like strings.

If using `LdapEncoder.LikeEncoder` to preserve wildcards, tests must verify that it represents **intentional pattern-search behavior**, not an accidental encoding bypass.

### 14.5. Testing During Version Upgrades

1. Record the actual `spring-data-ldap` and Spring Data release train versions.
2. Boot the `ApplicationContext` so repository queries get parsed.
3. Run the same fixtures across derived, positional, and named queries.
4. Test special characters, SpEL, and custom encoders if used by your application.
5. Compare actual results against the previous version; never rely solely on successful compilation.

## 15. Common Errors and Fixes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `No parameter found for name` or similar error | `:param` name does not match method parameter / `@Param`. | Check names and declare `@Param` explicitly. |
| Query returns empty even though fixtures exist | Wrong `?0`/`?1` index, or method args reordered without updating the filter. | Verify parameter order and add integration tests. |
| Named query fails on an older version | Artifact lacks named syntax support or version docs do not guarantee it. | Check exact version Javadoc, use supported derived/positional queries, or upgrade. |
| Used `{0}` inside `@Query` | Confused with `LdapQueryBuilder`'s `MessageFormat` placeholder. | Use `?0` or `:name` in `@Query` on supporting versions. |
| Used `?0` inside `LdapQueryBuilder.filter(format, ...)` | Confused the two API syntaxes. | Use `{0}`/`{1}` for the `MessageFormat` overload. |
| Filter fails to match strings with `*` | Default encoder escapes wildcards as literals. | Use `like` criteria or `@LdapEncode(LdapEncoder.LikeEncoder.class)` when wildcards are genuinely needed. |
| Special characters alter filter meaning | Raw string concatenation or unencoded SpEL/property values. | Use parameter binding/encoders; handle Value Expressions separately. |
| Attribute name taken from request | Parameter binding replaces **values**, not arbitrary filter structure safely. | Allowlist attributes and use query builders. |
| Date/UUID parameters do not match | `toString()` format mismatches schema/matching rule. | Format into LDAP strings per data contract. |
| Single-result method encounters multiple matches | Query conditions are not unique. | Return `List` or add business/schema uniqueness constraints. |
| Query compiles but fails when creating repository | Annotation, parameter names, version, or lookup strategy mismatch. | Check `ApplicationContext` startup and effective dependencies. |
| Filter injection via username | String concatenation or unencoded expressions. | Use default parameter binding and test special inputs. |

## 16. Practice Exercises

**Exercise 1.** In `@Query("(sn=?0)(givenName=?1)")`, which parameter does `?0` reference?

**Answer:** The first parameter in the method signature, because positional indexing is zero-based.

**Exercise 2.** A query uses `:surname` and the method declares `@Param("surname") String familyName`. Which value does the framework bind?

**Answer:** The value of `familyName` is bound to `:surname` thanks to `@Param("surname")`.

**Exercise 3.** Can you swap the declaration order of two parameters in a method using named binding without changing the filter?

**Answer:** Yes, provided discovered names or `@Param` still map accurately to each placeholder. With positional binding, you must update the placeholder indexes to match.

**Exercise 4.** Do `@Query("(sn={0})")` and `LdapQueryBuilder.filter("(sn={0})", surname)` share the same binding syntax?

**Answer:** Do not assume so. `@Query` uses positional `?0` (or named `:name` when supported). `LdapQueryBuilder.filter(format, params)` uses `MessageFormat` with `{0}`.

**Exercise 5.** Why should `@LdapEncode(LdapEncoder.LikeEncoder.class)` not be placed on every parameter?

**Answer:** This encoder preserves `*` wildcards for pattern matching. If every input kept wildcards, user-supplied characters could change semantics from literal comparison to pattern search.

**Exercise 6.** Named binding is documented in Spring Data LDAP 3.5.8 and 4.1.1. Can you automatically assume it exists in every 3.4 or 3.1 release?

**Answer:** No. Check the exact artifact's API/reference and run integration tests. Never infer features from the framework name or Spring Framework version alone.

**Exercise 7.** A method uses `:emailAddress`, but Java was compiled without retaining parameter names and `@Param` is omitted. What is the risk?

**Answer:** The framework may fail to discover the parameter name for binding. Declare `@Param("emailAddress")` explicitly or configure the compiler to retain parameter names per version requirements.

**Exercise 8.** When using SpEL `?#{[0]}`, can you assume input is automatically filter-escaped like direct parameter binding?

**Answer:** No. Spring Data LDAP warns that SpEL/property placeholder values are not automatically RFC 2254-encoded. Ensure explicit encoding separately.

## 17. Key Takeaways

- **Derived queries** bind parameters to properties parsed from the method name; no manual placeholders are needed.
- In `@Query`, **positional binding** uses `?0`, `?1`, ... with zero-based indexing.
- In `@Query`, **named binding** uses `:paramName` on supporting versions; use `@Param` for explicit name mapping.
- Spring Data LDAP 3.5.8 and 4.1.1 docs clearly specify both named and positional binding. For older versions, inspect the exact artifact's API rather than assuming new features exist.
- `LdapQueryBuilder.filter(format, params)` uses `MessageFormat` placeholders `{0}`, distinct from `@Query` syntax.
- Bound parameters are **values**, not attribute names or filter syntax fragments. Never concatenate raw input into filters.
- String-based query parameters are encoded by default; `@LdapEncode` lets you swap encoders per parameter. `SpEL` and property placeholders require separate encoding care.
- Use positional binding for short queries; prefer named binding for multi-parameter queries or methods likely to be refactored.
- Test parameter order, names, special characters, version compatibility, and results against a test LDAP directory.

## References

- [Spring Data LDAP 4.1.1 — Query Methods](https://docs.spring.io/spring-data/ldap/reference/ldap/query-methods.html): derived queries, `@Query`, named/positional binding, encoding, SpEL, and property placeholders.
- [Spring Data LDAP 3.5.8 — `Query` API](https://docs.spring.io/spring-data/ldap/docs/3.5.8/api/org/springframework/data/ldap/repository/Query.html): `?0` and `:someParam` syntax published in Javadoc.
- [Spring Data LDAP 4.1.1 — `Query` API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/Query.html): annotation API and parameter binding.
- [Spring Data LDAP 4.1.0 — `LdapEncode` API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/LdapEncode.html): per-parameter encoder and default filter encoding.
- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): `LdapQueryBuilder`, criteria, and `MessageFormat` filter formatting.
- [Spring Data LDAP — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html): enabling repositories, `LdapRepository`, and `ContextSource`/`LdapTemplate` setup.
