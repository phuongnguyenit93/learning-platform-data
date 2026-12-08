# Adding a Transitive Dependency and Explaining the Actual Classpath in Maven

## 1. Practice Objectives

In Maven, a library can appear on a project's **classpath** even though the project **does not directly declare that library** in `pom.xml`. That is a **transitive dependency**.

This comprehensive practice exercise requires you not merely to memorize the diagram `A → B → C`, but to **create a real project**, run Java 17, inspect Maven's dependency tree, export the actual runtime classpath, deliberately trigger a missing-JAR error, and fix it by declaring the dependency properly.

You will perform these steps:

1. Create a Maven multi-module reactor with `helper`, `facade`, and `app`.
2. Make `facade` depend directly on `helper`; make `app` depend directly only on `facade`.
3. Have `app` **use a class from `helper` directly in source**, even though it does not declare `helper`.
4. Run `mvn clean install` and confirm the Java code still compiles.
5. Read `dependency:tree` to separate direct and transitive dependencies.
6. Export the **runtime classpath** with Maven Dependency Plugin, add `app/target/classes`, and run Java.
7. Intentionally omit `helper` from `java -cp` to observe the class loading error.
8. Run `dependency:analyze` to detect usage of an undeclared dependency.
9. Fix `app`'s POM by adding a direct dependency, then re-measure the tree and classpath.
10. Distinguish `compile`, `runtime`, `test`, `provided`, `optional`, `exclusions`, dependency mediation, and `dependencyManagement`.

**Expected outcome:** you will be able to explain why a library can **be placed on the compile classpath by Maven**, why it must **be present when Java runs**, and why you should still **directly declare libraries that your source code uses directly**.

## 2. Diagram and Three Easily Confused Concepts

Project layout:

```text
classpath-lab (parent / aggregator)
├── helper
│   └── com.example.transitive.helper.TextNormalizer
├── facade
│   ├── dependency: classpath-helper (compile)
│   └── com.example.transitive.facade.GreetingService
└── app
    ├── dependency: classpath-facade (compile)
    ├── dependency: junit-jupiter (test)
    └── com.example.transitive.app.Main
```

For **app**, the dependency path is:

```text
classpath-app
  └── classpath-facade:1.0.0          ← direct dependency
        └── classpath-helper:1.0.0    ← transitive dependency
```

**Three concepts:**

| Term | Accurate understanding |
| --- | --- |
| **Direct dependency** | An artifact with a direct `<dependency>` in the POM of the project under consideration |
| **Transitive dependency** | An artifact appearing because another dependency's POM declares it, subject to scope propagation/optional/exclusion/mediation rules |
| **Classpath** | The list of **specific class directories and JARs** that the compiler, test runner, or Java process uses to locate classes/resources |

**A dependency graph is not an executable `-cp` string.** Maven computes the graph and selects artifacts; Maven Compiler Plugin/Surefire choose the appropriate classpath for each goal. When you run `java` manually, **you supply the classpath yourself**. A JAR sitting in `~/.m2/repository` does not automatically appear in `java -cp` unless listed or added by another launcher.

**The same artifact can appear on different classpaths:**
- `compile`: used to compile `src/main/java`;
- `test`: used to compile/run `src/test/java`, including test dependencies;
- `runtime`: used when the program actually runs;
- A Maven plugin's classpath: separate from project dependencies, not automatically the same path.

## 3. How Does Maven Discover and Select Transitive Dependencies?

Maven reads the project's `pom.xml` and the POMs of the artifacts it depends on. `facade`'s POM states it needs `helper`; thus when `app` depends on `facade` with `compile` scope, Maven typically puts **both `facade` and `helper`** onto the appropriate classpaths.

Specifically:
- `app → facade` has scope `compile`;
- `facade → helper` has scope `compile`;
- Per Maven's dependency scope table, `compile → compile` produces an effective `compile` transitive dependency in `app`.

Maven **does not copy `helper`'s source into `app`**. It resolves artifacts by GAV, scopes, and other rules, then supplies JARs or reactor outputs to the respective plugin classpath.

Transitivity does not mean "every dependency on every branch is always added." Important limits:

1. **Scope propagation**: some scopes do not propagate.
2. **Optional**: dependencies marked optional do not propagate automatically to consumers.
3. **Exclusions**: a consumer can exclude an artifact on a specific dependency branch.
4. **Dependency mediation**: if multiple branches bring different versions of the same artifact, Maven picks one version.
5. **Dependency management**: locks/selects versions and configuration for encountered artifacts; it does not add new artifacts to the project by itself.
6. **Artifact type/classifier**: not everything downloaded is a JAR placed on the Java classpath.
7. **Plugin classpath**: Maven build plugins have their own dependencies, not managed like application dependencies.

An important aspect is **the progression from POM to classpath**:

```text
app POM
   │
   ├── app's direct dependencies
   │
   └── each dependency's POM (e.g., facade)
            │
            └── transitive dependencies (e.g., helper)
                    │
                    ▼
        scope/optional/exclusions/mediation
                    │
                    ▼
         resolved dependency artifacts
                    │
       ┌────────────┴────────────┐
       ▼                         ▼
compile/test classpath     runtime classpath
```

This diagram is a conceptual model; plugins and toolchains determine the final classpath inside each Maven goal.

## 4. Preparing the Practice Environment

Requirements:
- JDK 17 or higher; check `mvn -version` to see which Java Maven uses.
- Maven 3.9.x or a Maven 4 supported by the plugins in the example; the lesson uses POM model `4.0.0` syntax.
- Ability to download Maven plugins and JUnit artifacts from a repository, or have them fully cached.
- Linux/macOS shell or Windows PowerShell to run the respective commands.

Verify:

```bash
java -version
mvn -version
```

Commands in this lesson run from the **`classpath-lab/`** root, unless `-f app/pom.xml` is specified. Do not use a real project's source files to experiment with breaking dependencies; create a new practice directory.

### Maven Wrapper Note

If a real project uses `mvnw`/`mvnw.cmd`, replace `mvn` with the corresponding Wrapper to preserve the pinned Maven distribution. The Wrapper **does not alter the dependency graph itself**; it only locks the Maven runtime and helps CI/teammates run the same Maven version.

## 5. Creating the Complete Multi-Module Project

### 5.1. Directory Tree

```text
classpath-lab/
├── pom.xml
├── helper/
│   ├── pom.xml
│   └── src/main/java/com/example/transitive/helper/TextNormalizer.java
├── facade/
│   ├── pom.xml
│   └── src/main/java/com/example/transitive/facade/GreetingService.java
└── app/
    ├── pom.xml
    └── src/
        ├── main/java/com/example/transitive/app/Main.java
        └── test/java/com/example/transitive/app/MainTest.java
```

This is a **reactor**: a Maven root POM aggregating three modules. `helper` provides a Java class; `facade` uses that class; `app` depends on `facade` and intentionally calls `helper` directly to observe transitivity.

### 5.2. Root `classpath-lab/pom.xml` — Complete

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.transitive</groupId>
    <artifactId>classpath-lab</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>helper</module>
        <module>facade</module>
        <module>app</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <junit.jupiter.version>5.11.4</junit.jupiter.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>${junit.jupiter.version}</version>
                <scope>test</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.14.1</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.5.4</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-resources-plugin</artifactId>
                    <version>3.3.1</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-clean-plugin</artifactId>
                    <version>3.4.1</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
```

Explanation:
- Root is both an **aggregator** via `<modules>` and a **parent** because each child POM uses `<parent>`.
- `maven.compiler.release=17` selects the Java API/bytecode target for the compiler.
- JUnit 5 is only used when a child **declares the dependency**; `dependencyManagement` does not automatically add JUnit to all three modules.
- Plugin versions are pinned in `pluginManagement`, avoiding random drift across environments.
- Distinct artifact IDs: `classpath-helper`, `classpath-facade`, `classpath-app`.

### 5.3. `helper/pom.xml` — Complete

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.transitive</groupId>
        <artifactId>classpath-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>classpath-helper</artifactId>
    <packaging>jar</packaging>
</project>
```

The `helper` module declares no external dependencies. Therefore when `facade` needs `helper`, it is a pure Java internal library that Maven can use from the reactor or local repository.

### 5.4. `facade/pom.xml` — Complete

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.transitive</groupId>
        <artifactId>classpath-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>classpath-facade</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>com.example.transitive</groupId>
            <artifactId>classpath-helper</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>
</project>
```

This is a **direct dependency of `facade`**. Because `<scope>` is omitted, the default scope is `compile`, making `helper` appear on `facade`'s compile/test/runtime classpaths and allowing it to **propagate to `app`**.

If `facade` changed `<scope>` to `runtime`, `facade`'s own Java code directly importing the `helper` class would **fail to compile**, because runtime dependencies are not on the main compile classpath. Do not tweak scopes to "shrink the tree" without checking source usage.

### 5.5. `app/pom.xml` — Complete, Intentionally Using Transitive Dependency

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.transitive</groupId>
        <artifactId>classpath-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>classpath-app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>com.example.transitive</groupId>
            <artifactId>classpath-facade</artifactId>
            <version>${project.version}</version>
        </dependency>

        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
        </dependency>
    </dependencies>
</project>
```

**Notice:** `classpath-app` does NOT declare `classpath-helper`. This is intentional so you can see the transitive dependency. JUnit has `test` scope managed in root `dependencyManagement`; it is not a main runtime library.

This app POM is **runnable in the example**, but **not yet best practice** since the app's source code directly uses a class from `helper`. We will fix it after observing.

### 5.6. `helper/src/main/java/com/example/transitive/helper/TextNormalizer.java`

```java
package com.example.transitive.helper;

import java.util.Locale;

public final class TextNormalizer {

    private TextNormalizer() {
    }

    public static String upper(String text) {
        if (text == null || text.isBlank()) {
            return "GUEST";
        }
        return text.strip().toUpperCase(Locale.ROOT);
    }
}
```

Java 17 compilable. `Locale.ROOT` avoids uppercase differences caused by the machine's default locale.

### 5.7. `facade/src/main/java/com/example/transitive/facade/GreetingService.java`

```java
package com.example.transitive.facade;

import com.example.transitive.helper.TextNormalizer;

public final class GreetingService {

    public String hello(String name) {
        return "Hello, " + TextNormalizer.upper(name) + "!";
    }
}
```

`facade` **actually uses `helper`**, so declaring `helper` in `facade/pom.xml` is valid and necessary. This is not a redundant dependency created just to fake a diagram.

### 5.8. `app/src/main/java/com/example/transitive/app/Main.java`

```java
package com.example.transitive.app;

import com.example.transitive.facade.GreetingService;
import com.example.transitive.helper.TextNormalizer;

public final class Main {

    private Main() {
    }

    public static void main(String[] args) {
        GreetingService greeter = new GreetingService();
        System.out.println(greeter.hello(" maven "));
        System.out.println(
                "Transitive API: " + TextNormalizer.upper(" Java "));
    }
}
```

**Key experimental point:** `Main` directly imports `TextNormalizer` from **`helper`**, yet the app POM only declares `facade`. Maven still lets the compiler see `helper` because `compile → compile` propagates transitively.

This demonstrates:
- **Being able to compile** does not mean declared dependencies are **correct and complete**;
- `app` is currently **coupled directly to the `helper` API** without `app`'s POM reflecting it;
- If `facade` changes its implementation or makes `helper` optional, `app` may stop compiling even though `app` source did not change.

### 5.9. `app/src/test/java/com/example/transitive/app/MainTest.java`

```java
package com.example.transitive.app;

import com.example.transitive.facade.GreetingService;
import com.example.transitive.helper.TextNormalizer;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MainTest {

    @Test
    void greeterUsesHelper() {
        assertEquals(
                "Hello, MAVEN!",
                new GreetingService().hello(" maven "));
    }

    @Test
    void appCanReachTransitiveType() {
        assertEquals("JAVA", TextNormalizer.upper(" Java "));
    }

    @Test
    void blanksAreNormalized() {
        assertEquals("GUEST", TextNormalizer.upper(" "));
    }
}
```

These three JUnit Jupiter tests **intentionally use transitive `helper`** right inside test source, letting you see `helper` appear on the test classpath. JUnit is in `test` scope only; it is not a main application dependency. Expect **3 tests, 0 failures/errors** if build and resolution succeed.

## 6. Building the Reactor and Running Java

### 6.1. Building from Root

From the `classpath-lab` directory:

```bash
mvn -B -ntp clean install
```

Why choose `install` instead of just `package` in this lesson?
- `package` is enough to build the reactor and create JARs;
- `install` **also puts `helper`/`facade`/`app` artifacts into the local Maven repository**;
- The `dependency:tree` and `dependency:build-classpath` experiments run **standalone** against the `app` POM in later steps will be able to resolve `helper`/`facade` from the local repository.

**Do not confuse `mvn install` with `mvn deploy`:** `install` only writes to the machine's local repository and does not push artifacts remotely.

The Maven reactor will order **helper → facade → app** due to dependency relationships, not merely because of the order in `<modules>`. The root `pom` packaging participates in the reactor without producing a Java app JAR.

If the parent/local repo does not yet have the Maven plugins or JUnit, the first run may require network access. If dependencies are missing due to offline/repository policy, that is a **resolution error**, not evidence that transitivity failed.

### 6.2. Expected Artifacts

```text
helper/target/classpath-helper-1.0.0.jar
facade/target/classpath-facade-1.0.0.jar
app/target/classpath-app-1.0.0.jar
app/target/surefire-reports/
```

The `app` JAR **does not automatically contain bytecode from `helper` or `facade`**. A standard Maven JAR normally contains only the classes/resources of the `app` module. Transitive libraries live in **separate JARs**, unless you explicitly use Shade/Assembly/another packaging mechanism.

### 6.3. Running with Target Directory Classpath — Linux/macOS

```bash
java -cp "app/target/classes:facade/target/classes:helper/target/classes" \
  com.example.transitive.app.Main
```

### 6.4. Running with Target Directory Classpath — Windows

```powershell
java -cp "app/target/classes;facade/target/classes;helper/target/classes" `
  com.example.transitive.app.Main
```

Classpath separators:
- Linux/macOS: colon `:`;
- Windows: semicolon `;`.

**Exact stdout of Java Main:**

```text
Hello, MAVEN!
Transitive API: JAVA
```

This is the program's output, **not the entire Maven build log**. The Java version chosen to run must be compatible with the bytecode produced by the Compiler Plugin.

### 6.5. Why Must the Run Command List All Three Modules?

`Main.class` is in `app/target/classes`. `GreetingService.class` is in `facade/target/classes`. `TextNormalizer.class` is in `helper/target/classes`.

When the JVM reads bytecode, it can find classes from entries on the **runtime classpath**. The fact that `app` declares a dependency in its POM is not information that `java -cp` automatically reads; the Java launcher does not read `pom.xml`.

**A successful reactor build only means the Maven compiler/test runner used the appropriate classpath during the build.** When running the application yourself, you must construct the runtime classpath using JARs, class directories, a launcher, or an appropriate packaging mode.

## 7. Reading `dependency:tree` and Distinguishing Direct vs. Transitive

Maven Dependency Plugin provides the `tree` goal. After running `mvn clean install` from root, run:

```bash
mvn -B -ntp -f app/pom.xml \
  org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree
```

Key point: `-f app/pom.xml` selects the **app project**; Maven still resolves parent via `../pom.xml`; the `helper`/`facade` artifacts were already installed into the local repository in the previous step.

Compact representation **illustrating relevant branches**, not mimicking full output:

```text
com.example.transitive:classpath-app:jar:1.0.0
+- com.example.transitive:classpath-facade:jar:1.0.0:compile
|  \- com.example.transitive:classpath-helper:jar:1.0.0:compile
\- org.junit.jupiter:junit-jupiter:jar:5.11.4:test
   \- ... other JUnit test dependencies ...
```

Reading line by line:
- `classpath-app` is the root project of the tree.
- `classpath-facade` is **directly under `app`**: direct compile dependency.
- `classpath-helper` is **under `facade`**: transitive compile dependency.
- `junit-jupiter` is directly under `app`: direct **test** dependency.
- Other transitive JUnit artifacts may also appear under the test branch; they are neither errors nor main runtime libraries.

A dependency may appear in `tree` yet **not be on the classpath you are asking about**—for example, JUnit test artifacts do not go onto the production runtime classpath.

### 7.1. Using a Scope Filter

```bash
mvn -B -ntp -f app/pom.xml \
  org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree \
  -Dscope=compile
```

Try `-Dscope=runtime` and `-Dscope=test` to understand scope filtering on the dependency tree. However, **a tree scope filter is not absolute proof of the JAR order on a JVM classpath**. To observe the actual file list, perform Section 8.

### 7.2. Using `verbose` to See Omitted Nodes

```bash
mvn -B -ntp -f app/pom.xml \
  org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree \
  -Dverbose=true
```

In Maven Dependency Plugin 3.10.0, `verbose` displays nodes omitted due to version conflicts/duplicates, depending on the tree. **Do not take output from an older `tree` plugin version and apply the exact same interpretation across every version.**

### 7.3. Exporting the Tree as a Structured File

```bash
mvn -B -ntp -f app/pom.xml \
  org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree \
  -DoutputType=json -DoutputFile=target/dependency-tree.json
```

Dependency Plugin since version 3.7.0 supports JSON output. The file is created under the `app` project when a relative path is resolved against the project basedir. Useful for CI analysis/diff, though the schema/tree representation should still be verified on your actual version.

## 8. Exporting the Real Runtime Classpath with Maven Dependency Plugin

`dependency:tree` describes the **graph**; `dependency:build-classpath` outputs **the JAR paths from the local Maven repository**.

After installing the reactor:

```bash
mvn -B -ntp -f app/pom.xml \
  org.apache.maven.plugins:maven-dependency-plugin:3.10.0:build-classpath \
  -DincludeScope=runtime \
  -Dmdep.outputFile=target/runtime-classpath.txt
```

**This is a Dependency Plugin 3.10.0 command.** According to documentation, `includeScope=runtime` includes dependencies with effective scope `compile` **and** `runtime`, while excluding `test`-only dependencies. `mdep.outputFile` saves the classpath text to a file.

Read on Linux/macOS:

```bash
cat app/target/runtime-classpath.txt
```

Or Windows PowerShell:

```powershell
Get-Content -Raw "app/target/runtime-classpath.txt"
```

**Illustrative result on Linux, shortened for readability:**

```text
/home/student/.m2/repository/com/example/transitive/classpath-facade/1.0.0/classpath-facade-1.0.0.jar:/home/student/.m2/repository/com/example/transitive/classpath-helper/1.0.0/classpath-helper-1.0.0.jar
```

Entry order and the actual local repository path may vary; do not hard-code `/home/student`. On Windows, paths use `\` and entries are separated by `;`.

**Observations to draw:**
- Both **facade JAR** and **helper JAR** are placed on the runtime dependency classpath.
- JUnit test-only JARs are not present in the filtered runtime classpath.
- This file **does not automatically include `app/target/classes`**: the goal outputs dependency artifacts, **not** the entire application launcher classpath.

### 8.1. Using the Exported Classpath to Actually Run — Linux/macOS

```bash
CP="$(cat app/target/runtime-classpath.txt)"
java -cp "app/target/classes:$CP" com.example.transitive.app.Main
```

**Expected stdout:**

```text
Hello, MAVEN!
Transitive API: JAVA
```

This command differs from Section 6: instead of listing `facade/target/classes` and `helper/target/classes`, we use **the installed JARs** in the local repo that Dependency Plugin just exported. Both approaches are **valid ways to construct a runtime classpath**.

### 8.2. Using the Exported Classpath to Actually Run — PowerShell

```powershell
$cp = (Get-Content -LiteralPath "app/target/runtime-classpath.txt" -Raw).Trim()
java -cp ("app/target/classes;" + $cp) com.example.transitive.app.Main
```

Because PowerShell needs string concatenation with `+`, this is an actual Java invocation. Do not copy `:` literally from the Linux example onto Windows.

### 8.3. Comparing Compile, Runtime, and Test Classpaths

You can also export:

```bash
mvn -B -ntp -f app/pom.xml \
  org.apache.maven.plugins:maven-dependency-plugin:3.10.0:build-classpath \
  -DincludeScope=compile \
  -Dmdep.outputFile=target/compile-classpath.txt

mvn -B -ntp -f app/pom.xml \
  org.apache.maven.plugins:maven-dependency-plugin:3.10.0:build-classpath \
  -DincludeScope=test \
  -Dmdep.outputFile=target/test-classpath.txt
```

For the demo:
- **Compile:** facade + helper; test-only JUnit is absent.
- **Runtime:** facade + helper; test-only JUnit is absent.
- **Test:** facade + helper + JUnit and related test dependencies.
- **Provided** enters compile/test but **not** runtime.
- **Runtime-only** enters runtime/test but **not** main compile.

**This is a dependency-artifact path export, not the full compiler/test runner classpath of each plugin.** Surefire also uses `app/target/test-classes`, `app/target/classes`, provider/launcher dependencies, and its own classloader setup. To prove the classpath of a specific test JVM, inspect the actual Surefire/JVM configuration and logs.

### 8.4. Why Not Use Effective POM as a "Classpath"?

`help:effective-pom` shows the model merged from parent/profiles/config, but does not output the list of resolved JAR files used when the Java launcher runs. `dependency:tree` shows the resolved graph; `dependency:build-classpath` exports paths; `java -cp` is the classpath **you actually pass to the real JVM**.

These three things have distinct meanings and must be cross-checked properly.

## 9. Intentionally Omitting `helper` from the Runtime Classpath

To understand why "Maven sees the dependency" is not enough, try on Linux/macOS:

```bash
java -cp "app/target/classes:facade/target/classes" \
  com.example.transitive.app.Main
```

**Neither `helper/target/classes` nor the helper JAR is included.**

What can happen:
- The JVM finds `Main` and `GreetingService`;
- When `GreetingService.hello()` calls `TextNormalizer.upper(...)`, the JVM cannot load `TextNormalizer`;
- The process terminates with `NoClassDefFoundError` (often with `ClassNotFoundException` as its cause).

Typical message:

```text
java.lang.NoClassDefFoundError:
    com/example/transitive/helper/TextNormalizer
```

**This is an illustrative error snippet**; the full stacktrace and line numbers may vary depending on JDK and execution environment. The program can fail before printing `Hello, MAVEN!`, because the call to `helper` happens before the first line is written.

**Lesson:** Maven resolves transitive dependencies **within Maven goals**. When manually starting a Java process with `java -cp`, there is no magic that automatically reads the POM. If you run without the paths Maven resolved, you can hit `ClassNotFoundException`/`NoClassDefFoundError` even though the Maven build and tests all succeeded.

### 9.1. Difference Between `ClassNotFoundException` and `NoClassDefFoundError`

- **ClassNotFoundException** typically occurs when code/classloader explicitly tries to load a class by name, such as `Class.forName("...")`, and the classloader cannot find it.
- **NoClassDefFoundError** is a `LinkageError` thrown when the JVM needs the definition of a class that was known at compile/link time but cannot find or define it at runtime; it may have `ClassNotFoundException` as its cause.

Do not conclude "missing JAR" for every `NoClassDefFoundError`: it can also stem from class initialization errors or classloader isolation. Inspect the full stacktrace/cause before editing the POM.

## 10. Using `dependency:analyze` to Detect "Used Undeclared"

Maven Dependency Plugin has the `dependency:analyze` goal: it analyzes bytecode/test bytecode to find:
- **Used declared**: code uses an artifact that is directly declared.
- **Used undeclared**: code uses a class from an artifact not directly declared.
- **Unused declared**: an artifact is declared, but the analyzer detects no static usage.

After building/installing the reactor, run:

```bash
mvn -B -ntp -f app/pom.xml \
  org.apache.maven.plugins:maven-dependency-plugin:3.10.0:analyze
```

For the demo app, because `Main` and `MainTest` **import `TextNormalizer` directly**, a notable warning entry will be:

```text
Used undeclared dependencies found:
   com.example.transitive:classpath-helper:jar:1.0.0:compile
```

This is a **shortened illustrative report excerpt**. The goal may also print warnings about JUnit aggregator/transitive artifacts because the analyzer inspects at the **bytecode level** and does not completely understand reflection, service loaders, code generation, annotation processing, or all runtime behavior.

**Do not run `dependency:analyze` and blindly delete every dependency reported as unused.** A dependency may be used via reflection, `ServiceLoader`, configuration, JNI, or resource loading. Verify before removing.

### 10.1. Why Is "Working via Transitive Dependency" Still a Design Flaw?

Suppose a new version of `facade` changes its implementation:
- `facade` no longer uses `helper`; it removes the `helper` dependency;
- `app` source **still imports `TextNormalizer`**;
- `app` no longer receives `helper` transitively from Maven;
- `app` fails to compile even though `app`'s source code did not change.

**Because `app` directly references a public class from `helper`, `app` should declare `helper` directly.** This is recommended directly in the Apache Maven Dependency Mechanism Guide.

Transitive dependencies remain very useful: an internal library can invoke private implementation dependencies that consumers do not need to know about. The rule is **directly declare the dependencies that the module's own source directly uses**, not to copy every transitive dependency into the POM.

## 11. Fixing the App POM: Making `helper` a Direct Dependency

In `app/pom.xml`, add **one dependency** inside the existing `<dependencies>`:

```xml
<dependency>
    <groupId>com.example.transitive</groupId>
    <artifactId>classpath-helper</artifactId>
    <version>${project.version}</version>
</dependency>
```

**This is an XML fragment, not a standalone POM.** Do not delete `facade` or JUnit when adding it.

After editing, `app`'s dependencies section becomes:

```xml
<dependencies>
    <dependency>
        <groupId>com.example.transitive</groupId>
        <artifactId>classpath-facade</artifactId>
        <version>${project.version}</version>
    </dependency>
    <dependency>
        <groupId>com.example.transitive</groupId>
        <artifactId>classpath-helper</artifactId>
        <version>${project.version}</version>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
    </dependency>
</dependencies>
```

Now both `facade` and `helper` are **direct dependencies of `app`**. Maven may still note a duplicate transitive path under `facade` in the verbose tree, but it selects one artifact version for the classpath per mediation rules, **without loading two copies of `helper-1.0.0.jar` just because two identical paths exist**.

### 11.1. Build, Re-read the Tree and Analysis

```bash
mvn -B -ntp clean install

mvn -B -ntp -f app/pom.xml \
  org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree \
  -Dverbose=true

mvn -B -ntp -f app/pom.xml \
  org.apache.maven.plugins:maven-dependency-plugin:3.10.0:analyze
```

For `helper`, the **used undeclared** entry should now disappear, since `app` now declares `helper` directly. Unrelated warnings may remain (especially for JUnit artifacts); evaluate them according to actual source usage and analyzer limitations.

### 11.2. Comparing the Classpath Before/After

Even though the POM now adds `helper` directly, **the runtime classpath needs the same `helper:1.0.0` artifact**, not an extra copy of `helper`, because the current version is identical.

Before diagram:

```text
app
└── facade:1.0.0
    └── helper:1.0.0
```

After diagram:

```text
app
├── facade:1.0.0
│   └── helper:1.0.0 (omitted for duplicate if verbose tree shows it)
└── helper:1.0.0 (direct)
```

**What changed is the explicitness and resilience of the dependency contract**, not necessarily the set of JARs loaded by Java. If `facade` drops `helper` in the future, `app` still resolves `helper` directly.

## 12. Scope Propagation Determines Which Classpath Contains the JAR

Maven has important scopes:

| Scope in `app` | Main compile | Test compile/run | Runtime | Propagates to consumer? |
| --- | --- | --- | --- | --- |
| `compile` | Yes | Yes | Yes | Yes, per rules |
| `provided` | Yes | Yes | No | Not via normal transitivity |
| `runtime` | No | Yes | Yes | Yes, per rules |
| `test` | No | Yes | No | No |
| `system` | Yes | Yes | Environment/path dependent | No; should be avoided |
| `import` | Not a classpath scope | Only for BOM POM in `dependencyManagement` | Not a direct JAR | N/A |

In the table, "Yes" considers a **direct** dependency with that scope in the project being examined. For a transitive dependency, the resulting scope depends on **both the first edge's scope and the inner dependency's scope**.

### 12.1. Scope Propagation Matrix (Condensed from Maven Guide)

Suppose `app` depends on `facade` with the scope in the left column, and `facade` depends on `helper` with the scope in the top row:

| Scope of `app` → `facade` | `helper` compile | `helper` provided | `helper` runtime | `helper` test |
| --- | --- | --- | --- | --- |
| `compile` | `compile` | Omitted | `runtime` | Omitted |
| `provided` | `provided` | Omitted | `provided` | Omitted |
| `runtime` | `runtime` | Omitted | `runtime` | Omitted |
| `test` | `test` | Omitted | `test` | Omitted |

From this:
- `app → facade:compile`, `facade → helper:compile` → `helper` is in **`app`'s compile/test/runtime**.
- `app → facade:compile`, `facade → helper:runtime` → `helper` is in **runtime/test**, not main compile.
- `app → facade:compile`, `facade → helper:provided` → `helper` is **omitted from `app`'s transitive dependencies**.
- `app → facade:test`, `facade → helper:compile` → `helper` is test-only in `app`.

**Do not look only at `helper`'s `<scope>` in `facade`'s POM and conclude its scope in `app`.** Follow the entire edge chain and mediation rules.

### 12.2. `provided` Scope Is Not "Runtime Magically Downloads"

`provided` means compile/test see the artifact, while another runtime environment **must provide** it—for example, a servlet container providing the Servlet API. If running `java -cp` without that JAR, the class is still missing. `provided` does not install the dependency onto a server automatically.

### 12.3. `runtime` Scope Cannot Compile Code That Directly Imports the API

If you change `app`'s direct `classpath-helper` dependency from `compile` to `runtime` while `Main` directly imports `TextNormalizer`, the compiler may report package/class not found if no other compile path exists. This is a **scope experiment**, not a way to fix a dependency contract.

## 13. Optional and Exclusions: Dependencies Can Disappear

### 13.1. Optional Dependency

In `facade/pom.xml`, if you change `helper` to:

```xml
<dependency>
    <groupId>com.example.transitive</groupId>
    <artifactId>classpath-helper</artifactId>
    <version>${project.version}</version>
    <optional>true</optional>
</dependency>
```

`facade` **still compiles** because inside `facade` itself it has the `helper` dependency. However, an `app` depending on `facade` **does not automatically receive `helper` transitively** across the optional edge.

If `app` **has not yet** declared `helper` directly and `Main` imports `TextNormalizer`, `app`'s build can fail. If direct `helper` was already added as in Section 11, `app` still has `helper` because it explicitly declared it.

This is a simulated example to understand `optional`. **Do not mark `helper` optional in a real library if `facade`'s public behavior always requires `helper` at runtime** without designing a mechanism to supply the corresponding implementation.

### 13.2. Exclusions

If `app` wants to exclude `helper` along the path through `facade`, it can write:

```xml
<dependency>
    <groupId>com.example.transitive</groupId>
    <artifactId>classpath-facade</artifactId>
    <version>${project.version}</version>
    <exclusions>
        <exclusion>
            <groupId>com.example.transitive</groupId>
            <artifactId>classpath-helper</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

**This is a replacement fragment for the `facade` dependency, not a complete POM.** If `app` **does not have a direct `helper`**, `Main` compilation can fail because of importing `helper`; if `app` has a direct `helper`, the exclusion on the `facade` branch does not remove the direct `helper`.

**An exclusion applies to a specific path**, not as a global ban on an artifact across all branches. Another path can still bring `helper` into the graph. After adding an exclusion, run `dependency:tree`, tests, and a runtime smoke test; do not use an exclusion to "fix a CVE" if the application still requires classes from the old version without a compatible alternative.

## 14. Dependency Mediation: Which Version Actually Wins?

In practice, a graph can contain multiple versions of the same GAV:

```text
app
├── library-a
│   └── common-util:1.2.0
└── library-b
    └── adapter-x
        └── common-util:2.0.0
```

The two paths to `common-util` have different depths:
- `app → library-a → common-util` is depth 2.
- `app → library-b → adapter-x → common-util` is depth 3.

Maven picks the **nearest definition**, so in this conceptual example version **1.2.0** wins, not the highest version **2.0.0**.

If there are two paths to `common-util` **at the same depth**, per the Maven Guide, the branch declared **first in the POM** can determine the winning version. Do not use the order in `~/.m2` or "newer always wins" to guess.

**This is only a conceptual graph**, not the POM of the Java 17 demo. The artifacts `library-a` and `common-util` here do not need to exist.

### 14.1. Direct Declaration for Control and Explicit Contract

If `app` needs compatible version `2.0.0`, it can declare direct `common-util:2.0.0`, making the `app → common-util` path depth 1. However, you must verify API/runtime compatibility before forcing a version, especially if `library-a` was compiled against the 1.x API.

### 14.2. `dependencyManagement` Differs from Adding a Dependency

In a root parent or BOM, `<dependencyManagement>` manages version/scope/exclusions for dependencies that are used. It **does not automatically place a library onto the classpath**.

Example fragment managing `helper`'s version:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.transitive</groupId>
            <artifactId>classpath-helper</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

The illustrative fragment above has only one entry; the full root POM in this lesson already has `<dependencyManagement>` for JUnit, so **add the entry into the existing `<dependencies>` rather than creating two `<dependencyManagement>` blocks**.

If `app`'s source uses `TextNormalizer` directly, `app` should still have a **direct dependency**. `dependencyManagement` manages the version; it does not replace declaring that "`app` uses `helper`."

### 14.3. BOM Import Is Not on the Runtime Classpath

A BOM is typically a POM imported via:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>example-bom</artifactId>
    <version>1.0.0</version>
    <type>pom</type>
    <scope>import</scope>
</dependency>
```

**This is an illustrative fragment placed inside `<dependencyManagement><dependencies>`, not a regular dependency outside.** A BOM `import` provides version management, **not a Java JAR containing classes to load at runtime**.

## 15. Why Does the Real Classpath Differ Between Maven Compile and Java Run?

### 15.1. In the Maven Compiler

Compiler Plugin receives source roots, dependency artifacts matching compile scope, compiler options/JDK target, and potentially separate module paths or annotation processor paths. Maven orchestrates **the goal's classpath**; the user does not write out every JAR in the shell.

### 15.2. In Surefire/Failsafe

The test classpath can contain:
- `target/test-classes`;
- `target/classes`;
- Dependencies with scopes `test`, `compile`, `runtime`, and `provided` per scope rules;
- Provider/launcher classes managed by the test plugin;
- JVM fork/classloader options.

**Do not assume you know every entry on the test JVM classpath solely from `dependency:build-classpath -DincludeScope=test`.** That is a dependency-artifact view; Surefire also manages classes directories and the provider process.

### 15.3. In `java -cp`

The Java launcher only sees entries you explicitly supply. If an app JAR is created by the standard Maven JAR Plugin, transitive dependencies are **not automatically embedded inside the JAR**. You may need:
- `java -cp "app.jar:facade.jar:helper.jar" Main`;
- A plugin supporting packaging/executable distribution;
- A framework launcher;
- Maven exec goal;
- A configured manifest `Class-Path`; or
- An uber/fat JAR created by Shade/Assembly when truly needed.

Do not confuse **dependencies resolved in Maven** with **the classpath inside a Docker image, server startup script, or actual Java process**. When runtime fails, inspect the actual command/process/container being used, not just the POM.

### 15.4. JPMS Module Path

The example uses the traditional classpath, without `module-info.java`. Java 9+ has the **module path**, and Maven plugins can handle JPMS differently from the classpath. When a project uses named modules, inspect the module graph, module names, and compiler/test runtime options; do not apply the `-cp` pattern from this lesson directly to a JPMS project without adjustment.

## 16. Commands to Find Out Which Project Has Which Classpath

From the reactor root:

```bash
mvn -B -ntp -pl :classpath-app -am clean verify
```

`-pl :classpath-app` selects the App module; `-am` builds the required upstream projects in the same reactor. Useful when `helper`/`facade` have not been installed into the local repository and you want to build from source together.

**However, after `verify`, running the app POM standalone with `dependency:tree` is not guaranteed to resolve sibling JARs from the local repository.** The `-f app/pom.xml` experiments in Sections 7–10 require having run `mvn clean install` beforehand, or having a repository containing the corresponding artifacts.

### 16.1. Common Inspection Modes

| Question | Command / check |
| --- | --- |
| Which direct/transitive dependencies are chosen for `app`? | `mvn -f app/pom.xml dependency:tree` |
| What are `app`'s runtime dependency JAR paths? | `dependency:build-classpath -DincludeScope=runtime` |
| Does `app` code directly use an undeclared dependency? | `dependency:analyze` |
| Why is a class missing when running Java? | Print `java -cp`, check real paths/files, stacktrace |
| Which Maven plugin builds the classpath? | Compiler/Surefire Plugin configuration, build INFO/debug log |
| Which module must build first? | Reactor Summary / dependency graph |
| Which version won a conflict? | `dependency:tree -Dverbose=true`, effective management |
| Is the artifact installed locally? | `mvn install`, check exact local repo/GAV |

If `mvn -f app/pom.xml dependency:tree` fails because sibling artifacts are missing while full reactor `verify` passes, **that may just be the difference between reactor resolution and local repository availability**. Do not use `scope=system` or hard-code absolute JAR paths to hide the error.

## 17. Common Errors and Diagnostic Guidance

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `app` compiles despite missing direct `helper` | `helper` is transitive via `facade` | Declare `helper` directly if importing its API |
| `app` compile fails after `facade` upgrade | `facade` dropped/changed `helper` dependency | Restore direct `helper` per contract |
| `NoClassDefFoundError` on `java -cp` | Missing `helper` JAR/classes at runtime | Supply proper runtime paths |
| `ClassNotFoundException` with reflection | Classloader/classpath missing class by name | Check process launcher and artifact |
| Unit tests pass, `java` fails | Surefire has full test classpath, runtime launcher misses JAR | Compare test vs runtime classpaths |
| `dependency:tree` shows JUnit | JUnit belongs to test scope | Do not treat it as a runtime dependency |
| Runtime-only library fails compile when imported | `runtime` is not on main compile classpath | Use `compile` scope if source imports it |
| Container does not supply `provided` dependency | `provided` is excluded from app runtime classpath | Check container/server classpath |
| Optional `helper` disappears in `app` | `facade` marked `helper` optional | Declare `helper` directly if needed |
| Exclusion causes failure | Excluded an artifact actually used by code | Remove exclusion or add valid dependency |
| Conflict picks an "older" version | Nearest definition / tie-first | Inspect tree and version mediation |
| BOM present but class still missing | BOM only manages versions | Declare the real dependency |
| `dependency:analyze` reports used undeclared | `app` imports `helper` transitively | Add direct `helper` |
| Analyzer reports unused but code uses reflection | Bytecode analyzer limitation | Review dynamically and run real tests |
| `build-classpath` does not include `app/target/classes` | Goal prints dependency artifacts only | Append project classes dir when running |
| `build-classpath` fails on standalone `app` | Sibling artifacts not installed | Run reactor `install` first |
| Unix command fails on Windows | Used `:` instead of `;` in classpath | Use PowerShell/Windows syntax |
| JAR is visible in `.m2` but Java still fails | JVM does not read local Maven repo automatically | Add JAR path to `-cp` |
| Created JAR cannot run with `java -jar` | `Main-Class`/packaging not configured | Use `java -cp` or suitable packaging |
| Two versions of same artifact in graph | Mediation and omitted nodes | Read verbose tree; do not assume latest wins |
| `DependencyResolutionException` | Wrong GAV/repo/network/auth | Check Maven repositories/settings; do not tweak Java classpath blindly |
| Plugin classpath differs from project | Plugins have separate dependencies | Do not confuse plugin resolution with app runtime |

### Effective Debugging Order

1. Record source commit, `mvn -version`, Java version.
2. Inspect dependencies of the exact **app project**, not the root aggregator if asking about `app`.
3. Run `dependency:tree` (add verbose if conflicts/omissions exist).
4. Verify scopes on each edge as well as `optional`/`exclusions`.
5. Run `dependency:build-classpath -DincludeScope=runtime` after dependencies exist in the local repo.
6. Verify the JAR files at those paths actually exist.
7. Run `java -cp` with the exported classpath + `app`'s classes.
8. If it fails, distinguish resolver error, compile error, and runtime linkage/initialization.
9. Run `dependency:analyze` to find imports of undeclared dependencies.
10. Add direct dependencies in the right place; do not blindly copy all transitives into `app`.
11. Run clean build/tests and a runtime smoke test.
12. Document the graph, scopes, selected versions, and actual `-cp`.

## 18. Advanced Exercises

### Exercise 1 — Reading the Current Tree

From the tree `app → facade:compile → helper:compile`, determine:
- Direct dependencies of `app`?
- Transitive dependency?
- Is `helper` on the compile, test, and runtime classpaths?

**Answer:** `facade` is direct; `helper` is transitive; `helper` is effectively `compile`, so it is on all three. `app`'s JUnit is a **direct test dependency**, present only on the test classpath.

### Exercise 2 — Predicting Stdout

`Main` calls `GreetingService` and `TextNormalizer`. With the right classpath, output:

```text
Hello, MAVEN!
Transitive API: JAVA
```

Do not add extra spaces or periods. This is the output of the Java code in Section 5, not the Maven build log.

### Exercise 3 — Omitting `helper` from Java Runtime

Run `java -cp` without `helper/target/classes`. Predict what happens.

**Answer:** `NoClassDefFoundError` or a related linkage error when runtime needs `TextNormalizer`. Inspect the cause to confirm which artifact is missing.

### Exercise 4 — `facade` Makes `helper` Optional

`app` has not declared `helper`. `Main` still imports `helper`. Predict what changes.

**Answer:** `helper` does not propagate to `app`, so `app` compilation can fail. If `app` declares `helper` directly, it still gets `helper`.

### Exercise 5 — Runtime Scope

`facade` changes `helper`'s scope to `runtime`, while `facade` source still imports `TextNormalizer`. Can `facade` still compile?

**Answer:** `helper` is not on `facade`'s main compile classpath from this runtime edge, so compilation fails unless another compile path exists.

### Exercise 6 — Dependency Mediation

`app` receives `common-util:1.2.0` at depth 2 and `common-util:2.0.0` at depth 3. Which version is chosen?

**Answer:** 1.2.0 per nearest definition. On equal depth, first declaration wins per rules; not latest wins.

### Exercise 7 — BOM Import

A BOM manages `helper:1.0.0`. `app` does not declare `helper` and does not receive `helper` from transitive branches. Does `app` get the `helper` JAR?

**Answer:** No. `dependencyManagement`/BOM manages versions; **it does not automatically add dependencies**.

### Exercise 8 — Used Undeclared

`app` source imports `TextNormalizer` directly, while only declaring `facade`. What may `dependency:analyze` warn?

**Answer:** `helper` is `used undeclared`. Fix by declaring `helper` directly and re-testing.

### Exercise 9 — Test-Only Dependency

Try importing `org.junit.jupiter.api.Test` inside `src/main/java` when `app` only has JUnit in `test` scope. Does it compile?

**Answer:** Test-scope JUnit is not on the main compile classpath; main code importing it fails. Do not change JUnit to `compile` just to work around misplaced tests.

### Exercise 10 — Generating Runtime Classpath with Maven

Run `dependency:build-classpath` with `includeScope=runtime`. Why does the output file not contain `app/target/classes`?

**Answer:** The plugin builds dependency-artifact paths, not the full Java launcher classpath. You must append the project's classes directory.

### Exercise 11 — Difference Between Maven Reactor and Standalone App

Root build `mvn clean verify` succeeds, but `mvn -f app/pom.xml dependency:build-classpath` fails because `facade`/`helper` JARs are absent from the local repo. How to fix?

**Answer:** Run `mvn clean install` from root to install sibling artifacts; or keep build and resolution within the appropriate reactor.

### Exercise 12 — Fixing the Design Properly

After adding direct `helper` to `app`, must the `helper` JAR appear twice on the runtime classpath?

**Answer:** No. Maven mediation/duplicate omission produces a single set of selected artifacts; changing declaration paths does not create two copies of the same version.

### Exercise 13 — Scope Matrix

`app` has `facade` as `compile`, and `facade` has `helper` as `runtime`. On which of `app`'s classpaths does `helper` appear?

**Answer:** `helper` is effectively `runtime`; it is on `app`'s runtime/test classpaths, not main compile. If `app` code directly imports `helper`, a direct `compile` dependency is needed.

### Exercise 14 — Plugin Dependency

If a Maven plugin needs the `helper` JAR to run a goal, does `helper` automatically appear on `app`'s runtime classpath?

**Answer:** No. A build plugin's dependency classloader is separate from the project dependency classpath.

## 19. Practice Report Template

After running locally on your machine, a report should include:

| Item | Evidence to record |
| --- | --- |
| Environment | Maven/JDK/OS/version |
| Source | Commit/revision or folder snapshot |
| Project root | `classpath-lab` |
| Direct graph | `app` → `facade`; `app` → `junit-jupiter`(test) |
| Transitive graph | `app` → `facade` → `helper` |
| Effective `helper` scope | `compile` |
| Build result | Reactor success, three JUnit tests pass |
| Actual runtime classpath | `build-classpath` output + `app` classes dir |
| Java stdout | Exact two lines |
| Missing-class experiment | `NoClassDefFoundError` and missing class |
| `dependency:analyze` before fix | `helper` used undeclared (expected) |
| POM change | Added direct `helper` to `app` |
| `dependency:tree` after fix | `helper` direct, duplicate transitive route omitted |
| Runtime after fix | Same two stdout lines |
| Scope of conclusion | Local demo, does not reflect all projects with classifiers/JPMS |

**Do not record a specific checksum or JAR path as observed fact** if you have not actually run it on the corresponding machine. Paths shown in this lesson are illustrative.

## 20. End-of-Lesson Checklist

- [ ] Created exact root, `helper`, `facade`, and `app` POMs.
- [ ] Placed Java sources in exact packages and filenames.
- [ ] Understand why `<modules>` differs from `<dependencies>`.
- [ ] Ran `mvn -B -ntp clean install` successfully.
- [ ] Verified `app`'s three JUnit tests.
- [ ] Read `dependency:tree` of the `app` module specifically.
- [ ] Identified `facade` as direct and `helper` as transitive initially.
- [ ] Explained how `compile → compile` propagates `helper`.
- [ ] Distinguished compile/test/runtime classpaths.
- [ ] Exported `build-classpath` with `includeScope=runtime`.
- [ ] Understand the exported file excludes `app/target/classes`.
- [ ] Ran `Main` with full classpath: exact two-line stdout.
- [ ] Omitted `helper` from classpath and understood the class loading error.
- [ ] Ran `dependency:analyze`; understood bytecode analysis limits.
- [ ] Added direct `helper` dependency in `app` POM.
- [ ] Re-ran tree/analyze, verified duplicate omitted.
- [ ] Did not blindly add all transitive dependencies.
- [ ] Understand nearest definition and tie-first on conflicts.
- [ ] Understand `optional`/`exclusions` can cause `helper` to disappear.
- [ ] Understand BOM/`dependencyManagement` only manage versions.
- [ ] Understand plugin classpath and Java runtime classpath differ.
- [ ] Can state differences between Maven reactor and local repository.
- [ ] Do not confuse standard JAR packaging with a fat JAR.
- [ ] Record conditions and evidence before drawing conclusions.

**Conclusion:** A module can compile successfully thanks to **transitive dependencies**: `app → facade → helper`. Maven reads `facade`'s POM and places `helper` into the selected dependency graph/classpaths according to scope rules. However, when running `java -cp`, the JVM sees only the directories/JARs you actually pass at runtime. `dependency:tree` explains **why `helper` was selected**; `dependency:build-classpath` shows **where the dependency JARs live**; running Java verifies **whether the runtime classpath is sufficient**. If `app`'s source directly uses `TextNormalizer`, **declare `helper` directly in `app`** so the dependency contract stays resilient, even if transitivity happens to make the code work today.

## Official References

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Maven Dependency Plugin Goals](https://maven.apache.org/plugins/maven-dependency-plugin/)
- [Apache Maven Dependency Plugin 3.10.0 — dependency:tree](https://maven.apache.org/components/plugins-archives/maven-dependency-plugin-3.10.0/tree-mojo.html)
- [Apache Maven Dependency Plugin 3.10.0 — dependency:build-classpath](https://maven.apache.org/components/plugins-archives/maven-dependency-plugin-3.10.0/build-classpath-mojo.html)
- [Apache Maven Dependency Plugin — dependency:analyze](https://maven.apache.org/plugins/maven-dependency-plugin/analyze-mojo.html)
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven Surefire Plugin Documentation](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [Apache Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/)
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
