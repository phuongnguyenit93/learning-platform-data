# Declaring Modules and Dependencies in `ivy.xml` with Apache Ivy

Apache Ivy is a dependency management tool that integrates with Apache Ant. Instead of manually downloading individual JARs and writing classpaths by hand, you describe your project's module and the libraries it needs in an `ivy.xml` file. Ivy reads this descriptor, resolves direct and transitive dependencies, and supplies artifacts to Ant tasks such as `javac`, `java`, `jar`, or testing steps.

`ivy.xml` is a module descriptor: it describes the current module, its configurations, published artifacts, and required dependencies. This file does not itself define library download servers; repositories and resolvers are typically configured separately in `ivysettings.xml` or through the corresponding Ivy configuration.

## 1. Modules, Artifacts, and Dependencies

In Ivy, a module is an identifiable unit of software. Common identifiers include:

- **organisation:** the organization or group owning the module, e.g. `com.example`.
- **module:** the module name, e.g. `inventory-app`.
- **revision:** the module version, e.g. `1.0.0`.
- **status:** the development/release status, e.g. `integration`, `milestone`, or `release`.

An artifact is a file produced or distributed by a module, typically a JAR, ZIP, or documentation file. A dependency describes another module needed by the current module. A dependency is identified by organisation, module, and revision; Ivy can then resolve its transitive dependencies.

For example, the `inventory-app` application may depend on `commons-io` for file operations and JUnit for running tests. JUnit is needed only in the test configuration, whereas `commons-io` is needed when compiling and running the application.

## 2. Basic Structure of `ivy.xml`

An Ivy-format module descriptor typically has the root element `ivy-module` and the following main sections:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ivy-module version="2.0">
    <info
        organisation="com.example"
        module="inventory-app"
        revision="1.0.0"
        status="integration"/>

    <configurations>
        <!-- Module configurations -->
    </configurations>

    <publications>
        <!-- Artifacts published by the module -->
    </publications>

    <dependencies>
        <!-- Modules this project depends on -->
    </dependencies>
</ivy-module>
```

| Element | Role |
|---|---|
| `<info>` | Identifies the current module and its metadata |
| `<configurations>` | Declares dependency groups/usage variants |
| `<publications>` | Declares artifacts provided by the module |
| `<dependencies>` | Declares modules required by the project |

Elements may have additional attributes or child elements. Declare them in the proper order and structure following the Ivy 2.x format used by your project.

## 3. Declaring Metadata in `<info>`

Example:

```xml
<info
    organisation="com.example.platform"
    module="inventory-app"
    revision="1.2.0"
    status="release"
    publication="20261112120000"/>
```

- `organisation` identifies the group/organization owning the module. Use a stable namespace, typically in reverse domain name format.
- `module` is the module name; avoid renaming arbitrarily because consumers use this name to look up the dependency.
- `revision` is the version of the current module, not the revision of a dependency.
- `status` describes status such as `integration`, `milestone`, or `release`. Specific statuses can be customized in settings.
- `publication` can record the publication timestamp in the format used by Ivy.

The example states that the current module is `com.example.platform:inventory-app:1.2.0`. When the module is published to a repository, this identifier allows other modules to declare a dependency on it.

Do not confuse `revision` in `<info>` with the `rev` attribute of `<dependency>`. One is the version of the module being described; the other is the version of a module it depends on.

## 4. Declaring Configurations

A configuration describes a group of dependencies and artifacts usable in a specific context. Common names in Java projects include:

- `compile`: dependencies needed to compile main source code.
- `runtime`: dependencies needed when running the application; typically extends compile dependencies.
- `test`: dependencies for compiling and running tests.
- `default`: standard configuration for other consumers using this module.

You can declare them in `ivy.xml`:

```xml
<configurations>
    <conf name="compile" visibility="public"/>
    <conf name="runtime" visibility="public" extends="compile"/>
    <conf name="test" visibility="private" extends="runtime"/>
    <conf name="default" visibility="public" extends="runtime"/>
</configurations>
```

`extends` allows one configuration to inherit dependencies from another configuration. In the example, `runtime` extends `compile`, `test` extends `runtime`, and `default` extends `runtime`. Therefore, compile dependencies appear in runtime/test through inheritance.

`visibility="public"` allows consumers to see the configuration when using the module. A `private` configuration is for internal module use only and is typically appropriate for the test dependency group. Visibility should match how the module is published and used by consumers.

A configuration is an Ivy concept, not a filesystem directory. Names such as `compile`, `runtime`, or `test` are conventions declared by the descriptor; they take effect only when dependency mappings and Ivy tasks reference those exact names.

## 5. Declaring Dependencies in `<dependencies>`

Each direct dependency typically uses a `dependency` element with `org`, `name`, `rev`, and `conf` attributes:

```xml
<dependencies>
    <dependency org="commons-io"
                name="commons-io"
                rev="2.16.1"
                conf="compile->default"/>

    <dependency org="junit"
                name="junit"
                rev="4.13.2"
                conf="test->default"/>
</dependencies>
```

Meaning:

- `org`: organisation of the requested module.
- `name`: module name requested.
- `rev`: revision to use.
- `conf`: maps the current module's configuration to the dependency's configuration.

In `compile->default`, the left side `compile` is the current module's configuration; the right side `default` is the configuration requested from the dependency module. Thus `commons-io` is placed into the compile configuration. JUnit is placed only into the test configuration.

Multiple mappings can be separated by semicolons, such as `conf="compile->default;runtime->default"`. If a dependency is needed across multiple configurations, write the mapping explicitly instead of relying on hard-to-predict default behavior.

### Direct and Transitive Dependencies

A direct dependency is one declared directly in `ivy.xml`. A transitive dependency is one declared by a direct dependency. Ivy can continue resolving transitive dependencies to build a complete classpath.

For example, the application declares `library-a`, and `library-a` depends on `library-b`. If the dependency is configured as transitive (usually the default), Ivy resolves `library-b` as well according to `library-a`'s descriptor. If transitive is disabled, only the direct dependency is retrieved; the application must declare any other required libraries itself.

## 6. Dependency Mapping and Dependent Module Configurations

Configuration mapping lets you select the exact dependency group from another module. Common forms include:

| Mapping | Meaning |
|---|---|
| `compile->default` | The current module's compile configuration uses the dependency's default configuration |
| `runtime->default` | Runtime uses the dependency's default configuration |
| `test->default` | Test uses the dependency's default configuration |
| `compile->compile;runtime->runtime` | Maps corresponding configurations across both modules |
| `compile->default,runtime->default` | A local configuration can map to multiple dependency configurations |

Example of a dependency exposing custom configurations:

```xml
<dependency org="com.example"
            name="data-model"
            rev="3.1.0"
            conf="compile->api;runtime->runtime"/>
```

Here, the current module uses the dependency's `api` configuration when compiling and its `runtime` configuration when running. This mapping is valid only if the `data-model` module actually publishes those configurations.

Do not guess a library's configuration names. Check the module descriptor or metadata provided by the repository. If a module only has `default`, mapping `->default` is usually the clearest choice.

## 7. Excludes and Controlling Transitive Dependencies

Sometimes a library pulls in an unnecessary dependency or conflicts with a version chosen by the project. You can place an exclude inside a dependency to omit a specific transitive module from that dependency branch:

```xml
<dependency org="com.example"
            name="legacy-reporting"
            rev="2.4.0"
            conf="runtime->default">
    <exclude org="commons-logging"
             module="commons-logging"/>
</dependency>
```

The exclude in this example applies only to `legacy-reporting`'s dependency branch. It does not necessarily remove that module from every other branch in the entire dependency graph.

You can use `transitive="false"` when you do not want Ivy to follow any transitive dependencies of a module:

```xml
<dependency org="com.example"
            name="isolated-tool"
            rev="1.0.0"
            transitive="false"
            conf="test->default"/>
```

When transitive resolution is disabled, you must manually declare any dependencies your code actually uses. Otherwise, compilation may fail with missing-class errors or runtime may encounter `ClassNotFoundException`/`NoClassDefFoundError`.

## 8. Controlling Revisions and Version Conflicts

For reproducible builds, use specific tested revisions:

```xml
<dependency org="org.apache.commons"
            name="commons-lang3"
            rev="3.14.0"
            conf="compile->default"/>
```

Dynamic revisions such as `latest.integration`, `latest.release`, or revision ranges can cause two resolves at different times to select different artifacts. They are useful when tracking new releases during development, yet must be controlled for release builds.

When multiple dependency branches request different revisions of the same module, Ivy applies a conflict manager per configuration. This can be tuned via Ivy settings or descriptor directives, but do not add `force="true"` indiscriminately because it can mask incompatible dependencies.

For example, `force` should only be used when the project makes an explicit decision to pin the whole graph to one revision:

```xml
<dependency org="org.slf4j"
            name="slf4j-api"
            rev="2.0.13"
            force="true"
            conf="compile->default"/>
```

Check the resolution report to see which revision was selected and why. Whenever possible, align dependencies across modules rather than forcing versions in multiple places.

## 9. Declaring Artifacts Published by the Module

The `<publications>` element describes artifacts produced by the current module. For a Java library, the artifact is usually a JAR:

```xml
<publications>
    <artifact name="inventory-app"
              type="jar"
              ext="jar"
              conf="default"/>
</publications>
```

- `name`: artifact name, typically corresponding to the filename without extension.
- `type`: artifact type, e.g. `jar`.
- `ext`: file extension, e.g. `jar`.
- `conf`: configuration to which the artifact is attached.

Declaring publications tells Ivy which artifacts the module will publish or expose. It does not compile Java or build the JAR itself; Ant still needs `javac` and `jar` tasks to produce the physical file before publishing.

For modules that are solely internal applications not published as dependencies, the `<publications>` section may be minimal or omitted depending on workflow. If other modules will depend on it, declare the artifacts and configure publications appropriately.

## 10. Complete `ivy.xml` for a Java Application

The example below describes the `inventory-app` application, using `commons-io` in main code and JUnit in tests:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ivy-module version="2.0">
    <info
        organisation="com.example"
        module="inventory-app"
        revision="1.0.0"
        status="integration"/>

    <configurations>
        <conf name="compile" visibility="public"/>
        <conf name="runtime" visibility="public" extends="compile"/>
        <conf name="test" visibility="private" extends="runtime"/>
        <conf name="default" visibility="public" extends="runtime"/>
    </configurations>

    <publications>
        <artifact name="inventory-app"
                  type="jar"
                  ext="jar"
                  conf="default"/>
    </publications>

    <dependencies>
        <dependency org="commons-io"
                    name="commons-io"
                    rev="2.16.1"
                    conf="compile->default"/>
        <dependency org="junit"
                    name="junit"
                    rev="4.13.2"
                    conf="test->default"/>
    </dependencies>
</ivy-module>
```

In this descriptor:

1. The current module is identified as `com.example:inventory-app:1.0.0`.
2. `runtime` extends `compile`, so compile dependencies are also available at runtime.
3. `test` extends runtime and adds JUnit exclusively for tests.
4. The JAR artifact is published in the `default` configuration.
5. Dependencies are pinned to specific revisions so resolution results are reproducible.

`ivy.xml` describes dependencies and artifacts, whereas `ivysettings.xml` determines where Ivy looks for them. The two files have separate responsibilities.

## 11. Configuring Repositories with `ivysettings.xml`

Ivy needs to know which resolver will locate modules. You can declare a Maven-compatible repository resolver in `ivysettings.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ivysettings>
    <settings defaultResolver="central"/>
    <resolvers>
        <ibiblio name="central" m2compatible="true"/>
    </resolvers>
</ivysettings>
```

The `ibiblio` resolver with `m2compatible="true"` allows Ivy to find artifacts using Maven repository layout conventions. For enterprise projects, you can replace or supplement it with resolvers pointing to internal repositories, proxies, or repository managers.

Do not place sensitive credentials directly in `ivy.xml` or commit passwords into Git. Use credential and secret management mechanisms suited to your build environment.

## 12. Integrating Ivy with Ant

To invoke Ivy tasks from a buildfile, place the Ivy JAR on Ant's classpath and load the antlib. Example assuming the Ivy file is stored at `tools/ivy.jar`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="inventory-app"
         default="resolve-dependencies"
         xmlns:ivy="antlib:org.apache.ivy.ant">

    <property name="ivy.jar" location="tools/ivy.jar"/>
    <property name="build.dir" location="build"/>

    <path id="ivy.lib.path">
        <pathelement location="${ivy.jar}"/>
    </path>

    <taskdef resource="org/apache/ivy/ant/antlib.xml"
             uri="antlib:org.apache.ivy.ant">
        <classpath refid="ivy.lib.path"/>
    </taskdef>

    <target name="resolve-dependencies">
        <ivy:settings file="ivysettings.xml"/>
        <ivy:resolve file="ivy.xml" conf="compile"/>
        <ivy:retrieve
            pattern="${build.dir}/lib/[conf]/[artifact]-[revision].[ext]"
            conf="compile"/>
    </target>

</project>
```

When running `ant resolve-dependencies`, Ant loads the Ivy tasks, reads resolver settings, resolves the `compile` configuration, and retrieves artifacts into `build/lib/compile`. The pattern uses Ivy tokens such as `[artifact]`, `[revision]`, and `[ext]` to generate filenames.

If multiple configurations are needed, you can retrieve `compile`, `runtime`, and `test` separately into corresponding directories. Choose a pattern so that JARs do not overwrite one another when two modules from different organisations share the same artifact name.

### Using cachepath to Build a Classpath

Instead of copying dependencies out to `build/lib`, you can instruct Ivy to construct an Ant path pointing directly to artifacts in the cache:

```xml
<target name="compile" depends="resolve-dependencies">
    <ivy:cachepath pathid="compile.classpath" conf="compile"/>
    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false">
        <classpath refid="compile.classpath"/>
    </javac>
</target>
```

`ivy:cachepath` creates a path usable inside `javac`'s nested `classpath`. This is convenient when there is no need to manage copies of dependencies inside the build directory.

## 13. Commonly Used Ivy Tasks

| Task | Purpose |
|---|---|
| `ivy:settings` | Load resolver/settings configuration |
| `ivy:resolve` | Resolve dependencies and generate a resolve report |
| `ivy:retrieve` | Copy resolved artifacts into a directory according to a pattern |
| `ivy:cachepath` | Create an Ant path pointing to artifacts in the Ivy cache |
| `ivy:report` | Generate a report of resolved dependencies |
| `ivy:publish` | Publish artifacts and module descriptors to a publish-capable resolver |
| `ivy:deliver` | Generate a resolved descriptor with frozen revision information for release workflows |

Typically, `resolve` is the initial step to determine dependencies. `retrieve` is appropriate when JARs are needed in the workspace; `cachepath` is appropriate when tasks only need a classpath. `publish` is a repository release operation requiring a writable resolver.

## 14. Inspecting Resolution Results and Troubleshooting

When Ivy cannot find a dependency, check in order:

1. Are organisation, module, and revision in `<dependency>` correct?
2. Does the `conf` mapping point to a configuration actually published by the dependency?
3. Does `ivysettings.xml` have an appropriate resolver and is that resolver loaded during the build?
4. Does the repository contain the requested revision/artifact?
5. Can the build machine reach the repository and does it have proper credentials?
6. Did a transitive dependency or conflict manager choose an unexpected revision?

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Module not found | Wrong `org`, `name`, or `rev`; repository lacks module | Check coordinates and repository contents |
| Invalid configuration mapping | Using a configuration name that does not exist in dependency module | Inspect dependency's descriptor/metadata and fix right side of mapping |
| JAR missing from retrieve directory | Not resolved yet, retrieved wrong configuration, or wrong pattern | Check resolve report, `conf`, and `pattern` |
| Missing classes at compile time | Dependency not in compile configuration or wrong mapping | Place dependency in `compile` and build classpath from that configuration |
| Missing classes at runtime | Resolved only compile, missing runtime dependency, or transitive disabled | Resolve runtime and check transitive dependencies |
| Unexpected version selected | Conflict manager chose another revision or dynamic revision used | Read resolve report, pin revisions, and configure conflict rules explicitly |
| Works locally, fails to resolve on CI | CI lacks repository permissions, cache, or settings | Standardize resolver/credentials and do not rely on personal cache |
| Module artifact fails to publish | `<publications>` does not match produced file or resolver is read-only | Check name/type/ext, physical file, and resolver write access |

`ivy:report` helps inspect the dependency tree and selected revisions. Keep resolve reports in CI logs when you need to trace differences across builds.

## 15. Rules for Maintainable Dependency Management

- Use stable organisation and module names to identify the project's module.
- Declare configurations reflecting actual usage such as compile, runtime, and test.
- Include dependencies only in the configurations that need them; avoid leaking test libraries into production runtime unnecessarily.
- Prefer specific revisions for release builds so resolution outcomes are reproducible.
- Inspect transitive dependencies and exclude unneeded dependencies with clearly scoped excludes.
- Do not disable transitive resolution unless all libraries required by your code are explicitly declared.
- Keep the `ivy.xml` module descriptor separate from `ivysettings.xml` resolver settings.
- Never place credentials in source control.
- Use `ivy:report` when explaining conflicts or unexpectedly pulled-in dependencies.
- Ensure artifacts in `<publications>` are actually built by the `jar` target before publishing.

## 16. Self-Check Exercises

**Exercise 1.** In `<info>`, which module's version does `revision="1.0.0"` describe?

**Answer:** The current module described in the `ivy.xml` file. Dependency versions are declared separately using the `rev` attribute on `<dependency>` elements.

**Exercise 2.** If you want JUnit to appear only during testing, which configuration should the dependency map to?

**Answer:** The `test` configuration, for example `conf="test->default"`, while ensuring that this configuration is not included in production artifacts.

**Exercise 3.** What does `conf="compile->default"` mean?

**Answer:** The `compile` configuration of the current module uses the `default` configuration published by the dependency module.

**Exercise 4.** Which file determines the repositories Ivy searches for dependencies?

**Answer:** Typically `ivysettings.xml` or the settings configuration loaded into Ivy. `ivy.xml` describes the module and dependencies, not where default resolvers are defined.

**Exercise 5.** How do `ivy:retrieve` and `ivy:cachepath` differ?

**Answer:** `retrieve` copies resolved artifacts into the workspace according to a pattern; `cachepath` creates an Ant path pointing to artifacts in the Ivy cache for tasks like `javac` to use.

## Conclusion

`ivy.xml` describes the current module, its configurations, published artifacts, and required dependencies. Configuration mappings determine which dependencies are used during compile, runtime, or test; Ivy can resolve transitive dependencies as well and build classpaths or retrieve JARs for Ant. By keeping the descriptor separate from resolver settings, using explicit revisions, and checking resolve reports, Java library management becomes organized and consistent across developer machines and CI.