# GraalVM Native Image and Limitations of the Target Spring Shell Line

GraalVM Native Image lets you package a Spring Shell application into a standalone executable without needing a JVM installed on the target machine. Native executables typically start fast and may use less memory than JVM-based applications. In return, compilation relies on static analysis and Spring Ahead-of-Time (AOT) processing, which restricts certain dynamic class loading, bean creation, and runtime resource access capabilities.

This lesson belongs to the **Packaging and Distribution** chapter. It focuses on how Spring Shell uses AOT and GraalVM hints, the differences between documented support in the 3.3.x line and recorded compatibility in the 4.x line, enabling Native Build Tools, adding runtime hints, and testing executables on target platforms.

After this lesson, you will be able to:

- Explain the differences between a JAR running on the JVM and a GraalVM Native Image.
- Describe the roles of Spring AOT, reachability analysis, and runtime hints.
- Assess native image support signals by Spring Shell version.
- Configure the GraalVM Reachability Metadata Repository for Gradle or Maven.
- Add hints for reflection, resources, serialization, and proxies when necessary.
- Recognize the limitations of the closed-world assumption, fixed classpath, and build-time bean configuration.
- Verify JLine/terminal providers and the target OS's native toolchain.
- Establish a verification workflow across JVM, AOT, and native executables before releasing.

## JAR on the JVM vs. Native Executable

With standard JVM packaging, the application is compiled into bytecode inside a JAR. At launch, the JVM loads classes, creates the Spring `ApplicationContext`, processes configuration, and executes the program.

With GraalVM Native Image, `native-image` analyzes application entry points and reachable execution paths, then compiles the required code and resources into a platform-specific executable.

| Characteristic | JAR on JVM | GraalVM Native Image |
| --- | --- | --- |
| Artifact | JAR plus compatible JVM | Executable per target OS/architecture |
| Startup | JVM initializes then loads application | Directly launches executable |
| Code analysis | Many decisions deferred to runtime | Reachability analyzed at build time |
| Classpath | Configurable when running JVM | Fixed inside the executable |
| Dynamic reflection/resources | JVM accesses via classpath and standard reflection | Must be statically discovered or declared via hints |
| Spring bean graph | Can depend on runtime config and conditions | Prepared by AOT at build time |
| Build cost | Usually lower | Higher; native compilation can be time- and resource-intensive |

Native Image fits well when startup time, memory footprint, or standalone executable distribution is a primary requirement. A JAR on the JVM remains a better fit when the application relies heavily on dynamic plugins, runtime classpath changes, or short build times.

## Support Level by Spring Shell Line

Do not lump all Spring Shell versions into one blanket conclusion. Documentation and compatibility signals vary across lines.

| Line | Evidence of Native Image Support | Appropriate Interpretation |
| --- | --- | --- |
| Spring Shell 3.3.4 | The 3.3.4 Building page includes a Native Support section describing Spring Boot/Framework AOT, Spring Shell's GraalVM configuration, and the Reachability Metadata Repository. | Native compilation instructions exist. You must verify all application dependencies and artifacts yourself on target platforms. |
| Spring Shell 4.0.2 and later | The GraalVM Libraries and Frameworks table lists `spring-shell-core` and `spring-shell-core-autoconfigure` starting from 4.0.2 with a `★` rating. | Community-tested signal via the Reachability Metadata Repository; this does not guarantee every dependency combination works. |
| Spring Shell 4.0.4 | Stable release dated 2026-11-19; 4.0.x Building docs describe Native Support and enabling the metadata repository. | Use the project's latest compatible patch release while still building and testing your own application. |

GraalVM's `★` symbol indicates a library is continuously tested by the community in the Reachability Metadata Repository or an equivalent community project. This differs from `★★`, which indicates continuous testing performed directly by maintainers. The compatibility table currently lists two Spring Shell artifacts starting at 4.0.2; 3.3.x artifacts do not appear in that entry. This does not prove 3.3.x cannot compile natively, as 3.3.4 docs provide dedicated guidance. It indicates that community verification signals in the current table are clearer for 4.0.2+.

If a project is on Spring Shell 3.3.x, keep Spring Boot 3.x and its matching dependency management, enable native builds according to that line's documentation, and test thoroughly. Never upgrade Spring Shell or Spring Boot solely for native image support without evaluating API and dependency compatibility across the application.

### Key Native Image Milestones in the 4.0.x Line

Spring Shell 4.x release notes document several native image issues fixed across patch releases:

| Version | Release Note Entry | Implication When Choosing a Version |
| --- | --- | --- |
| 4.0.1 | Migration guide explicitly notes GraalVM did not yet support annotated commands. | Do not use 4.0.1 as a baseline for native apps relying on command annotations. |
| 4.0.2 | Fixed annotated commands not being registered in GraalVM native binaries (`#1229`). | First milestone fixing command annotations; still verify the command registry inside the binary. |
| 4.0.3 | Fixed missing runtime hints for JLine `stg` resources during native compilation (`#1358`). | Addresses a set of terminal resources; still verify your app's actual provider and resources. |
| 4.0.4 | Released 2026-11-19, updating Spring Framework, Spring Boot, JLine, and bug fixes. | Prefer the latest compatible patch; verify the dependency tree and run native smoke tests after upgrading. |

These milestones show that native image status can evolve across patch releases. A successful build on 4.0.2 does not replace re-testing after upgrading JLine, Spring Boot, or Spring Shell. When commands fail to appear or resources are missing in the executable, check release notes before adding custom reflection/resource hints that duplicate framework fixes.

## Spring AOT and GraalVM Hints

Spring Boot and Spring Framework handle most of the AOT heavy lifting. Spring Shell adds GraalVM configuration for its own framework components. Third-party libraries may require extra metadata.

General workflow:

```mermaid
flowchart TD
    A[Source code and dependencies] --> B[Spring AOT prepares ApplicationContext]
    B --> C[Generate sources, bytecode, and runtime hints]
    C --> D[GraalVM reachability analysis]
    D --> E{Metadata sufficient?}
    E -->|Yes| F[Native compilation]
    E -->|No| G[Add metadata or RuntimeHints]
    G --> D
    F --> H[Executable per OS and architecture]
    H --> I[Smoke test on target platform]
```

Spring AOT analyzes bean definitions at build time and generates context initialization code. GraalVM uses reachability information to prune unreachable elements and retain required ones. Hints can describe:

- Reflection: classes, constructors, methods, or fields accessed via reflection.
- Resources: classpath files that must be packaged and read at runtime.
- Serialization: types requiring serialization/deserialization mechanisms that rely on reflection.
- Proxy: JDK proxies or dynamic proxies that must be generated before the native executable runs.
- JNI: components invoking native interfaces.

Spring AOT automatically generates many hints for framework-recognized patterns. Spring Shell also ships its own GraalVM configuration. Only add custom hints when build logs or runtime testing reveal missing metadata.

## Closed-World Assumption and Limitations to Understand

Native Image operates under a closed-world assumption: required classes, resources, and behaviors must be known during the build. Spring AOT also prepares the bean graph at build time. This creates several practical constraints.

### Bean Graph Is Fixed at Build Time

Application beans cannot dynamically reshape themselves arbitrarily based on the runtime environment. Profiles and bean creation conditions are evaluated during AOT processing. For example, `@Profile`, `@ConditionalOnProperty`, or `.enabled` properties affecting bean registration must be set appropriately at build time.

If a command is only registered when the `production` profile is active, a native executable built under that profile's AOT configuration will contain that corresponding bean graph. Do not expect activating another profile at runtime to rebuild a new bean graph as in a standard JVM application.

Clearly define the build environment, AOT profiles, and configuration embedded in the executable. If a value needs to change at runtime, design existing beans to read runtime configuration values instead of relying on creating or removing beans after the native image is built.

### Fixed Classpath

A native executable cannot load arbitrary extra JARs onto the classpath after building. Plugin features that scan a plugin directory and dynamically load classes via `URLClassLoader` or class names from runtime configuration do not fit this assumption.

With Spring Shell, register commands, converters, completion providers, and required components in the application context at AOT time. If the application supports plugins, consider compiling extensions into the executable or keeping a JVM distribution for builds that require dynamic plugins.

### Reflection and Resources Must Be Known

GraalVM cannot automatically discover every reflection call, resource scan, serialization type, or proxy used at runtime. An application can compile cleanly yet fail when a user runs a command hitting an untested branch.

Cases to watch out for:

- Reading templates or banners using resource names constructed from runtime strings.
- Loading classes via `Class.forName(...)` or reflection based on YAML names.
- Serializing/deserializing types that Spring AOT cannot infer from call paths.
- Creating JDK proxies or dynamic proxies for interfaces determined at runtime.
- Using third-party libraries with custom introspection or service discovery mechanisms.

Do not open reflection for an entire package just to silence build errors. Declare the exact classes, members, resources, and proxies needed; overly broad hints bloat the executable and mask poorly designed dynamic dependencies.

### Runtime-Varying Resources and Configuration

Resources residing outside the executable can still be read from the filesystem if the application explicitly uses filesystem paths. Limitations primarily apply to classpath resources and items packaged inside the native image.

Distinguish two cases:

- `Files.readString(Path.of("./config/app.yml"))`: reads an external file via the filesystem; path and permissions still require runtime checks.
- `ClassPathResource("templates/report.txt")`: reads a classpath resource; the resource must be included in the native image via hints if AOT does not detect it automatically.

Do not assume files placed alongside the executable automatically become classpath resources.

## Where Does Spring Shell Provide Native Support?

Spring Shell's Building documentation describes three collaborating parts:

1. Spring Framework and Spring Boot provide the AOT engine.
2. Spring Shell provides GraalVM configuration/hints for the framework.
3. The GraalVM Reachability Metadata Repository supplies missing metadata for third-party libraries.

Thus, a simple Spring Shell command may compile natively with minimal custom configuration, while an application integrating multiple libraries still needs reachability metadata verification. Having Spring Shell hints does not guarantee every dependency used by your commands is native-compatible.

GraalVM also currently lists several JLine modules such as `jline`, `jline-reader`, `jline-terminal`, `jline-terminal-jna`, and `jline-terminal-jni` in its community-tested table. This is a helpful signal for terminal support, yet the application still needs verification of the actual selected provider, available native libraries, and terminal behavior on the target OS.

## Preparing the Build Environment

To compile natively, the build machine requires a GraalVM distribution with Native Image and the OS native toolchain. `JAVA_HOME` must point to a JDK/GraalVM compatible with the project's Spring Boot and Native Build Tools versions.

Check the environment:

```bash
java -version
native-image --version
```

Native Image requires a compiler/linker and system libraries:

| Build Platform | Prerequisites |
| --- | --- |
| Linux | GCC, C library headers, `glibc-devel`, `zlib-devel`; some distros require `libstdc++-static`. |
| macOS | Xcode Command Line Tools. |
| Windows | Visual Studio Build Tools or Visual Studio, MSVC, and compatible Windows SDK. |

Native builds generally consume much more CPU, RAM, and time than JAR builds. Use adequately provisioned CI runners and appropriate dependency caching. The generated executable targets the build environment's OS/architecture; if releasing for Linux x64, Windows x64, and macOS ARM64, build and test artifacts on each corresponding target.

## Configuring Gradle Native Build Tools

Add the GraalVM Native Build Tools plugin with a version compatible with your Spring Boot and Gradle versions. Do not blindly copy old plugin versions from examples for older Spring Shell lines.

```groovy
plugins {
    id 'org.springframework.boot' version '<spring-boot-version>'
    id 'org.graalvm.buildtools.native' version '<native-build-tools-version>'
}

graalvmNative {
    metadataRepository {
        enabled = true
    }
}
```

`metadataRepository.enabled = true` allows Native Build Tools to fetch reachability metadata for third-party libraries. Once GraalVM/`JAVA_HOME` and the toolchain are configured, run:

```bash
./gradlew nativeCompile
```

The executable is usually placed under `build/native/nativeCompile/`. Verify the path and artifact name according to your build configuration.

## Configuring Maven Native Build Tools

If the project uses `spring-boot-starter-parent`, Spring Boot provides a `native` profile connecting the AOT process and Native Build Tools. The application module must declare the Spring Boot Maven Plugin and GraalVM Native Maven Plugin.

Example configuring the metadata repository on the plugin:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
        <plugin>
            <groupId>org.graalvm.buildtools</groupId>
            <artifactId>native-maven-plugin</artifactId>
            <configuration>
                <metadataRepository>
                    <enabled>true</enabled>
                </metadataRepository>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Keep plugin versions aligned with the Spring Boot parent's dependency management or a verified compatible configuration. Then run:

```bash
./mvnw -Pnative native:compile
```

In multi-module Maven builds, apply the `native` profile to the module containing the Spring Boot application and declare the plugins in that module. Not every library module in the reactor needs to produce a native executable.

## Adding RuntimeHints When Libraries Need Custom Metadata

If the application itself uses reflection or loads classpath resources by dynamic names, register hints using `RuntimeHintsRegistrar`.

```java
import org.springframework.aot.hint.RuntimeHints;
import org.springframework.aot.hint.RuntimeHintsRegistrar;

record Report(String id, String status) {
}

interface ReportFormatter {
    String format(Report report);
}

class CliRuntimeHints implements RuntimeHintsRegistrar {

    @Override
    public void registerHints(RuntimeHints hints, ClassLoader classLoader) {
        hints.resources().registerPattern("templates/*.txt");
        hints.proxies().registerJdkProxy(ReportFormatter.class);
    }
}
```

Enable the registrar via `@ImportRuntimeHints` on a configuration class:

```java
import org.springframework.aot.hint.annotation.ImportRuntimeHints;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@ImportRuntimeHints(CliRuntimeHints.class)
public class NativeImageConfiguration {
}
```

The example above illustrates resource and JDK proxy hints. Only register proxies if the application creates proxies in ways AOT cannot infer. If reflection is required for a specific method, register that method with `hints.reflection().registerMethod(...)` and the appropriate `ExecutableMode`.

For types requiring reflection binding, Spring provides `@RegisterReflectionForBinding` where appropriate. If a third-party library already supplies reachability metadata, prefer that metadata over writing duplicate hints.

### Testing Custom Hints

Do not wait until native compilation fails to discover a registrar is missing a resource. Spring provides `RuntimeHintsPredicates` to test hints via unit tests:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.aot.hint.RuntimeHints;
import org.springframework.aot.hint.predicate.RuntimeHintsPredicates;

class CliRuntimeHintsTests {

    @Test
    void registersTemplateResources() {
        RuntimeHints hints = new RuntimeHints();
        new CliRuntimeHints().registerHints(hints, getClass().getClassLoader());

        assertThat(RuntimeHintsPredicates.resource()
            .forResource("templates/report.txt"))
            .accepts(hints);
    }
}
```

The test path must match the registered pattern. This test verifies that metadata is generated; it does not replace running the executable to verify the actual resource exists in the image and reads properly.

## Using the Tracing Agent When Hints Are Missing

The GraalVM tracing agent can record reflection, resources, or proxies used while running the application on the JVM. You can run representative commands or tests to gather data, then review the generated metadata.

Never copy all hints generated from a test suite verbatim into production. Test infrastructure often touches classes and resources unnecessary at runtime. Filter, review, and retain only the metadata required for the application's execution paths.

Workflow for resolving metadata errors:

1. Read the `native-image` error to identify the missing class, member, resource, or proxy.
2. Confirm that code branch actually needs to run in the executable.
3. Check whether the library already provides reachability metadata.
4. If missing, add precise `RuntimeHints` or metadata configuration.
5. Write tests for the custom hints.
6. Rebuild and run a command exercising the affected branch.

## Terminal Providers and JLine Limitations

Spring Shell uses JLine to interact with terminals. Spring Shell starters allow choosing providers such as Jansi, JNI, or JNA; newer lines also include the FFM provider. The terminal provider and GraalVM Native Image are related integration layers, not identical ones.

When packaging natively:

- Choose a provider suited to the target OS/architecture.
- Check bundled native libraries and JLine reachability metadata.
- Test both interactive terminals and piped stdin/stdout in scripts.
- Verify ANSI colors, Unicode, resizing, password prompts, and keyboard navigation.
- Verify behavior without a TTY; never let commands open interactive prompts automatically in CI.

Spring Shell 4.0.3 documentation notes that the FFM terminal provider has been supported since 3.4.x and requires JDK 22 or later. This is a JDK requirement for the FFM provider; do not confuse it with every native image requiring `--enable-native-access=ALL-UNNAMED`. If choosing FFM, follow the exact JDK/provider requirements for your version and test separately on the target platform.

## Testing the Native Executable

Do not migrate the entire test suite to native image. Spring Boot recommends continuing to run most unit and integration tests on the JVM to keep feedback loops fast, then focusing native testing on AOT and GraalVM differences.

A practical workflow has four layers:

1. **JVM tests:** verify business logic, parsers, commands, services, and Spring context.
2. **AOT processing:** run `process-aot` or a native build to confirm the application context can be processed at build time.
3. **Native executable smoke tests:** run the binary, `help`, a successful command, a failing command, and a command reading/writing files.
4. **Target-platform tests:** run on the actual target OS/architecture, with a terminal and in non-interactive environments.

Example executable checks:

```bash
./deployment-cli --help
./deployment-cli deploy status --environment staging
./deployment-cli report export --format csv --output ./report.csv
```

In CI, verify:

- The executable starts and terminates within timeout.
- Success and failure exit codes match the convention.
- `stdout` and `stderr` serve their intended roles.
- Resources inside the executable are read properly.
- External files open according to working directory and permissions.
- Prompts do not hang jobs when `stdin` is not a TTY.
- Commands needing a terminal work properly in real terminals or emulators.
- Profiles/build-time conditions match the distributed artifact.

If possible, add a step running the AOT-processed application on the JVM. This catches certain AOT issues before spending time on native compilation. Native executable smoke tests remain mandatory if you actually ship the binary.

## Choosing JVM or Native Image for a CLI

| Application Characteristic | Recommendation |
| --- | --- |
| Few commands, stable services, fast startup is critical | Evaluate Native Image. |
| Commands load new plugins/JARs at runtime | Prefer JVM or redesign the plugin architecture. |
| Profile configuration alters the bean graph per runtime environment | Use JVM or build separate native artifacts per AOT configuration. |
| Relies on libraries lacking reachability metadata | Verify whether hints can be added; if cost is high, stay on JVM. |
| Distributed across multiple OS/architectures | Build separate pipelines and test each artifact. |
| Needs short build times with rapidly changing dev environments | A JAR on the JVM is usually simpler. |

Do not pick Native Image solely because the executable looks small or starts fast in a single ad-hoc measurement. Measure startup, memory, artifact size, build duration, and hint maintenance cost using workloads close to real users.

## Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Native build reports missing reflection metadata | Reflection call was not statically analyzed. | Check reachability metadata; add precise `RuntimeHints` if needed. |
| Build succeeds yet command fails at runtime | Code branch or resource was omitted from the image. | Run native smoke tests for every critical command and resource. |
| Command or bean disappears in another environment | Bean graph was fixed by profiles/conditions during AOT. | Build separate artifacts per AOT config or design a stable bean graph. |
| Plugin fails to load in native executable | Fixed classpath; arbitrary JARs cannot be added post-build. | Compile plugins at build time or stick to JVM distribution. |
| Template file not found | Classpath resource was not registered. | Add a resource hint and test with `RuntimeHintsPredicates`. |
| Native build cannot find compiler/linker | Missing OS native toolchain. | Install GCC/glibc/zlib, Xcode, or MSVC/Windows SDK as required. |
| Binary runs on build host but fails elsewhere | Different OS, architecture, libc, or native libraries. | Build and test on target platforms; package required system dependencies. |
| Terminal renders poorly or loses colors | JLine/native library provider mismatches environment. | Select provider explicitly and test both interactive and non-interactive modes. |
| Build has metadata errors even for supported libraries | Dependency version or metadata repository mismatch. | Inspect dependency tree, BOM, and ensure metadata repository is enabled. |
| Native build takes too long | Native compilation is resource-heavy and may rebuild the whole image. | Separate JVM unit tests from native jobs; cache dependencies and build natively only in appropriate pipelines. |
| Runtime property cannot swap beans | AOT already evaluated conditions at build time. | Pass values as runtime configuration to existing beans or build per-profile artifacts. |

## Pre-Release Checklist

- [ ] Spring Shell, Spring Boot, and GraalVM Native Build Tools versions are clearly defined.
- [ ] Checked native support documentation for the exact Spring Shell line.
- [ ] For 3.3.x, tested the native executable directly rather than inferring compatibility from general docs.
- [ ] For 4.0.2+, understood the `community-tested` status in the GraalVM compatibility table.
- [ ] Spring AOT succeeds with intended build profiles and conditions.
- [ ] Reachability Metadata Repository is enabled.
- [ ] Custom `RuntimeHints` declare only genuinely required reflection/resources/proxies.
- [ ] `RuntimeHints` have unit tests.
- [ ] No reliance on adding JARs or dynamically creating beans post-build.
- [ ] JLine terminal provider matches the target OS/architecture.
- [ ] Native toolchain and `JAVA_HOME` are configured in the build environment.
- [ ] Dedicated executables exist for each supported target OS/architecture.
- [ ] Native smoke tests verify help, successful commands, failing commands, and exit codes.
- [ ] Tested `stdin`/`stdout` pipes, TTY, Unicode, resources, and file access.
- [ ] CI keeps most tests on the JVM and runs native tests for representative scenarios.

## Key Takeaways

Spring Shell native images build upon Spring Boot/Framework AOT and GraalVM reachability analysis. Spring Shell 3.3.4 provides a Native Support guide, while GraalVM's table currently records `spring-shell-core` and `spring-shell-core-autoconfigure` starting from 4.0.2 as community-tested. Native executables follow a closed-world model: classpath and bean graphs are fixed at build time; dynamic reflection, resources, serialization, and proxies require hints when AOT cannot infer them. Enable the Reachability Metadata Repository, add `RuntimeHints` only when genuinely needed, and test executables on every target platform. If the application requires dynamic plugins or classpaths, a JAR on the JVM may be the better distribution format.

## References

- [Spring Shell 3.3.4 — Building / Native Support](https://docs.spring.io/spring-shell/reference/3.3/building.html): native support guide for the 3.3.x line, AOT, and Reachability Metadata Repository.
- [Spring Shell 4.0.3 — Building / Native Support](https://docs.spring.io/spring-shell/reference/building.html): native support, Gradle/Maven Native Build Tools, and terminal providers.
- [Spring Shell — Releases](https://github.com/spring-projects/spring-shell/releases): GraalVM native image fix history for annotated commands and JLine resources from 4.0.1 to 4.0.4.
- [Spring Shell 4.0.4 — Release announcement](https://spring.io/blog/2026/11/19/spring-shell-4-0-4-available-now/): release date and upgrade details for patch 4.0.4.
- [GraalVM — Libraries and Frameworks Ready for Native Image](https://www.graalvm.org/native-image/libraries-and-frameworks/): testing status of Spring Shell core, auto-configuration, and JLine dependencies.
- [Spring Boot — Introducing GraalVM Native Images](https://docs.spring.io/spring-boot/reference/packaging/native-image/introducing-graalvm-native-images.html): static analysis, closed-world model, fixed classpath, and AOT limitations.
- [Spring Boot Maven Plugin — Ahead-of-Time Processing](https://docs.spring.io/spring-boot/maven-plugin/aot.html): `process-aot`, native profile, and metadata repository.
- [Spring Boot — Advanced Native Image Topics](https://docs.spring.io/spring-boot/reference/packaging/native-image/advanced-topics.html): tracing agent, `RuntimeHintsRegistrar`, custom hints, and hint testing.
- [Spring Boot — Testing GraalVM Native Images](https://docs.spring.io/spring-boot/how-to/native-image/testing-native-applications.html): testing strategy across JVM, AOT, and native executables.
- [GraalVM — Native Image Prerequisites](https://www.graalvm.org/dev/reference-manual/native-image/): required toolchains on Linux, macOS, and Windows.
