# Why is a library present at compile time yet missing at runtime in Maven?

## 1. Symptom: compilation succeeds yet the program fails to run

In a Java project using Maven, you may encounter a situation where:

- `mvn compile` or `mvn clean package` reports `BUILD SUCCESS`.
- The IDE shows no red underlines on third-party library `import` statements.
- Tests may even run and pass.
- Yet when invoking the program from the terminal or deploying the JAR to another environment, the JVM reports an error related to a library class:

```text
java.lang.NoClassDefFoundError: org/apache/commons/lang3/StringUtils
```

Why can the exact same project "have the library at compile time yet lack it at runtime"?

**Compilation and execution use classpaths with different purposes.** Maven can download a JAR and place it on the Java compiler's classpath, yet that does not mean the JAR is automatically embedded in the artifact or placed on the JVM's classpath at runtime.

There are at least two fundamental causes to distinguish:

1. **Launch/packaging omits runtime libraries:** the dependency is properly declared `compile`, yet you run only `java -cp target/classes ...` or copy a "thin JAR" to another machine without its external JARs.
2. **Dependency scope is absent at runtime:** for example, `scope=provided` lets main code compile assuming an execution environment like an application server/container supplies the API/library, yet when run standalone that environment is absent.

Other causes include misusing `scope=test`, altered exclusions or transitive dependencies, differing versions between build/runtime, container-specific classloaders, and packaging/launch-script configuration.

**Diagnostic rule:** before tweaking versions or scopes, identify **which class is missing**, **which classpath was used at compile time**, **which classpath the JVM uses at runtime**, and **which artifacts are delivered to the target environment**.

## 2. How does the compile classpath differ from the runtime classpath?

**Classpath** is the set of directory and JAR paths used to locate Java classes. In Maven, the same POM produces different classpaths:

| Context | Purpose | Typical dependencies included |
| --- | --- | --- |
| Main compile classpath | Compiler resolves imports in `src/main/java` | `compile`, `provided`, `system` |
| Main runtime classpath | JVM runs the main program | `compile` and `runtime` |
| Test compile classpath | Compiles `src/test/java` | Main code, test-needed dependencies, including `test` and eligible `provided` |
| Test runtime classpath | Runs JUnit/test tools | Main classes, test classes, and dependencies needed to run tests |
| Plugin classpath | Runs Maven plugin goals | Plugin's own dependencies, not equivalent to application dependencies |

The table describes standard Maven 3.x handling. Individual plugins, application servers, or packaging styles can alter classloader details. Crucially, **main compile**, **main runtime**, and **test** are not the same set.

Typical flow:

```text
pom.xml
  |
  +-- dependency A: compile
  +-- dependency B: provided
  +-- dependency C: runtime
  +-- dependency D: test
  |
  +--> mvn compile
  |       target/classes
  |       classpath: A + B (+ system if present)
  |
  +--> mvn test
  |       target/test-classes
  |       test classpath: A + B + C + D per Maven
  |
  +--> mvn package
  |       target/app.jar
  |       plain JAR: main app classes/resources,
  |       does not auto-embed JARs of A, B, C, D
  |
  +--> run app with full runtime classpath
          A + C provided, B not automatically present,
          D not meant for production runtime
```

**Two distinct kinds of "missing library"**:

- Maven selected A as a runtime dependency, yet how you invoked `java` left A off the classpath → **launch/distribution** error.
- You declared B as `provided`, yet the actual JVM runtime does not supply B → **scope selection or environment assumption** error.

## 3. Understanding Maven scopes

A dependency has the form:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.17.0</version>
    <scope>compile</scope>
</dependency>
```

This is a child snippet of `<dependencies>` in the POM. If `<scope>` is omitted entirely, Maven defaults to `compile`.

| Scope | Present when compiling main code? | Present on Maven's normal runtime classpath? | Meaning |
| --- | --- | --- | --- |
| `compile` | Yes | Yes | Library needed both when writing/compiling and running production code |
| `provided` | Yes | Not automatically placed at runtime by Maven | Target environment must supply it |
| `runtime` | Not directly | Yes | Needed only at execution, e.g., an implementation/driver |
| `test` | No | No | Only for compiling/running test code |
| `system` | Yes via JAR file at local machine path | Not managed as a normal runtime dependency | Legacy, poorly reproducible, avoid |
| `import` | No | No | Only imports a `pom`-type BOM inside `dependencyManagement` |

Among these scopes, **`provided` is the classic cause** of *present at compile time, missing at runtime*. However, **`compile` does not guarantee an isolated `java` command has the right classpath**. Maven knows the JAR paths, whereas `java -cp ...` invoked manually does not.

### Can `runtime` scope fix the error?

`runtime` is used when main code does not need to import library classes at compile time while the JVM needs the implementation when running; for example, a JDBC driver loaded via service discovery while the app compiles against `java.sql`. If main source directly imports `org.apache.commons.lang3.StringUtils`, switching Commons Lang to `runtime` will make **compilation fail**, rather than solving the issue.

For server-supplied APIs, `provided` may be right; however, if the application is distributed as a standalone Java program, you normally need `compile` or a clearly verified runtime provisioning mechanism.

## 4. Complete hands-on example: `compile` dependency unseen by direct JVM launch

We use Java 17, Apache Commons Lang, and JUnit Jupiter to reproduce the scenario in a controlled way. No server, container, or external service is needed.

Project structure:

```text
runtime-classpath-lab/
├── pom.xml
└── src/
    ├── main/java/dev/example/
    │   ├── GreetingService.java
    │   └── App.java
    └── test/java/dev/example/
        └── GreetingServiceTest.java
```

### 4.1. Complete POM

File `runtime-classpath-lab/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>runtime-classpath-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <!-- Main code imports Commons Lang classes -->
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>

        <!-- JUnit used only in test code -->
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Important points to read accurately:

- Commons Lang has the default **`compile` scope**, so Maven puts it on both the main compile classpath and Maven's constructed runtime classpath.
- JUnit Jupiter has `test` scope, serving only tests.
- Compiler Plugin is configured for Java 17; Surefire runs JUnit 5; Exec Maven Plugin lets you run the program with the dependency classpath resolved by Maven.
- This is a **plain JAR**, with no Shade/Assembly configuration to embed external JARs.

### 4.2. Production code calling Commons Lang

Create `src/main/java/dev/example/GreetingService.java`:

```java
package dev.example;

import java.util.Locale;
import org.apache.commons.lang3.StringUtils;

public final class GreetingService {
    private GreetingService() {
    }

    public static String greet(String name) {
        if (StringUtils.isBlank(name)) {
            return "Xin chào, khách!";
        }
        String clean = name.strip().toLowerCase(Locale.ROOT);
        return "Xin chào, " + StringUtils.capitalize(clean) + "!";
    }
}
```

Create `src/main/java/dev/example/App.java`:

```java
package dev.example;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(GreetingService.greet("  mAVeN  "));
    }
}
```

The program uses `StringUtils.isBlank` and `StringUtils.capitalize`, which are APIs from `commons-lang3`. The JVM must find `org.apache.commons.lang3.StringUtils` when execution reaches these calls.

### 4.3. JUnit tests

Create `src/test/java/dev/example/GreetingServiceTest.java`:

```java
package dev.example;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingServiceTest {
    @Test
    void normalizesName() {
        assertEquals("Xin chào, Maven!",
                GreetingService.greet("  mAVeN  "));
    }

    @Test
    void blankNameUsesFallback() {
        assertEquals("Xin chào, khách!",
                GreetingService.greet("   "));
    }

    @Test
    void nullNameUsesFallback() {
        assertEquals("Xin chào, khách!",
                GreetingService.greet(null));
    }
}
```

The three tests prove main source works when JUnit/Surefire uses a complete test classpath. `StringUtils.isBlank(null)` returns `true`, so the null case does not crash calling `name.strip()`.

### 4.4. Step one: both compile and tests succeed

From the directory containing `pom.xml`, with JDK 17+ and Maven:

```bash
mvn -version
mvn clean verify
```

Assuming dependencies/plugins download cleanly and there are no errors, Maven compiles, runs **3 JUnit tests**, and creates typical files:

```text
target/classes/dev/example/App.class
target/classes/dev/example/GreetingService.class
target/test-classes/dev/example/GreetingServiceTest.class
target/surefire-reports/
target/runtime-classpath-lab-1.0.0-SNAPSHOT.jar
```

Maven has the Commons Lang JAR in its local repository, typically at:

```text
~/.m2/repository/org/apache/commons/commons-lang3/3.17.0/commons-lang3-3.17.0.jar
```

However, **do not assume the actual path on every machine matches this exactly**: some setups set `localRepository` in settings or pass `-Dmaven.repo.local`. The sample path is illustrative only.

### 4.5. Step two: intentionally running with the wrong classpath

Run the following command:

```bash
java -cp target/classes dev.example.App
```

Here `-cp target/classes` puts only **the project's own classes** on the JVM classpath; Commons Lang is absent. Because `GreetingService.greet` actually calls `StringUtils`, the JVM fails to resolve that class and terminates with an error. Typical symptom on stderr:

```text
java.lang.NoClassDefFoundError: org/apache/commons/lang3/StringUtils
```

Exact stack trace lines, `Caused by` chains, and message prefixes depend on the JDK/JVM; **do not treat the entire stderr text as a fixed string**. This is the expected failure in the exercise, not evidence of a broken POM declaration.

**Analysis:** The compiler found Commons Lang on the compile classpath, while the `java` command above used only `target/classes`. Two **different classpaths** were supplied, producing different outcomes without editing a single line of source code.

### 4.6. Step three: running properly via Maven Exec Plugin

Run:

```bash
mvn -q -Dexec.mainClass=dev.example.App exec:java
```

The `exec:java` goal uses the project's runtime classpath by default; it places the `compile`-scoped `commons-lang3` dependency into the runtime environment. **Exact stdout produced by the application** is:

```text
Xin chào, Maven!
```

There may still be Maven/launcher logs or warnings beyond the application stdout line, depending on version and environment. What matters is that it is **the exact same Java bytecode**, yet the second run's classpath includes the runtime library.

### 4.7. Takeaway from the first experiment

Do not change Commons Lang from `compile` to `provided` or move it to `test` scope to fix this: **the scope in the original POM was already right**. What needs fixing is the launch method or how libraries are distributed.

Comparison:

| Invocation | Commons Lang on runtime classpath? | Outcome |
| --- | --- | --- |
| `mvn clean verify` | Yes when Maven runs tests; compiler also has the library | Compile/test succeeds |
| `java -cp target/classes dev.example.App` | No | Can throw `NoClassDefFoundError` when calling `StringUtils` |
| `mvn -q -Dexec.mainClass=dev.example.App exec:java` | Yes per Maven runtime classpath | Prints `Xin chào, Maven!` |

## 5. Second example: `provided` scope allows compilation while missing at runtime

`provided` is normally used when a library or API will be **supplied by an external runtime environment**, such as the Servlet API inside a compatible servlet container. Maven places the dependency on compile/test classpaths so Java code compiles, yet **does not automatically place it on the project's runtime classpath**.

You can reproduce this using the exact section 4 project, without needing a server:

1. Temporarily change the Commons Lang declaration in the POM to:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.17.0</version>
    <scope>provided</scope>
</dependency>
```

2. Re-run:

```bash
mvn clean verify
```

This **can still succeed, and on the exercise project all 3 tests should pass**, because main code compiles against Commons Lang and Maven's test classpath still includes `provided` dependencies. This is a textbook case making learners think "if tests pass, runtime surely has everything."

3. Run:

```bash
mvn -q -Dexec.mainClass=dev.example.App exec:java
```

Here Exec Maven Plugin defaults to the **runtime classpath**, which excludes `provided` dependencies. Code calling `StringUtils` fails without that library on the runtime classloader. The error typically falls under `NoClassDefFoundError`, and Maven may wrap it in an Exec Plugin failure message.

4. **Restore `compile` scope (or remove `<scope>`)** in the POM after the experiment, then run:

```bash
mvn clean verify
mvn -q -Dexec.mainClass=dev.example.App exec:java
```

The application once again prints:

```text
Xin chào, Maven!
```

Thus `provided` **is not a lighter version of `compile`**. It is a technical commitment: *the system running the program will supply this dependency*. If that commitment is unmet, the class exists at compile time yet is missing at runtime.

### 5.1. When is `provided` the right choice?

An application packaged as a WAR and deployed on a servlet container can use a container-supplied Servlet API with `provided` scope. Not bundling that API in the WAR is then sound design, since the container installs the API at runtime.

However, verify:

- Does the container actually supply the required library/API?
- Is the API version compiled against compatible with the container runtime?
- Does the application server have a specific classloader affecting libraries?
- Does the app run directly with `java -jar`, in an IDE, or inside a configured container?

Never use `provided` for libraries the app needs when the target environment **does not supply them**. For third-party libraries like Commons Lang in a standalone CLI program, default `compile` is usually more appropriate.

## 6. Does the JAR built by Maven contain dependencies?

With a standard `<packaging>jar</packaging>` POM, the Jar Plugin typically packages **the classes and resources in `target/classes`**, without automatically bundling dependency JARs into the output.

Observe:

```bash
jar tf target/runtime-classpath-lab-1.0.0-SNAPSHOT.jar
```

For the sample project, the listing includes paths like:

```text
META-INF/MANIFEST.MF
dev/example/GreetingService.class
dev/example/App.class
```

There may also be `META-INF/maven/...` and other metadata depending on plugins. However, there will **not** be `org/apache/commons/lang3/StringUtils.class` inside a standard JAR. Omitting `StringUtils.class` **does not mean Maven failed to download `commons-lang3`**.

Common terminology:

- **Thin JAR:** holds the project's own code/resources; external libraries must be supplied separately on the classpath.
- **Uber/Fat JAR:** packs dependencies into one artifact or a specialized packaging structure. Requires plugin configuration, handling resource/metadata/service-loader collisions, and checking license constraints.

An example with the Maven Shade Plugin is configuring `maven-shade-plugin` in the POM to build an artifact containing eligible dependencies. Yet `<packaging>jar</packaging>` alone **does not build a fat JAR**. Not every library can be "stuffed into a JAR" without reviewing class/resource loading and licensing.

### 6.1. Why can `java -jar` fail in a different way?

`java -jar target/runtime-classpath-lab-1.0.0-SNAPSHOT.jar` can fail immediately because the JAR **lacks `Main-Class` in its manifest**. That is an entry-point configuration error distinct from a missing dependency.

Even adding `Main-Class: dev.example.App` **does not automatically pack Commons Lang into the JAR**. The JVM uses the classpath/manifest rules configured for JAR execution; knowing the entry point alone is not enough to find external classes.

For the sample exercise, `exec:java` is a simple way, without altering the manifest, to verify that Maven's resolved classpath works.

## 7. Fixing classpath issues when launching the JVM directly

There are three common strategies:

1. Use a dependency-graph-aware runner such as Maven Exec Plugin during development.
2. Distribute the main JAR alongside a `lib/` folder containing runtime dependencies, specifying the right classpath in a launch script or manifest where appropriate.
3. Configure a dependency-bundling packaging format like Shade/Assembly or a framework packager, verifying the artifact and launch mechanism on the target environment.

### 7.1. Building the runtime classpath with Maven Dependency Plugin

Maven Dependency Plugin has the `build-classpath` goal to generate a classpath string from project dependencies. For the sample project, you can run after `mvn clean verify`:

```bash
mvn dependency:build-classpath -Dmdep.outputFile=target/dependency-classpath.txt -DincludeScope=runtime
```

When using a Dependency Plugin version supporting the corresponding `includeScope` parameter, the goal selects the runtime dependency set (including eligible `compile` dependencies). If your environment uses a different plugin configuration, check the docs for that goal rather than assuming all plugin versions accept identical flags. Paths inside the file are actual paths to JARs in the machine's local repository.

On Linux/macOS with Bash or zsh, after inspecting the generated file:

```bash
java -cp "target/classes:$(cat target/dependency-classpath.txt)" dev.example.App
```

On Windows PowerShell, the classpath separator is a semicolon rather than a colon. For example:

```powershell
$dependencies = (Get-Content -Raw target/dependency-classpath.txt).Trim()
java -cp "target/classes;$dependencies" dev.example.App
```

Both examples assume `dependency-classpath.txt` contains full, valid paths for the current OS. Do not copy a classpath file generated on Windows onto Linux and run it verbatim, as separators and paths differ.

**Why does this succeed?** Instead of only `target/classes`, the JVM classpath now includes the Commons Lang JAR needed at runtime. `provided` scope (if you deliberately switched to it) is still omitted from the runtime classpath, consistent with the meaning of `provided`.

### 7.2. Avoid adding the entire local repository

Do not use a recursive wildcard assuming every JAR under `~/.m2/repository` belongs to the application. The local repository holds plugins, test dependencies, multiple versions, and libraries from unrelated projects. Putting all of them on the classpath can mask version conflicts or make the app run on your machine while failing elsewhere.

Maven must resolve the effective dependency graph of the **right project**, and runtime should receive only the relevant artifacts.

## 8. Distinguishing `NoClassDefFoundError`, `ClassNotFoundException`, and `NoSuchMethodError`

Error messages help steer diagnosis:

| Error | Typical meaning | How to investigate |
| --- | --- | --- |
| `NoClassDefFoundError` | JVM needed a class when resolving/linking code, yet could not find/initialize a valid class definition | Check class name in the error and runtime classpath; read `Caused by` |
| `ClassNotFoundException` | Code/API loads a class by name (e.g., `Class.forName`) and the classloader cannot find it | Check class name, driver/provider, and classloader |
| `NoSuchMethodError` | Class was found, yet the expected method signature is absent in the runtime version | Compare compile/runtime versions and dependency mediation |
| `NoSuchFieldError` | Field referenced by compiled code is absent in the runtime class definition | Check actual JAR/version |
| `UnsupportedClassVersionError` | Bytecode was compiled for a newer Java version than the running JVM | Compare `java -version` with compiler target |
| `ExceptionInInitializerError` | Static initialization of the class failed | Read the root cause; do not automatically blame a missing JAR |

Not every `NoClassDefFoundError` is simply "JAR file not found." The class may be loaded by a different classloader, fail during static initialization, or miss an indirect dependency of its own. The stack trace and deeper causes (`Caused by`) distinguish them.

### 8.1. Illustrating `ClassNotFoundException`

The Java snippet below **only illustrates an API** and is not part of the main exercise program:

```java
try {
    Class.forName("org.apache.commons.lang3.StringUtils");
} catch (ClassNotFoundException ex) {
    System.err.println("Runtime could not find class by name");
}
```

When code calls `Class.forName` with a class name absent from the classpath/classloader, the API can throw `ClassNotFoundException`. Conversely, when another class's bytecode directly references a class absent at runtime, `NoClassDefFoundError` is the typical error.

### 8.2. Class exists yet method is missing

If the build compiled against `commons-lang3` version X while runtime picks another JAR with an incompatible API, the classloader can find `StringUtils.class` yet throw `NoSuchMethodError` when calling a newer method. Adding random libraries to the runtime classpath will not reliably fix it; identify which JAR is actually loaded.

## 9. Transitive dependencies: indirect dependencies can go missing

Suppose the application POM has direct dependency A, and A depends on B:

```text
Application
  └── A (compile)
       └── B (compile)
```

Maven normally brings B into the runtime dependency graph. However, the outcome can change if:

- B is declared by A in a scope that does not propagate to consumers under Maven rules.
- B is marked `optional` in library A, so consumers do not receive B automatically.
- The application or a dependency declares `<exclusions>`, dropping B from a graph branch.
- Multiple branches request B at different versions; Maven uses mediation rules to pick one version.
- B exists at compile time in the IDE due to custom settings while missing from the final runtime artifact/classpath.

Example exclusion in a POM (this is a **syntax illustration snippet**; the `com.example` coordinates are not libraries to download):

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>client-a</artifactId>
    <version>1.2.3</version>
    <exclusions>
        <exclusion>
            <groupId>com.example</groupId>
            <artifactId>helper-b</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

Exclusions apply per dependency edge and do not by default ban the artifact across all branches. Removing a JAR that library A still uses at runtime can make the application fail even though the POM is valid and main code compiled cleanly.

How to check:

```bash
mvn dependency:tree
mvn dependency:tree -Dincludes=org.apache.commons:commons-lang3
mvn help:effective-pom
```

Inspect scopes, versions, transitive branches, and version management from parent POMs/BOMs. Never assume Maven "always picks the newest version"; selection depends on graph proximity and applicable version management declarations.

## 10. Why do tests pass yet production still fails?

The test runtime classpath is constructed to serve tests, so it can include:

- Production code's `compile`/`runtime` dependencies.
- `test` dependencies like JUnit, Mockito, AssertJ.
- Certain `provided` dependencies needed during compilation/testing.
- Test classes in `target/test-classes`.

Meanwhile, the production environment contains only what is **delivered to the actual runtime**. Consequently:

1. A `provided` dependency can exist in test runtime while missing from a standalone app's runtime.
2. An IDE may automatically add JARs from launch/test configs, while a Dockerfile or production script forgets to include those JARs.
3. Regular Maven JARs do not bundle dependencies even though tests run with Maven's full classpath.
4. Helper classes in `src/test/java` or resources in `src/test/resources` are not packaged in the main JAR by default.
5. CI or production may use a different JDK or dependency version than a local machine, causing runtime linkage errors.

Proper testing must cover both **build/tests** and **how the final product is launched**. Merely seeing `BUILD SUCCESS` at `package` does not prove the runtime closure (the full set of libraries needed to run) has been distributed.

## 11. Containers, web applications, and classloaders

A subtler cause emerges when the same artifact runs across different environments:

- Servlet containers/app servers typically have their own libraries and classloaders. Container-supplied APIs can use `provided`.
- Spring Boot applications have a repackaging plugin producing an executable JAR with its own internal layout and launcher; you cannot reason about its contents like a plain Maven JAR.
- Maven Shade/Assembly can embed dependencies, yet resource/service-definition merging and class name collisions can make runtime behave differently from the build.
- The Java Module System (JPMS) separates classpath and module path; module access errors or missing modules can cause similar symptoms.

**Do not blindly change every dependency to `compile`** when a container has conflicts. Sometimes the fix is matching the API version supplied by the server, adjusting classloader configuration, or avoiding packaging two incompatible versions simultaneously.

For a standalone Java application, the safer assumption is that **the app's own packaging/deployment workflow must deliver all required dependencies to runtime**.

## 12. Step-by-step diagnostic procedure

When facing "available at compile time, missing at runtime," follow this sequence:

### Step 1: capture the exact error and launch command

Record:

- The missing class/method name.
- The exact invocation command: `java -cp`, `java -jar`, `mvn exec:java`, Docker `ENTRYPOINT`, or application server command.
- JDK, working directory, and every classpath source.
- The full `Caused by` chain, **redacting secrets** before sharing logs.

A `no main manifest attribute` error differs from a missing library; `UnsupportedClassVersionError` differs from a missing class.

### Step 2: check whether Maven resolved the dependency

```bash
mvn -version
mvn help:effective-pom
mvn dependency:tree
```

Check coordinates, version, and effective scope of the library containing the missing class. If `mvn compile` succeeded, the compiler had the JAR, yet you still need to confirm which path Maven selected.

### Step 3: verify whether the scope matches the runtime environment

- Main code imports the library and needs it in a standalone program → usually `compile`.
- Main code does not import the driver, yet needs a runtime implementation → possibly `runtime`.
- Server/container already provides a compatible API → possibly `provided`, after verifying the real runtime.
- JUnit/Mockito used only in tests → `test`.

If a library is `provided` and no server supplies it, that is a scope or distribution design error.

### Step 4: inspect artifact contents and target directories

```bash
mvn clean package
jar tf target/runtime-classpath-lab-1.0.0-SNAPSHOT.jar
```

Do not see the main JAR and assume external JARs are inside. If the app needs a fat JAR, configure the packaging plugin and inspect the produced artifact.

### Step 5: try running with the classpath supplied by Maven

```bash
mvn -q -Dexec.mainClass=dev.example.App exec:java
```

If Maven Exec succeeds while `java -cp target/classes` fails, the difference lies in the launch classpath. If both fail, inspect `provided` scope, the dependency graph, classloaders, and actual versions.

### Step 6: verify in a clean environment

Use a machine/CI/container with the required JDK, reachable repositories, and controlled inputs. Run the exact script/method planned for deployment. Do not rely on JARs or environment variables present only on a developer's laptop.

### Step 7: fix at the right layer and re-run

- **Wrong scope** → fix the POM, check compatibility/server runtime.
- **JVM script lacks classpath** → supply runtime libraries via classpath or appropriate packaging.
- **Missing transitive dependency** → declare explicitly, adjust exclusions/optional appropriately.
- **Incompatible version** → pin/align dependency versions, inspect graph and runtime JARs.
- **Insufficient runtime Java version** → use a matching JVM or compile for a supported target.

Finally, run `mvn clean verify` **and** launch the artifact through the real deployment path.

## 13. Common symptoms and remediation table

| Symptom | First diagnosis | Recommended action |
| --- | --- | --- |
| `mvn compile` succeeds, `java -cp target/classes ...` throws `NoClassDefFoundError` | JVM lacks external libraries | Supply proper runtime classpath or use appropriate packaging |
| `mvn verify` passes, `mvn exec:java` misses a library | `provided` dependency, runtime scope/plugin classpath, or different classloader | Inspect scope in dependency tree, verify real runtime |
| `java -jar` says `no main manifest attribute` | JAR lacks `Main-Class` | Configure manifest/launcher, then still check dependencies |
| `java -jar` has `Main-Class` yet still misses classes | Only entry point was configured, without runtime libraries | Design actual packaging/classpath |
| Tests run in IDE yet fail on deployment | IDE uses a different classpath than script/container | Compare launcher, scope, and distributed JARs |
| `ClassNotFoundException` for JDBC driver name | Driver missing from runtime classpath or wrong class name | Verify driver artifact in `runtime` or `compile` scope as appropriate |
| `NoSuchMethodError` | Runtime JAR differs in API from compile time | Check dependency tree, loaded version/JAR |
| `UnsupportedClassVersionError` | Runtime JDK is too old | Use right JDK or adjust compiler release if code/API allows |
| `NoClassDefFoundError` following static init error | Class failed during initialization | Read root cause in stack trace |
| Commons Lang declared `provided` in standalone CLI app | No runtime supplies Commons Lang | Switch back to `compile` and use proper classpath |
| Missing test classes in main JAR | Default Java packaging omits test classes | Never use test classes as a runtime contract; build a dedicated artifact if needed |
| Build differs between local and CI | Different Maven/JDK/settings/cache | Pin versions, check effective POM and run procedure |

**Avoid:**
- Randomly copying JARs into multiple folders to "try your luck."
- Marking all libraries `provided` to shrink JAR size.
- Fixing things only so the IDE runs, ignoring CI/production runtime.
- Disabling tests or forcing `BUILD SUCCESS` while the actual artifact still fails to run.
- Committing all of `~/.m2/repository` into Git as a classpath management strategy.

## 14. Practice exercises

1. Using `runtime-classpath-lab`, run `mvn clean verify`, locate `App.class`, `GreetingService.class`, the 3-test report, and the product JAR.
2. Run `java -cp target/classes dev.example.App`, and record the missing class name. Why did the compiler find that class while the JVM did not?
3. Run `mvn -q -Dexec.mainClass=dev.example.App exec:java`. Verify the app prints `Xin chào, Maven!` and state what changed between the two invocations.
4. Run `jar tf target/runtime-classpath-lab-1.0.0-SNAPSHOT.jar` to check for Commons Lang inside. Why does not seeing `StringUtils.class` not mean Maven declared the dependency wrongly?
5. Change Commons Lang to `<scope>provided</scope>`, run `mvn clean verify`, and try `exec:java`. Explain why tests pass while runtime lacks the library. Then restore the scope.
6. Compare `provided` with `runtime` and `test`. Which scope fits a JDBC implementation loaded only at runtime? Which fits JUnit?
7. Use Maven Dependency Plugin to generate the runtime classpath and run `java -cp` for your OS. Why is using the project's own resolved classpath better than scanning all JARs under `~/.m2/repository`?
8. Construct a scenario where a transitive dependency B is removed with `<exclusions>`. When can the project still compile yet fail at runtime lacking B? If another branch brings B in, does the exclusion block B everywhere?
9. Distinguish `NoClassDefFoundError`, `ClassNotFoundException`, and `NoSuchMethodError` using the class/method names appearing in stack traces and the matching diagnostic steps.
10. Describe one way to distribute a Java application with dependencies so another machine can run it without knowing about the Maven local repository on the developer's laptop.

## 15. Summary

A library "present at compile time, missing at runtime" **does not contradict Maven**. The compile classpath and runtime classpath are constructed for two different jobs, and a standard Maven `jar` artifact normally contains only the project's own classes/resources. Therefore, clearly distinguish:

- Which scope does the dependency actually have in the **effective POM**?
- Which **classpath** did Maven resolve it into?
- Which **launch command, JDK, and classloader** does the real runtime use?
- Have the artifact and accompanying JARs been **distributed completely**?

For standalone Java CLI apps, try `mvn exec:java` to verify Maven's runtime classpath, then design an appropriate launcher or artifact for the target environment. For application servers, verify that `provided` APIs actually exist on the container. For version errors, inspect the dependency graph and runtime JARs rather than blindly bumping a version in the POM and hoping.

## 16. Official documentation

- [Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-lifecycle.html)
- [Maven — Standard Directory Layout](https://maven.apache.org/guides/introduction/introduction-to-standard-directory-layout.html)
- [Maven Exec Plugin — java goal](https://www.mojohaus.org/exec-maven-plugin/java-mojo.html)
- [Maven Dependency Plugin — build-classpath goal](https://maven.apache.org/plugins/maven-dependency-plugin/build-classpath-mojo.html)
- [Maven JAR Plugin](https://maven.apache.org/plugins/maven-jar-plugin/)
- [Maven Shade Plugin](https://maven.apache.org/plugins/maven-shade-plugin/)
- [Java API — NoClassDefFoundError](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/NoClassDefFoundError.html)
- [Java API — ClassNotFoundException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ClassNotFoundException.html)
