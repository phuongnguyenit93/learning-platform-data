# Generating Query Classes from ODM Metadata with `LdapAnnotationProcessor`

**Spring Data LDAP** allows Java applications to map entries in an LDAP tree to objects via **Object-Directory Mapping (ODM)**, and then use repositories to read or write entries. When querying by multiple conditions, writing attribute names as strings can delay discovery of field-renaming errors until runtime. **Querydsl** addresses part of this problem with `Q...` source classes automatically generated at **compile time**.

For LDAP, the annotation processor to use is **`org.springframework.data.ldap.repository.support.LdapAnnotationProcessor`**. It reads ODM metadata such as `@Entry` and `@Attribute` to work alongside the Querydsl Annotation Processing Tool (APT) and generate typed query path classes, for example `QDirectoryPerson`. After compilation, the application uses these paths to construct a `Predicate` and pass it to a Spring Data LDAP repository. This lesson focuses on **how `Q` classes are generated and verified**, while illustrating how to use them without confusing them with Querydsl JPA/SQL.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish ODM metadata, the annotation processor, the `Q...` class, and the runtime LDAP search filter.
- Declare an LDAP entity with `@Entry`, `@Id`, and `@Attribute` as input for code generation.
- Enable `LdapAnnotationProcessor` in Gradle or Maven, declaring both runtime and annotation processor dependencies.
- Locate where `QDirectoryPerson.java` appears, interpret `cannot find symbol: QDirectoryPerson` errors, and resynchronize generated classes when the entity changes.
- Combine `QDirectoryPerson` with `QuerydslPredicateExecutor` to build type-safe query conditions and understand LDAP limitations.

## 2. Why Generate Q Classes from ODM?

Consider an LDAP entry:

```ldif
dn: uid=alice,ou=people,dc=example,dc=com
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
```

In Java, this entry can be represented by an entity with properties `uid`, `commonName`, and `surname`. When querying directly with `LdapTemplate`, we usually specify LDAP attribute names as strings:

```java
LdapQuery query = query()
        .base("ou=people")
        .where("sn").is("Nguyen")
        .and("uid").is("alice");
```

This approach fits many scenarios, but the compiler cannot detect if a developer renames a Java field and forgets to update an expression that depends on it.

Querydsl lets you express criteria using **type-safe paths**:

```java
QDirectoryPerson person = QDirectoryPerson.directoryPerson;

Predicate predicate = person.surname.eq("Nguyen")
        .and(person.uid.eq("alice"));
```

`surname` and `uid` are generated from the **Java class** metadata. The IDE provides field name autocompletion; if a field is renamed or deleted and code is regenerated, references to the old field can be caught at compile time. Even so, type safety **does not guarantee** that the LDAP schema or server data is valid; at runtime you still must verify base DN, `objectClass`, access permissions, and attribute values.

### Distinguishing the Components

| Component | When created/read? | Role |
| --- | --- | --- |
| `@Entry`, `@Attribute`, `@Id` | Present in entity source code | Defines the mapping between Java objects and LDAP entries. |
| `LdapAnnotationProcessor` | Runs during `javac`/APT | Analyzes ODM entities to supply metadata to the Querydsl code generator. |
| `QDirectoryPerson.java` | Generated in the generated sources directory | Contains typed Java paths corresponding to the entity. |
| `QDirectoryPerson` and `Predicate` | Used by application code at runtime | Represents typed query conditions for the repository to execute. |
| LDAP filter | Built by the framework when the query executes | Search condition sent to the directory over the LDAP protocol. |

The data flow can be visualized as follows:

```mermaid
flowchart TD
    A["Java Entity with @Entry/@Attribute/@Id"] --> B["javac + Annotation Processing"]
    C["LdapAnnotationProcessor and Querydsl APT"] --> B
    B --> D["QDirectoryPerson.java generated"]
    D --> E["Application compiles using QDirectoryPerson"]
    E --> F["Predicate from typed paths"]
    F --> G["Spring Data LDAP QuerydslPredicateExecutor"]
    G --> H["LDAP search filter / directory"]
```

**Important:** `LdapAnnotationProcessor` **does not connect to the directory** to read schemas or fetch entries. It analyzes annotations in **Java source code during the build**. Changes to LDAP server configuration do not automatically regenerate Q classes.

## 3. Preparing an ODM Entity as the Metadata Source

Example of an LDAP entity in `src/main/java/com/example/directory/DirectoryPerson.java`:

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
public class DirectoryPerson {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    protected DirectoryPerson() {
        // Constructor for the ODM mechanism.
    }

    // Getters/setters for dn, uid, commonName, surname.
}
```

Meaning of the metadata:

- **`@Entry`** marks the Java class as an LDAP entity; `base` specifies the branch relative to the application's `ContextSource`; `objectClasses` indicates the expected object classes.
- **`@Id`** marks the entry's DN. In Spring LDAP, the ID type is typically `javax.naming.Name`, a Java JNDI API; do not arbitrarily change it to `jakarta.naming.Name`.
- **`@Attribute(name = "cn")`** maps the Java field `commonName` to the LDAP attribute `cn`. Querydsl builds paths from **Java field/property names** (`commonName`), while ODM handles mapping to the LDAP attribute name (`cn`).
- **`@Attribute(name = "sn")`** maps `surname` to `sn`. Path names in the Q class are based on the entity; LDAP names are determined by ODM metadata.

Typically you **do not need** to add Querydsl's `@QueryEntity` to an entity already annotated with `@Entry`: `LdapAnnotationProcessor` is designed to process Spring LDAP ODM annotations. Do not use JPA's `@Entity` or `JPAAnnotationProcessor` as a substitute for this flow.

> When fields are added or removed, Java types change, or mappings change in an entity, rerun annotation processing. The Q class is **generated from the entity**, not a file to edit by hand.

## 4. How `LdapAnnotationProcessor` Works

Fully qualified class name:

```text
org.springframework.data.ldap.repository.support.LdapAnnotationProcessor
```

The processor resides in the `org.springframework.data:spring-data-ldap` artifact and extends Querydsl APT's annotation processing mechanism. It recognizes ODM annotations in the `org.springframework.ldap.odm.annotations` package, including entities marked with `@Entry`, and generates Querydsl sources.

Two distinct dependency roles must be kept separate:

1. **Dependencies used when the application compiles/runs**: Spring Data LDAP and `querydsl-core`, because repository code uses types like `Predicate`, `BooleanExpression`, `StringPath`, etc.
2. **Dependencies used only for compile-time code generation**: `querydsl-apt` **and** the artifact containing `LdapAnnotationProcessor`. In Gradle, these artifacts must be in the `annotationProcessor` configuration; adding them only to `implementation` is usually insufficient.

`LdapAnnotationProcessor` is not reliably auto-registered and enabled by default in every project. You should explicitly declare **which processor name to run** in the build tool. This is especially important with build systems/JDKs that do not automatically discover and activate annotation processors.

## 5. Configuring Gradle to Generate Q Classes

The example below uses **Gradle Groovy DSL** and assumes the project already sets up Spring Boot/Spring Dependency Management to manage the Spring Data LDAP version. Declaration in `build.gradle`:

```groovy
plugins {
    id 'java'
    // Spring Boot and dependency management plugins (if used by the project).
}

ext.querydslVersion = '5.1.0' // Example; choose a version compatible with your stack.

dependencies {
    implementation 'org.springframework.data:spring-data-ldap'
    implementation "com.querydsl:querydsl-core:${querydslVersion}"

    annotationProcessor 'org.springframework.data:spring-data-ldap'
    annotationProcessor "com.querydsl:querydsl-apt:${querydslVersion}:jakarta"
}

tasks.withType(JavaCompile).configureEach {
    options.compilerArgs += [
        '-processor',
        'org.springframework.data.ldap.repository.support.LdapAnnotationProcessor'
    ]
}
```

**Line-by-line explanation:**

- `implementation 'org.springframework.data:spring-data-ldap'`: allows the application to use LDAP entities/repositories; the version should be managed by a BOM or specified explicitly.
- `implementation "com.querydsl:querydsl-core:..."`: provides `Predicate` and Querydsl expression types in main sources.
- `annotationProcessor 'org.springframework.data:spring-data-ldap'`: places `LdapAnnotationProcessor` on the dedicated annotation processor classpath.
- `annotationProcessor "com.querydsl:querydsl-apt:...:jakarta"`: provides the Q-class generation component; the `jakarta` classifier matches the Querydsl 5 configuration example in Spring docs, though the exact version/classifier should be verified against your actual dependency ecosystem.
- `-processor ...LdapAnnotationProcessor`: explicitly specifies the processor to run, avoiding reliance on auto-discovery.

If the project also uses Lombok, MapStruct, or other processors, passing `-processor` with **only one processor** can prevent the other processors from running. Configure the processor list appropriately for the whole project or use a configuration supported by your build tool; avoid accidentally disabling other processors.

Run the project's build command:

```bash
./gradlew clean compileJava
```

After a successful build, generated sources typically appear under:

```text
build/generated/sources/annotationProcessor/java/main/
└── com/example/directory/
    └── QDirectoryPerson.java
```

The Gradle Java plugin normally wires the generated sources directory into the `compileJava` task automatically. Your IDE may need a Gradle project sync or to mark this directory as a generated source root for code completion.

## 6. Configuring Maven: Activating the Processor at Compile Time

With Maven, you can declare dependencies and the processor name in `maven-compiler-plugin`. The snippet below shows **the sections to merge into a `pom.xml` using an appropriate BOM** (choose a Querydsl version compatible with your stack rather than blindly pinning the illustrative version):

```xml
<properties>
    <querydsl.version>5.1.0</querydsl.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-ldap</artifactId>
    </dependency>
    <dependency>
        <groupId>com.querydsl</groupId>
        <artifactId>querydsl-core</artifactId>
        <version>${querydsl.version}</version>
    </dependency>
    <dependency>
        <groupId>com.querydsl</groupId>
        <artifactId>querydsl-apt</artifactId>
        <version>${querydsl.version}</version>
        <classifier>jakarta</classifier>
        <scope>provided</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <configuration>
                <annotationProcessors>
                    <annotationProcessor>
                        org.springframework.data.ldap.repository.support.LdapAnnotationProcessor
                    </annotationProcessor>
                </annotationProcessors>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Explanation: `querydsl-apt` is present at compile time, and `spring-data-ldap` contains the processor invoked explicitly by name. If you configure `annotationProcessorPaths` separately, make sure **both `spring-data-ldap` and Querydsl APT along with required dependencies** are on the processor path; if either is missing, processor initialization will fail.

In newer Maven versions or projects using different JDKs, processor path configuration and activation mechanisms may differ. Base your setup on your actual compiler plugin configuration and prioritize the official documentation for the version in use. You can run:

```bash
./mvnw clean compile
```

The default generated source location is typically:

```text
target/generated-sources/annotations/com/example/directory/QDirectoryPerson.java
```

Some projects customize this path in the compiler plugin; the exact location may therefore vary. `QDirectoryPerson.java` must appear during compilation and be recognized by the IDE as generated source.

## 7. Inspecting the Output: What Is Inside `QDirectoryPerson`?

When the processor runs, Querydsl generates a source class in the **same package** as the entity (unless the project has custom generation settings). By convention, the class name is `Q` + entity name:

```text
com.example.directory.DirectoryPerson
           ↓ annotation processing
com.example.directory.QDirectoryPerson
```

Code **illustrating the API shape** of the generated class:

```java
// Illustration only; do not manually create or edit generated source files.
public class QDirectoryPerson extends EntityPathBase<DirectoryPerson> {
    public static final QDirectoryPerson directoryPerson =
            new QDirectoryPerson("directoryPerson");

    public final StringPath uid = createString("uid");
    public final StringPath commonName = createString("commonName");
    public final StringPath surname = createString("surname");

    // Additional members generated by Querydsl depending on version/metadata.
}
```

The key points to notice are **`StringPath` for string attributes** and expression methods such as `eq` and `startsWith`. Actual generated code contains constructors, imports, and additional metadata; the example above is not an exact drop-in replacement for processor output.

**Do not confuse path names with LDAP attribute names:** in Java you use `QDirectoryPerson.directoryPerson.commonName`, because that is the Java property. ODM metadata maps that property to the LDAP attribute `cn` when the query executes. If you change `@Attribute(name = "cn")` to another mapping, you must consider its impact on the schema and runtime results, even though the `commonName` path still exists.

## 8. Using Q Classes in a Repository

Create a repository for the entity in a Java file:

```java
package com.example.directory;

import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.data.querydsl.QuerydslPredicateExecutor;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson>,
                QuerydslPredicateExecutor<DirectoryPerson> {
}
```

Query example:

```java
package com.example.directory;

import com.querydsl.core.types.Predicate;
import org.springframework.stereotype.Service;

@Service
public class DirectoryPersonSearch {
    private final DirectoryPersonRepository repository;

    public DirectoryPersonSearch(DirectoryPersonRepository repository) {
        this.repository = repository;
    }

    public Iterable<DirectoryPerson> findByUidAndSurname(
            String uid, String surname) {

        QDirectoryPerson person = QDirectoryPerson.directoryPerson;

        Predicate predicate = person.uid.eq(uid)
                .and(person.surname.eq(surname));

        return repository.findAll(predicate);
    }
}
```

The `person.uid`/`person.surname` paths and the `Predicate` type are checked by the Java compiler. The repository translates supported conditions into an LDAP query/filter and searches entries according to the `@Entry` and `ContextSource` configuration. There are no SQL tables, `JOIN`s, or Hibernate involved in this workflow.

For dynamic filters, you can combine expressions via `BooleanExpression` in a type-safe manner using only valid properties. The presence of Querydsl operators in the Java API **does not mean** all of them are supported by the LDAP translator; you must verify against your module and version. LDAP has its own matching rules and paging/sorting capabilities, unlike JPA.

> Note on limitations: some general Spring Data documentation lists `findAll(Predicate, Pageable)` and `Sort` overloads. Spring LDAP documentation states that **paging and sorting are not supported at the LDAP repository level** due to module constraints. Do not assume every `QuerydslPredicateExecutor` overload works as in JPA; check your actual Spring Data LDAP version before designing paging/sorting APIs.

## 9. Why Was `QDirectoryPerson` Not Generated?

| Symptom | Possible cause | How to check/fix |
| --- | --- | --- |
| `QDirectoryPerson.java` missing after compile | APT not enabled or `LdapAnnotationProcessor` misconfigured. | Check Gradle `annotationProcessor`/Maven compiler plugin and the full processor name. |
| `cannot find symbol: QDirectoryPerson` | Processor did not run, generated sources not compiled, or class renamed. | Rebuild and check generated sources path and package/entity. |
| `ClassNotFoundException: ...LdapAnnotationProcessor` | `spring-data-ldap` missing from processor path. | Add the Spring Data LDAP artifact to the processor path and align versions. |
| `NoClassDefFoundError: com/querydsl/apt/...` | Processor cannot load Querydsl APT or related dependencies. | Provide a compatible `querydsl-apt` on the processor path. |
| `jakarta...`/`javax...` class errors | Mixed classifiers, Querydsl versions, and incompatible dependencies. | Choose a consistent dependency/processor set; distinguish Jakarta annotations from JNDI's `javax.naming.Name`. |
| Q class still has old fields after entity changed | Stale generated output remains in build folder or IDE index not refreshed. | Clean generated output with `clean`, recompile, and refresh Gradle/Maven in the IDE. |
| `QDirectoryPerson` exists, yet query returns no results | Wrong base DN, LDAP schema, mapped attribute name, or test data; not necessarily an APT issue. | Directly verify entries, `objectClass`, `@Attribute(name=...)`, and access permissions. |
| Lombok/MapStruct stops working after enabling processor | Specifying only `-processor` disables other processors. | Configure a processor list suitable for the entire project. |

A simple verification checklist:

1. **Input:** the entity has `@Entry` and resides in the source set being compiled.
2. **Processor:** the compiler receives `LdapAnnotationProcessor` and a complete APT classpath.
3. **Output:** `QDirectoryPerson.java` appears in the expected package.
4. **Compiler/IDE:** application source recognizes the Q class and generated properties.
5. **Runtime:** repository executes queries against a test directory with proper base, schema, permissions, and data.

When triaging, **do not manually edit the Q file to bypass compile errors**. That file will be overwritten on the next build; fix the entity or code-generation configuration instead.

## 10. Testing Q Classes and LDAP Queries

Verifying that a Q class exists does not require a running directory. However, verifying actual results of `repository.findAll(predicate)` **does** require a test directory and fixture data.

A simple compile-time unit test shows how the generated API is used:

```java
import static org.junit.jupiter.api.Assertions.assertNotNull;
import org.junit.jupiter.api.Test;

class GeneratedQueryTypeTest {
    @Test
    void exposesExpectedPaths() {
        QDirectoryPerson person = QDirectoryPerson.directoryPerson;

        assertNotNull(person.uid);
        assertNotNull(person.commonName);
        assertNotNull(person.surname);
    }
}
```

This test only compiles once the Q class has been generated and wired into compilation; it **does not replace** querying against a server. In integration tests, you should:

- Create valid `inetOrgPerson` fixtures under `ou=people` (for example Alice and Bob with distinct `uid` values).
- Execute `uid.eq("alice")` and assert the exact expected entry/attributes are returned.
- Execute a combined predicate `surname.eq("Nguyen")` and compare with an equivalent `LdapTemplate` query if cross-checking.
- Verify that `commonName` actually maps to `cn` in the directory.
- Test the zero-result case; do not assume every filter value exists.
- Use a dedicated test directory, secure connections, and a least-privilege account; never run writes/deletes against production data.

Code generation and querying can fail **independently**: having `QDirectoryPerson` does not guarantee directory read permissions, and a successful query does not prove the build always regenerates Q classes when entities change.

## 11. Common Misconceptions

**"Querydsl reads the schema from LDAP and generates the entity."** Incorrect. `LdapAnnotationProcessor` reads Java metadata from `@Entry` and ODM annotations at compile time. The directory schema is a server constraint that must be verified in integration tests.

**"Adding `querydsl-core` immediately produces Q classes."** Not enough. `querydsl-core` is the expression library; code generation requires Querydsl APT, `LdapAnnotationProcessor`, and annotation processing configuration.

**"You must use `@QueryEntity` or `JPAAnnotationProcessor`."** That approach belongs to other Querydsl contexts. When working with Spring Data LDAP and `@Entry`, configure `LdapAnnotationProcessor` specifically for LDAP ODM.

**"Q classes store LDAP user data."** No. `QDirectoryPerson` is a **path descriptor** for properties used to build predicates; it does not hold entries returned from the server.

**"Type safety means completely safe queries."** No. Predicates still must be constructed only from allowed attributes, restrict the search branch, and respect authorization/ACLs. Never let users arbitrarily dictate the entire predicate or search DN simply because properties are Java-typed.

## 12. Practice Exercises

**Exercise 1.** The Java class `DirectoryPerson` has `@Attribute(name = "cn") private String commonName;`. After Q generation, should you access `person.commonName` or `person.cn`? Why?

**Answer:** Use `person.commonName` because the Q class takes property names from the Java entity. `@Attribute(name = "cn")` defines the mapping to the LDAP attribute when querying/ODM operates.

**Exercise 2.** After running `./gradlew compileJava`, `QDirectoryPerson.java` is nowhere to be found even though the entity has `@Entry`. List three things to check before modifying source code.

**Answer:** Check (1) that `annotationProcessor` includes `spring-data-ldap` and a compatible `querydsl-apt`, (2) that the compiler is configured to run `org.springframework.data.ldap.repository.support.LdapAnnotationProcessor`, and (3) that the source set and generated sources directory are correct and the compiler reports no errors during code generation.

**Exercise 3.** Why is directly editing `QDirectoryPerson.java` to add `StringPath department` not the right way to add a field?

**Answer:** The Q class is regenerated output and will be overwritten. Add the Java field and appropriate ODM metadata to `DirectoryPerson`, then rerun annotation processing.

**Exercise 4.** A repository already extends `LdapRepository<DirectoryPerson>`. To call `findAll(predicate)` with Querydsl as in the example, what else is needed?

**Answer:** The repository must extend `QuerydslPredicateExecutor<DirectoryPerson>`, the application needs Querydsl at runtime, and `QDirectoryPerson` must be generated and compiled successfully. Additionally, your Spring Data LDAP version must support the intended predicate operation.

**Exercise 5.** `QDirectoryPerson` was generated, yet searching with `surname.eq("Nguyen")` always returns an empty list. What should you investigate?

**Answer:** Check the fixture entries, `@Attribute(name = "sn")`, `@Entry(base = ...)`/`spring.ldap.base`, `objectClass`, matching rules, and read permissions. Do not rush to blame the annotation processor since the Q code was already generated successfully.

## 13. Key Takeaways

- `LdapAnnotationProcessor` is the annotation processor **for Spring Data LDAP ODM**, generating Querydsl `Q...` classes from entities annotated with `@Entry`.
- Q code is generated **at compile time**; it does not read schemas or entries from the directory and is not a runtime data object.
- Configuration requires `querydsl-core` for code using Querydsl, `querydsl-apt` and `spring-data-ldap` on the processor path, and the full processor name.
- Q classes use **Java property names** such as `commonName`; `@Attribute(name = "cn")` metadata maps them to LDAP attributes.
- Repositories can extend `QuerydslPredicateExecutor` to execute predicates; keep LDAP limitations, access permissions, and version compatibility in mind.
- If a Q class is missing or erroneous, fix **the entity and build configuration**, rerun generation, and only then test results against a directory.

## References

- Spring Data LDAP — [Setting up Annotation Processing](https://docs.spring.io/spring-data/ldap/reference/repositories/core-extensions.html#repositories.querydsl) and the `Setting up Annotation Processing` section in [Spring Data Extensions](https://docs.spring.io/spring-data/ldap/reference/repositories/core-extensions.html).
- Spring Data LDAP — [Querydsl Support](https://docs.spring.io/spring-data/ldap/reference/ldap/querydsl.html).
- Spring Data LDAP API — [LdapAnnotationProcessor](https://docs.spring.io/spring-data/ldap/docs/current/api/org/springframework/data/ldap/repository/support/LdapAnnotationProcessor.html).
- Spring LDAP — [Repositories and LDAP paging/sorting limitations](https://docs.spring.io/spring-ldap/reference/repositories.html).
