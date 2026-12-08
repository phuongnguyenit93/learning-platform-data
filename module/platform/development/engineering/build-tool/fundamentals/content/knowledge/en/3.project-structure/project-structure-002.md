# Separating Main Source, Test Source, and Resources

A Java project typically contains multiple types of files: source code that implements the application's functionality, code used to test that functionality, configuration, sample data, and resources that need to be read at runtime. If everything is placed in the same directory, the project quickly becomes hard to understand: which parts are packaged for release, which parts serve only testing, and which files need to appear on the classpath?

The standard way to organize a project is to separate it into three groups: **main source**, **test source**, and **resources**. In Java, this convention is supported directly by Maven and Gradle. Separating them helps the build tool know what to compile, which files to copy, which classpath to run tests with, and which components to include in the final artifact.

## 1. Three Component Groups in a Java Project

### 1.1. Main Source

Main source contains the classes and components that provide the functionality of the application or library. For example:

- Business logic classes.
- Data model classes.
- Data access components.
- Public API of a library.
- Application entry point class.

These classes must be compiled and are typically included in the release artifact such as a JAR or WAR.

In standard Java project structure, main source resides in:

```text
src/main/java/
```

For example, a `GreetingService` class in package `com.example.app` is placed at:

```text
src/main/java/com/example/app/GreetingService.java
```

The directory path reflects the class's package. During compilation, the compiler generates `GreetingService.class` in the output directory with the corresponding package structure.

### 1.2. Test Source

Test source contains classes used to verify the behavior of the main source. These classes may verify:

- Whether a method returns the expected result.
- How invalid input cases are handled.
- Whether one component interacts properly with another.
- Whether errors are detected and reported correctly.

Test source is generally not part of the released application. It is compiled separately, executed during testing, and may use testing libraries such as JUnit.

By common convention, test source resides in:

```text
src/test/java/
```

For example, the test class for `GreetingService` can be placed at:

```text
src/test/java/com/example/app/GreetingServiceTest.java
```

Placing tests in a separate source root helps the build tool distinguish application classes from test classes. When creating a standard JAR, classes in `src/test/java` are not included in the main source JAR.

### 1.3. Resources

Resources are non-Java source files that the application or tests need to read. For example:

- Configuration files: `.properties`, `.json`, `.xml`.
- Email templates or HTML templates.
- Images, icons, and audio files.
- Sample data used during testing.
- Text or binary data files.

Resources are also divided into two groups based on purpose:

- **Main resources** reside in `src/main/resources/`, are copied to the main source output, and are typically packaged with the application or library.
- **Test resources** reside in `src/test/resources/`, serve only the testing process, and are placed on the classpath when running tests.

For example, the application's default configuration can live at `src/main/resources/application.properties`, while test-only sample data lives at `src/test/resources/fixtures/users.json`.

Resources are not compiled into `.class` files like Java source code. The build tool copies them into the output directory while preserving the corresponding path structure so Java can locate them on the classpath.

## 2. Standard Directory Structure

A simple Java project can be organized as follows:

```text
my-app/
├── src/
│   ├── main/
│   │   ├── java/
│   │   │   └── com/
│   │   │       └── example/
│   │   │           └── app/
│   │   │               └── GreetingService.java
│   │   └── resources/
│   │       └── com/
│   │           └── example/
│   │               └── app/
│   │                   └── messages.properties
│   └── test/
│       ├── java/
│       │   └── com/
│       │       └── example/
│       │           └── app/
│       │               └── GreetingServiceTest.java
│       └── resources/
│           └── fixtures/
│               └── names.txt
├── pom.xml or build.gradle
└── ...
```

This structure can be read by purpose:

| Directory | Contents | When Is It Used? |
|---|---|---|
| `src/main/java` | Main source code | Compiling the application or library |
| `src/main/resources` | Main resources | Packaging and running the application |
| `src/test/java` | Test source code | Compiling and running tests |
| `src/test/resources` | Test resources | Running tests |
| `pom.xml` or `build.gradle` | Build configuration | Declaring dependencies, plugins, tasks, and build rules |

The directory names `main` and `test` are meaningful conventions: they establish two source sets with different purposes and classpaths. A project can declare additional source sets or customize directory locations, but should stick to the default convention unless there is a specific reason.

## 3. Example: Organizing a Feature and Its Test

Let's create a simple service that returns a greeting. The main code reads a greeting template from resources; the test verifies the service's output.

### 3.1. Main Source

Create `src/main/java/com/example/app/GreetingService.java`:

```java
package com.example.app;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.Reader;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.text.MessageFormat;
import java.util.Properties;

public class GreetingService {

    public String greet(String name) {
        Properties messages = new Properties();

        try (InputStream input =
                     GreetingService.class.getResourceAsStream("messages.properties")) {

            if (input == null) {
                throw new IllegalStateException("messages.properties not found");
            }

            try (Reader reader =
                         new InputStreamReader(input, StandardCharsets.UTF_8)) {
                messages.load(reader);
            }
        } catch (IOException exception) {
            throw new UncheckedIOException(exception);
        }

        String pattern = messages.getProperty("greeting", "Hello, {0}!");
        return MessageFormat.format(pattern, name);
    }
}
```

This class belongs to package `com.example.app`. The call:

```java
GreetingService.class.getResourceAsStream("messages.properties")
```

looks up the resource relative to the class's package. Therefore, the main resource file must be located at:

```text
src/main/resources/com/example/app/messages.properties
```

Create that file with the content:

```properties
greeting=Hello, {0}!
```

During the build, the resource will be copied to the output directory at the path:

```text
com/example/app/messages.properties
```

### 3.2. Test Source

Create `src/test/java/com/example/app/GreetingServiceTest.java`:

```java
package com.example.app;

public class GreetingServiceTest {

    public static void main(String[] args) {
        GreetingService service = new GreetingService();

        String actual = service.greet("Linh");
        String expected = "Hello, Linh!";

        if (!expected.equals(actual)) {
            throw new AssertionError(
                "Expected: " + expected + ", but got: " + actual
            );
        }

        System.out.println("GreetingService test passed.");
    }
}
```

This is a minimal test example using plain Java, without external test libraries. It instantiates the main class, calls the method, and compares the result with the expected value. If the result does not match, the program throws an `AssertionError` and exits with a failure.

In real-world projects, teams usually use a framework such as JUnit for more convenient test authoring, test case organization, setup/teardown, and result reporting. However, regardless of the framework, the organizational principle remains the same: test code sits in a separate source root and is executed with the main code on the test classpath.

### 3.3. Test-Only Resources

Suppose the test needs a sample list of names. We can create:

```text
src/test/resources/fixtures/names.txt
```

with the content:

```text
Linh
Minh
An
```

This file is not application configuration and does not need to appear in the released library. It is strictly input data for tests. The build tool will copy it into the test resources area so tests can load it from the classpath.

If a resource is used by both the application and tests, place it in `src/main/resources`. If a resource is only for tests, place it in `src/test/resources`. This classification prevents accidentally packaging test data into the main product.

## 4. How Do Build Tools Process Source Roots?

Build tools use source set configurations to know which directories contain main code, test code, and their corresponding resources. Each group is processed in separate steps.

General workflow:

```mermaid
flowchart TD
    A["src/main/java"] --> B["Compile main source"]
    C["src/main/resources"] --> D["Copy main resources"]
    B --> E["Main output / classpath"]
    D --> E
    F["src/test/java"] --> G["Compile test source"]
    E --> G
    H["src/test/resources"] --> I["Copy test resources"]
    G --> J["Test output / test classpath"]
    I --> J
    E --> J
    J --> K["Run tests"]
    E --> L["Package application or library"]
```

As shown, tests need access to the main code output because tests typically instantiate and invoke the classes they are testing. Consequently, the test classpath usually includes:

- Compiled test classes.
- Test resources.
- Main classes and main resources.
- Testing-specific libraries.

Conversely, the main compilation classpath should not depend on test classes. Main source code must be able to compile and produce an artifact without requiring classes that only exist in `src/test/java`.

## 5. Output Directories After Building

Exact output directories depend on the build tool. What matters is that main code and test code are stored separately, and resources are copied into the appropriate classpath.

### 5.1. With Maven

Maven uses the following default directories:

| Input | Default Output |
|---|---|
| `src/main/java` | `target/classes` |
| `src/main/resources` | `target/classes` |
| `src/test/java` | `target/test-classes` |
| `src/test/resources` | `target/test-classes` |

After building, the structure might look like:

```text
target/
├── classes/
│   └── com/example/app/
│       ├── GreetingService.class
│       └── messages.properties
├── test-classes/
│   ├── com/example/app/
│   │   └── GreetingServiceTest.class
│   └── fixtures/
│       └── names.txt
└── my-app.jar
```

Maven processes main code and main resources in their respective phases, then processes test code and test resources before running tests. Common commands:

```bash
# Compile main source
./mvnw compile

# Compile and run tests
./mvnw test

# Run required phases and package
./mvnw package
```

On Windows, the Maven Wrapper is usually invoked with:

```powershell
.\mvnw.cmd test
.\mvnw.cmd package
```

The `package` command executes preceding phases in the lifecycle, including test steps under the default configuration. The main JAR is typically built from the main source output in `target/classes`; test classes and test resources are not included in that JAR.

### 5.2. With Gradle

When using Gradle's Java Plugin, the default directories are typically:

| Input | Default Output |
|---|---|
| `src/main/java` | `build/classes/java/main` |
| `src/main/resources` | `build/resources/main` |
| `src/test/java` | `build/classes/java/test` |
| `src/test/resources` | `build/resources/test` |

The output structure might look like:

```text
build/
├── classes/
│   └── java/
│       ├── main/
│       │   └── com/example/app/GreetingService.class
│       └── test/
│           └── com/example/app/GreetingServiceTest.class
├── resources/
│   ├── main/
│   │   └── com/example/app/messages.properties
│   └── test/
│       └── fixtures/names.txt
└── libs/
    └── my-app.jar
```

Common tasks:

```bash
# Compile main source
./gradlew classes

# Compile and run tests
./gradlew test

# Run full build
./gradlew build
```

On Windows, use the Gradle Wrapper:

```powershell
.\gradlew.bat test
.\gradlew.bat build
```

The Java Plugin creates the `main` and `test` source sets according to this convention. The `test` task uses the main output along with test classes, test resources, and required dependencies. The JAR packaging task takes the main output; test output does not automatically become part of the application JAR.

## 6. Why Separate Test Code from Main Code?

Separating them is not merely to keep directories tidy. It also maintains clear boundaries during compilation, execution, and release.

### 6.1. Release Artifacts Do Not Contain Test Classes

Test code serves developers and CI pipelines. Users of a library or application generally do not need these classes. When test source is kept separate, the build tool can produce a JAR from the main output without including test classes.

This keeps the artifact smaller and clearer in purpose, while avoiding accidentally shipping test data or development-only utilities.

### 6.2. Test Dependencies Do Not Bloat Runtime Dependencies

Testing frameworks, mocking libraries, or test-helper tools are only needed when running tests. They are typically declared as test-specific dependencies.

For example, Maven has the `test` scope; Gradle has the `testImplementation` configuration. These dependencies are used when compiling or running tests, but do not become regular runtime dependencies of the application simply by being declared for tests.

### 6.3. Avoid Reverse Dependencies from Main Code to Test Code

Main code can be used by tests, but main code should not call classes located in the test source root. If a class in `src/main/java` requires a class in `src/test/java`, the dependency structure is inverted: the main product is no longer independent of the testing environment.

If multiple tests need shared helpers, place the helpers in a separate test library or an appropriate test source set. Do not put test utilities into `main` just to make tests compile.

### 6.4. Test Resources Are Not Packaged into the Application

Fixture data, sample files, or test-specific configurations generally do not belong in the release JAR. Separating `src/test/resources` keeps them on the test classpath.

This also reduces the risk of mistaking mock data for real configuration data. Do not store real passwords, tokens, or personal data in fixtures; use safe sample values and dedicated test configurations.

### 6.5. Builds and CI Can Run Specific Parts Clearly

When source roots are separated, teams can invoke tasks to compile main code, run tests, or package artifacts as distinct goals. CI systems can also report failures separately at the compile or test step, helping pinpoint issues faster.

## 7. Compiling and Running Manually to Understand the Classpath

Maven and Gradle handle source roots automatically. However, understanding how to do it manually clarifies why separate outputs and classpaths are needed.

Suppose the project structure matches the example above. We will use an `out` directory to store temporary results.

### 7.1. Compile Main Source

From the project root directory, create the output directory and compile:

```bash
mkdir -p out/main

javac -d out/main \
  src/main/java/com/example/app/GreetingService.java
```

On Windows PowerShell, you can run:

```powershell
New-Item -ItemType Directory -Force -Path out/main | Out-Null
javac -d out/main src/main/java/com/example/app/GreetingService.java
```

After this command, the compiled class is at:

```text
out/main/com/example/app/GreetingService.class
```

### 7.2. Copy Main Resources

Copy the contents of `src/main/resources` into `out/main`:

```bash
cp -R src/main/resources/. out/main/
```

On Windows PowerShell:

```powershell
Copy-Item -Path src/main/resources/* -Destination out/main -Recurse -Force
```

Afterwards, `out/main` contains both classes and resources:

```text
out/main/
└── com/example/app/
    ├── GreetingService.class
    └── messages.properties
```

### 7.3. Compile Test Source Separately

Create the output directory for tests:

```bash
mkdir -p out/test

javac -cp out/main -d out/test \
  src/test/java/com/example/app/GreetingServiceTest.java
```

On Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path out/test | Out-Null
javac -cp out/main -d out/test src/test/java/com/example/app/GreetingServiceTest.java
```

The `-cp out/main` option tells the compiler where to find the main classes used by the tests. The `-d out/test` option keeps test classes in a separate directory.

### 7.4. Copy Test Resources

If there are test resources, copy them into the test output:

```bash
cp -R src/test/resources/. out/test/
```

On Windows PowerShell:

```powershell
Copy-Item -Path src/test/resources/* -Destination out/test -Recurse -Force
```

### 7.5. Run Tests with Combined Classpath

When running tests, Java needs to find both the test output and the main output. On macOS or Linux:

```bash
java -cp "out/test:out/main" com.example.app.GreetingServiceTest
```

On Windows:

```powershell
java -cp "out/test;out/main" com.example.app.GreetingServiceTest
```

Expected output:

```text
GreetingService test passed.
```

The example above uses a custom test harness, so it requires no external test library. If using JUnit, the classpath must also include JUnit and its related dependencies; the build tool typically manages this via test dependency configuration.

The key takeaway is that `out/main` and `out/test` serve different roles. Tests need both areas, while the released application only needs the main output along with appropriate runtime dependencies.

## 8. Dependency and Classpath Rules Between Main and Test

The relationship between the two code groups can be illustrated as follows:

```mermaid
flowchart LR
    A["Main source"] --> C["Compile main"]
    B["Test source"] --> D["Compile test"]
    C --> D
    C --> E["Release artifact"]
    I["Main resource output"] --> E
    D --> F["Run tests"]
    G["Main resources"] --> I
    H["Test resources"] --> F
    I --> F
    C --> F
```

Test code uses main classes, so test compile and test runtime require the main output. However, main compile does not need the test output. The release artifact is built from the main output, not from the test output.

Some practical rules:

- Place classes used by the application in `src/main/java`.
- Place test cases in `src/test/java`.
- Place configuration and data needed at application runtime in `src/main/resources`.
- Place fixtures and test-only configuration in `src/test/resources`.
- Do not let main code depend on test-only libraries.
- Do not use test resources as configuration sources for the released application.
- When loading resources via the classpath, ensure the path in the output matches how the Java class looks up the file.

## 9. Common Errors

| Symptom | Possible Cause | How to Handle |
|---|---|---|
| Test class cannot find main class | Test compile classpath is missing the main output | Use the default source set configuration or add main output to the test classpath |
| Tests run but cannot find fixture file | Test resources were not copied or path is incorrect | Check `src/test/resources` and the test runtime classpath |
| Release JAR contains test classes | Test output directory was mistakenly packaged | Build the artifact from main output; inspect JAR contents |
| Application cannot find configuration at runtime | Main resources were not copied to main output | Place files in `src/main/resources` and check the output |
| Main code fails to compile without JUnit | Test dependency or test class was mistakenly placed in main source | Move test code to `src/test/java` and declare the framework in test scope |
| Tests mistakenly use production configuration | Fixture or config file shares the same name on the classpath | Separate main resources and test resources clearly; check classpath order |
| Tests pass locally but fail on CI | Tests depend on absolute paths or files outside the source root | Use classpath resources and place fixtures in `src/test/resources` |

When an error occurs, first identify which group the file belongs to, which output the build tool places it into, and which classpath the program is running with. Those three pieces of information usually narrow down the issue much faster than changing paths at random.

## 10. When Should You Change the Default Structure?

The `src/main/java`, `src/main/resources`, `src/test/java`, and `src/test/resources` convention fits most Java projects. Some projects may need additional source sets, such as:

- Integration test code separated from unit tests.
- Benchmark code.
- Automatically generated code.
- Resources for a specific environment or application variant.

Maven allows configuring additional source directories and resource directories through plugins or project configuration. Gradle allows declaring additional source sets and adjusting source directories. When adding another code group, clearly define when it is compiled, what it depends on, which classpath it runs on, and whether it is included in the artifact.

Do not create extra directories just to categorize by feature name if the build tool is not configured to process them. A directory named `integrationTest` does not automatically become a compiled and executed source set. It must be declared in the corresponding configuration.

## 11. Takeaways

- `src/main/java` contains main source code that forms the application or library.
- `src/test/java` contains test code, compiled and run separately.
- `src/main/resources` contains resources needed when the application runs and is typically packaged with the product.
- `src/test/resources` contains fixtures and resources used only during testing.
- Tests may depend on main output; main output should not depend on test output.
- Maven and Gradle recognize these directories by default convention, producing separate outputs and classpaths for main and test.
- When building manually, you must compile each group yourself, copy the right resources, and combine classpaths when running tests.

## 12. Self-Check

1. Why should main source code and test code reside in two different source roots?
2. Which resources belong in `src/main/resources`, and which belong in `src/test/resources`?
3. Why does the test classpath need to include the main output?
4. Why should a standard release JAR not contain test classes?
5. In which default output directories does Maven store main classes and test classes?
6. How does Gradle's Java Plugin distinguish main resources from test resources?
7. If a class in `src/main/java` needs to use a class that only exists in `src/test/java`, what issue does that indicate in the dependency organization?

When you can look at a directory tree and identify whether each file belongs to main code, test code, main resources, or test resources, you have understood the foundation of source root separation in Java projects and how build tools use that structure.
