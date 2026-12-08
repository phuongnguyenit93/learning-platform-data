# Migrating Manual JAR Management to Versioned Dependencies in Apache Ant

## 1. The Problem: A `lib/` Directory Full of JARs Without a Dependency Contract

Many Java projects using **Apache Ant** start by manually downloading `.jar` files, copying them into `lib/`, and configuring `<javac>`, `<java>`, or `<jar>` to consume the entire directory. This approach is easy to start with but hard to control as the project grows: a file can be replaced without changing its name, a library may require multiple accompanying JARs, or two developers may end up using two different sets of JARs.

Legacy configuration example:

```xml
<project name="legacy-ant" default="compile" basedir=".">
    <property name="classes.dir" location="build/classes"/>

    <path id="legacy.classpath">
        <fileset dir="lib">
            <include name="**/*.jar"/>
        </fileset>
    </path>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="src/main/java"
               destdir="${classes.dir}"
               classpathref="legacy.classpath"
               includeantruntime="false"/>
    </target>
</project>
```

That `build.xml` only knows about **the JAR bytes currently sitting on disk**; it does not know the publisher, version, download source, or dependency relationships of each JAR. If `lib/` contains `commons-lang3.jar`, a reader cannot tell which release it is without documentation and checksums.

The migration goal is to replace an undocumented set of files with **dependencies that have coordinates, versions, usage scopes, and defined repositories**. In the Java ecosystem, coordinates typically take the form:

```text
group / organisation  +  artifact / module  +  version
org.apache.commons        commons-lang3        3.14.0
junit                     junit                4.13.2
```

In Apache Ivy, the corresponding parts are normally named `org`, `name`, and `rev`. During a build, a resolver fetches the artifact for these coordinates from a Maven/Ivy repository and resolves transitive dependencies if declared in the package metadata.

After migration, the repository should answer: **Which libraries does the project depend on? Which versions? Are they needed for compilation, runtime, or testing? Which repository supplies them? How can changes be verified?**

## 2. Migration Goal and Scope

For projects continuing to use Ant, a common choice is **Apache Ivy**: Ivy handles dependencies while Ant keeps orchestrating targets, compilation, tests, and packaging. This is a low-disruption migration path because it does not require rewriting the entire build into Maven or Gradle.

| Aspect | Manual JARs | Versioned Dependency Management |
|---|---|---|
| Dependency declaration | Filenames present in `lib/` | `org:name:revision` in metadata |
| Artifact origin | Copied manually by users | Configured resolver/repository |
| Transitive dependencies | Added manually by users | Inferred by resolver from metadata and resolution rules |
| Versions | May be missing or unreliable | Explicitly declared with controllable updates |
| Compile/test/runtime split | Often mixed in one classpath | Dedicated configurations/scopes |
| Environment reproducibility | Requires copying the exact JAR folder | Re-resolved from configuration and managed repositories |
| Supply-chain control | Mostly manual file inspection | Enables centralized control of sources, checksums, licenses, and version policies |

**Versioned dependency management does not automatically equal a fully reproducible build.** If a repository overwrites a released artifact's content, transitive metadata uses version ranges, or plugins update uncontrollably, two resolves can still diverge. Pinning versions is foundational; repository sources, checksums, metadata, toolchains, and caches also need explicit policies.

At the end of this lesson, a self-contained example with `ivy.xml`, `ivysettings.xml`, `build.xml`, Java source and tests, and Ant commands is provided for hands-on practice.

## 3. Step 1 — Inventory Existing JARs Before Changing the Build

Do not delete `lib/` immediately. First identify what purpose each JAR serves and which artifact it corresponds to.

Example legacy project:

```text
legacy-app/
├── build.xml
├── lib/
│   ├── commons-lang3-3.12.0.jar
│   ├── junit-4.13.2.jar
│   ├── hamcrest-core-1.3.jar
│   └── vendor-internal.jar
└── src/
    ├── main/java/
    └── test/java/
```

Create an inventory table:

| Existing File | Coordinates/Source to Verify | Intended Role | Open Questions |
|---|---|---|---|
| `commons-lang3-3.12.0.jar` | `org.apache.commons:commons-lang3:3.12.0` | Compile and runtime | Are any APIs incompatible with newer releases? |
| `junit-4.13.2.jar` | `junit:junit:4.13.2` | Test | Is JUnit needed when running the production app? |
| `hamcrest-core-1.3.jar` | Transitive dependency of JUnit 4.13.2 | Test | Declare directly or let the resolver fetch transitively? |
| `vendor-internal.jar` | Unknown | Unknown | Who owns it? Does it have coordinates, a POM, or an internal repo? |

**Ways to inspect JAR metadata** include:

- Checking filenames, project documentation, and parent directories.
- Reading `META-INF/MANIFEST.MF` for `Implementation-Version`, `Bundle-Version`, or module names.
- Inspecting `META-INF/maven/<group>/<artifact>/pom.properties` and embedded POMs when supplied by the library.
- Computing SHA-256 digests to distinguish two files sharing the same filename.
- Checking official release sources or internal vendor artifacts; verify bytes/checksums before concluding a file matches a specific version.

Filenames and manifests **are not definitive proof** of artifact identity. For renamed files, internally patched builds, or JARs lacking metadata, verify with the code owner or artifact repository before assigning coordinates.

On Linux/macOS (when `sha256sum` is available):

```bash
sha256sum lib/*.jar
```

On PowerShell:

```powershell
Get-ChildItem -LiteralPath .\lib -Filter *.jar |
    ForEach-Object {
        Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256
    }
```

Record the version list, paths, and checksums in the migration document or dependency management tool. Only replace library groups incrementally after establishing **their origins and roles**.

### 3.1. Identifying JARs That May No Longer Be Needed

An aging `lib/` directory often contains obsolete or unused JARs:

- Test libraries bundled into production packages.
- Two versions of the same artifact, placing duplicate classes on the classpath.
- Transitive JARs copied manually even though another dependency already provides them.
- Legacy framework JARs no longer referenced in source.
- Project-customized JARs carrying the same name as a public release.

**Do not delete a JAR solely because no direct import appears.** Applications can load classes via reflection, `ServiceLoader`, XML, class names in config files, or runtime plugins. Also inspect startup behavior, integration tests, and packaging details.

## 4. Step 2 — Choose a Versioned Dependency Mechanism Compatible with Ant

In Ant projects, several common options exist:

| Approach | When Suitable | Considerations |
|---|---|---|
| **Apache Ivy + Ant** | Keep Ant targets while adding metadata-driven dependencies | Requires bootstrapping Ivy and managing `ivy.xml`/`ivysettings.xml` |
| **Maven Ant Tasks or similar bridge** | Project already relies on specific Maven repository mechanics | Must verify maintenance status and integration compatibility |
| **Full migration to Maven/Gradle** | Want to replace the entire lifecycle, plugin, testing, and publishing model | Scope is much broader than replacing a JAR folder |
| **Internal artifact repo + verified Ant download** | A few specialized JARs not published with standard metadata | Team owns transitive tracking, version mapping, and integrity checks |

The running example uses **Apache Ivy** because it provides dependency metadata, resolvers, and tasks that integrate directly into `build.xml`.

Ivy does not replace `<javac>`, `<junit>`, `<java>`, or `<jar>`. It answers a prerequisite question before those tasks run: **which JARs make up the classpath at each stage?**

Flow after migration:

```mermaid
flowchart TD
    A["ivy.xml: declare dependencies and versions"] --> R["Ivy resolve"]
    S["ivysettings.xml: resolver/repository"] --> R
    R --> C["Artifact and metadata cache"]
    C --> T["Ivy retrieve into output directory"]
    T --> CP["Compile/test/runtime classpaths"]
    CP --> J["Ant: javac, java/JUnit, jar"]
    J --> O["Artifacts and reports"]
```

## 5. Step 3 — Declare Versioned Dependencies in `ivy.xml`

### 5.1. Structure of `ivy.xml`

Suppose the application uses **Apache Commons Lang** at runtime and **JUnit 4** for tests. Create `ivy.xml` at the project root:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ivy-module version="2.0">
    <info organisation="example.org"
          module="ant-deps-demo"/>

    <configurations>
        <conf name="compile"
              description="Dependencies for compiling main code"/>
        <conf name="runtime"
              extends="compile"
              description="Dependencies for running the application"/>
        <conf name="test"
              extends="runtime"
              description="Dependencies for testing"/>
    </configurations>

    <dependencies>
        <dependency org="org.apache.commons"
                    name="commons-lang3"
                    rev="3.14.0"
                    conf="compile->default"/>

        <dependency org="junit"
                    name="junit"
                    rev="4.13.2"
                    conf="test->default"/>
    </dependencies>
</ivy-module>
```

Component breakdown:

- `<info>`: identity of the current Ivy module; the example uses `example.org:ant-deps-demo`.
- `<configurations>`: dependency sets by purpose. `runtime` extends `compile`; `test` extends `runtime`.
- `<dependency org="..." name="..." rev="...">`: direct artifact coordinates.
- `conf="compile->default"`: maps the project's `compile` configuration to the `default` configuration exposed by the resolver for that dependency. For Maven POMs, Ivy synthesizes/maps appropriate configurations from the parsed metadata.
- `rev="3.14.0"` and `rev="4.13.2"`: **explicit** versions, avoiding `latest.integration`, `latest.release`, or version ranges in the example.

With this configuration, Apache Commons Lang appears on compile, runtime, and test paths via configuration inheritance. JUnit appears only in `test`, and required transitive dependencies are resolved by Ivy from metadata.

The names `compile`, `runtime`, and `test` here are **project-defined Ivy configurations**, not Ant target names or Maven scopes with built-in magic. If a project has different needs, you can add configurations such as `integrationTest` or `provided` with appropriate mappings.

### 5.2. Direct vs. Transitive Dependencies

Two dependency categories must be distinguished:

- **Direct:** the project's Java source or runtime rules actively require the library. For example, `commons-lang3` is imported by the application.
- **Transitive:** a declared library requires other libraries. For example, `junit:junit:4.13.2` depends on Hamcrest in its published metadata.

With Ivy, you normally **do not need to manually copy every transitive JAR** into `lib/`. The resolver downloads them according to metadata. However, if metadata is missing, a dependency is marked optional, or a library is loaded dynamically, you may still need to declare a dependency directly if the application actually uses it.

If you intentionally disable transitive resolution for a dependency, you can set `transitive="false"` on that declaration, but the team then assumes responsibility for declaring accompanying JARs. **Do not disable transitive resolution merely to shorten the file list** without understanding the dependency graph.

### 5.3. Rules on Dynamic Revisions

Revisions such as `latest.integration`, `latest.release`, or version ranges are convenient for automatically tracking new releases. However, they also allow today's build output to differ from tomorrow's build even when source code has not changed.

For stable pipelines:

1. Declare specific direct versions.
2. Define policies for transitive dependencies, conflict resolution, and repositories.
3. Update versions in dedicated commits with review and tests.
4. For strict reproducibility, record resolved artifacts with checksums and metadata; consider an immutable artifact repository or a process for storing approved dependency sets.

**Classic Ivy does not provide a universal lockfile mechanism matching what users often expect from modern package managers.** Therefore, never claim that having `ivy.xml` alone permanently locks all transitive dependencies.

## 6. Step 4 — Specify Repositories via `ivysettings.xml`

Create `ivysettings.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ivysettings>
    <settings defaultResolver="mavenCentral"/>

    <resolvers>
        <ibiblio name="mavenCentral"
                 m2compatible="true"
                 root="https://repo.maven.apache.org/maven2/"/>
    </resolvers>
</ivysettings>
```

Here:

- `defaultResolver="mavenCentral"` chooses the default resolver.
- `<ibiblio ... m2compatible="true">` instructs Ivy to query the repository using Maven coordinate layout.
- `root` is a public repository URL used in this **learning example**.

Enterprise projects should normally use an **internal repository/mirror** configured with read access controls and artifact policies. In that setup, point `root` to the verified internal URL, or define multiple resolvers in an explicit resolution order if needed.

A system combining public and internal repositories must prevent internal libraries from colliding in coordinates with public packages. Establish group naming policies, resolution ordering, trusted sources, and provenance checks to mitigate **dependency confusion** risks.

### 6.1. Repository URLs Do Not Replace Integrity Verification

HTTPS protects transport in transit, but does not by itself verify artifact provenance. For critical projects, you should:

- Pin allowed repositories or mirrors.
- Use immutable versions and restrict overwriting published artifacts.
- Verify checksums/signatures using available tools and policies.
- Audit licenses and security advisories for dependency versions.
- Record download sources and version lists in build reports/SBOMs when needed.
- Avoid exposing artifact-publishing tokens in CI jobs that only download dependencies.

Never commit accounts or passwords in `ivysettings.xml`. When using private repositories, provide credentials via CI secret mechanisms and authentication methods supported by Ivy/the repository, and never print credentials to Ant logs.

## 7. Step 5 — Integrate Ivy into `build.xml`

### 7.1. Preparing Apache Ivy for Ant

Ant and Ivy are separate components. Tasks like `ivy:resolve` and `ivy:retrieve` do not appear simply by creating `ivy.xml`. The Ivy JAR must be on **Ant's classpath**.

The example below assumes you have obtained an approved Apache Ivy release, verified its source/checksum, and placed the JAR at:

```text
tools/ivy/ivy-2.5.2.jar
```

`2.5.2` is a **pinned illustrative version**; there is no requirement that every project use this exact version. You can provision Ivy through an image/agent instead of storing the binary in the repository, provided the path is clearly defined. If the environment supplies Ivy via `ant -lib`, adjust task declarations accordingly.

**Do not embed an unverified Ivy download without checksum checks into a `ci` target and let build code pull tools with unrestricted privileges.** Toolchain provisioning must be managed by CI or a dedicated verification process.

### 7.2. Complete `build.xml` Example

Project structure after migration:

```text
ant-deps-demo/
├── build.xml
├── ivy.xml
├── ivysettings.xml
├── tools/
│   └── ivy/
│       └── ivy-2.5.2.jar
├── src/
│   ├── main/java/example/App.java
│   └── test/java/example/AppTest.java
├── build/                  # Generated during build
│   ├── classes/
│   ├── test-classes/
│   └── deps/
└── dist/                   # Generated during build
```

Contents of `build.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-deps-demo"
         default="ci"
         basedir="."
         xmlns:ivy="antlib:org.apache.ivy.ant">

    <property name="ivy.jar" location="tools/ivy/ivy-2.5.2.jar"/>
    <property name="src.main" location="src/main/java"/>
    <property name="src.test" location="src/test/java"/>
    <property name="build.dir" location="build"/>
    <property name="deps.dir" location="${build.dir}/deps"/>
    <property name="classes.main" location="${build.dir}/classes"/>
    <property name="classes.test" location="${build.dir}/test-classes"/>
    <property name="dist.dir" location="dist"/>

    <!-- Register Ivy tasks from the pre-provisioned JAR. -->
    <path id="ivy.tool.classpath">
        <pathelement location="${ivy.jar}"/>
    </path>

    <taskdef uri="antlib:org.apache.ivy.ant"
             resource="org/apache/ivy/ant/antlib.xml"
             classpathref="ivy.tool.classpath"/>

    <!-- Filesets used after the resolve/retrieve target runs. -->
    <path id="compile.classpath">
        <fileset dir="${deps.dir}/compile" includes="*.jar"/>
    </path>

    <path id="test.classpath">
        <pathelement location="${classes.main}"/>
        <fileset dir="${deps.dir}/test" includes="*.jar"/>
    </path>

    <target name="clean">
        <delete dir="${build.dir}"/>
        <delete dir="${dist.dir}"/>
    </target>

    <target name="resolve">
        <mkdir dir="${deps.dir}"/>

        <ivy:settings file="ivysettings.xml"/>
        <ivy:resolve file="ivy.xml"
                     conf="compile,runtime,test"/>

        <ivy:retrieve conf="compile,runtime,test"
                      pattern="${deps.dir}/[conf]/[artifact]-[revision].[ext]"
                      sync="true"/>
    </target>

    <target name="compile" depends="resolve">
        <mkdir dir="${classes.main}"/>

        <javac srcdir="${src.main}"
               destdir="${classes.main}"
               encoding="UTF-8"
               release="17"
               includeantruntime="false"
               classpathref="compile.classpath"/>
    </target>

    <target name="compile-test" depends="compile">
        <mkdir dir="${classes.test}"/>

        <javac srcdir="${src.test}"
               destdir="${classes.test}"
               encoding="UTF-8"
               release="17"
               includeantruntime="false"
               classpathref="test.classpath"/>
    </target>

    <!-- JUnitCore returns a non-zero exit code if any test fails. -->
    <target name="test" depends="compile-test">
        <java classname="org.junit.runner.JUnitCore"
              fork="true"
              failonerror="true">
            <classpath>
                <pathelement location="${classes.test}"/>
                <path refid="test.classpath"/>
            </classpath>

            <arg value="example.AppTest"/>
        </java>
    </target>

    <!-- The JAR here packages only application classes. -->
    <target name="dist" depends="test">
        <mkdir dir="${dist.dir}"/>

        <jar destfile="${dist.dir}/app.jar"
             basedir="${classes.main}">
            <manifest>
                <attribute name="Main-Class" value="example.App"/>
            </manifest>
        </jar>
    </target>

    <target name="ci" depends="clean,dist"/>

</project>
```

Explanation:

1. `<taskdef>` registers Ivy tasks before they are invoked.
2. `resolve` reads `ivysettings.xml` and `ivy.xml`, resolving dependencies across the three configurations.
3. `ivy:retrieve` places resolved artifacts into `build/deps/<configuration>/`. `sync="true"` keeps the retrieved directory aligned with the current artifact set; **use it only on a dedicated output directory** because files not in the retrieved set may be deleted during synchronization.
4. `compile` uses JARs from `build/deps/compile`.
5. `compile-test` and `test` use the `test` set alongside main classes.
6. `dist` creates `dist/app.jar` from compiled classes. The main artifact is not polluted with test JARs.

In this example, `ant ci` runs `clean`, followed by `resolve`, compile, test, and JAR creation. `clean` removes project-specific build outputs **without clearing Ivy's global cache**, so subsequent runs can typically reuse eligible cached dependencies.

Because the `<path>` containing `<fileset>` is evaluated after `resolve` completes, the classpath references the retrieved JARs. If a custom script evaluates the classpath eagerly before retrieval, reorganize targets or path definitions to avoid referencing directories that do not yet exist.

### 7.3. Two Java Files for Testing

`src/main/java/example/App.java`:

```java
package example;

import org.apache.commons.lang3.StringUtils;

public final class App {

    private App() {
    }

    public static String message() {
        return StringUtils.capitalize("hello") + " Ivy";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

`src/test/java/example/AppTest.java`:

```java
package example;

import org.junit.Test;

import static org.junit.Assert.assertEquals;

public class AppTest {

    @Test
    public void messageUsesCommonsLang() {
        assertEquals("Hello Ivy", App.message());
    }
}
```

At runtime, main code requires Commons Lang; tests require JUnit and JUnit's supporting libraries. The `test` scope extends `runtime`, so the test classpath also includes the application's Commons Lang.

### 7.4. Run Commands and Expected Output

After preparing JDK 17+, Ant, and the Ivy JAR:

```bash
java -version
ant -version
ant -noinput -f build.xml ci
```

A successful run produces a structure similar to:

```text
build/
├── classes/
│   └── example/App.class
├── test-classes/
│   └── example/AppTest.class
└── deps/
    ├── compile/
    │   └── commons-lang3-3.14.0.jar
    ├── runtime/
    │   └── commons-lang3-3.14.0.jar
    └── test/
        ├── commons-lang3-3.14.0.jar
        ├── junit-4.13.2.jar
        └── hamcrest-core-1.3.jar
dist/
└── app.jar
```

This file list illustrates how Ivy populates configurations; actual outputs depend on the metadata and resolver of the chosen library versions. `JUnitCore` prints test results to the console; the example does not yet configure JUnit XML reporting for CI dashboards.

Run the application after building:

```bash
# Linux/macOS: ':' separates classpath entries
java -cp "dist/app.jar:build/deps/runtime/*" example.App
```

On Windows:

```powershell
# Windows: ';' separates classpath entries
java -cp "dist/app.jar;build/deps/runtime/*" example.App
```

Expected output:

```text
Hello Ivy
```

**Do not assume `java -jar dist/app.jar` will work.** The example sets `Main-Class`, but neither embeds Commons Lang into the JAR nor declares a `Class-Path` manifest entry pointing to the libraries. `-jar` does not automatically add `build/deps/runtime` to the classpath; those are two different deployment approaches.

## 8. Separating Compile, Runtime, and Test to Prevent Classpath Mixing

When managing JARs manually, many projects write:

```xml
<path id="all.classpath">
    <fileset dir="lib" includes="*.jar"/>
</path>
```

This hides bugs: production code can accidentally import test-only libraries, or tests can pass because of a JAR that the deployed package does not ship.

With Ivy:

| Project Configuration | Typical Contents | Where Used |
|---|---|---|
| `compile` | APIs required to compile main code | `<javac>` for `src/main/java` |
| `runtime` | Set needed at runtime; extends `compile` in the example | `java` command, run scripts, or deployment package |
| `test` | Test libraries and runtime dependencies needed for tests | Test `<javac>` and test runner |

This is **a simplified model**. Real applications may have runtime-only dependencies (`runtimeOnly`), app-server-provided dependencies (`provided`), native libraries, or multiple test suites. In Ivy, define corresponding configurations and mappings; configuration names alone do not enforce semantics if mappings are wrong.

If a library is needed in both test and runtime yet is declared only in `test`, the program may fail after deployment. Testing under the actual runtime classpath should be part of migration verification.

## 9. Internal Dependencies or JARs Not on Maven Central

Not every manual JAR has public coordinates. For `vendor-internal.jar`, three scenarios arise:

### 9.1. Organization-Owned Library

If your organization owns the code and release process, publish the artifact to an **internal Maven/Ivy repository** with explicit coordinates and version, for example:

```text
com.example.internal:report-client:1.6.0
```

Then declare it the same way as public libraries:

```xml
<dependency org="com.example.internal"
            name="report-client"
            rev="1.6.0"
            conf="compile->default"/>
```

Configure a resolver authorized to read the internal repository along with corresponding authentication. The coordinates above are illustrative; never invent a version for a JAR of unknown origin.

### 9.2. Vendor Library Provided Only as a JAR File

Work with the vendor to obtain an official POM/metadata, or create a **coordinate-backed artifact in the internal repository** accompanied by metadata reviewed by the responsible team. If that JAR requires other JARs, metadata must describe those relationships instead of expecting everyone to copy extra files manually.

When an internal repository stores a bare JAR without transitive metadata, the resolver cannot infer undeclared dependencies. Therefore, the initial inventory remains essential.

### 9.3. Unable to Migrate Everything Yet

You can temporarily retain certain legacy JARs in a **separate** folder, such as `lib/legacy/`, while explicitly documenting which files remain manual and why. Avoid mixing `lib/legacy/*.jar` and Ivy-managed JARs for the same artifact on an ambiguous classpath.

A sensible phased transition:

1. Keep a working baseline before making changes.
2. Migrate libraries with verified coordinates to Ivy one group at a time.
3. Remove the corresponding manual JARs from the classpath to prevent duplicates.
4. Re-run tests and inspect the runtime classpath.
5. Conclude migration only once every remaining JAR has a known management plan.

It is far better to maintain an exception list with owners and target dates than to let `lib/legacy/` turn into an unmonitored dumping ground.

## 10. Version Conflicts and How Ivy Selects Dependencies

Common situation:

```text
Application
├── A:1.0
│   └── shared-lib:2.0
└── B:1.0
    └── shared-lib:3.0
```

If metadata for A and B leads to two revisions of `shared-lib`, Ivy applies a **conflict manager** to select or flag conflicts per configuration. Outcomes also depend on resolvers and library metadata.

Never rely on whichever JAR happens to appear first on the classpath to resolve conflicts:

- Compilation may see one API version while runtime loads another.
- A changed method signature can throw `NoSuchMethodError`.
- Removed or moved classes can cause `NoClassDefFoundError` or `ClassNotFoundException`.
- Two different artifacts containing the same class can behave differently depending on the classloader.

When encountering a conflict:

1. Inspect the dependency graph and the actual revisions Ivy resolved.
2. Identify which libraries depend on the older/newer revisions.
3. Verify API and behavioral compatibility within the actual application.
4. If needed, apply an **intentional** direct dependency, exclusion, or conflict policy, then run tests.
5. Document why the revision was chosen, as upgrading another dependency later can reintroduce the conflict.

Ivy supports conflict managers, overrides, and exclusions. Each mechanism has a different scope; do not sprinkle `<exclude>` arbitrarily just to make a build green when runtime actually requires the excluded library.

## 11. Inspecting the Dependency Graph After Migration

After resolving, maintainers must know **what was actually downloaded**, not just observe that the Ant target succeeded.

Observation sources:

- `ivy:resolve` logs: resolved modules, downloaded artifacts, version changes/conflicts.
- `build/deps/compile`, `runtime`, `test` folders: the set of JARs present per configuration.
- Dependency reports via the `ivy:report` task if configured.
- Data in a repository manager or SBOM generated by supplementary tools.
- `jar tf` and inspecting the program's actual runtime classpath when verifying packaged contents.

For example, to have Ivy generate reports, you can add a dedicated target (within the same project where Ivy tasks are registered):

```xml
<target name="dependency-report" depends="resolve">
    <mkdir dir="build/reports/ivy"/>
    <ivy:report conf="compile,runtime,test"
                todir="build/reports/ivy"/>
</target>
```

Then run:

```bash
ant -noinput dependency-report
```

Reports show which dependencies were pulled in, but **do not replace running tests and verifying runtime packaging**.

### 11.1. Comparing Before and After by Behavior, Not Just JAR Count

The new JAR list may differ from the old one: additional transitive dependencies may appear, duplicates may vanish, and JAR filenames may include explicit versions.

Things to verify via tests and runtime observation:

- Does a clean build from scratch succeed?
- Do existing unit and integration tests preserve their results?
- Does the application start and run using the exact runtime classpath?
- Do scenarios relying on reflection, plugins, JDBC drivers, logging bindings, or `ServiceLoader` still work?
- Does the deployment package include or ship with required runtime dependencies?
- Are there duplicate classpath entries, missing classes, or version conflicts?

For systems exposing public APIs, also check for ABI changes that might break only when integrated with downstream modules.

## 12. Handling Output Artifacts After Removing Manual `lib/`

Ant builds the JAR from application classes:

```xml
<jar destfile="dist/app.jar" basedir="build/classes"/>
```

This **does not embed dependency JARs** into `app.jar`. Packaging strategy is an independent choice from using Ivy.

Three common strategies:

| Strategy | Output | When Suitable |
|---|---|---|
| **Plain JAR + runtime `lib/` folder** | `app.jar` alongside required runtime JARs | Startup scripts control the classpath |
| **Fat/Uber JAR** | Single artifact containing merged classes/dependencies | Requires proper merging of resources, service descriptors, licenses, and manifest |
| **Deploying to a container/server with its own classpath** | App and dependencies assembled in the runtime environment | Server manages dependency layers or container images package layer by layer |

Example creating a distribution bundle with runtime dependencies alongside the application:

```xml
<target name="bundle" depends="dist">
    <mkdir dir="dist/bundle/lib"/>

    <copy todir="dist/bundle">
        <fileset dir="dist" includes="app.jar"/>
    </copy>

    <copy todir="dist/bundle/lib">
        <fileset dir="build/deps/runtime" includes="*.jar"/>
    </copy>
</target>
```

This is **an additional target for the illustrative project**, running after `dist`, and should not be mistaken for making the JAR executable via `java -jar`. To launch via classpath, use a matching startup command:

```bash
java -cp "dist/bundle/app.jar:dist/bundle/lib/*" example.App
```

On Windows, change `:` between classpath entries to `;`.

If `java -jar` is required, the manifest must specify a `Class-Path` matching the distribution layout, or the project must adopt another packaging method. Do not merge every JAR into one file by naively unpacking and repacking without handling duplicate metadata, JAR signatures, and special resources.

## 13. Cache, Offline Builds, and Network Permissions in CI

Using Ivy introduces a dependency-download step, which directly affects CI/CD.

### 13.1. Using Ivy Cache for Speed

Ivy typically stores artifacts/metadata in a user cache or configured cache path. A properly cached runner reduces repeated downloads.

**A cache is not proof that dependencies were safely vetted.** A cache written by an untrusted job can contain wrong files, and sharing caches across branches can complicate debugging.

Principles:

- Pin direct versions and manage metadata and repositories.
- Separate trusted caches from untrusted PR caches when necessary.
- Never write secrets into caches.
- Maintain a way to rebuild caches from authorized repositories with checksum verification.
- Do not treat `build/deps` as a metadata-free source of truth; it is a reproducible retrieve output.

### 13.2. Offline Builds After Provisioning Dependencies

If CI needs to compile and test without internet access, design two distinct stages:

1. A trusted stage resolves and prepares the approved dependencies.
2. The build/test stage uses the supplied dependency set while network access is restricted by runner/container controls.

Passing `-Doffline=true` to Ant is insufficient unless all relevant tasks honor that property; Ant/Ivy have their own resolution settings. For fully offline environments, ensure the local cache/repository already holds all required artifacts and metadata.

If byte-identical builds are required, pin JDK, Ant, Ivy, auxiliary tool versions, and handle JAR/ZIP timestamps—not just dependencies.

### 13.3. Jenkins or GitHub Actions Invoking the Same Target

A minimal Jenkins pipeline with an agent pre-configured with JDK/Ant/Ivy:

```groovy
pipeline {
    agent { label 'java-ant' }

    stages {
        stage('Build and test') {
            steps {
                sh 'java -version'
                sh 'ant -version'
                sh 'ant -noinput -f build.xml ci'
            }
        }
    }

    post {
        success {
            archiveArtifacts artifacts: 'dist/*.jar',
                             fingerprint: true
        }
    }
}
```

An equivalent GitHub Actions workflow, assuming **the Ivy JAR is controlled and present at the path expected in `build.xml`**:

```yaml
name: Ant + Ivy CI

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Install Ant
        run: |
          sudo apt-get update
          sudo apt-get install -y ant

      - name: Build and test
        run: ant -noinput -f build.xml ci

      - uses: actions/upload-artifact@v4
        with:
          name: ant-app
          path: dist/*.jar
          if-no-files-found: error
```

In a real environment, provisioning `tools/ivy/ivy-2.5.2.jar` should come from a trusted source (approved repository, standard image, or checksum-verified bootstrap step). If you choose not to store tool binaries in Git, adjust the path in `build.xml` or task classpath configuration accordingly.

CI triggered by untrusted pull requests should receive only read permissions needed for sources/dependencies; avoid exposing publish tokens to resolve/build targets. Artifact publishing belongs in a separate job with dedicated conditions and credentials.

## 14. Step 6 — Cleaning Up Manual JARs Without Losing Important Data

Only remove replaced files after dependencies have been migrated and verified in the build environment.

Reference procedure:

1. Commit `ivy.xml` and `ivysettings.xml` to version control.
2. Provision and document how to obtain the exact Ivy tool JAR version.
3. Replace `legacy.classpath` in `build.xml` with classpaths retrieved by Ivy.
4. Verify compilation, tests, packaging, and runtime classpath execution from scratch.
5. Identify which `lib/` files are fully replaced and which remain exceptions lacking coordinates.
6. Remove duplicated JARs from classpaths and the repository per team review procedures.
7. Update build docs, local/CI instructions, and IDE settings if they previously pointed directly at `lib/`.
8. Configure ignores for generated outputs like `build/`, `dist/`, and retrieve folders; establish explicit policies for bootstrap binaries or managed internal artifacts.

Illustrative `.gitignore`:

```gitignore
/build/
/dist/
```

If the project retains `lib/legacy/`, define a specific policy instead of ignoring all of `lib/` and accidentally excluding binaries that are still required inputs. Do not delete internal artifacts merely because their paths were removed from a `<fileset>`.

### 14.1. Do Not Keep Two Dependency Sources Running Side by Side Long-Term

A common migration mistake is keeping both:

```xml
<fileset dir="lib" includes="**/*.jar"/>
<fileset dir="build/deps/runtime" includes="**/*.jar"/>
```

If the same library exists in two versions across both locations, behavior depends on classpath order, classloaders, and Java class-loading quirks. That can mask bugs for months.

Keeping `lib/legacy` temporarily for unresolvable dependencies is reasonable if the list is explicitly documented; however, **every artifact should have a single owner and a single declared version source**.

## 15. Common Errors When Migrating from Manual JARs to Ivy

| Symptom | Common Cause | Resolution |
|---|---|---|
| `Problem: failed to create task or type ivy:resolve` | Ivy tasks not registered or Ivy JAR missing from task classpath | Verify JAR path, `<taskdef>`, and antlib URI |
| `module not found` | Wrong coordinates, version, or resolver | Check `org/name/rev`, `ivysettings.xml`, and repository access |
| TLS/proxy error during resolve | CI cannot reach repository or lacks CA/proxy settings | Configure network/CA and approved repos properly; do not disable TLS checks |
| `ClassNotFoundException` at runtime | Runtime classpath missing JARs | Resolve/retrieve `runtime` configuration and package/launch with those JARs |
| `NoSuchMethodError` | Version conflict or runtime version differs from compile | Inspect graph and actual classpath; align on compatible version |
| Compile succeeds, tests fail missing JUnit/Hamcrest | Wrong `test` mapping or excluded test dependencies | Verify `conf`, `extends` relationships, and retrieved artifacts |
| Same JAR exists in both `lib/` and Ivy retrieve | Duplicate dependency sources | Remove from one classpath, keeping only the approved version |
| `ivy:retrieve sync` deletes unexpected files | Destination directory shared with externally managed files | Retrieve into a dedicated output directory |
| Fails only on CI | Different JDK, Ant, Ivy, repository, or credentials vs. local | Print tool versions, compare settings/metadata and artifact sources |
| Later build downloads different files without source changes | Dynamic revisions, changed metadata, or mutable repository overwrites | Use specific versions, immutable repos, checksums, and pinning policies |
| `java -jar` fails missing commons-lang3 | `Main-Class` manifest does not declare external dependencies | Use runtime classpath or configure an appropriate deployment package |
| Tests pass, yet deployed artifact lacks libraries | Tests use a broader classpath than runtime or runtime dependencies are not packaged | Test against the actual release package and runtime classpath |

### 15.1. Troubleshooting Resolve Errors in Order

1. **Tool:** Does Ant locate the exact Ivy JAR and register the antlib?
2. **Metadata:** Does `ivy.xml` declare the right `org/name/rev` and configurations?
3. **Repository:** Where does `ivysettings.xml` point? Is authentication required?
4. **Network:** Can the runner connect to and trust the repository's certificate?
5. **Transitive:** Which transitive artifacts were selected; are there conflicts or exclusions?
6. **Classpath:** Do compile/test/runtime tasks point to the right retrieved directories?
7. **Packaging:** Do the release artifact and launch mechanism include all runtime dependencies?

`ant -verbose` is useful for one-off diagnostics when needed. Avoid printing secrets or all environment variables into CI logs, especially when private repositories use tokens.

## 16. Step-by-Step Migration Exercise

Practice on a small Ant project before applying changes to a large enterprise application.

**Phase A — Legacy Model**

1. Create `App.java` using Commons Lang's `StringUtils`.
2. Run using manually copied JARs in `lib/`, with `<fileset dir="lib" ...>` as shown at the beginning.
3. Record filenames, SHA-256 hashes, origins, and versions of the JARs in use.

**Phase B — Move to Versioned Metadata**

4. Create `ivy.xml` with Commons Lang `3.14.0` and JUnit `4.13.2`.
5. Create `ivysettings.xml` pointing to the designated repository.
6. Provision the exact Apache Ivy JAR and update `build.xml` per Section 7.
7. Run `ant -noinput ci` and inspect the JARs under `build/deps/compile`, `runtime`, and `test`.

**Phase C — Verify and Operate**

8. Run tests, then run the application using the runtime classpath.
9. Retain only unmigrated exceptions explicitly; never place the same artifact on a classpath twice.
10. Re-run in a clean CI environment with the same toolchain and repository.
11. Change **one** version in a test commit and observe how the dependency graph, test results, and artifacts change.
12. Once verified, update project docs: how to bootstrap Ivy, resolve, build/test, and release.

Self-check questions:

- If you delete `build/deps`, does the configuration retain enough information to re-fetch the JARs?
- When a dependency requires a transitive JAR, which metadata governs downloading it?
- Why should `junit` not appear on a typical application's runtime classpath?
- If `vendor-internal.jar` lacks coordinates, what information must be collected before migrating?
- Why is `Main-Class` in the manifest insufficient for `java -jar` to run an app with external libraries?
- When a transitive dependency changes version, what evidence helps the team detect it?

## 17. Conclusion

Migrating from **manual JAR management** to **versioned dependencies** changes the build's source of truth: from files sitting in `lib/` to reviewed coordinates, revisions, resolvers, and configurations versioned alongside source code.

For projects staying on Apache Ant, **Apache Ivy** enables an incremental migration: `ivy.xml` declares dependencies, `ivysettings.xml` defines repositories, and `build.xml` invokes `ivy:resolve`/`ivy:retrieve` to construct classpaths for compile, test, and runtime. After migrating, verify every execution path, packaging layout, and CI job, while actively managing transitive dependencies, internal artifacts, and version conflicts.

The desired outcome is not merely **having no hand-copied JARs**. A well-migrated project lets maintainers know *which libraries the app uses, why it uses them, where each version comes from, and how to reconstruct that environment under control*.
