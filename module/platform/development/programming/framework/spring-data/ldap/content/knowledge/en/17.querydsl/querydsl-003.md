# Organizing Annotation Processing in the Build

> **Chapter:** Querydsl  
> **Module:** SPRING_DATA_LDAP — accessing an LDAP directory service with Spring Data LDAP, mapping hierarchical entries via object-directory mapping (ODM), and operating with `LdapRepository` or `LdapTemplate`.

**Annotation processing** is the step that runs an annotation processor during Java compilation to generate additional source code. When integrating Querydsl with Spring Data LDAP, this step generates **Q-type** classes from entities annotated with `@Entry`. Thanks to Q-types, applications can write compile-time type-checked query conditions instead of relying solely on string field names.

For example, given a Java class `DirectoryPerson` with a `uid` field, the annotation processor can generate `QDirectoryPerson`; the application then uses expressions like `QDirectoryPerson.directoryPerson.uid.eq("lan")`. If a developer renames `uid` to another field without updating the query, the compiler can catch the mismatch.

Crucially, **Spring Data LDAP has its own processor**: `org.springframework.data.ldap.repository.support.LdapAnnotationProcessor`. Do not use the JPA processor `JPAAnnotationProcessor` expecting it to recognize LDAP's `@Entry`. This lesson explains how to organize dependencies and annotation processing for **Gradle, Maven, IDEs, CI/CD, and multi-module projects**, and how to inspect the generated artifacts.

## 1. What Problem Does the Annotation Processor Solve?

Without Querydsl, an LDAP repository typically searches via derived method names or filters:

~~~java
public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findByUid(String uid);
}
~~~

This works well for simple conditions, but when users select varying combinations of criteria on a search form, the number of method combinations can grow rapidly. Querydsl lets you assemble a `Predicate` incrementally using Java properties already present in the Q-type.

| Component | Responsibility | When it runs |
|---|---|---|
| `@Entry`, `@Attribute`, `@Id` | Describe how a Java entity maps to an LDAP entry | Declared in source code, used at compile time and runtime |
| `LdapAnnotationProcessor` | Find ODM entities and generate `Q...` Java code | **Compile time** |
| `querydsl-apt` | Querydsl APT infrastructure library | **Compile time** |
| `querydsl-core` | Provides `Predicate`, `StringPath`, and Querydsl expression types | Compile time and query runtime |
| `QDirectoryPerson` | Generated Java query model | Compiled by the compiler alongside the application |
| `QuerydslPredicateExecutor` | Integrates predicates into Spring Data repositories | **Runtime** |
| Directory server | Executes LDAP searches according to schema, base DN, and ACLs | **Runtime** |

Annotation processing **does not connect to LDAP** and **does not update schemas**. It analyzes Java entities already in source code and generates code for the compiler. The LDAP server receives requests only when the application actually executes a query.

## 2. From @Entry to Q-Type: The Build Flow

A simplified pipeline:

~~~mermaid
flowchart TD
    A["Java Entity annotated with @Entry"] --> B["Gradle compileJava / Maven compile"]
    B --> C["javac invokes LdapAnnotationProcessor"]
    C --> D["Querydsl APT generates QDirectoryPerson.java"]
    D --> E["javac compiles entity, Q-type, and consuming code"]
    E --> F["Application can build Querydsl Predicates"]
    F --> G["LdapRepository / QuerydslPredicateExecutor performs LDAP search"]
~~~

Step by step:

1. The compiler reads sources containing `@Entry`, `@Id`, and `@Attribute`.
2. `LdapAnnotationProcessor` recognizes the ODM entities.
3. Querydsl infrastructure creates typed query attributes, such as `StringPath` for string fields.
4. Generated sources are placed in a directory managed by the build system.
5. The compiler compiles the Q-class so application code can reference `QDirectoryPerson`.
6. At runtime, Spring Data LDAP translates the Querydsl predicate into a search condition suitable for the directory.

**Key distinction:** Q-classes are generated from **Java entities**, not by directly reading the LDAP schema or connecting to the directory. If the Java mapping disagrees with the server schema, the build can still succeed while queries or CRUD operations are rejected by the server.

## 3. ODM Entities as Input for the Processor

Example employee-management entity:

~~~java
package org.example.directory;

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

    // Matching getters/setters for ODM mapping.
}
~~~

When the processor runs, a class normally appears in the same package named:

~~~text
org.example.directory.QDirectoryPerson
~~~

Illustration of usage after generation:

~~~java
QDirectoryPerson person = QDirectoryPerson.directoryPerson;

Predicate criteria = person.uid.eq("lan")
        .and(person.commonName.startsWithIgnoreCase("Tran"));
~~~

In complete code, `Predicate` can be imported from `com.querydsl.core.types.Predicate`. The exact fields and methods in the Q-type depend on property types and Querydsl version; the example above assumes the processor recognizes `uid` and `commonName` as string properties.

Do not manually write or edit `QDirectoryPerson.java` as business source code: every time Java mappings change, the Q-type must be regenerated from the updated model.

## 4. Choosing the Right Annotation Processor and Libraries

Spring Data LDAP supports Querydsl through these primary components:

- `LdapAnnotationProcessor`: generates Q-types for entries annotated with ODM annotations.
- `QuerydslPredicateExecutor<T>`: extends `LdapRepository<T>` to accept `Predicate`.
- Querydsl-based LDAP query infrastructure: translates predicates into supported LDAP searches.

**Processor class name to specify explicitly:**

~~~text
org.springframework.data.ldap.repository.support.LdapAnnotationProcessor
~~~

This differs from Querydsl's JPA processor:

~~~text
com.querydsl.apt.jpa.JPAAnnotationProcessor
~~~

Both belong to Querydsl, but their input annotations differ: LDAP uses `org.springframework.ldap.odm.annotations.Entry`, whereas JPA uses `@Entity`. Enabling the wrong processor can result in a build that succeeds without generating Q-classes for LDAP entities.

### Notes on Versions and Namespaces

A project may use Querydsl under the `com.querydsl` coordinates or the OpenFeign fork `io.github.openfeign.querydsl`. Spring Data supports the fork depending on the compatibility of the version in use; **do not arbitrarily mix both artifact groups in the same build**.

The Maven/Gradle examples below use the **Querydsl 5.x family with `com.querydsl`** and a Spring Data LDAP version that supports `LdapAnnotationProcessor`. `5.1.0` is an illustrative Querydsl version; your Spring Data LDAP version must match your project's BOM or dependency management. If choosing a different version, verify processor names, dependencies, and APIs in the corresponding official documentation.

Regarding `javax` and `jakarta`: JNDI's `javax.naming.Name` **remains a valid Java package name** in LDAP applications. Do not change it to `jakarta.naming.Name`. The `jakarta` classifier on certain Querydsl artifacts refers to a Querydsl packaging variant; it does **not** turn ODM `@Entry` into JPA `@Entity`.

## 5. Gradle: Placing the Processor on the annotationProcessor Classpath

For Gradle projects using Java and Spring Boot, declare dependencies used at **runtime** and dependencies used only during **annotation processing** in separate configurations.

Example configuration snippet to add to `build.gradle` in a project that already applies the Java plugin and Spring Boot dependency management:

~~~groovy
def querydslVersion = '5.1.0'

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-ldap'
    implementation "com.querydsl:querydsl-core:$querydslVersion"

    annotationProcessor 'org.springframework.data:spring-data-ldap'
    annotationProcessor "com.querydsl:querydsl-apt:$querydslVersion:jakarta"
}

tasks.named('compileJava', JavaCompile) {
    options.compilerArgs += [
        '-processor',
        'org.springframework.data.ldap.repository.support.LdapAnnotationProcessor'
    ]
}
~~~

Line-by-line explanation:

| Configuration | Role |
|---|---|
| `implementation spring-boot-starter-data-ldap` | Provides Spring LDAP and Spring Data LDAP to the application |
| `implementation querydsl-core` | Querydsl types used by Q-classes and predicates in code |
| `annotationProcessor spring-data-ldap` | Places `LdapAnnotationProcessor` on the processor path |
| `annotationProcessor querydsl-apt` | Places Querydsl APT base classes on the processor path |
| `-processor LdapAnnotationProcessor` | Instructs `javac` to run the **exact** LDAP processor |

Do not place `querydsl-apt` in `runtimeOnly` expecting the build to generate Q-types. Conversely, putting all annotation processors onto the runtime classpath is unnecessary for the compiled application.

**Note on other processors:** the `-processor` flag specifies the list of processors to execute. If the project also uses Lombok, MapStruct, or other processors, coordinate the configuration so they are not inadvertently disabled. Do not configure two independent mechanisms to run `LdapAnnotationProcessor` in the same compile task, as they may attempt to generate duplicate Q-files.

### Gradle's Generated Sources Directory

Under standard Java plugin configuration, main source set output resides near:

~~~text
build/
└── generated/
    └── sources/
        └── annotationProcessor/
            └── java/
                └── main/
                    └── org/example/directory/
                        └── QDirectoryPerson.java
~~~

Gradle's `JavaCompile` automatically feeds generated sources into the compilation stream; there is no need to copy generated files into `src/main/java`. The path can differ if a project overrides `options.annotationProcessorGeneratedSourcesDirectory` or uses a custom plugin.

To test Q-type generation from scratch, an example command at the Gradle project root is:

~~~bash
./gradlew clean compileJava
~~~

On Windows, use `gradlew.bat clean compileJava`. This command is an illustration for learners working on real projects; **this article does not execute a build here**.

## 6. Maven: Configuring the Processor in maven-compiler-plugin

Maven can also generate Q-types during the `compile` phase. An explicit configuration should specify both the **processor class** and the **processor path**. Below is an example using `maven-compiler-plugin` in a Spring Boot project with dependency management:

~~~xml
<properties>
    <querydsl.version>5.1.0</querydsl.version>
    <!-- Must match the version managed by your project's Spring Boot/BOM. -->
    <ldap.processor.version>4.1.2</ldap.processor.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-ldap</artifactId>
    </dependency>
    <dependency>
        <groupId>com.querydsl</groupId>
        <artifactId>querydsl-core</artifactId>
        <version>${querydsl.version}</version>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <configuration>
                <proc>full</proc>
                <annotationProcessorPaths>
                    <path>
                        <groupId>org.springframework.data</groupId>
                        <artifactId>spring-data-ldap</artifactId>
                        <version>${ldap.processor.version}</version>
                    </path>
                    <path>
                        <groupId>com.querydsl</groupId>
                        <artifactId>querydsl-apt</artifactId>
                        <version>${querydsl.version}</version>
                        <classifier>jakarta</classifier>
                    </path>
                </annotationProcessorPaths>
                <annotationProcessors>
                    <annotationProcessor>
                        org.springframework.data.ldap.repository.support.LdapAnnotationProcessor
                    </annotationProcessor>
                </annotationProcessors>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

In this example, `ldap.processor.version=4.1.2` is an **illustrative value**, not a mandate to upgrade. Set it **to match the exact Spring Data LDAP version your project uses at compile/runtime**. If your current Spring Boot BOM manages a different version, adjust `ldap.processor.version` accordingly or manage versions via your project's dependency management setup.

You also need a `maven-compiler-plugin` version that supports these configuration elements; projects inheriting from Spring Boot parent usually have this plugin version managed, whereas projects without it should declare an appropriate plugin version. `<proc>full</proc>` requests both compilation and annotation processing and makes intent explicit on newer JDKs where automatic processor discovery has changed.

**Purpose of `annotationProcessorPaths`:** isolates code-generation tools on the processor classpath, helping avoid leaking unnecessary APT dependencies into runtime. `annotationProcessors` identifies the specific LDAP processor class name. If your project uses other processors, add them properly to the configuration and handle compatibility for each.

### Inspecting Maven's Generated Sources

Recompile from a clean state:

~~~bash
mvn clean compile
~~~

With standard `maven-compiler-plugin` settings, generated source files appear under:

~~~text
target/
└── generated-sources/
    └── annotations/
        └── org/example/directory/
            └── QDirectoryPerson.java
~~~

Afterward, `QDirectoryPerson.class` appears in the corresponding compiled classes output. If generated sources exist yet compilation reports `cannot find symbol QDirectoryPerson`, check packages, IDE source roots, and compiler configuration. Maven CLI may succeed while the IDE has not yet marked generated sources as build-generated code.

## 7. Single Compilation Pass or a Separate Processor Step?

Two common setups:

| Approach | Description | When suitable |
|---|---|---|
| **APT inside compileJava/compile** | `javac` runs the processor during compilation and picks up generated sources | Standard Java projects with few modules |
| **Dedicated code-gen task** | A separate task generates Q-types, then the compile step consumes its output | Projects with complex multi-step code generation or custom orchestration |

With Spring Data LDAP, running **APT inside the compile step** is usually simpler. The build task already has all dependencies and compilation inputs, and the build tool tracks generated sources within the compiler lifecycle.

If the project already uses a dedicated APT plugin or task, ensure **each Q-type is owned by only one code-generation pipeline**. Running the processor once in a generation task and again in `compileJava` writing to the same output can cause `Attempt to recreate a file for type ...` errors or inconsistent generated copies.

Therefore, before adding a new APT plugin, check whether Gradle/Maven already runs `LdapAnnotationProcessor` via the compiler task.

## 8. Using Q-Types with a Spring Data LDAP Repository

Once the Q-class is generated and compiled, the repository can accept Querydsl predicates:

~~~java
package org.example.directory;

import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.data.querydsl.QuerydslPredicateExecutor;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson>,
                QuerydslPredicateExecutor<DirectoryPerson> {
}
~~~

Invoking from a service:

~~~java
package org.example.directory;

import com.querydsl.core.types.Predicate;

public class DirectoryPersonSearch {

    private final DirectoryPersonRepository repository;

    public DirectoryPersonSearch(
            DirectoryPersonRepository repository) {
        this.repository = repository;
    }

    public Iterable<DirectoryPerson> byUid(String uid) {
        QDirectoryPerson person = QDirectoryPerson.directoryPerson;

        Predicate predicate = person.uid.eq(uid);
        return repository.findAll(predicate);
    }
}
~~~

This example uses the Q-type corresponding to `DirectoryPerson` and the `findAll(Predicate)` method of the Querydsl repository. Actual deployment requires compatible dependencies/versions and a configured LDAP directory.

**Querydsl is not a new database:** `QDirectoryPerson` is solely a model for constructing Java expressions. When the repository executes a predicate, Spring Data LDAP still builds a query against the directory, applying base DN, objectClass, search scope, and the limits supported by the LDAP server.

Because LDAP differs from SQL, do not assume every Querydsl operation, sort, page, or JPA join has a direct equivalent in LDAP. Some repository sorting/paging operations may not be supported as in relational databases; consult documentation and test against your actual Spring LDAP/server version.

## 9. Where Do Generated Sources Live, and Should They Be Committed?

Normally `Q...java` files are **reproducible build outputs**, so they can stay outside version control. The canonical source of truth remains the `@Entry` entity.

Example directory layout:

~~~text
project/
├── src/
│   ├── main/
│   │   └── java/org/example/directory/DirectoryPerson.java
│   └── test/
│       └── java/org/example/directory/DirectoryPersonSearchTest.java
├── build.gradle              # Or pom.xml
└── build/                    # Or target/: generated output
    └── generated/...
~~~

Advantages of keeping Q-classes in build output:

- Avoids maintaining two sources of truth: Java entities and manually committed Q-sources.
- When fields change, generated sources are automatically regenerated from current source code.
- CI builds from a clean checkout, proving no reliance on leftover generated files on a developer's machine.

If an organization **intentionally** commits generated sources, it must enforce automated updating and verification. Never both commit `QDirectoryPerson.java` into `src/main/java` and run the processor to output the same class in build output, as the compiler may fail with duplicate types.

`.gitignore` typically already ignores `build/` or `target/`; this lesson does not require modifying it. Rely on the generated sources path provided by the build tool rather than hardcoding one path across all projects.

## 10. Ensuring the IDE Understands Generated Sources

A common issue: `./gradlew compileJava` or `mvn compile` succeeds, yet the IDE highlights `QDirectoryPerson` in red because it does not recognize the generated sources directory.

Verification workflow:

1. Confirm that a CLI build from a clean checkout generates `QDirectoryPerson.java`.
2. In IntelliJ IDEA/Eclipse/other IDEs, enable annotation processing or delegate builds to Gradle/Maven using the IDE's supported integration.
3. Reload the project from Gradle/Maven; verify the IDE marks `build/generated/sources/annotationProcessor/java/main` or `target/generated-sources/annotations` as generated sources.
4. Ensure both compiler and IDE use a **compatible JDK** for your Spring Data LDAP/Querydsl version.
5. If Q-classes still fail, inspect compiler logs and processor paths before clearing caches. Never copy Q-files into `src/main/java` to mask a broken APT setup.

**Verification principle:** a `clean compile` result on CLI/CI is the standard for proving a reproducible build; the IDE is merely an editing environment. A Q-class that only exists in an IDE cache and cannot be generated in CI indicates an incomplete build configuration.

## 11. Managing Annotation Processing in Multi-Module Projects

Consider a system:

~~~text
directory-model/      # LDAP entities annotated with @Entry
directory-service/    # Repositories, services building Querydsl predicates
directory-web/        # REST controllers
~~~

The sensible place to generate `QDirectoryPerson` is usually **the module owning the entity**, i.e., `directory-model`. This module owns `@Entry`, knows its fields, and runs APT; the service module depends on its output.

Dependency diagram:

~~~mermaid
flowchart LR
    M["directory-model<br/>@Entry + LdapAnnotationProcessor"]
    Q["QDirectoryPerson.class<br/>packaged alongside model"]
    S["directory-service<br/>Repository + Predicate"]
    W["directory-web<br/>HTTP API"]
    M --> Q
    Q --> S
    S --> W
~~~

With Gradle's `java-library`, if Q-classes appear in public API signatures or are used directly by another module, ensure consuming modules receive `querydsl-core` on their compile classpath, for example via `api("com.querydsl:querydsl-core:...")` or an explicit dependency. With Maven, module dependencies must reflect this requirement as well.

**Avoid these mistakes:**

- Service module depends on entity sources without depending on the artifact containing compiled Q-classes.
- Configuring APT only in the web module even though `@Entry` lives in the model module.
- Running two processors on the same entity in two modules, producing identically named Q-classes with mismatched versions.
- Model module generates Q-classes, yet packaging/publishing omits the compiled classes.
- Modules selecting different Querydsl versions, causing `NoSuchMethodError` or `ClassNotFoundException` at runtime.

If test sources define separate `@Entry` entities exclusively for testing, you may need the processor on Gradle's `testAnnotationProcessor` or Maven's corresponding test compilation config. Do not apply APT to test sources without a clear use case.

## 12. CI/CD: Verifying the Build Regenerates Q-Classes

A reliable pipeline never depends on leftover Q-files from an earlier run.

~~~mermaid
flowchart TD
    A["Clean repository checkout"] --> B["Resolve version-managed dependencies"]
    B --> C["Compile + run LdapAnnotationProcessor"]
    C --> D{"Q-type generated and compiled?"}
    D -->|No| E["Fail build; inspect processor path and configuration"]
    D -->|Yes| F["Run unit tests"]
    F --> G["Integration test against isolated test LDAP"]
    G --> H["Package application artifact"]
~~~

CLI commands you can use:

~~~bash
# Gradle
./gradlew clean compileJava test

# Maven
mvn clean verify
~~~

A simple CI check verifies that required classes compiled and service code references the Q-type. Checking merely for the existence of a generated sources directory is **not enough** to prove runtime predicates execute properly.

Core principles:

- **Pin dependency versions**, favoring BOMs/dependency locking to prevent unintended Querydsl version drift.
- **Run compilation from a clean checkout** to catch stale generated file dependencies.
- **Do not treat APT as an LDAP test step:** APT needs neither server addresses nor passwords, so never expose production secrets to the Q-class generation step.
- **Integration tests must use an isolated directory:** verify schemas, base DNs, ACLs, mappings, and runtime query results.
- **Monitor JDK changes:** JDK 23 and later no longer run classpath-present processors automatically in the same way some earlier environments did. Explicit processor configuration prevents builds that "succeed" without generating Q-classes.
- **Review build caches/incremental compilation:** entity or annotation changes must trigger Q-class regeneration when needed. Periodic or CI `clean compile` builds catch stale-output bugs.

## 13. Common Errors When Q-Classes Fail to Generate

| Symptom | Possible cause | Resolution |
|---|---|---|
| `cannot find symbol: QDirectoryPerson` | Processor did not run or output is not on the source path | Check processor name, `annotationProcessor` path, and compiler log |
| No files appear in generated sources | Wrongly used `JPAAnnotationProcessor` or APT not enabled | Select `LdapAnnotationProcessor` and verify `@Entry` on entity |
| `ClassNotFoundException: LdapAnnotationProcessor` | `spring-data-ldap` missing from processor path | Add dependency to APT path and align versions |
| `NoClassDefFoundError` related to Querydsl APT | Missing or incompatible Querydsl APT/core | Align Querydsl versions and inspect dependency tree |
| `Attempt to recreate a file for type Q...` | Two processors/lifecycles generating the same Q-class, or a hand-written Q file exists | Keep a single generation pipeline and remove duplicate Q files |
| CLI build succeeds but IDE shows red Q-class | IDE does not recognize generated sources or project needs re-import | Reload project from Gradle/Maven and enable APT |
| Q-class has outdated fields | Stale incremental build/cache or entity not recompiled | Run a clean recompile and check current package/entity |
| Q-class is in the wrong package | Entity package changed while callers still use old imports | Verify generated source package and update imports |
| Test compilation cannot find Q-type | Test entity is in `src/test/java` without test APT configured | Enable test annotation processing for the test source set |
| Runtime Querydsl API errors | Mixed artifacts or mismatched `com.querydsl`/fork versions | Inspect dependency graph and stick to one coordinate family |
| Query compiles, but LDAP returns wrong results | Base DN/filter/schema/ACL issues or unsupported LDAP feature | Run integration tests against an actual directory |

### Three-Layer Triage

**Layer 1 — Code generation:** does `QDirectoryPerson.java` exist after a clean compile? If not, inspect the processor path, processor name, `@Entry` annotation, and compiler log.

**Layer 2 — Compilation:** does the Q-class exist while Java reports errors? Check packages, `querydsl-core` version, source roots, and the consuming module's classpath.

**Layer 3 — Runtime:** does the build pass while LDAP queries fail? This is usually a query support, connection, base DN, schema, ACL, or data issue—not purely an APT issue.

## 14. Annotation Processing and LDAP Security

Although Q-types help build queries from Java properties, this mechanism does not replace LDAP security layers:

- **Q-types do not replace the LDAP schema.** The server still enforces `objectClass`, syntax, and MUST/MAY rules during CRUD operations.
- **Q-types do not enforce ACLs.** The repository operates under the `ContextSource` credentials; enforce least privilege on the directory server and business authorization in the application.
- **Q-types do not lock the search base.** Features must search only authorized OUs/tenants; test search scopes, DNs, and actual branches.
- **Q-types do not mean every Querydsl expression is supported.** Use only predicates properly executed by Spring Data LDAP and the server.
- **Type-safe expressions do not replace input validation.** User values must pass through appropriate query APIs; never manually concatenate raw LDAP filters or DNs from user input.
- **Connections must be protected:** LDAPS or StartTLS with certificate verification, least-privilege service accounts, and credentials retrieved from a secret manager.

Builds never need LDAP secrets to generate Q-classes. If CI demands production credentials just to run annotation processing, review your setup for conflating **code generation** with **integration testing or runtime operations**.

## 15. Meaningful Tests for Build and LDAP Runtime

Distinguish two test categories:

| Category | What does it verify? | Requires LDAP server? |
|---|---|---|
| **Build/processor verification** | Q-class is generated from `@Entry`, compiles, imports cleanly | No |
| **Integration verification** | Predicate filters expected entries, respects base DN/ACLs, handles schema and errors | Yes, using an isolated test directory |

### Scenario A: Modifying an Entity

1. Compile the `DirectoryPerson` model and verify `QDirectoryPerson` exists.
2. Add `@Attribute(name = "mail") private String email;`.
3. Recompile via the build system and verify the Q-class now has a matching `email` field.
4. Write a predicate using `person.email.eq("lan@example.org")` and confirm the compiler validates the property.
5. Rename a Java field and recompile from clean; code referencing the old field must fail compilation, catching un-updated call sites.

### Scenario B: Running Real Queries

1. Spin up a test LDAP directory with `dc=example,dc=org` and `ou=people`.
2. Load valid `inetOrgPerson` entries containing `uid`, `cn`, and `sn`.
3. Invoke `repository.findAll(QDirectoryPerson.directoryPerson.uid.eq("lan"))`.
4. Confirm only entries within the expected base DN and scope are returned.
5. Test a `uid` containing special characters in test data; verify the framework passes query values safely without unexpected result expansion.
6. Use an account with restricted ACLs and verify entries outside its permissions cannot be read.
7. Re-test after changing ODM mappings or upgrading Spring Data LDAP/Querydsl versions.

These tests run in an isolated environment; never load test data or execute bulk modifications against a production directory.

## 16. Build Reviewer Checklist

Before merging changes using Querydsl with Spring Data LDAP, confirm:

- [ ] Source entities carry Spring LDAP ODM's `@Entry` and their packages are processed by the compiler.
- [ ] The processor is explicitly declared as `org.springframework.data.ldap.repository.support.LdapAnnotationProcessor`.
- [ ] `querydsl-core` is present for compile/runtime; `querydsl-apt` and `spring-data-ldap` are on the processor path.
- [ ] Querydsl, Spring Data LDAP, and Spring Boot/BOM versions are compatible; no mixing of forks.
- [ ] Only one Q-class generation pipeline exists, without both hand-committed Q files and generated files of the same name.
- [ ] `clean compile` from a clean checkout generates Q-types in the standard output path.
- [ ] IDEs recognize generated sources after re-importing the Gradle/Maven project.
- [ ] The module containing entities runs APT; consuming modules receive compiled Q-classes and dependencies.
- [ ] CI runs builds and tests appropriately without requiring production LDAP secrets during annotation processing.
- [ ] Integration tests verify predicates, search bases, schemas, ACLs, and directory server query limits.

## 17. Hands-On Exercise

**Scenario:** A Spring Boot project uses `SPRING_DATA_LDAP` to look up LDAP users via the Java entity `DirectoryPerson`. The team wants to search by `uid`, `cn`, and an optional `mail` field using Querydsl.

Carry out the following steps:

1. Create `DirectoryPerson` following the example and add `@Attribute(name = "mail")`.
2. Choose Maven or Gradle and add the dependencies along with the properly named LDAP processor.
3. Run `clean compile`; note the directory and filename of the generated `QDirectoryPerson.java`.
4. Open the Q-class to inspect the Querydsl fields generated for `uid`, `commonName`, and `email`.
5. Create a repository extending `LdapRepository<DirectoryPerson>` and `QuerydslPredicateExecutor<DirectoryPerson>`.
6. Write a service searching by `person.uid.eq(input)` and adding an additional condition when `mail` is provided.
7. Rename a Java field, recompile, and observe the Q-type change; update call sites using compiler errors.
8. Delete generated output and run the CLI build again to prove no reliance on IDE caches.
9. Run integration tests against an isolated LDAP server; verify queries stay within `ou=people` and respect ACLs.
10. Temporarily remove the `-processor` configuration or processor dependency, describe the resulting error, and then restore the configuration.

**Completion criteria:** Q-types are generated automatically, builds are reproducible on CLI and CI, services use type-checked predicates, and LDAP queries return accurate results on a test directory.

## 18. Summary and References

**In Spring Data LDAP, annotation processing is the build step that generates Q-classes from `@Entry`.** Place `LdapAnnotationProcessor` and Querydsl APT on the processor path, while `querydsl-core` supplies expressions used when compiling and running code. Let the build system manage generated sources, verify via clean compiles, and test against an isolated directory.

Do not confuse Q-type generation with schema creation, query execution, or LDAP security. Querydsl provides typed queries at the Java layer; Spring Data LDAP, `LdapRepository`, `LdapTemplate`, and the directory server still enforce base DN, objectClass, filters, ACLs, and connection security at runtime.

Official references:

- [Spring Data LDAP — Querydsl Support](https://docs.spring.io/spring-data/ldap/reference/ldap/querydsl.html): LDAP processor and predicate support.
- [Spring Data LDAP — Spring Data Extensions / Setting up Annotation Processing](https://docs.spring.io/spring-data/ldap/reference/repositories/core-extensions.html): Maven/Gradle configuration examples.
- [Spring Data LDAP — LdapAnnotationProcessor API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/support/LdapAnnotationProcessor.html): processor name and supported annotations.
- [Spring Data LDAP — Object-Directory Mapping](https://docs.spring.io/spring-data/ldap/reference/ldap/odm.html): `@Entry`, `@Id`, `@Attribute`.
- [Gradle User Manual — Annotation Processors](https://docs.gradle.org/current/userguide/java_plugin.html#sec:java_compile_avoidance): `annotationProcessor` dependencies and Java builds.
- [Maven Compiler Plugin — Annotation Processor Configuration](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html): `annotationProcessorPaths` and `annotationProcessors`.
- [OpenFeign Querydsl](https://github.com/OpenFeign/querydsl): a Querydsl development fork; verify compatibility with your Spring Data version.
