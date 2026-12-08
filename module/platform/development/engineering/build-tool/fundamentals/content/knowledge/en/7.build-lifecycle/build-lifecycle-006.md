# Running an Application in Development and Building a Deliverable Product

During software development, developers frequently need to launch the application to inspect the UI, try out a feature, or debug. When preparing a release, the team instead needs to produce a build artifact that can be handed off to others or deployed to a runtime environment. These two activities are related yet serve different purposes.

**Running an application in development (run)** focuses on starting the program quickly to work and test changes. **Building a deliverable product (build/package/distribution)** focuses on producing an artifact with the structure, configuration, and components required so it can be tested, distributed, or deployed consistently.

This lesson explains the difference between the two workflows, how to run a Java application during development, how to produce a JAR or distribution for handoff, how to configure environments, and how to inspect the product before delivery.

## 1. Running and Building a Product Address Two Different Needs

A Java project typically goes through multiple activities:

- Writing and editing source code.
- Compiling source code.
- Running the application to observe behavior.
- Running tests.
- Packaging into a JAR, WAR, or distribution.
- Delivering the artifact to recipients or a deployment environment.

These concepts can be distinguished as follows:

| Activity | Purpose | Typical output |
|---|---|---|
| Compile | Translate Java source code into bytecode | `.class` files |
| Run | Launch the application for use or testing | A running process |
| Test | Verify behavior of source code or the application | Test results, reports |
| Package | Gather classes, resources, and metadata into an artifact | JAR, WAR, or archive |
| Distribute | Prepare the set of files needed for others to run | JAR with dependencies, ZIP/TAR distribution, image, or deployment package |
| Deploy | Place the artifact into the target environment | Application installed or running in that environment |

A run command may automatically compile source code before launching. That does not mean it has produced a deliverable artifact. Similarly, a successful build does not mean the application has been deployed or is running.

## 2. Running the Application in the Development Loop

The development loop typically runs continuously:

1. Edit source code or resources.
2. Recompile changed parts.
3. Launch the application.
4. Exercise features or inspect logs.
5. Debug and return to the first step if needed.

The goal is fast feedback. Developers usually run the application from an IDE or use the build tool's run task so they do not have to manually type the full classpath every time.

Generalized workflow:

```mermaid
flowchart TD
    A["Edit source code"] --> B["Compile or required build"]
    B --> C["Run application"]
    C --> D["Test features and inspect logs"]
    D --> E{"Expected result?"}
    E -->|Not yet| A
    E -->|Passed| F["Continue development"]
```

At this stage, the application typically runs with development configuration, sample data, verbose logging, and debugging tools. Some frameworks support automatic restart or hot reload when files change, though that is a plugin or framework feature rather than default behavior for every Java application.

## 3. Running a Java Application Directly with the JDK

For a small application, you can compile and run directly using JDK tools.

Suppose the project layout is:

```text
hello-app/
├── src/
│   └── main/
│       └── java/
│           └── com/
│               └── example/
│                   └── Main.java
└── out/
```

Contents of `Main.java`:

```java
package com.example;

public class Main {
    public static void main(String[] args) {
        System.out.println("Hello from Java!");
    }
}
```

Compile from the root directory:

```bash
javac -d out src/main/java/com/example/Main.java
```

Run the main class:

```bash
java -cp out com.example.Main
```

Where:

- `javac` invokes the JDK compiler.
- The `-d out` option specifies the directory for bytecode.
- `java` starts the JVM.
- `-cp out` puts the output directory onto the classpath.
- `com.example.Main` is the fully qualified name of the class containing the `main` method.

Result:

```text
Hello from Java!
```

This approach works well for understanding the compilation and execution process. When a project has many classes, dependencies, and resources, the classpath can become long and complex. Build tools gather that information into configuration and provide a more convenient run command.

## 4. Running an Application with Gradle

The Gradle Java Plugin manages Java compilation and testing. To get a task for running the application, a project typically also applies the **Application Plugin**.

Example `build.gradle`:

```groovy
plugins {
    id 'application'
}

group = 'com.example'
version = '1.0.0'

repositories {
    mavenCentral()
}

dependencies {
    // Declare application dependencies here.
}

application {
    mainClass = 'com.example.Main'
}
```

The Application Plugin provides the `run` task. From the project root directory:

```bash
./gradlew run
```

On Windows:

```powershell
.\gradlew.bat run
```

The `run` task uses the runtime classpath of the `main` source set, including compiled classes, main resources, and declared runtime dependencies. Gradle runs the required tasks before launching the application.

### 4.1. Passing Command-Line Arguments

If the application reads arguments from `args`, they can be passed through Gradle:

```bash
./gradlew run --args="Linh 2026"
```

Example `Main` class:

```java
package com.example;

public class Main {
    public static void main(String[] args) {
        for (String arg : args) {
            System.out.println("Argument: " + arg);
        }
    }
}
```

Arguments after `--args` are forwarded to the `main` method. Pay attention to quotes and how the shell handles whitespace when passing multiple arguments.

### 4.2. Choosing the Working Directory

An application may read files via relative paths, such as `config/dev.properties`. Relative paths are typically resolved against the process working directory, not necessarily the location of the Java classes or JAR.

When using the Gradle Application Plugin, the default working directory of the `run` task is usually the project directory. If the application needs a different working directory, it can be configured:

```groovy
tasks.named('run') {
    workingDir = file('dev-runtime')
}
```

The working directory must exist or be created appropriately. When moving the application to another environment, do not assume a relative path on a developer machine still exists.

### 4.3. Passing Environment Variables

An application can read configuration from an environment variable:

```java
String port = System.getenv().getOrDefault("APP_PORT", "8080");
System.out.println("Port: " + port);
```

In Gradle, you can set environment variables for the `run` task:

```groovy
tasks.named('run') {
    environment 'APP_PORT', '8081'
}
```

For sensitive information such as passwords or tokens, do not hardcode real values directly in `build.gradle` or commit them to Git. Supply them via environment variables or the runtime environment's secret management system.

## 5. Running an Application with Maven

Maven has lifecycles and plugin goals to compile, test, and package. Maven does not provide a single universal `run` task for all Java applications in the way Gradle's Application Plugin does. Projects typically use an appropriate plugin or an IDE run configuration.

### 5.1. Using the Exec Maven Plugin

A common approach is using the Exec Maven Plugin to run the main class. Example configuration in `pom.xml`:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.codehaus.mojo</groupId>
            <artifactId>exec-maven-plugin</artifactId>
            <version>3.5.0</version>
            <configuration>
                <mainClass>com.example.Main</mainClass>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Then run:

```bash
./mvnw compile exec:java
```

On Windows:

```powershell
.\mvnw.cmd compile exec:java
```

The Exec Maven Plugin runs the main class inside Maven's environment with the project's dependency classpath. The plugin must be declared or invoked in a way matching the project's configuration.

Arguments can be passed to the application via a plugin property, for example:

```bash
./mvnw compile exec:java -Dexec.args="Linh 2026"
```

### 5.2. Projects Using Spring Boot

If the project applies the Spring Boot Maven Plugin, the `spring-boot:run` goal can be used to run the application during development:

```bash
./mvnw spring-boot:run
```

On Windows:

```powershell
.\mvnw.cmd spring-boot:run
```

This command applies only when the project has configured the Spring Boot Maven Plugin. Do not apply it to a plain Java Maven project without the corresponding plugin.

### 5.3. Running via an IDE

IDEs such as IntelliJ IDEA, Eclipse, or VS Code can create a run configuration for a class containing a `main` method. Configuration typically includes:

- Main class.
- Module or classpath.
- Command-line arguments.
- Working directory.
- Environment variables.
- JVM arguments.

Running from an IDE is convenient when setting breakpoints, inspecting variables, and debugging. However, run configurations may be stored locally or shared depending on the IDE and project setup. If a team member must configure many values manually, document common requirements in the README or build configuration so the team can reproduce them.

## 6. Running the Application and Running Tests Are Not the Same

An application can launch normally while tests fail, or tests can pass while the application fails to start. The two activities use different classpaths and goals.

| Activity | Typical classpath | Purpose |
|---|---|---|
| Run application | Main outputs and runtime dependencies | Launch the program |
| Run tests | Main outputs, test outputs, test resources, and test dependencies | Verify behavior |
| Package | Main outputs with metadata and resources to package | Produce artifact |
| Run artifact | Distributed runtime components | Verify how recipients will run the product |

The `run` task does not necessarily run the entire test suite before launching the application. Likewise, calling the `test` task does not mean the application has been packaged into a deliverable product.

With Gradle, common commands are:

```bash
./gradlew run
./gradlew test
./gradlew build
```

With Maven:

```bash
./mvnw compile exec:java
./mvnw test
./mvnw package
```

The command to run the application depends on configured plugins or frameworks. Test and package commands belong to the build tool's lifecycle or task graph.

## 7. What Is Building a Deliverable Product?

A deliverable product is an artifact or set of artifacts produced to be handed off to others, archived, tested in another environment, or deployed. The product must contain all components required to fulfill its intended purpose.

Depending on the application type, the artifact may be:

- A Java library JAR.
- A runnable application JAR.
- A main JAR accompanied by dependent libraries.
- A ZIP or TAR containing the application and runtime dependencies.
- A WAR for deployment to a servlet container.
- An installer package or container image produced by a pipeline.

Building a deliverable typically requires performing the following work:

1. Cleaning or preparing outputs.
2. Compiling source code.
3. Processing resources.
4. Running required tests and quality checks.
5. Packaging the artifact.
6. Verifying artifact name, version, structure, and contents.
7. Storing the artifact for handoff or deployment.

General workflow:

```mermaid
flowchart TD
    A["Source code and configuration"] --> B["Compile"]
    B --> C["Process resources"]
    C --> D["Tests and checks"]
    D --> E["Package or distribution"]
    E --> F["Inspect artifact"]
    F --> G["Store artifact"]
    G --> H["Handoff or approved deploy"]
```

Artifacts should be produced from defined source code and configuration. Recipients should not have to search for intermediate build files on a developer's machine.

## 8. Creating a JAR with Gradle

With the Java Plugin, Gradle provides the `jar` task to package main classes and resources into a JAR. For example:

```groovy
plugins {
    id 'java'
}

group = 'com.example'
version = '1.0.0'
```

Run:

```bash
./gradlew clean jar
```

The artifact is typically created in:

```text
build/libs/
```

Example filename:

```text
build/libs/my-app-1.0.0.jar
```

The `jar` task builds a JAR from main outputs. With standard Java Plugin configuration, this JAR does not automatically bundle all external dependencies inside it. If the application requires external libraries, deployers must supply them on the runtime classpath or use an appropriate distribution packaging method.

### 8.1. Creating a JAR with `Main-Class`

To run via `java -jar`, the JAR manifest must declare the main class. For example:

```groovy
plugins {
    id 'java'
}

group = 'com.example'
version = '1.0.0'

tasks.jar {
    manifest {
        attributes(
            'Main-Class': 'com.example.Main'
        )
    }
}
```

After building:

```bash
./gradlew clean jar
java -jar build/libs/my-app-1.0.0.jar
```

Note: declaring `Main-Class` only tells the JVM which class contains the `main` method. It does not bundle external dependencies automatically. If the application depends on other libraries, a plain JAR can fail with `ClassNotFoundException` when run with `java -jar`.

## 9. Distributing an Application with Runtime Dependencies

An application with external dependencies needs a distribution format so recipients can run it completely.

### 9.1. Gradle Application Plugin

The Application Plugin provides tasks to build a distribution containing the application and runtime dependencies. Example configuration:

```groovy
plugins {
    id 'application'
}

application {
    mainClass = 'com.example.Main'
}

group = 'com.example'
version = '1.0.0'
```

Create a distribution:

```bash
./gradlew installDist
./gradlew distZip
./gradlew distTar
```

Outputs typically reside in:

```text
build/
├── install/
│   └── my-app/
│       ├── bin/
│       │   └── my-app
│       └── lib/
│           ├── my-app-1.0.0.jar
│           └── dependency.jar
└── distributions/
    ├── my-app-1.0.0.zip
    └── my-app-1.0.0.tar
```

The `bin` directory contains launch scripts, while `lib` contains the application JAR and runtime dependencies. Recipients extract the distribution or use the installed directory and run the corresponding script.

On macOS/Linux:

```bash
build/install/my-app/bin/my-app
```

On Windows:

```powershell
build\install\my-app\bin\my-app.bat
```

Filenames and paths may vary depending on `applicationName`, `version`, and project configuration.

### 9.2. Why Are Distributions Useful?

A distribution spares recipients from assembling the classpath manually or downloading individual dependencies. A distribution bundle can contain:

- Application JAR.
- Runtime dependencies.
- OS-specific launch scripts.
- Resources and configuration files packaged per configuration.
- Version details and usage instructions.

A distribution still requires a compatible Java environment unless the team also bundles a custom runtime or produces a different artifact format containing a runtime. The Application Plugin does not bundle a JDK by default.

## 10. Packaging with Maven

Maven uses packaging types and plugins to produce artifacts. For a standard Java project with `jar` packaging, the command:

```bash
./mvnw clean package
```

creates the primary JAR in the directory:

```text
target/
```

The default JAR typically contains the project's classes and resources. It does not necessarily contain all runtime dependencies.

There are multiple ways to prepare a runnable product:

- Distribute the main JAR alongside dependencies and launch scripts.
- Use the Maven Assembly Plugin to create an archive with the desired layout.
- Use the Maven Shade Plugin to build an uber-JAR combining dependency classes into one JAR.
- For Spring Boot projects, use the Spring Boot Maven Plugin to produce an executable archive with the appropriate layout.

Example invoking Maven package:

```bash
./mvnw clean package
```

If the project configures the Spring Boot Maven Plugin and the appropriate `repackage` execution, the plugin can create an executable JAR after the package step. For plain Maven projects, calling `package` alone does not turn every JAR into an executable JAR with full dependencies.

### 10.1. Choosing the Right Artifact Format

| Artifact format | Use case |
|---|---|
| Library JAR | Added as a dependency by another application |
| Simple application JAR | Application with a main class; dependencies supplied separately |
| Uber-JAR / shaded JAR | Combines application and dependency classes into a single archive |
| Framework executable JAR | Archive with a dedicated layout and loader to run the application with dependencies |
| WAR | Web application deployed under a servlet container model |
| ZIP/TAR distribution | Delivering a runnable bundle containing JAR, dependencies, scripts, and needed resources |

Do not pick an artifact format solely out of familiarity with its filename. Determine how recipients will run the application and what components exist in the target environment.

## 11. Development Configuration and Deliverable Configuration

Applications often need different configurations per environment. For example:

- Database address.
- Network port.
- Log level.
- File storage paths.
- External service endpoints.
- Feature flags.

Configuration can be split into defaults and per-environment settings, though how they are supplied must be controlled.

### 11.1. Configuration During Development

In a development environment, an application may use:

- A local or test database.
- Detailed logging.
- Sample data.
- Developer network ports.
- Fake services or mock servers.

These values should be supplied via sample configuration files, environment variables, or run configurations. Do not let personal machine addresses or local details become required values inside the artifact.

### 11.2. Configuration at Handoff

Artifacts should generally be decoupled from environment-specific values. For instance, the same JAR can run in staging or production by supplying environment variables or an external configuration file.

Do not hardcode passwords, tokens, private keys, or sensitive data into source code or JARs. Supply secrets through the runtime environment's secret management system.

If the application requires a configuration file outside the JAR, handoff documentation must state:

- Filename and location of the configuration file.
- Required keys.
- Default values if any.
- How to supply environment variables.
- How secrets are handled.
- How to restart the application after changing configuration.

### 11.3. Configuration Should Not Depend on an Implicit Working Directory

Relative paths such as `config/app.properties` are resolved relative to the process working directory. When running in an IDE, terminal, or service manager, the working directory can differ.

To prevent errors, use explicitly configured paths or load packaged resources from the classpath when the file is part of the application. If the file must reside outside the artifact, document its location and how to pass the path clearly.

## 12. Inspecting the Deliverable Product

A successful build only proves that tasks completed according to configuration. It does not guarantee that the artifact will run in the recipient's environment.

Before handoff, test the product using the actual generated artifact, not merely by running from the classes directory in an IDE.

Practical steps include:

1. Verify the artifact exists with the expected name and version.
2. Inspect the contents of the JAR or archive.
3. Verify the main class and required resources are present.
4. Verify dependencies are packaged or present in the distribution.
5. Test running with the exact command written in the handoff instructions.
6. Check logs and exit code.
7. Test on a clean environment or one resembling the recipient's environment.
8. Verify external configuration outside the artifact is supplied completely.

For a JAR, list its contents using:

```bash
jar --list --file build/libs/my-app-1.0.0.jar
```

Or with Maven:

```bash
jar --list --file target/my-app-1.0.0.jar
```

If the artifact is designed to run via `java -jar`, check the manifest and test running it:

```bash
java -jar path/to/my-app.jar
```

If it is a distribution, extract it into a fresh directory and run the script inside. This catches files accidentally picked up from a developer's machine yet omitted from the deliverable bundle.

## 13. Building Deliverable Products in CI

In team projects, CI typically handles building and storing artifacts once source code is pushed to the repository.

The workflow can be:

```mermaid
flowchart TD
    A["Commit or pull request"] --> B["Checkout source code"]
    B --> C["Install appropriate JDK"]
    C --> D["Run build wrapper"]
    D --> E["Compile and test"]
    E --> F["Package artifact"]
    F --> G["Inspect artifact"]
    G --> H["Store artifact"]
    H --> I["Handoff or approved deploy step"]
```

Several principles:

- Use the Maven Wrapper or Gradle Wrapper committed in the repository.
- Use the JDK matching project configuration.
- Run tests before storing release artifacts.
- Name artifacts with a version or build number.
- Store artifacts along with metadata of the commit that produced them.
- Keep secrets out of logs and archives.
- Retain build logs for traceability when errors occur.
- Only deploy artifacts that have been verified and satisfy the team's release criteria.

CI can produce artifacts for every commit or only for release branches/tags depending on project policy. Building an artifact and deploying an artifact are two separable steps: creating a package does not mean automatically pushing it into production.

## 14. Common Errors

| Symptom | Possible cause | How to handle |
|---|---|---|
| Runs in IDE but fails from JAR | IDE supplied classpath or config files missing from artifact | Test the artifact standalone; check manifest, dependencies, and resources |
| `java -jar` reports missing `Main-Class` | Manifest does not declare the startup class | Configure `Main-Class` or use an appropriate executable packaging plugin |
| `ClassNotFoundException` after handoff | Dependencies are not on the runtime classpath | Create a distribution with dependencies or choose an appropriate archive format |
| Application cannot find config file | Used a relative path dependent on working directory | Configure an explicit path or use classpath resources |
| Run uses local data while artifact uses wrong data | Run configuration or dev environment supplied custom values | Separate environment config and document how to supply values at runtime |
| Build succeeds but application fails to start | Build did not verify all runtime conditions | Add a smoke test step running the artifact in CI or a test environment |
| Recipients do not know how to run the distribution | Missing scripts or handoff documentation | Include launch scripts and instructions in the release bundle |
| Artifact works on builder's machine but fails elsewhere | Different JDK, dependencies, environment variables, or permissions | Document runtime requirements and test on a clean environment |

## 15. Key Takeaways

- Running launches the application for development, testing, and debugging.
- Building creates an artifact or distribution for testing, handoff, or deployment.
- The `run` task typically uses main outputs and the runtime classpath; the `test` task additionally uses test outputs and test dependencies.
- The Gradle Application Plugin provides the `run` task and distribution-creation tasks.
- Maven typically needs a plugin such as the Exec Maven Plugin or a framework plugin to run the application during development.
- The default `jar` task does not necessarily package all runtime dependencies.
- `Main-Class` specifies the JAR's startup class, yet does not pull dependencies into the JAR by itself.
- Deliverable artifacts need complete classes, resources, dependencies, scripts, and instructions according to the chosen distribution format.
- Environment configuration and secrets should be supplied appropriately for the target runtime.
- Test the actual generated artifact in an independent environment before handoff.
- CI can build, test, package, and archive artifacts; deployment is a separate step gated by release conditions.

## 16. Self-Check

1. How does running differ from packaging and deploying?
2. Why can an application run in an IDE yet fail when launched from a JAR?
3. Which plugin does Gradle need to provide the `run` task for a Java application?
4. Which plugin can Maven use to run a main class during development?
5. Why does the default `jar` task not necessarily produce a standalone runnable JAR?
6. What role does the `Main-Class` attribute in the manifest play?
7. What components does the Gradle Application Plugin bundle into a distribution?
8. Why should passwords or tokens not be hardcoded into an artifact?
9. What should be verified before handing an artifact over to recipients?
10. Why should building an artifact in CI and deploying an artifact be treated as two separate steps?

When you can launch the application quickly during development while also producing and verifying an artifact containing everything others need to run it, you understand how to transition from the development loop to the deliverable build workflow in a Java project.
