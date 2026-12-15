# Roadmap from Source Code to a Live Running Java Application

## 1. Looking at the Entire Lifecycle of a Java Application

A Java application passes through several stages before it can run reliably in a live environment. Developers write source code, the compiler translates source code into bytecode, test suites verify behavior, the build tool packages the program, and the deployment environment provides the JVM and required configuration. After release, the application continues to require monitoring and updates.

~~~mermaid
flowchart LR
    A[Source code .java] --> B[Build and resolve dependencies]
    B --> C[Compile to .class bytecode]
    C --> D[Test and quality checks]
    D --> E[Package artifact]
    E --> F[Prepare runtime and configuration]
    F --> G[Deploy and start JVM]
    G --> H[Monitor and operate]
    H -->|Bug fixes or upgrades| A
~~~

Each step produces an inspectable output. Source code is the input to the build process; bytecode is the input to the JVM; the artifact is the unit stored and handed off; configuration and environment resources determine how the application behaves at runtime. Understanding these boundaries helps pinpoint whether a failure lies in source code, building, packaging, or deployment.

## 2. Preparing the Development Environment

To develop and compile applications targeting Java 27, install a JDK 27 matching your operating system and machine architecture. The JDK provides both the runtime and development tools such as **java**, **javac**, **jar**, **javadoc**, **jlink**, and **jpackage**. Verify the environment with:

~~~bash
java --version
javac --version
~~~

Both commands should display a version matching the intended JDK. If a machine has multiple JDKs, check **PATH**, **JAVA_HOME**, and IDE or build tool settings; the **java** command run in a terminal may point to a different JDK than the one your IDE uses.

Three related choices must be distinguished:

- **JDK used to run the build:** provides the compiler and executes Maven or Gradle.
- **Target API and bytecode version:** determines which Java level source code is compiled against.
- **Deployment runtime:** the JVM that actually runs the application on a server, in a container, or on a user's machine.

For this module, Java 27 is the target version. When building with JDK 27, configuring **--release 27** lets the compiler enforce syntax, bytecode format, and the allowed Java API surface for that version. The deployment runtime must also support the bytecode and APIs required by the application.

## 3. Organizing Source Code and Declaring the Entry Point

A small project can start with a straightforward layout:

~~~text
orders-app/
├── src/
│   ├── main/java/com/example/orders/Main.java
│   └── test/java/com/example/orders/MainTest.java
├── pom.xml
└── README.md
~~~

**src/main/java** holds application source code; **src/test/java** holds test code. Maven uses this layout by default. Gradle also commonly follows the same convention, allowing the build tool to locate source files without custom path configuration.

A minimal command-line program can declare its entry point via the **main** method:

~~~java
package com.example.orders;

public class Main {
    public static void main(String[] args) {
        String environment = args.length == 0 ? "local" : args[0];
        System.out.printf("Orders application running in %s%n", environment);
    }
}
~~~

When the JVM launches this class, it calls **main** and passes command-line arguments in **args**. Larger applications typically add configuration layers, business logic layers, data access layers, and their own startup wiring; the core principle remains clearly defining the entry point and how components connect.

## 4. Managing Libraries and the Build Process

Real-world applications commonly use libraries outside the JDK for HTTP, JSON, databases, logging, or specialized needs. Build tools manage these libraries, download artifacts from repositories, resolve transitive dependencies, and execute tasks in a consistent workflow.

Two widespread choices are Maven and Gradle. Standardize on one tool per project, store the build configuration alongside the source code, and use the Maven Wrapper (**mvnw**) or Gradle Wrapper (**gradlew**) so developers and CI run the exact same build tool version.

With Maven, you can declare the target Java version in **pom.xml**:

~~~xml
<properties>
    <maven.compiler.release>27</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

At the same time, the project should declare a Maven Compiler Plugin version compatible with Java 27 under **build/plugins** or **pluginManagement**. Do not rely on an older default plugin version from the build environment.

With Gradle Groovy DSL, configure the toolchain and compilation API level as follows:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 27
    options.encoding = 'UTF-8'
}
~~~

Toolchains let Gradle select an appropriate JDK for Java tasks. The build machine must have JDK 27 or a suitable toolchain provisioning mechanism configured. Confirm that your Maven/Gradle version and plugins support Java 27 before introducing the configuration into a pipeline.

A build tool typically handles the following tasks:

1. Reading project configuration and downloading declared dependencies.
2. Compiling main and test source code.
3. Running tests and configured verification checks.
4. Packaging the artifact for handoff to release steps.

Common commands are **./mvnw clean verify** for Maven or **./gradlew clean build** for Gradle. On Windows, you can run **mvnw.cmd clean verify** or **gradlew.bat clean build**. Build results should be reproducible across developer machines and CI; therefore, lock dependency versions, control repositories, commit the wrapper, and avoid relying on libraries installed manually on a single machine.

## 5. Compiling Source Code into Bytecode

Java does not directly run **.java** files in typical deployment workflows. **javac** checks source code, resolves types, and compiles it into bytecode inside **.class** files. Bytecode is designed so the JVM can load and execute it across operating systems supporting the same Java platform.

For an example without external dependencies, you can compile directly:

~~~bash
javac --release 27 -d out src/main/java/com/example/orders/Main.java
~~~

This command writes **.class** files to the **out** directory. Run the compiled class with:

~~~bash
java -cp out com.example.orders.Main production
~~~

**-d** specifies the output directory; **-cp** (or **--class-path**) specifies where the JVM looks for classes and libraries. For projects with dependencies, add the required libraries to the classpath or module path according to the application's structure.

Prefer **--release** when compiling for a specific Java version. Setting **-source** and **-target** alone may not be enough to prevent source code from using APIs newer than the target runtime version. If the application is designed around the Java Platform Module System, build, compile, and run using the module path; otherwise, the classpath remains a valid choice for many applications. Add **module-info.java** only when the project has a clear need for module boundaries, explicit dependency declarations, or modular packaging.

## 6. Testing and Quality Checks Before Packaging

Successful compilation proves only that source code passed the compiler's checks. It does not prove that business logic is correct, data queries are safe, or integrations with external services behave as expected.

A solid pipeline typically combines:

- **Unit tests:** verify the behavior of a class or small component, focusing on inputs, outputs, and edge cases.
- **Integration tests:** verify interactions between the application and a database, HTTP server, filesystem, or services backed by a test environment.
- **Static analysis and compiler warnings:** catch potential bugs, improper API usage, and code quality issues.
- **Dependency checks:** detect incompatible versions, libraries with known vulnerabilities, or artifacts from untrusted origins.
- **Release configuration checks:** verify production settings, permissions, environment variables, and required resources.

Tests should run in an environment close to the deployment runtime. If building with JDK 27 while production runs a different runtime, verify compatibility by running actual tests on that exact runtime. For preview features, explicitly pass the required flags at compile and runtime; due to preview compatibility constraints, do not ship them in production without an explicit decision and upgrade plan.

## 7. Packaging into a Deliverable Artifact

Once tests pass, the build tool packages bytecode and metadata into an artifact. For typical Java applications, the common format is a JAR. A JAR can contain classes, resources, and a manifest; the manifest can declare the entry-point class to support **java -jar**.

Example packaging the **out** directory into a JAR with an entry point:

~~~bash
jar --create --file orders-app.jar --main-class com.example.orders.Main -C out .
java -jar orders-app.jar
~~~

The JAR above contains only the classes from **out**. If the application uses external libraries, those dependencies must also be provided at runtime. You can distribute a thin JAR alongside a library directory and classpath configuration, or configure a build plugin to produce an appropriate executable/fat JAR. Do not assume that every JAR is self-contained with all dependencies.

Depending on the product type, the deliverable artifact may be:

| Output Type | Usage |
|---|---|
| Library JAR | Declared as a dependency by other projects |
| Application JAR | Launched by the JVM along with required dependencies |
| Custom runtime image | Contains the runtime and modules needed by the application |
| Application installer | Provides platform-native installation and launch on the target OS |
| Container image | Packages the application together with the runtime and launch configuration |

For modular applications, **jlink** can create a runtime image containing only the required modules. **jpackage** helps package an application into an installer or application image for the target platform; the tool can generate a suitable runtime image or use a prepared runtime image. Verify OS requirements, CPU architecture, native libraries, and permissions before distributing an installer package.

## 8. Preparing the Runtime and Deployment Configuration

The JVM loads classes from the artifact and configured locations, verifies bytecode, links types, and initializes classes as needed. During execution, the JVM may interpret bytecode and compile hot code paths into machine code with the JIT. Accordingly, the application needs a compatible runtime, sufficient memory, appropriate permissions, and connectivity to the services it uses.

Three common deployment approaches:

1. **Running on a host with a pre-installed JDK/runtime:** suited to centrally managed environments. Pin the runtime version and configure executable paths explicitly.
2. **Distributing a runtime image or installer:** suited when delivering an application more independent of a pre-installed Java environment. **jlink** can be used for custom modular runtimes and **jpackage** for installers.
3. **Running in a container:** suited to services deployed on container platforms. Multi-stage builds are commonly used to separate the build environment from the runtime image, copying only the artifact and required runtime into the final image.

Do not embed passwords, tokens, or private keys in source code, JARs, or images. Externalize environment configuration from the artifact and supply secrets through an appropriate secrets management mechanism. The service account running the application should have least-privilege permissions; CPU, memory, connection limits, and temporary storage must match expected load.

## 9. Automating Builds and Releases with CI/CD

CI/CD moves build, test, and release steps into an automated pipeline. A basic pipeline can proceed in this order:

1. Check out source code from a reviewed commit.
2. Install or select the exact JDK 27 and build tool version supported by the project.
3. Safely restore dependency caches and run a clean build.
4. Run unit tests, integration tests, static analysis, and dependency security checks.
5. Produce the artifact, recording version, checksum, and build metadata.
6. Store the immutable artifact in a repository or registry.
7. Deploy to a staging/test environment, run smoke tests, and only then promote to release per organizational process.

Tested artifacts should be promoted across environments rather than rebuilt with different settings at each stage. Doing so makes it clear exactly which version was tested and which version is running. Releases need a rollback mechanism or traffic-shifting path back to a stable version if smoke tests or post-deployment checks fail.

## 10. Operating and Monitoring the Application

A successful deployment is only the start of the operations phase. The application should emit structured logs with enough context to trace requests; expose metrics for latency, throughput, errors, and resources; and propagate traces across service boundaries in multi-component systems.

For long-running services, implement proper health checks, termination signal handling, and graceful shutdown to complete or cancel work cleanly, close connections, and release resources. Monitor heap usage, CPU consumption, GC pauses/time, thread counts, connection pools, and container limits. JVM parameters should be tuned based on measurements in a production-like environment rather than copying a fixed set of flags across every application.

When errors occur, map symptoms to each layer of the lifecycle:

| Symptom | Area to Check First |
|---|---|
| **javac** reports errors | Source code, compiler version, dependencies, and **--release** setting |
| **ClassNotFoundException** or **NoClassDefFoundError** | Classpath/module path, dependencies, and packaging |
| **UnsupportedClassVersionError** | Runtime is older than the bytecode level required by the application |
| Application starts but service calls fail | Environment variables, DNS, network, certificates, credentials, and timeouts |
| Application is slow or runs out of memory | Logs, metrics, heap dumps, thread dumps, and profiling data |

After every update to the JDK, libraries, or deployment configuration, re-run compatibility tests and monitor post-release behavior. This helps detect changes in APIs, runtime behavior, performance, or system requirements early.

## 11. Checklist for Completing a Java Release

- [ ] The JDK used for building and the target Java version are explicitly declared.
- [ ] Maven/Gradle Wrapper and compatible plugin versions are committed in the repository.
- [ ] Dependencies have pinned versions and verified provenance.
- [ ] Clean build, tests, and quality checks all pass.
- [ ] The artifact includes an entry point and required dependencies.
- [ ] The deployment runtime is compatible with the bytecode and APIs used.
- [ ] Configuration and secrets are supplied by the deployment environment.
- [ ] CI stores traceable artifacts and deploys through a workflow supporting rollback.
- [ ] Logging, metrics, health checks, and graceful shutdown have been verified.

A Java application is truly ready for live execution only when the entire chain—from source code, build, testing, and packaging through runtime and operations—is under control. Every artifact should be traceable back to the source code and configuration that produced it; every execution environment must be verified compatible with the Java version the application uses.
