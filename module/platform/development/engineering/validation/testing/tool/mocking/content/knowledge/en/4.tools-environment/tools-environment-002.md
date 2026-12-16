# Declaring `mockito-core` and `mockito-junit-jupiter` in Gradle or Maven

## 1. Purpose and role of each library

To write Java unit tests that isolate dependencies with Mockito, a project needs a library for creating test doubles and a test framework to run and assert results. When using **JUnit Jupiter (JUnit 5)**, you typically need the following components:

| Artifact | Role | Scope |
| --- | --- | --- |
| `org.mockito:mockito-core` | APIs for `mock()`, `when()`, `thenReturn()`, `verify()`, `ArgumentCaptor`, `@Mock`, `@InjectMocks`, and core mocking mechanisms | Test |
| `org.mockito:mockito-junit-jupiter` | Integrates Mockito with JUnit Jupiter via `MockitoExtension` to create and manage annotated mocks, support mock test parameters, and validate stubbing | Test |
| `org.junit.jupiter:junit-jupiter` | `@Test`, assertions, lifecycle, and the JUnit Jupiter test engine for executing tests | Test |

`mockito-core` **does not automatically run JUnit tests**; `mockito-junit-jupiter` **does not replace JUnit Jupiter**. Conversely, `mockito-junit-jupiter` has a transitive dependency on `mockito-core` in standard Mockito releases. This lesson still declares **both** artifacts explicitly to make the separation of responsibilities visible and ensure they use the same version. In projects that already manage dependencies centrally with a BOM/platform, follow the project's BOM to avoid conflicting version declarations.

The examples below use **Java 17**, **Mockito 5.20.0**, **JUnit Jupiter 5.12.2**, and **Maven Surefire 3.5.3** as an illustrative version set, not as a claim that these are the newest releases. When applying to an existing project, choose versions compatible with your JDK, build tool, and project BOM; keep `mockito-core` and `mockito-junit-jupiter` at the same version. Mockito 5 requires Java 11 or higher, making Java 17 a suitable choice for the examples.

## 2. Declaring in Gradle

### 2.1. Gradle Groovy DSL (`build.gradle`)

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.2'
    testImplementation 'org.mockito:mockito-core:5.20.0'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.20.0'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

`testImplementation` adds libraries to the test classpath for code in `src/test/java` without putting these dependencies onto the production compile classpath the way `implementation` does. `mavenCentral()` is where Gradle downloads public artifacts; `useJUnitPlatform()` instructs the `test` task to run on JUnit Platform so JUnit Jupiter tests are discovered.

### 2.2. Gradle Kotlin DSL (`build.gradle.kts`)

If the project uses Kotlin DSL, the equivalent declaration is:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.12.2")
    testImplementation("org.mockito:mockito-core:5.20.0")
    testImplementation("org.mockito:mockito-junit-jupiter:5.20.0")
}

tasks.test {
    useJUnitPlatform()
}
```

Use only the **one** syntax that matches your existing build file. In larger projects, centralize versions in a version catalog or dependency management mechanism, but the goal remains ensuring the test classpath contains JUnit Jupiter, Mockito core, and the Jupiter integration.

Run tests using the project wrapper:

```bash
# macOS or Linux
./gradlew test

# Windows PowerShell
.\gradlew.bat test
```

If the project does not have a Gradle Wrapper yet, use `gradle test` when Gradle is installed, or generate the wrapper according to your project's workflow. There is no need to install Mockito as a separate program.

## 3. Declaring in Maven (`pom.xml`)

With Maven, testing artifacts must use `<scope>test</scope>`. Example of a minimal `pom.xml` for a Java 17 project:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>mockito-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.jupiter.version>5.12.2</junit.jupiter.version>
        <mockito.version>5.20.0</mockito.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.jupiter.version}</version>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.mockito</groupId>
            <artifactId>mockito-core</artifactId>
            <version>${mockito.version}</version>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.mockito</groupId>
            <artifactId>mockito-junit-jupiter</artifactId>
            <version>${mockito.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.3</version>
            </plugin>
        </plugins>
    </build>
</project>
```

The `junit.jupiter.version` and `mockito.version` properties let you update versions in a single place. **Surefire** executes Maven tests; a modern version like the one shown supports JUnit Platform. The **Compiler plugin** reads `maven.compiler.release` to compile targeting Java 17. If your project has a `parent`, `dependencyManagement`, or `pluginManagement`, merge this configuration with what already exists rather than overwriting your project's `pom.xml`.

Run tests from the directory containing `pom.xml`:

```bash
mvn test
```

For projects with a Maven Wrapper, you can use `./mvnw test` on macOS/Linux or `.\mvnw.cmd test` on Windows PowerShell.

## 4. Writing a test to confirm the configuration works

Place application code in `src/main/java` and tests in `src/test/java`. For both Gradle and Maven, the standard Java layout is:

```text
src/
  main/java/com/example/reservation/
    StockLookup.java
    ReservationPolicy.java
  test/java/com/example/reservation/
    ReservationPolicyTest.java
```

Create two simple classes (in the example, each class is in a file of the same name under `src/main/java/com/example/reservation`):

```java
// StockLookup.java
package com.example.reservation;

public interface StockLookup {
    int availableUnits(String sku);
}
```

```java
// ReservationPolicy.java
package com.example.reservation;

public final class ReservationPolicy {
    private final StockLookup stockLookup;

    public ReservationPolicy(StockLookup stockLookup) {
        this.stockLookup = stockLookup;
    }

    public boolean canReserve(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        return stockLookup.availableUnits(sku) >= quantity;
    }
}
```

`ReservationPolicy` receives `StockLookup` via its constructor, so a unit test can isolate the inventory source without touching a database. Create `ReservationPolicyTest.java` under `src/test/java/com/example/reservation`:

```java
package com.example.reservation;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ReservationPolicyTest {
    @Mock
    StockLookup stockLookup;

    @Test
    void permitsReservationWhenStockIsSufficient() {
        // Arrange: stub controls indirect input data.
        when(stockLookup.availableUnits("BOOK-1")).thenReturn(5);
        ReservationPolicy policy = new ReservationPolicy(stockLookup);

        // Act & Assert: check business outcome.
        assertTrue(policy.canReserve("BOOK-1", 2));
    }

    @Test
    void rejectsInvalidQuantityWithoutCallingStockLookup() {
        ReservationPolicy policy = new ReservationPolicy(stockLookup);

        assertThrows(IllegalArgumentException.class,
                () -> policy.canReserve("BOOK-1", 0));
    }
}
```

In the first test, `MockitoExtension` initializes the `@Mock` field before the test runs; `when(...).thenReturn(...)` configures the stub; JUnit Jupiter executes the `@Test` method and checks the assertion. The second test avoids configuring an unnecessary stub because the SUT rejects invalid quantities before querying stock. Writing it this way helps catch tests that depend on unnecessary details.

### 4.1. When is `MockitoExtension` needed?

If you create mocks manually via `Mockito.mock(StockLookup.class)`, you can use `mockito-core` **without** `@ExtendWith(MockitoExtension.class)`. For example:

```java
StockLookup lookup = org.mockito.Mockito.mock(StockLookup.class);
org.mockito.Mockito.when(lookup.availableUnits("BOOK-1")).thenReturn(5);
```

When you want Mockito to manage `@Mock`, `@Captor`, `@InjectMocks`, or mock parameters in test methods, use `@ExtendWith(MockitoExtension.class)` with JUnit Jupiter. The extension also helps detect redundant stubbing under its default strict mode. Do not also call `MockitoAnnotations.openMocks(this)` when already using the extension, as doing so duplicates initialization and creates confusion.

`@InjectMocks` can automatically inject `@Mock` fields into the SUT when the structure matches, but **explicit constructor injection** like in the example is usually easier to read and control. `@InjectMocks` is not a full dependency injection container; it does not guarantee that all dependencies are validly configured.

### 4.2. When are `verify()` and `ArgumentCaptor` needed?

`mockito-core` also provides `verify(...)` to verify invocations and `ArgumentCaptor` to capture arguments passed to a dependency. Only use them when **the interaction is a business requirement**, such as sending the exact amount to a payment gateway. When you only need to check the return value of `canReserve(...)`, an assertion on `true`/`false` is enough; mechanically verifying the call count of `availableUnits(...)` can make tests fragile during refactoring.

## 5. Common configuration errors

| Symptom | Common cause | How to check and fix |
| --- | --- | --- |
| `package org.mockito.junit.jupiter does not exist` | Missing `mockito-junit-jupiter` on the test classpath | Add the right artifact in `testImplementation` or `<scope>test</scope>`; refresh/sync dependencies |
| `package org.mockito does not exist` | Missing `mockito-core` or tests are being compiled with the wrong classpath | Check dependencies, repositories, and file location under `src/test/java` |
| `@Test` tests not discovered | JUnit Platform not enabled in Gradle, missing JUnit Jupiter engine, or Surefire is too old | Check `useJUnitPlatform()`, `junit-jupiter`, and the Surefire version |
| `@Mock` field is `null` | Annotations were not initialized by Mockito | Add `@ExtendWith(MockitoExtension.class)` to the test class (or choose another initialization mechanism consistently) |
| `UnnecessaryStubbingException` | A `when(...)` stub was not used in the test execution path | Remove the redundant stubbing or adjust the test for the right scenario; avoid masking the error with `lenient()` |
| `NoSuchMethodError` or runtime conflicts | Mixing Mockito/JUnit/extension versions via transitive dependencies | Inspect the dependency tree and align versions via a BOM/platform |
| Maven reports a Java release error | The JDK running Maven does not support the chosen `maven.compiler.release` | Check `java -version`, `mvn -version`, and the project's required JDK |

You can inspect resolved dependencies to diagnose conflicts:

```bash
# Gradle
./gradlew dependencies --configuration testRuntimeClasspath

# Maven
mvn dependency:tree
```

On Windows, replace `./gradlew` with `.\gradlew.bat` as shown above. When tests run, Gradle reports typically reside under `build/reports/tests/test/`, while Maven Surefire reports reside under `target/surefire-reports/`. If you are using a newer JDK and see a warning related to Mockito's dynamic agent attachment, distinguish a **JVM warning** from a compile/missing-dependency error; how you configure the Java agent depends on the Mockito version and build tool in use.

## 6. Practice and checklist

After finishing the declarations, perform the following steps yourself:

1. Run `ReservationPolicyTest` with Gradle or Maven; verify that **two tests are discovered and pass**.
2. Change `thenReturn(5)` to `thenReturn(1)` in the first test, change the assertion to `assertFalse(...)`, and verify the rejection condition when stock is insufficient. Modifying this test requires no database changes.
3. Try removing `@ExtendWith(MockitoExtension.class)` while keeping `@Mock`: identify why the field is not initialized before the SUT uses it.
4. Restore the extension and remove any unused `when(...)`; re-run the tests to understand unused stubbing detection.

Before finishing the lesson, verify: are `mockito-core` and `mockito-junit-jupiter` at the same version? Are all three JUnit/Mockito dependencies in **test** scope? Does Gradle have `useJUnitPlatform()` enabled or does Maven have a compatible Surefire version? Do tests use `org.junit.jupiter.api.Test` and `org.mockito.junit.jupiter.MockitoExtension` from the right packages?

**Remember:** `mockito-core` brings the APIs for creating, stubbing, and verifying test doubles; `mockito-junit-jupiter` provides `MockitoExtension` for integrating with the JUnit Jupiter lifecycle. Declare them in test scope, align their versions, enable the appropriate test engine, and use the extension when annotations are needed. Proper configuration lets Java unit tests run independently and focus on the behavior of the class under test.
