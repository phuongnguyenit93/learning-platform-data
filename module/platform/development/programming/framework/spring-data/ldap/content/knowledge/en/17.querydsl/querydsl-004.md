# Building Conditions with QueryDslLdapQuery

> **Chapter:** Querydsl  
> **Module:** SPRING_DATA_LDAP — accessing an LDAP directory via Spring Data LDAP repositories and Spring LDAP, mapping hierarchical entries to Java, and querying safely by DN, objectClass, and schema.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how a **Querydsl predicate** is translated into an **LDAP search filter**, and how this differs from Querydsl SQL/JPA.
2. Use **`QuerydslLdapQuery`** to combine `eq`, `and`, `or`, `not`, and `startsWith` conditions and control search scope via `LdapQueryBuilder`.
3. Define a Spring LDAP ODM entity with `@Entry`, `@Id`, and `@Attribute`; generate `Q...` classes using `LdapAnnotationProcessor`.
4. Build dynamic conditions with `BooleanBuilder` and reuse `Predicate`s in `QuerydslPredicateExecutor` on a Spring Data LDAP repository.
5. Avoid LDAP filter injection, unintended whole-directory scans, non-unique results, and confusing `countLimit` with pagination.
6. Diagnose missing Q-classes, version-dependent API name differences, misconfigured base DNs/schemas, or Querydsl operators unsupported by the LDAP translator.

## 1. What Problem Does Querydsl LDAP Solve?

Suppose a directory application needs to look up employees by optional criteria:

- Surname is `Nguyen`;
- Username (`uid`) starts with `linh`;
- Has an email address;
- Or belongs to one of two departments permitted by the application.

Using only repository methods like `findBySurnameAndUid(...)`, the number of dynamic condition combinations grows rapidly. Concatenating LDAP filters from raw input strings leaves the application vulnerable to **LDAP filter injection** and hard to maintain when Java field names change.

**Querydsl** builds typed expressions through **Q-model classes** generated from entities. Spring Data LDAP provides a query executor that translates these `Predicate`s into LDAP searches. As a result, the Java compiler and IDE catch misspelled property names instead of waiting until runtime to discover errors.

```mermaid
flowchart LR
    A["Java Entity @Entry"] --> B["LdapAnnotationProcessor"]
    B --> C["QDirectoryPerson"]
    C --> D["Predicate: eq / and / or / startsWith"]
    D --> E["QuerydslLdapQuery"]
    E --> F["LdapOperations / LdapTemplate"]
    F --> G["LDAP search filter + base + scope"]
    G --> H["Directory server"]
```

**Fundamental limitation:** Querydsl LDAP does not turn a directory into an RDBMS. It helps **build type-safe LDAP filters**; it does not provide SQL JOINs, relational subqueries, multi-entry transactions, or SQL-style `OFFSET/LIMIT`.

Reference: [Spring Data LDAP — Querydsl Support](https://docs.spring.io/spring-data/ldap/reference/ldap/querydsl.html).

## 2. API Naming: `QueryDslLdapQuery` in Docs vs. `QuerydslLdapQuery` in Javadoc

The topic title **QueryDslLdapQuery** appears on some Spring documentation pages, yet the class published in **current Spring Data LDAP 3.x/4.x Javadoc** is:

```java
import org.springframework.data.ldap.repository.support.QuerydslLdapQuery;
```

Notice the lowercase **`dsl`** after `Query` in **`QuerydslLdapQuery`**. Java is case-sensitive, so copying `QueryDslLdapQuery` verbatim from older prose can trigger `cannot find symbol`.

APIs listed in the Javadoc:

| API | Purpose |
| --- | --- |
| `new QuerydslLdapQuery<>(ldapOperations, DirectoryPerson.class)` | Creates a query for an ODM entity by class |
| `new QuerydslLdapQuery<>(ldapOperations, QDirectoryPerson.directoryPerson)` | Creates a query with a Querydsl `EntityPath` |
| `new QuerydslLdapQuery<>(ldapOperations, DirectoryPerson.class, customizer)` | Customizes `LdapQueryBuilder` (API documented as **Since 2.6**) |
| `where(Predicate...)` | Attaches filter conditions to the query |
| `list()` | Executes and returns a list of entities |
| `uniqueResult()` | Retrieves a single result according to implementation semantics |

This class lives in **`spring-data-ldap`**, package `org.springframework.data.ldap.repository.support`; it is **not** Querydsl's `JPAQuery` or `SQLQuery`. The constructor accepts `LdapOperations`, which `LdapTemplate` implements.

To avoid compile errors when a project uses a different version, check the version resolved by your Spring Boot BOM and the matching release Javadoc before choosing an overload. In particular, the third constructor has only existed since Spring Data LDAP 2.6.

Javadoc source: [`QuerydslLdapQuery`](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/support/QuerydslLdapQuery.html).

## 3. Sample Data: Mapping an LDAP Entry to Java

A user entry in a test directory:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
description: DevOps team
```

- **DN** identifies the entry in the tree: `uid=linh,ou=people,dc=example,dc=org`.
- **`objectClass`** defines the schema; `inetOrgPerson` inherits from `person` and therefore requires `cn` and `sn`.
- **`uid`, `mail`, `description`** can be searched via LDAP filters; allowed attributes depend on `objectClass` and the server schema.
- The bind account must have permission to read the queried attributes; otherwise even a valid filter may fail to return expected results.

Illustrative ODM entity:

```java
package com.example.directory.ldap;

import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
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

    public DirectoryPerson() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }

    public String getSurname() { return surname; }
    public void setSurname(String surname) {
        this.surname = surname;
    }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
```

Here `@Id` is the **Spring LDAP ODM** annotation, not `jakarta.persistence.Id` or `org.springframework.data.annotation.Id`. The DN has type `javax.naming.Name`; `@Entry.base="ou=people"` is typically a base relative to `spring.ldap.base=dc=example,dc=org`.

Mapping table used when generating filters:

| Java field / Q-model | LDAP attribute | Role |
| --- | --- | --- |
| `DirectoryPerson.uid` / `q.uid` | `uid` | Username; can serve as RDN |
| `DirectoryPerson.commonName` / `q.commonName` | `cn` | Common name (`MUST` on `person`) |
| `DirectoryPerson.surname` / `q.surname` | `sn` | Surname (`MUST` on `person`) |
| `DirectoryPerson.email` / `q.email` | `mail` | Optional email |
| `DirectoryPerson.dn` | DN | Entry identifier, distinct from business attributes |

**Important:** Use the **Java field** name in the Q-model such as `q.surname`; do not assume `q.sn` exists. The translation/filter layer uses ODM metadata to correlate Java properties with LDAP attributes.

## 4. Configuring Annotation Processing to Generate `QDirectoryPerson`

Spring Data LDAP provides the processor:

```text
org.springframework.data.ldap.repository.support.LdapAnnotationProcessor
```

The processor detects classes annotated with Spring LDAP ODM `@Entry` and generates Java Q-types. For instance, `DirectoryPerson` produces `QDirectoryPerson` in the corresponding package; this class contains type-safe paths like `q.uid`, `q.surname`, and `q.email`.

### Required Dependencies

Typically you need:

1. `spring-boot-starter-data-ldap` for Spring Data LDAP/ODM.
2. Querydsl **core** at runtime for `Predicate`, `BooleanExpression`, and `BooleanBuilder`.
3. Querydsl **APT/codegen** on the annotation processor path.
4. `spring-data-ldap` on the annotation processor path, since `LdapAnnotationProcessor` resides there.

For Gradle Groovy DSL, you can start with:

```groovy
// Set querydslVersion in gradle.properties to a version
// verified compatible with your project's Spring Data LDAP.
def querydslVersion = project.property("querydslVersion")

dependencies {
    implementation "org.springframework.boot:spring-boot-starter-data-ldap"
    implementation "com.querydsl:querydsl-core:${querydslVersion}"

    annotationProcessor "com.querydsl:querydsl-apt:${querydslVersion}"
    annotationProcessor "org.springframework.data:spring-data-ldap"
}

tasks.withType(JavaCompile).configureEach {
    options.compilerArgs += [
        "-processor",
        "org.springframework.data.ldap.repository.support.LdapAnnotationProcessor"
    ]
}
```

In `gradle.properties`, set `querydslVersion` to a version appropriate for your project and resolve dependencies via a BOM/lockfile. **Do not blindly copy classifiers or artifact groups from Querydsl JPA/SQL examples**: they use processors and annotations different from LDAP. For Spring Data branches that support the **OpenFeign fork** of Querydsl (`io.github.openfeign.querydsl`), check compatibility docs and choose **one consistent artifact group**; never mix the fork's core with apt from another branch.

With Maven, configure `maven-compiler-plugin` so the annotation processor path includes Spring Data LDAP and Querydsl APT, and declare the processor explicitly:

```xml
<annotationProcessors>
    <annotationProcessor>
        org.springframework.data.ldap.repository.support.LdapAnnotationProcessor
    </annotationProcessor>
</annotationProcessors>
```

This XML snippet is **part of the compiler plugin configuration**, not a complete `pom.xml`. For reproducible builds, add `annotationProcessorPaths` with **managed/pinned versions** and check the plugin version; specifically, do not rely on automatic processor discovery on newer JDKs. See [Spring Data LDAP — Setting up Annotation Processing](https://docs.spring.io/spring-data/ldap/reference/repositories/core-extensions.html).

### Verifying `QDirectoryPerson` Was Generated

After compiling, the project's generated sources directory will contain `QDirectoryPerson`. The IDE must recognize this directory as generated sources for code completion. Example usage:

```java
QDirectoryPerson q = QDirectoryPerson.directoryPerson;
```

If compilation reports `cannot find symbol: QDirectoryPerson`, check the processor path, compiler args, `@Entry` package, Q-class name, and annotation processing logs **before** editing filter code.

## 5. Basic Conditions with `QuerydslLdapQuery`

Assume `LdapTemplate` is configured by Spring Boot via `ContextSource`:

```yaml
spring:
  ldap:
    urls: "ldap://localhost:389"
    base: "dc=example,dc=org"
    username: "${LDAP_BIND_DN}"
    password: "${LDAP_BIND_PASSWORD}"
```

This is a configuration for a **local test** LDAP server. In production, use LDAPS/StartTLS with certificate verification when appropriate and protect the bind password via secret management. `spring.ldap.base` sets the common DN suffix.

Using the query class directly:

```java
package com.example.directory.ldap;

import java.util.List;
import org.springframework.data.ldap.repository.support.QuerydslLdapQuery;
import org.springframework.ldap.core.LdapTemplate;

public final class PersonQueryService {

    private final LdapTemplate ldapTemplate;

    public PersonQueryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<DirectoryPerson> findNguyenNamedLinh() {
        QDirectoryPerson q = QDirectoryPerson.directoryPerson;

        return new QuerydslLdapQuery<>(
                ldapTemplate,
                DirectoryPerson.class
            )
            .where(
                q.surname.eq("Nguyen")
                 .and(q.uid.eq("linh"))
            )
            .list();
    }
}
```

**Step-by-step meaning:**

1. `QDirectoryPerson` provides type-safe paths from the ODM entity.
2. `q.surname.eq("Nguyen")` matches the Java field `surname`; ODM maps this field to the LDAP attribute `sn`.
3. `q.uid.eq("linh")` adds a condition on attribute `uid`.
4. `and(...)` combines both conditions into a single `Predicate`.
5. `where(...)` passes the predicate to the query, while `list()` executes the LDAP search and maps matched entries to `DirectoryPerson`.

Logically, the intended filter corresponds to:

```ldap
(&(sn=Nguyen)(uid=linh))
```

This is a **logical illustration**, not a promise that the filter string received by the LDAP server is character-for-character identical. The implementation may add `objectClass` criteria from the entity, base/scope constraints, or normalized expressions. Verify the LDAP operation in integration tests.

### How `list()` Differs from `uniqueResult()`

```java
var q = QDirectoryPerson.directoryPerson;

var many = new QuerydslLdapQuery<>(
        ldapTemplate, DirectoryPerson.class)
        .where(q.surname.eq("Nguyen"))
        .list();

var one = new QuerydslLdapQuery<>(
        ldapTemplate, DirectoryPerson.class)
        .where(q.uid.eq("linh"))
        .uniqueResult();
```

`list()` is suitable when multiple entries may match. `uniqueResult()` is meant for queries **expecting at most one result**; it does not make `uid` globally unique across the directory. Check the semantics of your Spring Data LDAP version for 0 or more than 1 match, and guarantee uniqueness via schema/application rules, search scope, or DN when needed.

## 6. Combining `AND`, `OR`, `NOT`, and Safe Wildcards

With the Q-model, you can express complex conditions without assembling raw LDAP filter strings:

```java
QDirectoryPerson q = QDirectoryPerson.directoryPerson;

// Surname is Nguyen and uid is one of two values.
var predicate = q.surname.eq("Nguyen")
        .and(q.uid.eq("linh").or(q.uid.eq("mai")));

List<DirectoryPerson> result =
        new QuerydslLdapQuery<>(ldapTemplate, DirectoryPerson.class)
                .where(predicate)
                .list();
```

Logical equivalent:

```ldap
(&(sn=Nguyen)(|(uid=linh)(uid=mai)))
```

An exclusion example:

```java
var predicate = q.surname.eq("Nguyen")
        .and(q.uid.eq("disabled-user").not());
```

Logically equivalent to `(&(sn=Nguyen)(!(uid=disabled-user)))`. Querydsl represents `not()` as a negated predicate.

### Are `startsWith` and `contains` Like SQL LIKE?

Querydsl expressions such as:

```java
var startsWith = q.uid.startsWith("lin");
var contains = q.commonName.contains("Ng");
```

are typically interpreted by the LDAP backend as **substring filters**, logically corresponding to `(uid=lin*)` or `(cn=*Ng*)`. However, LDAP substring filters, SQL `LIKE`, and Java string matching are **not completely equivalent**: results depend on the LDAP schema, matching rules, case handling, Vietnamese diacritics, and Querydsl translator support.

**Safety rule:** pass **input values** to the predicate API; never manually concatenate `"(uid=" + userValue + "*)"` or wildcard strings into filters. If a user supplies `*`, parentheses, or backslashes, write tests to confirm they are escaped as **values** rather than altering filter structure. Do not assume all Querydsl operators (regex, math, joins) are supported by the LDAP translator.

## 7. Building Dynamic Conditions with `BooleanBuilder`

An employee search API might accept three optional parameters: `surname`, `uidPrefix`, and `hasEmail`. If none are supplied, the application **should not inadvertently scan the entire directory**.

Service example:

```java
package com.example.directory.ldap;

import java.util.List;

import javax.naming.directory.SearchControls;

import com.querydsl.core.BooleanBuilder;
import org.springframework.data.ldap.repository.support.QuerydslLdapQuery;
import org.springframework.ldap.core.LdapTemplate;

public final class PersonAdvancedSearch {

    private final LdapTemplate ldapTemplate;

    public PersonAdvancedSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<DirectoryPerson> search(
            String surname, String uidPrefix, boolean hasEmail) {

        boolean noSurname = surname == null || surname.isBlank();
        boolean noPrefix = uidPrefix == null || uidPrefix.isBlank();

        if (noSurname && noPrefix && !hasEmail) {
            throw new IllegalArgumentException(
                "At least one search condition is required");
        }

        QDirectoryPerson q = QDirectoryPerson.directoryPerson;
        BooleanBuilder conditions = new BooleanBuilder();

        if (!noSurname) {
            conditions.and(q.surname.eq(surname.trim()));
        }
        if (!noPrefix) {
            conditions.and(q.uid.startsWith(uidPrefix.trim()));
        }
        if (hasEmail) {
            conditions.and(q.email.isNotNull());
        }

        return new QuerydslLdapQuery<>(
                ldapTemplate,
                DirectoryPerson.class,
                builder -> builder
                    .base("ou=people")
                    .searchScope(SearchControls.SUBTREE_SCOPE)
                    .countLimit(200)
                    .timeLimit(5_000))
            .where(conditions)
            .list();
    }
}
```

Explanation:

- `BooleanBuilder` lets you append `and(...)` dynamically at runtime while preserving the `Predicate` type.
- `q.email.isNotNull()` expresses checking whether the **email attribute is present**, typically translated to the LDAP presence filter `(mail=*)`. That does not ensure `mail` has a valid email format; business validation is still required separately.
- `base("ou=people")` and `searchScope(SUBTREE_SCOPE)` constrain the **search region** instead of scanning the entire directory.
- `countLimit(200)` is an **entry cap on a single search**, not LDAP pagination. `timeLimit(5_000)` only bounds the search time (per the API); it does not guarantee an HTTP request finishes within 5 seconds.
- Since Spring Data LDAP **2.6**, the constructor accepts a `Consumer<LdapQueryBuilder>` for customizing `base`, `scope`, and search controls. If your project uses an older version, select a compatible API or use `LdapTemplate` directly with `LdapQueryBuilder`.
- Even with limits set, the server can still return size/time limit errors depending on configuration; truncated results **do not mean you have read the entire directory**.

If business logic allows searching across multiple OR conditions, build two `BooleanExpression`s and combine them with `or(...)`; use proper logical grouping so you do not accidentally widen the filter to an entire OU.

## 8. Two Ways to Instantiate `QuerydslLdapQuery`

Beyond the constructor accepting `Class<K>`, the Javadoc also supports `EntityPath<K>` — i.e., the Q-type:

```java
QDirectoryPerson q = QDirectoryPerson.directoryPerson;

List<DirectoryPerson> result =
    new QuerydslLdapQuery<>(ldapTemplate, q)
        .where(q.surname.eq("Nguyen"))
        .list();
```

Options:

| Instantiation style | When to use |
| --- | --- |
| `(ldapOperations, DirectoryPerson.class)` | Convenient when you already have the entity class |
| `(ldapOperations, QDirectoryPerson.directoryPerson)` | When you want to pass a type-safe `EntityPath` |
| `(ldapOperations, DirectoryPerson.class, builder -> ...)` | When you need to customize search base, scope, or count/time limits |
| `QuerydslPredicateExecutor` on a repository | When you want to pass the same `Predicate` through the repository abstraction |

These are **LDAP-specific** APIs; never replace them with `JPAQueryFactory`. `QuerydslLdapQuery` only exposes methods like `where`, `list`, and `uniqueResult` per its Javadoc—not SQL-style chains such as `select`, `from`, `leftJoin`, `groupBy`, or `offset`.

## 9. Reusing Predicates Through a Repository

When a Spring Data LDAP repository is properly configured, it can extend `QuerydslPredicateExecutor`:

```java
package com.example.directory.ldap;

import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.data.querydsl.QuerydslPredicateExecutor;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson>,
                QuerydslPredicateExecutor<DirectoryPerson> {
}
```

Reusing the same expression:

```java
QDirectoryPerson q = QDirectoryPerson.directoryPerson;

var predicate = q.surname.eq("Nguyen")
        .and(q.email.isNotNull());

Iterable<DirectoryPerson> people =
        repository.findAll(predicate);

long count = repository.count(predicate);
boolean exists = repository.exists(predicate);
```

Prefer extending the **`QuerydslPredicateExecutor` interface** on your repository; the internal implementation class `QuerydslLdapPredicateExecutor` is used under the hood by Spring Data and does not need to be instantiated directly in business code.

Avoid using `QuerydslLdapRepository` directly in new code: the Javadoc marks it **deprecated since Spring Data LDAP 2.6**, replaced by `QuerydslLdapPredicateExecutor` in the infrastructure.

**Important note:** `QuerydslPredicateExecutor` may inherit methods accepting `Sort` or `Pageable` from Spring Data Commons, yet Spring LDAP documentation states that **paging and sorting are not supported by LDAP repositories**. Do not assume those methods behave like JPA repositories. For LDAP paged results, use `LdapTemplate` and the RFC 2696 control when supported by the directory.

## 10. How Does Querydsl Differ from `LdapQueryBuilder`?

Both target searching LDAP entries, with different emphases:

| Criterion | `QuerydslLdapQuery` | `LdapQueryBuilder` |
| --- | --- | --- |
| Condition style | `Predicate` from auto-generated Q-model | `where("attribute").is(...)` |
| Tied to Java entity | Yes, uses Q-types and ODM | Optional; works with LDAP attribute names |
| Dynamic multi-criteria | `BooleanBuilder`, `BooleanExpression` | Fluent filter/`LdapQuery` and helpers |
| Base, scope, limits config | Via constructor customizer on supported versions | Directly through the builder |
| Requires annotation processing | **Yes**, to auto-generate Q-types | No |
| Output | ODM entities via `list()` | `LdapTemplate.search/find` with mapper/ODM |
| Advanced LDAP controls | Not the goal of the basic API | `LdapTemplate`/`LdapOperations` per control |
| Flexibility for uncommon operators | Depends on the Querydsl LDAP translator | Depends on LDAP filter builder or lower-level API |

Equivalent example using `LdapQueryBuilder`:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

List<DirectoryPerson> result = ldapTemplate.find(
    query()
        .base("ou=people")
        .where("sn").is("Nguyen")
        .and("uid").is("linh"),
    DirectoryPerson.class
);
```

Here, **LDAP attribute** names `sn`/`uid` are used, whereas Querydsl uses the Java fields `surname`/`uid`. Both approaches are valid; you do not have to use Querydsl for a simple fixed query.

Regardless of the API, set a sensible search base/scope and understand your entity's DN/objectClass. An `@Entry` misaligned with the real schema or a wrong `spring.ldap.base` causes queries to fail even when the Java predicate compiles.

## 11. LDAP Filter Safety and Business Boundaries

Querydsl reduces errors from hand-concatenating filters, yet **type-safe does not make the entire API automatically secure**. Defense in depth is still required.

### 11.1. Never Interpolate Filter Strings from Input

Do not write:

```java
// Wrong: userValue may contain *, ), (, \ and inject unintended filter clauses.
String unsafe = "(uid=" + userValue + ")";
```

Instead, build a predicate from the input value:

```java
var predicate = QDirectoryPerson.directoryPerson.uid.eq(userValue);
```

And actually test with inputs like `a*b`, `)(|(uid=*))`, backslashes, and Unicode to verify values do not alter filter structure. Enforce length and character-set limits on `uid` per business policy, and never let clients send **arbitrary attribute names** or raw Predicate expressions for server execution.

If you need to construct a DN manually, use `LdapNameBuilder`; **DN escaping differs from LDAP filter escaping** (RFC 4514 vs. RFC 4515). Never reuse DN escaping logic for filters or vice versa.

### 11.2. Authorization and Returned Data

A predicate only narrows results; the **LDAP directory's ACLs** govern which entries and attributes the bind account can view. For directory searches, use a read-only service account, restrict returned attributes, and never log passwords or sensitive data.

Do not assume `uid`/`mail` are always unique across the whole directory. LDAP matching rules depend on schema and server. With `uniqueResult()`, verify that the base DN and filter truly guarantee uniqueness; matching more than one entry signals a data or criteria issue that must be handled.

### 11.3. Do Not Assume Every Querydsl Expression Translates

LDAP filters support equality, presence, substring, logical AND/OR/NOT, and certain server-dependent extensible matching rules. SQL constructs like joins, subqueries, arithmetic expressions, or Querydsl JPA-style regex **do not automatically have an LDAP translation**.

When an operator is unsupported, the translator may throw an error or exhibit unexpected semantics. Write tests with sample data to verify `startsWith`, `contains`, `isNotNull`, and case sensitivity.

## 12. Common Errors and How to Diagnose Them

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `cannot find symbol: QueryDslLdapQuery` | Copied older doc spelling; Javadoc uses `QuerydslLdapQuery` | Import `org.springframework.data.ldap.repository.support.QuerydslLdapQuery` |
| `cannot find symbol: QDirectoryPerson` | `LdapAnnotationProcessor` has not run, or generated sources not recognized by IDE | Add annotation processor path/`-processor` and rebuild |
| `NoClassDefFoundError: com/querydsl/...` | Missing `querydsl-core` at runtime or incompatible versions | Inspect dependency tree and choose a consistent Querydsl artifact group |
| `NoSuchMethodError` on customizer constructor | Spring Data LDAP older than the 2.6 overload or version conflict | Check Javadoc for the resolved version |
| Querydsl predicate compiles yet returns empty | Wrong base DN/scope, `@Entry.objectClasses`, LDAP attribute mapping, or ACLs | Test with `ldapsearch`, compare LDIF, DN, and schema |
| Filtering on `surname`, but server stores `sn` | Entity missing `@Attribute(name="sn")` | Fix ODM mapping and regenerate Q-class |
| `uniqueResult()` matches multiple entries | `uid` not unique in search scope or filter too broad | Tighten identifying criteria and base DN; do not ignore duplicates |
| Query returns too much data | Missing conditions, base at root, or no limits | Require at least one predicate and bound base/size/time |
| `countLimit(100)` returns only 100 entries with no page 2 | Count limit is not pagination | Use RFC 2696 Simple Paged Results Control via `LdapTemplate` |
| `UnsupportedOperationException` / translator error | Used a Querydsl operator unsupported by LDAP | Replace with a simpler predicate or `LdapQueryBuilder`/appropriate LDAP API |
| `NameNotFoundException` | Miscombined `spring.ldap.base` and `@Entry.base` or missing OU | Verify relative DNs and directory tree |

**Read logs selectively:** Java exceptions often wrap LDAP server errors (`noSuchObject=32`, `insufficientAccessRights=50`). Inspect the root cause, but avoid enabling debug logging that writes passwords, PII-laden filters, or sensitive bind DNs in production.

## 13. Testing with a Test Directory

Create the structure:

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org

dn: uid=mai,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: mai
cn: Mai Tran
sn: Tran
mail: mai@example.org

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
```

If the directory already contains the base and OU, **do not re-import** those entries. Create or modify data only on a dedicated test server. Ensure the `inetOrgPerson` schema, sufficient permissions, and an appropriately secured connection are in place.

### Test Scenarios

1. **Q-model generated successfully:** after compilation, `QDirectoryPerson` exists and the IDE recognizes `q.surname` and `q.uid`.
2. **AND:** `q.surname.eq("Nguyen").and(q.uid.eq("linh"))` returns exactly one person.
3. **OR:** `q.uid.eq("linh").or(q.uid.eq("mai"))` returns exactly two people.
4. **Presence:** `q.email.isNotNull()` returns the two people who have `mail` in the LDIF; `lan` has no email.
5. **Dynamic filter:** searching with `surname=Nguyen`, `uidPrefix=la`, `hasEmail=false` returns `lan`.
6. **No criteria:** invoking the search API without any criterion must be rejected by validation rather than scanning everything.
7. **Limits:** `countLimit(1)` retrieves at most one entry from a multi-match query; verify no next-page cookie is returned.
8. **Input escaping:** pass values containing `*`, parentheses, and backslashes; the filter must not expand into matching everyone.
9. **Schema/ACL:** use an account without read permission on `mail` (if supported by the test server) and observe the difference compared to a privileged account.
10. **Direct LDAP cross-check:** compare Querydsl results with `ldapsearch` using the same base/scope/filter to separate mapping issues from server data.

Verification example with OpenLDAP client:

```bash
ldapsearch -x \
  -H ldap://localhost:389 \
  -b "ou=people,dc=example,dc=org" \
  -s sub \
  "(&(sn=Nguyen)(uid=linh))" dn uid sn cn mail
```

If binding is required to search, pass `-D "DN..." -W` over an LDAPS/StartTLS connection rather than putting secrets directly on the command line.

## 14. Real-World Scenario: Internal User Lookup Tool

Business requirement: an admin screen has three filters: `Surname`, `UID starts with`, and `Has email`. Users may omit one or more filters, but empty searches are forbidden.

Design:

```mermaid
flowchart TD
    A["Receive criteria from UI"] --> B["Validate input and enforce length limits"]
    B --> C{"At least one filter?"}
    C -->|"No"| D["Return validation error; skip search"]
    C -->|"Yes"| E["Build Predicate via QDirectoryPerson"]
    E --> F["QuerydslLdapQuery + base/scope/limit"]
    F --> G["LdapTemplate / ContextSource"]
    G --> H["Directory server applies schema + ACLs"]
    H --> I["Return filtered entities; omit sensitive attributes"]
```

One implementation places `PersonAdvancedSearch` in the service layer, validates input, invokes `QuerydslLdapQuery`, and maps results to a safe API DTO. Never expose raw entities containing all LDAP attributes directly in HTTP responses. For large datasets, implement **LDAP paged results control**; do not pass Spring Data JPA's `PageRequest` expecting LDAP queries to support offset pagination.

## 15. Self-Assessment Exercises

**Question 1.** Which name is published in Spring Data LDAP 3.x/4.x Javadoc for the query execution class: `QueryDslLdapQuery` or `QuerydslLdapQuery`?  
**Answer:** `QuerydslLdapQuery` (lowercase `dsl`), in `org.springframework.data.ldap.repository.support`.

**Question 2.** Java field `surname` is annotated with `@Attribute(name="sn")`. In the Q-model, should you write `q.surname.eq("Nguyen")` or `q.sn.eq("Nguyen")`?  
**Answer:** `q.surname.eq("Nguyen")`, because the Q-model is generated from Java fields; the mapping layer handles the LDAP attribute `sn`.

**Question 3.** How do you express "surname is Nguyen and (uid is linh or mai)" in Querydsl?  
**Answer:** `q.surname.eq("Nguyen").and(q.uid.eq("linh").or(q.uid.eq("mai")))`.

**Question 4.** Why does `countLimit(50)` not create a "second page"?  
**Answer:** It only caps the number of entries returned by a single LDAP search; continuing in batches requires the RFC 2696 paged results control and server-issued cookies.

**Question 5.** Compilation fails to find `QDirectoryPerson`. State two possible causes.  
**Answer:** `LdapAnnotationProcessor`/Querydsl APT was not added to the annotation processor path, or generated sources were not enabled/included in compilation/IDE.

**Question 6.** Should you use `q.surname.eq(userValue)` instead of concatenating `"(sn=" + userValue + ")"`?  
**Answer:** Yes, use the typed predicate. Even so, verify translator escaping, input constraints, and filter scope in integration tests.

## 16. Project Adoption Checklist

- [ ] Use the exact `QuerydslLdapQuery` class and package matching the Javadoc of your running Spring Data LDAP version.
- [ ] Align versions of `spring-data-ldap`, `querydsl-core`, and APT/codegen; never mix forks arbitrarily.
- [ ] Enable `LdapAnnotationProcessor` and verify `QDirectoryPerson` generation.
- [ ] ODM entity has `@Entry`, `@Id` typed as `javax.naming.Name`, and schema-accurate `@Attribute` names.
- [ ] Use **Java/Q-model** fields in predicates, distinct from LDAP attribute names.
- [ ] Use `eq/and/or/not` and only string operators verified against the LDAP translator and test server.
- [ ] For dynamic filters, disallow unconditioned queries unless explicitly required by business rules.
- [ ] Base DN, scope, and limits are controlled; do not confuse limits with pagination.
- [ ] Never manually concatenate LDAP filters or DNs from user input; test special characters and Unicode.
- [ ] Verify ACLs, bind identity, schema, DNs, and actual returned attributes.
- [ ] Do not apply SQL/JPA JOINs, offset pagination, or multi-entry transactions to Querydsl LDAP.
- [ ] Cross-check results against a test directory without using sensitive production data.

## References

- [Spring Data LDAP — Querydsl Support](https://docs.spring.io/spring-data/ldap/reference/ldap/querydsl.html)
- [Spring Data LDAP — QuerydslLdapQuery API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/support/QuerydslLdapQuery.html)
- [Spring Data LDAP — QuerydslLdapPredicateExecutor API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/support/QuerydslLdapPredicateExecutor.html)
- [Spring Data LDAP — LdapAnnotationProcessor API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/support/LdapAnnotationProcessor.html)
- [Spring Data LDAP — Spring Data Extensions & Annotation Processing](https://docs.spring.io/spring-data/ldap/reference/repositories/core-extensions.html)
- [Spring LDAP — Repositories and Querydsl](https://docs.spring.io/spring-ldap/reference/repositories.html)
- [Spring LDAP — Object-Directory Mapping (ODM)](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring LDAP — Advanced LDAP Queries & LdapQueryBuilder](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html)
- [RFC 4511 — LDAPv3 Protocol](https://www.rfc-editor.org/rfc/rfc4511.html)
- [RFC 4515 — LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html)
- [RFC 4514 — LDAP Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html)
- [RFC 2696 — LDAP Simple Paged Results Control](https://www.rfc-editor.org/rfc/rfc2696.html)
