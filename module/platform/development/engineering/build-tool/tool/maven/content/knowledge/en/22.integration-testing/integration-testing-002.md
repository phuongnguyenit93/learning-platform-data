# Integration Test Naming Rules and Discovery Configuration in Maven

## 1. The problem: why do some JUnit test classes run while others are skipped?

In a Maven project, a Java class containing `@Test` **is not guaranteed** to run when invoking `mvn test` or `mvn verify`. Besides the test framework, Maven also needs a **test runner plugin** and **test class discovery rules**.

Two commonly used Apache Maven plugins have different responsibilities:

- **Maven Surefire Plugin**: runs **unit tests**, by default in the `test` phase.
- **Maven Failsafe Plugin**: runs **integration tests (IT)** in the `integration-test` phase and verifies the results in the `verify` phase.

The class name is one of the inputs the plugins use to decide **which classes belong to the set to execute**. For example, with the default configuration:

```text
src/test/java/com/example/it/
├── GreetingServiceTest.java         -> Surefire unit test
├── GreetingServiceIT.java           -> Failsafe integration test
├── ITGreetingService.java           -> Failsafe integration test
├── GreetingServiceITCase.java       -> Failsafe integration test
└── GreetingServiceIntegrationTest.java
                                     -> Surefire (default),
                                        not Failsafe (default)
```

Here all of them can use JUnit 5, yet **the plugin selects classes based on name patterns**. A name like `*IntegrationTest` sounds like an "integration test", yet **is not in Failsafe's default pattern set**. On the contrary, it ends with `Test`, so it **matches Surefire's pattern**.

**Lesson objectives:** master the naming conventions of both plugins; understand how `includes`/`excludes` change discovery; configure Failsafe in the right lifecycle; avoid duplicate runs or missed tests; verify results using Maven logs and reports; practice with Java 17 and JUnit 5.

## 2. Two plugins, two execution points: Surefire and Failsafe

| Aspect | Surefire | Failsafe |
| --- | --- | --- |
| Common purpose | Unit tests, verifying local logic | Integration tests, verifying multi-component collaboration |
| Maven plugin | `maven-surefire-plugin` | `maven-failsafe-plugin` |
| Test execution goal | `surefire:test` | `failsafe:integration-test` |
| Main phase | `test` | `integration-test` |
| Separate verification goal | Usually fails immediately in the `test` phase | `failsafe:verify` in the `verify` phase |
| Default test classes directory | `target/test-classes` | `target/test-classes` |
| Standard test source directory | `src/test/java` | `src/test/java` |
| Default reports | `target/surefire-reports/` | `target/failsafe-reports/` |
| Lifecycle invocation | `mvn test` | `mvn verify` |
| Default naming | `Test*`, `*Test`, `*Tests`, `*TestCase` | `IT*`, `*IT`, `*ITCase` |

**An easily overlooked difference:** Failsafe **does not read sources from `src/it/java` by default**. Like Surefire, it normally looks for **compiled test classes in `target/test-classes`**. If you want to store IT sources in `src/it/java`, you must **register an additional test source root** or configure a custom build; merely creating that directory will not cause the Compiler Plugin to compile it automatically.

Both plugins can use the same JUnit 5 engine, the same test dependencies, and the same classpath, yet **differ in lifecycle phase and class selection rules**. Do not confuse "a test recognized by JUnit" with "a test included in the plugin's run".

## 3. Default naming rules of the Maven Failsafe Plugin

According to the official documentation, Failsafe recognizes classes matching one of the following three patterns by default:

| Pattern in Failsafe | Meaning | Example class names |
| --- | --- | --- |
| `**/IT*.java` | Name starts with `IT` | `ITPayment.java`, `ITDatabaseConnection.java` |
| `**/*IT.java` | Name ends with `IT` | `PaymentIT.java`, `GreetingServiceIT.java` |
| `**/*ITCase.java` | Name ends with `ITCase` | `PaymentITCase.java`, `OrderITCase.java` |

The leading `**/` allows the pattern to apply across packages/subdirectories. The `*` character acts as a wildcard within the pattern (not a shell wildcard for the `mvn` command).

**Technical detail:** although the patterns are written with `.java`, Failsafe actually executes **compiled test classes**, usually located in `target/test-classes`. The pattern is translated/processed by the plugin to match the corresponding class; it does not randomly search for and compile `.java` files outside Maven test source roots.

With default naming:

```text
UserRepositoryIT.java       -> recognized by Failsafe
ITUserRepository.java       -> recognized by Failsafe
UserRepositoryITCase.java   -> recognized by Failsafe
UserRepositoryTest.java     -> NOT recognized by Failsafe by default
UserRepositoryTests.java    -> NOT recognized by Failsafe by default
UserRepositoryIntegrationTest.java -> NOT recognized by Failsafe by default
UserRepositoryE2E.java      -> NOT recognized by Failsafe by default
```

These examples describe **class selection patterns**, and do not guarantee that every class has valid test methods or that the test framework can run them. For instance, a class named `UserRepositoryIT` without a `@Test` method compatible with JUnit Jupiter can produce **0 test methods**; renaming the file does not substitute for the JUnit engine/annotation.

### Naming recommendation

For new projects without an existing convention, `*IT.java` names such as `PaymentGatewayIT.java` are usually:
- easy to recognize when reading code;
- not matched by Surefire's default pattern set;
- matched by Failsafe's default without custom `includes` configuration;
- helpful for CI and developers to immediately distinguish test levels.

Use `*ITCase.java` or `IT*.java` if the team has an explicit convention, but **avoid mixing styles arbitrarily** without reason.

## 4. Surefire default rules to avoid accidental execution

Surefire has these default patterns:

| Surefire pattern | Example |
| --- | --- |
| `**/Test*.java` | `TestGreetingService.java` |
| `**/*Test.java` | `GreetingServiceTest.java` |
| `**/*Tests.java` | `GreetingServiceTests.java` |
| `**/*TestCase.java` | `GreetingServiceTestCase.java` |

A class `GreetingServiceIT.java` **does not match** these patterns, whereas `GreetingServiceIntegrationTest.java` **does match** `**/*Test.java`.

Important differences:

```text
GreetingServiceTest.java        -> Surefire: YES; Failsafe: NO
GreetingServiceIT.java          -> Surefire: NO;  Failsafe: YES
ITGreetingService.java          -> Surefire: NO;  Failsafe: YES
GreetingServiceIntegrationTest.java
                                -> Surefire: YES; Failsafe: NO (default)
ITGreetingServiceTest.java      -> Surefire: YES; Failsafe: YES
```

**The last class is an important overlap case:** `ITGreetingServiceTest` both starts with `IT` (Failsafe) and ends with `Test` (Surefire). If both plugins are configured to run, the class can **run twice during `mvn verify`**. That can waste time, pollute test data, or cause side effects in the integration environment.

Therefore, a naming convention should both **target the intended plugin** and **avoid matching the other plugin**. Do not assume having `IT` anywhere in the name makes Failsafe pick it up by default, or having `Test` in the middle makes Surefire pick it up by default.

## 5. Distinguishing filename, package, annotation, and JUnit engine

For a JUnit 5 integration test to actually run under Failsafe, all of the following are typically required:

1. The class is **successfully compiled by the test compiler** in a source root managed by Maven.
2. The file/class name **matches `includes`** and is not excluded by Failsafe's `excludes`.
3. The project has **JUnit Jupiter API + engine** or an appropriate aggregate dependency; the POM in this lesson uses `org.junit.jupiter:junit-jupiter:5.11.4`.
4. The class/method has a structure supported by the JUnit engine, such as a method annotated with `@org.junit.jupiter.api.Test`.
5. Maven **actually reaches the `integration-test` phase**, with the Failsafe goals configured in the lifecycle.
6. It is not skipped by `-DskipITs` or other configuration options.
7. The `failsafe:verify` goal is invoked when you want the build to **fail if integration tests fail**.

Naming a file `PaymentIT.java` is not enough if it sits in `src/it/java` without being added as a test source root. Conversely, a class placed in `src/test/java` with the right annotation but named `PaymentIntegrationTest.java` will still be picked up first by **Surefire** under the default configuration.

In the main example, we keep all test classes in **`src/test/java`** to avoid confusing names and directories in the same step.

## 6. Integration-test lifecycle: why invoke mvn verify?

Relevant phases in the default lifecycle defined by Maven:

```text
validate
  ...
test-compile
   |
test                        -> Surefire runs unit tests
   |
package                     -> builds JAR/WAR artifact
   |
pre-integration-test        -> prepares DB, server, container... (if configured)
   |
integration-test            -> Failsafe runs integration tests
   |
post-integration-test       -> cleans up resources/stops server... (if configured)
   |
verify                      -> Failsafe verifies IT results
```

**Maven does not automatically start a database/web server just because the `pre-integration-test` phase exists.** If you need to start/stop services, you must configure the appropriate plugin/goal in those phases. Failsafe also **does not automatically bind to the lifecycle solely because of a JUnit dependency or `*IT` names**; plugin execution must be declared.

### Why does Failsafe have two goals?

- `failsafe:integration-test` **executes** integration tests, writes reports and the summary, yet is designed **not to fail the build immediately in the `integration-test` phase on a test assertion failure**.
- `failsafe:verify` **inspects the results** and fails the build when an integration test fails, after the environment cleanup phase has had a chance to run.

If a fail-immediately mechanism were used in the `integration-test` phase, a plugin stopping the server in `post-integration-test` might not be called when a test fails. That is why Failsafe separates **run** and **verify**.

**Correct command to invoke:**

```bash
mvn -B -ntp clean verify
```

Do not use `mvn integration-test` instead of `mvn verify` in a standard integration testing workflow: invoking the `integration-test` phase alone can finish **before `post-integration-test` and `verify`**, leaving resources uncleaned or test failures not converted into a build failure.

`mvn test` only goes up to the `test` phase, so it **does not run Failsafe integration tests** under this standard configuration, even though `*IT` classes may already have been compiled alongside the test sources.

## 7. Minimal Failsafe Plugin configuration in the POM

A standard plugin block:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.4</version>
    <executions>
        <execution>
            <id>run-integration-tests</id>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

This is a **block to place inside `<build><plugins>` of a POM**, not a standalone POM. The Failsafe `integration-test` goal has a default phase of `integration-test`; the `verify` goal has a default phase of `verify`. Thus the sample configuration does not strictly require writing `<phase>`. If you want to make the timing explicit, you can split it into **two executions** with their respective phases.

**Do not replace the goal name** with `test`: the goal names are `integration-test` and `verify`. `verify` is both the name of a **lifecycle phase** and the name of a **Failsafe goal**, yet they are not the same entity; the `verify` phase executes the `failsafe:verify` goal once bound.

Merely declaring `maven-failsafe-plugin` with a version **without `<executions>`** is usually not enough to trigger integration tests when typing `mvn verify`. Unlike Surefire (which `jar` packaging binds to the `test` phase out of the box), Failsafe requires goal binding configuration per the plugin documentation.

## 8. Complete Java 17 + JUnit 5 example with unit test and integration test

This hands-on exercise uses the Java standard library to:
- unit test a pure method of `GreetingService`;
- integration test the application reading a **real configuration from the classpath**;
- integration test verifying that the resource was **packaged into the JAR** produced in the `package` phase.

This approach is sufficient to observe integration across code, resources, and Maven packaging **without needing an external database or server**. In larger projects, integration tests may additionally involve databases, networks, test containers, message brokers, etc., as required by the architecture.

### 8.1. File structure

```text
it-naming-demo/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/
    │   │   └── com/example/it/
    │   │       ├── GreetingService.java
    │   │       └── App.java
    │   └── resources/
    │       └── greeting.properties
    └── test/
        └── java/
            └── com/example/it/
                ├── GreetingServiceTest.java
                └── GreetingServiceIT.java
```

`GreetingServiceTest` ends with `Test`, so Surefire selects it; `GreetingServiceIT` ends with `IT`, so Failsafe selects it. **No need to create `src/it/java`** for the main example.

### 8.2. Complete pom.xml

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>it-naming-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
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
                <version>3.14.1</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.5.4</version>
                <executions>
                    <execution>
                        <id>run-integration-tests</id>
                        <goals>
                            <goal>integration-test</goal>
                            <goal>verify</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

The POM above is a **complete file**; use JDK 17+, Maven 3.6.3+, and repositories providing the corresponding plugins/dependencies. Plugin versions are pinned so the example is easily reproducible.

Analysis:
- The `junit-jupiter` dependency has `test` scope, serving to compile and run JUnit Jupiter test classes.
- Surefire 3.5.4 executes in the `test` phase thanks to `jar` packaging's default binding, using the default naming set.
- Failsafe 3.5.4 has an execution containing `integration-test` and `verify`, using Failsafe's default naming set since no custom `includes` is declared.
- The Compiler Plugin uses `release=17` via the property.
- The JAR Plugin creates `target/it-naming-demo-1.0.0.jar` in `package`.
- No server/database is automatically started. The hands-on integration test reads input from a resource file and verifies the packaged JAR.

### 8.3. src/main/resources/greeting.properties

```properties
prefix=Welcome
```

The file is copied by Maven to `target/classes/greeting.properties`, and then into the main JAR. The ASCII value avoids unnecessary encoding issues in a lesson focused on naming.

### 8.4. src/main/java/com/example/it/GreetingService.java

```java
package com.example.it;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class GreetingService {

    public String greet(String name) {
        return "Hello, " + name + "!";
    }

    public String greetFromResource(String name) throws IOException {
        Properties properties = new Properties();
        try (InputStream input =
                     GreetingService.class.getResourceAsStream("/greeting.properties")) {
            if (input == null) {
                throw new IOException("greeting.properties not found on classpath");
            }
            properties.load(input);
        }

        String prefix = properties.getProperty("prefix");
        if (prefix == null) {
            throw new IOException("Missing prefix in greeting.properties");
        }
        return prefix + ", " + name + "!";
    }
}
```

The `greet` method is pure logic and easy to unit test. The `greetFromResource` method depends on a **real configuration file on the classpath**, verifying collaboration between Java code and Maven's resource copying.

### 8.5. src/main/java/com/example/it/App.java

```java
package com.example.it;

import java.io.IOException;

public final class App {
    private App() {
    }

    public static void main(String[] args) throws IOException {
        GreetingService service = new GreetingService();
        System.out.println(service.greet("Maven"));
        System.out.println(service.greetFromResource("Maven"));
    }
}
```

Running the `App` class from `target/classes` after packaging prints:

```text
Hello, Maven!
Welcome, Maven!
```

This is the **stdout of running the application**, not the Surefire/Failsafe test result log.

### 8.6. src/test/java/com/example/it/GreetingServiceTest.java

```java
package com.example.it;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingServiceTest {
    @Test
    void returnsSimpleGreeting() {
        GreetingService service = new GreetingService();
        assertEquals("Hello, Maven!", service.greet("Maven"));
    }
}
```

The class is named `GreetingServiceTest`, matching **Surefire**'s `**/*Test.java` pattern. It tests a method that needs neither a resource nor a JAR.

### 8.7. src/test/java/com/example/it/GreetingServiceIT.java

```java
package com.example.it;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.zip.ZipFile;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class GreetingServiceIT {

    @Test
    void loadsPackagedResourceFromClasspath() throws IOException {
        GreetingService service = new GreetingService();
        assertEquals("Welcome, Maven!", service.greetFromResource("Maven"));
    }

    @Test
    void jarContainsApplicationResource() throws IOException {
        Path jarPath = Path.of("target", "it-naming-demo-1.0.0.jar");
        assertTrue(Files.isRegularFile(jarPath),
                "Run mvn verify from project root so package creates the JAR");
        try (ZipFile zip = new ZipFile(jarPath.toFile())) {
            assertNotNull(zip.getEntry("greeting.properties"));
        }
    }
}
```

The name `GreetingServiceIT` **matches Failsafe's default**, not Surefire's default. The two methods above:
1. Verify Java code collaborating with a real resource from the classpath;
2. Verify that the real JAR artifact created in the `package` phase contains the resource.

The `jarContainsApplicationResource` test intentionally depends on the JAR already existing before the `integration-test` phase. Therefore **running `mvn verify` from the project root** is the proper way for this example. Invoking the `failsafe:integration-test` goal alone on an unpackaged workspace can fail because the JAR is missing.

`ZipFile` can read a JAR because JARs use the ZIP format. Resource paths inside a ZIP use `/`. `Path.of("target", ...)` works with the default working directory being the Maven test fork's basedir; if a company customizes `workingDirectory` for Failsafe, adjust the test relative to that basedir instead of always assuming the project root.

## 9. Hands-on: distinguishing mvn test from mvn verify

### 9.1. Running unit tests

In the `it-naming-demo` directory:

```bash
mvn -version
mvn -B -ntp clean test
```

Maven proceeds up to the `test` phase. Surefire picks up `GreetingServiceTest` and **runs 1 test method**. `GreetingServiceIT` may have been test-compiled, but **has not been executed by Failsafe**.

A landmark to look for in the log is typically similar to:

```text
Running com.example.it.GreetingServiceTest
Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
```

This is a **representative excerpt**, not a verbatim copy of an actual Maven run. INFO lines, timings, and plugin metadata may differ.

Unit test report path:

```text
target/surefire-reports/TEST-com.example.it.GreetingServiceTest.xml
```

After `mvn clean test`, the JAR may **not have been built yet** because the `package` phase has not run. This is not an error: the integration test checking the JAR is designed for a later phase.

### 9.2. Running both unit and integration tests

```bash
mvn -B -ntp clean verify
```

When the build succeeds:
- Surefire picks up `GreetingServiceTest`: **1 unit test method**;
- Maven JAR Plugin creates `target/it-naming-demo-1.0.0.jar` in `package`;
- Failsafe picks up `GreetingServiceIT`: **2 integration test methods**;
- The `failsafe:verify` goal evaluates the IT results and allows the build to complete if there are no errors.

Two primary reports:

```text
target/surefire-reports/TEST-com.example.it.GreetingServiceTest.xml
target/failsafe-reports/TEST-com.example.it.GreetingServiceIT.xml
target/failsafe-reports/failsafe-summary.xml
```

In the unit test report, expect `tests=1`. In Failsafe's report for `GreetingServiceIT`, expect `tests=2` with zero failures/errors. Depending on the XML format, metadata and attribute ordering may vary; what matters is that **the report shows tests actually ran**, not merely class names in source.

Run the application after the build:

```bash
java -cp target/classes com.example.it.App
```

**Exact stdout:**

```text
Hello, Maven!
Welcome, Maven!
```

This is not JUnit output. Maven may have printed logs beforehand, but the lines above are the output of the `App` program itself.

### 9.3. Trying a failing test run to understand verify

To observe this yourself, on a **copy of the practice project**, you can change the assertion in `GreetingServiceIT` from `"Welcome, Maven!"` to `"Wrong value"` and run `mvn clean verify`.

When doing so:
- The `failsafe:integration-test` run records the failure and summary without immediately failing the build in that phase;
- Maven still gets a chance to pass through `post-integration-test`;
- `failsafe:verify` detects the integration-test failure and fails the Maven `verify` run.

**Restore the correct assertion** after the exercise. Do not use `-Dmaven.test.failure.ignore=true` as a "fix": it can hide test errors in CI.

## 10. Configuring includes/excludes when custom naming conventions are needed

If a team chooses `*IntegrationTest.java` instead of `*IT.java`, Failsafe **does not recognize this pattern by default**. You must configure `<includes>` in `maven-failsafe-plugin`.

For example, to keep all three default patterns and add the custom pattern:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.4</version>
    <configuration>
        <includes>
            <include>**/IT*.java</include>
            <include>**/*IT.java</include>
            <include>**/*ITCase.java</include>
            <include>**/*IntegrationTest.java</include>
        </includes>
    </configuration>
    <executions>
        <execution>
            <id>run-integration-tests</id>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

This is a **replacement block for the Failsafe Plugin declaration** in the sample POM, not adding a second Failsafe plugin. Key points:
- `<includes>` **configures the selected pattern set** instead of relying solely on defaults. If you still want to pick up `*IT`/`IT*`/`*ITCase`, list them explicitly alongside the new pattern.
- `**/*IntegrationTest.java` will select `PaymentIntegrationTest.java`.
- Patterns should be consistent with compiled class locations and package structure.

### You must exclude *IntegrationTest from Surefire

Because `PaymentIntegrationTest.java` ends with `Test.java`, Surefire **also picks up that class by default**. To prevent running it twice, configure Surefire to exclude it:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.4</version>
    <configuration>
        <excludes>
            <exclude>**/*IntegrationTest.java</exclude>
            <exclude>**/IT*Test.java</exclude>
        </excludes>
    </configuration>
</plugin>
```

This is a **replacement Surefire block** in the example POM, if the team actually uses custom naming. The `**/IT*Test.java` pattern also guards against classes like `ITPaymentTest.java` that match both Failsafe and Surefire.

When overriding default `excludes`, also check how the plugin/version handles nested test classes. If you need to keep excluding inner classes per the plugin's default convention, you can additionally declare `<exclude>**/*$*</exclude>`. Do not assume replacing all of `excludes` merely "appends" to all default rules.

**Design note:** if there is no requirement to name classes `*IntegrationTest`, the lowest-configuration option is to use `*IT.java` and keep both plugins' default patterns.

### Intentionally excluding an IT from Failsafe

For example, an IT that cannot run in CI because it requires an external system can be temporarily excluded:

```xml
<configuration>
    <excludes>
        <exclude>**/RequiresRealPaymentGatewayIT.java</exclude>
    </excludes>
</configuration>
```

This snippet only illustrates the **configuration section of the Failsafe Plugin**. Do not use permanent excludes to hide failures: it is better to separate suites by appropriate profile/CI job or make tests independent of external environments.

## 11. Filename is right yet tests still do not run: checking class-level discovery

The `*.java` patterns in configuration are a familiar notation used by Surefire/Failsafe. The plugins normally **scan compiled test classes**. If you simply create `src/it/java/PaymentIT.java` without Maven knowing this is a test source root, the test compiler does not compile it, so Failsafe cannot discover the class.

Proper checklist:
1. Locate the source file in a valid test source root;
2. Confirm `target/test-classes/.../PaymentIT.class` was generated;
3. Check that the class name matches `includes` and is not excluded by `excludes`;
4. Check that JUnit 5 Jupiter engine/provider is in test dependencies;
5. Check that `@Test` methods or other annotations match the framework;
6. Check that Failsafe goals are bound to the lifecycle;
7. Run `mvn verify` and inspect `target/failsafe-reports`.

**There is no universal Maven rule that putting a class in a package named `integration` makes Failsafe automatically pick it up.** Package names are only considered when a pattern/configuration explicitly specifies them. Naming conventions and source paths are two separate dimensions.

### Regex and non-Ant patterns

Surefire/Failsafe support Ant-style patterns and some `%regex[...]` syntax. Remember:
- `**/*IT.java` is a test-class selection pattern per plugin rules, not pure Java regex;
- Regex is applied against the compiled `.class` path using `/`, unlike dot-separated package strings;
- If intending to use regex, carefully verify matching conditions and escaping for your plugin version;
- In most projects, Ant-style patterns are easier to read, easier to review, and sufficient.

**Do not change patterns when the real issue is that the test class was not compiled.** First check whether the compiled class exists.

## 12. If an organization wants to separate IT sources into src/it/java

Some teams prefer the layout:

```text
src/main/java             -> production
src/test/java             -> unit test sources
src/it/java               -> integration test sources
src/it/resources          -> integration test resources
```

This is a sensible organizational convention **but not the Maven default**. If placing `GreetingServiceIT.java` in `src/it/java`, you must tell the Maven Compiler Plugin to include this directory as a test source root, for example via the **Build Helper Maven Plugin**.

A plugin snippet to **add** under `<build><plugins>` in the POM:

```xml
<plugin>
    <groupId>org.codehaus.mojo</groupId>
    <artifactId>build-helper-maven-plugin</artifactId>
    <version>3.6.2</version>
    <executions>
        <execution>
            <id>register-integration-test-sources</id>
            <phase>generate-test-sources</phase>
            <goals>
                <goal>add-test-source</goal>
            </goals>
            <configuration>
                <sources>
                    <source>src/it/java</source>
                </sources>
            </configuration>
        </execution>
    </executions>
</plugin>
```

**This is a variant configuration, not required for the main POM.** The `add-test-source` goal adds the directory to **test source roots**, allowing test compilation to produce classes in `target/test-classes`. Failsafe still selects classes by **name pattern**, not because of the `src/it/java` source directory location.

If tests need files in `src/it/resources`, you must also **register the test resource directory** using `<testResources>` or an appropriate goal like `build-helper:add-test-resource`. Adding only a Java source root does not make new resource files appear on the test classpath.

**Caution:** when adding `src/it/java` to shared test sources, Surefire can also see the compiled classes. Therefore, you must still name ITs so they do not match Surefire or configure excludes, rather than **relying** on directory location to isolate the two plugins automatically.

For small applications, using `src/test/java` with the `*Test`/`*IT` rule is usually simpler and requires no Build Helper.

## 13. Selecting a single integration test instead of the whole suite

Failsafe has the `it.test` user property to select a test class or method, just as Surefire has `test`.

Example running only `GreetingServiceIT`:

```bash
mvn -B -ntp -Dit.test=GreetingServiceIT verify
```

Running a specific method in that class:

```bash
mvn -B -ntp "-Dit.test=GreetingServiceIT#jarContainsApplicationResource" verify
```

Notes:
- `-Dit.test` is a **Failsafe** filter; it does not replace Surefire's `-Dtest`;
- When invoking `mvn verify`, unit tests selected by Surefire can still run in the `test` phase as usual, unless configured otherwise;
- Use `-Dtest=GreetingServiceTest` with `mvn test` to filter Surefire unit tests;
- A Failsafe command selecting one class/method will not produce the JAR if you invoke the goal directly without running enough of the lifecycle;
- Filter syntax can vary slightly across plugin versions, so when finalizing CI use the corresponding version/plugin docs.

Single unit test example:

```bash
mvn -B -ntp -Dtest=GreetingServiceTest test
```

If the name passed to `-Dit.test` matches no actual test, the plugin can report an error that the specified test was not found per the `failIfNoSpecifiedTests` policy. Read logs and reports; do not infer from an exit code alone that the entire integration suite ran.

## 14. Skipping ITs and the zero-tests policy

Sometimes you want a fast unit-test-only run:

```bash
mvn -B -ntp -DskipITs=true verify
```

`-DskipITs=true` is Failsafe's property to skip **integration test execution**; test sources can still be processed by the compiler. This is a convenient exception and **should not become the default in main CI** if release quality depends on ITs.

Distinctions:

| Setting | Scope of effect |
| --- | --- |
| `-DskipITs=true` | Failsafe skips running integration tests |
| `-Dtest=GreetingServiceTest` | Surefire selects only the matching unit test |
| `-Dit.test=GreetingServiceIT` | Failsafe selects only the matching IT |
| `-Dmaven.test.skip=true` | Supporting plugins can skip both test compilation and test execution; broad scope |
| `-DskipTests` | Usually used for Surefire; for Failsafe prefer `skipITs` per docs rather than assuming identical semantics |

**Do not use skip as a "fix" for failing integration tests.** If ITs are slow, consider tiering CI: a fast unit-test job, an IT `verify` job with appropriate infrastructure, and a nightly E2E job. However, a release pipeline must have a clear policy on mandatory test tiers.

### No tests discovered

If `No tests to run` is reported yet the build stays green, possible causes include:
- Class `GreetingServiceIntegrationTest` does not match Failsafe's default;
- Failsafe is not bound to the lifecycle;
- Test sits outside a source root so it was not compiled;
- JUnit Jupiter engine is missing;
- Test class has no valid methods;
- Incorrect `includes/excludes` or `it.test`.

Failsafe has the `failIfNoTests` parameter. If a module **must have ITs**, you can set:

```xml
<configuration>
    <failIfNoTests>true</failIfNoTests>
</configuration>
```

This is a **configuration block for the Failsafe Plugin**, not a standalone POM; it causes the zero-IT condition to be treated as an error per plugin semantics. **Do not hard-enable it for every module in a reactor** if some modules only have unit tests or have no ITs, because those modules can fail despite being completely valid by design.

## 15. JUnit 5 tags and test grouping beyond naming patterns

JUnit Jupiter supports labeling tests via `@Tag`:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

class RemoteServiceIT {
    @Test
    @Tag("slow")
    void requiresExternalService() {
        // In a real project, the method needs assertions and appropriate fixtures/infrastructure.
    }
}
```

This is only an **annotation illustration**, not a complete integration test to copy into the sample project. It does not replace the runnable example in section 8.

The **naming pattern** determines whether a class belongs to the candidate set scanned by Failsafe. **JUnit tag filtering** can further select methods/tests among classes already recognized by the engine, when the plugin/provider is configured for the corresponding groups/tags.

Therefore:
- Putting `@Tag("integration")` on `PaymentIntegrationTest` **does not automatically ensure** Failsafe will scan the class by default, if the name still does not match the pattern;
- Renaming to `PaymentIT` without `@Test`/matching engine also yields zero test methods;
- Only when naming, includes/excludes, JUnit engine, and tag selection are aligned is suite organization unambiguous.

If you want to split groups like "slow/fast" or "DB/API", check the documentation for the JUnit Platform and Failsafe Plugin versions used in your project rather than mechanically applying TestNG/JUnit 4 configurations.

## 16. ITs needing external environments: combining pre/post-integration-test

A real-world integration test may need to:
1. Start a database/server container or fixture;
2. Create test data;
3. Call an API/SQL/message queue;
4. Verify results;
5. Stop resources and clean up data even when tests fail.

Maven provides matching phases:

```text
pre-integration-test  -> start service / prepare fixture
integration-test      -> failsafe:integration-test
post-integration-test -> stop service / cleanup
verify                -> failsafe:verify
```

The start/stop steps require separate plugin/execution bindings (for example, a plugin managing containers or servers) and accurate configuration. **Failsafe does not create infrastructure automatically** merely from the `*IT` name.

If an assertion in an IT fails, Failsafe's design gives `post-integration-test` a chance to run before `failsafe:verify` marks the build as failed. However, this mechanism does not handle every extreme case such as a killed CI machine, container runtime crash, or build error right when starting the service; CI-level cleanup/timeouts/retention are still required.

The hands-on exercise uses resources/JAR to **avoid requiring external tasks**. It is an example of testing interactions across multiple parts of the build, not representative of the full complexity of production-grade integration tests.

## 17. Verifying via logs and reports rather than only checking BUILD SUCCESS

After `mvn clean verify`, inspect:

```text
target/surefire-reports/
    TEST-com.example.it.GreetingServiceTest.xml
target/failsafe-reports/
    TEST-com.example.it.GreetingServiceIT.xml
    failsafe-summary.xml
```

A successful run in the example project has:
- Unit test suite: **1 test**, `0 failures`, `0 errors`;
- Integration test suite: **2 tests**, `0 failures`, `0 errors`;
- `failsafe:verify` goal completed.

These are the **expected test counts** when using the provided source files unmodified, without adding tests, assuming the plugin/engine work properly. Do not confuse them with the number of `.class` files in `target` or the number of downloaded JUnit dependencies.

If the log says:
```text
No tests to run.
```

you cannot conclude the suite ran properly. Check class naming, compiled test classes, and plugin bindings. A build can still sometimes report **BUILD SUCCESS** when no tests are discovered, depending on `failIfNoTests` and configuration.

When investigating:
- `target/surefire-reports` proves only **tests executed by Surefire**;
- `target/failsafe-reports` proves **tests executed by Failsafe**;
- `failsafe-summary.xml` is the data used by `verify` to decide the outcome;
- the same class appearing in both reports can indicate naming/patterns causing **duplicate execution**.

## 18. Common naming and discovery pitfalls

| Symptom | Cause to check | Fix |
| --- | --- | --- |
| `PaymentIntegrationTest` runs in `mvn test` | Name ends with `Test`, so Surefire picks it up | Rename to `PaymentIT`, or add Failsafe include and Surefire exclude |
| `PaymentIntegrationTest` does not run in Failsafe | `*IntegrationTest` is not in Failsafe's 3 default patterns | Use `*IT` or configure `includes` |
| `ITPaymentTest` runs twice | Starts with `IT`, ends with `Test`: matches both plugins | Use an unambiguous name or exclude in one plugin |
| `PaymentIT` does not appear on `mvn test` | Failsafe is bound to a phase after `test` | Run `mvn verify` |
| `PaymentIT` does not run even with `mvn verify` | Failsafe lacks configured executions or is skipped | Bind `integration-test` and `verify`, check `skipITs` |
| No IT report | No matching tests, phase did not run, or plugin failed | Inspect `target/test-classes`, reports, logs, and includes |
| Created `src/it/java` only and ITs disappeared | Maven does not compile this folder automatically | Add test source root via Build Helper or build config |
| Class has `@Test` yet does not run | Not scanned, missing Jupiter engine, or invalid class/method | Check name, provider, test dependencies, and reports |
| Unclear which plugin ran a class | Both Surefire and Failsafe can use JUnit 5 | Check report location and plugin lines in Maven log |
| Adding a new Failsafe include broke old `*IT` tests | Overrode `includes` without keeping the three default patterns | List all patterns to keep explicitly |
| IT fails yet `mvn integration-test` returns success | Failsafe defers failure decision until the `verify` goal | Run `mvn verify` |
| Test environment was not cleaned up | Invoked `integration-test` only, skipping `post-integration-test` | Run lifecycle to `verify` and configure teardown |
| IT reports missing JAR | Invoked goal directly or ran before `package` phase | Run `mvn clean verify`; verify exact artifact name |
| Same tests run multiple times | Overly broad includes/excludes or multiple executions | Check effective POM and logs/reports |
| `-Dtest` does not select IT | That is Surefire's property | Use `-Dit.test` when selecting Failsafe tests |
| `-DskipITs` makes IT count 0 | Tests intentionally skipped | Remove skip when verifying a release |
| CI build is green despite no tests discovered | `failIfNoTests` not enabled/applicable | Check reports and consider enabling rule per module |
| JUnit 5 `@Tag` has no effect | Plugin lacks tag selection config or class fails naming match | Check JUnit Platform provider and plugin filters |
| IT class missing in `target/test-classes` | Test compilation did not run or wrong source root | Run `mvn test-compile`, check compiler logs |
| Parent POM adds Failsafe yet child does not run | Plugin only in `pluginManagement` or execution not applied | Inspect child's effective POM |

### Ordered debugging procedure

1. Read the exact IT file/class name and package name.
2. Identify the source root path: `src/test/java` or `src/it/java` (and whether it is registered).
3. Run `mvn -B -ntp test-compile`; check for the compiled test class in `target/test-classes`.
4. Inspect `pom.xml`, `pluginManagement`, and `<build><plugins>`.
5. Run `mvn help:effective-pom -Doutput=effective-pom.xml` to see the actual Surefire/Failsafe and merged profiles/parent.
6. Compare `includes/excludes` of each plugin; avoid overlaps.
7. Check `junit-jupiter` dependency and JUnit Platform engine.
8. Run `mvn -B -ntp clean verify`.
9. Inspect both `target/surefire-reports` and `target/failsafe-reports`.
10. Conclude the suite works only when **the expected number of test methods executed** and `failsafe:verify` confirmed the result.

If detailed logs are needed:

```bash
mvn -X -B -ntp verify
```

Debug logs may contain test infrastructure settings, URLs, and sensitive properties; do not share raw logs publicly before reviewing them.

## 19. Multi-module Maven, parent, and pluginManagement

In a multi-module reactor, each module has its own source roots, dependencies, and build configuration. For example:
- `core` has only unit tests, no ITs;
- `adapter` has unit tests and ITs;
- `e2e-tests` contains only integration/end-to-end tests.

You can manage **versions** of Surefire/Failsafe in the parent's `<pluginManagement>`, but a plugin merely listed in `pluginManagement` **does not automatically make every module run a new execution**. To run Failsafe, the plugin/execution must be applied in `<build><plugins>` or an appropriate inherited configuration.

If a parent POM declares Failsafe in `<build><plugins>` so all children inherit it, modules without ITs may not produce expected reports/tests; enabling `failIfNoTests=true` globally can cause unnecessary reactor failures. Define **which modules must have ITs** and which do not, and maintain clear CI job separation.

For each module:
- check the effective POM of that specific module;
- inspect `target/test-classes` of that specific module;
- read `target/failsafe-reports` inside that module;
- do not use root reports to conclude all modules have ITs.

Example running a single module in a reactor:

```bash
mvn -pl :adapter -am verify
```

`-pl` selects the module with artifactId `adapter` (if it exists); `-am` builds the required upstream modules. This is **illustrative syntax**, not a module claimed to exist in the example project. Accompanying modules may also run tests per their configuration; if you want to test one specific module, review the CI plan rather than assuming `-am` only runs dependency compilation.

## 20. Self-check exercises

1. Which three class-name patterns does Failsafe recognize by default?
2. Why is `OrderIntegrationTest.java` not executed by Failsafe by default even though it contains the word "Integration"?
3. Can `OrderIntegrationTest.java` be executed by Surefire by default? Why?
4. Which plugin(s) does `ITOrderTest.java` match if default includes are kept?
5. When running `mvn test`, is an `OrderIT.java` class executed by Failsafe?
6. Which goals must be configured for Failsafe to run in the lifecycle?
7. Why is `mvn verify` a better standard choice than `mvn integration-test`?
8. When adding `**/*IntegrationTest.java` to Failsafe includes, should you add excludes in Surefire?
9. Why might an IT file in `src/it/java` not be compiled? Which configuration can add a test source root?
10. How does `-Dit.test=OrderIT` differ from `-Dtest=OrderTest`?
11. Which report directories should you inspect to detect a test class running twice?
12. If the class name is right and it has JUnit `@Test` yet still does not run, name three causes unrelated to naming.
13. When an IT requires the packaged JAR, should you use `mvn test` or `mvn verify`?
14. Why does `@Tag("integration")` not automatically replace Failsafe's naming patterns?
15. Should `failIfNoTests=true` be enabled for all modules in a reactor?

## 21. Checklist before bringing integration tests into CI

- [ ] Name integration tests consistently, preferring `*IT.java` unless specific requirements dictate otherwise.
- [ ] Avoid IT names overlapping Surefire's default patterns, especially `ITSomethingTest.java`.
- [ ] If using `*IntegrationTest.java`, configure both Failsafe include **and** Surefire exclude.
- [ ] If configuring Failsafe `includes`, retain any default patterns still needed.
- [ ] Ensure IT classes live in test source roots that Maven actually compiles.
- [ ] Ensure test dependencies include the proper JUnit 5 API and engine.
- [ ] Failsafe Plugin has a pinned version and executions for `integration-test` and `verify`.
- [ ] Pipeline runs up to the `verify` phase instead of stopping at `integration-test`.
- [ ] If external infrastructure exists, configure start/stop in `pre`/`post-integration-test` plus CI cleanup mechanisms.
- [ ] Distinguish unit reports from integration reports and check the count of tests actually executed.
- [ ] Do not enable `skipITs` or `maven.test.skip` by default in release jobs.
- [ ] For modules requiring ITs, consider `failIfNoTests`, without applying it to modules without ITs.
- [ ] In multi-module projects, verify each module has appropriate configuration and reports.
- [ ] If ITs use a packaged artifact, do not invoke goals directly before the artifact is created.

**Conclusion:** In Maven, the class name is part of **test discovery**. Surefire selects `*Test`/`*Tests` classes by default; Failsafe selects `IT*`/`*IT`/`*ITCase` by default. For integration tests to run properly, you need all of: **compiled test classes**, **test engine/annotations**, **includes/excludes patterns**, **lifecycle-bound Failsafe executions**, and **`mvn verify`** to verify results after environment cleanup. The simple `*IT.java` naming rule together with `target/failsafe-reports` is usually the easiest to verify and least error-prone approach.

## Official references

- [Apache Maven Failsafe Plugin — Inclusions and Exclusions](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/inclusion-exclusion.html)
- [Apache Maven Surefire Plugin — Inclusions and Exclusions](https://maven.apache.org/surefire/maven-surefire-plugin/examples/inclusion-exclusion.html)
- [Apache Maven Failsafe Plugin — Introduction, Integration Test Lifecycle](https://maven.apache.org/surefire/maven-failsafe-plugin/)
- [Apache Maven Failsafe Plugin — Usage and Lifecycle Binding](https://maven.apache.org/surefire/maven-failsafe-plugin/usage.html)
- [Apache Maven Failsafe Plugin — failsafe:integration-test](https://maven.apache.org/surefire/maven-failsafe-plugin/integration-test-mojo.html)
- [Apache Maven Failsafe Plugin — failsafe:verify](https://maven.apache.org/surefire/maven-failsafe-plugin/verify-mojo.html)
- [Apache Maven Surefire Plugin — surefire:test](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html)
- [Apache Maven Surefire Plugin — Using JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [MojoHaus Build Helper — add-test-source](https://www.mojohaus.org/build-helper-maven-plugin/add-test-source-mojo.html)
