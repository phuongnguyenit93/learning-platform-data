# Differences in Target Naming, Overriding, and Dependencies with import vs. include

When an Apache Ant project has multiple build files, we often separate shared targets into standalone files and pull them into the main build. Ant offers two project-level mechanisms: `<import>` and `<include>`. Both read another build file into the currently running project, but they handle target naming and `depends` relationships differently.

These differences determine whether the main build can override shared targets, which dependency targets are invoked inside the loaded file, and whether the same file can be loaded multiple times under different names.

## 1. Two ways to reuse build files

Suppose a project has a `common.xml` file containing shared targets such as `init`, `compile`, and `package`. The main build can use:

```xml
<project name="application" default="build" basedir=".">
    <import file="build-support/common.xml"/>

    <target name="build" depends="package"/>
</project>
```

Or:

```xml
<project name="application" default="build" basedir=".">
    <include file="build-support/common.xml"/>

    <target name="build" depends="common.package"/>
</project>
```

If the project in `common.xml` is named `common`, the two approaches produce different target names. `import` keeps the original target names so the main build can replace implementations; `include` always places targets under a prefix to keep the loaded file's targets as an isolated group.

`<import>` has been available since Ant 1.6. `<include>` has been available since Ant 1.8.0. The `as` and `prefixSeparator` attributes are also supported since Ant 1.8.0. Both elements must be declared at the project level, never inside a target.

## 2. How import names targets

When importing a build file, targets in that file can be referenced both by their original unprefixed names and by prefixed names. The default prefix is the `name` attribute of the `<project>` element in the imported file. You can change the prefix using the `as` attribute.

Example `build-support/common.xml`:

```xml
<project name="common">
    <target name="init">
        <mkdir dir="build"/>
        <echo message="Common init"/>
    </target>

    <target name="compile" depends="init">
        <echo message="Common compile"/>
    </target>

    <target name="package" depends="compile">
        <echo message="Common package"/>
    </target>
</project>
```

Main build:

```xml
<project name="application" default="build" basedir=".">
    <import file="build-support/common.xml"/>

    <target name="build" depends="common.package"/>
</project>
```

Imported targets can be accessed by these names:

| Original name in `common.xml` | Unprefixed name | Default prefixed name |
|---|---|---|
| `init` | `init` | `common.init` |
| `compile` | `compile` | `common.compile` |
| `package` | `package` | `common.package` |

The unprefixed name is the one that can be overridden by a target in the main build. The prefixed name still allows invoking the original implementation from the imported file.

## 3. Overriding targets when using import

This is the standout capability of `<import>`. If the main build defines a target with the same name as a target in the imported file, the main build's target takes precedence.

For example, the main build replaces `init`:

```xml
<project name="application" default="build" basedir=".">
    <import file="build-support/common.xml"/>

    <target name="init">
        <mkdir dir="build/application"/>
        <echo message="Application-specific init"/>
    </target>

    <target name="build" depends="compile"/>
</project>
```

In this case, the name `init` points to the main build's implementation. The `common.init` target can still reach the original implementation in `common.xml`.

When running the imported `compile` target, its dependency remains `init` because `import` does not rewrite `depends` lists in the imported file. Therefore `compile` calls the regular `init` target, and the main build's implementation is used.

Execution flow:

```text
application.build
       |
       v
common.compile (called by name compile)
       |
       v
application.init (overrides common's init)
       |
       v
common.compile tasks
```

If you want to invoke the original `init` implementation, you can explicitly reference the prefixed name `common.init`. For example, a new target can depend on `common.init` before performing custom initialization.

Overriding lets a shared build provide a default workflow while individual projects swap out specific steps without copying the entire build file. In return, you must understand that unprefixed dependencies of imported targets can be redirected to the new implementation.

## 4. Prefixing imports with the as attribute

The `as` attribute assigns an explicit prefix to imported targets:

```xml
<project name="application" default="build" basedir=".">
    <import file="build-support/common.xml" as="shared"/>

    <target name="build" depends="shared.package"/>
</project>
```

The prefixed aliases are now `shared.init`, `shared.compile`, and `shared.package`. Unprefixed names are still added to the project and remain overridable.

If there is no same-named target in the main build, the unprefixed name also invokes the imported target. If there is a colliding target, the main build's target takes precedence; the prefixed name accesses the original implementation.

Prefixes are helpful when the project name in the shared file does not fit the project's naming convention, or when you want to clearly indicate the role of a target group:

```xml
<import file="build-support/java.xml" as="java"/>
<import file="build-support/docs.xml" as="docs"/>
```

Then you can call `java.compile`, `java.jar`, and `docs.javadoc` to make each target's group clear.

## 5. How include names targets

Unlike `import`, `<include>` only exposes targets under prefixed names. The default prefix is the project `name` in the included file; if that file declares no project name, `as` must be supplied.

Using `common.xml` from the previous example:

```xml
<project name="application" default="build" basedir=".">
    <include file="build-support/common.xml"/>

    <target name="build" depends="common.package"/>
</project>
```

Targets are named solely as:

```text
common.init
common.compile
common.package
```

No unprefixed targets named `init`, `compile`, or `package` are added to the main build. Consequently, the main build cannot override an included file's target by defining a target with the same base name.

The prefix can be changed:

```xml
<include file="build-support/common.xml" as="shared"/>
```

Target names then become `shared.init`, `shared.compile`, and `shared.package`.

## 6. Include rewrites depends to keep target groups independent

The second major difference is how Ant handles dependencies in the loaded file.

With `import`, `depends` lists keep their original names. With `include`, Ant rewrites target names in `depends` using the same prefix as the included file.

In `common.xml`:

```xml
<project name="common">
    <target name="init">
        <echo message="Common init"/>
    </target>

    <target name="compile" depends="init">
        <echo message="Common compile"/>
    </target>
</project>
```

If used as:

```xml
<include file="build-support/common.xml" as="shared"/>
```

Ant creates the equivalent relationship:

```text
shared.compile
      |
      v
shared.init
```

When running `ant shared.compile`, Ant calls `shared.init` first. Even if the main build defines an `init` target, it does not replace `shared.init` because the dependency was rewritten to the prefixed name.

As a result, the included file preserves its internal flow. The author of the shared file retains control over which targets execute when another target depends on them.

## 7. Example comparing import and include with the same dependency

Suppose `nested.xml` contains:

```xml
<project name="nested">
    <target name="setUp">
        <property name="build.message" value="value from nested"/>
        <echo message="nested setUp"/>
    </target>

    <target name="show" depends="setUp">
        <echo message="${build.message}"/>
    </target>
</project>
```

### 7.1. Running with import

```xml
<project name="main" default="run" basedir=".">
    <import file="nested.xml" as="nested"/>

    <target name="setUp">
        <property name="build.message" value="value from main"/>
        <echo message="main setUp"/>
    </target>

    <target name="run" depends="nested.show"/>
</project>
```

`nested.show` keeps the unprefixed `setUp` dependency. The main build's `setUp` target overrides the imported target of the same name, so `main setUp` runs first. The `build.message` property receives the value from `main`.

### 7.2. Running with include

```xml
<project name="main" default="run" basedir=".">
    <include file="nested.xml" as="nested"/>

    <target name="setUp">
        <property name="build.message" value="value from main"/>
        <echo message="main setUp"/>
    </target>

    <target name="run" depends="nested.show"/>
</project>
```

`nested.show` is included as a target with dependency `nested.setUp`. The main build's `setUp` target does not replace that dependency. Therefore `nested setUp` runs and the property is set by the target inside `nested`.

| Configuration | Invoked target name | Dependency inside `show` | Executed target |
|---|---|---|---|
| Import | `nested.show` | `setUp` | `main`'s `setUp` target if overridden |
| Include | `nested.show` | `nested.setUp` | `setUp` target inside `nested` |

This example clearly highlights the difference in dependency control: `import` allows the main build to replace a shared step's implementation; `include` preserves the internal wiring of the included file.

## 8. Comparison table of import and include

| Criterion | `<import>` | `<include>` |
|---|---|---|
| Ant version | Since Ant 1.6 | Since Ant 1.8.0 |
| Imported target names | Original unprefixed name and prefixed name | Prefixed name only |
| Default prefix | Project name in the loaded file | Project name in the loaded file |
| `as` attribute | Changes the prefix of prefixed aliases | Changes the prefix of all included targets |
| Overriding targets from main file | Yes; unprefixed same-named main target takes precedence | Not overridable by base name since included targets only have prefixed names |
| Dependency names in sub-file | Kept as-is | Rewritten to prefixed names |
| Keeps internal dependencies isolated | No; unprefixed dependencies can be replaced by main | Yes; dependencies are prefixed |
| Loading the same file multiple times | Cannot import the same file multiple times | Can include multiple times with different prefixes |
| Typical purpose | Providing default targets that can be customized/overridden | Bringing a self-contained group of targets into the project |

Quick rule from the Ant documentation: use `import` if you want to override targets; use `include` if you do not need overriding and want to preserve the loaded file's internal dependencies.

## 9. Changing the separator with prefixSeparator

By default, Ant uses a dot `.` between the prefix and the target name:

```xml
<include file="build-support/common.xml" as="shared"/>
```

Target names are `shared.init`, `shared.compile`, and `shared.package`.

You can change the separator with `prefixSeparator`:

```xml
<include file="build-support/common.xml"
         as="shared"
         prefixSeparator="-"/>
```

Target names become `shared-init`, `shared-compile`, and `shared-package`.

This attribute also works with `import`:

```xml
<import file="build-support/common.xml"
        as="shared"
        prefixSeparator="_"/>
```

Then the prefixed aliases are `shared_init`, `shared_compile`, etc. Keep a consistent separator convention across the repository; the default dot is easy to recognize and matches Ant documentation examples.

## 10. Using the same included file multiple times

A distinctive feature of `include` is that the same build file can be loaded multiple times with different prefixes. This is useful when a group of targets is parameterized by properties and needs to appear under multiple names in the same project.

Example:

```xml
<project name="multi-module" default="build-all" basedir=".">
    <include file="build-support/module-targets.xml" as="frontend"/>
    <include file="build-support/module-targets.xml" as="backend"/>

    <target name="build-all" depends="frontend.package,backend.package"/>
</project>
```

If the included file defines `compile` and `package` targets, Ant creates:

```text
frontend.compile
frontend.package
backend.compile
backend.package
```

Internal dependencies are also prefixed per include:

```text
frontend.package -> frontend.compile
backend.package  -> backend.compile
```

You cannot `<import>` the same file multiple times like this. If you want to reuse a target set under multiple independent namespaces, `include` is the right option.

Note that prefixes only distinguish target names. Ant properties still belong to the same project and are immutable; `include` does not create a separate property namespace for each inclusion. If the shared file declares the same property in both inclusions, the first declaration may determine the value and the second cannot overwrite it. Design input properties or module configurations carefully.

## 11. Import and include are top-level tasks

These two elements are processed when Ant parses the build file, not as runtime tasks inside a target. Therefore, do not write:

```xml
<!-- Invalid: import/include cannot be placed inside a target. -->
<target name="load-common">
    <import file="build-support/common.xml"/>
</target>
```

Place them directly inside `<project>`:

```xml
<project name="application" default="build">
    <import file="build-support/common.xml"/>

    <target name="build" depends="common.package"/>
</project>
```

Because `import`/`include` happen during project parsing, you cannot use them as conditional branches invoked arbitrarily at runtime. If you need to choose a build file based on configuration, use a property supplied before Ant parses the build file, such as a command-line property:

```xml
<import file="build-support/${build.platform}.xml"/>
```

The property value must be available when Ant reads the `import` element. Pass it from the command line:

```bash
ant -Dbuild.platform=windows build
```

Do not rely on a `<property>` task inside a target to supply the value for `file`, since `import`/`include` are evaluated during build file parsing before normal targets run.

## 12. File paths and the ant.file property

For both `import` and `include`, if `file` is a relative path, Ant resolves it relative to the build file declaring the `import`/`include` element. This rule differs from many other Ant path attributes, which normally resolve relative to `basedir`.

Example layout:

```text
workspace/
├── build.xml
└── build-support/
    ├── common.xml
    └── config/
        └── defaults.properties
```

In `build.xml`:

```xml
<import file="build-support/common.xml"/>
```

The path `build-support/common.xml` is resolved relative to `build.xml`. Inside the imported/included file, `${basedir}` remains tied to the main project; it does not automatically change to the directory containing the shared file.

Ant provides the special property `ant.file` for the main build file and `ant.file.<project-name>` for each imported/included file. `<project-name>` comes from the `name` attribute of `<project>` in that file; it does not change with the `as` attribute used to prefix target names. You can use this property to locate the shared build file and find accompanying resources.

For example, if the project in `common.xml` has `name="common"`, even when loaded with `as="shared"`:

```xml
<import file="build-support/common.xml" as="shared"/>
<property name="common.config"
          location="${ant.file.common}/../config/defaults.properties"/>
```

The special property name is tied to the project name inside the loaded file, whereas prefixed target names use the `as` value if specified. In the example above, targets are called as `shared.init`, while the path property remains `ant.file.common`. If the file declares no `name`, the corresponding `ant.file.<project-name>` property is not set; declare a stable project name if you need relative resource references.

In multi-level build systems, nested relative paths can become hard to trace. For critical configuration files, consider normalizing paths or using properties based on `ant.file.<project-name>` to avoid depending on the current working directory.

## 13. The optional attribute

By default, Ant fails if an imported or included file does not exist. The `optional="true"` attribute skips a missing file:

```xml
<import file="build-support/local-overrides.xml" optional="true"/>
```

Or:

```xml
<include file="build-support/optional-tools.xml" optional="true"/>
```

Use `optional` only for genuinely optional extensions. Do not mark a file containing core targets like `compile` or `package` as optional if its absence should be treated as a configuration error. Skipping a critical file allows the build to proceed without required targets and fail only at a later step.

## 14. Extension points: extending workflows without overriding targets

Besides overriding targets through `import`, Ant provides `extension-point` (since Ant 1.8.0). An extension point is a named hook allowing an imported build file to define places where the main build can attach additional targets.

Shared file:

```xml
<project name="java-build">
    <target name="create-layout">
        <mkdir dir="build/classes"/>
    </target>

    <extension-point name="before-compile" depends="create-layout"/>

    <target name="compile" depends="before-compile">
        <javac srcdir="src/main/java"
               destdir="build/classes"
               includeantruntime="false"/>
    </target>
</project>
```

The main build imports the file and contributes a target:

```xml
<project name="application" default="compile" basedir=".">
    <import file="build-support/java-build.xml"/>

    <target name="generate-sources" extensionOf="before-compile">
        <echo message="Generate sources before javac"/>
    </target>
</project>
```

The `generate-sources` target is attached to the `before-compile` extension point. The intended flow is creating layout, running `generate-sources`, and then compiling.

If multiple targets extend the same extension point, do not rely on relative order among those extending targets. If one target must run after another, declare `depends` explicitly. Extension points are useful when a shared file wants to publish valid extension hooks without requiring the main build to replace entire targets.

## 15. How to choose import vs. include in a project

Choose based on how much control the main build needs:

**Use import when:**

- The shared file provides default implementations for standard targets.
- A project needs to replace a target like `compile`, `test`, or `package` while keeping that target name.
- Dependencies of imported targets should point to the main build's customized implementation.
- You need to access the original implementation via its prefixed alias to extend or delegate to it.

**Use include when:**

- The loaded file is a self-contained group of targets.
- You do not want targets in the main file to accidentally alter internal dependencies.
- You want the same file to appear multiple times with different prefixes.
- You want target names to clearly display namespaces such as `frontend.compile` or `backend.compile`.

If you only want to reuse a few macros, properties, or paths without bringing targets into the project, consider separating them into another build support file or using an appropriate mechanism. `import`/`include` primarily solve build file and target reuse.

## 16. Common errors

| Symptom | Common cause | Resolution |
|---|---|---|
| `Target ... does not exist` after include | Calling unprefixed name | Call `prefix.target` according to `as` or project name |
| Main target fails to override included target | `include` only creates prefixed target names | If overriding is needed, use `import` or attach via extension points |
| Import runs the wrong `init` target | Imported target's dependency keeps unprefixed name and main overrode it | Use the prefixed alias if calling the original implementation |
| Include runs unexpected dependencies | Overlooked that Ant rewrote `depends` | Check prefixed targets and call the proper namespaced target |
| Import/include cannot find file | Relative path resolves from the build file declaring `import`/`include` | Check file location; use proper path or property |
| Resource in shared file not found | Used `${basedir}` assuming it is the included file's directory | Use `ant.file.<project-name>` to locate the build file |
| Importing the same file multiple times fails | `import` does not support loading the same file multiple times | Use `include` with distinct prefixes if multiple namespaces are needed |
| Two inclusions sharing properties conflict | Ant properties belong to the same project and are immutable | Design separate input properties; do not expect automatic property namespacing |
| Optional file missing but build proceeds without targets | Placed `optional="true"` on an essential file | Use `optional` only for truly optional extensions |

## 17. Practice exercises

1. Create `common.xml` with `init`, `compile`, and `package` targets; declare chained dependencies.
2. Import the file into the main build and run targets using both unprefixed and prefixed names.
3. Define a new `init` target in the main build; observe which implementation the imported `compile` target invokes.
4. Invoke the `common.init` alias to run the original implementation in the imported file.
5. Replace `import` with `include`; update calls to `common.package` and observe the prefixed dependencies.
6. Define an `init` target in the main build while using `include`; confirm it does not replace `common.init`.
7. Use `as="shared"` and `prefixSeparator="-"`; list the new target names.
8. Include the same file twice with prefixes `frontend` and `backend`, then invoke both separate package targets.
9. Test `optional="true"` with a nonexistent file and compare against the default behavior.
10. Add an extension point `before-compile` and a `generate-sources` target using `extensionOf`.

After these exercises, learners should be able to explain three points: which names targets receive after `import`/`include`, which targets can override others, and whether dependencies are preserved or rewritten with prefixes.

## 18. Notes for organizing shared builds

`import` and `include` both split builds into multiple files, yet they represent different contracts. `import` fits when the main build needs the right to swap target implementations and wants unprefixed dependencies to follow overridden targets. `include` fits when the shared file needs to keep its namespace and internal dependencies independent.

Give projects and prefixes meaningful names, declare target dependencies explicitly, avoid relying on immutable properties across multiple inclusions, and use extension points when extending a workflow without replacing original targets. Once target naming and `depends` rewriting are clear, multi-file builds become predictable and easier to maintain.

## 19. References

- [Apache Ant Manual: Import Task](https://ant.apache.org/manual/Tasks/import.html)
- [Apache Ant Manual: Include Task](https://ant.apache.org/manual/Tasks/include.html)
- [Apache Ant Manual: Targets and Extension-Points](https://ant.apache.org/manual/targets.html)