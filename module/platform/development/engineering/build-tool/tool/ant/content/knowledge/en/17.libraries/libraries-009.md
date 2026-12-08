# Transitive Dependencies, Exclusions, and Handling Version Conflicts with Ivy

A Java library often depends on other libraries. When an application declares library A, Ivy can read A's metadata to find library B that A needs, then continue discovering libraries that B needs. Dependencies discovered through one or more such hops are called **transitive dependencies**.

Transitive dependencies allow a build file to declare only the libraries the application uses directly. However, a dependency graph may pull in the same module multiple times at different revisions, or pull in a library the application does not want to use. Apache Ivy provides three sets of mechanisms to control this:

- Deciding whether to follow transitive dependencies.
- Excluding unneeded dependencies with `exclude`.
- Resolving multiple revisions of the same module using a conflict manager.

## 1. Direct and Transitive Dependencies

Suppose the `billing-app` application declares two direct libraries:

```text
billing-app
├── report-engine 3.2
│   └── xml-parser 1.4
└── storage-client 2.1
    └── xml-parser 2.0
```

`report-engine` and `storage-client` are direct dependencies of the application. `xml-parser` is a transitive dependency because the application did not declare it directly; the two upper libraries bring it into the graph.

In Ivy, module metadata is retrieved from repositories. Metadata may be the library's `ivy.xml` file or compatible metadata read by a resolver, such as a POM in a Maven repository. Ivy uses that metadata to trace further dependencies. Therefore, resolution outcomes depend on both the application's descriptor and the metadata of modules in repositories.

A simple descriptor can be declared as follows:

```xml
<ivy-module version="2.0">
    <info organisation="com.example" module="billing-app"/>

    <configurations>
        <conf name="compile"/>
        <conf name="runtime" extends="compile"/>
    </configurations>

    <dependencies>
        <dependency org="org.example" name="report-engine"
                    rev="3.2" conf="runtime->default"/>
        <dependency org="org.example" name="storage-client"
                    rev="2.1" conf="runtime->default"/>
    </dependencies>
</ivy-module>
```

In `conf="runtime->default"`, `runtime` is the current module's configuration and `default` is the configuration selected from the dependency. Configuration mapping restricts which dependencies are used for compile, runtime, or other purposes. A dependency appears in the resolved result for a configuration only if its mapping and metadata permit it.

By default, a module's dependencies are traversed transitively. You can disable this behavior for a specific dependency using `transitive="false"`:

```xml
<dependency org="org.example" name="report-engine"
            rev="3.2"
            conf="runtime->default"
            transitive="false"/>
```

Ivy then fetches this directly declared dependency without following transitive dependencies declared by it. This attribute applies to that specific dependency declaration, not as a global disable switch for the module across the graph. If a transitive library is still brought into the graph by another dependency, it can still appear in the resolution result.

Use `transitive="false"` only when you understand which supporting libraries the application must declare manually. If `report-engine` needs `xml-parser` to function and transitivity is turned off, the application must add the appropriate dependency itself; otherwise, errors may surface only at runtime.

## 2. Excluding Dependencies with `exclude`

Sometimes an application does not want a transitive dependency: that library has been replaced, is disallowed, causes conflicts, or is unused in the implemented feature set. Ivy allows placing `exclude` inside a dependency to omit matching modules from that dependency branch.

For example, `report-engine` brings `xml-parser` into the graph, but the application already chose another compatible parser:

```xml
<dependencies>
    <dependency org="org.example" name="report-engine"
                rev="3.2" conf="runtime->default">
        <exclude org="org.example.parser" module="xml-parser"/>
    </dependency>

    <dependency org="org.example" name="storage-client"
                rev="2.1" conf="runtime->default"/>

    <dependency org="org.example.parser" name="xml-parser"
                rev="2.0" conf="runtime->default"/>
</dependencies>
```

`exclude` sits inside the `report-engine` dependency, so it expresses the decision to omit the parser from that dependency's transitive branch. The `xml-parser` dependency declared directly at the end remains a separate entry point into the graph. This is useful when you want to prevent one branch from bringing in an older revision while explicitly choosing the revision your application uses.

The `org` and `module` attributes identify the module to exclude. You can add conditions by artifact, artifact type, or configuration when narrower scope is needed. Whether wildcards or patterns work depends on the matcher configured in Ivy; when matching an exact module, specify both exact `org` and `module`.

### Excluding Across the Entire Dependency List

If you want to apply the same rule across all dependencies declared in the application's descriptor, place `exclude` directly inside `<dependencies>`:

```xml
<dependencies>
    <exclude org="org.legacy" module="old-xml-api"/>

    <dependency org="org.example" name="report-engine"
                rev="3.2" conf="runtime->default"/>
    <dependency org="org.example" name="storage-client"
                rev="2.1" conf="runtime->default"/>
</dependencies>
```

This is a descriptor-wide exclusion rule rather than being tied to one specific dependency. Choose scope according to intent: nested exclude inside a dependency when only one branch should omit the module; top-level exclude inside `<dependencies>` when that module should be excluded across the application's dependency branches.

### Comparing `exclude` and `transitive="false"`

Both mechanisms can shrink the graph, yet their effects differ significantly:

| Mechanism | Scope | Consequence |
|---|---|---|
| `transitive="false"` | A single declared dependency | Fetches none of that module's transitive dependencies |
| `<exclude .../>` nested in a dependency | A single dependency branch | Omits only matching modules from that branch |
| `<exclude .../>` directly in `<dependencies>` | Dependency branches of the current descriptor | Applies a shared exclusion rule |

If only one library is unwanted, `exclude` expresses the intent more accurately. If you do not want Ivy to follow any transitive dependencies of a library, `transitive="false"` is more suitable, though it requires the application to manage all needed dependencies manually.

Do not add an exclude merely to silence a conflict warning. If the excluded library is still a required dependency of another component, the application may hit `ClassNotFoundException`, `NoClassDefFoundError`, `NoSuchMethodError`, or similar errors at runtime. Before excluding, know which module requires it and whether any replacement version is compatible.

## 3. Version Conflicts in the Dependency Graph

A **version conflict** occurs when the same module—identified by the `organisation` and `module` pair—is requested at multiple different revisions within the same dependency graph.

Continuing the initial example:

```text
billing-app
├── report-engine 3.2
│   └── xml-parser 1.4
└── storage-client 2.1
    └── xml-parser 2.0
```

Ivy sees `org.example.parser:xml-parser` at both revision `1.4` and `2.0`. Without an appropriate conflict-handling rule, the graph cannot treat both revisions as a single module on the classpath. The conflict manager decides which revision to retain or whether to halt resolution.

In default settings, Ivy typically uses the `latest-revision` conflict manager. This manager selects the newest revision according to the configured latest strategy. Hence in the example above, revision `2.0` is typically chosen. However, "latest" is the outcome of Ivy's revision comparison rules, not a guarantee that the newer revision's API is backward-compatible with every library using the older revision.

Modules superseded in the graph may appear as *evicted* in the resolve report. When reading the report, distinguish selected dependencies from dependencies evicted by the conflict manager.

## 4. Common Conflict Managers

A conflict manager governs how Ivy behaves when a module appears at multiple revisions. Representative choices include:

| Manager | Behavior | When to Consider Using |
|---|---|---|
| `latest-revision` | Selects the newest revision according to the latest strategy | When project policy accepts the latest revision in the conflict set |
| `latest-time` | Selects the revision with the most recent publication timestamp | When publication timestamp metadata is the desired criterion |
| `latest-compatible` | Selects the latest revision considered compatible with all conflicting revisions | When needing a compromise choice per compatibility strategy |
| `strict` | Fails with an error when a conflict is detected | When forcing the team to resolve version conflicts explicitly |
| `all` | Keeps all revisions instead of selecting a single one | Only when the system truly needs and can isolate multiple revisions |

`latest-revision` is convenient but can mask breaking changes. `strict` is valuable in CI because the build fails immediately when the graph contains two revisions of the same module, forcing developers to make an explicit policy choice. `all` is not a safe default for a standard application classpath: multiple JARs may contain the same classes, making class loading depend on classpath order and causing hard-to-diagnose bugs.

## 5. Specifying a Conflict Manager in the Descriptor

You can set a rule for a specific module using the `<conflict>` element inside `<dependencies>` in `ivy.xml`:

```xml
<ivy-module version="2.0">
    <info organisation="com.example" module="billing-app"/>

    <configurations>
        <conf name="runtime"/>
    </configurations>

    <dependencies>
        <dependency org="org.example" name="report-engine"
                    rev="3.2" conf="runtime->default"/>
        <dependency org="org.example" name="storage-client"
                    rev="2.1" conf="runtime->default"/>

        <conflict org="org.example.parser"
                 module="xml-parser"
                 manager="strict"/>
    </dependencies>
</ivy-module>
```

When `xml-parser` appears at multiple revisions, the `strict` rule causes resolution to fail so the team must resolve the conflict. The `<conflict>` element binds a policy to the module identified by `org` and `module`; it does not pick a new revision itself or alter dependent libraries' metadata.

Conflict managers must be registered in Ivy settings. Standard managers are usually built into default settings; if a project defines custom managers or uses minimal settings, declare the corresponding manager in `ivysettings.xml`:

```xml
<ivysettings>
    <conflict-managers>
        <conflict-manager name="strict"
                          class="org.apache.ivy.plugins.conflict.StrictConflictManager"/>
    </conflict-managers>
</ivysettings>
```

In the Ant build file, load settings before resolving:

```xml
<project name="billing-build"
         xmlns:ivy="antlib:org.apache.ivy.ant">

    <target name="resolve">
        <ivy:settings file="ivysettings.xml"/>
        <ivy:resolve file="ivy.xml" conf="runtime"/>
    </target>
</project>
```

If per-module rules are not needed, a project can also configure the default conflict manager in settings. When changing the default manager, evaluate the impact across the entire dependency graph resolved using those settings.

## 6. Resolve, Report, and Retrieve in Ant

Ivy provides Ant tasks to resolve the dependency graph, generate reports, and copy resolved artifacts into build directories. Ivy Ant tasks require the Ivy JAR on Ant's classpath, and the build file must declare the `antlib:org.apache.ivy.ant` namespace.

```xml
<project name="billing-build"
         default="prepare-runtime"
         xmlns:ivy="antlib:org.apache.ivy.ant">

    <property name="build.dir" location="build"/>

    <target name="prepare-runtime">
        <ivy:settings file="ivysettings.xml"/>

        <!-- Read ivy.xml and resolve the graph for the runtime configuration. -->
        <ivy:resolve file="ivy.xml" conf="runtime"/>

        <!-- Generate a report to inspect selected and evicted dependencies. -->
        <ivy:report todir="${build.dir}/ivy-report" conf="runtime"/>

        <!-- Copy resolved artifacts into the build's library directory. -->
        <ivy:retrieve conf="runtime"
                      pattern="${build.dir}/lib/[artifact]-[revision].[ext]"/>
    </target>
</project>
```

Role of each task:

- `ivy:settings` loads resolvers, cache, and conflict manager settings from the settings file.
- `ivy:resolve` reads the descriptor, queries repository metadata, and resolves the dependency graph for the chosen configuration.
- `ivy:report` generates a report to inspect the graph, chosen revisions, and evicted dependencies.
- `ivy:retrieve` copies resolved artifacts according to the pattern into a project directory.

Resolve and retrieve are two separate phases. A module may resolve successfully while artifacts have not yet been copied into the directory used by Java or compiler tasks. Ensure retrieve's `conf` matches the configuration to package and that the pattern produces paths referenced by the classpath.

If you want to use artifacts directly from the Ivy cache without copying them, you can construct an Ant path from a resolved configuration:

```xml
<target name="compile">
    <ivy:resolve file="ivy.xml" conf="compile"/>
    <ivy:cachepath conf="compile" pathid="compile.dependencies"/>

    <javac srcdir="src"
           destdir="build/classes"
           includeantruntime="false">
        <classpath refid="compile.dependencies"/>
    </javac>
</target>
```

`ivy:cachepath` creates a path referencing cached artifacts for the selected configuration. Use `ivy:retrieve` when you need a dependency directory that can be inspected or packaged with the build; use `ivy:cachepath` when Ant tasks can reference files directly from the cache.

## 7. Workflow for Handling a Version Conflict

When Ivy reports multiple revisions of the same module, handle it in a verifiable sequence:

1. **Identify the conflicting module.** Use the `org` and `module` pair from the message or report. Do not rely solely on JAR filenames, as different modules can produce similar-looking artifacts.
2. **Trace the branches introducing the module into the graph.** Check which direct dependency pulls in the first revision and which pulls in the other.
3. **Determine what the application actually needs.** Check the APIs used by the libraries, minimum version requirements, and compatibility notes in library release notes.
4. **Choose the narrowest fix.** If one branch pulls in an unnecessary dependency, use `exclude` on that branch. If none of a library's transitive dependencies are used, consider `transitive="false"` and declare required libraries explicitly.
5. **Choose a version policy.** If branches are compatible with a common revision, adjust direct dependencies or the conflict manager so the graph selects that revision. To force the team to resolve conflicts instead of auto-selecting, apply `strict` to the affected module.
6. **Re-resolve and read the report.** Confirm the final revision, evicted dependencies, and retrieved artifacts. Do not rely solely on `resolve` finishing without error.
7. **Run application tests.** Verify compilation and runtime, especially code paths invoking APIs of the module whose revision changed. A valid graph does not prove libraries are binary-compatible with one another.

Avoid using `exclude` to hide every conflict, and avoid blindly picking the highest revision without checking compatibility. If two libraries require incompatible APIs, forcing a single revision onto the classpath only shifts the failure from resolution time to compile or runtime.

## 8. Common Mistakes

1. **Assuming only direct dependencies are downloaded.** Ivy can fetch metadata and continue resolving transitive dependencies. Inspect the graph and configurations instead of merely counting `<dependency>` lines in `ivy.xml`.
2. **Disabling transitivity too broadly.** `transitive="false"` drops a module's entire dependency subtree. When omitting only one library, a targeted `exclude` is more precise.
3. **Placing `exclude` at the wrong scope.** An exclude nested inside a dependency controls that branch; a rule at the `<dependencies>` level applies across the descriptor's branches. Pick the right placement to avoid dropping needed dependencies accidentally.
4. **Assuming an exclude in one branch removes the module from every branch.** The same module can still enter the graph via another dependency or direct declaration. Check all paths in the report.
5. **Treating the latest revision as the most compatible revision.** `latest-revision` applies the latest strategy; it does not verify binary compatibility. Read version requirements and test the application.
6. **Using `all` on a standard classpath.** Keeping multiple revisions of the same module can cause duplicate classes and classpath-order-dependent behavior. Use it only when intentionally isolating and controlling individual revisions.
7. **Resolving one configuration while retrieving another.** Copied artifacts may be missing or fail to match the classpath. Keep configuration names consistent across `resolve`, `report`, `retrieve`, and `cachepath`.
8. **Resolve succeeds yet no JARs appear in the build directory.** `ivy:resolve` resolves the graph; `ivy:retrieve` copies artifacts by pattern. Add a retrieve step if downstream tasks use that directory.
9. **Failing to load the right Ivy settings.** Resolvers and conflict managers may differ from expectations if the build does not load `ivysettings.xml`. Load settings before calling resolve and inspect the generated report.

## References

- [Apache Ivy — Dependency Element](https://ant.apache.org/ivy/history/latest-milestone/ivyfile/dependency.html): declaring dependencies, configuration mappings, and the `transitive` attribute.
- [Apache Ivy — Exclude Element](https://ant.apache.org/ivy/history/latest-milestone/ivyfile/exclude.html): excluding dependencies at the module or dependency level.
- [Apache Ivy — Conflict Management](https://ant.apache.org/ivy/history/latest-milestone/concept.html#conflicts): conflict concepts and how Ivy selects revisions.
- [Apache Ivy — Conflict Manager](https://ant.apache.org/ivy/history/latest-milestone/settings/conflict-managers.html): available conflict managers and manager configuration.
- [Apache Ivy — Ant Tasks](https://ant.apache.org/ivy/history/latest-milestone/use/ant.html): integrating Ivy into Apache Ant build files.