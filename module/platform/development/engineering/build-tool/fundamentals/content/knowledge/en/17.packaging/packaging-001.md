# How Compilation Outputs Differ from Distribution Artifacts

After compiling a Java project, we often see `.class` files in the output directory and may assume the application is ready to hand off to others. In reality, **compilation outputs** and **distribution artifacts** serve two different purposes.

A compilation output is an intermediate result used by the compiler and subsequent build steps. It typically consists of `.class` bytecode and processed resources located in one or more output directories. A distribution artifact is a packaged product intended for deployment, installation, release, or sharing with other systems. It can be a JAR, WAR, ZIP, TAR, image, or a bundle containing the application, dependencies, configuration, and launch scripts.

A JAR can be created from compilation outputs, but not every compilation output is already a deployable package. Nor does a standard JAR automatically contain all runtime dependencies. Therefore, when designing the packaging step, you must clearly identify who will consume the product, what the runtime environment provides, and which components the artifact must carry.

## 1. What Is a Compilation Output?

Compilation outputs are the files generated during the process of turning source code and resources into a form that the JVM or other build steps can use.

For a typical Java project, the primary outputs include:

- **`.class` bytecode:** the compiled result of `.java` files.
- **Processed resources:** configuration files, templates, XML, JSON, or other assets copied/filtered from source resources.
- **Generated sources or generated resources:** source code/resources produced by annotation processors, code generators, or custom tasks; they may be compiled or packaged in a later step.
- **Intermediate metadata:** information used by the compiler, test runner, or packaging tasks.

Example of a common output structure:

```text
project/
├── src/
│   └── main/
│       ├── java/
│       └── resources/
├── target/                  # Maven
│   └── classes/
│       ├── com/example/App.class
│       └── application.properties
└── build/                   # Gradle
    ├── classes/java/main/
    │   └── com/example/App.class
    └── resources/main/
        └── application.properties
```

Maven typically places main classes and resources in `target/classes`. The Gradle Java Plugin typically separates class output in `build/classes/java/main` and resource output in `build/resources/main`. These paths can be customized through project configuration.

### 1.1. A `.class` File Is Not Yet a Complete Application

A `.class` file contains bytecode for a single Java class. It may need other classes, runtime libraries, resources, and configuration to function. A class `OrderService.class` may reference `ObjectMapper`, `Logger`, an interface in another module, or a resource on the classpath.

The compiler can produce `.class` files as long as the compile classpath has the required APIs. However, that does not prove the runtime classpath will have every library needed when the application runs. For example, a JDBC driver might only be needed when opening a connection, or a library loaded via reflection might not appear on the compile classpath at all.

Therefore, a successful compilation only proves that the compilation step completed according to configuration. It does not prove the application can be deployed and run in the target environment.

### 1.2. The Output Directory Is the Build Workspace

The `target/` or `build/` directory typically holds intermediate results and final products. The build tool can delete these directories during a `clean` task and then recreate them from source and configuration.

Not every file in `target/` or `build/` should be treated as a release artifact. They may contain:

- class files;
- copied resources;
- temporary files;
- test reports;
- generated source code;
- final JAR/WAR;
- distribution ZIP/TAR;
- metadata and auxiliary files.

When you need to share the product, identify the exact generated distribution file or directory rather than arbitrarily sending the entire build directory.

## 2. What Is a Distribution Artifact?

A distribution artifact is a product created so that another party can consume, install, deploy, or release it. Depending on the application type, the artifact may include far more components than bytecode.

Examples:

| Artifact | Purpose | Typical Contents |
|---|---|---|
| Library JAR | Declared as a dependency by other projects | Classes, resources, manifest, and required metadata |
| Plain application JAR | Contains the application's classes and resources | Classes, resources, manifest; external dependencies may need to be provided separately |
| Executable/fat JAR | Runs the application via a launcher or custom packaging layout | Application classes, resources, and dependencies packaged according to plugin conventions |
| WAR | Deploys a web application | Classes, resources, libraries in `WEB-INF/lib`, web metadata |
| ZIP/TAR distribution | Distributes an application along with libraries and scripts | Application JAR, `lib` directory, scripts, README, sample configuration |
| Container image | Runs an application in a container environment | Runtime base image, application, dependencies, and required configuration |
| Installer or native package | Installs an application per platform | Runtime, application files, launcher, installation metadata, and resources |

The artifact should reflect how the application is deployed. A Java library typically needs only a JAR and dependency metadata. A command-line application may need a ZIP containing the JAR, libraries, launch scripts, and documentation. A web application may need a WAR or executable JAR. A containerized application can be distributed as an image.

### 2.1. An Artifact Is a Contract Between the Build Team and the Deployer

The artifact consumer needs to know:

- which file is the entry point or how to launch it;
- which Java runtime version is required;
- whether dependencies are packaged inside or must be provided externally;
- which configuration is embedded and which must be supplied at runtime;
- where resources are located;
- the artifact version and provenance;
- how to verify integrity or signatures if the process requires it.

If these details are unclear, an artifact may build successfully yet be difficult to deploy or impossible to reproduce in the runtime environment.

## 3. Relationship Between Compile Output, Package, and Distribution

A typical pipeline can be described as follows:

```mermaid
flowchart TD
    A[Java source and resources] --> B[Compile and process resources]
    B --> C[Compiled classes and processed resources]
    C --> D[Package as JAR or WAR]
    E[Runtime dependencies] --> D
    D --> F{Distribution format}
    F -->|Library| G[Publish JAR and metadata]
    F -->|Standalone app| H[Application plus libraries and scripts]
    F -->|Web app| I[WAR or executable archive]
    F -->|Container| J[Container image]
```

Compilation produces intermediate outputs. Packaging gathers the necessary components into an artifact format. Distribution may add libraries, scripts, documentation, sample configuration, a runtime, or deployment metadata. Not every project needs a separate distribution step; a JAR or WAR itself can be the final artifact if it fits the consuming environment.

### 3.1. Packaging Does Not Necessarily Embed Dependencies

A standard JAR may contain the project's classes and resources without containing all dependency JARs. If launched with:

```bash
java -jar application.jar
```

the JVM needs to know how to locate runtime dependencies. If dependencies are not embedded, referenced via the manifest, or provided by the environment, the application may throw `ClassNotFoundException` or `NoClassDefFoundError`.

An artifact can be packaged using one of these models:

- **Thin JAR:** contains only the application's classes/resources; dependencies are supplied via the classpath or an adjacent directory.
- **Executable/fat JAR:** contains or organizes dependencies in a format understood by a launcher/plugin.
- **Distribution directory/ZIP:** contains the application JAR, a `lib` directory with dependencies, and launch scripts.
- **WAR:** contains application classes/resources and web libraries packaged according to WAR rules; container-provided libraries may be excluded from the archive.

Choose the model based on actual deployment practices, not merely on whether the file extension is `.jar` or `.war`.

## 4. Standard JAR: Structure and Limitations

A JAR is a ZIP-format archive file with directory and metadata conventions for Java. A simple library JAR may contain:

```text
catalog-core-1.4.0.jar
├── META-INF/
│   └── MANIFEST.MF
└── com/
    └── example/
        └── catalog/
            ├── Catalog.class
            └── CatalogEntry.class
```

A JAR can contain resources such as `META-INF/services/...`, default configuration files, schemas, or required data. A library JAR does not necessarily need `Main-Class`, because it is not a standalone application.

### 4.1. Manifest

The manifest typically resides at `META-INF/MANIFEST.MF`. It can contain metadata such as:

```text
Manifest-Version: 1.0
Implementation-Title: Catalog Application
Implementation-Version: 1.4.0
Main-Class: com.example.catalog.Main
```

`Main-Class` specifies the class with the `public static void main(String[] args)` method that the `java -jar` launcher will invoke. Having `Main-Class` does not mean runtime dependencies are packaged.

The manifest can contain other attributes generated by build plugins or the project. When adding metadata, verify the manifest formatting and line limits according to JAR manifest rules.

### 4.2. Running a JAR with an External Classpath

If the artifact is a thin JAR, it can be run with an explicit classpath:

```bash
java -cp "application.jar:lib/*" com.example.catalog.Main
```

On Windows:

```powershell
java -cp "application.jar;lib\*" com.example.catalog.Main
```

This command requires the `lib` directory to contain the runtime dependencies. If you send `application.jar` alone without sending dependencies or instructions on how to resolve them, the recipient may not be able to run the application.

### 4.3. Are `java -jar` and `-cp` Different?

`java -jar application.jar` instructs the JVM to run the JAR according to the archive's manifest. In this mode, a classpath passed by the caller via `-cp` is not used in the normal way to supplement the application classpath; declaring external dependencies typically relies on manifest `Class-Path`, a custom launcher, or the packaging mechanism.

If you want to control the classpath directly, use `-cp`/`--class-path` and specify the main class:

```bash
java -cp "application.jar:lib/*" com.example.catalog.Main
```

For applications built by a framework that has its own executable archive format, use the launcher and structure defined by that framework.

## 5. Executable JAR and Fat/Uber JAR

An executable JAR can be structured to run directly, though how dependencies are organized depends on the plugin or framework.

Common terms:

- **Executable JAR:** a JAR with a defined launch mechanism, usually via the manifest or a launcher.
- **Fat JAR:** an archive containing application classes together with multiple dependencies.
- **Uber JAR:** typically a single JAR merging the contents of the project and its dependencies.

These terms are sometimes used interchangeably in practice, though the packaging mechanism can differ. A fat JAR may keep nested dependencies in a custom layout and use a launcher to load them; an uber JAR may unpack and merge classes from multiple dependencies.

### 5.1. Advantages

- simpler deployment with a single file or single bundle;
- avoids manually managing a list of side-by-side JARs in some models;
- suitable for command-line applications or small services;
- easy to associate with a single artifact version and pass through a pipeline.

### 5.2. Limitations

- artifact size can be large;
- duplicate classes across dependencies can cause conflicts when merging;
- `META-INF/services` metadata, JAR signatures, and resources may require special handling;
- upgrading a single dependency usually requires rebuilding the entire archive;
- requires understanding the plugin's launcher and archive layout.

Do not manually unpack every JAR and merge them into a single directory without handling service descriptors, signature files, licenses, and colliding resource names. Use a maintained packaging plugin and inspect the result.

## 6. WAR: Artifact for Web Applications

WAR (Web Application Archive) is a packaging format for Java web applications. A typical WAR layout:

```text
inventory.war
├── META-INF/
│   └── MANIFEST.MF
├── WEB-INF/
│   ├── classes/
│   │   ├── com/example/web/InventoryServlet.class
│   │   └── application.properties
│   ├── lib/
│   │   ├── jackson-databind.jar
│   │   └── application-service.jar
│   └── web.xml                 # if the application uses this descriptor
```

`WEB-INF/classes` holds the application's classes and resources. `WEB-INF/lib` holds libraries packaged with the WAR. A servlet container or application server provides certain APIs/runtimes, such as the Servlet API, so dependencies declared as `provided` are normally excluded from `WEB-INF/lib`.

A WAR is typically deployed to a servlet container such as Tomcat or an application server. That environment is responsible for providing the foundational APIs and services the application requires.

### 6.1. Why Isn't a WAR Just a Class Output Directory?

A WAR gathers multiple components required for web deployment:

- compiled classes;
- processed resources;
- packaged runtime dependencies;
- web descriptors or framework metadata;
- directories and layout understood by the container.

Therefore, copying `target/classes` onto a server is not equivalent to deploying a properly structured WAR. You must package it together with the required dependencies and metadata.

## 7. ZIP/TAR Distribution: Application with Libraries and Scripts

For Java command-line applications or services, a team can distribute a structured directory:

```text
inventory-service-1.4.0/
├── bin/
│   ├── inventory-service
│   └── inventory-service.bat
├── lib/
│   ├── inventory-service-1.4.0.jar
│   ├── jackson-databind.jar
│   └── logging.jar
├── conf/
│   └── application.example.properties
├── README.md
└── LICENSE
```

This distribution can provide:

- launchers for Linux/macOS and Windows;
- the application JAR;
- runtime libraries in `lib`;
- sample configuration without secrets;
- run instructions, version, and license.

The directory is then packaged into a ZIP or TAR. Users download one archive, extract it, and run the script. The script builds the classpath from `lib/*` or invokes the appropriate launcher. This is a clearer distribution artifact than sending a `build/classes` directory.

### 7.1. Launch Scripts

A simple Unix script might look like:

```bash
#!/usr/bin/env sh
APP_HOME="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
exec java -cp "$APP_HOME/lib/*" com.example.inventory.Main "$@"
```

A Windows script can set up the corresponding paths:

```bat
@echo off
set "APP_HOME=%~dp0.."
java -cp "%APP_HOME%\lib\*" com.example.inventory.Main %*
```

This is a minimal example. Production scripts should handle paths with spaces, logging, exit codes, JVM options variables, and Java runtime detection. Do not assume `java` is always on `PATH` or is the right version.

## 8. Maven: From Compile Output to Artifact

Maven organizes work through lifecycles. With `jar` packaging, default plugins bind tasks to phases such as `process-resources`, `compile`, `test`, `package`, and later phases.

### 8.1. `mvn compile`

```bash
./mvnw compile
```

This command compiles main source code and generates output in `target/classes`. It does not mean the final JAR/WAR distribution artifact has been created.

### 8.2. `mvn package`

```bash
./mvnw package
```

Maven runs the phases preceding `package` in the default lifecycle, and then the packaging plugin creates the artifact according to the project type. With `jar` packaging, the JAR is normally placed in `target/`; with `war`, the WAR is placed in `target/`.

Example coordinates:

```xml
<groupId>com.example</groupId>
<artifactId>inventory-service</artifactId>
<version>1.4.0</version>
<packaging>jar</packaging>
```

The default artifact is typically named:

```text
target/inventory-service-1.4.0.jar
```

The name can vary according to `finalName`, classifier, and plugin configuration.

### 8.3. `mvn verify`

```bash
./mvnw verify
```

`verify` runs through the preceding phases and executes configured post-package verification steps, such as integration tests via Failsafe or artifact checks. This is often an appropriate target for CI when broader build validation than compilation is needed.

However, `verify` does not automatically include every organizational check. Steps such as vulnerability scanning, license checks, or smoke tests only run if a plugin/task is bound to the lifecycle or invoked separately by the pipeline.

### 8.4. `mvn install` and `mvn deploy`

```bash
./mvnw install
```

`install` places the artifact into the local Maven repository so other projects on the same machine can use it.

```bash
./mvnw deploy
```

`deploy` publishes the artifact to the remote repository configured in `distributionManagement`. This is an action of sharing or releasing the artifact, not merely compiling.

### 8.5. Configuring Final Name

You can control the artifact filename via `finalName`:

```xml
<build>
    <finalName>inventory-service</finalName>
</build>
```

When packaging a JAR, the filename may become `target/inventory-service.jar`. Weigh the tradeoff of omitting the version from the filename: coordinates/version still reside in metadata, but the filename no longer shows the version directly. In distributions, versioned filenames usually help operators identify binaries more clearly.

## 9. Maven: Creating an Executable JAR or Distribution

By default, Maven can create a JAR containing the project's classes/resources, but it does not automatically embed all runtime dependencies into a standard JAR.

### 9.1. Declaring the Main Class in the Manifest

The Maven JAR Plugin can configure `Main-Class`:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-jar-plugin</artifactId>
    <version>3.4.2</version>
    <configuration>
        <archive>
            <manifest>
                <mainClass>com.example.inventory.Main</mainClass>
            </manifest>
        </archive>
    </configuration>
</plugin>
```

After packaging, you can invoke:

```bash
java -jar target/inventory-service-1.4.0.jar
```

This only sets the entry point in the manifest. Runtime dependencies must still be supplied by other means if the JAR does not embed them.

### 9.2. Creating a Distribution with Maven Assembly Plugin

The Maven Assembly Plugin can bundle the application JAR, dependencies, scripts, and documentation into a single package. Condensed configuration example:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-assembly-plugin</artifactId>
    <version>3.7.1</version>
    <configuration>
        <archive>
            <manifest>
                <mainClass>com.example.inventory.Main</mainClass>
            </manifest>
        </archive>
        <descriptorRefs>
            <descriptorRef>jar-with-dependencies</descriptorRef>
        </descriptorRefs>
    </configuration>
    <executions>
        <execution>
            <id>make-distribution</id>
            <phase>package</phase>
            <goals>
                <goal>single</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

The `jar-with-dependencies` descriptor creates a basic uber JAR. For projects with colliding resource names, service loaders, signatures, or complex structures, you must configure appropriate merge/filter rules. Not every assembly plugin automatically handles all edge cases the way a framework executable archive does.

If you want a distribution with `bin`, `lib`, and `conf` directories, use a custom assembly descriptor to describe the layout and how each component is copied. This is often easier to operate than a single large JAR when scripts, sample configuration, and accompanying documentation are needed.

### 9.3. Maven WAR Plugin

For projects with `<packaging>war</packaging>`, the Maven WAR Plugin creates a WAR according to web application conventions. You can configure the plugin to customize web resources, web descriptors, and the archive. Dependency scopes determine which JARs are placed in `WEB-INF/lib`.

Do not package the Servlet API or container-provided libraries into the WAR if the environment manages them and the project declares the appropriate scope. Inspect the archive after packaging to confirm the layout is right.

## 10. Gradle: From Compile Output to Artifact

The Gradle Java Plugin creates separate tasks for compilation, resources, classes, and packaging.

### 10.1. `compileJava` and `classes`

```bash
./gradlew compileJava
```

The `compileJava` task produces class output in `build/classes/java/main` under default configuration.

```bash
./gradlew classes
```

The `classes` task typically combines compile output and resource processing—that is, the work required to build the main source set's primary output. It is still an intermediate output; it does not necessarily create a distribution JAR.

### 10.2. `jar`

```bash
./gradlew jar
```

The `jar` task packages the main source set output into a JAR, typically located in `build/libs/`. It can depend on `classes` to ensure classes and resources have been produced.

Manifest configuration example:

```kotlin
tasks.jar {
    manifest {
        attributes[
            "Main-Class" to "com.example.inventory.Main",
            "Implementation-Version" to project.version.toString()
        ]
    }
}
```

A manifest with `Main-Class` lets Java identify the entry point when calling `java -jar`, but the JAR may still be a thin JAR. Runtime dependencies are not automatically embedded just because the manifest has a main class.

### 10.3. `assemble` and `build`

```bash
./gradlew assemble
```

`assemble` is a lifecycle task used to build the project's artifacts. With the Java plugin, it typically depends on `jar`.

```bash
./gradlew build
```

`build` typically combines `assemble` and `check`, thereby both creating artifacts and running checks wired into the verification lifecycle. Specific tasks depend on the project's plugins and configuration.

### 10.4. `clean`

```bash
./gradlew clean build
```

`clean` deletes old build outputs, and then `build` recreates artifacts and runs verification steps according to the task graph. This verifies that the pipeline does not rely on leftover output files from a previous run.

## 11. Gradle Application Plugin: Creating a Structured Distribution

If a project is a Java application with a main class and needs to be bundled with dependencies, the Gradle Application Plugin provides tasks such as `run`, `installDist`, `distZip`, and `distTar`.

Example:

```kotlin
plugins {
    application
}

application {
    mainClass = "com.example.inventory.Main"
}

dependencies {
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")
    runtimeOnly("org.postgresql:postgresql:42.7.3")
}
```

The Application Plugin uses the application's runtime classpath to build the distribution. Common tasks:

| Task | Result |
|---|---|
| `run` | Runs the application in the development environment using the runtime classpath |
| `installDist` | Creates a distribution directory structured with `bin` and `lib` |
| `distZip` | Creates a ZIP of the distribution |
| `distTar` | Creates a TAR of the distribution |
| `startScripts` | Generates OS-appropriate launch scripts |

Run:

```bash
./gradlew installDist
```

The default output typically resides under:

```text
build/install/inventory-service/
├── bin/
│   ├── inventory-service
│   └── inventory-service.bat
└── lib/
    ├── inventory-service-1.4.0.jar
    ├── jackson-databind-2.17.2.jar
    └── postgresql-42.7.3.jar
```

You can run the scripts in `bin` to start the application. A ZIP distribution is created with:

```bash
./gradlew distZip
```

The ZIP file is typically placed in `build/distributions/`. You can use `distTar` if the deployment workflow requires a TAR.

### 11.1. Adding Configuration Files and Documentation to the Distribution

The Gradle Application Plugin allows adding content to the distribution directory:

```kotlin
distributions {
    main {
        contents {
            from("src/dist")
        }
    }
}
```

For example, place sample files in `src/dist/conf` and documentation in `src/dist/docs`. They will be copied into the distribution with the corresponding layout. Ensure sample configuration files contain no secrets and documentation clearly states how runtime configuration is supplied.

## 12. WAR in Gradle

Gradle has the `war` plugin to build a Web Application Archive:

```kotlin
plugins {
    war
}

dependencies {
    providedCompile("jakarta.servlet:jakarta.servlet-api:6.0.0")
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")
}
```

The `providedCompile`/`providedRuntime` configurations exist in Gradle's War Plugin model; configuration may vary if the project uses custom plugins or conventions. Verify the Gradle and plugin versions in use.

The `war` task produces the archive, usually under `build/libs/`. A WAR includes web resources, class outputs, and appropriate dependencies. Dependencies provided by the servlet container should not be redundantly packaged if the container is responsible for providing them.

## 13. Which Components Should Be in a Distribution Artifact?

There is no single universal list for every application. Base it on the deployment model.

| Component | Library JAR | Command-line App | WAR | Container Image |
|---|---:|---:|---:|---:|
| Compiled classes | Yes | Yes | Yes | Yes, usually inside JAR/WAR or app directory |
| Processed resources | Yes if needed by library | Yes | Yes | Yes |
| Runtime dependencies | Described in metadata; usually resolved by consumer | Can be packaged in `lib` or fat JAR | Application libraries in `WEB-INF/lib` | Included in image or provided by base/runtime image |
| Main launcher/script | Usually no | Usually yes | Launched by container | Entry point or command in image |
| Environment configuration | Non-sensitive defaults if needed | Sample config; real config usually external to artifact | Sample config or externalized config | Usually passed via environment/secret/config mount |
| README/license | Appropriate metadata or license | Usually yes | Depends on distribution workflow | May be included in metadata or accompanying docs |
| Java runtime | Usually not embedded | Usually requires user to install compatible JDK/JRE | Provided by container/application server | Can reside in the base image |
| Version/provenance | Has metadata | Has metadata and release info | Has metadata | Has tag/digest and provenance |

A library JAR normally should not bundle a JDK runtime. Library consumers will use their build tool to resolve dependencies. A command-line application distributed directly to operators may need `lib` and a launcher. A container image typically includes a runtime for consistent deployment.

## 14. Runtime Dependencies and Environmental Responsibility

When designing an artifact, decide which dependencies are packaged and which are supplied by the environment.

Examples:

- A library JAR typically publishes dependencies via POM or Gradle metadata for consumers to resolve.
- A Spring Boot executable JAR application may bundle dependencies in the plugin's custom format.
- A WAR may exclude the Servlet API because the container provides it.
- A ZIP distribution may place runtime dependencies in `lib` and generate a script to build the classpath.
- A container image may use a JRE/JDK from a base image and copy the application artifact into the image.

Do not package the same platform API twice if the deployment environment already provides it. Doing so can cause classloader conflicts, especially with Servlet APIs, application server APIs, or platform-managed libraries.

### 14.1. Thin Artifacts and External Dependencies

A thin JAR suits libraries or applications with an explicit dependency distribution mechanism. If consumers pull the JAR from a repository, the build tool reads metadata to resolve dependencies. If the application runs directly, a script, classpath, or launcher is required to supply the needed JARs.

### 14.2. Fat Artifacts and Embedded Dependencies

A fat JAR is suitable when distributing a single simple package. However, colliding resources, service descriptors, signatures, and licenses must be handled. Embedding dependencies also means every dependency is bundled into the artifact; check licenses and distribution policies.

### 14.3. Externalized Configuration

Do not embed passwords, tokens, private keys, or production environment details into the artifact. Let the runtime receive configuration via environment variables, mounted files, a secret manager, or a configuration system. Artifacts should contain safe defaults and sample files if needed.

## 15. Version, Coordinates, and Artifact Filename

A release artifact should have an explicit version. In Maven, coordinates usually consist of `groupId:artifactId:version`; Gradle publications also have group, artifact, and version values.

Example:

```text
com.example:inventory-service:1.4.0
```

The filename may be `inventory-service-1.4.0.jar`, but the filename is not the artifact's entire identity. Repository metadata, classifier, packaging, and checksums can also matter.

Some rules:

- release versions should be immutable once published;
- content changes require a new version;
- sources/Javadoc can be published as artifacts with classifiers;
- distribution names should indicate the application name and version;
- do not use `latest` as a deployment identifier if you need to know the exact binary running.

In CI, recording the commit, version, build number, and artifact source aids traceability when investigating failures or reproducing releases.

## 16. Build Once, Promote the Same Artifact Across Environments

A helpful deployment practice is to build and test a single artifact, then promote that exact artifact across environments. Do not rebuild from the same source for each environment if the goal is to guarantee that the tested binary is also the deployed binary.

Example flow:

```mermaid
flowchart TD
    A[Source commit] --> B[Build artifact once]
    B --> C[Unit and integration tests]
    C --> D[Publish immutable artifact]
    D --> E[Deploy to staging]
    E --> F[Smoke and acceptance tests]
    F --> G[Promote same artifact to production]
```

Environment configuration differences should be supplied at deploy/runtime rather than producing different binaries, provided the application supports it. This reduces the risk of staging running one JAR while production runs a different JAR despite having the same source version.

If an artifact truly must differ per environment, clearly record the build parameters and produce versions/metadata sufficient to distinguish them. Do not publish two different contents under the same immutable coordinates/version.

## 17. Reproducibility and Integrity of Artifacts

A distribution artifact should be produced in an explainable and verifiable manner.

Influencing factors:

- JDK/compiler and build tool versions;
- dependency and plugin versions;
- resource filtering and environment properties;
- timestamps or file ordering inside the archive;
- manifest and build metadata;
- packaging and classifier configuration;
- operating system or native toolchain, if any.

To improve reproducibility:

1. Lock dependency and plugin versions.
2. Use the Maven Wrapper or Gradle Wrapper to standardize the build tool.
3. Manage JDK/toolchains and the target Java release.
4. Avoid dynamic dependency versions in release builds unless controlled.
5. Minimize random timestamps and absolute paths in archives.
6. Use explicitly configured resource filtering.
7. Store checksums, provenance, and build metadata when required by policy.
8. Build from a clean workspace in CI at release milestones.

Two artifacts built from the same source do not necessarily have identical checksums if the archive contains varying timestamps or metadata. If byte-for-byte reproducible builds are required, configure tools and plugins that support normalizing timestamps, file ordering, and other sources of variance.

## 18. Inspecting the Artifact After Packaging

Do not rely solely on a `BUILD SUCCESS` message. Verify that the generated artifact has the right type, contents, and execution behavior.

### 18.1. Verify the Created File

Maven:

```text
target/inventory-service-1.4.0.jar
```

Gradle:

```text
build/libs/inventory-service-1.4.0.jar
```

Distribution:

```text
build/distributions/inventory-service-1.4.0.zip
```

Actual names and locations depend on configuration. Check plugin/task outputs or list the artifact directory.

### 18.2. List JAR/WAR Contents

```bash
jar --list --file target/inventory-service-1.4.0.jar
```

For a WAR:

```bash
jar --list --file target/inventory-service-1.4.0.war
```

Check:

- whether compiled classes are present;
- whether required resources are included;
- whether `META-INF/MANIFEST.MF` has the right main class/version;
- whether embedded dependencies are correct;
- whether container-provided dependencies were accidentally packaged;
- whether test fixtures or unintended internal files were included in the artifact.

### 18.3. Inspect the Manifest

You can extract the manifest:

```bash
jar --extract --file target/inventory-service-1.4.0.jar META-INF/MANIFEST.MF
```

Read the extracted `META-INF/MANIFEST.MF` file. Confirm `Main-Class`, `Implementation-Version`, and attributes required by the launcher or operations systems.

### 18.4. Test Running in a Production-Like Environment

If the artifact is an executable JAR, run it with the exact target Java runtime. If it is a ZIP distribution, extract it into a fresh directory and run the script in `bin`. If it is a WAR, deploy it onto a compatible container. If it is a container image, run the image with configuration equivalent to the deployment environment.

Do not run only from an IDE, because an IDE may add classpaths, resources, or environment variables that the distribution artifact does not contain.

### 18.5. Verify Checksums

You can compute SHA-256 to record the exact file transferred across pipelines:

```bash
sha256sum target/inventory-service-1.4.0.jar
```

On Windows PowerShell:

```powershell
Get-FileHash target/inventory-service-1.4.0.jar -Algorithm SHA256
```

If an artifact is uploaded and then downloaded in a later step, compare checksums to confirm the file was not altered in transit. A checksum does not prove a trusted publisher if the checksum comes from the same unverified source; signatures/provenance may be needed for stricter workflows.

## 19. Troubleshooting Common Errors

| Symptom | Possible Cause | How to Check and Fix |
|---|---|---|
| `compile` succeeds but `java -jar` reports missing class | JAR lacks runtime dependencies or manifest/classpath is wrong | Check runtime dependencies, manifest, and packaging model |
| JAR runs in IDE but fails when downloaded | IDE added dependencies/resources outside the artifact | Test running the artifact in a clean directory; check distribution and classpath |
| WAR lacks API or conflicts with container | Wrong dependency scope or container provides a different version | Check `WEB-INF/lib`, `provided` dependencies, and container version |
| JAR has no main manifest attribute | `Main-Class` not configured or artifact is a library | Configure manifest if an executable JAR is needed; libraries do not need a main class |
| ZIP distribution missing scripts | Distribution contents or plugin task not configured | Check `installDist`, `distZip`, and additional source directories |
| Artifact contains test classes or fixtures | Packaging picked up wrong outputs/test resources | Check source sets, includes/excludes, and plugin configuration |
| Artifact is too large | Unnecessary dependencies or extra resources embedded | Inspect archive contents and runtime dependencies |
| Two builds of same version produce different contents | Release artifact overwritten or build depends on environment | Use a new version, lock inputs, and check reproducibility |
| Resource file missing from archive | Resource not copied/registered or ignored by packaging | Check `process-resources`/`processResources` and JAR/WAR contents |
| Running distribution uses a different JDK than expected | Script does not check runtime or Java on `PATH` differs | Check `java -version`, required toolchain, and launcher script |

### 19.1. `no main manifest attribute`

This error typically appears when running `java -jar` on a JAR without a valid `Main-Class` attribute in its manifest. The JAR may be a library, or the plugin may not have configured the main class.

If the artifact is designed as a standalone application, configure the main class in the Maven JAR Plugin or Gradle `jar` manifest. If the JAR is a library, do not add a main class; run a consumer application or a program with its own entry point.

### 19.2. `ClassNotFoundException` After Packaging

Compilation output may contain the project's classes, but a standard JAR does not contain external dependencies. Identify which artifact owns the missing class, whether that dependency is on the runtime classpath, and whether the distribution model supplies it.

If the application must run standalone, choose an explicit distribution approach: a fat/executable JAR, a ZIP with `lib` and scripts, or a container image. Do not merely add a dependency to the compile classpath and assume packaging will embed it automatically.

### 19.3. WAR Works Locally but Fails on Server

An IDE or local server may provide libraries absent on the production server. Conversely, a production container may supply a different API version than local. Compare container versions, dependencies in `WEB-INF/lib`, `provided` scope, and classloader settings.

## 20. Choosing an Artifact by Product Type

| Project Type | Typically Suitable Artifact | Consumer |
|---|---|---|
| Shared Java library | JAR, POM/Gradle metadata, optionally with sources/Javadoc | Other applications or libraries via dependency resolution |
| Command-line application | ZIP/TAR distribution or executable JAR | Operators or batch runners |
| Web application for servlet container | WAR | Tomcat or application server |
| Spring Boot service | Executable JAR or container image | JVM/container platform |
| Container-deployed application | Container image tagged and identified by digest | Container runtime/orchestrator |
| Desktop tool | Distribution with launcher/runtime or installer | End-user machines |

A single project can publish multiple artifacts, such as a library JAR, sources JAR, Javadoc JAR, and ZIP distribution. Each artifact needs a name, version, classifier, or metadata clear enough for users to select the right product.

## 21. Recommended Packaging Workflow

When preparing a distribution artifact, you can follow this sequence:

1. **Identify the consumer:** another project, servlet container, operator, container platform, or end user.
2. **Choose the format:** library JAR, executable JAR, WAR, ZIP/TAR, or container image.
3. **Define the runtime contract:** Java version, environment-provided libraries, and how configuration is passed.
4. **Produce compile outputs:** compile main code and process resources.
5. **Run checks:** unit tests, integration tests, and required validations.
6. **Package:** bundle classes/resources and dependencies according to the chosen format.
7. **Add metadata:** main class, version, manifest, scripts, README, and license as needed.
8. **Inspect the archive:** list contents and verify required files are present.
9. **Test deployment:** run in a production-like environment without relying on IDE classpaths.
10. **Record the artifact:** version, commit, checksum, and required provenance.
11. **Publish/promote:** move the exact tested artifact to the repository or next environment.

## 22. Practice Exercises

### Exercise 1 — Compare Compile Output and JAR

In a Maven or Gradle project, run the compile step and inspect the output directory. Then run `package` or `jar`. List `.class` files and resources in the output directory, then compare them with the JAR contents.

Note which files are intermediate outputs only and which files are included in the artifact.

### Exercise 2 — Create a Thin JAR

Create a Java application with an external dependency. Configure the main class in the manifest, package the JAR, and try `java -jar`. Observe the error when dependencies are not provided. Then run it using an explicit classpath with a `lib` directory.

### Exercise 3 — Create a Gradle Distribution

Apply the Application Plugin, configure the main class and runtime dependencies. Run:

```bash
./gradlew installDist
./gradlew distZip
```

Explore the `bin` and `lib` directories, extract the ZIP into a new directory, and run the script. Confirm the application runs without an IDE.

### Exercise 4 — Create a WAR

Create a small web project, configure the servlet API as a container-provided dependency, and add a runtime library. Package the WAR, list the archive contents, and verify the container-provided API is not redundantly packaged.

### Exercise 5 — Verify Artifacts in CI

Design a conceptual pipeline containing compile, test, package, archive inspection, and SHA-256 computation. Pass the exact artifact file between stages instead of rebuilding in the deploy stage. Record the corresponding version and commit.

### Exercise 6 — Analyze a Runtime Failure

Create a thin JAR missing runtime dependencies, run it, and record the error. Then supply dependencies via the classpath or create a distribution with a `lib` directory. Explain why compilation succeeded in both cases.

## 23. Self-Check Questions

1. What types of files make up compilation outputs?
2. Why isn't `target/classes` or `build/classes/java/main` necessarily a distribution artifact yet?
3. What information must a distribution artifact describe for its consumer?
4. Does a standard JAR automatically contain runtime dependencies?
5. What problem does manifest `Main-Class` solve, and what does it not solve?
6. How does a thin JAR differ from a fat/uber JAR?
7. Which directories does a WAR use to organize application classes, resources, and dependencies?
8. When should you build a ZIP/TAR distribution instead of sending only a JAR?
9. How do Maven `compile`, `package`, `verify`, `install`, and `deploy` differ in their results?
10. What purposes do Gradle `compileJava`, `classes`, `jar`, `assemble`, and `build` serve?
11. What kinds of distributions does Gradle's Application Plugin produce?
12. Why are servlet container-provided dependencies usually excluded from a WAR?
13. How do you inspect the contents of a JAR/WAR and its manifest?
14. Why should you build once and promote the same artifact across environments?
15. What does a checksum verify, and what does it not prove?

When you distinguish compilation outputs from distribution artifacts, you will know when you need a class output directory, when you need a JAR/WAR, and when you need a complete bundle containing dependencies, scripts, configuration, and documentation. This is the foundation for packaging Java products appropriately for the target environment, verifying artifacts independently of an IDE, and passing the exact tested product through release and deployment steps.
