# Resolving, Retrieving, and Building Classpaths by Ivy Configuration

Apache Ivy is a dependency management tool that integrates directly with Apache Ant. Ivy reads the module descriptor in `ivy.xml`, resolves direct and transitive dependencies, stores artifacts in its cache, and lets the build obtain required libraries by configuration.

In this workflow, three operations must be clearly distinguished:

- **Resolve**: analyzes the dependency graph for the requested configuration, selects appropriate versions, and downloads missing artifacts into the Ivy cache.
- **Retrieve**: copies resolved artifacts from the cache out to a project directory according to a path pattern.
- **Building a classpath**: creates an Ant `Path` referencing artifacts directly in the cache for tasks such as `<javac>` or `<java>`.

Ivy configurations determine which group of dependencies is selected. As a result, compile, runtime, and test can use different sets of libraries while sharing a single dependency descriptor.

## 1. What Is an Ivy Configuration?

An Ivy module can declare multiple configurations. Each configuration describes a view or a group of dependencies serving a specific purpose. Common names are `compile`, `runtime`, `test`, `provided`, or `default`, though configuration names are defined by the module and are not restricted to these names.

Example in `ivy.xml`:

```xml
<ivy-module version="2.0">
    <info organisation="com.example" module="sample-app"/>

    <configurations>
        <conf name="compile" visibility="public"
              description="Libraries needed to compile application sources"/>
        <conf name="runtime" extends="compile" visibility="public"
              description="Libraries needed to run the application"/>
        <conf name="test" extends="runtime" visibility="private"
              description="Libraries needed by tests"/>
    </configurations>

    <dependencies>
        <dependency org="org.apache.commons" name="commons-lang3"
                    rev="3.14.0" conf="compile->default"/>
        <dependency org="org.slf4j" name="slf4j-api"
                    rev="2.0.12" conf="runtime->default"/>
        <dependency org="junit" name="junit"
                    rev="4.13.2" conf="test->default"/>
    </dependencies>
</ivy-module>
```

In this example, `runtime` extends `compile`, and `test` extends `runtime`. Consequently, the `test` configuration includes dependencies declared for `compile`, `runtime`, and `test` via inheritance. `compile` contains only dependencies needed to compile; `runtime` adds libraries needed only at runtime; `test` adds testing libraries.

Configurations are not Ant targets. Targets describe work to execute in the build file; configurations describe sets of dependencies Ivy resolves for a module.

### 1.1. Meaning of `extends`

The `extends` attribute declares that the current configuration inherits another configuration. Example:

```xml
<configurations>
    <conf name="compile"/>
    <conf name="runtime" extends="compile"/>
    <conf name="test" extends="runtime"/>
</configurations>
```

This relationship can be visualized as:

```text
compile
   ^
   |
runtime
   ^
   |
test
```

`runtime` includes the dependency contents of `compile`; `test` includes the contents of `runtime` and therefore `compile` as well. This is a one-way inheritance relationship: a dependency declared only for `test` does not automatically become a dependency of `compile`.

Only create inheritance relationships when dependency sets genuinely form subsets. If runtime should not pull in a compile-only or test-only library, design configurations and mappings accordingly rather than inheriting mechanically.

### 1.2. Mapping Dependency Configurations

In a dependency declaration, the `conf` attribute maps a configuration of the current module to a configuration of the depended-on module.

Example:

```xml
<dependency org="org.apache.commons" name="commons-lang3"
            rev="3.14.0" conf="compile->default"/>
```

The left side `compile` is the current module's configuration. The right side `default` is the configuration requested from `commons-lang3`. When Ivy resolves the application's `compile` configuration, this dependency is pulled via the library's `default` configuration.

A dependency can be mapped into multiple configurations:

```xml
<dependency org="com.example" name="shared-api"
            rev="1.5" conf="compile->default;runtime->default"/>
```

Here, the same library is used in both `compile` and `runtime`. Wildcards or other mapping expressions can be used when needed, though explicit declarations are usually easier to read when first setting up a module.

## 2. Preparing Ivy so Ant Recognizes Its Tasks

Ivy provides Ant tasks such as `ivy:settings`, `ivy:resolve`, `ivy:retrieve`, `ivy:cachepath`, and `ivy:report`. Ant must load the Ivy JAR to recognize this task namespace.

You can install the Ivy JAR into `${ANT_HOME}/lib`, or add it to the classpath when running Ant, for example:

```bash
ant -lib tools/ivy/lib/ivy.jar resolve
```

Once the Ivy JAR is on Ant's classpath, declare the namespace in the project:

```xml
<project name="sample-app" default="resolve"
         xmlns:ivy="antlib:org.apache.ivy.ant">
    <!-- Ivy targets go here. -->
</project>
```

The `antlib:org.apache.ivy.ant` namespace allows calling tasks with the `ivy:` prefix. If Ant reports that the namespace or Ivy tasks cannot be found, verify that the Ivy JAR is properly loaded into the Ant process and that the JAR version is compatible with your Java/Ant environment.

## 3. Configuring Repositories with `ivysettings.xml`

Ivy needs to know where to find metadata and artifacts. Resolver configuration is typically placed in `ivysettings.xml`.

Example using Maven Central via a Maven 2–compatible resolver:

```xml
<ivysettings>
    <settings defaultResolver="central"/>
    <resolvers>
        <ibiblio name="central"
                 m2compatible="true"
                 root="https://repo.maven.apache.org/maven2"/>
    </resolvers>
</ivysettings>
```

`defaultResolver` selects the default resolver. The `ibiblio` resolver with `m2compatible="true"` understands Maven repository layout. In enterprise environments, this can be replaced with Nexus, Artifactory, an internal repository, or a centrally administered chain resolver.

Load this configuration using the `ivy:settings` task before resolving:

```xml
<target name="ivy-init">
    <ivy:settings file="${basedir}/ivysettings.xml"/>
</target>
```

If a project relies on the machine's default Ivy configuration, the `file` attribute can be omitted; however, builds that must be reproducible across multiple machines should declare resolvers explicitly and manage settings alongside the project or supply them via standardized build configuration.

## 4. Resolving Dependencies by Configuration

The `ivy:resolve` task reads `ivy.xml`, computes the dependency graph for the requested configurations, applies version selection rules, and downloads required artifacts into Ivy's cache.

Example resolving the compile configuration:

```xml
<target name="resolve-compile" depends="ivy-init">
    <ivy:resolve file="${basedir}/ivy.xml" conf="compile"/>
</target>
```

When the target runs, Ivy resolves only the `compile` configuration and its related dependencies based on mappings and inheritance. If a dependency has transitive dependencies, Ivy handles them as well according to metadata and resolution rules.

Multiple configurations can be resolved in one call:

```xml
<ivy:resolve file="${basedir}/ivy.xml" conf="compile,runtime,test"/>
```

Configuration names are comma-separated. Request only the configurations needed by subsequent build steps so irrelevant libraries are not downloaded or processed.

### 4.1. Resolve Is Not the Same as Retrieve

Resolve operates on the dependency graph and Ivy's cache. Artifacts are stored in the cache under a structure managed by Ivy. Resolving does not mean all JARs have been copied into the project's `lib` directory.

This distinction matters when choosing between two ways of consuming libraries:

- If a task needs a classpath, create an Ant Path from the cache using `ivy:cachepath`.
- If JARs must physically exist in a project directory for packaging, inspection, or running an external tool, use `ivy:retrieve`.

You do not need to retrieve merely so `<javac>` can see dependencies if you already build the classpath with `ivy:cachepath`.

### 4.2. Viewing the Resolve Report

Ivy can generate a dependency report to inspect selected versions and transitive relationships:

```xml
<target name="dependency-report" depends="resolve-compile">
    <ivy:report todir="${build.dir}/ivy-reports"/>
</target>
```

The report is useful when multiple versions of a dependency are requested by different branches. Ivy may select one revision based on the conflict manager and resolver configuration. Inspect the report when you need to understand why a particular version appeared in resolution results.

## 5. Retrieving Artifacts into a Project Directory

The `ivy:retrieve` task copies resolved artifacts from the Ivy cache into a directory specified by the build. The most important attribute is `pattern`, which defines the destination path layout.

Example retrieving the runtime configuration:

```xml
<target name="retrieve-runtime" depends="ivy-init">
    <ivy:resolve file="${basedir}/ivy.xml" conf="runtime"/>
    <ivy:retrieve conf="runtime"
                  pattern="${basedir}/lib/runtime/[artifact]-[revision].[ext]"/>
</target>
```

With this pattern, artifacts may be saved to paths such as:

```text
lib/runtime/commons-lang3-3.14.0.jar
lib/runtime/slf4j-api-2.0.12.jar
```

Actual filenames depend on each dependency's artifact, revision, classifier, and extension. The pattern can use Ivy tokens such as `[organisation]`, `[module]`, `[artifact]`, `[revision]`, `[type]`, `[ext]`, `[classifier]`, and `[conf]` to organize libraries.

### 5.1. Organizing Directories by Configuration

When retrieving multiple configurations, add `[conf]` to the pattern to separate library sets:

```xml
<ivy:retrieve conf="compile,runtime,test"
              pattern="${basedir}/lib/[conf]/[artifact]-[revision].[ext]"/>
```

Example structure:

```text
lib/
├── compile/
├── runtime/
└── test/
```

Note that inherited configurations can include the same dependency across multiple groups. When retrieving multiple configurations with `[conf]`, the same artifact can appear in multiple directories. This can be useful if each group must be usable independently, though it increases disk usage and duplicate copies.

If separating libraries by configuration is unnecessary, select one specific configuration or use a shared pattern as appropriate. Avoid retrieving every configuration mechanically.

### 5.2. Synchronizing the Retrieve Directory with `sync`

The `sync="true"` attribute instructs Ivy to synchronize the retrieve directory with the current set of artifacts: files matching the destination pattern that are no longer in the resolve result can be deleted.

Example:

```xml
<ivy:retrieve conf="runtime"
              pattern="${basedir}/build/ivy-runtime/[artifact]-[revision].[ext]"
              sync="true"/>
```

Enable `sync` only when the destination directory is dedicated exclusively to Ivy-retrieved artifacts. Do not point the pattern at a directory containing manual files or unmanaged data, as files no longer in the resolve result that match the pattern may be deleted.

Retrieve is useful when an external tool requires JARs in a project directory or when you want to inspect fetched dependencies directly. If you only need a classpath for Ant tasks, `cachepath` avoids unnecessary file copying.

## 6. Creating an Ant Classpath from Ivy Cache with `ivy:cachepath`

The `ivy:cachepath` task creates an Ant Path reference from artifacts in Ivy's cache for a resolved configuration. It does not copy JARs into the project directory.

Example:

```xml
<target name="compile" depends="resolve-compile">
    <ivy:cachepath conf="compile" pathid="compile.classpath"/>

    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false">
        <classpath refid="compile.classpath"/>
    </javac>
</target>
```

`pathid="compile.classpath"` assigns an ID to the newly created Ant Path. The nested `<classpath refid="compile.classpath"/>` inside `<javac>` uses the exact JARs Ivy resolved for the `compile` configuration.

Advantages of `cachepath`:

- No need to copy JARs into the project's `lib` directory.
- Leverages the Ivy cache, avoiding re-retrieving the same artifacts into the workspace.
- Classpaths are built per configuration, so compile does not accidentally receive test-only libraries.
- The same Path can be referenced across multiple tasks in the same build.

### 6.1. Building a Runtime Classpath

Running the application typically requires the `runtime` configuration:

```xml
<target name="run" depends="resolve-runtime">
    <ivy:cachepath conf="runtime" pathid="runtime.classpath"/>

    <java classname="com.example.Main" fork="true" failonerror="true">
        <classpath>
            <pathelement location="build/classes"/>
            <path refid="runtime.classpath"/>
        </classpath>
    </java>
</target>
```

The application's classpath consists of the project's compiled classes plus runtime dependencies. `fork="true"` runs the program in a child JVM; `failonerror="true"` fails the build if the program exits with an error.

If `<java>` runs inside Ant's own JVM, classloading behavior and JVM options can differ. Choose `fork` based on application needs and runtime configuration.

### 6.2. Building a Test Classpath

The `test` configuration typically extends runtime and compile while adding testing frameworks:

```xml
<target name="test" depends="resolve-test">
    <ivy:cachepath conf="test" pathid="test.classpath"/>

    <path id="test.run.classpath">
        <pathelement location="build/classes"/>
        <pathelement location="build/test-classes"/>
        <path refid="test.classpath"/>
    </path>

    <!-- Pass test.run.classpath to the project's test runner. -->
</target>
```

The actual test runner task may be the JUnit task, another task, or a Java process launched via `<java>`. Ensure both test and application class outputs are present on the classpath in addition to dependencies from the `test` configuration.

## 7. Comparing `retrieve`, `cachepath`, and Manually Declared `classpath`

These mechanisms all relate to dependencies but produce different outputs:

| Mechanism | Result | When to Use |
|---|---|---|
| `ivy:resolve` | Dependency graph and artifacts in Ivy cache | Required preparation step before consuming dependencies by configuration |
| `ivy:retrieve` | Artifact files copied to a project directory by pattern | When JARs are needed on the project filesystem or for tools outside Ant |
| `ivy:cachepath` | An Ant Path reference pointing to artifacts in the cache | When Ant tasks need compile/runtime/test classpaths |
| Manually declared `<path>` | Path from locations specified in the build file | When adding class outputs, internal libraries, or extra locations |

`ivy:cachepath` does not replace `ivy:resolve`; it consumes resolve results. `ivy:retrieve` also depends on resolved dependencies. Calling retrieve or cachepath before resolving the needed configuration can yield empty or incorrect results.

## 8. A Build File Using Multiple Configurations

The example below combines resolve, cachepath, retrieve, and separate classpaths for compile, runtime, and test.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ivy-ant-demo" default="compile"
         xmlns:ivy="antlib:org.apache.ivy.ant">

    <property name="ivy.file" value="${basedir}/ivy.xml"/>
    <property name="ivy.settings.file" value="${basedir}/ivysettings.xml"/>
    <property name="build.dir" value="${basedir}/build"/>
    <property name="classes.dir" value="${build.dir}/classes"/>
    <property name="test.classes.dir" value="${build.dir}/test-classes"/>
    <property name="lib.dir" value="${build.dir}/ivy-libs"/>

    <target name="ivy-init">
        <ivy:settings file="${ivy.settings.file}"/>
    </target>

    <target name="resolve-compile" depends="ivy-init">
        <ivy:resolve file="${ivy.file}" conf="compile"/>
    </target>

    <target name="resolve-runtime" depends="ivy-init">
        <ivy:resolve file="${ivy.file}" conf="runtime"/>
    </target>

    <target name="resolve-test" depends="ivy-init">
        <ivy:resolve file="${ivy.file}" conf="test"/>
    </target>

    <target name="compile" depends="resolve-compile">
        <ivy:cachepath conf="compile" pathid="compile.classpath"/>
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="src/main/java"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8">
            <classpath refid="compile.classpath"/>
        </javac>
    </target>

    <target name="retrieve-runtime" depends="resolve-runtime">
        <ivy:retrieve conf="runtime"
                      pattern="${lib.dir}/runtime/[artifact]-[revision].[ext]"
                      sync="true"/>
    </target>

    <target name="prepare-test" depends="compile,resolve-test">
        <ivy:cachepath conf="test" pathid="test.dependency.classpath"/>
        <mkdir dir="${test.classes.dir}"/>
        <javac srcdir="src/test/java"
               destdir="${test.classes.dir}"
               includeantruntime="false"
               encoding="UTF-8">
            <classpath>
                <pathelement location="${classes.dir}"/>
                <path refid="test.dependency.classpath"/>
            </classpath>
        </javac>
    </target>

    <target name="clean">
        <delete dir="${build.dir}"/>
    </target>

</project>
```

The build file assumes `ivy.xml` and `ivysettings.xml` structured as in earlier examples, along with `src/main/java` and `src/test/java` source directories. To compile tests, the `test` dependency configuration must include the test framework and APIs used by tests.

Each target resolves its required configuration right before invoking `cachepath` or `retrieve`. For example, `compile` resolves `compile`; `retrieve-runtime` resolves `runtime`; `prepare-test` resolves `test`. This organization prevents accidentally consuming the resolve result of another configuration.

The retrieve directory resides under `build/ivy-libs/runtime`, a dedicated output area. `sync="true"` cleans stale artifacts in this area when the dependency set changes, while the compiler classpath reads directly from the Ivy cache.

## 9. Resolution and Cache Lifecycle

Ivy stores metadata and artifacts in the user's shared cache. During resolution, Ivy checks required metadata, versions, and artifacts. If an artifact is already cached and still valid under the resolution policy, Ivy can reuse it without re-downloading everything.

Pinned revisions like `3.14.0` yield more reproducible results than dynamic revisions like `latest.integration` or revision ranges. Dynamic revisions can resolve to a newer version on a later run, depending on metadata and cache policies.

When metadata or dynamic revisions need refreshing, Ivy provides resolve options such as `refresh`. Enable refresh only with good reason, as it causes Ivy to re-query repositories and makes the build dependent on repository state at runtime.

For reproducible builds:

- Pin revisions of critical dependencies rather than using dynamic revisions arbitrarily.
- Manage resolvers and repositories explicitly.
- Use the same `ivy.xml` and `ivysettings.xml` on developer machines and CI.
- Inspect resolve reports when version conflicts arise.
- Never manually edit Ivy cache contents; let Ivy manage the cache.

## 10. Version Conflicts and Transitive Dependencies

One dependency can pull in further dependencies. For instance, library A depends on B version 1, while library C depends on B version 2. Ivy then applies a conflict manager to decide which revision is used in the dependency graph.

Ivy can select a revision according to the configured strategy, such as `latest-revision` in many default setups. Outcomes also depend on resolvers, metadata, and module constraints. Do not assume that looking only at direct dependencies in `ivy.xml` reveals the entire final classpath.

Use the dependency report:

```xml
<target name="report-dependencies" depends="resolve-test">
    <ivy:report todir="build/ivy-reports"/>
</target>
```

Open the report to inspect direct dependencies, transitive dependencies, chosen revisions, and evicted versions. If you need to pin a version, use dependency declarations, overrides, or constraints in Ivy syntax appropriate to your module and project policy.

## 11. Common Issues

| Symptom | Common Cause | Resolution |
|---|---|---|
| Ant does not recognize `ivy:resolve` | Ivy JAR missing from Ant classpath or namespace misdeclared | Install Ivy JAR in `${ANT_HOME}/lib`, use `-lib`, or check `antlib:org.apache.ivy.ant` namespace |
| Resolve cannot find dependency | Wrong resolver, unreachable repository, nonexistent revision, or metadata mismatch | Check `ivysettings.xml`, dependency coordinates, network, and resolve logs |
| Resolve fetches only partial dependencies | Requested configuration lacks desired dependencies or mapping is wrong | Check `conf` in `ivy:resolve`, `extends`, and dependency `conf` mappings |
| Runtime classpath missing libraries | Wrongly used `compile` instead of `runtime`, or runtime config misdeclared | Resolve `runtime` and build `ivy:cachepath conf="runtime"` |
| Tests cannot find framework | Test configuration lacks dependency or was not resolved | Declare dependency in `test`, resolve `test`, and build test classpath |
| Retrieve does not create files in target dir | Wrong pattern, unresolved configuration, or unexpected target path | Check `pattern`, `conf`, write permissions, and resolve results |
| Stale files remain in retrieve directory | `sync` not enabled or directory holds data outside pattern scope | Use a dedicated retrieve directory and consider `sync="true"` |
| One artifact appears in multiple dirs | Retrieved multiple inherited configurations with `[conf]` in pattern | Retrieve only needed configurations or accept per-conf artifact separation |
| `cachepath` creates an empty path | Corresponding configuration not resolved or wrong pathid/conf | Run `ivy:resolve` before `ivy:cachepath`, verify configuration name |
| Selected version differs from expected | Transitive dependency or conflict manager selected another revision | Open Ivy report and inspect graph, revisions, and resolvers |

## 12. Practical Guide to Choosing How to Obtain Libraries

Suppose the goal is to compile the application. The build needs JARs on `<javac>`'s classpath, without needing them inside a project directory. Use `resolve` followed by `cachepath`:

```xml
<ivy:resolve file="ivy.xml" conf="compile"/>
<ivy:cachepath conf="compile" pathid="compile.classpath"/>
```

If an external packaging tool or script needs physical JAR files in a directory, use `retrieve`:

```xml
<ivy:retrieve conf="runtime"
              pattern="build/dependencies/[artifact]-[revision].[ext]"/>
```

If the build needs both a compile classpath and runtime libraries to run the application, create two paths from the two configurations:

```xml
<ivy:cachepath conf="compile" pathid="compile.classpath"/>
<ivy:cachepath conf="runtime" pathid="runtime.classpath"/>
```

You do not need to retrieve the same dependencies just to construct these two classpaths. Both paths reference artifacts in the cache according to the resolved configurations.

## 13. Checklist for Working with Ivy Configurations

- [ ] Declared all needed configurations in `ivy.xml`.
- [ ] `extends` relationships accurately reflect inherited dependency groups.
- [ ] Each dependency's `conf` mapping points to valid configurations on the target module.
- [ ] Ivy JAR is loaded into Ant and the task namespace is declared.
- [ ] Resolvers are configured explicitly in `ivysettings.xml` or a managed build environment.
- [ ] `ivy:resolve` is called for the right configuration before retrieve or cachepath.
- [ ] `ivy:retrieve` is used when artifacts are needed on the filesystem, with an explicit pattern.
- [ ] `sync="true"` is used only on retrieve directories dedicated to Ivy.
- [ ] `ivy:cachepath` is used to create compile, runtime, or test classpaths as needed.
- [ ] Project class outputs are added separately to runtime/test classpaths when required.
- [ ] Ivy report is inspected whenever transitive dependencies or version conflicts cause surprises.
- [ ] Revisions and repositories are managed so builds remain reproducible.

## 14. References

- [Apache Ivy — Ivy Ant Tasks](https://ant.apache.org/ivy/history/latest-milestone/use/ant.html): how to integrate Ivy tasks into Ant, including resolve, retrieve, cachepath, and report.
- [Apache Ivy — Configurations](https://ant.apache.org/ivy/history/latest-milestone/concept.html#configurations): configuration concepts and how to organize dependencies across module views.
- [Apache Ivy — Retrieve](https://ant.apache.org/ivy/history/latest-milestone/use/retrieve.html): patterns and behavior when copying artifacts to project directories.
- [Apache Ivy — Cache](https://ant.apache.org/ivy/history/latest-milestone/concept.html#cache): the role of the cache during resolution and artifact consumption.

When designing an Ant build with Ivy, start with configurations that reflect actual compile, runtime, and test needs. Then resolve the corresponding configuration, use `cachepath` to create classpaths for Ant tasks, or use `retrieve` when JARs are needed on the filesystem. Separating these three steps keeps the dependency graph, library directories, and per-stage classpaths clearly scoped.