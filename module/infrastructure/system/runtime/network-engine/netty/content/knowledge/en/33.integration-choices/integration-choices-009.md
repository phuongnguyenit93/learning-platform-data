# Managing Version Conflicts and Aligning Netty Modules

Netty is split into multiple Maven/Gradle artifacts. An application may directly use `netty-transport`, `netty-codec-http`, and `netty-handler`, while also pulling in additional Netty artifacts through frameworks or internal libraries. When different dependency branches request different versions, the build tool must pick which version lands on the classpath. If that choice is incompatible with compiled code or the remaining modules, the application can compile cleanly yet fail at startup or while handling requests.

Netty version management must therefore be applied across the entire dependency graph of each application. The goal is to pick one tested release, apply it consistently across all Netty artifacts in the same line, understand which transitive dependencies pull them in, and verify the actual runtime classpath.

## Learning Objectives

After this lesson, you will be able to:

- Explain why a Netty application can pull multiple versions from transitive dependencies.
- Use the Netty BOM or dependency constraints to align artifacts in Maven and Gradle.
- Organize shared version configuration for multi-module projects.
- Analyze dependency trees, resolve conflicts, and avoid arbitrary dependency exclusions.
- Check native transports, runtime classpaths, and common linkage errors.

## 1. Why Must Netty Modules Be Aligned?

Netty is a modular networking suite. Common artifacts include:

| Artifact | General Role |
|---|---|
| `netty-common` | Shared types, utilities, and foundational components |
| `netty-buffer` | `ByteBuf`, allocators, and buffer memory management |
| `netty-transport` | `Channel`, `EventLoop`, bootstrap, and transport abstractions |
| `netty-resolver` | Address and domain-name resolution APIs |
| `netty-codec` | Encoder, decoder, and codec abstractions |
| `netty-handler` | Pipeline handlers and processing components |
| `netty-codec-http` | Codecs for HTTP and related protocols |
| `netty-resolver-dns` | DNS resolution via Netty |
| `netty-transport-native-epoll` | Native transport based on epoll for Linux |
| `netty-transport-native-kqueue` | Native transport based on kqueue for macOS/BSD |

This list covers only representative modules; an application declares only the parts serving its needs. Modules depend on one another. For instance, codecs require transport and buffer abstractions; handlers may use codecs and transports. Picking separate versions per artifact can produce a combination Netty never released or tested as a cohesive whole.

Suppose a dependency graph has these branches:

```text
gateway-service
├── netty-codec-http: 4.1.a
├── internal-client
│   └── netty-handler: 4.1.b
└── third-party-sdk
    └── netty-transport: 4.1.c
```

Each library may have been built and tested against a different Netty version. Maven or Gradle resolves those requests according to the build tool's rules. The outcome may assign one version per module, yet that choice does not guarantee all APIs each dependency compiled against remain mutually compatible.

Common symptoms include:

- `NoSuchMethodError`: compiled code invokes a method absent in the class loaded at runtime.
- `NoClassDefFoundError` or `ClassNotFoundException`: a required class is missing from the classpath or failed to initialize due to a prior error.
- `AbstractMethodError`: code calls a method that the loaded implementation does not provide per the caller's expected contract.
- `LinkageError`: the JVM detects an incompatibility when linking classes or methods.
- `UnsatisfiedLinkError`: a native library fails to load, targets the wrong platform, or lacks required symbols.

Not every occurrence of these errors is caused by a Netty version conflict. However, when they surface after adding an SDK, upgrading a framework, or changing dependencies, inspecting Netty artifacts on the classpath is a primary diagnostic step.

## 2. Understanding How Build Tools Pick Versions

### Maven

Maven uses dependency mediation to pick a version when the same artifact appears across multiple branches. The nearest-definition rule in the dependency tree normally wins; at equal depth, declaration order can determine the outcome. `dependencyManagement` lets a project enforce managed versions across both direct and transitive dependencies within project scope.

This means inspecting only the versions declared in one module is insufficient. A library might not declare Netty directly yet still bring `netty-handler` or `netty-transport` into the application transitively.

### Gradle

By default, Gradle resolves version conflicts by selecting the highest compatible version among collected requests. Outcomes are still shaped by constraints, rich versions, platforms, resolution rules, and dependency metadata. Therefore, "highest version" does not automatically equal a tested, compatible combination of Netty modules.

Gradle version catalogs centralize dependency coordinates and versions, but merely declaring aliases in a catalog does not align every transitive dependency. To manage an entire release group together, use a platform or constraints.

### What Does a BOM Solve?

A BOM (Bill of Materials) is a POM describing dependency versions managed as a cohesive set. Netty publishes the `io.netty:netty-bom` artifact. Importing the BOM allows a project to use one unified release across Netty artifacts without repeating versions on each dependency.

A BOM aligns version decisions in the build's dependency graph. It does not fix an application loading two Netty versions from isolated classloaders, does not supply OS-specific native binaries by itself, and does not guarantee a chosen Netty version suits every framework. Those must still be verified separately.

## 3. Aligning Netty in Maven

### 3.1. Declaring One Version in the Root POM

In multi-module projects, place the version property and import the Netty BOM in the parent POM or shared dependency-management POM:

```xml
<properties>
    <!-- Choose a release tested and approved by the project. -->
    <netty.version>4.1.118.Final</netty.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.netty</groupId>
            <artifactId>netty-bom</artifactId>
            <version>${netty.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

The version in this example illustrates syntax only. In real projects, choose a supported release compatible with your Java runtime, frameworks, and integrated libraries. Never copy an illustrative version blindly without checking current upgrade policies.

Child modules declare dependencies without repeating versions:

```xml
<dependencies>
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-transport</artifactId>
    </dependency>
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-codec-http</artifactId>
    </dependency>
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-handler</artifactId>
    </dependency>
</dependencies>
```

Maven inherits managed versions from the BOM. When adding a new Netty module, verify whether the BOM for your release manages that artifact. If an artifact is not managed by the BOM, set its version explicitly and examine why it sits outside the standard set.

### 3.2. Placing the BOM at the Right Level

In multi-module Maven builds, shared configuration should live in a parent POM inherited by application modules. This ensures modules like `gateway`, `tcp-client`, and `admin-api` share the same version policy.

```text
platform-parent
├── dependencyManagement
│   └── io.netty:netty-bom
├── gateway-service
│   ├── netty-codec-http
│   └── internal-client
├── tcp-client
│   └── netty-transport
└── admin-api
    └── transitive dependencies from framework
```

Let the parent manage versions while child modules declare only the artifacts they actually use. Avoid overriding different Netty versions in individual child POMs, which fragments policy and makes upgrades hard to audit.

A note when publishing reusable libraries: `dependencyManagement` in an internal parent POM does not automatically govern dependency resolution in external applications consuming your library. The final application should still own alignment decisions or consume a published BOM/platform. Reusable libraries should declare clean dependency metadata so consumers can resolve the graph deterministically.

### 3.3. Managing Native Transports

Native transports add dependencies on OS and CPU architecture. For example, an application may use epoll on Linux or kqueue on macOS/BSD. Native artifacts and classifiers must match the deployment environment.

A Maven dependency example for Linux x86-64 can be declared as follows; the version is inherited from the BOM if that artifact/classifier is BOM-managed:

```xml
<dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-transport-native-epoll</artifactId>
    <classifier>linux-x86_64</classifier>
    <scope>runtime</scope>
</dependency>
```

Classifiers and native packaging can change across releases. Check the metadata of the exact Netty version you use and configure build/deploy profiles per target environment. Never bundle Linux binaries into images running macOS or Windows. If supporting multiple platforms, test each profile separately or provide tailored runtime packaging.

Provide an NIO fallback if the application must run in environments lacking native transport support. Test and log the fallback clearly so operators know which transport is active.

## 4. Aligning Netty in Gradle

### 4.1. Using Netty's Platform

Declare a version property in shared build configuration, then import the Netty BOM via `platform`:

```kotlin
val nettyVersion = "4.1.118.Final"

dependencies {
    implementation(platform("io.netty:netty-bom:$nettyVersion"))

    implementation("io.netty:netty-transport")
    implementation("io.netty:netty-codec-http")
    implementation("io.netty:netty-handler")
}
```

This is an illustrative example; substitute a release vetted by your project. In multi-project builds, put the version and platform in a convention plugin or shared build script so all subprojects apply the same policy.

`platform(...)` adds constraints from the BOM into dependency resolution. When stricter enforcement is needed, Gradle offers `enforcedPlatform(...)`; however, this can force downgrades on other dependencies in a consuming application's graph. Only use it when intentionally accepting that behavior, and exercise special caution when publishing libraries consumed by downstream projects.

### 4.2. Using Constraints When Fine-Grained Control Is Needed

If a project has a reason to govern a specific artifact, declare a constraint:

```kotlin
dependencies {
    constraints {
        implementation("io.netty:netty-handler") {
            version {
                strictly(nettyVersion)
            }
            because("Keep netty-handler on the same tested release as other Netty modules")
        }
    }
}
```

Constraints do not replace understanding the dependency graph. If other Netty artifacts still resolve from a different release, broaden management or use the BOM to align the whole group. Avoid adding scattered constraints when the BOM already describes the intended version set.

### 4.3. Locking Dependencies for Reproducible Builds

Once a dependency graph is chosen and tested, Gradle dependency locking can record resolved versions:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

Generate or update lock state using the task suited to your build workflow, for example:

```bash
./gradlew dependencies --write-locks
```

Locking prevents subsequent builds from silently shifting versions due to updated metadata or new dependencies. When upgrading Netty, intentionally update lock state, review the diff, and re-run runtime checks. A lock file proves which graph was chosen—not that the graph is compatible.

## 5. Step-by-Step Workflow for Finding and Resolving Conflicts

Work sequentially to pinpoint which dependency introduces an unwanted version.

### Step 1: Identify the Failing Configuration

Record the module, task, and environment where the error occurs. Distinguish failures on the compile classpath, test runtime, application runtime, or only inside deployment containers. A dependency may appear on `testRuntimeClasspath` but not `runtimeClasspath`, or vice versa, due to differing scopes/configurations.

### Step 2: Print the Dependency Tree

With Maven:

```bash
mvn dependency:tree -Dverbose -Dincludes=io.netty
mvn help:effective-pom
```

The first command shows Netty dependency branches and versions omitted by mediation. The second inspects the effective configuration after Maven merges parent POMs, profiles, and `dependencyManagement`.

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency netty-handler --configuration runtimeClasspath
./gradlew dependencyInsight --dependency netty-transport --configuration runtimeClasspath
```

`dependencyInsight` shows which dependencies requested the artifact, which version won, and which rules/constraints influenced resolution. Swap `runtimeClasspath` for the failing configuration, such as `testRuntimeClasspath`, if the failure happens only in tests.

### Step 3: Trace the Source Introducing Netty into the Graph

Map each branch back to integrating libraries like HTTP clients, RPC frameworks, reactive networking stacks, or vendor SDKs. Record:

- The requested Netty artifact.
- Requested version versus finally selected version.
- Parent dependency pulling that artifact into the graph.
- Which modules need the corresponding API.
- Versions supported by the framework or SDK per vendor documentation.

Never look at just one `netty-all` or `netty-handler` line. Identify all `io.netty` artifacts present in the runtime graph and their origins.

### Step 4: Choose the Target Release

Select the release based on support and security-patch policies, Java version, integrated frameworks, APIs used by the application, native transports, and test results. A newer version may contain fixes yet still require verifying compatibility with dependent libraries.

Never bump a single artifact solely to silence a conflict warning. Choose one unified Netty release, then let the BOM or platform govern all used artifacts.

### Step 5: Apply Alignment at the Application Level

Import the Netty BOM in Maven or the Netty platform in Gradle. If a specific dependency remains incompatible, consider upgrading the parent library, swapping the SDK, or picking another Netty release supported by both sides.

### Step 6: Exclude Only After Identifying the Replacement Dependency

Maven can drop a transitive dependency via `exclusions`; Gradle offers `exclude`. This is a surgical tool for removing an unwanted branch, not a default way to tidy up a dependency tree.

Maven example:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>legacy-network-client</artifactId>
    <version>2.3.0</version>
    <exclusions>
        <exclusion>
            <groupId>io.netty</groupId>
            <artifactId>netty-handler</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

Apply an exclusion only when the application or another dependency supplies the exact replacement artifact at a compatible version. After excluding, inspect both compile and runtime graphs; if the excluded module contains classes the parent library genuinely requires, the app can trade a version conflict for a `NoClassDefFoundError`.

### Step 7: Re-verify Graph and Behavior

Re-run the dependency tree after edits. Confirm Netty artifacts in the same line are aligned, native artifacts match the target platform, and no unexpected dependencies remain. Then run module tests, integration tests, and package the application to verify the final classpath.

## 6. Aligning Multi-Module Projects and Shared Libraries

A multi-module Java project typically has two management tiers:

1. **Shared build tier:** declares the BOM/platform, version properties, dependency constraints, and lock state.
2. **Module tier:** declares only artifacts truly needed for the module's features, without setting custom versions when a shared policy exists.

Example Gradle structure:

```text
network-platform/
├── build-logic/
│   └── convention plugin managing shared dependencies
├── gateway-service/
│   └── uses netty-codec-http and netty-handler
├── tcp-client/
│   └── uses netty-transport
├── protocol-library/
│   └── uses netty-codec
└── integration-tests/
    └── tests communication across modules
```

Subprojects should inherit the same platform from build logic or root configuration. If each subproject declares a different BOM, an application combining those modules can still end up with an inconsistent graph.

When `protocol-library` is published for other applications to consume, define the library's dependency strategy clearly. The library should declare the Netty artifacts its public API requires and publish appropriate version/constraint metadata. The final application must retain control over alignment with its remaining frameworks and SDKs. If an organization wants all applications on the same version set, publish a shared BOM or Gradle platform and have applications import it.

There is no need to force independent services running in separate processes onto identical versions merely because they live in one repository. What must align are artifacts participating in the same dependency graph and classloader of a single application. Services still follow organization-wide compatibility and upgrade policies.

## 7. Cases Easily Overlooked

### `netty-all` and Modular Artifacts

Never assume adding `netty-all` resolves all dependency discrepancies. How fat/aggregate artifacts are packaged varies across Netty lines/releases, and native binaries may still require separate artifacts. Avoid mixing a class-bundled `netty-all` with individual modular artifacts containing the same classes unless you understand the JAR contents; duplicate classes cause classpath-order-dependent behavior.

Prefer declaring individual required modules and managing them via the BOM. If a project intentionally uses an aggregate artifact, inspect the JAR contents and dependency metadata for that exact release.

### Netty Native Transports and `netty-tcnative`

`netty-transport-native-epoll`, `netty-transport-native-kqueue`, and other native transports are bound to OS platforms. Artifact versions must match the Netty release, classifiers must match OS/CPU, and deployment images must contain compatible native libraries.

`netty-tcnative` is a separate native project for TLS, managed as an independent dependency. Never assume `netty-tcnative`'s version equals Netty core's version. Follow the compatibility matrix and release notes for your release, then test real TLS on the target deployment environment.

### Shading and Classloaders

Some SDKs bundle or relocate Netty classes inside their own JARs. Standard dependency trees do not always reveal shaded classes. Plugin-based applications, containers, or servers with isolated classloaders can also load multiple library versions across separate scopes.

When the dependency tree looks consistent yet linkage errors persist, inspect JAR contents, shading setups, classloaders, and classloading order. Maven/Gradle alignment controls only the graph known to the build tool; it cannot fix classes repackaged inside another artifact.

## 8. Checking Netty Versions at Runtime

The dependency tree shows build-time resolution. You can add startup version logging as reported by Netty to assist runtime diagnostics:

```java
import io.netty.util.Version;

public final class NettyVersionLogger {

    private NettyVersionLogger() {
    }

    public static void logVersions() {
        Version.identify().forEach((artifact, version) ->
            System.out.printf("Netty artifact %s: %s%n", artifact, version));
    }
}
```

Invoke `logVersions()` during application initialization or in an internal diagnostic endpoint. Output depends on version metadata present on the classpath and the active classloader. In multi-classloader apps, inspect from the classloader of the failing component.

This runtime check complements the dependency tree; it does not replace reading the dependency graph or inspecting artifacts packaged inside JARs/containers.

## 9. Testing After Alignment

After every BOM or version-constraint change, verify the behavioral layers used by the application:

| Scope | What to Verify |
|---|---|
| Dependency graph | Netty artifacts in the runtime graph align to the chosen release |
| Compile | All module sources compile against managed APIs |
| Pipeline and codecs | Encoders/decoders, handler ordering, and framing work properly |
| Transport | Server/client startup, connections, channel closing, and error handling work properly |
| `ByteBuf` | Reference counting, release, and ownership cause no leaks or double releases |
| TLS | Handshakes, certificates, hostname verification, and connection close work properly |
| Native | Native libraries load on target OS/CPU; NIO fallback works if supported |
| Packaging | Runtime classpath inside final artifacts or containers matches the tested setup |

`EmbeddedChannel` helps test handlers and codecs in isolation. However, it does not validate native transports, OS sockets, or real TLS handshakes. Add integration tests launching real servers/clients across supported deployment profiles.

With Maven, consider adding Enforcer's `dependencyConvergence` rule in CI to catch dependency graphs resolving multiple versions across paths. This rule catches non-Netty conflicts too, so address reported issues deliberately.

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.5.0</version>
    <executions>
        <execution>
            <id>check-dependency-convergence</id>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <dependencyConvergence />
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
```

With Gradle, consider `failOnVersionConflict()` on strictly controlled configurations:

```kotlin
configurations.configureEach {
    resolutionStrategy.failOnVersionConflict()
}
```

This rule applies to every dependency conflict in the configuration, not just Netty; it can fail builds due to conflicts in unrelated libraries. Use `dependencyInsight` to identify root causes before altering resolution rules or forcing versions.

In CI, run checks on the JDK, OS, and CPU architecture matching the release target. A passing build on a developer workstation does not prove native libraries load inside production containers.

## 10. Hands-on Scenario

A `gateway-service` application uses `netty-codec-http`. It also integrates `internal-client`, which pulls `netty-handler` from an older release. Later, a third-party SDK introduces `netty-transport` from a newer release into the graph. The application starts up, but when handling a specific request type it throws `NoSuchMethodError` inside a Netty class.

Follow this procedure:

1. Run `mvn dependency:tree -Dverbose -Dincludes=io.netty` or the equivalent `dependencyInsight` to find all branches pulling Netty into the runtime graph.
2. Identify the class and method in the stack trace, which artifact contains that class, and what versions the involved dependencies request.
3. Check Netty releases supported by your frameworks and SDKs; pick one unified release meeting compatibility and security requirements.
4. Import the Netty BOM in the parent POM or use the Netty platform in the shared Gradle build.
5. If an SDK is incompatible with the chosen release, upgrade or swap the SDK version; exclude the SDK's Netty dependency only after verifying the replacement satisfies all requirements.
6. Re-inspect the runtime graph, log runtime versions, and run integration tests covering the HTTP pipeline, connections, TLS, and the deployed transport.

**Self-Check Questions:**

1. Why can a module declaring a direct Netty dependency at the right version still run with an incompatible Netty combination?
2. How does the Netty BOM differ from manually declaring the same version on each dependency?
3. Why can `enforcedPlatform` or `force` cause unintended impact when publishing a shared library?
4. When should you inspect native classifiers and classloaders in addition to the dependency tree?
5. Which parts of a pipeline does `EmbeddedChannel` verify, and which parts require integration tests with real sockets?

## Project Adoption Principles

- Manage Netty artifacts within an application using a single vetted release and one shared version source.
- Use the Netty BOM in Maven or the Netty platform in Gradle; never scatter custom versions across child modules.
- Inspect the runtime dependency graph after adding or upgrading frameworks, SDKs, and internal libraries.
- Exclude transitive dependencies only after identifying the replacement artifact and testing thoroughly.
- Verify native transports by OS/CPU, manage `netty-tcnative` against its own compatibility matrix, and keep an appropriate fallback path.
- Verify the classpath in the final artifact/container and run integration tests on the target deployment environment.
