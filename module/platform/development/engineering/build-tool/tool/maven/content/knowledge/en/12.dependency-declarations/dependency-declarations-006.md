# Maven Optional Dependencies and Their Impact on Consuming Projects

## 1. The Problem to Solve: A Library Uses a Feature That the Application Does Not

Maven manages libraries through the `<dependencies>` section in **pom.xml**. Normally, when an application depends on a library, Maven can pull in the libraries that library needs as well: these are **transitive dependencies**. While convenient, not every dependency of a library is needed by every consuming application.

Suppose a library **feature-lib** provides two capabilities:

- Basic functionality: formats a greeting; needs only standard Java.
- Extended functionality: decorates the greeting using a separate library called **optional-helper**.

A consuming application **consumer-app** that only calls the basic functionality does not necessarily need to download `optional-helper` into its own dependency graph. Maven lets the author of `feature-lib` mark the relationship to `optional-helper` as:

~~~xml
<optional>true</optional>
~~~

**Exact meaning:** `feature-lib` **still has a direct dependency** on `optional-helper` for `feature-lib`'s own appropriate classpaths; however, **another** project that merely depends on `feature-lib` **does not automatically receive `optional-helper` through that transitive branch**. If a consuming project wants to use the extended feature, that project must actively declare the required dependency.

Apache Maven's official documentation describes optional dependencies as dependencies **excluded from transitive propagation by default** for consuming projects, not a mechanism that downloads dependencies on demand when a feature is invoked at runtime.

## 2. The A → B → C Model and Where `optional` Actually Takes Effect

Let's name the roles:

- **A:** `consumer-app`, the application using the library.
- **B:** `feature-lib`, the library developed by the team.
- **C:** `optional-helper`, the library needed only for B's extended feature.

Without `optional`:

~~~text
A (consumer-app)
  |
  +-- B (feature-lib)
        |
        +-- C (optional-helper, compile)
        
The typical dependency classpath of A can receive both B and C.
~~~

When B declares C as optional:

~~~text
A (consumer-app)
  |
  +-- B (feature-lib)
        |
        +-- C (optional-helper, compile, optional=true)
              ^
              |
              B uses C when compiling/running the extended feature.
              A does not automatically receive C via the B -> C branch.
~~~

**Two different perspectives:**

| Perspective | Is C Present? | Why |
| --- | --- | --- |
| Building **B** | Yes, per B→C's scope | B directly declared the dependency on C |
| Building **A** when A only depends on B | No, not via B→C | B→C is optional, so transitivity is broken on that branch |
| Building **A** when A directly declares C | Yes | A explicitly chose to use C |
| Building **A** when another library D brings C in via a non-optional branch | Possibly yes | `optional` on B→C does not delete C from the entire dependency graph |
| Runtime of A when C is absent | Features not needing C can work; code paths needing C can fail | `optional` does not install an automatic fallback mechanism |

**Key point:** `optional` is a property of **a dependency declaration in the POM of the depending project**, not a "global property of artifact C." Artifact C does not become optional for every project simply because B marks it optional.

## 3. Syntax in `pom.xml` and Default Value

Example in the POM of **feature-lib**:

~~~xml
<dependencies>
    <dependency>
        <groupId>dev.example</groupId>
        <artifactId>optional-helper</artifactId>
        <version>1.0.0</version>
        <scope>compile</scope>
        <optional>true</optional>
    </dependency>
</dependencies>
~~~

Explanation:

- `groupId`, `artifactId`, `version` identify the artifact to use.
- `scope=compile` indicates the dependency is on the compile classpath and other appropriate classpaths of **feature-lib**. This is the default scope if omitted.
- `optional=true` prevents Maven from automatically propagating the dependency via **transitive relationships to projects consuming `feature-lib`**.
- Without `<optional>` or with `<optional>false</optional>`, normal transitive rules apply according to scope/exclusions/dependency mediation.

**Do not write `optional` as a substitute for `scope`.** Scope determines *which classpaths the dependency joins* and affects transitivity; `optional` determines *whether it is propagated to consuming projects through this relationship*. Both mechanisms can appear together on one dependency declaration.

**Do not set `optional` on project A expecting B's build to change.** The attribute always applies to the dependency declared by **the POM containing it**.

## 4. What `optional` Does Not Do

Here are the most common misconceptions:

1. **It does not make C disappear from B's classpath.** B still directly depends on C, so B's code using C can compile and run in an appropriate environment.
2. **It does not detect feature usage and download C at runtime.** Maven resolves dependencies at build time; Java class loading does not ask Maven to fetch JARs when a class is missing.
3. **It does not turn C into a test-only library.** If B needs C in production, its scope can still be `compile`/`runtime`.
4. **It does not guarantee A absolutely lacks C.** A can declare C directly or receive it from D via another branch.
5. **It does not solve cases where B's code needs C to initialize every class.** If common execution paths unconditionally reference C, `optional` can break consuming applications.
6. **It does not replace module/adapter architecture.** If an extended feature can be split into a separate module, that is usually a clearer structure.
7. **It is not a security/sandbox boundary.** It does not stop a build plugin or another dependency from downloading C, nor does it prevent a user from putting C onto the application classpath.
8. **It is not BOM import or `dependencyManagement`.** Managing versions alone is not equivalent to declaring an optional dependency; see the comparison section.

## 5. Responsibilities of Library B's Author

When writing a library that many other applications will consume, the author should ask:

- Is C mandatory for **every** core capability of B?
- Is C used in public API signatures that most users must compile against?
- If C is absent, can the functionality not needing C be safely loaded and executed?
- Does consumer documentation clearly state which features require adding C, which versions are compatible, and provide a direct dependency example?
- Could `optional` be replaced by a **separate module** such as `feature-lib-core` and `feature-lib-adapter`?

If most of B's functionality needs C, **do not mark it optional just to shrink the dependency tree**. Doing so increases runtime failures for consumers. If C serves only a rarely chosen adapter or provider, `optional` is often reasonable.

**Keep the core API free of C's types:** if a public method of B accepts or returns a class from C, consumers may need C **immediately at compile time or when reflecting signatures**, even if they intend to use a different part of B. Isolate the implementation needing C in an appropriate adapter class, or provide a separate adapter module.

## 6. Complete Three-Module Example Using Maven 3.9+ and Java 17

The following example has no external library dependencies to demonstrate optional behavior. All source code is Java 17 and can be created in a fresh workspace and run with Maven.

Three modules:

1. **optional-helper:** provides a string decoration utility.
2. **feature-lib:** has a `basic` capability that does not need the helper, and an `extra` capability that needs the helper. **feature-lib** declares the helper as optional.
3. **consumer-app:** initially declares a dependency only on `feature-lib`. Then experiments with adding the helper to use `extra`.

### 6.1. Directory Structure

~~~text
optional-dependency-demo/
├── pom.xml
├── optional-helper/
│   ├── pom.xml
│   └── src/main/java/dev/example/helper/FeatureHelper.java
├── feature-lib/
│   ├── pom.xml
│   └── src/main/java/dev/example/library/FeatureLibrary.java
└── consumer-app/
    ├── pom.xml
    └── src/main/java/dev/example/consumer/ConsumerApp.java
~~~

The **src/main/java** paths follow Java/Maven conventions. You can create the folders via IDE or OS; there is no need to create `target` manually.

### 6.2. Parent POM: `optional-dependency-demo/pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>optional-dependency-demo</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>optional-helper</module>
        <module>feature-lib</module>
        <module>consumer-app</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.13.0</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.5.2</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
~~~

This is both an **aggregator** and a **parent** for the modules. It declares Java release 17 and pins standard lifecycle plugin versions. The `<modules>` section determines which modules join the reactor; the actual parent relationship is declared in each module's POM.

### 6.3. POM of `optional-helper`

Create **optional-helper/pom.xml**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.example</groupId>
        <artifactId>optional-dependency-demo</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>optional-helper</artifactId>
</project>
~~~

**Technical note:** a typical POM uses `xsi:schemaLocation` as a namespace-and-XSD pair. To avoid mistakes when typing manually, you can use the standard `schemaLocation` line as in the parent POM:

~~~xml
xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd"
~~~

In this example, **use the standard `schemaLocation` line shown above** instead of the single `schemaLocation` in the short snippet if your IDE checks XML/XSD strictly. Maven recognizes a POM by its namespace and core contents; compiler/build behavior does not depend on whether the IDE downloads the XSD.

### 6.4. Java Code of `optional-helper`

Create **optional-helper/src/main/java/dev/example/helper/FeatureHelper.java**:

~~~java
package dev.example.helper;

public final class FeatureHelper {
    private FeatureHelper() {
    }

    public static String decorate(String text) {
        return text + " [extra]";
    }
}
~~~

This is valid Java 17 and requires no external dependencies. `FeatureHelper` simply turns an input string into a string with the suffix **[extra]**.

### 6.5. POM of `feature-lib`: The Key Point of the Lesson

Create **feature-lib/pom.xml**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.example</groupId>
        <artifactId>optional-dependency-demo</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>feature-lib</artifactId>

    <dependencies>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>optional-helper</artifactId>
            <version>1.0.0</version>
            <scope>compile</scope>
            <optional>true</optional>
        </dependency>
    </dependencies>
</project>
~~~

Here, the **feature-lib → optional-helper** relationship is a direct dependency of `feature-lib`. `optional=true` affects consumption of *feature-lib* from other projects, **without making `feature-lib` drop the dependency when compiling itself**.

If `feature-lib` is published to a Maven repository, the published POM must preserve the `optional` declaration so consumers receive the right dependency metadata. The library's documentation should state clearly: anyone using the extended feature must declare `optional-helper`.

### 6.6. Java Code of `feature-lib`

Create **feature-lib/src/main/java/dev/example/library/FeatureLibrary.java**:

~~~java
package dev.example.library;

import dev.example.helper.FeatureHelper;

public final class FeatureLibrary {
    private FeatureLibrary() {
    }

    public static String basic(String name) {
        return "Hello, " + name;
    }

    public static String extra(String name) {
        return FeatureHelper.decorate(basic(name));
    }
}
~~~

Explanation:

- `basic` uses only the Java standard library.
- `extra` calls a class belonging to `optional-helper`.
- Both methods accept and return `String`, so public method signatures **do not force `ConsumerApp` to reference the helper's types directly**.
- Maven compiles `feature-lib` because this module **directly** receives `optional-helper` on its compile classpath.

**In large systems**, consider putting implementations requiring the helper into separate adapter classes to reduce the risk of unintended class loading/initialization. This example focuses on Maven's `optional` mechanism with minimal code.

### 6.7. POM of `consumer-app`: Not Declaring the Helper

Create **consumer-app/pom.xml**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.example</groupId>
        <artifactId>optional-dependency-demo</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>consumer-app</artifactId>

    <dependencies>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>feature-lib</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</project>
~~~

`ConsumerApp` only knows it wants to use `feature-lib`. Maven **does not** automatically turn `optional-helper` into a transitive dependency of `consumer-app` via this branch.

### 6.8. Java Code of `consumer-app`

Create **consumer-app/src/main/java/dev/example/consumer/ConsumerApp.java**:

~~~java
package dev.example.consumer;

import dev.example.library.FeatureLibrary;

public final class ConsumerApp {
    private ConsumerApp() {
    }

    public static void main(String[] args) {
        String name = "Mai";

        if (args.length > 0 && "extra".equals(args[0])) {
            System.out.println(FeatureLibrary.extra(name));
        } else {
            System.out.println(FeatureLibrary.basic(name));
        }
    }
}
~~~

The application does not import `FeatureHelper`. The call to `FeatureLibrary.extra` only executes when the **extra** argument is passed. When using the `basic` branch, the application does not need to execute the helper-related implementation.

### 6.9. Building from the Root Directory

Requirements: **JDK 17+**, Maven 3.9+ with accessible repositories. From **optional-dependency-demo/** run:

~~~bash
mvn -version
mvn clean install
~~~

**install** runs the lifecycle through the `install` phase for the parent and modules, producing JAR/POM artifacts and placing them into the **local Maven repository**. Using `install` in this demo lets you subsequently run `dependency:tree` specifically on `consumer-app` while still resolving sibling modules. When only a reactor build is needed, `mvn clean package` also compiles the modules, yet does not guarantee sibling module POMs/JARs reside in the local repository for a subsequent standalone command.

A successful build typically creates:

~~~text
optional-helper/target/optional-helper-1.0.0.jar
feature-lib/target/feature-lib-1.0.0.jar
consumer-app/target/consumer-app-1.0.0.jar
~~~

Regular JARs **are not fat/uber JARs**. Maven resolving dependencies into a goal's classpath does not mean `java -jar consumer-app-1.0.0.jar` automatically has a classpath containing all library JARs.

### 6.10. Observing Each Module's Dependency Tree

After `mvn clean install` finishes, run from the project root:

~~~bash
mvn -f feature-lib/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
mvn -f consumer-app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

In the **feature-lib** module, the dependency tree can show the branch:

~~~text
dev.example:feature-lib:jar:1.0.0
\- dev.example:optional-helper:jar:1.0.0:compile
~~~

In **consumer-app**, the main branch only needs:

~~~text
dev.example:consumer-app:jar:1.0.0
\- dev.example:feature-lib:jar:1.0.0:compile
~~~

**`optional-helper` does not appear in the consumer dependency tree via `feature-lib`**, while remaining a direct dependency of `feature-lib`. Some versions/tree printers may display additional `optional` metadata, and log prefixes vary; the blocks above illustrate the **dependency graph**, not fixed Maven stdout.

`dependency:tree` is a better verification than reading the POM alone: it shows actual dependencies after combining scopes, `optional`, exclusions, and version mediation.

### 6.11. Running `basic` Without Putting the Helper on the Application Classpath

Because these are standard JARs/class directories, we demonstrate with an **explicitly specified** classpath.

Linux/macOS (using colon as classpath separator):

~~~bash
java -cp "consumer-app/target/classes:feature-lib/target/classes" dev.example.consumer.ConsumerApp
~~~

Windows PowerShell or Command Prompt (using semicolon):

~~~powershell
java -cp "consumer-app\target\classes;feature-lib\target\classes" dev.example.consumer.ConsumerApp
~~~

Exact stdout for the `basic` branch:

~~~text
Hello, Mai
~~~

The two commands correspond to **two different operating systems**; you do not need to run both. The illustrative classpath omits `optional-helper`. That is a manual choice to reflect a consumer classpath needing only `feature-lib`; to examine the actual *Maven dependency graph*, rely on `dependency:tree` as in the previous section.

**Do not confuse:** `java -cp` runs with the classpath passed by the user; it **does not invoke the Maven dependency resolver**. Maven manages classpaths when running appropriate Maven plugin goals; the standalone Java launcher does not read `pom.xml` itself.

### 6.12. When the Consumer Calls the `extra` Feature Without the Helper Present

You can test the same classpath without the helper:

Linux/macOS:

~~~bash
java -cp "consumer-app/target/classes:feature-lib/target/classes" dev.example.consumer.ConsumerApp extra
~~~

Windows:

~~~powershell
java -cp "consumer-app\target\classes;feature-lib\target\classes" dev.example.consumer.ConsumerApp extra
~~~

This path attempts to call `FeatureHelper.decorate`, yet `optional-helper` is not on the specified classpath. The result **is not a default fallback message**: Java may raise a missing-class error such as `NoClassDefFoundError` when actually linking/loading the needed class. Stack trace details depend on the JVM and class resolution site; do not treat one specific stack trace as required stdout.

This shows that **`optional` only handles dependency transitivity; it does not guarantee a feature works if its runtime dependency is missing**. If friendly errors are needed, the library must implement its own adapter, classpath detection, or precondition checks.

## 7. Consumer Explicitly Adds `optional-helper` When Needing `extra`

An application deciding to use the extended feature **declares `optional-helper` itself** in **consumer-app/pom.xml**:

~~~xml
<dependencies>
    <dependency>
        <groupId>dev.example</groupId>
        <artifactId>feature-lib</artifactId>
        <version>1.0.0</version>
    </dependency>
    <dependency>
        <groupId>dev.example</groupId>
        <artifactId>optional-helper</artifactId>
        <version>1.0.0</version>
    </dependency>
</dependencies>
~~~

This **replaces the entire `<dependencies>` block of `consumer-app`**, rather than adding a second `<dependencies>` section inside the same POM.

After updating the POM:

~~~bash
mvn clean install
mvn -f consumer-app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

`consumer-app`'s tree now has two direct dependencies:

~~~text
dev.example:consumer-app:jar:1.0.0
+- dev.example:feature-lib:jar:1.0.0:compile
\- dev.example:optional-helper:jar:1.0.0:compile
~~~

Run Java with the helper manually added to the classpath.

Linux/macOS:

~~~bash
java -cp "consumer-app/target/classes:feature-lib/target/classes:optional-helper/target/classes" dev.example.consumer.ConsumerApp extra
~~~

Windows:

~~~powershell
java -cp "consumer-app\target\classes;feature-lib\target\classes;optional-helper\target\classes" dev.example.consumer.ConsumerApp extra
~~~

Exact stdout:

~~~text
Hello, Mai [extra]
~~~

**This is the proper opt-in approach:** the application chooses the feature dependency it genuinely needs. It does not need to modify `feature-lib`'s source or remove `optional` from the library's POM.

When published and consumed via a Maven repository, the app only needs a direct dependency matching the helper's coordinates, and Maven will manage plugin classpaths via resolution. With a plain Java launcher, the app still must provide the real JARs on the runtime classpath or build a proper distribution/fat JAR.

## 8. Comparing `optional` with `scope`

`scope` and `optional` both relate to classpaths/transitivity, yet are not synonymous.

| Declaration in B→C | Is C Used for B Itself? | Does C Automatically Reach A via B? | When to Use |
| --- | --- | --- | --- |
| **compile**, not optional | B's appropriate compile/test/runtime classpaths | Usually yes, per transitivity rules | Common dependency of the library |
| **compile + optional=true** | B's appropriate compile/test/runtime | **No via B→C** | Feature not required by every consumer |
| **runtime**, not optional | B's runtime and tests; usually not needed to compile B | Can propagate to A's runtime/test | Dependency needed only at runtime |
| **runtime + optional=true** | B's runtime/test | **No via B→C** | Optional runtime provider |
| **test** | B's test compile/test runtime | Does not propagate to A as a product dependency | JUnit, Mockito, or fixture libraries |
| **provided** | B's compile/test; runtime expected from environment | Does not propagate like normal `compile` | APIs supplied by server/container |

**Why not use `test` scope instead of `optional`?** If `FeatureLibrary.extra` is a **production** feature of B, B needs the helper when compiling production code. Setting C to `test` will not provide sufficient compile classpath for **feature-lib**. `optional=true` keeps the required dependency in B without forcing every consumer to download C via this branch.

**Why not use `provided` instead of `optional`?** `provided` expresses a contract that the runtime environment (container, JDK, or platform) will supply the dependency. It does not simply mean "consumers install it if they want, skip if they don't." Misusing `provided` easily lets B compile yet fail at runtime due to a missing JAR.

**The scope in A when A declares C itself** is A's decision. Do not assume you must copy `scope=compile` or the optional flag from B's declaration. Choose scope based on how A actually uses C.

## 9. How Does `optional` Differ from `exclusions`?

Both mechanisms can keep a dependency from entering the graph along a branch, but **the decision maker and declaration location differ**.

### 9.1. `optional`: Initiated by the Library Author

In **feature-lib**:

~~~xml
<dependency>
    <groupId>dev.example</groupId>
    <artifactId>optional-helper</artifactId>
    <version>1.0.0</version>
    <optional>true</optional>
</dependency>
~~~

Meaning: **the author of `feature-lib`** states that the helper serves only an optional feature and should not be forced onto every consumer.

### 9.2. `exclusions`: Consuming Application Blocks a Branch

Suppose another library **legacy-lib** depends on **legacy-helper** along a regular branch, and the consumer does not need that capability. The consumer can exclude the dependency from the `legacy-lib` branch using:

~~~xml
<dependency>
    <groupId>dev.example</groupId>
    <artifactId>legacy-lib</artifactId>
    <version>1.0.0</version>
    <exclusions>
        <exclusion>
            <groupId>dev.example</groupId>
            <artifactId>legacy-helper</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

This is an **illustrative XML snippet, not the project built above**; `legacy-lib`/`legacy-helper` are merely names in a hypothetical scenario.

Differences:

| Criterion | `optional` | `exclusions` |
| --- | --- | --- |
| Who usually declares it? | Library B's author | Consumer A |
| Where is it declared? | Dependency B→C in POM B | On dependency A→B in POM A |
| Intent | C only serves a subset of B's features | A does not want a transitive dependency passing through the chosen branch |
| Does it remove C from B's build? | No | No; only affects A's resolution path along the declared branch |
| Does it guarantee C is absent from all of A? | No if A has another branch/direct dependency | Also no if C arrives from another branch |
| Maintenance | B's author is responsible for documenting | A is responsible for blocking the appropriate dependency path |

**Do not abuse `exclusions`.** If library B strictly requires C to run, a consumer excluding C just to have fewer JARs can cause runtime failures. If C is genuinely an optional feature, B's author should mark it optional or split modules rather than forcing every consumer to add exclusions.

## 10. `optional` Differs from `dependencyManagement` and BOMs

**`dependencyManagement`** specifies dependency management rules such as version/scope/exclusions for matching dependencies that are used. It **does not automatically add a dependency to a project's classpath** if the project does not depend on that artifact.

For example, a parent POM or BOM can manage `optional-helper`:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>optional-helper</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Even with management in place, a consumer wishing to use the helper must still declare it directly:

~~~xml
<dependencies>
    <dependency>
        <groupId>dev.example</groupId>
        <artifactId>optional-helper</artifactId>
    </dependency>
</dependencies>
~~~

The version can be filled in from the consumer's `dependencyManagement`. **Importing a BOM does not make C appear automatically**, nor does a BOM negate the optionality of a B→C edge without an eligible path in the effective graph.

**Importing a BOM** through `dependencyManagement` with `type=pom`, `scope=import` imports managed entries; it is completely different from declaring B→C as optional in B's **`dependencies`**.

In some systems with parent `dependencyManagement` containing complex managed fields, determining the final graph requires inspecting the **effective POM of the consuming project** and **`dependency:tree`**. Do not conflate conclusions about version management with conclusions about optional transitivity.

## 11. `optional`, Transitive Graph, and Multiple Paths Bringing C into A

Let's expand the scenario:

~~~text
                 +--> B (feature-lib) ---optional---> C (helper)
                 |
A (consumer-app)-+
                 |
                 +--> D (another-lib) --------------> C (helper)
~~~

B→C being optional **does not forbid** D→C from resolving if D→C is a valid transitive relationship per scope and other rules. Thus A can still receive C without declaring C directly.

This matters when debugging: a project may "happen to work" because C accidentally arrives from D. After D updates and drops its C dependency, B's extra feature suddenly breaks. To avoid relying on accidental transitive paths, **project A must directly declare dependency C if its source/runtime intentionally uses the feature needing C**.

Similarly, a dependency marked optional on one branch does not make C globally forbidden or excluded. Maven resolves the graph across **all** eligible paths.

**Version conflicts:** if A declares C directly at a different version than the one B was compiled against, Maven may choose A's declared version via dependency mediation and dependency management. When changing versions, binary/API compatibility must be verified, because compiling B with an older C does not guarantee B works with a newer C at runtime. `NoSuchMethodError`, `ClassNotFoundException`, or other linkage errors can occur on incompatible API changes.

## 12. Do Not Confuse Optional Metadata with Fat-JAR Packaging

Something that often confuses newcomers:

**In POM B**, making C optional is a **dependency graph** decision.

**In JAR B**, compiled class files can still reference classes from C. Maven JAR Plugin's plain JAR **does not bundle C into JAR B** just because B uses C; bundling dependencies requires configuring a distribution/assembly/shading tool or specialized packaging.

When building application A into a **fat JAR**, the fat-JAR plugin normally collects dependencies from **A's resolved graph**. If C is cut off by optional B→C and A has no other path bringing C in, C is normally absent from the input dependency graph bundled into the fat JAR. When the extra feature is invoked, C may be missing.

**Do not assume a JAR contains C just by checking its filename.** Check the dependency tree, JAR/assembly contents, manifest, and actual execution path. With Spring Boot, Shade, or Assembly, classpath/packaging details also depend on specific plugin configurations.

## 13. Impact on a Library's API and Runtime Behavior

A library with optional dependencies needs boundary design to remain safe.

### 13.1. Avoid Requiring C's Types in Mandatory APIs

Problematic design example (only a warning, not complete code):

~~~java
public ThirdPartyResult parse(ThirdPartyParser parser) {
    return parser.parse();
}
~~~

If `ThirdPartyParser` and `ThirdPartyResult` are classes belonging to C, a consumer wishing to use or even load this API may need C at compile/runtime, even when wanting only a different part of the API. This blurs the meaning of `optional`.

A better strategy:

- The core API uses JDK types or types defined by B itself.
- Adapters with C-specific APIs live in separate classes/packages/modules.
- Documentation states clearly which dependency, version, and scope the adapter feature requires.
- Test scenarios **with** and **without** C on the classpath separately.

### 13.2. Do Not Force Core Classes to Load C During Initialization

If B has a static initializer calling C, or startup always constructs an adapter needing C, consumers can fail even when not using the feature. `optional` does not fix class loading issues automatically.

Place feature initialization behind an explicit opt-in step, or split out an adapter module. For libraries supporting `ServiceLoader`/Reflection, presence of the provider can be detected to give an informative message; however, inspect exception handling carefully rather than treating catching every `NoClassDefFoundError` as safe design.

### 13.3. Splitting Modules Is Recommended for Consideration by Apache Maven

Instead of a monolithic B with many optional dependencies, you can have:

~~~text
feature-core
   ^
   |
feature-adapter-extra ---> helper-C

consumer-app ---> feature-core
consumer-extra -> feature-adapter-extra
~~~

With this structure, the adapter module has a normal dependency on C; a consumer choosing the **adapter module** opts into the entire extra feature and its required dependencies. Modular structure clarifies contracts and supports independent testing and releasing.

`optional` is a useful solution when **it is impossible or not yet practical to split modules**, yet it is not always the preferred architecture.

## 14. Using `optional` When Publishing a Library to a Repository

A consumer does not read B's source code; they rely on B's **Maven coordinates** and dependency information in the **POM published alongside the artifact**.

Standard workflow:

1. B's author declares C in `<dependencies>` with `<optional>true</optional>`.
2. B is built and published to a Maven repository with its POM.
3. A directly declares B.
4. Maven resolves B's POM, sees B→C is optional, and does not propagate C through this path.
5. If A needs the extra feature, A directly declares C or uses the adapter module per B's docs.
6. A verifies its own dependency tree and runtime artifacts.

If a publishing tool, flatten POM plugin, or repository metadata generator alters/strips `<optional>` unexpectedly, consumers can receive a different graph. Therefore, library authors should inspect the **published POM** or test a real consumer project after publishing a prerelease, not just read the source POM in the repository.

Build tools other than Maven have their own metadata/resolution logic, so do not assume every Gradle/Ivy/SBT consumer replicates Maven's optional structure identically without verifying. When supporting cross-build-tool usage, inspect published metadata and actual consumer dependency graphs.

## 15. Testing Two Consumer Scenarios: Without C and With C

To mark C optional safely, the library author's CI should test at least two consumption paths.

### Scenario 1 – Basic Consumer

- Consumer POM declares only B.
- Consumer dependency tree does not contain C **via branch B→C**.
- Consumer source uses the basic feature, compiling and running on a classpath without C.
- No static initializer or hidden classpath scanning forces C for the basic feature.

### Scenario 2 – Extra Consumer

- Consumer POM declares B and C (or the corresponding adapter module).
- Dependency tree includes C at a compatible version.
- Consumer compiles/tests and runs the feature requiring C properly.
- If C is upgraded, test binary/API compatibility.

### Scenario 3 – Publishing / Metadata Propagation

- Test building as an external user outside the repository.
- Observe the published POM and dependency graph of a brand-new project.
- Also check cases where C might enter the graph from another dependency D, avoiding relying on that path.
- Inspect the actual packaging (JAR/fat JAR/container) users deploy.

**B running cleanly with C on its own is not enough** to conclude `optional` is safe for A. Optional bugs typically appear only when a consumer lacks a dependency that B's author assumed was always present.

## 16. Common Mistakes and How to Handle Them

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Building B succeeds, yet A lacks classes from C | B→C is optional and A has not declared C | Check POM B, A's `dependency:tree`, add C directly if A uses the feature |
| A uses basic feature yet still fails missing C | Core API/static init of B references C eagerly | Analyze class loading, extract adapter, or fix design |
| A thinks C was completely removed, yet it still appears | C arrives via another branch D or A directly declares it | Inspect A's full dependency tree |
| B's tests pass, yet A fails at runtime | B's tests always have C because B has a direct dependency | Test an independent consumer **without C** |
| A adds C and hits `NoSuchMethodError` | C's version is incompatible with B | Pin/select a compatible version; check dependency mediation |
| B marks C as `test` scope to avoid transitivity and B fails to compile | C is needed for B's production source | Use the right scope; if only optional for consumers, set `optional=true` |
| Used `provided` yet server does not supply C | Confusing `provided` with `optional` | Choose `optional`/adapter or ensure runtime container truly has C |
| POM has `dependencyManagement` for C yet A does not receive C | Management does not add a dependency | A declares C directly, receiving version from management if applicable |
| Optional dependency appears in JAR B? | Confusing class code with JAR dependency packaging | Inspect artifact contents and distribution-building plugins |
| Consumer puts exclusion on B yet still has C | C comes from another branch | Inspect full graph; exclusions are per-branch |
| IDE shows C in B's build, yet A's dependency tree lacks it | Difference between project owner and consumer views | Compare `dependency:tree` per module |
| `java` CLI does not see B even though Maven builds | `java -cp` does not read `pom.xml` | Supply runtime classpath or use proper distribution |
| Published POM lacks `optional=true` | Publish/flatten/metadata step did not preserve info | Inspect POM in artifact repository |
| Adding new adapter features pulls in many unneeded dependencies | Monolithic B has too many optional features | Split into core/adapter modules |
| Added `<optional>true</optional>` to A→B expecting A not to depend on B | `optional` affects **consumers of A**, not deleting direct dependency A→B | Understand transitivity direction and declaration placement |

**Effective investigation:** identify **which project is building** (A or B), **which dependency edge is marked optional**, and **which classpath is at compile/test/runtime**. Those three facts usually pinpoint the cause immediately.

## 17. Maven Dependency Tree Diagnostic Workflow

From the consumer project once dependencies are resolvable:

~~~bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

You can filter by `groupId` to focus:

~~~bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree -Dincludes=dev.example
~~~

`dependency:tree` lines report dependencies resolvable in the model under current rules. Do not conclude C was hidden by `-Dincludes` just because it did not show up: run the full tree once when verifying.

Check the effective POM:

~~~bash
mvn help:effective-pom
~~~

Verify C is marked optional in **B**: read POM B or the POM published alongside the artifact. Read the effective POM on A to identify direct dependencies and managed versions; then inspect A's graph. POM A does not necessarily contain an explicit line saying "C was omitted because of B's optional flag"; the dependency tree shows that C is not in the resolved graph along B's branch.

When inspecting the source of a current dependency, verify `groupId`, `artifactId`, `version`, `classifier`, and `type`. An artifact with a different classifier does not necessarily behave the same as the main artifact.

**Do not blindly fix by deleting all exclusions or forcing the latest version** before knowing which class is actually missing. Binary incompatibility errors differ from missing-dependency errors.

## 18. Decision Rule: `optional` vs. Separate Module

You can apply a decision tree:

~~~text
Is C mandatory for every feature of B?
  |
  +-- Yes --> Keep a regular dependency, choose appropriate scope.
  |
  +-- No
        |
        +-- Can B's feature be split into a separate adapter module?
        |      |
        |      +-- Yes --> Split core + adapter with regular dependencies.
        |      |
        |      +-- Not yet
        |             |
        |             +-- Does B have an API/core that runs when C is absent?
        |                      |
        |                      +-- Yes --> Consider optional=true,
        |                      |           document consumer opt-in, test 2 classpaths.
        |                      |
        |                      +-- No --> Fix architecture or keep a regular dependency.
~~~

Do not pick `optional` merely because a dependency is large or has an inconvenient license without examining consequences. It can save a dependency for consumers not needing the feature, yet if the feature is actually mandatory or core initialization needs C, marking it optional shifts errors from B's build to A's runtime.

## 19. POM Reading Exercise and Answers

Suppose the POM of **report-lib** declares:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>csv-engine</artifactId>
        <version>2.0.0</version>
        <optional>true</optional>
    </dependency>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>core-utils</artifactId>
        <version>1.3.0</version>
    </dependency>
</dependencies>
~~~

The application **report-app** declares only **report-lib** as a `compile` dependency.

**Question 1:** When building `report-lib` itself, is `csv-engine` on the compile classpath?

**Answer:** Yes, under `report-lib`'s default `compile` scope. `optional=true` does not remove `report-lib`'s direct dependency.

**Question 2:** When `report-app` resolves `report-lib`, is `csv-engine` propagated automatically through the `report-lib→csv-engine` edge?

**Answer:** No. That dependency edge is marked optional. `report-app` can still receive `core-utils` transitively unless prevented by another scope or exclusion.

**Question 3:** `report-app` uses the CSV feature and calls code in `report-lib` that needs `csv-engine`. What must be done?

**Answer:** `report-app` must declare `csv-engine` directly at a compatible version/scope or use an adapter module provided by `report-lib`'s author.

**Question 4:** `report-app` also depends on `another-lib`, and `another-lib` pulls in `csv-engine` transitively. Can `csv-engine` still appear in `report-app`?

**Answer:** Yes. `optional` on one branch is not a global exclusion.

**Question 5:** Does putting `csv-engine` in `report-app`'s `dependencyManagement` automatically download it onto the classpath?

**Answer:** No. `dependencyManagement` only manages information when the dependency is used/resolved along eligible paths; to opt in, `report-app` needs a matching dependency declaration.

**Question 6:** Is changing `csv-engine` in `report-lib` from `compile`/optional to `provided` to prevent consumers from downloading it equivalent?

**Answer:** No. `provided` expresses an expectation that the runtime environment supplies the dependency and has different classpath rules. Only use it when the environment contract genuinely applies.

**Question 7:** How do you verify the actual effect?

**Answer:** Run `dependency:tree` for `report-lib` and `report-app`, inspect the `optional` declaration in the published POM of `report-lib`, and check consumer classpaths/tests both with and without `csv-engine`.

## 20. Pre-Release Review Checklist for an Optional Dependency

1. **Identify B and C**: which feature does C serve, and is it truly unnecessary for every consumer?
2. **Keep the right scope** for B→C (`compile`/`runtime`/`provided`/`test`) per B's own needs.
3. **Place `optional` on the B→C declaration**, not arbitrarily in another project.
4. **Check B's API/initialization** so core code paths do not require C.
5. **Document how consumers directly declare C**, compatible versions, and the feature requiring opt-in.
6. **Run full `dependency:tree` for B**: confirm B still has C as expected.
7. **Run full `dependency:tree` for a consumer having only B**: confirm C does not enter via B's branch.
8. **Run the basic consumer without C**: both build and runtime must succeed.
9. **Add C directly in the consumer and run the extended feature**: verify API/binary compatibility.
10. **Check other dependency branches** for accidentally bringing C in.
11. **Inspect published POM/metadata** after deployment to confirm `optional` is preserved.
12. **Check distribution artifacts** (JAR/fat JAR/container) and final classpath.
13. **Prefer splitting adapter modules** if optional dependencies keep growing or APIs become tied to C.
14. **Do not abuse `optional` to hide mandatory dependencies** or evade resolving version/license/security issues.

## Official References

- [Apache Maven — Introduction to Optional Dependencies and Dependency Exclusions](https://maven.apache.org/guides/introduction/introduction-to-optional-and-excludes-dependencies.html)
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)

**Conclusion:** Maven `<optional>true</optional>` states that **library B's author still needs dependency C**, yet **does not want every project consuming B to automatically receive C**. Consumers must declare C when actively using the feature that requires C. To use `optional` safely, combine accurate POM metadata, clean API boundaries, `dependency:tree` verification, and consumer testing both with and without C.
