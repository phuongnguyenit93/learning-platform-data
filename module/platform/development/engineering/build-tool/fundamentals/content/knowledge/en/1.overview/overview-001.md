# What Is a Build Tool and the Problems of a Manual Build Process

When first learning Java, we usually only need to write a single `.java` file, compile it, and then run the program. For a small exercise, a few commands in the terminal are enough. However, when a project has many classes, external libraries, resources, tests, and multiple execution environments, remembering and executing all the steps manually becomes hard to control.

This is where a **build tool** comes in. A build tool automates and orchestrates the process of transforming source code and related components into a testable or distributable product, such as `.class` files, a JAR file, or an application package.

This lesson explains what a build tool does, how a manual build process typically works, and why the manual approach quickly becomes a burden as a project grows.

## 1. A Build Is the Process of Producing an Output from Source Code

In a software project, source code is only part of the input. To produce a runnable or distributable program, we may need:

- Source code, such as Java `.java` files.
- Libraries that the program depends on.
- Resources such as configuration files, images, data templates, or messages.
- Compilation and packaging configurations.
- Tests and the tools needed to run them.

A **build** is the process of processing these inputs through a sequence of steps to produce an output. For a Java project, common steps include:

1. Checking or preparing the output directory.
2. Resolving library dependencies and setting up the classpath.
3. Compiling Java source code into bytecode in `.class` files.
4. Copying or processing resources that need to accompany the application.
5. Compiling and running tests.
6. Packaging classes and resources into a JAR, WAR, or another distribution format.

Not every project needs all of the steps above. A library may need to produce a JAR; an application may need additional testing and packaging steps; a small exercise may only need to be compiled and run.

It is also necessary to distinguish **build** from **run** and **deploy**:

- **Build** produces an output artifact from source code and configuration.
- **Run** launches the produced artifact so the program executes.
- **Deploy** delivers the artifact to an environment where users or systems will use it.

The three activities are related, but not synonymous. A successful build does not guarantee that the application will run properly in every environment or that it has been deployed.

## 2. What Is a Build Tool?

A **build tool** is software that helps define, automate, and orchestrate build steps. Instead of manually typing every command in the exact order, developers describe the project structure, library dependencies, and build rules in a configuration file. Then, they invoke a command so the tool executes the corresponding workflow.

For Java projects, popular tools include:

- **Maven**: uses a `pom.xml` file to declare project information, dependencies, plugins, and build configuration.
- **Gradle**: uses build files such as `build.gradle` or `build.gradle.kts` to declare plugins, dependencies, and tasks.
- **Ant**: a long-standing build automation tool that typically describes targets and execution steps explicitly.

These tools have different configuration styles and execution models, but all help automate build work.

One common point of confusion: **a compiler is not the same as a build tool**. `javac` is the Java compiler; it converts source code into bytecode. The JDK's `jar` command assists in packaging files into a JAR. Maven and Gradle can orchestrate the compiler, testing tools, packaging tools, and other plugins to complete the entire process. Therefore, we still use the compiler, but we usually do not have to manage individual compiler commands manually in a project with a build tool.

### What Tasks Does a Build Tool Typically Handle?

**Compiling source code**

The tool determines which source files need to be compiled, where to store the output, and which compiler options to use. It can also manage the order or relationships between necessary steps.

**Managing dependencies**

A project may use many libraries, and each library may depend on other libraries. A build tool can download declared dependencies from repositories, select versions according to configuration, and place them onto the appropriate classpath.

**Executing tests**

The tool can invoke a testing framework, run test cases, and make test results part of the build process. For example, a build can be configured to fail if tests do not pass.

**Packaging artifacts**

After compiling and processing resources, the tool can produce a JAR, WAR, or distribution package according to the project's configuration.

**Automating and reusing the workflow**

The steps described in the configuration can be re-run on a developer's machine, a build machine, or a CI system. A single build command enables the entire team to execute the same defined workflow.

Depending on the tool and configuration, a build tool can also skip work that does not need to be re-run, store intermediate results, or support parallel builds. These capabilities help save time, though exact effectiveness depends on how the project is configured.

## 3. How Does a Manual Java Build Process Work?

Imagine a small Java application whose source code resides in `src/main/java`. Without a build tool, the developer must invoke the JDK tools directly and manage the necessary inputs themselves.

For example, suppose the project has two classes:

```text
my-app/
├── src/
│   └── main/
│       └── java/
│           └── com/
│               └── example/
│                   ├── Main.java
│                   └── Greeter.java
└── out/
```

We can compile the two files using `javac`:

```bash
javac -d out src/main/java/com/example/Greeter.java src/main/java/com/example/Main.java
```

The `-d out` option specifies the directory to store the generated bytecode files. After compiling successfully, we can run the class containing the `main` method:

```bash
java -cp out com.example.Main
```

Here, `-cp out` tells Java where to find the compiled classes.

If the project uses external libraries, the developer must also download the libraries, place the JAR files in an appropriate location, and add them to the classpath both at compile time and at runtime. For example, if the JARs are placed directly in a `lib` directory, the compile command might be:

```bash
javac -cp "lib/*" -d out src/main/java/com/example/Main.java
```

When running, the classpath must contain both the application's classes and the libraries. The separator character for multiple classpath entries depends on the operating system:

```bash
# Windows
java -cp "out;lib/*" com.example.Main

# macOS or Linux
java -cp "out:lib/*" com.example.Main
```

Then, if we want to distribute the application as a JAR, we need to package the classes. With a JDK supporting this syntax, we can use:

```bash
jar --create --file app.jar --main-class com.example.Main -C out .
```

The command above packages the contents of `out` and declares the main class. It does not automatically include the external libraries from `lib` inside the JAR. If the application needs those libraries, we must also decide how to distribute them and set up the classpath for them.

The example above has only a few steps. A real-world project may require many more operations: cleaning old build outputs, compiling multiple packages, processing resources, running tests, generating reports, creating a properly structured JAR, and verifying the output. The developer must remember all the commands, options, and execution order.

## 4. Problems with a Manual Build Process

Manual building may be suitable when learning a command or experimenting with a small program. As project size and the number of contributors grow, it creates many problems.

### 4.1. Having to Remember and Repeat Many Commands

Every build, the developer may have to sequentially compile, set up the classpath, copy resources, run tests, and package. If a step is forgotten, the produced result may be incomplete or incorrect.

Long commands are also prone to typos. When directory structure changes, many old commands must be updated. Recording the workflow in documentation or terminal history helps somewhat, but still leaves many manual operations.

### 4.2. Dependencies Are Hard to Manage

When a project uses external libraries, developers must manually find and download the right versions, store the JAR files, and update the classpath. If a library depends on other libraries, we must also investigate and add the related dependencies.

Common issues include:

- Team members using different library versions.
- One machine having all the JARs while another is missing some.
- Updating a library while forgetting to update configuration or documentation.
- Two libraries requiring incompatible versions.
- The classpath containing an incorrect path or missing a dependency at runtime.

A build tool can read the dependency list from configuration and resolve related libraries according to the tool's rules. As a result, the team manages dependencies more centrally and reproduces environments more easily.

### 4.3. Build Order and Configuration Are Error-Prone

In a project with multiple modules or processing steps, one step may need the output of another step. The person executing the build must know which step needs to run first, where the output resides, and which options must be passed in.

For example, packaging before compiling will fail to create a JAR containing the new classes. If copying resources is forgotten, the program may compile successfully but fail to find configuration files at runtime.

When these rules reside only in each person's memory, they are difficult to apply consistently.

### 4.4. Results Across Machines Can Differ

Two team members may run nearly identical commands but use different JDKs, library versions, environment variables, or paths. As a result, the program builds on one machine but fails on another.

A manual process usually does not fully document environmental assumptions. Therefore, when an error occurs, the team struggles to determine whether the error comes from source code, dependencies, configuration, or tool versions.

A build tool helps centralize configuration, and some tools also provide a wrapper so the entire team uses the same build tool version. However, consistency still requires proper configuration, including the necessary JDK version and dependencies.

### 4.5. Easy to Skip Testing and Quality Checks

If tests must be run with a separate command, developers may forget to run them before packaging or sharing the artifact. This increases the chance of simple bugs slipping into the next step.

When tests are integrated into the build process, the team can enforce that packaging only proceeds when mandatory test steps succeed. The same workflow can also run automatically on a CI system whenever source code changes.

### 4.6. Hard to Automate and Scale

Manual steps depend on the person executing them. To bring them into CI, the team must convert the operations into scripts, handle exit codes, paths, environment variables, and error cases.

A script can reduce repetitive operations, but if build rules remain scattered across multiple places, maintenance continues to be difficult. As the project adds modules, environments, or testing steps, the workflow becomes even more complex.

A build tool provides a unified configuration and execution model so that a developer's machine and the CI system can invoke the same workflow.

### 4.7. Time-Consuming When Everything Must Be Redone

If every build recompiles all source code and re-runs every operation, a large project can take a long time. Developers must also manually determine which parts need to be redone after a change.

Many build tools support incremental builds or caching to reduce repetitive work when related inputs have not changed. This capability depends on the tool, tasks, and configuration; not every build can skip every step.

## 5. How Does a Build Tool Make the Process Consistent?

Instead of executing individual commands manually, the team describes build rules in the project's configuration file. The configuration typically specifies:

- Which language, plugins, and tool versions the project uses.
- Where source code and resources are located.
- Which libraries the project needs.
- Which tasks or phases need to be executed.
- What format the output should be produced in.

Then, the developer invokes the build tool's command. A general workflow can be visualized as follows:

```mermaid
flowchart TD
    A["Source code, resources, and configuration"] --> B["Read build configuration"]
    B --> C["Resolve dependencies"]
    C --> D["Compile source code"]
    D --> E["Process resources"]
    E --> F["Run tests"]
    F --> G["Package"]
    G --> H["Build artifact"]
```

This diagram illustrates a common workflow. The actual sequence and step names vary by tool and configuration. For instance, some projects may process resources before or during compilation; some verification steps may run at different times.

With Maven or Gradle, team members typically pull the source code, ensure the machine has a suitable JDK, and invoke the agreed-upon build command. Maven can be run via the Maven Wrapper, usually `./mvnw` on macOS/Linux or `mvnw.cmd` on Windows. Gradle can be run via the Gradle Wrapper, usually `./gradlew` or `gradlew.bat`. The wrapper allows the project to specify the build tool version the team wants to use.

For example, commonly seen commands are:

```bash
# Maven Wrapper
./mvnw clean package

# Gradle Wrapper
./gradlew clean build
```

The phase names, task names, and what they execute depend on the project's Maven or Gradle configuration. The general point of the example is that the developer invokes a workflow defined by the project, rather than piecing together individual `javac`, `java`, and `jar` commands.

## 6. When Should You Use a Build Tool?

For a Java program with only a single source file, compiling with `javac` is a simple way to understand how the compiler works. We do not need to add complex configuration just to run a short example.

When a project begins to exhibit one or more of the following characteristics, a build tool becomes useful:

- Having multiple source files or multiple modules.
- Using external libraries.
- Needing to run tests regularly.
- Needing to package a JAR, WAR, or other distribution artifact.
- Having multiple team members developing together.
- Needing to build on a CI server or within a release pipeline.
- Needing to control tool versions and reuse workflows across environments.

Choosing Maven, Gradle, or another tool depends on the project structure, team requirements, and the ecosystem in use. The most important thing first is understanding the problem to be solved: the build process must be clearly described, repeatable, and shared among team members.

A build tool does not automatically guarantee bug-free source code, nor does it replace choosing dependencies and configuring environments properly. It provides an organized way to perform those tasks repeatedly with fewer manual operations.

## 7. Key Takeaways

- A **build** is the process of turning source code, dependencies, resources, and configuration into a testable or distributable product.
- A **build tool** automates and orchestrates the steps in the build process.
- `javac` is the compiler; `jar` is the JDK packaging tool; Maven and Gradle are build tools that can orchestrate these tools along with many other steps.
- Manual builds are error-prone due to repetitive commands, inconsistent dependencies, wrong ordering, environment differences, and skipped tests.
- Build tools help teams share configuration and workflows while laying the foundation for CI automation.

## 8. Self-Check

1. How does build differ from run and deploy?
2. Why does `javac` not cover the entire role of a build tool?
3. When adding an external library to a project, what tasks must be handled if building completely manually?
4. Why can two team members build the same source code and get different results?
5. How does a build tool help a CI system execute a build process consistently?

If you can answer these questions by connecting them to the `javac`, classpath, and JAR packaging examples above, you have grasped why Java projects use build tools.
