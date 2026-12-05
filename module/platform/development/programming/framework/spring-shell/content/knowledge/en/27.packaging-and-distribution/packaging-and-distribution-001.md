# Creating an Executable JAR with Proper Spring Boot Configuration

## 1. What Is an Executable JAR Used For?

During development, Spring Shell is typically run from an IDE or via a Maven/Gradle task. When distributing a CLI, users need an artifact that can run on another machine without manually assembling the classpath for the application and every library.

Spring Boot provides an executable JAR containing:

- The application's classes and resources.
- The dependencies required at runtime.
- The Spring Boot Loader to load the application from a JAR structure with nested libraries.
- A manifest describing the loader and the application's main class.

Once packaged, users can run it using `java -jar`. This is an appropriate distribution format for a Spring Shell CLI when the target environment has a compatible Java runtime.

A standard Java JAR only contains the project's classes and resources; the `java -jar` command will not automatically locate external dependencies without a proper classpath or launcher. Therefore, merely running `mvn package` or the `jar` task may not produce a Spring Boot executable JAR. You need the Spring Boot Maven Plugin or Gradle Plugin to repackage the artifact.

## 2. Choosing Compatible Spring Boot and Spring Shell Versions

Before configuring the build, select a version pair belonging to the same compatibility line. The compatibility table published by the Spring Shell project lists the following main pairs:

| Spring Boot | Spring Shell |
|---|---|
| 3.4.x or 3.5.x | 3.4.x |
| 4.0.x or 4.1.x | 4.0.x |
| 3.3.x | 3.3.x |
| 3.2.x | 3.2.x |
| 2.7.x | 2.1.x |

Do not choose Spring Shell 4.x simply because it is a newer version if the application still uses Spring Boot 3.x. Spring Shell 4 is based on Spring Framework 7 and requires Spring Boot 4 or later. When upgrading a major version, also check the migration guide because in addition to dependency versions, Spring Shell packages and APIs also change.

The examples in this article use Spring Boot `3.4.13`, Spring Shell `3.4.3`, and Java 17. This is a pair within the same compatibility line. If the project uses Boot 3.5.x or Boot 4.x, replace the versions according to the compatibility matrix and use the corresponding Spring Shell version. Spring Boot 3.4.13 requires Java 17 or later; Spring Boot 4.0.10 also has a Java 17 baseline. A specific terminal provider may have higher requirements than this baseline—for example, JLine FFM requires JDK 22+.

Do not independently upgrade Spring Framework, Spring Boot, or JLine to an arbitrary version. Spring Boot releases are tested against a specific set of dependencies; inappropriate overrides can cause compatibility errors during build or when starting the JAR.

## 3. Minimal Structure of a Spring Shell Application

The application needs a main class to bootstrap Spring Boot:

~~~java
package com.example.cli;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class CliApplication {

    public static void main(String[] args) {
        SpringApplication.run(CliApplication.class, args);
    }
}
~~~

`@SpringBootApplication` enables auto-configuration and component scanning starting from the application class's package. Therefore, place commands and services in subpackages or configure scanning explicitly so they are included in the executable JAR and discovered by Spring at startup.

Example of a simple command:

~~~java
package com.example.cli.commands;

import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class BuildCommands {

    @ShellMethod(key = "build info", value = "Display build information")
    public String info() {
        return "Build CLI is ready";
    }

    @ShellMethod(key = "project list", value = "List projects by owner")
    public String list(@ShellOption(value = "--owner", defaultValue = "all") String owner) {
        return "Projects for " + owner;
    }
}
~~~

When running the packaged application, this command must appear in `help` and be invocable through the appropriate shell runner.

This command example uses the legacy annotation model of Spring Shell 3.4.x (`@ShellComponent`, `@ShellMethod`). Spring Shell 4.0 has removed these legacy annotations; when using 4.0.x, switch to `@Command`, `@Option`, `@Argument`, and the new annotations per the migration guide.

## 4. Packaging with Maven

### Configuring pom.xml

A Maven configuration typically uses the Spring Boot parent to inherit dependency management, compiler defaults, and a preconfigured `repackage` execution.

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.4.13</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>build-cli</artifactId>
    <version>1.0.0</version>
    <name>build-cli</name>
    <description>Command line application built with Spring Shell</description>

    <properties>
        <java.version>17</java.version>
        <spring-shell.version>3.4.3</spring-shell.version>
        <start-class>com.example.cli.CliApplication</start-class>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.shell</groupId>
                <artifactId>spring-shell-dependencies</artifactId>
                <version>${spring-shell.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.shell</groupId>
            <artifactId>spring-shell-starter</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Key parts:

- `spring-boot-starter-parent` manages Spring Boot dependency versions and default Maven configurations.
- The `spring-shell-dependencies` BOM manages Spring Shell modules within the same release train.
- `spring-shell-starter` brings the modules required for Spring Shell onto the runtime classpath.
- `spring-boot-maven-plugin` packages the executable JAR using the `repackage` goal.
- `start-class` explicitly specifies the startup class if you need to pin the main class. The plugin can also auto-detect the class containing `main` if there is only one suitable candidate.

When inheriting from `spring-boot-starter-parent`, the `repackage` execution is already declared with the ID `repackage`. You only need to add the plugin as shown in the example; do not declare another execution with the default ID, as that may cause the goal to run twice.

### Building the Artifact

On Linux/macOS:

~~~bash
./mvnw clean package
~~~

On Windows:

~~~powershell
.\mvnw.cmd clean package
~~~

If the project does not use Maven Wrapper, run `mvn clean package` after installing the appropriate Maven version. By default, the artifact is located in `target/`, for example:

~~~text
target/build-cli-1.0.0.jar
~~~

When the parent POM is not used, you can still invoke the Spring Boot Maven Plugin, but you must manage the version yourself and declare an execution with the `repackage` goal. Also import the `spring-boot-dependencies` BOM to manage Spring Boot dependencies. Abbreviated example:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
            <version>${spring-boot.version}</version>
            <executions>
                <execution>
                    <goals>
                        <goal>repackage</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

In a configuration without a parent, replace `${spring-boot.version}` with the defined property, aligned with the Boot BOM being imported.

## 5. Packaging with Gradle

The Spring Boot Gradle Plugin provides the `bootJar` task to package an executable JAR. When the Java and Spring Boot plugins are applied, the `assemble` and `build` tasks are configured to run `bootJar`.

Example `build.gradle` using Groovy DSL:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.4.13'
    id 'io.spring.dependency-management' version '1.1.7'
}

group = 'com.example'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

ext {
    set('springShellVersion', '3.4.3')
}

dependencyManagement {
    imports {
        mavenBom "org.springframework.shell:spring-shell-dependencies:${springShellVersion}"
    }
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter'
    implementation 'org.springframework.shell:spring-shell-starter'
}

springBoot {
    mainClass = 'com.example.cli.CliApplication'
}
~~~

In this example, the Spring Boot Gradle Plugin creates `bootJar`; the dependency management plugin imports the Spring Shell BOM so all modules use the same version. If the project already manages dependencies using a Gradle platform or version catalog, integrate the BOM into that mechanism instead of declaring overlapping version sources.

Build the executable JAR:

~~~bash
./gradlew clean bootJar
~~~

On Windows:

~~~powershell
.\gradlew.bat clean bootJar
~~~

The artifact is placed in `build/libs/`, for example `build-cli-1.0.0.jar`. The `build` task also runs `bootJar` via `assemble`, so you can use `./gradlew clean build` when you want to run configured checks as well.

If using Kotlin DSL (`build.gradle.kts`), configure `mainClass` with `mainClass.set("com.example.cli.CliApplication")` inside `springBoot {}` or inside the `bootJar` task.

## 6. How Spring Boot Repackages a JAR

The Spring Boot Maven Plugin and Gradle Plugin create a dedicated executable JAR structure. Typical components include:

~~~text
build-cli-1.0.0.jar
├── META-INF/
│   └── MANIFEST.MF
├── org/springframework/boot/loader/...
└── BOOT-INF/
    ├── classes/
    │   ├── application.properties
    │   └── com/example/cli/...
    ├── lib/
    │   ├── spring-boot-*.jar
    │   ├── spring-shell-*.jar
    │   └── other-dependencies.jar
    └── classpath.idx
~~~

`BOOT-INF/classes` holds the application's classes and resources; `BOOT-INF/lib` holds the nested dependencies. The manifest contains information about the launcher and the application's main class. With the default JAR layout, the Spring Boot Loader launches the application and then loads the nested dependencies.

Two manifest attributes have distinct meanings:

- `Main-Class`: the Spring Boot launcher class.
- `Start-Class`: the application's main class, for example `com.example.cli.CliApplication`.

The Spring Boot Plugin manages these attributes. If the main class is not detected properly, configure `mainClass` in the Spring Boot Plugin or `start-class` when using the parent POM. Do not try to override `Main-Class` with `maven-jar-plugin` as in a standard Java JAR, because `repackage` manages the manifest of the executable archive.

## 7. Running the JAR in Interactive and Non-Interactive Modes

After packaging, verify both usage modes.

### Interactive Mode

The user starts the shell and enters multiple commands within the same session:

~~~bash
java -jar target/build-cli-1.0.0.jar --spring.shell.interactive.enabled=true
~~~

The example above is for Spring Shell 3.4.x, where only `NonInteractiveShellRunner` is enabled by default. In Spring Shell 4.0.x, interactive mode is enabled by default, so you can run `java -jar target/build-cli-1.0.0.jar` to enter the REPL. In interactive mode, the shell displays a prompt and waits for user input. This is well-suited for administration tools or CLIs requiring consecutive operations.

### Non-Interactive Mode

The application runs a single command from process arguments and then exits:

~~~bash
java -jar target/build-cli-1.0.0.jar help
java -jar target/build-cli-1.0.0.jar build info
~~~

The commands above use Spring Shell 3.4.x's non-interactive default. With Spring Shell 4.0.x, interactive mode remains enabled by default even when arguments are passed; set `spring.shell.interactive.enabled=false` to run a command from process arguments:

~~~bash
java -jar target/build-cli-1.0.0.jar --spring.shell.interactive.enabled=false help
java -jar target/build-cli-1.0.0.jar --spring.shell.interactive.enabled=false build info
~~~

If a command takes options, they can be passed right after the command name:

~~~bash
java -jar target/build-cli-1.0.0.jar project list --owner=team-a
~~~

With Spring Shell 4.0.x, add `--spring.shell.interactive.enabled=false` before the command name as in the example above.

### Configuration Differences Between Spring Shell 3.4 and 4.0

Do not copy interactive mode properties between the two major versions without checking the corresponding documentation:

| Spring Shell Line | Default Behavior and Configuration |
|---|---|
| 3.3.x/3.4.x | `NonInteractiveShellRunner` is enabled by default. To enable the REPL, set `spring.shell.interactive.enabled=true`. |
| 4.0.x | Interactive mode is enabled by default, even when command-line arguments are present. To run a command from process arguments, set `spring.shell.interactive.enabled=false`. |

For example, with Spring Shell 3.4.x, add this to `application.properties` to open the REPL:

~~~properties
spring.shell.interactive.enabled=true
~~~

For example, with Spring Shell 4.0.x, use non-interactive mode to execute a command from process arguments:

~~~bash
java -jar build-cli.jar --spring.shell.interactive.enabled=false build info
~~~

This property selects the runner. It is not a business option of a command. When distributing the CLI, clearly document the default mode and how to switch modes in the usage documentation.

## 8. Externalizing Spring Boot Configuration Outside the Executable JAR

An executable JAR should not contain machine-specific or deployment-environment-specific configuration. Package non-sensitive default values, and then allow the target environment to supply external configuration.

Spring Boot automatically searches for `application.properties` or `application.yaml` on the classpath and in several locations outside the JAR, including the current directory, `./config/`, and direct subdirectories of `config/`. External configuration files can override defaults packaged inside the JAR.

Example `application.properties` file located in `src/main/resources`:

~~~properties
spring.application.name=build-cli
app.export.default-format=json
app.export.output-directory=./output
~~~

When distributing, you can place an override file alongside the JAR:

~~~text
distribution/
├── build-cli-1.0.0.jar
└── config/
    └── application.properties
~~~

Example `config/application.properties` on the target machine:

~~~properties
app.export.output-directory=/var/lib/build-cli/output
~~~

When run from the `distribution/` directory, Spring Boot automatically detects the configuration file inside `config/`.

### Environment-Specific Profiles

Put shared values in `application.properties`, and environment-specific values in `application-prod.properties` or `application-dev.properties`. Activate a profile at runtime:

~~~bash
java -jar build-cli.jar --spring.profiles.active=prod build info
~~~

This example uses Spring Shell 3.4.x's non-interactive default. With Spring Shell 4.0.x, add `--spring.shell.interactive.enabled=false` before `--spring.profiles.active=prod`.

Or use an environment variable:

~~~bash
SPRING_PROFILES_ACTIVE=prod java -jar build-cli.jar build info
~~~

If using Spring Shell 4.0.x, add `--spring.shell.interactive.enabled=false` after the JAR name so the command is executed from process arguments.

On PowerShell:

~~~powershell
$env:SPRING_PROFILES_ACTIVE = "prod"
java -jar .\build-cli.jar build info
~~~

In a Spring Shell 4.0.x application, add `--spring.shell.interactive.enabled=false` to the `java -jar` command if you want to run a command from process arguments.

### Configuration Precedence Order

Spring Boot supports configuration from files inside the JAR, external files, environment variables, system properties, and command-line properties. Generally, command-line properties have higher precedence than configuration files and can override packaged values.

Example:

~~~bash
java -jar build-cli.jar \
  --spring.profiles.active=prod \
  --app.export.default-format=csv \
  build info
~~~

This example uses Spring Shell 3.4.x's non-interactive default. With Spring Shell 4.0.x, add `--spring.shell.interactive.enabled=false` right after the JAR name.

If you want to add an external configuration directory while keeping the default search locations, use `spring.config.additional-location`:

~~~bash
java -jar build-cli.jar \
  --spring.config.additional-location=optional:file:./runtime-config/ \
  build info
~~~

With Spring Shell 4.0.x, add `--spring.shell.interactive.enabled=false` right after the JAR name to run the command from process arguments.

`spring.config.location` replaces the default search locations; `spring.config.additional-location` adds new locations. Confusing these two properties can prevent the application from loading configuration files you assumed were still being read.

Do not package passwords, access tokens, private keys, or secrets into `application.properties` inside the JAR. Use environment variables, a secret manager, or properly permissioned files on the target machine.

## 9. Selecting the Main Class and Artifact Name

If the project has multiple classes containing `main(...)`, the plugin may not be able to determine a single startup class. With the Maven parent, declare:

~~~xml
<properties>
    <start-class>com.example.cli.CliApplication</start-class>
</properties>
~~~

If not using the parent, configure `mainClass` in `spring-boot-maven-plugin`:

~~~xml
<configuration>
    <mainClass>com.example.cli.CliApplication</mainClass>
</configuration>
~~~

With Gradle:

~~~groovy
springBoot {
    mainClass = 'com.example.cli.CliApplication'
}
~~~

The artifact name can be set using `finalName` in Maven:

~~~xml
<build>
    <finalName>build-cli</finalName>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
~~~

The executable artifact will then be `target/build-cli.jar`. With Gradle, use `archiveFileName` on the `bootJar` task:

~~~groovy
tasks.named('bootJar') {
    archiveFileName = 'build-cli.jar'
}
~~~

Distribution file names should be stable and clearly versioned. If deployment scripts reference the artifact name, keep the naming convention consistent across releases.

## 10. When You Need Both an Executable JAR and a Dependency JAR

An executable JAR is not a suitable artifact to use as a regular library. Application classes reside under `BOOT-INF/classes`, so another project cannot locate them via the standard JAR classpath mechanism.

If a project needs to publish both a standalone runnable application and a reusable library, generate two artifacts:

- A plain JAR containing the project's classes so other projects can use it as a dependency.
- An executable JAR containing the loader and dependencies to run with `java -jar`.

With Maven, configure a classifier for the `repackage` execution with ID `repackage` when using the Spring Boot parent:

~~~xml
<plugin>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-maven-plugin</artifactId>
    <executions>
        <execution>
            <id>repackage</id>
            <configuration>
                <classifier>exec</classifier>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

The output will include both the plain JAR and the JAR with the `exec` classifier. Only use the `exec` JAR to run the application; use the plain JAR as a dependency.

With Gradle, the `jar` and `bootJar` tasks can produce separate artifacts. By default, the Spring Boot Gradle Plugin uses the `plain` classifier for the plain JAR to distinguish it from the executable JAR. Check the file names in `build/libs/` before uploading or publishing.

If multiple modules need to share code, a better structure is usually to extract the domain or library portion into a separate module and have the CLI application depend on that module.

## 11. Layered JARs and Optimizing Container Packaging

Spring Boot can create layered executable JARs. Layer metadata separates contents such as stable dependencies, the Spring Boot Loader, snapshot dependencies, and application code. When building a Docker image, layers that rarely change can be cached independently; modifying an application class does not necessarily invalidate the cache for the entire dependency layer.

A layered JAR can still be run with `java -jar`; the layer metadata serves image-building tools or layer extraction. If you are only distributing the CLI for users to run directly on their machines, no layer customization is needed for the JAR to work.

Prefer Spring Boot's default configuration first. Only customize layer ordering or contents when a container pipeline has specific requirements and you have measured the caching benefits.

## 12. Choosing a Terminal Provider Suitable for the Target Environment

The Spring Shell starter can bring an appropriate JLine provider into the application. The list of starters/providers varies by version: the Spring Shell 3.4.3 documentation lists Jansi, JNI, and JNA; the Spring Shell 4.0 documentation adds the FFM starter. FFM uses the JDK's Foreign Function and Memory API, requiring JDK 22 or later and native access. Choose the provider based on the Spring Shell version and target environment rather than adding every provider to the same application.

If using FFM, native access must be enabled at runtime:

~~~bash
java --enable-native-access=ALL-UNNAMED -jar build-cli.jar
~~~

Alternatively, you can configure the `Enable-Native-Access: ALL-UNNAMED` manifest attribute at build time according to the Spring Shell guide. Only add this option when the application actually uses a provider requiring native access; do not apply it blindly to every executable JAR.

When distributing across Windows, Linux, and macOS, test on each target operating system. In particular, test IDE integrated terminals, SSH, tmux/screen, and non-TTY environments if the CLI supports those scenarios.

## 13. Verifying the Artifact Before Distribution

Do not merely verify that the build command exits with code `0`. Inspect the JAR file, its contents, manifest, and its ability to run in a clean environment.

### Checking the Generated File

Maven:

~~~bash
ls -lh target/build-cli-1.0.0.jar
~~~

PowerShell:

~~~powershell
Get-Item .\target\build-cli-1.0.0.jar | Select-Object Name, Length
~~~

### Checking the JAR Structure

~~~bash
jar tf target/build-cli-1.0.0.jar
~~~

In the output, look for `BOOT-INF/classes/` and `BOOT-INF/lib/`. If you only see the project's classes and no nested dependencies, you might be looking at a plain JAR instead of an executable JAR.

### Checking the Manifest

You can extract `META-INF/MANIFEST.MF` using `unzip -p`:

~~~bash
unzip -p target/build-cli-1.0.0.jar META-INF/MANIFEST.MF
~~~

Verify that the manifest contains a Spring Boot Loader `Main-Class` and a `Start-Class` pointing to the application's main class. The exact launcher class name depends on the Spring Boot line; inspect the actual value rather than writing a manifest manually based on an older version.

### Running from the Packaged JAR

~~~bash
java -jar target/build-cli-1.0.0.jar help
java -jar target/build-cli-1.0.0.jar build info
~~~

For artifacts using Spring Shell 4.0.x, add `--spring.shell.interactive.enabled=false` before the command so the smoke test runs in non-interactive mode.

Also test interactive mode if the product provides a REPL. Try running from a different working directory to catch accidental dependencies on local project files or the IDE working directory.

### Checking the Runtime and External Configuration

~~~bash
java -version
java -jar target/build-cli-1.0.0.jar \
  --spring.profiles.active=test \
  --app.export.default-format=csv \
  build info
~~~

Ensure the Java runtime on the target machine meets the baseline of Spring Boot and the chosen terminal provider. Verify that external configuration files are loaded, the active profile is right, and commands use the overridden values properly.

## 14. Integrating the Build into a Release Pipeline

A minimal pipeline should perform the following steps:

1. Check out the source code and set up a compatible JDK.
2. Restore dependencies from the Maven/Gradle repository.
3. Run unit tests and integration tests.
4. Run `clean package` with Maven or `clean build`/`bootJar` with Gradle.
5. Verify that the executable JAR exists in the output directory.
6. Run a smoke test using `java -jar` on the newly built artifact.
7. Generate checksums and store the artifact along with its version, commit, or build metadata.
8. Publish the JAR along with instructions for the Java runtime, environment configuration, and launch commands.

Do not accidentally upload the plain JAR after building. Select the artifact by its specific name/classifier and confirm with `jar tf` or a smoke test before publishing.

## 15. Common Packaging Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| `no main manifest attribute` | The JAR was not processed by Spring Boot `repackage`, or you are running the plain JAR | Check the plugin, task, and selected artifact. |
| `Could not find or load main class` | Main class misconfigured or incorrect manifest | Configure `start-class`/`mainClass`, and inspect `Start-Class`. |
| `ClassNotFoundException` when running JAR | Dependency has the wrong scope or was excluded from the archive | Check runtime dependencies and `BOOT-INF/lib` contents. |
| Works in IDE but JAR fails | The IDE uses a different classpath than the packaged artifact | Run a smoke test directly with `java -jar`. |
| Command does not appear | Command bean was not scanned or registration config was not loaded | Check packages, profiles, and the Spring context. |
| JAR enters REPL when script expects a single command | Interaction mode does not match the Spring Shell version | Configure `spring.shell.interactive.enabled` according to the major version. |
| External config file is not read | Used `spring.config.location` instead of `additional-location`, or run from a different directory | Check the working directory and config search locations. |
| JLine native access error | Selected the FFM provider without a compatible JDK or JVM option | Use an appropriate provider or enable native access with the required JDK. |
| Other projects cannot use classes in the executable JAR | Using the executable archive as a library dependency | Publish a separate plain JAR or extract a library module. |

## 16. Checklist for Creating an Executable JAR

- [ ] Spring Boot and Spring Shell belong to a compatible version pair.
- [ ] Build and runtime JDKs meet the requirements of Boot and the terminal provider.
- [ ] The main class bootstraps with `SpringApplication.run(...)`.
- [ ] Commands and services are within the component scan scope.
- [ ] The Spring Shell dependency BOM is managed consistently.
- [ ] Maven `spring-boot-maven-plugin` or Gradle `bootJar` is configured.
- [ ] The generated artifact is an executable JAR, not a plain JAR.
- [ ] The manifest contains the appropriate launcher and `Start-Class`.
- [ ] `java -jar ... help` and business commands execute properly.
- [ ] Interactive/non-interactive mode is configured appropriately for the Spring Shell line.
- [ ] Environment-specific configuration is externalized outside the JAR when needed.
- [ ] No secrets or target-machine-specific credentials are packaged inside.
- [ ] The artifact has been smoke-tested on a clean JRE and target OS.
- [ ] The release pipeline selects the right JAR file and records checksums/version metadata.

## Conclusion

To distribute Spring Shell as an executable JAR, align the Spring Boot and Spring Shell versions first, then use the Spring Boot Maven Plugin with the `repackage` goal or the Gradle `bootJar` task. The plugin packages classes, resources, dependencies, and the manifest so the JAR can run via `java -jar`. Specify the main class explicitly when needed, distinguish between interactive and non-interactive modes according to the Spring Shell major version, externalize environment-specific configuration outside the JAR, and test the artifact directly before releasing.

## References

- [Spring Shell – Spring Boot Compatibility](https://github.com/spring-projects/spring-shell/wiki/Spring-Boot-compatibility)
- [Spring Shell 4.0.4 – Building](https://docs.spring.io/spring-shell/reference/building.html)
- [Spring Shell 4.0.4 – Execution](https://docs.spring.io/spring-shell/reference/execution.html)
- [Spring Shell 4.0 – Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Spring Shell 3.4 – Getting Started](https://docs.spring.io/spring-shell/reference/3.4/getting-started.html)
- [Spring Boot 3.4 – System Requirements](https://docs.spring.io/spring-boot/3.4/system-requirements.html)
- [Spring Boot 4.0 – System Requirements](https://docs.spring.io/spring-boot/4.0/system-requirements.html)
- [Spring Boot 4.0 – Packaging Executable Archives](https://docs.spring.io/spring-boot/4.0/maven-plugin/packaging.html)
- [Spring Boot 4.0 – Using the Maven Plugin](https://docs.spring.io/spring-boot/4.0/maven-plugin/using.html)
- [Spring Boot 4.2 – Gradle Packaging](https://docs.spring.io/spring-boot/gradle-plugin/packaging.html)
- [Spring Boot 3.4 – Externalized Configuration](https://docs.spring.io/spring-boot/3.4/reference/features/external-config.html)
- [Spring Shell 3.4.3 – Building](https://docs.spring.io/spring-shell/reference/3.4/building.html)
- [Spring Shell 3.4.3 – Execution](https://docs.spring.io/spring-shell/reference/3.4/execution.html)
- [Spring Boot 3.4 – Packaging Executable Archives](https://docs.spring.io/spring-boot/3.4/maven-plugin/packaging.html)
- [Spring Boot 3.4 – Using the Maven Plugin](https://docs.spring.io/spring-boot/3.4/maven-plugin/using.html)
- [Spring Boot 3.4 – Gradle Packaging](https://docs.spring.io/spring-boot/3.4/gradle-plugin/packaging.html)
