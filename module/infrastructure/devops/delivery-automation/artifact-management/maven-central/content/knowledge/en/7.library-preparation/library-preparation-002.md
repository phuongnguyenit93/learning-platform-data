# Distinguishing a Library JAR from a Nested Spring Boot Executable JAR

## 1. Why do two files both ending in .jar not work interchangeably?

In the JVM ecosystem, both Java libraries and Spring Boot applications can be packaged as **JAR** files. However, a library JAR normally places classes and resources at the root of the archive so the JVM, Maven, or Gradle can add it to the classpath. A **Spring Boot executable JAR** usually has a nested packaging layout: application classes reside in `BOOT-INF/classes`, while dependency JARs reside in `BOOT-INF/lib`.

Example:

~~~text
orders-api-1.0.0.jar       Library JAR for other projects to use
orders-service-1.0.0.jar   Executable JAR to launch the application
~~~

The `.jar` extension only tells you the file is an archive in JAR/ZIP format. **The filename and extension do not indicate whether it is a standard classpath library.** You must inspect the internal structure, manifest, packaging approach, and intended purpose.

This topic belongs to the **Library Preparation** chapter of the DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL module. When preparing a JVM library for publishing, the team must produce an artifact from which consuming projects' Maven/Gradle builds can resolve the right classes, resources, metadata, and dependencies. If a nested Spring Boot executable JAR is accidentally published as a dependency, users may download the file yet fail to see the classes they need on the compile/runtime classpath.

### Learning objectives

After this lesson, learners can:

1. Identify the layout of a standard library JAR and an executable JAR packaged by Spring Boot.
2. Explain the roles of `BOOT-INF/classes`, `BOOT-INF/lib`, and Spring Boot Loader.
3. Distinguish `Main-Class` from `Start-Class` in an executable JAR's manifest.
4. Configure Maven/Gradle to build the right artifacts for library modules and application modules.
5. Inspect archives before release to avoid mistakenly using an executable JAR as a library dependency.

## 2. What structure does a standard library JAR have?

A Java library JAR normally places compiled classes according to their packages directly under the root of the archive. For example, the `orders-api` library:

~~~text
orders-api-1.0.0.jar
├── META-INF/
│   └── MANIFEST.MF
├── com/
│   └── example/
│       └── orders/
│           ├── api/
│           │   └── OrderClient.class
│           └── model/
│               └── Order.class
└── META-INF/services/
    └── com.example.orders.spi.OrderProvider
~~~

This is an illustrative layout; `META-INF/services` only appears if the library uses the Java Service Provider Interface. Other packages and resources depend on the actual source code.

The key point is that class paths begin directly with `com/example/...`. When the JAR is on the classpath, the standard JVM classloader can locate classes by fully qualified names such as `com.example.orders.api.OrderClient`.

A library JAR typically has these characteristics:

- Contains the library's own classes and resources at the root level of the archive.
- Does not require a `main()` entry point for users to consume the API.
- May contain a basic manifest, service metadata, config resources, or build information.
- Typically **does not embed all dependency JARs** inside a single archive; dependencies are described in the POM or module metadata so Maven/Gradle resolves them separately.
- Can be declared as a dependency by a Java application, a Spring Boot application, or another library.

### Dependencies belong in metadata, not necessarily inside the JAR

Example POM of the library:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>orders-api</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <dependencies>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-api</artifactId>
            <version>2.0.16</version>
        </dependency>
    </dependencies>
</project>
~~~

The POM describes dependencies so Maven resolves the required libraries for consumers. Consequently, a library JAR can stay compact while applications using it still receive transitive dependencies per metadata.

## 3. How is a Spring Boot executable JAR nested?

Spring Boot can create an **executable archive** to run an application via `java -jar`. To bundle the application and dependencies into a single file, the archive typically has a structure like:

~~~text
orders-service-1.0.0.jar
├── META-INF/
│   └── MANIFEST.MF
├── org/springframework/boot/loader/
│   └── ... launcher classes
└── BOOT-INF/
    ├── classes/
    │   └── com/example/orders/OrdersApplication.class
    ├── lib/
    │   ├── spring-boot-*.jar
    │   ├── spring-context-*.jar
    │   └── orders-api-1.0.0.jar
    ├── classpath.idx
    └── layers.idx
~~~

This is a conceptual layout. Optional entries such as `classpath.idx` and `layers.idx` depend on the Spring Boot version and build configuration. Launcher class paths also change across Spring Boot generations; do not write scripts that hard-code a launcher class name without knowing the version.

Three regions to recognize:

- **Spring Boot Loader:** provides the launcher and classloader mechanism that understands nested archive layouts.
- **`BOOT-INF/classes`:** holds application classes and resources, not placed at the archive root like a standard library JAR.
- **`BOOT-INF/lib`:** holds nested dependency JARs so the application can bootstrap itself.

Thanks to the launcher, Spring Boot can locate application classes and dependencies inside the archive and start up. This is a convenient packaging format for distributing a standalone application without requiring users to assemble the entire classpath themselves.

## 4. Manifest: Main-Class and Start-Class

A Spring Boot executable JAR typically has a manifest with two important entries:

~~~text
Manifest-Version: 1.0
Main-Class: org.springframework.boot.loader.launch.JarLauncher
Start-Class: com.example.orders.OrdersApplication
~~~

The example above illustrates a launcher pattern in recent Spring Boot versions; the exact class name depends on the version. Meaning:

- **`Main-Class`** specifies the launcher class that the JVM invokes when executing `java -jar`.
- **`Start-Class`** specifies the application class containing the `main()` method that the launcher will start after setting up loading for nested classes and dependencies.

For a library JAR, the manifest may contain only the manifest version or other metadata; it is not required to have `Main-Class`. Conversely, having `Main-Class` alone does not automatically turn a JAR into a Spring Boot executable archive: the layout and dependency loading mechanism determine how the package operates.

## 5. Why is an executable JAR not a regular dependency JAR?

The standard Java classloader can find classes at package paths located at the archive root. For example, if a JAR contains:

~~~text
com/example/orders/api/OrderClient.class
~~~

then the class can be found when the JAR is on the classpath.

With a Spring Boot executable JAR, however, application classes live in:

~~~text
BOOT-INF/classes/com/example/orders/OrdersApplication.class
~~~

and dependencies live inside:

~~~text
BOOT-INF/lib/orders-api-1.0.0.jar
~~~

A regular classloader **does not automatically recurse into nested JARs** and does not treat `BOOT-INF/classes` as the classpath root of a normal library. Spring Boot Loader handles those locations specifically when running the executable archive.

Therefore:

- `java -jar orders-service-1.0.0.jar` can run properly thanks to Spring Boot Loader.
- Adding that same executable file as a regular Maven/Gradle dependency does not guarantee consumers can access `com.example.orders.OrdersApplication` or the APIs inside `BOOT-INF/lib`.
- Maven/Gradle successfully downloading the artifact only confirms the coordinates and repository resolved the file; it does not confirm the JAR layout is suitable for compiling as a library.

**An executable JAR can run fine yet still be unsuitable as a dependency on a standard classpath.**

## 6. Comparing the two artifact types

| Criterion | Library JAR | Spring Boot executable JAR |
| --- | --- | --- |
| Purpose | Provide APIs, classes, and resources for other projects | Run a complete application |
| Application/library classes | At archive root by package | Inside `BOOT-INF/classes` |
| Dependencies | Declared in POM/Gradle metadata, resolved separately | Typically packaged inside `BOOT-INF/lib` |
| Launcher | Not required | Has Spring Boot Loader and matching manifest |
| `java -jar` | Runs only if the JAR has an entry point and appropriate setup | Standard way to run |
| Use as a regular dependency | Yes, if artifact and metadata are right | Should not be used directly as a classpath library |
| How to inspect | Check root packages, POM, and API | Check BOOT-INF, manifest, and test launch |

File extensions, artifact names, or whether it is a valid ZIP file are **not enough** to tell them apart. Inspect the archive structure and release goal.

## 7. Preparing the project: separating library modules from application modules

A clean design typically separates shared code into a library module, while the application module handles launching Spring Boot.

Example multi-module structure:

~~~text
orders-platform/
├── pom.xml
├── orders-api/
│   ├── pom.xml
│   └── src/main/java/com/example/orders/api/...
└── orders-service/
    ├── pom.xml
    └── src/main/java/com/example/orders/OrdersApplication.java
~~~

The root POM acts as an aggregator:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>orders-platform</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>
    <modules>
        <module>orders-api</module>
        <module>orders-service</module>
    </modules>
</project>
~~~

The `orders-api` module builds a regular library JAR. The `orders-service` module depends on that API and applies the Spring Boot plugin to build an executable JAR. This organization lets other projects consume `orders-api` without pulling in the launcher or the application's runtime layout.

### POM of the library module

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example</groupId>
        <artifactId>orders-platform</artifactId>
        <version>1.0.0</version>
    </parent>
    <artifactId>orders-api</artifactId>
    <packaging>jar</packaging>
</project>
~~~

This module does not need Spring Boot repackage applied. When releasing to Maven Central, you must add POM metadata, SCM/license info, sources/Javadoc, signatures, and publisher configuration per requirements.

### POM of the application module

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example</groupId>
        <artifactId>orders-platform</artifactId>
        <version>1.0.0</version>
    </parent>
    <artifactId>orders-service</artifactId>
    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>orders-api</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

This POM only illustrates the module relationship; in a real project, manage Spring Boot plugin and dependency versions via an appropriate BOM/parent. The repackage plugin applies only to application modules with an entry point.

## 8. Maven Spring Boot repackage and classifier

The Spring Boot Maven Plugin has a `repackage` goal to transform an application archive into an executable archive. Under typical configuration, the repackaged archive can replace the main artifact; the original is kept with a `.original` suffix in the build directory.

If both the regular JAR and the executable JAR must be kept in the same module, a classifier can be attached to the executable build:

~~~xml
<plugin>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-maven-plugin</artifactId>
    <configuration>
        <classifier>exec</classifier>
    </configuration>
</plugin>
~~~

With classifier configuration, the repackaged artifact is attached under the `exec` classifier while the original JAR artifact remains the primary artifact. Example output may look like:

~~~text
orders-service-1.0.0.jar
orders-service-1.0.0-exec.jar
~~~

Actual filenames depend on artifactId, version, classifier, and build configuration. This is a useful option when there is a clear reason to distribute both a regular classpath archive and an executable archive. However, **you should not assume the primary JAR of an application module is an API library**; if there is shared code, a separate library module remains clearer and easier to maintain.

## 9. Gradle configuration: java-library for libraries, Spring Boot for applications

With Gradle, a library module can use the `java-library` plugin:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.example"
version = "1.0.0"

java {
    withSourcesJar()
    withJavadocJar()
}

dependencies {
    api("org.slf4j:slf4j-api:2.0.16")
    implementation("com.fasterxml.jackson.core:jackson-databind:2.18.2")
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
~~~

The snippet uses Kotlin DSL. `api` is for dependencies whose API must be exposed on the consumer's compile classpath; `implementation` is for dependencies used internally. The `maven-publish` plugin and publication from the Java component generate publishing metadata according to separately declared repository configurations. This is an example of library structure; publishing to Maven Central still requires integrating the Central Publisher Portal workflow and signature/metadata requirements.

The Spring Boot application module uses the Spring Boot and Java plugins:

~~~kotlin
plugins {
    java
    id("org.springframework.boot")
}

dependencies {
    implementation(project(":orders-api"))
    implementation("org.springframework.boot:spring-boot-starter")
}
~~~

The example assumes the Spring Boot plugin version is already managed in settings/root plugin configuration. The `bootJar` task produces the executable archive; the `jar` task is the standard Java JAR output. Default states and configuration of both tasks can vary by plugin/version and project setup, so inspect actual tasks before relying on filenames.

If both archive types are genuinely needed:

~~~kotlin
tasks.jar {
    enabled = true
}

tasks.bootJar {
    archiveClassifier.set("exec")
}
~~~

This configuration snippet illustrates the intent of retaining the plain JAR and setting a classifier for the executable JAR. Verify task outputs with the exact Spring Boot Gradle Plugin version in use, especially if the project already customizes classifiers or task states.

## 10. Inspecting JAR structure before release

Do not rely solely on a successful build or filename. Use the JDK to list archive contents:

~~~bash
jar tf build/libs/orders-api-1.0.0.jar
jar tf build/libs/orders-service-1.0.0-exec.jar
~~~

Output paths depend on the build tool. With Maven it is usually `target/`, whereas Gradle usually uses `build/libs/`.

| Check | Library JAR | Spring Boot executable JAR |
| --- | --- | --- |
| Main class packages | `com/example/...class` at root | `BOOT-INF/classes/com/example/...class` |
| Dependency JARs | Usually not embedded in archive | Usually present under `BOOT-INF/lib/` |
| Boot Loader | Not required | Has matching launcher classes |
| Manifest | May just be a basic manifest | Has `Main-Class` and `Start-Class` per Boot config |
| Testing `java -jar` | Not a requirement for libraries | Common launch verification |

You can read the manifest by extracting the `META-INF/MANIFEST.MF` entry into a temporary directory and opening the file. Example using the JDK tool:

~~~bash
jar xf build/libs/orders-service-1.0.0-exec.jar META-INF/MANIFEST.MF
~~~

This command creates the manifest file in the current directory; run it inside a temporary directory to avoid overwriting project data. Compare `Main-Class` and `Start-Class` against the Spring Boot version in use.

For an executable archive, test launching it:

~~~bash
java -jar build/libs/orders-service-1.0.0-exec.jar
~~~

Inspect startup logs and appropriate health checks. For a library, verify by adding the JAR to a **consumer project** and importing public classes from root packages; consumer builds and tests will catch cases where an archive downloads yet fails to expose classes properly.

### Questions when reading the structure

- If you see `BOOT-INF/classes`, that indicates an archive following the Spring Boot executable layout.
- If you see many dependency JARs under `BOOT-INF/lib`, they are packaged nested for the launcher to handle.
- If there is no `BOOT-INF` and classes are at the root by package, that is the typical shape of a library JAR.
- If a JAR has no `BOOT-INF` yet has `Main-Class`, it may be another type of executable JAR; do not rely solely on the manifest to conclude whether it is a library or a Boot archive.

## 11. Common packaging and consumption mistakes

| Symptom | Cause | Remediation |
| --- | --- | --- |
| Consumer downloads dependency successfully yet cannot import classes | Classes reside in `BOOT-INF/classes` instead of archive root | Publish a separate library JAR from a library module |
| Running `java -jar app.jar` succeeds yet compiling consumer fails | Executable archive uses Boot Loader to run, not a standard classpath library | Split shared API/logic into a Java library module |
| JAR has classes yet lacks dependencies at runtime | POM/Gradle metadata fails to declare required dependencies | Declare dependencies and appropriate scopes |
| Library pulls in too many compile dependencies | `api`/public scope used too broadly | Move internal dependencies to `implementation`/appropriate scope |
| Repackage loses the desired plain JAR artifact | Plugin replaces primary artifact with executable archive | Use a classifier when both are needed, or split modules |
| Upload succeeds yet users download the wrong archive | Confusing GAV/classifier or filename | Check POM, classifier, archive, and consumer guidance |
| Executable JAR runs on dev machine yet fails in another environment | Runtime JDK, profiles, or external configs differ | Check toolchain, runtime config, and test in target environment |

### Why not embed all dependencies inside a library JAR?

A regular Maven library should describe dependencies in its POM. Manually unpacking dependencies and merging their classes into the same JAR can cause:

- Duplicate classes or resources across libraries.
- Loss of metadata, signatures, or service loader contents.
- Difficulty determining which dependency version is actually used.
- An artifact that no longer accurately reflects the dependency graph managed by Maven/Gradle.

Techniques exist for building shaded/uber JARs for specific distribution goals, but that is a distinct packaging choice requiring careful relocation and metadata management. It is not synonymous with Spring Boot's nested executable JAR layout and should not blindly replace a library JAR.

## 12. Artifact preparation and verification workflow

For a JVM library intended for release on Maven Central, the workflow can be organized as follows:

~~~mermaid
flowchart TD
    A["Identify shared code and application entry point"] --> B{"What artifact is to be released?"}
    B -->|Library| C["Build JAR with root classes + POM metadata"]
    B -->|Spring Boot application| D["Build executable JAR with BOOT-INF"]
    C --> E["Verify archive and dependency metadata"]
    D --> F["Verify launcher, manifest, and java -jar"]
    E --> G["Independent Maven/Gradle consumer imports API"]
    G --> H["Prepare sources/Javadoc, signatures, and release metadata"]
    H --> I["Central Publisher Portal: upload, validate, publish"]
    I --> J["Clean consumer resolves exact GAV from Maven Central"]
~~~

Not every executable application needs to be published as a library dependency. If the goal is providing a reusable API, release a **library module** with its own coordinates and metadata. If a standalone runnable application must be distributed, use an executable archive and corresponding run/deployment instructions.

### Checklist before handing off the artifact

- [ ] Clearly determined whether the artifact is a library or an application executable.
- [ ] Library JAR has classes/resources at the root by package.
- [ ] POM or Gradle publication describes dependencies matching API/runtime needs.
- [ ] Spring Boot executable JAR has proper nested layout, launcher, and manifest.
- [ ] Executable archive is not mistakenly used as a standard classpath dependency.
- [ ] Checked GAV, classifier, and filename in the build output directory.
- [ ] Consumer test resolved and used the API if the artifact is a library.
- [ ] Metadata, sources/Javadoc, and signatures are prepared per release requirements.
- [ ] After publishing, an independent consumer verified the exact GAV from the target repository.

## 13. Self-check exercises

**Question 1.** Two files both have the `.jar` extension. What signs help identify a Spring Boot executable JAR?

*Hint:* Look for `BOOT-INF/classes`, `BOOT-INF/lib`, Boot Loader classes, and a manifest containing the launcher.

**Question 2.** Why can an application run via `java -jar app.jar` while another application cannot import classes from that same JAR?

*Hint:* Boot Loader understands nested archive layouts, whereas the standard classloader does not automatically treat `BOOT-INF/classes` and JARs inside `BOOT-INF/lib` as regular classpath dependencies.

**Question 3.** A team wants two projects to share the `OrderClient` class. Which module should that class live in?

*Hint:* Split it into a library module, build a JAR with packages at the root and clear dependency metadata. The Spring Boot application module simply depends on that library.

**Question 4.** The Maven Spring Boot Plugin repackages the primary artifact, yet the team needs to keep both the plain JAR and the executable JAR. What can be done?

*Hint:* Use a classifier for the repackaged archive or split modules; check artifact names and classifiers before publishing.

**Question 5.** A JAR has `Main-Class` yet no `BOOT-INF`. Can you conclude it is a library JAR?

*Hint:* No. It could be a traditional executable JAR. You must inspect class packages, dependencies, packaging goals, and how consumers use it.

**Question 6.** If a consumer can download an artifact from Maven Central yet cannot import its API, what should be checked first?

*Hint:* Inspect the JAR contents, package paths, classifier, POM, and whether an executable Boot archive was mistakenly used.

## 14. Official documentation for reference

- Spring Boot Reference — Packaging Executable Archives: https://docs.spring.io/spring-boot/reference/packaging/index.html
- Spring Boot Maven Plugin — Repackage: https://docs.spring.io/spring-boot/maven-plugin/packaging.html
- Spring Boot Gradle Plugin — Packaging Executable Archives: https://docs.spring.io/spring-boot/gradle-plugin/packaging.html
- Apache Maven — Introduction to the POM: https://maven.apache.org/guides/introduction/introduction-to-the-pom.html
- Gradle User Manual — The Java Library Plugin: https://docs.gradle.org/current/userguide/java_library_plugin.html
- Gradle User Manual — The Maven Publish Plugin: https://docs.gradle.org/current/userguide/publishing_maven.html
- Sonatype Central — Publishing Requirements: https://central.sonatype.org/publish/requirements/

**Key takeaway:** A library JAR places classes and resources at the archive root so other projects can use them on the classpath; a Spring Boot executable JAR places classes in `BOOT-INF/classes` and dependencies in `BOOT-INF/lib` for Spring Boot Loader to launch. Separate library modules and application modules when code reuse is needed, then verify the archive structure, POM, and an actual consumer before releasing.
