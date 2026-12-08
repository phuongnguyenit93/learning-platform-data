# Selecting Tests with -Dit.test and Using skipITs Properly in Maven

## 1. Objective: run only the needed ITs, or skip ITs without skipping unit tests

In a Java project using Maven, a test suite is typically split into two groups:

- **Unit test (UT):** verifies a small function/class or behavior, usually without needing a database, HTTP service, or external filesystem.
- **Integration test (IT):** verifies collaborating components: service ↔ repository, client ↔ HTTP endpoint, code ↔ filesystem, application ↔ database/container, and real I/O boundaries.

In Maven, **Maven Surefire Plugin** usually runs UTs in the `test` phase; **Maven Failsafe Plugin** runs ITs in `integration-test` and checks results in `verify`. Developers often want to re-run a single failing IT instead of the whole suite:

```bash
mvn clean verify "-Dit.test=FileStoreIT"
```

Another common need is checking unit tests, compilation, and packaging while temporarily skipping ITs:

```bash
mvn clean verify -DskipITs=true
```

These two commands are fundamentally different:
- `-Dit.test=...` **selects which ITs Failsafe will run**.
- `-DskipITs` **instructs Failsafe to skip running ITs**, rather than selecting a single IT.
- `-DskipITs` **does not automatically turn off Surefire unit tests** and **does not automatically skip every plugin** bound to the lifecycle.

This lesson uses **Maven 3.9.x**, **Maven Failsafe Plugin 3.5.2**, **Maven Surefire Plugin 3.5.2**, **Maven Compiler Plugin 3.13.0**, **Java 17**, and **JUnit Jupiter 5.11.4**. Versions are pinned because `skipTests` semantics in newer Failsafe releases **have changed**; do not state one rule as permanently universal.

You will learn:
1. How to use Failsafe in the default lifecycle and why to run `mvn verify`.
2. How to distinguish Surefire's `-Dtest` from Failsafe's `-Dit.test`.
3. How to select one IT class, multiple classes, wildcards, or exclude patterns.
4. How to understand method-selection limits across test providers/versions.
5. How to use `-DskipITs` to skip **running ITs** while keeping **test compilation and unit tests**.
6. How to distinguish `skipITs`, `skipTests`, and `maven.test.skip`.
7. How to write complete Java 17 POM and test files, practice each command, and inspect reports.
8. How to diagnose unmatched selector errors, CI issues, and multi-module builds.

## 2. Mechanism: where do Surefire and Failsafe differ?

### 2.1. Quick comparison of the two Maven plugins

| Aspect | Surefire | Failsafe |
| --- | --- | --- |
| Common purpose | Unit tests | Integration tests |
| Test execution goal | `surefire:test` | `failsafe:integration-test` |
| IT result verification goal | No equivalent IT verify goal | `failsafe:verify` |
| Lifecycle phase | `test` | `integration-test` and `verify` |
| Default class patterns | `Test*.java`, `*Test.java`, `*Tests.java`, `*TestCase.java` | `IT*.java`, `*IT.java`, `*ITCase.java` |
| CLI test selection | `-Dtest=CalculatorTest` | `-Dit.test=FileStoreIT` |
| Report directory | `target/surefire-reports` | `target/failsafe-reports` |

Default patterns apply only when the POM has not overridden `includes`/`excludes`; Failsafe can still pick up differently named classes via configuration. Test files of both groups normally reside in `src/test/java` and are both compiled by `compiler:testCompile` into `target/test-classes`. **The main difference is which plugin discovers/runs them in which phase**, not two different kinds of Java bytecode.

### 2.2. Failsafe does not run automatically if only the version is declared

With `packaging=jar`, Surefire's goal is bound by Maven to `test` via default lifecycle mapping. By contrast, Failsafe ITs require **explicit execution configuration** in `<build><plugins>`:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.2</version>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

This is a **POM fragment**, not a complete file. Both goals have corresponding default lifecycle phases, so explicit `<phase>` tags are not strictly required in this sample. Without a proper execution, `mvn verify` may skip Failsafe even if the POM has a JUnit dependency and a file named `SomethingIT.java`.

### 2.3. Why must you run through verify?

A typical build lifecycle includes:

```text
compile                  -> compiles application code
test-compile             -> compiles test classes
test                     -> Surefire runs UTs
package                  -> creates JAR/WAR
pre-integration-test     -> can start server/database/container
integration-test         -> Failsafe runs ITs
post-integration-test    -> can stop/clean up server, database
verify                   -> Failsafe reads summary, confirms IT PASS/FAIL
```

This is an abbreviated diagram: Maven has additional phases and plugin executions depending on the POM.

Failsafe is designed so that when a test assertion fails, `integration-test` **records the result** and lets the lifecycle continue to `post-integration-test` before `failsafe:verify` decides the build failed. If you run:

```bash
mvn integration-test
```

Maven stops before cleanup and the `verify` goal. **Never use `BUILD SUCCESS` at `integration-test` to prove ITs passed.** The standard command for the full pipeline is:

```bash
mvn clean verify
```

When infrastructure startup/teardown exists, this also avoids skipping service shutdown due to halting the lifecycle too early.

### 2.4. Compiling tests does not mean running tests

`mvn test-compile` can produce:
- `target/test-classes/com/example/itlab/FileStoreTest.class`;
- `target/test-classes/com/example/itlab/FileStoreIT.class`;
- `target/test-classes/com/example/itlab/UnicodeIT.class`.

These bytecode files only prove Java test sources **compiled**, not that Surefire/Failsafe executed assertions. Conversely, `-DskipITs` can leave IT classes compiled while zero IT test methods executed in that build. Always inspect reports and executed test counts.

## 3. -Dit.test: filter for integration tests

### 3.1. Single-class syntax

Failsafe has parameter `test` with User Property `it.test`. To run one IT class:

```bash
mvn clean verify "-Dit.test=FileStoreIT"
```

The value can simply be the class name without `.java`. For tests in specific packages or complex source trees, Failsafe also supports name/path patterns per plugin docs. Quoting the entire argument avoids special-character parsing issues in PowerShell and other shells.

**Note:** selecting a Failsafe test class **does not skip Surefire UTs**. As Maven runs up to `verify`, the `test` phase occurs earlier and Surefire still runs UTs per default configuration.

### 3.2. One, multiple, or patterns

| Requirement | Practice command |
| --- | --- |
| Only `FileStoreIT` | `mvn clean verify "-Dit.test=FileStoreIT"` |
| Only `UnicodeIT` | `mvn clean verify "-Dit.test=UnicodeIT"` |
| Two IT classes | `mvn clean verify "-Dit.test=FileStoreIT,UnicodeIT"` |
| Any class ending in `IT` | `mvn clean verify "-Dit.test=*IT"` |
| Classes prefixed with `File` | `mvn clean verify "-Dit.test=File*IT"` |
| Select all ITs except `UnicodeIT` | `mvn clean verify "-Dit.test=*IT,!UnicodeIT"` |

Per Failsafe documentation, `it.test` supports comma-separated class/pattern values, wildcards, and exclusions with the `!` prefix. An `-Dit.test` selector normally overrides Failsafe's regular `includes/excludes` list; additional mechanisms such as TestNG suites, JUnit groups/tags, and other providers may follow separate rules. For complex filters, consult docs for your exact version and **inspect the report** rather than relying solely on syntax.

### 3.3. Selecting methods with `#` requires checking the provider

Failsafe documents syntax such as:

```bash
mvn clean verify "-Dit.test=FileStoreIT#writesAndReads"
```

However, method-filtering support has varied historically across JUnit 4, TestNG, and JUnit 5/JUnit Platform. Some examples in docs specifically note **JUnit 4 and TestNG**; with JUnit Jupiter you must also check behavior for parameterized/dynamic tests and display names.

Therefore **the runnable demo in this lesson only guarantees results when filtering by class name**. You can try `#method` on your project, yet confirm via the Failsafe report that the intended method actually ran and verify your provider/version. Never assume every JUnit 4 method syntax works identically on JUnit 5.

### 3.4. No matching tests: do not silently PASS

If you mistype:

```bash
mvn clean verify "-Dit.test=FileStroeIT"
```

instead of `FileStoreIT`, Failsafe 3.5.2 has parameter `failIfNoSpecifiedTests` (defaulting to `true`), which raises an error when zero tests match the selector. The corresponding User Property is `failsafe.failIfNoSpecifiedTests`.

Do not disable this flag in CI just to avoid selector errors. A green job with **zero ITs executed** is far riskier than an explicit failure. `failIfNoTests` (running ITs with no selector specified) and `failIfNoSpecifiedTests` (when a specific selector was requested) cover two different cases.

When an IT is not found:
1. Check spelling and case sensitivity of the class/package/pattern.
2. Check whether Failsafe executions are bound to the lifecycle.
3. Check the file in `src/test/java` and compiled class in `target/test-classes`.
4. Check which module holds the class in a multi-module reactor.
5. Check the JUnit engine/test provider and `@Test`.
6. Inspect plugin debug logs/`target/failsafe-reports` if needed.
7. Run a baseline `mvn clean verify` with no filter to verify the initial convention.

### 3.5. Surefire uses -Dtest, not -Dit.test

Two distinct selectors:

```bash
mvn test "-Dtest=FileStoreTest"
mvn verify "-Dit.test=FileStoreIT"
```

- `-Dtest` is for **Surefire**.
- `-Dit.test` is for **Failsafe**.

The second command does not mean "run only `FileStoreIT` across the whole build": Surefire unit tests can still run beforehand. To select exactly one UT and one IT in the same lifecycle:

```bash
mvn clean verify "-Dtest=FileStoreTest" "-Dit.test=FileStoreIT"
```

In a multi-module project, a selector passed at the root can affect other modules with matching plugin goals. Scope plugin executions to the right module or use Maven module-selection flags intentionally.

## 4. skipITs skips only Failsafe IT execution

### 4.1. Main command

```bash
mvn clean verify -DskipITs=true
```

Shorthand is also valid:

```bash
mvn clean verify -DskipITs
```

In Failsafe 3.5.2, `skipITs` is the User Property for parameter `<skipITs>`. When true, Failsafe skips **running integration tests** and skips the corresponding IT result verification step per plugin mechanics. This is the right option when you want a faster local build while keeping Surefire unit tests.

What **still executes**:
- compiling main Java sources;
- compiling test Java sources, including `*IT.java` files;
- Surefire unit tests in the `test` phase;
- packaging artifacts and other phases/plugins without matching skip conditions.

`skipITs` does not mean "skip all of Maven `verify`". The build can still fail due to unit test errors, compiler errors, JAR packaging failures, or other plugin failures.

### 4.2. skipITs does not disable plugins starting containers or databases

A real project may configure:
- `pre-integration-test`: plugin starts database, Jetty, or Docker;
- `integration-test`: Failsafe runs ITs;
- `post-integration-test`: plugin stops service;
- `verify`: Failsafe checks results.

When running `mvn verify -DskipITs`, **Failsafe knows to skip ITs**, yet independently bound start/stop plugins **do not automatically honor this flag**. If containers still start, that is not Failsafe "ignoring `skipITs`".

Solutions:
- put all integration-testing plugins in a profile;
- or pass matching skip conditions to **each** start/stop plugin and Failsafe;
- ensure cleanup remains intact if tests fail or builds abort;
- separate UT-only jobs from jobs truly needing ITs and infrastructure.

Automatically "skipping ITs" in Failsafe does not make Maven skip the `pre-integration-test` or `post-integration-test` phases.

### 4.3. skipITs=true can be hardcoded in a POM

A POM fragment like:

```xml
<configuration>
    <skipITs>true</skipITs>
</configuration>
```

placed in the Failsafe plugin causes ITs to be skipped by default in that module. Do not put this in a parent/release build unintentionally; `-Dit.test=FileStoreIT` **does not automatically override** a `skipITs=true` setting.

To control it via a custom-named property, you can use:

```xml
<properties>
    <skip.integration.tests>false</skip.integration.tests>
</properties>
```

and Failsafe config:

```xml
<configuration>
    <skipITs>${skip.integration.tests}</skipITs>
</configuration>
```

Then the CLI flag to toggle the POM property is `-Dskip.integration.tests=true`. This is an **alternative configuration example**. The runnable POM in section 6 does not need this fragment since `skipITs=false` by default and `-DskipITs=true` can be passed directly.

## 5. Do not confuse skipITs, skipTests, and maven.test.skip

### 5.1. Semantics in Failsafe version 3.5.2

Official Failsafe **3.5.2** documentation states:
- `-DskipITs`: skips only Failsafe integration tests; **test classes are still compiled**.
- `-DskipTests`: Surefire honors this flag, and Failsafe 3.5.2 also honors this property; thus it usually skips **both UT and IT execution**.
- `-Dmaven.test.skip=true`: honored by Compiler Plugin, Surefire, and Failsafe; **skips both test compilation** and test execution.
- `-Dit.test=SomeIT`: filters one or more IT classes; **not a skip flag**.
- `-Dtest=SomeTest`: filters Surefire unit tests; **not an IT skip flag**.

**Version warning:** starting with **Failsafe 3.6.0**, updated documentation notes Failsafe no longer binds the `skipTests` parameter to the `skipTests` user property as before. Thus `-DskipTests` behavior can differ in builds using newer Failsafe releases; using `-DskipITs` expresses the intent to skip ITs more clearly.

### 5.2. Decision table on a standard project with Surefire/Failsafe 3.5.2

| Command | Unit tests | Integration tests | Compile test sources |
| --- | --- | --- | --- |
| `mvn clean verify` | Yes | Yes | Yes |
| `mvn clean verify "-Dit.test=FileStoreIT"` | Yes | Only `FileStoreIT` | Yes |
| `mvn clean verify -DskipITs` | **Yes** | **No** | **Yes** |
| `mvn clean verify -DskipTests` | No | No (Failsafe 3.5.2) | Yes |
| `mvn clean verify -Dmaven.test.skip=true` | No | No | **No** |
| `mvn clean test` | Yes | Not yet at IT phase | Yes |
| `mvn clean test-compile` | Not run yet | Not run yet | Yes |

The table describes standard plugins when no other executions run tests independently. If a project has custom integration plugins or build profiles, reading the table alone is insufficient; inspect the effective POM and plugin logs. **Do not use `-Dmaven.test.skip` when you still want the compiler to catch broken test sources.**

### 5.3. What if both an IT selector and skipITs are supplied?

```bash
mvn clean verify "-Dit.test=FileStoreIT" -DskipITs=true
```

The command supplies both a selector and an execution skip request. `skipITs=true` makes Failsafe skip running ITs; there is no "selector rule that re-enables skipped tests". To run `FileStoreIT`, remove the skip flag and verify no parent/profile hardcodes skip to true.

### 5.4. CI must distinguish Skipped from Passed

A job running `mvn clean verify -DskipITs` can succeed even though **0 ITs executed**. Never describe that job as "all unit and integration tests passed". Maintain two clear stages:
- Fast feedback job: compile + UT + relevant quality checks, intentionally using `skipITs`.
- Integration/release job: run `mvn clean verify` with real ITs, collect Failsafe reports, and require PASS.

If ITs are slow, split suites by tags/modules or select test groups per policy, yet maintain a final checkpoint covering critical integration behavior.

## 6. Complete hands-on example: Java 17, JUnit 5, 1 UT, and 3 ITs

We will build a class that reads/writes UTF-8 files. The UT checks validation without creating files. The ITs actually read/write inside JUnit temporary directories. This establishes a filesystem integration boundary sufficient to observe Maven without needing Docker, a database, or an internet service. In real projects, ITs typically exercise networks/databases with separate setup/teardown.

### 6.1. Project layout

```text
failsafe-select-lab/
├── pom.xml
└── src/
    ├── main/java/com/example/itlab/
    │   └── FileStore.java
    └── test/java/com/example/itlab/
        ├── FileStoreTest.java
        ├── FileStoreIT.java
        └── UnicodeIT.java
```

- `FileStoreTest` has the `Test` suffix, selected by Surefire by default.
- `FileStoreIT` and `UnicodeIT` have the `IT` suffix, selected by Failsafe by default.
- All three test files live under `src/test/java` and are compiled by `testCompile`.
- No custom separate test source roots are created so the example runs easily in IDEs and CI.

### 6.2. Complete `pom.xml` file

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>failsafe-select-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.11.4</junit.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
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
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.5.2</version>
                <executions>
                    <execution>
                        <id>integration-checks</id>
                        <goals>
                            <goal>integration-test</goal>
                            <goal>verify</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

POM explanation:
1. `maven.compiler.release=17` requests Java 17-compatible bytecode/APIs from the compiler.
2. JUnit Jupiter is declared with `scope=test`; no JUnit runtime dependency is added to the product.
3. Both Surefire and Failsafe are pinned to `3.5.2`, modern enough for JUnit Jupiter and clear for observing skip flags.
4. Failsafe binds both goals into the lifecycle, ensuring `mvn verify` runs ITs and inspects the summary.
5. No `<skipITs>true</skipITs>` or hardcoded selector; all experiments are controlled via CLI.

### 6.3. File `src/main/java/com/example/itlab/FileStore.java`

```java
package com.example.itlab;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Objects;

public final class FileStore {
    private final Path directory;

    public FileStore(Path directory) {
        this.directory = Objects.requireNonNull(directory);
    }

    private Path pathFor(String key) {
        if (key == null || !key.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid key");
        }
        return directory.resolve(key + ".txt");
    }

    public void save(String key, String value) throws IOException {
        Path path = pathFor(key);
        Files.createDirectories(directory);
        Files.writeString(path, Objects.requireNonNull(value),
                StandardCharsets.UTF_8);
    }

    public String load(String key) throws IOException {
        return Files.readString(pathFor(key),
                StandardCharsets.UTF_8);
    }
}
```

`FileStore` checks that the key contains only letters/digits/underscores/dashes before creating a file; this prevents a key like `../escape` from escaping the storage directory. `save` writes a UTF-8 string to a real file, and `load` reads the UTF-8 string back. The logic is just enough for UT (validation) and IT (filesystem boundary) without needing other frameworks.

### 6.4. File `src/test/java/com/example/itlab/FileStoreTest.java`

```java
package com.example.itlab;

import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertThrows;

final class FileStoreTest {
    @Test
    void rejectsUnsafeKeysBeforeIo() {
        FileStore store = new FileStore(Path.of("not-used"));
        assertThrows(IllegalArgumentException.class,
                () -> store.save("../escape", "data"));
    }
}
```

This is **1 unit test method**. `pathFor` throws `IllegalArgumentException` right before any file operation; the test needs no file creation and has no environment dependency. The class name ends with `Test`, so Surefire selects it by default.

### 6.5. File `src/test/java/com/example/itlab/FileStoreIT.java`

```java
package com.example.itlab;

import java.io.IOException;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import static org.junit.jupiter.api.Assertions.assertEquals;

final class FileStoreIT {
    @TempDir
    Path tempDir;

    @Test
    void writesAndReads() throws IOException {
        FileStore store = new FileStore(tempDir);
        store.save("greeting", "hello");
        assertEquals("hello", store.load("greeting"));
    }

    @Test
    void overwritesExistingRecord() throws IOException {
        FileStore store = new FileStore(tempDir);
        store.save("state", "old");
        store.save("state", "new");
        assertEquals("new", store.load("state"));
    }
}
```

Two integration test methods that genuinely write/read files inside a temporary directory supplied by JUnit `@TempDir`. `FileStoreIT` has the `IT` suffix, so Failsafe selects it by default. When running only `-Dit.test=FileStoreIT`, the count is **2 ITs**, not 1 (because one class has two methods).

### 6.6. File `src/test/java/com/example/itlab/UnicodeIT.java`

```java
package com.example.itlab;

import java.io.IOException;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import static org.junit.jupiter.api.Assertions.assertEquals;

final class UnicodeIT {
    @TempDir
    Path tempDir;

    @Test
    void preservesUtf8Text() throws IOException {
        FileStore store = new FileStore(tempDir);
        store.save("message", "Xin chào Việt Nam");
        assertEquals("Xin chào Việt Nam", store.load("message"));
    }
}
```

This is **1 independent integration test method** verifying UTF-8 is preserved across file I/O. Because `UnicodeIT` also has the `IT` suffix, the full Failsafe suite consists of 2 methods in `FileStoreIT` and 1 method in `UnicodeIT`, totaling 3.

### 6.7. Baseline command

Open a terminal in `failsafe-select-lab` and verify:

```bash
mvn -version
mvn clean verify
```

Requires Maven 3.9.x and JDK 17+ (or a matching compiler toolchain). On the first build, Maven may download plugins/JUnit from repositories. Once finished, the **expected** result:

```text
Surefire: FileStoreTest -> 1 UT passed
Failsafe: FileStoreIT  -> 2 IT passed
Failsafe: UnicodeIT    -> 1 IT passed
TOTAL: 1 UT and 3 IT, zero failures
```

This is an **explanatory summary**, not verbatim full Maven stdout. Generated report files typically include:

```text
target/surefire-reports/
target/failsafe-reports/
target/failsafe-reports/failsafe-summary.xml
```

Inspect reports after the run rather than relying on stale output files. `clean` guarantees no reports from a previous run remain.

### 6.8. Running only a single IT class

```bash
mvn clean verify "-Dit.test=FileStoreIT"
```

Expected:
- Surefire runs **1 UT** in `FileStoreTest` as normal.
- Failsafe runs **2 methods** in `FileStoreIT`.
- `UnicodeIT` does not run.
- `failsafe:verify` still verifies the summary of the selected IT subset.

Specifying a class via `it.test` is not equivalent to running "exactly one test method"; if the class has multiple `@Test` methods, all matching methods in that class normally run.

### 6.9. Selecting two classes, wildcards, or exclusions

```bash
mvn clean verify "-Dit.test=FileStoreIT,UnicodeIT"
mvn clean verify "-Dit.test=*IT"
mvn clean verify "-Dit.test=*IT,!UnicodeIT"
```

- The first two commands select both `FileStoreIT` and `UnicodeIT`: **3 ITs**.
- The last command selects the `*IT` pattern then excludes `UnicodeIT`: normally **2 ITs**.
- Surefire still runs `FileStoreTest` unless a separate UT config/selector is supplied.

The comma and `!` belong to Failsafe test-selection syntax, not Maven lifecycle syntax. Quote the whole argument so the shell does not interpret them first.

### 6.10. Skipping only integration tests

```bash
mvn clean verify -DskipITs=true
```

Expected:
- Surefire's **1 UT** still runs.
- **0 IT methods executed**.
- Test source files are still compiled into `target/test-classes`.
- Other packaging/verify steps still run unless skipped by other conditions.

When reading reports, explicitly record **IT skipped/not executed**, never "3 IT passed" because they did not run. A new `failsafe-summary` is not necessarily produced when Failsafe skips; check plugin logs and the presence/count of IT results after a clean build.

### 6.11. Two broader skip commands

```bash
mvn clean verify -DskipTests=true
mvn clean verify -Dmaven.test.skip=true
```

In Failsafe/Surefire **3.5.2**:
- `skipTests` normally skips **both UT and IT execution**, while Java test sources are still compiled.
- `maven.test.skip=true` skips **both test compilation and test execution** across Compiler/Failsafe/Surefire.

This behavior is version-dependent, differing notably in Failsafe 3.6.x. Always pin plugin versions and verify against your effective POM.

### 6.12. Failure-inducing experiment to understand verify

For practice only, temporarily change the expected value in `UnicodeIT` to `"Wrong"`, then run:

```bash
mvn clean verify "-Dit.test=UnicodeIT"
```

The IT will fail its assertion and Failsafe records the result; after lifecycle cleanup (if any), `failsafe:verify` fails the build. Do not use an early stop from `mvn integration-test` to evaluate the whole pipeline.

**Restore the original assertion** after observing; never commit failure-inducing experiments to a release branch.

## 7. Multi-module: targeting the right module containing tests

In a multi-module reactor:

```text
root/
├── core/
├── app/
└── integration-tests/
    └── src/test/java/.../FileStoreIT.java
```

If Failsafe executions are inherited across all modules, a global command:

```bash
mvn verify "-Dit.test=FileStoreIT"
```

can fail with **no matching tests** in modules that lack `FileStoreIT`. The root cause is not necessarily that the class is missing from the repository; the selector is being applied to unsuitable modules.

Try selecting the module:

```bash
mvn -pl integration-tests -am verify "-Dit.test=FileStoreIT"
```

Note that `-am` also builds dependency modules, so if Failsafe runs in those modules and receives the global selector, it can still fail. **The most reliable approach is placing the Failsafe execution in the module that actually contains ITs**, or creating a dedicated integration module. For modules sharing Failsafe yet having different test names, configure per-module carefully.

You can tune `failsafe.failIfNoSpecifiedTests` in setups with independent coverage validation, but **do not disable it by default** just to make builds green when a selector is wrong. Test-count reporting must confirm the target class actually ran.

### 7.1. Class selection is not JUnit tag selection

JUnit Jupiter has `@Tag("slow")`, `@Tag("db")`, etc. Those are JUnit Platform metadata, not class-name patterns. `-Dit.test=slow` **does not** select every method with `@Tag("slow")`. To filter by tags, configure provider `groups`/`excludedGroups` appropriately and consult your version's docs.

Similarly, TestNG `suiteXmlFiles`, `includes/excludes` files, and regex filters have their own precedence rules. Applications using multiple frameworks should not generalize from one class-pattern example that all filters merge identically.

## 8. Troubleshooting and verification

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `-Dit.test` runs nothing | Failsafe has no bound goals, or `mvn test` did not reach IT | Check executions, run `mvn verify` |
| `-Dtest` filters only UTs | That is Surefire's property | Use `-Dit.test` to filter Failsafe |
| `-Dit.test=FileStoreIT` still runs UTs | Surefire runs in `test` before Failsafe | Expected behavior |
| Wrong selector reports no tests | Wrong class/pattern/module name | Check spelling, `target/test-classes` |
| `-Dit.test` combined with `-DskipITs` runs no ITs | Skip execution is enabled | Remove skip to run |
| `-DskipITs` leaves UTs running | Skip applies only to Failsafe ITs | Intended scope |
| `-DskipTests` skips both UT/IT on 3.5.2 | Both plugins honor the flag | Use `skipITs` when skipping ITs only |
| Newer Failsafe version behaves differently on `skipTests` | Plugin 3.6.0 changed binding | Check version and docs |
| `maven.test.skip` produces no test classes | Compiler also honors this flag | Use only when intentionally skipping test compilation |
| `mvn integration-test` succeeds despite IT failing | `failsafe:verify` has not run | Use `mvn verify` |
| Failsafe finds no tests | Class naming, source roots, JUnit engine | Check POM, naming convention, logs |
| Method selection differs from expectations | Provider/version/parameterized tests | Check Failsafe report and provider docs |
| Stale reports appear | Build ran without `clean` | Use `mvn clean verify` |
| `skipITs` set yet server still starts | Separate setup plugin in `pre-integration-test` | Align profile/skip for that plugin |
| CI green despite zero ITs | Tests skipped with no coverage gate | Check executed test count |
| Multi-module selector fails on other modules | Failsafe runs too broadly | Scope execution to target module |
| UT/IT class exists in `target` yet did not run | Only `testCompile` ran | Check `surefire`/`failsafe-reports` |

### 8.1. Repeatable diagnostic workflow

1. Run `mvn -version` to confirm Maven/JDK.
2. Read Failsafe/Surefire plugin versions and executions in `pom.xml`.
3. Run `mvn help:effective-pom` to inspect parent, profiles, and skip settings.
4. Check class names and files in `target/test-classes` after test compilation.
5. Run `mvn clean test` to verify UTs.
6. Run `mvn clean verify` as the UT + IT baseline.
7. Run `mvn clean verify "-Dit.test=FileStoreIT"` and check actual executed IT count.
8. Run `mvn clean verify -DskipITs` and prove UTs still run.
9. When external infrastructure exists, check executions in `pre`/`post-integration-test`.
10. Collect reports in CI and fail/alert if IT suites did not run when required.

Supporting metadata commands:

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe "-Dplugin=org.apache.maven.plugins:maven-failsafe-plugin:3.5.2" -Dgoal=integration-test -Ddetail=true
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe "-Dplugin=org.apache.maven.plugins:maven-failsafe-plugin:3.5.2" -Dgoal=verify -Ddetail=true
```

`help:describe` tells you which parameters a Failsafe goal supports; `help:effective-pom` tells you what the project configures. **Only the Failsafe report from an actual run** provides evidence of executed test counts and status.

## 9. Self-assessment exercises

**Exercise 1.** A project has `FileStoreTest` (1 UT), `FileStoreIT` (2 ITs), `UnicodeIT` (1 IT). What does `mvn verify "-Dit.test=UnicodeIT"` run? **1 UT** in Surefire and **1 IT** in Failsafe.

**Exercise 2.** How do you select two IT classes with a single property? `mvn clean verify "-Dit.test=FileStoreIT,UnicodeIT"`.

**Exercise 3.** `mvn clean verify "-Dit.test=FileStroeIT"` has a typo. Should the default fail or succeed? **Fail** via `failsafe.failIfNoSpecifiedTests=true`, preventing false greens.

**Exercise 4.** To keep UTs yet skip Failsafe ITs: use `-DskipITs=true`, not `-DskipTests` in Failsafe 3.5.2.

**Exercise 5.** How does skipping test compilation differ from skipping IT execution? `maven.test.skip=true` skips compiling tests too; `skipITs` skips only Failsafe IT execution.

**Exercise 6.** Why does `mvn integration-test` not prove ITs passed? Because it does not reach `post-integration-test` and `failsafe:verify`.

**Exercise 7.** After `mvn clean verify "-Dit.test=FileStoreIT"`, what is the expected IT count? **2**, because the class contains two `@Test` methods.

**Exercise 8.** If a plugin starting a Docker container in `pre-integration-test` still runs when `skipITs=true`, is that a bug? **No**: `skipITs` does not control other plugins.

**Exercise 9.** Does `-Dit.test=FileStoreIT#writesAndReads` always run exactly one JUnit 5 method across all plugin versions? **Not guaranteed**; verify provider/version and inspect reports.

**Exercise 10.** CI skips ITs and displays "all integration tests passed". What is wrong? **Skipped is not Passed**; report clearly that ITs did not run and keep a mandatory job that runs ITs.

## 10. Checklist before opening a PR or changing a pipeline

- [ ] Surefire and Failsafe versions are identified and pinned appropriately.
- [ ] Failsafe has **both goals** `integration-test` and `verify`.
- [ ] Use `mvn verify` for full ITs rather than stopping at `integration-test`.
- [ ] Unit tests follow `*Test` and ITs follow `*IT` or explicitly configured patterns.
- [ ] Use `-Dit.test` when selecting ITs; do not confuse with `-Dtest`.
- [ ] Quote selectors in the shell and verify against reports.
- [ ] Use method filtering only after verifying provider/version support.
- [ ] Use `-DskipITs` to skip Failsafe ITs alone without unintentionally disabling UTs.
- [ ] Do not use `maven.test.skip` when test compilation is still needed.
- [ ] Apply skips intentionally to external setup/teardown plugins if needed.
- [ ] Do not confuse compiled IT classes with executed IT methods.
- [ ] In multi-module builds, scope executions to appropriate modules.
- [ ] CI distinguishes IT skipped from IT passed and enforces full ITs at quality gates.
- [ ] When a selector matches no tests, do not unconditionally disable fail-on-no-match.

**Conclusion:** `-Dit.test` is the **integration-test selection filter of Maven Failsafe Plugin**. `-DskipITs` is how to **skip running ITs while preserving unit tests and test compilation** in standard workflows. With Failsafe/Surefire 3.5.2, `-DskipTests` is broader and can skip both test groups, while `-Dmaven.test.skip=true` skips test compilation altogether. Run up to **`verify`**, verify test counts in reports, and document exact plugin versions when codifying these rules in CI.

### Official documentation

- [Maven Failsafe Plugin 3.5.2 — Skipping Tests](https://maven.apache.org/surefire-archives/surefire-3.5.2/maven-failsafe-plugin/examples/skipping-tests.html)
- [Maven Failsafe Plugin — Running a Single Test](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/single-test.html)
- [Maven Failsafe Plugin — Inclusions and Exclusions](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/inclusion-exclusion.html)
- [Maven Failsafe Plugin — integration-test goal](https://maven.apache.org/surefire/maven-failsafe-plugin/integration-test-mojo.html)
- [Maven Failsafe Plugin 3.5.2 — verify goal](https://maven.apache.org/surefire-archives/surefire-3.5.2/maven-failsafe-plugin/verify-mojo.html)
- [Maven Failsafe Plugin — Usage](https://maven.apache.org/surefire/maven-failsafe-plugin/usage.html)
- [Maven Surefire Plugin — Skipping Tests](https://maven.apache.org/surefire/maven-surefire-plugin/examples/skipping-tests.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
