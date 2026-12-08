# `src/test/java`, `src/test/resources`, and Test Code Separation in Maven Projects

## 1. Why Does Maven Separate Production Code and Test Code?

In a Java project using Maven, **code that runs in production** and **code used to verify that the product works properly** serve different purposes. Maven defines a convention separating the two directly in the directory structure:

- **src/main/java**: Java source code for the application or library.
- **src/main/resources**: resources for the application or library, such as default configurations, text snippets, and templates.
- **src/test/java**: Java code used for testing, such as JUnit tests, test helpers, and fakes/stubs.
- **src/test/resources**: test data: JSON, CSV, XML, properties, mock payloads, input files, and expected outputs.

This separation helps **package only what needs to be delivered**, **provide test-specific dependencies**, **keep test data out of the deliverable**, and **run tests with the proper classpath**. A file located in **src/test/** does not automatically become part of the production JAR/WAR, yet Maven still compiles or copies it to execute tests during the appropriate phase.

In this article, "test" primarily refers to **unit tests and tests executed by Maven Surefire in the `test` phase**. Integration tests may require different environments, naming conventions, and plugins; we will distinguish them later.

## 2. The Four Standard Directories and Where They Appear After Build

Example project structure:

~~~text
sample-service/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/
│   │   │   └── com/example/sample/
│   │   │       ├── GreetingService.java
│   │   │       └── App.java
│   │   └── resources/
│   │       └── application.properties
│   └── test/
│       ├── java/
│       │   └── com/example/sample/
│       │       └── GreetingServiceTest.java
│       └── resources/
│           └── fixtures/
│               └── person.txt
└── target/                      # appears only after building
    ├── classes/
    ├── test-classes/
    └── surefire-reports/        # when running tests via Surefire
~~~

This is the default layout; Maven can be configured differently in **pom.xml**, though following the standard makes maintenance easier and reduces custom configuration.

| Source | Contents | Maven processing step | Default destination | Included in main JAR by default? |
| --- | --- | --- | --- | --- |
| **src/main/java/** | Production Java code | **compile** | **target/classes/**, as **.class** files | **Yes** |
| **src/main/resources/** | Production resources | **process-resources** | **target/classes/** | **Yes** |
| **src/test/java/** | Test code and test helpers | **test-compile** | **target/test-classes/**, as **.class** files | **No** |
| **src/test/resources/** | Test fixtures and test resources | **process-test-resources** | **target/test-classes/** | **No** |

With the default **jar** packaging, the Maven JAR Plugin takes its main contents from **target/classes/**; **target/test-classes/** is not automatically included in the production JAR. For other packaging types or custom packaging plugins, check the actual configuration.

Source paths start from **java**, and the subdirectories beneath must reflect the **Java package**. For example, the class **com.example.sample.GreetingServiceTest** is placed in **src/test/java/com/example/sample/GreetingServiceTest.java**. The **resources** directory does not require package structure, though paths underneath it determine where files sit on the classpath.

## 3. How Does Maven Process Tests in the Lifecycle?

Maven has a default lifecycle; when invoking a phase, Maven executes all preceding phases in the same lifecycle. For a typical Java project:

~~~text
src/main/resources   --process-resources----> target/classes/
src/main/java        --compile--------------> target/classes/
src/test/resources   --process-test-resources> target/test-classes/
src/test/java        --test-compile---------> target/test-classes/
                                  |
                                  v
                              test (Surefire)
                                  |
                                  v
                              package (JAR/WAR)
~~~

Key phases and their effects:

1. **process-resources**: copies or processes resources belonging to **main**.
2. **compile**: compiles Java sources belonging to **main**.
3. **process-test-resources**: copies resources belonging to **test**.
4. **test-compile**: compiles test Java sources; at this point **main** classes and test-scoped dependencies are available.
5. **test**: the test plugin, typically **maven-surefire-plugin**, discovers and runs tests.
6. **package**: builds the artifact according to **packaging**; sources and tests have already been processed by preceding phases unless configuration skips or alters them.

Common commands:

~~~bash
mvn clean test
mvn clean package
~~~

**mvn clean test** executes enough of the lifecycle to compile and run tests; it **does not require creating the final JAR**. **mvn clean package** normally runs tests before creating the JAR. **clean** belongs to a separate lifecycle, invoked before **test/package** to remove stale outputs.

**mvn test** does not guarantee that every kind of test in a project will run. Integration tests configured for **maven-failsafe-plugin**, for example, normally run in the **integration-test** and **verify** phases when invoking **mvn verify**, with appropriate Failsafe configuration.

## 4. Main Classpath vs. Test Classpath

The **classpath** is the set of locations where Java/JUnit looks for classes and resources when compiling or running.

In the standard Maven model:

- **Main compile/runtime classpath** consists of main classes/resources and dependencies matching the applicable scope. It does not by default include **target/test-classes/** or **test**-scoped dependencies.
- **Test classpath** additionally includes **target/test-classes/**, **target/classes/**, and dependencies needed for testing. Thus, tests can call production classes and use JUnit.
- The resource **src/test/resources/fixtures/person.txt** is copied to **target/test-classes/fixtures/person.txt**, from which tests can read it via classpath resource-loading APIs.
- When running the normally packaged application alone, **target/test-classes/** and JUnit are no longer part of the production classpath unless the operator explicitly adds them.

In many standard Maven runners, the test classpath places **target/test-classes** before **target/classes**. If a resource exists with the **exact same name and path** in both **main** and **test**, the test resource can shadow the main resource during tests. Avoid relying on this implicitly: place fixtures in a dedicated **fixtures/** directory, or clearly document intentional overrides in tests.

**Tests can depend on main code; main code must never be designed to depend on classes that exist only in tests.** If a class in **src/main/java** imports JUnit or a helper that only exists in **src/test/java**, the main build will fail to compile or become improperly coupled to the test environment.

## 5. Complete Example: Java 17 + JUnit Jupiter + Fixture

The example below includes application code, a test class, and a test resource. You can recreate the files in a new Maven project and run the exact commands; **no default directory overrides are needed**.

### 5.1. The `pom.xml` File

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>test-separation</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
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
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Configuration explanation:**

- **maven.compiler.release=17**: asks the compiler to emit code compatible with Java 17 API/bytecode, using a JDK supporting the release 17 flag.
- **junit-jupiter**: brings the JUnit Jupiter API and engine onto the test classpath.
- **scope=test**: Maven only provides this dependency to appropriate testing phases; JUnit does not become a compile/runtime dependency of the main released artifact by default.
- **maven-surefire-plugin**: runs tests in the **test** phase; version 3.5.2 supports JUnit Platform/Jupiter.
- **packaging=jar**: packages main code and resources into a JAR; excludes test classes/fixtures from this JAR by default.

The versions above are pinned so the example is reproducible. If a real project already uses a **parent POM/BOM/pluginManagement**, align versions with the project policy.

### 5.2. Production Code in `src/main/java`

Create **src/main/java/com/example/sample/GreetingService.java**:

~~~java
package com.example.sample;

public final class GreetingService {
    public String greet(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return "Xin chào, " + name.trim() + "!";
    }
}
~~~

This is a production class; it does not import JUnit and has no knowledge of fixtures or tests.

Create **src/main/java/com/example/sample/App.java**:

~~~java
package com.example.sample;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(new GreetingService().greet("Mai"));
    }
}
~~~

The **App** class is used to test-run production logic independently of JUnit.

### 5.3. Test Resource in `src/test/resources`

Create the file **src/test/resources/fixtures/person.txt** with UTF-8 content:

~~~text
An
~~~

This is a **fixture**: fixed input data for tests to read and compare results against. This file is not application configuration for a production environment. After the **process-test-resources** phase, it resides at **target/test-classes/fixtures/person.txt**.

You can also have test JSON, XML, CSV files, mock certificates, or sample HTTP payloads in the same directory. For data tied to a specific test, use meaningful paths rather than dumping everything into the root of resources.

### 5.4. Tests in `src/test/java`

Create **src/test/java/com/example/sample/GreetingServiceTest.java**:

~~~java
package com.example.sample;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreetingServiceTest {

    @Test
    void readsNameFromTestFixture() throws IOException {
        try (InputStream input =
                 GreetingServiceTest.class.getResourceAsStream("/fixtures/person.txt")) {
            assertNotNull(input, "Fixture fixtures/person.txt must exist");

            String name = new String(
                    input.readAllBytes(), StandardCharsets.UTF_8
            ).trim();

            String greeting = new GreetingService().greet(name);
            assertEquals("Xin chào, An!", greeting);
        }
    }

    @Test
    void rejectsBlankName() {
        GreetingService service = new GreetingService();

        assertThrows(
                IllegalArgumentException.class,
                () -> service.greet("  ")
        );
    }
}
~~~

**Why is this example properly scoped?**

- The test is placed in **src/test/java** and named **GreetingServiceTest**, matching the naming conventions Surefire discovers by default.
- **@Test**, **assertEquals**, and **assertThrows** come from JUnit in **test** scope.
- The test uses **GreetingService**, which is compiled code from **src/main/java**.
- **getResourceAsStream("/fixtures/person.txt")** locates the resource from the classpath root. The leading **/** is important when calling **Class.getResourceAsStream**: without it, the path is resolved relative to the class's package.
- **assertNotNull** produces a clear error if the fixture is missing, avoiding a confusing **NullPointerException** at **readAllBytes**.
- **try-with-resources** closes the input stream when the test finishes.
- **StandardCharsets.UTF_8** avoids depending on the system's default charset.
- The tests assert return values and exceptions rather than relying on incidental logs or external services.

### 5.5. Running and Verifying Results

Prerequisites: Maven 3.9+ and JDK 17+ available; run commands in the directory containing **pom.xml**. If the project has a committed Maven Wrapper, you can replace **mvn** with **./mvnw** (Unix-like) or **.\mvnw.cmd** (PowerShell).

~~~bash
mvn -version
mvn clean test
~~~

If all dependencies/plugins resolve, Maven compiles main then tests, copies the fixture, and runs the two test methods. The important result is a successful test run with **2 tests** and **0 failures, 0 errors**; exact log lines may vary depending on plugin version, JDK, and log settings.

To run a single test class:

~~~bash
mvn -Dtest=GreetingServiceTest test
~~~

To observe the application **without using the test classpath** after compilation:

~~~bash
java -cp target/classes com.example.sample.App
~~~

On a UTF-8 console, stdout from the **java** command is:

~~~text
Xin chào, Mai!
~~~

The application does not need JUnit or **fixtures/person.txt** to run this command.

To build the production JAR and inspect its contents:

~~~bash
mvn clean package
jar tf target/test-separation-1.0.0.jar
java -cp target/test-separation-1.0.0.jar com.example.sample.App
~~~

The **jar tf** command should list production classes such as **com/example/sample/GreetingService.class** and **com/example/sample/App.class**. With the default configuration in this example, it **must not contain** **com/example/sample/GreetingServiceTest.class** or **fixtures/person.txt**. The final **java -cp** command prints:

~~~text
Xin chào, Mai!
~~~

The example does not configure **Main-Class** in the manifest, so **do not assume** you can run **java -jar**. Excluding test classes and test resources from the JAR is independent of whether the JAR has an executable manifest.

## 6. Distinguishing Main Resources and Test Resources When Reading in Java

**src/main/resources** and **src/test/resources** are both resource trees accessed via the classpath, but they serve different purposes.

| Scenario | Where to place it? | Who needs it? | Included in main JAR by default? |
| --- | --- | --- | --- |
| Email template used by the app | **src/main/resources/templates/** | Production application code | Yes |
| Default config containing no secrets | **src/main/resources/** | Application, library | Yes |
| Mock JSON input for testing a parser | **src/test/resources/fixtures/** | Parser tests | No |
| Expected CSV output for tests | **src/test/resources/expected/** | Comparison tests | No |
| Properties enabling mock mode only in tests | **src/test/resources/** | Tests or test framework | No |
| Real CI credential file | **Do not commit to resources** | CI secret manager / environment | Should not be packaged into any JAR |

Do not open test resource files using filesystem paths such as **src/test/resources/fixtures/person.txt** in test code if tests need to run reliably across both IDEs and Maven CI. When tests run from a different directory, relative filesystem paths can break. Accessing **resources via the classpath** is much more reliable:

~~~java
try (InputStream input =
         GreetingServiceTest.class.getResourceAsStream("/fixtures/person.txt")) {
    // process input; full example shown above
}
~~~

The snippet above only illustrates the resource-loading API; it is not a standalone Java program and must be placed inside a method with proper exception handling.

Note that **Class.getResourceAsStream** and **ClassLoader.getResourceAsStream** use slightly different path conventions:

- **SomeClass.class.getResourceAsStream("/fixtures/person.txt")**: absolute path from the classpath root thanks to the leading **/**.
- **SomeClass.class.getClassLoader().getResourceAsStream("fixtures/person.txt")**: path from the classpath root, normally **without a leading /**.

Tests can read main resources because **target/classes** is also on the test classpath. Conversely, standalone main code should never require a resource that only exists in **target/test-classes**.

## 7. `scope=test` in `pom.xml` and Dependency Boundaries

Libraries used in tests are usually declared in **dependencies** with **scope=test**, such as JUnit, Mockito, or fake data generation libraries (as needed).

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
~~~

This does not make JUnit "disappear" from the machine; Maven still downloads it to the local repository to compile and run tests. However, **scope=test** means JUnit does not participate in the main compile classpath and is not normally declared as a compile/runtime dependency of the published artifact.

Practical design rules:

- Classes in **src/main/java** may depend on libraries in production-appropriate scopes, and must not depend on JUnit/test helpers.
- Classes in **src/test/java** may use classes in **src/main/java** and test libraries.
- If multiple modules need to reuse test helpers, consider a test-utilities module or an intentionally published **test-jar** artifact; do not manually copy **target/test-classes** into a production JAR.
- If a test dependency was mistakenly declared as **compile** or **runtime**, review the POM; doing so can unnecessarily pull test libraries into the product's dependency graph.

Running **mvn dependency:tree** lets you inspect the dependency tree; with the corresponding plugin, **-Dscope=test** helps filter the displayed scope for diagnostics. Inspect the effective POM if parent POMs or dependency management obscure versions or scopes.

## 8. How Should Test Code, Test Helpers, and Fixtures Be Organized?

In practice, not every file in **src/test/java** needs to contain a **@Test** method. You can place plain Java helpers, object factories, fake implementations, or custom assertions there because they serve testing exclusively.

Example:

~~~text
src/test/
├── java/com/example/sample/
│   ├── GreetingServiceTest.java     # test discovered by Surefire
│   └── FixtureLoader.java           # helper, not a standalone test
└── resources/
    ├── fixtures/
    │   ├── person.txt
    │   └── request.json
    └── expected/
        └── response.json
~~~

Recommended principles:

1. **Independent tests:** each test sets up its own preconditions; never depend on the execution order of other tests.
2. **Small, meaningful fixtures:** fixed, readable data named after business scenarios; do not dump entire production datasets into the repository.
3. **No secrets:** real passwords, tokens, and private keys must be managed by CI secrets tools.
4. **Do not modify resources in source directories during test runs:** if tests must write files, use temporary directories and clean up afterward; avoid dirtying Git or causing parallel run conflicts.
5. **Match packages:** tests are usually placed in the same package as the class under test to understand functionality and, when appropriate, access package-private APIs; matching paths is not strictly required if another organization makes sense.
6. **Avoid ambiguous resource names:** put test fixtures under **fixtures/** unless a test intentionally verifies overriding a main configuration.
7. **Separate slow/long-running tests:** tests needing real databases, networks, or containers may require explicit integration-test configuration rather than mixing everything into fast unit tests.

Having **src/test/resources** on the test classpath does not mean JUnit treats files inside it as test cases. Plugins and frameworks only run test classes matching their discovery mechanism; JSON/CSV files are simply data consumed by tests.

## 9. How Does Surefire Discover Tests and When Should Failsafe Be Used?

With the Maven Surefire Plugin, test class names are normally discovered by default conventions:

- **Test*.java**
- **\*Test.java**
- **\*Tests.java**
- **\*TestCase.java**

For example, **GreetingServiceTest** above matches **\*Test.java**. A class simply named **GreetingServiceCheck** may not run unless include/exclude patterns are customized. An appropriate test framework is also required (such as the JUnit Jupiter engine on the test classpath); having a file named **\*Test.java** without valid tests does not mean tests are actually executed.

**maven-surefire-plugin** typically runs unit tests in the **test** phase:

~~~bash
mvn test
mvn -Dtest=GreetingServiceTest test
~~~

**maven-failsafe-plugin** is typically configured to run integration tests in the **integration-test/verify** phases and uses naming conventions such as **\*IT** and **IT\*** as configured. Do not assume a test class in **src/test/java** will definitely run in the **test** phase based solely on its directory; discovery also depends on the plugin, class name, and execution configuration.

Note: **src/test/java** can hold both unit tests and integration tests in a simple project. In larger projects, teams may configure separate source sets or plugins to distinguish environments and execution timing. That is an additional configuration choice and does not change the default meaning of **src/test/resources**.

## 10. Maven Commands That Often Cause Confusion

| Command / Configuration | What normally happens | Misconception to avoid |
| --- | --- | --- |
| **mvn compile** | Processes main resources and compiles main sources | Does not compile or run tests in the test phase |
| **mvn test-compile** | Runs phases up to test-compile, including copying test resources and compiling test sources | Does not execute tests |
| **mvn test** | Compiles required parts and runs tests via Surefire | Does not create the final JAR |
| **mvn package** | Runs preceding phases and packages the artifact | Does not include test classes/fixtures in the main JAR by default |
| **mvn verify** | Runs up to verify; may include integration checks when Failsafe/other plugins are configured | Does not automatically run every integration test outside Maven's setup |
| **mvn -DskipTests package** | With standard plugins, skips running tests while usually still compiling test sources | Skipping test execution does not mean skipping test-compile |
| **mvn -Dmaven.test.skip=true package** | With supporting plugins, skips both compiling and running tests | Must not be used to claim code passed tests |

Tests should only be skipped for a clear workflow reason. A build producing a JAR with **-DskipTests** does not prove that tests pass.

## 11. Common Mistakes and How to Fix Them

**Mistake 1 — Putting test classes in `src/main/java`.** Causes production sources to import JUnit when main compile lacks test-scoped dependencies, or forces developers to misuse main dependencies by adding JUnit to them. **Fix:** move tests to **src/test/java** and keep test framework imports strictly on the test side.

**Mistake 2 — Putting fixtures in `src/main/resources` for convenience.** Fixture files can be needlessly packaged into the production JAR, even leaking data. **Fix:** use **src/test/resources** and access via the classpath in tests.

**Mistake 3 — Using hardcoded filesystem paths in tests.** Tests pass in the IDE but fail in CI due to a different working directory. **Fix:** use **getResourceAsStream** with paths relative to the classpath root.

**Mistake 4 — Tests accidentally reading a resource with the same name as main.** The test classpath may prioritize **target/test-classes**, making tests pass while production behavior differs. **Fix:** use distinct paths or write tests that explicitly verify which resource is loaded.

**Mistake 5 — Test classes compile but do not run.** Class names do not match Surefire discovery or the proper JUnit engine/provider is missing. **Fix:** check naming, POM, and reports in **target/surefire-reports/**; do not rely solely on `BUILD SUCCESS`.

**Mistake 6 — Re-running tests against stale data in `target/test-classes`.** Results can be confusing after resource configuration changes or stale artifacts. **Fix:** rebuild with **mvn clean test** in a test environment and inspect source files and resource paths.

**Mistake 7 — Believing `scope=test` makes test classes "impossible to run" outside Maven.** The JVM can still run them if given a classpath with test classes and JUnit, though that is outside default product packaging. **Correct understanding:** scope and source layout control Maven's classpaths and lifecycle, not a runtime security barrier against running classes.

**Mistake 8 — Including test JARs or test fixtures inside production artifacts when sharing helpers.** Can increase risk of fixture leaks and flawed runtime assumptions. **Fix:** design a dedicated test artifact intentionally, such as a classified `test-jar`, and publish it only for consumers that need it.

**Mistake 9 — Placing sensitive configs in test resources and committing to Git.** Test resources stay out of the main JAR but still remain in the repository, stored artifacts, and CI logs. **Fix:** use dummy data; retrieve real secrets from a secret manager or managed environment variables.

## 12. Quick Verification After Creating Project Structure

When setting up a project initially, verify sequentially:

1. Open **pom.xml**: test dependencies have **scope=test**, test plugins are present and compatible with Java and framework versions.
2. Verify package/directory alignment between **src/main/java** and **src/test/java**.
3. Place fixtures in **src/test/resources/fixtures/** and use classpath paths in tests.
4. Run **mvn clean test**; confirm tests are discovered and the **test count** is accurate, not just `BUILD SUCCESS`.
5. Inspect **target/classes/** (only main classes/resources) and **target/test-classes/** (test classes/fixtures).
6. Run **mvn clean package** and use **jar tf** to verify the main JAR contains no test fixtures or test classes.
7. Run the application from **target/classes** or the JAR properly; ensure the application does not rely on the test classpath.
8. Commit main sources, test sources, dummy fixtures, POM, and test instructions to Git; normally ignore **target/**.

Check yourself with three questions: **Does this code serve production runtime?** If yes, consider **src/main/**. **Does it only serve testing or expected test data?** Place it in **src/test/**. **Does it appear in the main artifact?** Inspect the actual packaged output rather than guessing from folder names.

## References

- [Apache Maven — Introduction to the Standard Directory Layout](https://maven.apache.org/guides/introduction/introduction-to-the-standard-directory-layout)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Maven Surefire Plugin — Using JUnit 5 Platform](https://maven.apache.org/components/surefire/maven-surefire-plugin/examples/junit-platform.html)
- [Maven Resources Plugin — testResources goal](https://maven.apache.org/plugins/maven-resources-plugin/testResources-mojo.html)
- [Maven Failsafe Plugin — Introduction](https://maven.apache.org/surefire/maven-failsafe-plugin/)
