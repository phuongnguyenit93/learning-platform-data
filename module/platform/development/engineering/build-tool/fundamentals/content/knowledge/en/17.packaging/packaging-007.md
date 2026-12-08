# Resource Conflicts, Service Files, and Duplicate Classes When Merging JARs

When packaging a Java application into a single JAR containing dependencies (commonly called a *fat JAR* or *uber JAR*), the build tool must combine contents from multiple input JARs. Each JAR can contain Java classes, resources, manifests, and its own metadata. Two libraries may both contain the same path such as `config/default.properties`, `META-INF/services/com.example.spi.PaymentProvider`, or even the exact same `.class` file.

Merging archives can therefore create conflicts. Some resources require picking a single copy; some need appending or format-aware merging; service descriptor files usually must merge provider lists; and two Java classes with the same fully qualified name cannot be resolved by concatenating contents. Using a plain ZIP copy while ignoring these differences can leave the application missing providers, reading wrong configuration, loading the wrong class, or failing to start.

This lesson explains the common conflict types when merging JARs, how to pick a handling policy, how to configure Gradle Shadow and Maven Shade, and how to inspect the artifact after packaging.

## 1. Why Does Merging JARs Create Conflicts?

A JAR is a structured ZIP archive. Inside, it may contain:

- `.class` bytecode across Java packages.
- Resources read by the application via the classpath.
- `META-INF/MANIFEST.MF` containing JAR metadata.
- Service provider registration files under `META-INF/services/`.
- Framework metadata, modules, signatures, licenses, and other special files.

Suppose an application depends on two libraries:

```text
application.jar
├── app classes and resources
├── library-a.jar
│   ├── com/example/a/Client.class
│   ├── config/default.properties
│   └── META-INF/services/com.example.spi.PaymentProvider
└── library-b.jar
    ├── com/example/b/Client.class
    ├── config/default.properties
    └── META-INF/services/com.example.spi.PaymentProvider
```

When merged, both dependencies have `config/default.properties` and both have a service descriptor for `PaymentProvider`. If two libraries contain a class with the same fully qualified name—for example, both having `org/example/common/Helper.class`—the output archive can also hit a duplicate class entry.

```mermaid
flowchart TD
    A["Application"] --> J["Merge JARs"]
    B["library-a.jar"] --> J
    C["library-b.jar"] --> J
    J --> D["Classify duplicate entries"]
    D --> E["Pick one resource"]
    D --> F["Append or merge resource"]
    D --> G["Merge service descriptors"]
    D --> H["Resolve duplicate classes"]
    E --> O["Output JAR"]
    F --> O
    G --> O
    H --> O
```

The crucial point is that **a colliding path does not mean every file type needs the same handling**. A configuration file may need syntax-aware merging; a service descriptor must preserve all providers; a class file must pick a compatible implementation or rename namespaces. A blanket `exclude` policy for all duplicates can drop essential information.

## 2. Standard JAR vs. Fat JAR

A standard JAR produced by the Java plugin normally packages only the project's own output: classes and resources from the `main` source set. Dependencies are declared separately and placed on the classpath at runtime.

Example:

```groovy
plugins {
    id 'java'
}

dependencies {
    implementation 'org.example:library-a:1.2.0'
}
```

The `jar` task packages the project's outputs. It does not unpack every dependency and merge their contents into the same archive by default.

A fat JAR/uber JAR typically unpacks dependency contents and combines them into a single archive. This is convenient when deploying an application that needs a single distribution file, but it introduces issues with duplicate entries, service metadata, manifests, signatures, and module metadata.

Two common packaging approaches:

1. **Fat JAR:** puts dependency classes and resources into the same JAR as the application.
2. **JAR with `lib` directory or launcher:** keeps dependency JARs separate and configures the classpath at runtime.

If the deployment environment supports a classpath or container image, keeping dependencies as separate JARs can avoid several merge conflicts. A fat JAR remains useful when a single self-contained artifact is needed, provided there is an explicit content-handling policy.

## 3. Classifying Conflicts When Merging Archives

| Duplicate Entry Type | Examples | Typical Handling |
|---|---|---|
| Configuration resource | `application.properties`, `reference.conf` | Pick one copy, append, or merge by format with explicit precedence. |
| Service descriptor | `META-INF/services/com.example.spi.PaymentProvider` | Merge provider lists, deduplicating lines if appropriate. |
| Java class | `org/example/common/Helper.class` | Pick one compatible version or relocate one dependency's package. Never concatenate bytecode. |
| Manifest | `META-INF/MANIFEST.MF` | Generate the final manifest intentionally; never concatenate individual dependency manifests verbatim. |
| JAR signature | `META-INF/*.SF`, `*.RSA`, `*.DSA`, `*.EC` | Strip old signatures when archive is transformed; re-sign final artifact if policy requires. |
| License/NOTICE | `META-INF/LICENSE`, `META-INF/NOTICE` | Retain and consolidate notices per distribution terms; do not drop arbitrarily. |
| Module descriptor | `module-info.class` | Handle according to module model; do not merge multiple descriptors like plain resources. |
| Framework metadata | Spring, native-image, logging, or plugin metadata | Use a transformer or format-appropriate merge rule. |
| Multi-release resources | `META-INF/versions/9/...` and other versions | Preserve multi-release JAR layout and related metadata. |

Before choosing a handling strategy, identify which category the entry belongs to and which component consumes it. The same path may be read by a framework under custom rules that the build tool cannot infer on its own.

## 4. Duplicate Resources: Pick, Append, or Merge?

Resources are not bytecode. When two dependencies share the same resource path, the classloader or framework may read one copy, multiple copies, or require a specific layout. The outcome depends on how the resource is accessed.

### 4.1. Picking One Copy

Some resources represent a single effective configuration—for example, a default file that the application intentionally overrides with its own configuration. In that case, define which source takes precedence.

Example:

```text
library-a.jar: config/default.properties
application:   config/default.properties
```

If the application must use its own config file, the build can exclude the matching resource path from the dependency or reorganize resource paths to avoid collisions. Verify that code actually reads the intended resource.

Do not rely on ZIP entry order or dependency order without an explicit contract. Classpath search order can influence results, yet that is not a reliable merge policy for a fat JAR.

### 4.2. Appending Contents

Some resources are line-based lists or sets of independent declarations, making appending safe. For example, Typesafe Config's `reference.conf` is normally appended so each library contributes its defaults.

However, appending is only safe when the format permits it. Concatenating two complete JSON object files usually produces invalid content:

```json
{"featureA": true}
{"featureB": true}
```

If JSON must be combined, it must be parsed and merged structurally according to key-conflict rules and data types. Blind text concatenation is not JSON merging.

### 4.3. Format-Aware Merging

Some metadata requires format-aware transformers. For example:

- Service provider lists must merge line by line.
- Manifests must choose the main class and combine valid attributes.
- Framework config files may need appending, parsing, or schema-aware merging.
- Native image metadata may contain JSON that must be combined under GraalVM rules.

If the packaging plugin lacks a suitable transformer, a custom task may be needed to read, parse, and write the final resource. Keep merge logic clear, reproducible, and verified by output checks.

## 5. `META-INF/services`: Why Merging Is Required

Java SPI (Service Provider Interface) allows one component to define a service interface while libraries register implementations. `ServiceLoader` discovers providers via files located at:

```text
META-INF/services/<fully-qualified-service-interface-name>
```

For example, interface:

```java
package com.example.spi;

public interface PaymentProvider {
    String name();
}
```

Library A registers:

```text
META-INF/services/com.example.spi.PaymentProvider
```

Contents:

```text
com.example.payments.card.CardPaymentProvider
```

Library B also registers the same service with another provider:

```text
com.example.payments.wallet.WalletPaymentProvider
```

When running on a classpath with two separate JARs, `ServiceLoader` finds provider descriptors in both JARs. When merged into one fat JAR, however, both descriptors share the same path. Keeping only one file causes the other provider to vanish.

The expected merged result is a descriptor containing both providers:

```text
com.example.payments.card.CardPaymentProvider
com.example.payments.wallet.WalletPaymentProvider
```

Each line is a fully qualified provider class name. Blank lines and comments starting with `#` can appear in descriptors; transformers must handle format and encoding properly.

### 5.1. What Happens Without Merging Service Descriptors?

The application may:

- Fail to discover a provider needed by a library.
- Load only one dependency's provider.
- Fail framework startup due to missing implementations.
- Behave differently when run with separate JARs versus a fat JAR.

Failures may surface at framework startup rather than compile time. Hence, build success does not prove service metadata was merged correctly.

### 5.2. Verify Provider Classes Actually Exist

Merging descriptors only resolves the provider list. It does not guarantee provider classes survived shading/relocation or were not excluded from the artifact. After packaging, verify:

- The final descriptor contains the expected providers.
- Each provider name maps to a class present in the JAR.
- Providers have constructors or instantiation mechanisms matching `ServiceLoader` and the active module mode.
- If relocation was used, class names in descriptors were updated accordingly.

## 6. Merging Service Descriptors with Gradle Shadow

The Gradle Shadow plugin creates fat JARs and provides transformers for several resources. `mergeServiceFiles()` is key when dependencies share `META-INF/services/...`.

Groovy DSL example:

```groovy
plugins {
    id 'application'
    id 'com.gradleup.shadow' version '<approved-version>'
}

application {
    mainClass = 'com.example.Main'
}

tasks.named('shadowJar') {
    mergeServiceFiles()
}
```

`<approved-version>` is a placeholder; replace it with the Shadow plugin version approved and pinned by your project. `mergeServiceFiles()` registers a transformer to combine service descriptor contents across dependencies.

In Kotlin DSL, the equivalent configuration normally looks like:

```kotlin
plugins {
    application
    id("com.gradleup.shadow") version "<approved-version>"
}

application {
    mainClass = "com.example.Main"
}

tasks.named<com.github.jengelman.gradle.plugins.shadow.tasks.ShadowJar>("shadowJar") {
    mergeServiceFiles()
}
```

The task type's package name can vary across plugin lineages. If you prefer not to depend on a specific import, configure the task by name using DSL compatible with your plugin version. Check the documentation for the exact Shadow version pinned in your project.

### 6.1. Duplicate Policies in Shadow

Gradle `CopySpec` and Shadow have `DuplicatesStrategy` to decide how colliding entries are handled. Common choices:

| Strategy | Meaning |
|---|---|
| `FAIL` | Stops the task when a duplicate is detected. |
| `EXCLUDE` | Drops duplicate entries per copy rules. |
| `INCLUDE` | Allows multiple entries with the same path into the output. |
| `WARN` | Warns and still includes entries per include behavior. |
| `INHERIT` | Inherits strategy from the parent `CopySpec`. |

For fat JARs, unexpected duplicates should be treated as errors to investigate. Service descriptors are a special case needing a merge transformer. How `duplicatesStrategy` interacts with transformers can depend on the Gradle/Shadow version because the strategy may determine whether duplicates ever reach the transformer.

Do not set `INCLUDE` globally and treat all conflicts as resolved. That can leave multiple entries with the same path, including class files. Follow plugin documentation so transformers receive the specific resources needing merging while strict checks remain on other duplicates.

Example illustrating configuration intent, to be adapted to your plugin version:

```groovy
tasks.named('shadowJar') {
    mergeServiceFiles()

    // Choose a deliberate duplicate strategy for your project.
    // Do not use global INCLUDE without controlling remaining entries.
}
```

After running the task, inspect `META-INF/services` inside the output JAR rather than relying on task success alone.

## 7. Merging Service Descriptors with Maven Shade

The Maven Shade Plugin provides `ServicesResourceTransformer` to merge service descriptors.

Example configuration in `pom.xml`:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-shade-plugin</artifactId>
            <version>3.6.0</version>
            <executions>
                <execution>
                    <phase>package</phase>
                    <goals>
                        <goal>shade</goal>
                    </goals>
                    <configuration>
                        <transformers>
                            <transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
                        </transformers>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

`ServicesResourceTransformer` combines `META-INF/services` descriptors. It can also handle provider names when Shade relocation renames packages, keeping descriptor contents pointing to relocated classes.

If you need to declare a main class, add `ManifestResourceTransformer`:

```xml
<transformers>
    <transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
    <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
        <mainClass>com.example.Main</mainClass>
    </transformer>
</transformers>
```

Maven Shade has many different transformers. Pick transformers by resource format rather than using one generic transformer for every file in `META-INF`.

## 8. Duplicate Classes: Bytecode Cannot Be Merged

Two dependencies may contain a class with the exact same fully qualified name:

```text
library-a.jar: org/example/common/Helper.class
library-b.jar: org/example/common/Helper.class
```

This is a duplicate class. Two `.class` files are two distinct bytecode implementations. No content concatenation produces a valid combined class from both.

If a fat JAR contains two ZIP entries with the same class path, the outcome can depend on how the archive was built and how the classloader reads entries. Some tools pick the first, the last, or raise an error. Relying on such incidental behavior makes builds unreliable.

### 8.1. Selecting a Compatible Dependency Version

The preferred solution is usually finding a dependency set without duplicate classes or having only one version of that module in the graph.

Steps:

1. Identify which two JARs contain the same class.
2. Inspect the dependency graph to see why both JARs were pulled in.
3. Upgrade the parent dependency, exclude an unneeded dependency, or manage versions via a BOM/constraint.
4. Confirm the APIs used by other libraries are compatible with the chosen version.
5. Rebuild and verify the archive has no remaining duplicate classes.

This is usually the best direction because it resolves the conflict in the dependency graph instead of masking it during packaging.

### 8.2. Excluding an Unneeded Dependency

If a library bundles a copy of a module that the application already supplies elsewhere, you can add a transitive dependency exclusion or filter the artifact out of the fat JAR dependency set. Only do this once you confirm the library does not require the excluded version or that the remaining version is compatible.

Dependency graph exclusions and shading filters are not identical:

- A dependency exclusion prevents the module from being resolved along a dependency branch.
- A shade filter can omit specific entries or artifacts from the output archive while the dependency still exists in the graph.

If you merely filter a class out of the JAR while another library still needs that class, the application can fail at runtime. Understand which consumers require the class before excluding it.

### 8.3. Package Relocation

When two libraries must retain two different versions of the same package, shading relocation can change one dependency's namespace to prevent class name collisions.

For example, suppose an application uses `org.legacy:json-core` while an older library also bundles a different version of `com.fasterxml...`. You can relocate the older dependency's package into a private namespace:

```groovy
tasks.named('shadowJar') {
    relocate 'org.example.legacy', 'com.example.internal.shaded.legacy'
}
```

Maven Shade example:

```xml
<relocations>
    <relocation>
        <pattern>org.example.legacy</pattern>
        <shadedPattern>com.example.internal.shaded.legacy</shadedPattern>
    </relocation>
</relocations>
```

Relocation alters package names inside bytecode and may update certain related resources depending on the tool. However, not every reference can be detected statically. Cases to evaluate:

- Class names constructed via reflection from strings.
- Config files containing fully qualified class names.
- Service descriptors and provider class names.
- Serialization formats storing class names.
- JNI or native code referencing class names.
- Package names scanned or inferred by frameworks from metadata.

After relocation, test code paths exercising reflection, serialization, SPI, and framework integration. Relocation also alters API packages; do not use it on libraries the application intentionally exposes as part of its public API.

## 9. Framework Resources Requiring Dedicated Transformers

Not every duplicate resource is a service descriptor. Some frameworks have custom metadata requiring format-specific merging.

### 9.1. `reference.conf`

Many libraries using Typesafe Config contribute defaults in a `reference.conf` resource. These files normally need to be appended so every library's configuration is present.

Gradle Shadow supports appending resources:

```groovy
tasks.named('shadowJar') {
    append('reference.conf')
    mergeServiceFiles()
}
```

With Maven Shade, you can use `AppendingTransformer`:

```xml
<transformers>
    <transformer implementation="org.apache.maven.plugins.shade.resource.AppendingTransformer">
        <resource>reference.conf</resource>
    </transformer>
    <transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
</transformers>
```

Appending works because the format and library are designed to read concatenated sections. For other resources, verify whether the framework uses similar semantics.

### 9.2. Spring Metadata

Spring libraries may contribute metadata such as:

- `META-INF/spring.factories` in older Spring Boot versions.
- `META-INF/spring/org.springframework.boot.autoconfigure.AutoConfiguration.imports` in newer auto-configuration mechanisms.
- `META-INF/spring.handlers` and `META-INF/spring.schemas` in legacy XML integrations.

These files have distinct formats and processing rules. If merging them, use a transformer or merge method suited to your Spring version. Picking a single copy can lose auto-configurations or schema mappings from other libraries.

### 9.3. Native Image Metadata

GraalVM Native Image can use JSON metadata under `META-INF/native-image/`. Multiple dependencies can provide their own metadata. Merging requires understanding the schema and how the Native Image builder interprets the files. Do not concatenate JSON arbitrarily or exclude this entire directory just to make a shading task pass.

### 9.4. Licenses and NOTICE

Many dependencies carry `META-INF/LICENSE`, `META-INF/NOTICE`, or license files in other locations. When merging JARs, identically named files can collide. Retain required license/notice information and consolidate it according to each dependency's distribution obligations.

Do not configure a blanket `exclude 'META-INF/**'` just to make duplicates disappear. Doing so can strip service descriptors, licenses, native metadata, framework configurations, and other essential files.

## 10. Manifest: There Should Be Only One Final Manifest

Each JAR may have a `META-INF/MANIFEST.MF`. The manifest contains main attributes such as:

- `Main-Class` for applications run with `java -jar`.
- `Class-Path` in certain packaging setups.
- `Implementation-Version`, `Specification-Version`.
- `Automatic-Module-Name` or other project-used attributes.
- `Multi-Release: true` for multi-release JARs.

When merging multiple JARs, do not concatenate the manifests of all dependencies verbatim. Some attributes allow only a single valid value; others describe an individual source JAR and are inaccurate once contents are merged.

Construct the final manifest based on your artifact's requirements:

```groovy
tasks.named('shadowJar') {
    manifest {
        attributes(
            'Main-Class': 'com.example.Main',
            'Implementation-Version': project.version
        )
    }
}
```

With Maven Shade, use `ManifestResourceTransformer` to set the main class and needed attributes. Inspect the final manifest with `unzip -p` or a JAR reader.

`Class-Path` in an input JAR's manifest may point to external dependency files. Once dependencies are merged into the fat JAR, old values may be stale or unnecessary. Determine explicitly whether `Class-Path` is needed instead of blindly keeping one from a dependency.

## 11. JAR Signatures and Why Old Signatures Must Be Removed

A signed JAR may contain files under `META-INF` such as:

```text
META-INF/DEPENDENCY.SF
META-INF/DEPENDENCY.RSA
META-INF/DEPENDENCY.DSA
META-INF/DEPENDENCY.EC
```

These files bind a signature to the original archive's contents. When the build tool unpacks JARs, modifies entries, and builds a new archive, signed digests and contents no longer match the new artifact.

Therefore, a fat JAR normally must strip signature metadata from input dependencies. With Maven Shade, configure a filter to exclude signature files:

```xml
<filters>
    <filter>
        <artifact>*:*</artifact>
        <excludes>
            <exclude>META-INF/*.SF</exclude>
            <exclude>META-INF/*.DSA</exclude>
            <exclude>META-INF/*.RSA</exclude>
            <exclude>META-INF/*.EC</exclude>
        </excludes>
    </filter>
</filters>
```

Adjust names and patterns based on actual dependency contents. Do not exclude all of `META-INF`, which would drop valid metadata.

If your organization requires the final JAR to be signed, sign **the artifact after merging and all transformations are complete** using the organization's signing process. Input JAR signatures no longer validate the integrity of the new fat JAR.

## 12. Module Descriptors and Multi-Release JARs

### 12.1. `module-info.class`

A Java module descriptor normally sits at the JAR root as `module-info.class`. It declares the module name, exported packages, required modules, and services used/provided.

Two JARs may both contain `module-info.class`, yet describe two different modules. Merging them into a fat JAR cannot be resolved by picking one descriptor at random. Flattening dependencies into a single archive also changes how the application can be used on the module path.

If deploying on the classpath, some shading tools exclude or handle module descriptors under custom policies. If module path support is needed, use tools and configurations that understand module descriptors, or keep dependencies as separate modules/JARs instead of flattening them indiscriminately.

### 12.2. Multi-Release JARs

A multi-release JAR can contain Java-version-specific implementations under:

```text
META-INF/versions/9/
META-INF/versions/11/
META-INF/versions/17/
```

The archive's manifest must include:

```text
Multi-Release: true
```

When merging a multi-release JAR, preserve versioned entries and metadata properly. Taking only root classes or excluding `META-INF/versions/**` can lose implementations optimized for newer Java runtimes. Conversely, if multiple dependencies share versioned entries at the same path, duplicates still need handling under multi-release JAR semantics.

Do not treat `META-INF/versions/**` as a temporary folder safe for bulk deletion.

## 13. Duplicate Handling in Gradle

Gradle provides `DuplicatesStrategy` on copy/archive tasks. Common values include:

| Value | Behavior |
|---|---|
| `FAIL` | Fails when a duplicate entry is encountered. |
| `EXCLUDE` | Drops duplicate entries per copy handling rules. |
| `INCLUDE` | Allows duplicate entries into the output. |
| `WARN` | Warns while still allowing inclusion. |
| `INHERIT` | Inherits strategy from the parent spec. |

For simple archives holding project outputs, `FAIL` is often useful for catching unexpectedly duplicated resources. For fat JARs, certain duplicates need transformers to process them before reaching the archive. Exact configuration depends on the task and plugin.

### 13.1. Do Not Use `EXCLUDE` as a Fix-All

`EXCLUDE` may make a build succeed by keeping one entry and dropping duplicates. However, if the dropped entry is a service provider or configuration resource from another dependency, application behavior may change.

### 13.2. Do Not Use `INCLUDE` Uncontrolled

`INCLUDE` allows multiple entries with the same name inside the archive. For class files or resources where only one copy should exist, this produces an archive where it is unclear which entry gets read. Use transformers for resources needing merging and keep strict checks on remaining duplicates.

### 13.3. Shadow and Duplicate Strategies

Shadow is a separate plugin providing transformers like `mergeServiceFiles()` and `append(...)`. In certain Gradle/Shadow versions, duplicate strategy can prevent transformers from receiving duplicate entries if the strategy excludes or fails too early. When configuring a fat JAR:

1. Identify which paths require transformers.
2. Follow documentation for your exact plugin version so transformers receive those entries.
3. Set a strict policy for duplicate classes and unhandled resources.
4. Inspect the final archive to verify transformers produced the right result.

No single global strategy value fits every project. The goal is merging known entry types and catching unexpected duplicates.

## 14. Configuring Maven Shade for a Fat JAR

The following example combines service descriptors, manifest, signature filtering, and an appendable resource. This is an illustrative configuration; adjust transformers for your actual frameworks and dependencies.

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-shade-plugin</artifactId>
            <version>3.6.0</version>
            <executions>
                <execution>
                    <phase>package</phase>
                    <goals>
                        <goal>shade</goal>
                    </goals>
                    <configuration>
                        <createDependencyReducedPom>true</createDependencyReducedPom>
                        <filters>
                            <filter>
                                <artifact>*:*</artifact>
                                <excludes>
                                    <exclude>META-INF/*.SF</exclude>
                                    <exclude>META-INF/*.DSA</exclude>
                                    <exclude>META-INF/*.RSA</exclude>
                                    <exclude>META-INF/*.EC</exclude>
                                </excludes>
                            </filter>
                        </filters>
                        <transformers>
                            <transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
                            <transformer implementation="org.apache.maven.plugins.shade.resource.AppendingTransformer">
                                <resource>reference.conf</resource>
                            </transformer>
                            <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                                <mainClass>com.example.Main</mainClass>
                            </transformer>
                        </transformers>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

Notes on the example:

- `ServicesResourceTransformer` merges service provider descriptors.
- `AppendingTransformer` is only suitable for resources like `reference.conf` that support concatenation semantics.
- `ManifestResourceTransformer` writes the manifest with the main class for the final artifact.
- Filters strip old signatures since archive contents are transformed.
- `createDependencyReducedPom` adjusts the published POM in certain Shade workflows; verify whether it fits how your project distributes libraries.

If the artifact is a library consumed as a dependency by other projects, carefully evaluate dependency-reduced POMs and how consumers receive dependencies. Fat JARs suit self-running applications, not necessarily library publications.

## 15. Inspecting Duplicates Before and After Merging

Do not wait until the application fails to look for colliding entries. You can inspect input JARs and the output archive using JDK tools.

### 15.1. Listing Entries in a JAR

```bash
jar tf library-a.jar
jar tf library-b.jar
jar tf build/libs/application-all.jar
```

`jar tf` lists archive entries. Use `grep`, `findstr`, or shell filtering to check paths of interest.

### 15.2. Finding Duplicate Classes Across Multiple JARs

In Bash, if dependencies sit in a `lib` directory:

```bash
for file in lib/*.jar; do
    jar tf "$file" | grep '\.class$'
done | sort | uniq -d
```

This gathers class entry names across all JARs, sorts them, and prints repeated paths. It finds candidate duplicate classes, though it does not compare bytecode identity or inspect the dependency graph.

In PowerShell:

```powershell
$entries = Get-ChildItem .\lib -Filter *.jar | ForEach-Object {
    & jar tf $_.FullName | Where-Object { $_ -like '*.class' }
}

$entries | Group-Object | Where-Object { $_.Count -gt 1 } | Select-Object Name, Count
```

Repeated paths are a signal to investigate. Two JARs might intentionally supply the same class via shaded/relocated artifacts, or a module might be redundantly bundled. Trace each JAR's origin before excluding.

### 15.3. Reading Service Descriptors

To inspect a provider descriptor in a single JAR:

```bash
unzip -p library-a.jar META-INF/services/com.example.spi.PaymentProvider
```

After merging:

```bash
unzip -p build/libs/application-all.jar META-INF/services/com.example.spi.PaymentProvider
```

If `unzip` is unavailable, use `jar tf` to confirm the entry exists and use a suitable ZIP/JAR tool to extract its contents.

### 15.4. Checking the Manifest and Module

```bash
unzip -p build/libs/application-all.jar META-INF/MANIFEST.MF
jar --describe-module --file build/libs/application-all.jar
```

`jar --describe-module` requires a JDK supporting the module system. If the archive is a classpath-oriented fat JAR without a descriptor, output may indicate an automatic module or non-named module status depending on layout.

## 16. Verifying Runtime Behavior After Merging

An archive free of duplicate entries can still be semantically broken. After packaging, verify code paths relying on special metadata.

### 16.1. Verifying `ServiceLoader`

Example checking all providers:

```java
ServiceLoader<PaymentProvider> providers =
    ServiceLoader.load(PaymentProvider.class);

for (PaymentProvider provider : providers) {
    System.out.println(provider.name());
}
```

Run the application or test directly against the fat JAR to confirm expected providers appear. Visually inspecting the descriptor file is not enough if a provider class was excluded or relocated improperly.

### 16.2. Verifying the Selected Resource

If the application uses:

```java
try (InputStream input = getClass().getClassLoader()
        .getResourceAsStream("config/default.properties")) {
    // Read configuration
}
```

verify that the contents read match the policy-selected copy. You can add a test asserting a distinctive config value to catch cases where a dependency resource accidentally overrides the application's resource.

### 16.3. Verifying Main Class and Startup

Test-run:

```bash
java -jar build/libs/application-all.jar
```

This tests manifest `Main-Class` and basic startup paths. It does not replace integration tests, though it catches missing manifests or missing key classes/resources.

### 16.4. Verifying Relocation

If packages were relocated, test these areas:

- Code directly calling relocated classes.
- Reflection or class names read from configuration.
- `ServiceLoader` providers.
- Serialization/deserialization if class names are persisted.
- Framework scanning and native integrations.

## 17. Common Errors When Merging JARs

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `ServiceLoader` finds no providers | A descriptor was dropped during merge or provider class is absent from archive. | Use a service transformer; inspect descriptor contents and corresponding class. |
| Only one of several providers loads | Only one copy of colliding descriptor was kept instead of merging. | Merge `META-INF/services/**` per SPI format. |
| Application reads wrong configuration | Two resources shared a path and the unwanted copy was kept. | Set an explicit resource selection policy; check classpath and archive. |
| `NoSuchMethodError` after merging | Two dependencies are incompatible or duplicate class kept the wrong version. | Inspect dependency graph, pick compatible version, or relocate isolated dependency. |
| `ClassNotFoundException` after exclusion | Class was excluded while another library still needs it. | Restore dependency or supply a compatible implementation. |
| `SecurityException: invalid signature` | Old signatures kept after modifying JAR contents. | Strip dependency signature metadata before creating archive; re-sign final artifact if needed. |
| Application fails to run via `java -jar` | Manifest missing or wrong `Main-Class`. | Generate final manifest via archive/transformer configuration. |
| Framework fails to auto-configure | Framework metadata dropped or merged incorrectly. | Use transformer matching framework/version and inspect merged resources. |
| Missing `LICENSE`/`NOTICE` | Filter excluded all of `META-INF` or duplicate strategy dropped notices. | Retain and consolidate license/notice info per distribution obligations. |
| Failure when running on module path | Multiple `module-info.class` or invalid module metadata after flattening. | Keep separate dependencies or handle module descriptors intentionally. |
| Native image missing config | JSON metadata in `META-INF/native-image` overwritten or excluded. | Merge according to GraalVM schema/tooling. |

## 18. Controlled Duplicate-Handling Workflow

When a build reports duplicates or an application fails after creating a fat JAR, follow this order:

1. **Identify archive type.** Is it a plain JAR or fat JAR? Which plugin merges dependencies?
2. **List sources.** Identify which JARs contribute colliding entries and why the dependency graph brings them in.
3. **Classify entries.** Class, config resource, service descriptor, manifest, signature, license, or framework metadata?
4. **Pick a format-aware policy.** Keep one copy, append, merge via transformer, exclude dependency, or relocate package.
5. **Keep strict checks.** Unhandled duplicate classes/resources should fail the build or at least emit an actionable warning.
6. **Rebuild the artifact.** Verify final entries are right and no unexpected duplicates remain.
7. **Verify at runtime.** Test `ServiceLoader`, resource lookups, framework startup, reflection, and `java -jar`.
8. **Verify licenses and signatures.** Ensure distribution metadata is preserved and the final artifact is signed as required.
9. **Persist rules in the build.** Transformers and filters must be version-controlled so local and CI builds enforce the same archive policy.

## 19. Merge Policy Design Principles

- **Never apply one rule to every file.** Resources must merge according to their own semantics.
- **Service descriptors must be merged when multiple dependencies register providers.** Keep provider classes and descriptors synchronized.
- **Never merge bytecode.** Duplicate classes require picking a version, excluding a dependency, or relocating.
- **Build the final manifest intentionally.** Put only attributes valid for the output archive.
- **Strip stale signatures when the archive is transformed.** If signing is required, re-sign the final artifact.
- **Do not exclude all of `META-INF`.** Frameworks and libraries rely on metadata stored there.
- **Retain licenses and `NOTICE` files.** Verify distribution obligations of dependencies.
- **Handle module and multi-release metadata carefully.** Flattening JARs can alter module system semantics.
- **Prefer a clean dependency graph.** Resolve version conflicts in dependency management before dealing with archive duplicates.
- **Inspect the final artifact.** Build success does not guarantee JAR contents and runtime behavior are right.

## 20. Comprehensive Example: Fat JAR for an App Using SPI

Suppose `payment-app` uses two providers—`CardPaymentProvider` and `WalletPaymentProvider`—from two different libraries. Both register in:

```text
META-INF/services/com.example.spi.PaymentProvider
```

The application also needs a `reference.conf` contributed by multiple dependencies. Using Gradle Shadow, an illustrative configuration might be:

```groovy
plugins {
    id 'application'
    id 'com.gradleup.shadow' version '<approved-version>'
}

application {
    mainClass = 'com.example.Main'
}

tasks.named('shadowJar') {
    mergeServiceFiles()
    append('reference.conf')

    manifest {
        attributes(
            'Main-Class': application.mainClass.get(),
            'Implementation-Version': project.version
        )
    }
}
```

In a real setup, add a duplicate strategy appropriate for your Shadow/Gradle version so the service transformer receives colliding descriptors while unhandled duplicates still get caught. Do not set `INCLUDE` globally without checking remaining classes/resources.

After creating the artifact, inspect:

```bash
jar tf build/libs/payment-app-all.jar
unzip -p build/libs/payment-app-all.jar META-INF/services/com.example.spi.PaymentProvider
unzip -p build/libs/payment-app-all.jar META-INF/MANIFEST.MF
java -jar build/libs/payment-app-all.jar
```

Runtime tests should call `ServiceLoader.load(PaymentProvider.class)` and verify both providers appear. If a provider vanishes, check the transformer, final descriptor, and provider class.

## 21. Practice: Finding and Resolving Conflicts When Merging JARs

In a sample Java project, create or use two dependencies sharing some resource paths and a common service interface.

1. List each dependency's contents with `jar tf`.
2. Find colliding resource names such as `config/default.properties`.
3. Locate `META-INF/services/**` files and read provider lists.
4. Check for duplicate classes by collecting class entries across JARs and finding repeated paths.
5. Build a fat JAR with Shadow or Maven Shade.
6. Configure the service transformer to merge provider descriptors.
7. Configure append/merge for resources with matching semantics, such as `reference.conf`.
8. Pick an explicit policy for config resources where only one copy may remain.
9. Resolve duplicate classes via dependency version, exclusion, or relocation after checking compatibility.
10. Inspect the manifest, signature files, licenses/notices, and module metadata.
11. List the final JAR contents, read the service descriptor, and launch the app with `java -jar`.
12. Run runtime tests to confirm all required providers and resources work.

After completing the exercise, answer for yourself:

- Why can a duplicate resource sometimes be appended, whereas duplicate classes cannot be merged?
- What information does `META-INF/services` hold and why must it be merged?
- What data might `DuplicatesStrategy.EXCLUDE` drop?
- When is package relocation appropriate and how can it affect reflection?
- Why do dependency signatures become invalid after merging JARs?
- How should the final manifest be generated?
- Why shouldn't you exclude all of `META-INF/**`?
- What must be checked after creating a fat JAR beyond the build task succeeding?

## 22. Conclusion

Merging JARs combines classes, resources, and metadata from multiple archives, so duplicate entries must be handled according to content type. Configuration resources may require picking a single copy or format-aware merging; `META-INF/services` requires merging provider lists; duplicate classes require selecting a compatible version, excluding an unnecessary dependency, or relocating packages. The manifest must be built for the final artifact, stale signatures must be stripped when archive contents change, and licenses, framework metadata, module descriptors, and multi-release entries must be handled intentionally.

Gradle Shadow and Maven Shade supply transformers for service descriptors and common resources. Use format-appropriate transformers, keep strict policies for unhandled duplicates, inspect the final archive, and run runtime tests. That way, the fat JAR not only builds cleanly, but also preserves the behavior expected by the application and its dependencies.
