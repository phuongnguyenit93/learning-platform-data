# Relocation and Controlling Package Conflicts in Maven Shade and Assembly

## 1. The Problem: Two Libraries Sharing the Same Package/Class on the Classpath

When a Maven project depends on multiple JARs, **class conflicts on the classpath** can occur. For example, two libraries both contain the entry:

```text
com/acme/common/Parser.class
```

The JVM identifies a class by **binary name + defining class loader**, not by JAR filename or Maven `groupId`. If two JARs on the same classpath provide **the same binary name** and the same class loader searches them, one definition can shadow the other. Consequences include:

- Code expecting the new API loads the old definition → `NoSuchMethodError`.
- Code expects a different field/method version → `NoSuchFieldError` or `AbstractMethodError`.
- A library uses a changed API or incompatible bytecode → `LinkageError`.
- The loaded library does not match the one you thought you were using.
- When merging JARs into an uber JAR, multiple inputs have **colliding ZIP entry paths**; the tool must handle or discard one copy.

In Maven, this problem has **two distinct levels** to distinguish:

1. **Version conflict of the same Maven artifact**: e.g., two dependency branches require `org.example:core` at different versions. Maven dependency mediation normally chooses **one version** for the same dependency key in the graph; you cannot expect both versions to coexist independently merely by declaring both.
2. **Class/package conflict across different artifacts or pre-bundled copies**: two distinct Maven coordinates may still both contain `com/acme/common/Parser.class`. Maven version selection by GAV does not automatically detect or rename colliding classes.

**Relocation** in the **Maven Shade Plugin** creates a **private copy under a different namespace** for selected libraries bundled into the shaded JAR. It is a technique for avoiding package/class conflicts, not a universal solution to every dependency problem.

### After This Lesson, You Will Be Able To

- Explain the differences between **shading**, **relocation**, **Maven dependency mediation**, and **Assembly packaging**.
- Recognize when moving a package from `org.apache.commons.lang3` to `dev.lesson.internal.shaded.lang3` is helpful.
- Understand that Shade rewrites **ZIP entry paths and bytecode references**, not just directory names.
- Know the limitations regarding reflection, `ServiceLoader`, resource files, JNI, serialized data, JPMS, and signed JARs.
- Configure `<relocations>`, `<relocation>`, `<pattern>`, `<shadedPattern>`, excludes, transformers, and artifact filters.
- Build a Java 17 application using Maven Shade Plugin 3.6.2 and inspect **relocated class files** with `jar tf` and `javap`.
- Read overlapping classes/resources warnings, identify the root conflict, and choose an appropriate fix.
- Judge when the Assembly Plugin is enough and when Shade or separating modules/class loaders is required.

## 2. Core Concepts: Shading vs. Relocation and Version Mediation

| Concept | What Does It Change? | What Does It Not Solve Automatically? |
| --- | --- | --- |
| **Dependency mediation** | Maven selects an artifact version from the dependency graph via nearest definition/depth and declaration order on ties | Does not rename packages/classes; does not let one class loader use two definitions with the same binary name |
| **Exclusions** | Removes a dependency along graph edges | Does not rewrite code references pointing to the excluded library |
| **Assembly `jar-with-dependencies`** | Unpacks/collects project artifact and dependencies into a basic JAR | Lacks bytecode package relocation equivalent to Shade |
| **Shade / uber JAR** | Merges project classes and dependencies into one output JAR | Does not guarantee avoiding class/resource collisions without configuration |
| **Relocation** | Moves shaded classes from the old package to a new namespace and updates references recognized by the shader | Does not change Maven GAV; does not guarantee all reflective strings/native/resource configs are updated |
| **Resource transformers** | Merges/modifies certain resources and metadata during shading | Does not arbitrarily rewrite custom JSON/YAML/XML/protocol files |
| **Class loader isolation** | Loads identical names through separate class loaders | Does not simplify exchanging data across class loaders; usually more complex than relocation |

### Maven Version Conflict Example

```text
app
├─ dependency-a:1.0
│  └─ shared-core:1.0
└─ dependency-b:2.0
   └─ shared-core:2.0
```

If both declare the same `groupId:artifactId:type:classifier`, Maven dependency mediation picks one effective version per graph rules and dependency management. **Do not claim the app has both `shared-core:1.0` and `shared-core:2.0` on the runtime classpath just because two branches ask for two versions.**

Depending on API compatibility, preferred solutions are usually:

- **Align versions** via a BOM/`dependencyManagement` and upgrade compatible libraries.
- **Update API/code** to use just one version.
- **Exclude the old dependency** after confirming the library still works properly.
- As a last resort, **pre-shade one library separately** to carry a private copy, while designing the publication flow properly.

Relocation is not "making Maven pick two versions of the same GAV and then shifting only the old version" at the final `package` step. Once Maven has resolved only one version, Shade **has no second copy to relocate**.

## 3. Where Do Maven Shade Plugin and Maven Assembly Plugin Differ?

**Maven Shade Plugin** has goal `shade:shade`, usually bound to the `package` phase to create an uber JAR and support **package relocation** along with resource transformers.

**Maven Assembly Plugin** builds distribution archives such as ZIP, TAR, directory, or JAR. Its `jar-with-dependencies` descriptor can unpack dependency JARs and collect classes/resources into a JAR; however, Assembly's official docs describe this as **basic support** for uber JARs and recommend Shade for finer control. **Assembly `jar-with-dependencies` does not replace Shade's `<relocations>` mechanism.**

| Need | Preferred Option |
| --- | --- |
| Build a distribution ZIP containing `app.jar`, scripts, `lib/*.jar`, and docs | Assembly Plugin with an appropriate descriptor |
| Build a simple uber JAR without renaming class namespaces | Shade is generally clearer for merge control; Assembly `jar-with-dependencies` may suffice in some cases |
| Rename dependency packages in output bytecode | **Shade Plugin: `<relocations>`** |
| Merge `META-INF/services` after bundling | Shade `ServicesResourceTransformer` |
| Write `Main-Class` manifest for a shaded executable JAR | Shade `ManifestResourceTransformer` |
| Simply declare module dependencies/versions | `dependencies` and `dependencyManagement`; no Shade needed |
| Fix errors from two JARs sharing identical class names | First identify which classes are needed and why; consider splitting artifacts, exclusions, per-side relocation, or class loader isolation |

### Relocation Is "Namespace Isolation" at the Bytecode Level

Example:

```text
Input dependency JAR:
  org/apache/commons/lang3/StringUtils.class

Relocation:
  pattern = org.apache.commons.lang3
  shadedPattern = dev.lesson.internal.shaded.lang3

Output shaded JAR:
  dev/lesson/internal/shaded/lang3/StringUtils.class
```

Beyond entry names, **bytecode references** from the project or other shaded classes pointing to `org.apache.commons.lang3.StringUtils` are rewritten to the corresponding new name. Thus, a program compiled against the original library can still run inside the shaded artifact without changing `import` lines in source code.

You cannot achieve the equivalent result merely by copying class files into a new ZIP folder: type names in the constant pool, method descriptors, field types, and many reference sites must remain consistent with the new binary names.

## 4. When Is Relocation Actually Needed?

### Scenario A — A Library Wants to Carry a Private Dependency Copy

You publish `dev.company:client-sdk` using an internal helper library, yet consumers might use a different helper version. If you bundle helper classes under their **original package**, users may hit duplicate classes on the classpath.

Relocating the helper into:

```text
dev/company/clientsdk/internal/shaded/helper/...
```

reduces the chance a consumer has matching binary names. **Rename the private copy's package**, while keeping the **SDK's public API** stable.

### Scenario B — Framework/Plugin Environments with Shared Classpaths

Plugins for an IDE/server/Maven runtime may share a class loader or delegate classes, causing your bundled dependency to clash with host-provided libraries. Relocation can protect private helpers **if class loader constraints and API boundaries permit**.

However, many frameworks have dedicated plugin class loaders or public SPI classes that must share identity. **Do not relocate public framework packages** as a quick fix: the consumer/host may fail to recognize an interface implementation whose binary name changed.

### Scenario C — Two Different GAV Libraries Carrying Duplicate Classes

For example:

```text
legacy-client.jar -> com/acme/protocol/Codec.class
modern-client.jar -> com/acme/protocol/Codec.class
```

Maven can keep both artifacts because their GAVs differ, yet when bundled, their class paths collide.

**Important:** if both identically named classes are fed into **a single** Shade execution and you write:

```xml
<relocation>
    <pattern>com.acme.protocol</pattern>
    <shadedPattern>dev.lesson.internal.protocol</shadedPattern>
</relocation>
```

then **both input classes matching the pattern can be moved to the exact same output path**, leaving the collision intact. Relocation **does not know how to rename only one library** if both share the same binary name. Typical remedies:

1. Pick the dependency truly needed and drop the redundant artifact if possible.
2. If both copies are mandatory, **pre-shade one library into a relocated artifact first**, publish it under managed coordinates, and then have the consumer depend on both the original and the relocated artifact.
3. Or design isolation via separate class loader/module boundaries when needed.

Two-stage model:

```text
legacy-client-source + legacy dependencies
            |
            v
    Build private artifact
    relocation: com.acme.protocol
           -> dev.company.internal.legacy.protocol
            |
            v
    publish relocated-client artifact
            |
            +-----------------------+
                                    |
modern-client (original namespace) |
            |                       |
            +----------+------------+
                       |
                       v
                  final app
       (two distinct binary namespaces)
```

Ensure **all bytecode/API/metadata tied to the legacy artifact are rewritten appropriately**, and that the published output does not pull the unrelocated dependency back in through its POM.

## 5. What Does Relocation Change and What Doesn't It Change?

A valid relocation typically affects:

- **Class entry names** inside the shaded ZIP (`org/example/A.class` → `internal/example/A.class`).
- **Binary class names** in bytecode along with corresponding symbolic references.
- Type descriptors/signatures supported by the bytecode remapper.
- Certain resource metadata via compatible transformers.

However, **do not assume** relocation automatically rewrites all data outside bytecode:

| Item | Remaining Risk | How to Verify |
| --- | --- | --- |
| `Class.forName("org.example.Plugin")` | Dynamic string class names, concatenated strings, or config-loaded names may not remap properly | Test reflection paths; inspect strings/configs and the Shade version used |
| `ServiceLoader` / `META-INF/services` | Service file paths/provider class names need merging/relocation | Use `ServicesResourceTransformer` and test `ServiceLoader.load(...)` |
| Spring/XML/YAML/JSON/Properties configs | May contain original FQCNs as plain text | Inspect resource files, framework startup/smoke tests |
| JNI, native libraries | Symbol names or resource loader paths may depend on original packages | Test native calls; avoid relocation if JNI is incompatible |
| Serialization / persisted class names | `serialVersionUID`/binary type name or serialized format may change | Check backward compatibility and long-lived persisted data |
| Public API types | Compile/runtime clients expect types in original packages | Keep public API separate from private shaded dependencies |
| Signed JAR signature metadata | `META-INF/*.SF`, `*.DSA`, `*.RSA` signatures become invalid after byte edits | Strip signature metadata on shaded output where appropriate, verify compliance/licenses |
| JPMS `module-info.class` | Module names, exports/opens/uses/provides may break | Evaluate module path, test with `java --module-path` or consider avoiding Shade |
| Multi-release JARs | Classes under `META-INF/versions/*` must be handled consistently | Verify target JDK, Shade version, output JAR entries |
| Hard-coded resource paths | `getResource("org/example/config.xml")` may still point to the old path | Test resource lookups after shading |

Depending on Shade version, some string constants are remapped; **that is not a promise that every dynamic string or arbitrary resource is rewritten**. Always test the final artifact.

## 6. Configuring `<relocations>` in Maven Shade Plugin

Core configuration:

```xml
<relocations>
    <relocation>
        <pattern>org.apache.commons.lang3</pattern>
        <shadedPattern>dev.lesson.internal.shaded.lang3</shadedPattern>
    </relocation>
</relocations>
```

Meaning:

- `pattern`: source package prefix to move.
- `shadedPattern`: target namespace.
- Multiple `<relocation>` entries can be added as needed.
- `<includes>` and `<excludes>` can limit scope so certain classes are left unmoved.
- The shader rewrites class file paths and bytecode references to keep loading/linking working after moving.

**Do not choose a target namespace that collides with public packages or another dependency's namespace.** Use a project-owned prefix, e.g., `dev.company.product.internal.shaded`, and keep that private package inside artifacts that do not require consumers to import it directly.

### Example Relocating Only Part of a Package

```xml
<relocations>
    <relocation>
        <pattern>com.example.utility</pattern>
        <shadedPattern>dev.company.internal.utility</shadedPattern>
        <excludes>
            <exclude>com.example.utility.publicapi.*</exclude>
        </excludes>
    </relocation>
</relocations>
```

This is an **illustrative snippet**, not used in the complete demo because the demo uses Commons Lang3. Classes matching `com.example.utility.publicapi.*` can stay in the original package; verify **reference compatibility from relocated classes to excluded classes**. Excluding a few public classes improperly can produce inconsistent API boundaries.

### Practical Rules for Choosing `pattern`

- **Relocate a specific dependency package**, instead of `<pattern>com</pattern>` or `<pattern>org</pattern>`.
- Do not relocate standard Java classes like `java.*`, `javax.*`, or `jakarta.*` just to dodge version errors.
- Avoid relocating logging API packages or public SPIs if host/consumers must share exact class identity.
- If a library has multiple distinct packages, map out the entire dependency tree before choosing patterns.
- Always inspect the final build with `jar tf` and run runtime tests; seeing `BUILD SUCCESS` alone is not enough.

## 7. Runnable Java 17 Example: Relocating Apache Commons Lang in an Uber JAR

The following example **demonstrates successful relocation**, **without intentionally fabricating a real class collision**. We use `org.apache.commons:commons-lang3:3.14.0` because its `StringUtils` class is easy to observe.

Objective:

```text
Before shade:
  Java source imports org.apache.commons.lang3.StringUtils
  Dependency JAR contains org/apache/commons/lang3/StringUtils.class

After shade:
  Output JAR contains
    dev/lesson/app/Main.class
    dev/lesson/internal/shaded/lang3/StringUtils.class

  Main.class references relocated StringUtils in bytecode
  java -jar ... works without an external commons-lang3 JAR
```

### 7.1. Requirements

- JDK 17+.
- Maven 3.x compatible with the declared plugin versions.
- Access to Maven Central or a repository manager/mirror to download Maven plugins and Commons Lang3.
- Execute commands from inside the project directory.

### 7.2. Project Structure

```text
shade-relocation-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── dev/
                └── lesson/
                    └── app/
                        └── Main.java
```

You only need to create two files: `pom.xml` and `src/main/java/dev/lesson/app/Main.java`. The `target/` directory and shaded JAR will be created by Maven during build.

### 7.3. Complete POM — `shade-relocation-lab/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.lesson</groupId>
    <artifactId>shade-relocation-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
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
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-shade-plugin</artifactId>
                <version>3.6.2</version>
                <executions>
                    <execution>
                        <id>create-relocated-jar</id>
                        <phase>package</phase>
                        <goals>
                            <goal>shade</goal>
                        </goals>
                        <configuration>
                            <createDependencyReducedPom>true</createDependencyReducedPom>
                            <minimizeJar>false</minimizeJar>

                            <relocations>
                                <relocation>
                                    <pattern>org.apache.commons.lang3</pattern>
                                    <shadedPattern>dev.lesson.internal.shaded.lang3</shadedPattern>
                                </relocation>
                            </relocations>

                            <filters>
                                <filter>
                                    <artifact>*:*</artifact>
                                    <excludes>
                                        <exclude>META-INF/*.SF</exclude>
                                        <exclude>META-INF/*.DSA</exclude>
                                        <exclude>META-INF/*.RSA</exclude>
                                    </excludes>
                                </filter>
                            </filters>

                            <transformers>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                                    <mainClass>dev.lesson.app.Main</mainClass>
                                </transformer>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
                            </transformers>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

Systematic explanation:

1. `packaging=jar`: default lifecycle invokes the JAR Plugin in the `package` phase to build the basic project JAR.
2. Shade Plugin has its own execution also in `package`, bundling project classes and dependencies into the shaded JAR.
3. `<relocation>` shifts `org.apache.commons.lang3` to the private namespace `dev.lesson.internal.shaded.lang3`.
4. `<minimizeJar>false</minimizeJar>` keeps classes not determined to be unused; a conservative choice while testing relocation.
5. `ManifestResourceTransformer` writes `Main-Class: dev.lesson.app.Main` for the executable JAR.
6. `ServicesResourceTransformer` supports `META-INF/services` files if any dependency uses `ServiceLoader`; in this simple example it is not the primary focus.
7. `filters` drop **signature metadata** that becomes invalid when JAR inputs are modified; **do not arbitrarily delete** `LICENSE`, `NOTICE`, or required legal metadata.
8. `createDependencyReducedPom=true` lets the plugin generate a POM reducing embedded dependencies, useful when publishing a shaded artifact so consumers do not accidentally pull unshaded copies. By default, the plugin can create `dependency-reduced-pom.xml` in the project `basedir`; manage this build output appropriately.
9. No separate `outputFile` is set in the demo; thus under standard configuration Shade Plugin **replaces the main artifact with the shaded JAR**, so `install/deploy` uses the shaded artifact. If `outputFile` or an attached classifier is configured, artifact semantics change—see section 12.

**Specific note on signatures:** stripping signature metadata on shaded files **does not mean** you may bypass your organization's signature/provenance policies. When source authentication is required, verify upstream checksums/signatures **before shading**, follow supply-chain policy, and re-sign the release artifact via an authorized pipeline.

### 7.4. Java Source — `src/main/java/dev/lesson/app/Main.java`

```java
package dev.lesson.app;

import org.apache.commons.lang3.StringUtils;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("RESULT=" + StringUtils.capitalize("hello maven"));
        System.out.println("CLASS=" + StringUtils.class.getName());
    }
}
```

Because the project compiles against the original dependency, the `import` in source code **stays `org.apache.commons.lang3.StringUtils`**. Shade Plugin runs **after compilation**, so the final bytecode in the uber JAR is rewritten to point to the relocated class.

**After shading, we expect `StringUtils.class.getName()` to return the new namespace.** That is a more direct verification than merely reading `shade:shade` logs.

### 7.5. Build

At the project root:

```bash
mvn -version
mvn -B -ntp clean package
```

Once Maven resolves plugins/dependencies and the compiler/shader succeed, the expected primary file is:

```text
target/shade-relocation-lab-1.0.0.jar
```

Depending on Shade configuration, Maven may retain the pre-shading JAR under a name like `target/original-shade-relocation-lab-1.0.0.jar`. **Do not mistakenly use the `original` JAR** and conclude relocation had no effect.

The plugin may also generate `dependency-reduced-pom.xml` at the project root. This file pertains to publication metadata; do not hand-edit the original POM solely because this output appeared. When changing policy, confirm which file is used during `install`/`deploy`.

### 7.6. Inspecting JAR Entry Paths

Linux/macOS (Bash):

```bash
jar tf target/shade-relocation-lab-1.0.0.jar | grep 'StringUtils.class'
```

The goal is to see the entry:

```text
dev/lesson/internal/shaded/lang3/StringUtils.class
```

Verify the class under the old package is no longer present under the same name:

```bash
jar tf target/shade-relocation-lab-1.0.0.jar | grep '^org/apache/commons/lang3/StringUtils.class$'
```

**No output** from the second check is expected. In Bash, `grep` returns exit code 1 when nothing matches; that does not mean the Maven build failed.

Windows PowerShell:

```powershell
jar tf target\shade-relocation-lab-1.0.0.jar | Select-String 'StringUtils.class'
jar tf target\shade-relocation-lab-1.0.0.jar | Select-String '^org/apache/commons/lang3/StringUtils.class$'
```

Do not treat `jar tf` alone as the whole check: you must also prove **`Main.class` references the new binary name**, and that runtime actually works.

### 7.7. Inspecting Bytecode References with `javap`

```bash
javap -classpath target/shade-relocation-lab-1.0.0.jar -c dev.lesson.app.Main
```

In the disassembly, look for references to:

```text
dev/lesson/internal/shaded/lang3/StringUtils
```

The exact text may appear in comments/method invocations of `javap -c`; this is **the substring to look for**, not the full fixed-order output. After shading, `Main`'s bytecode must point to the relocated `StringUtils`.

**Why is this step necessary?** Moving a ZIP entry path without updating references would make the JVM still look for `org.apache.commons.lang3.StringUtils` and fail. Shade Plugin performs bytecode rewriting, so practice must verify both class paths and references.

### 7.8. Running the Executable JAR

```bash
java -jar target/shade-relocation-lab-1.0.0.jar
```

**Exact stdout from `Main.main` on success:**

```text
RESULT=Hello maven
CLASS=dev.lesson.internal.shaded.lang3.StringUtils
```

Explanation:

- `StringUtils.capitalize("hello maven")` capitalizes the first letter to `Hello maven`.
- `StringUtils.class` is a class literal updated in bytecode to point to the relocated type.
- `Class.getName()` returns the new binary name `dev.lesson.internal.shaded.lang3.StringUtils`.

The application does not need an extra Commons Lang JAR passed via `-cp` because the dependency's bytecode is bundled inside the shaded JAR under the new namespace. If you do not see `CLASS=...shaded...`, verify you are running the shaded file rather than `original-*.jar`, check `<relocations>`, and inspect Maven logs.

### 7.9. Distinguishing Build Output from Execution Tests

A successful `mvn package` proves the plugin ran through packaging, **not that every reflection/`ServiceLoader` path works**. Actually running `java -jar` is the minimal smoke test. For apps with `ServiceLoader`, configs, native code, or JPMS, corresponding integration tests are needed.

The demo above imports a single simple dependency, so relocation checks produce clean output. It **does not prove** a scenario where two incompatible versions were reconciled; real conflict scenarios need dedicated tests matching the dependency graph and consumer classpath.

## 8. Configuring Which Artifacts Enter the Shaded JAR

Shade Plugin has two easily confused mechanisms:

- **`artifactSet`**: selects or excludes **dependency artifacts** by coordinate patterns.
- **`filters`**: selects or excludes **entries/files** inside individual artifacts.

Example configuration fragment for a Shade plugin:

```xml
<configuration>
    <artifactSet>
        <includes>
            <include>org.apache.commons:commons-lang3</include>
        </includes>
    </artifactSet>
    <relocations>
        <relocation>
            <pattern>org.apache.commons.lang3</pattern>
            <shadedPattern>dev.lesson.internal.shaded.lang3</shadedPattern>
        </relocation>
    </relocations>
</configuration>
```

This is only a **configuration fragment**. It aims to bring the Commons Lang3 dependency into the shaded output; evaluate whether the project has other runtime dependencies, since dropping them from the uber JAR can cause `java -jar` to miss classes.

**Do not confuse them:** `artifactSet` decides which artifacts' classes/resources enter the output, while `relocations` determines the package namespace of matching classes **after content selection**. A relocation rule **does not re-add** an artifact that `artifactSet` excluded.

### Example Filter Avoiding Invalid Signature Metadata

```xml
<filters>
    <filter>
        <artifact>*:*</artifact>
        <excludes>
            <exclude>META-INF/*.SF</exclude>
            <exclude>META-INF/*.DSA</exclude>
            <exclude>META-INF/*.RSA</exclude>
        </excludes>
    </filter>
</filters>
```

However, **wrong filters can drop important files**: `META-INF/services`, Spring auto-configuration metadata, `module-info.class`, XML descriptors, or license notices. When shading a complex library, start with minimal documented filters and test.

### Do Not Use `minimizeJar` to "Fix" Conflicts Before Understanding the Graph

`<minimizeJar>true</minimizeJar>` attempts to strip unused classes based on bytecode/reference reachability analysis. Yet classes invoked via reflection, `ServiceLoader`, DSL/config files, or native code may go undetected.

**Workflow:** get shading/relocation working first with `minimizeJar=false`, run functional/integration tests, and only then try optimizing and diffing artifacts. If the app throws `ClassNotFoundException` after optimization, review entry points/dynamic load paths and consider disabling minimization.

## 9. Resource Collisions and Transformers

Even after class packages differ, bundling multiple JARs can collide on resource entries. Examples:

```text
META-INF/services/com.example.spi.Converter
META-INF/spring.factories
META-INF/plexus/components.xml
META-INF/LICENSE
META-INF/NOTICE
application.properties
logging.properties
```

There is no "keep the first file" rule that works for every type of metadata. A resource listing providers usually needs **merging**, while an application config file may need **intentional precedence** or **renaming**.

### 9.1. ServiceLoader: When `ServicesResourceTransformer` Is Needed

A library using Java `ServiceLoader` may contain:

```text
META-INF/services/com.example.spi.Converter
```

Contents:

```text
com.example.impl.JsonConverter
com.example.impl.XmlConverter
```

If relocation renames the service interface or provider classes, **descriptor paths and implementation names must also match**. If multiple dependencies share the same service filename, their contents must be merged so no provider is lost.

Shade configuration:

```xml
<transformers>
    <transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
</transformers>
```

This transformer handles merging `META-INF/services` entries and rewriting relocated class names appropriately. Nevertheless, **actually testing `ServiceLoader.load(MyService.class)` remains mandatory** if the app relies on SPI, especially when public API/shared class loaders could cause type identity mismatches.

**Avoid relocating a public service interface** that the host runtime uses to look up providers if the host side is not shifted to the matching namespace. You can relocate only private helper implementations or use another plugin isolation design.

### 9.2. Manifest and Executable Shaded JARs

For `java -jar`, Shade can use:

```xml
<transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
    <mainClass>dev.lesson.app.Main</mainClass>
</transformer>
```

Without a proper main entry point, the shaded JAR may have all classes yet `java -jar` fails with `no main manifest attribute`. Do not confuse manifest errors with relocation.

### 9.3. Properties, XML, and Framework Metadata

Some resources should be merged syntactically rather than by naive concatenation:

- `META-INF/spring.factories`/Spring auto-configuration metadata have specific rules depending on framework/version.
- `META-INF/plexus/components.xml` has a transformer for Plexus descriptors.
- `META-INF/services` has the service transformer.
- Properties files may have key conflicts, ordering, or precedence rules.
- JSON/XML/YAML files registering class names need migration per framework rules.

Shade provides `AppendingTransformer`, `XmlAppendingTransformer`, `ComponentsXmlResourceTransformer`, and other transformers. **Do not apply a transformer just because its name sounds similar**; read the documentation for your exact version and test actual startup/features.

## 10. Duplicate Classes: Read Warnings Instead of Blindly Suppressing Them

Shade may warn along the lines of:

```text
... has detected that some files are present in two or more JARs.
When this happens, only one copy of the file is written into the uber jar.
```

This is a **typical illustrative message**, not a guarantee that logs have identical wording in every version. What matters is finding the **colliding class/resource paths** and the list of input artifacts containing them.

### Workflow to Locate the Conflict Source

1. Run `mvn dependency:tree` to inspect the actual graph.
2. Check Shade logs to see which artifacts are included in output.
3. For a suspected duplicate class, inspect `jar tf path/to/lib-a.jar` and `jar tf path/to/lib-b.jar`.
4. If duplication comes from **different versions of the same library**, first use dependency mediation/management to unify the version.
5. If duplication comes from **two artifacts with different GAVs** and both must exist, consider pre-shading one artifact or classloader isolation.
6. If metadata/resources collide, pick intentional transformers/filters.
7. Rebuild and test the final output. **Do not merely hide warnings**.

### Diagnostic Commands

```bash
mvn -B -ntp dependency:tree
mvn -B -ntp dependency:tree -Dverbose
mvn -B -ntp clean package
jar tf target/shade-relocation-lab-1.0.0.jar
```

Note that `dependency:tree -Dverbose` depends on plugin version/capabilities; if exact behavior is needed, invoke the goal with fully qualified coordinates/version:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
```

These commands inspect the Maven graph and output files; **they are not guaranteed to list every embedded class** if a dependency already bundles third-party classes inside its own JAR.

### "Duplicate Class" Differs from "Duplicate Resource"

- Two classes with the same binary name: only one definition is kept in the same class loader context, risking linkage/runtime errors.
- Two `META-INF/services/...` files: normally need merging of provider lists.
- Two `LICENSE`/`NOTICE` files: must preserve legal obligations, do not delete arbitrarily.
- Two configs using the same key/file path: must understand framework precedence or change resource paths.
- Two native libs sharing a filename: can cause OS/architecture loading failures.

**Do not resolve a duplicate `META-INF/LICENSE` warning using class package relocation**; those are two completely different kinds of conflicts.

## 11. Relocation and Public API: The Most Important Boundary for Libraries

Suppose a public SDK method has the signature:

```java
public org.apache.commons.lang3.tuple.Pair<String, String> transform();
```

This is an **illustrative method signature**, not a standalone source class. If Shade relocates `org.apache.commons.lang3` in the SDK's public binary API to `dev.company.internal.shaded.lang3`, consumers compiling against the expected API may become incompatible. You have changed the **binary signature**, no longer merely swapping a private implementation library.

Better design:

- Keep public APIs using Java platform types or the SDK's own domain API types.
- Hide implementation dependencies inside private/internal classes.
- Only relocate implementation dependencies when they do not leak through public signatures.
- Write consumer compatibility tests using an external project building against the SDK to verify the real public API.
- Use semantic versioning whenever a relocation change alters the API/ABI.

**Relocation is not always a transparent change to library users.** For a standalone executable application, private classes are easier to relocate because no external consumer compiles against the artifact's API.

## 12. Publishing Shaded Artifacts and Dependency-Reduced POMs

When Shade bundles dependency classes into the output JAR, if the published POM still lists the original dependency as a **transitive runtime dependency**, consumers may download an extra **unshaded** copy of that library, causing conflicts or bloating the classpath.

That is why Shade provides a mechanism to generate a **dependency-reduced POM**:

```xml
<createDependencyReducedPom>true</createDependencyReducedPom>
```

This is a Shade Plugin setting. Under the appropriate default mode, it can generate `dependency-reduced-pom.xml` to omit bundled dependencies from the dependency metadata used on publish. **Do not think of it as "deleting every dependency in the project"**: it still depends on filters, `optional`/`runtime`/`provided` scopes, exclusions, and actual shading decisions.

### Should the Shaded Artifact Replace Main or Attach a Classifier?

Common styles:

| Configuration | Effect |
| --- | --- |
| Default Shade, no `outputFile`/custom classifier | Normally replaces the main artifact with the shaded output |
| `shadedArtifactAttached=true` and `shadedClassifierName=shaded` | Attaches the shaded artifact as a secondary artifact with classifier instead of only replacing main |
| Custom `outputFile` | Writes output to the specified file; per Shade docs, does not automatically replace main or attach classifier via the default path |
| `createDependencyReducedPom=true` | Generates a reduced POM so metadata matches embedded dependencies |

Do not assume "setting classifier `shaded` makes every consumer automatically pick the shaded variant". Consumers must explicitly depend on the right artifact/classifier, or the project must publish the main artifact according to the intended strategy.

### Avoid Arbitrarily Changing the POM Path/Name

Per plugin documentation, `dependencyReducedPomLocation` has side effects on `basedir` for subsequent executions. Do not set an arbitrary path just to keep `dependency-reduced-pom.xml` out of root without understanding your plugin version's behavior.

If a repository needs consistent consumer metadata, test:

- `mvn clean install` in a sandbox.
- A fresh consumer project resolving the installed artifact.
- `mvn dependency:tree` on the consumer.
- Checking which main/classifier actually gets downloaded and confirming the classpath has no unexpected unshaded copy.
- Running a consumer smoke test against the published artifact, not just the project workspace.

## 13. Reflection, Serialization, JPMS, and Tricky Edge Cases

### 13.1. Reflection and String Class Names

If code calls:

```java
Class<?> type = Class.forName("org.apache.commons.lang3.StringUtils");
```

that is an **illustrative statement**. Some Shade versions support remapping **string constants**, yet **there is no guarantee** a dynamically concatenated class string, or one loaded from a database/JSON config or CLI argument, will be rewritten. If a real app relies on reflection, test the full workflow and either adjust config/loader code or avoid relocating that package.

Do not take `StringUtils.class.getName()` working in the demo as proof that `Class.forName("...")` works with every kind of input.

### 13.2. Serialization and Persistent Data

Binary class names can appear in Java serialization streams or persisted metadata. After relocation, deserializing old data may fail because the class name changed. Evaluate data compatibility before putting a shaded class into disk/network protocols or public APIs.

### 13.3. JPMS Module Path

Maven Shade is typically used in **classpath/uber JAR** setups. If an app uses the Java Platform Module System and `module-info.class`, relocation can affect `exports`/`opens`/`uses`/`provides`, module names, and split-package checks. Do not assume running:

```bash
java -jar target/shade-relocation-lab-1.0.0.jar
```

is equivalent to:

```bash
java --module-path target/shade-relocation-lab-1.0.0.jar --module module.name
```

`module.name` is just illustrative; module path invocation requires valid module metadata and a matching main class. With JPMS, review operational goals before deciding between Shade, Maven JLink Plugin, or other module packaging.

### 13.4. Multi-Release and Binary Compatibility

A multi-release JAR has classes targeting different JDKs under `META-INF/versions/N`. When shading, check whether input artifacts use this layout, whether the plugin version handles it properly, and run runtime tests across target JDKs. Warnings about `module-info.class` or multi-release JARs should not be blindly stripped with filters without understanding the consequences.

### 13.5. Signed JARs, Licensing, and Supply Chain

Merging and rewriting JARs changes bytes, meaning original signature metadata no longer proves integrity of the output. Filters in the demo help prevent conflicting signature metadata errors, yet organizations still must:

- Verify input artifacts from trusted repositories.
- Preserve `LICENSE`/`NOTICE` per legal obligations.
- Record SBOM/dependency provenance, even when packages are relocated.
- Scan vulnerabilities against **original dependency origins**; renaming a package does not patch vulnerabilities.
- Re-sign/checksum the release artifact per policy.

**Relocation is not a security measure to hide outdated libraries or eliminate CVEs.** It only changes namespaces in certain bytecode classes/resources.

## 14. When Should You Not Relocate?

Do not treat relocation as an automatic reflex for every dependency conflict:

- Dependencies can be upgraded to compatible versions and resolved via `dependencyManagement`.
- Consumers need to use the dependency's own public API types.
- The library relies on uncontrollable reflection/JNI/serialization/configuration.
- Strict JPMS module path rules apply and relocation breaks module descriptors.
- A dependency must be shared between host and plugin via class identity.
- Two input JARs already contain the same FQCN and you have not isolated the artifact to relocate before merging.
- Shading breaks resource metadata/`ServiceLoader` providers in ways that cannot be fixed/tested.
- You only need a distribution ZIP containing separate JARs; Assembly Plugin can be simpler and more transparent.

A conflict warning can signal an **unhealthy dependency graph**. Fixing it cleanly at the dependency/model level is the preferred option whenever feasible.

## 15. Pre-Release Relocation Verification Workflow

### Step 1 — Verify the Dependency Graph

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
```

Identify which dependency actually provides the class to relocate. If two distinct dependencies both ship the same FQCN, do not let a final relocation merge both into the same namespace.

### Step 2 — Inspect Effective Plugin Configuration

```bash
mvn help:effective-pom
```

Look for `maven-shade-plugin`, `relocations`, `filters`, `artifactSet`, `transformers`, `minimizeJar`, and `createDependencyReducedPom`. Parent `pluginManagement` can influence versions/configs; inspect the **right module**.

### Step 3 — Clean Build

```bash
mvn -B -ntp clean package
```

Use `clean` so stale outputs do not mask bugs. Check Shade logs for duplicate entries, artifact includes/excludes, or warnings.

### Step 4 — Inspect Class Entries

```bash
jar tf target/shade-relocation-lab-1.0.0.jar
```

Look for the new namespace and verify the old namespace no longer holds the relocated classes. Cross-check service descriptors and required resource files.

### Step 5 — Inspect Bytecode References

```bash
javap -classpath target/shade-relocation-lab-1.0.0.jar -c dev.lesson.app.Main
```

Verify references in `Main.class` point to the relocated class.

### Step 6 — Run the Executable JAR and Test Dynamic Features

```bash
java -jar target/shade-relocation-lab-1.0.0.jar
```

For the demo, expect:

```text
RESULT=Hello maven
CLASS=dev.lesson.internal.shaded.lang3.StringUtils
```

For real applications, add `ServiceLoader` smoke tests, reflection, config loading, JNI/native, framework startup tests, and serialized data backward-compatibility tests where relevant.

### Step 7 — Verify Consumer/Published Metadata

```bash
mvn -B -ntp clean install
```

In a **separate consumer project**, resolve the newly installed artifact and run code using the public API; inspect the dependency tree to catch any unshaded copies being pulled in.

### Step 8 — Compare Runtime Environments

Test on supported JDK 17+ versions, expected classpath/module-path setups, proper container/CI runtimes, and real release artifact paths. Do not only run against `target/classes` because `target/classes` holds **unshaded bytecode** and does not prove the output JAR was rewritten properly.

## 16. Class/Package Conflict Diagnostic Table

| Symptom | Possible Cause | How to Investigate/Fix |
| --- | --- | --- |
| `NoSuchMethodError` after merging JARs | Loaded a class version different from compile API | Find binary class name, dependency tree, duplicate JAR entries |
| `ClassNotFoundException` with original package name | Reflection/config uses old name after relocation | Check FQCN strings, resource metadata, loader code |
| `NoClassDefFoundError` with new package name | Relocated class or its dependency not embedded/loaded | Check `jar tf`, filters, `artifactSet`, `javap` bytecode refs |
| `ServiceConfigurationError` | Missing/wrong `META-INF/services`, provider relocated without matching descriptor | Use `ServicesResourceTransformer` and test `ServiceLoader` |
| Maven Shade warns overlapping classes | Multiple inputs share the same entry path | Inspect input JARs, exclude duplicate or pre-shade one artifact first |
| Duplicate class still exists after relocation | Both inputs were relocated to the same output name | Adjust architecture/separate pre-shade; shared pattern does not distinguish input artifacts |
| `NoSuchFieldError` in consumer | Public API binary signature/field type changed or version mismatch | Check public API and compatibility tests |
| `SecurityException: Invalid signature file digest` | Old JAR signatures invalidated by modified bytes | Review signature filters and artifact signing policy |
| `ClassNotFoundException` when `minimizeJar=true` | Dynamically/reflectively loaded class was dropped | Disable minimize or set `entryPoints`, and test |
| `java -jar` reports no main manifest | Missing `ManifestResourceTransformer`/valid `mainClass` | Read `META-INF/MANIFEST.MF`, check main class |
| `java -jar` works yet `java --module-path` fails | Module descriptors/classpath vs JPMS differ | Check `module-info`, module names, exports/opens, packaging |
| Consumer pulls original library too | Published POM not reduced or wrong classifier | Inspect reduced POM and consumer dependency tree |
| `original-*.jar` still holds old package | Inspecting the pre-Shade JAR by mistake | Run the right main shaded artifact |
| App misses XML/JSON config after shade | Resource conflict/filter or hard-coded path | Check resources, transformers, tests |
| Vulnerability scanner misses lib after relocation | Package renamed yet origin dependency still exists | Maintain SBOM, provenance, scan by artifact origin |

### Use Debug Logs Only When Necessary

```bash
mvn -B -ntp -e clean package
mvn -B -ntp -X clean package
```

`-e` prints stack traces; `-X` prints extensive resolution/shading details and may expose repository URLs, local paths, system properties, or sensitive data. Use only in authorized environments and **redact sensitive information** before sharing.

## 17. Self-Check Questions

**Q1:** Relocation only renames directories inside the JAR without modifying bytecode?

**A:** False. Shade Plugin rewrites class entries **and** bytecode symbolic references so classes can link under the renamed namespace.

**Q2:** Maven has two versions of the same GAV in the dependency graph. Does final relocation automatically let the app use both?

**A:** No. Maven dependency mediation normally resolves only one version per artifact key. Keeping both copies requires a separate design, such as pre-shading one dependency into its own artifact/namespace before consuming it.

**Q3:** Two JARs with different GAVs both contain `com.acme.Parser`. Will one relocation `com.acme -> internal.acme` in the final uber JAR safely keep both?

**A:** No. Both classes may be moved to the **exact same output path `internal/acme/Parser.class`**, keeping the collision intact. You must drop the redundant one or isolate each dependency prior to merging.

**Q4:** The POM has `<relocation>org.apache.commons.lang3 -> dev.lesson.internal.shaded.lang3</relocation>`. Must we edit `import org.apache.commons.lang3.StringUtils` in the demo Java source before building?

**A:** Not with Shade in the `package` phase. Source compiles against the original dependency; Shade rewrites bytecode after compilation.

**Q5:** `ServiceLoader` fails to find a provider after shading. What should be checked?

**A:** `META-INF/services` paths/provider names, `ServicesResourceTransformer`, public SPI interface identity, and relocated classes. Run a `ServiceLoader` test instead of relying only on build success.

**Q6:** Does Assembly `jar-with-dependencies` support `<relocations>` like Shade?

**A:** No. Assembly offers basic uber JAR support, while bytecode package relocation belongs to Shade's feature set.

**Q7:** Does `mvn clean package` succeeding prove public SDK API compatibility after relocation?

**A:** No. API signatures may have been rewritten; consumer compatibility tests and checks of actual binary names are required.

**Q8:** Should `minimizeJar=true` be enabled immediately when trying to fix a class conflict?

**A:** No. Minimization can strip classes used via reflection/SPI. First understand the conflict, pick the right artifacts/relocation, and test with `minimizeJar=false`.

**Q9:** Does relocation eliminate CVE risks in Commons Lang3?

**A:** No. Renaming a package does not patch vulnerable behavior; you must upgrade the dependency version, track SBOMs, and scan original origins.

**Q10:** In the demo, what does `java -jar` printing `CLASS=dev.lesson.internal.shaded.lang3.StringUtils` prove?

**A:** It proves the program's class literal references the new namespace in shaded bytecode and the class loaded successfully; it does not prove all reflection/config/`ServiceLoader` cases are handled.

## 18. Checklist Before Finalizing Shade Relocation

- [ ] Identified the root cause: same GAV different version, duplicate class across GAVs, resource conflict, or module issue?
- [ ] Tried simpler solutions first: upgrading dependencies, BOM/`dependencyManagement`, exclusions.
- [ ] Know which JARs actually enter Shade output (`artifactSet`).
- [ ] Chose a specific `pattern` and a project-owned `shadedPattern` that does not touch public APIs.
- [ ] Not relocating two conflicting inputs into the same output binary name.
- [ ] If two libraries with overlapping packages must be used, designed a pre-shaded artifact or appropriate class loader boundary.
- [ ] Pinned Shade Plugin version and checked Maven/JDK compatibility.
- [ ] `Main-Class` is correct if an executable JAR is needed.
- [ ] `ServicesResourceTransformer` is present when dependencies use `ServiceLoader`.
- [ ] Audited resources (Spring/Plexus/properties/JSON/XML) and hard-coded FQCN paths.
- [ ] Did not delete `LICENSE`/`NOTICE` or obscure provenance/security policy.
- [ ] Handled signature metadata of rewritten inputs according to policy.
- [ ] `minimizeJar` enabled only after testing dynamic class loading.
- [ ] `createDependencyReducedPom`/classifier/`outputFile` designed according to how the artifact is published.
- [ ] Verified with `jar tf` that new packages appear and old packages do not remain unexpectedly.
- [ ] Used `javap -c` to verify bytecode references were rewritten.
- [ ] Ran `java -jar` on the final shaded artifact rather than `target/classes`.
- [ ] Tested reflection, `ServiceLoader`, configs, serialization, native/JNI, JPMS where used by the project.
- [ ] Ran consumer tests if the shaded artifact is a public library.
- [ ] Checked consumer dependency tree so unshaded copies are not pulled unnecessarily.
- [ ] Kept SBOM/vulnerability scans tied to original dependencies, never treating relocation as a security patch.

**Conclusion:** **Maven Shade relocation** is a mechanism that renames the **binary namespace of bundled classes** to create a private dependency copy and reduce classpath conflicts. It is effective when placed at the **right artifact and public API boundaries**, combined with resource transformers and runtime tests. **Assembly** focuses on bundling/packaging distributions, not replacing Shade relocation. For real conflicts between identically named classes, inspect the dependency graph and each artifact's build before writing a rewrite rule; **applying one relocation across two colliding copies may merely move the collision to a new name**.

## Official Documentation

- [Apache Maven Shade Plugin — Introduction](https://maven.apache.org/plugins/maven-shade-plugin/)
- [Maven Shade Plugin 3.6.2 — Relocating Classes](https://maven.apache.org/plugins/maven-shade-plugin/examples/class-relocation.html)
- [Maven Shade Plugin — Resource Transformers](https://maven.apache.org/plugins/maven-shade-plugin/examples/resource-transformers.html)
- [Maven Shade Plugin — Executable JAR](https://maven.apache.org/plugins/maven-shade-plugin/examples/executable-jar.html)
- [Maven Shade Plugin — Selecting Contents for Uber JAR](https://maven.apache.org/plugins/maven-shade-plugin/examples/includes-excludes.html)
- [Maven Shade Plugin — shade:shade Parameters](https://maven.apache.org/plugins/maven-shade-plugin/shade-mojo.html)
- [Apache Maven Assembly Plugin — Introduction](https://maven.apache.org/plugins/maven-assembly-plugin/)
- [Maven Assembly Plugin — Predefined Descriptors](https://maven.apache.org/plugins/maven-assembly-plugin/descriptor-refs.html)
- [Apache Maven — Introduction to Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Java 17 — Java Virtual Machine Specification: Classes and Linking](https://docs.oracle.com/javase/specs/jvms/se17/html/index.html)
- [Java 17 — JAR File Specification](https://docs.oracle.com/en/java/javase/17/docs/specs/jar/jar.html)
