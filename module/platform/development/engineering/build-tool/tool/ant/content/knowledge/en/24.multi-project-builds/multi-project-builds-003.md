# Invoking Same-Buildfile Targets with antcall and Distinguishing It from depends

In Apache Ant, a build file typically has multiple targets such as `clean`, `compile`, `test`, `package`, and `release`. Targets can depend on one another or invoke another target to perform part of the work. Two mechanisms that are easily confused are a target's `depends` attribute and the `antcall` task.

Both can cause another target to run, but they serve two different ways of organizing a build:

- `depends` declares a dependency relationship within the same build graph. The depended-on target runs before the current target within the same project invocation.
- `antcall` invokes another target in the same build file through a new project context. It can pass properties for that invocation and is suited for workflows that need to re-run a target with dedicated configuration.

Choosing the right mechanism keeps the build file easy to understand, avoids unnecessary repeated runs, and prevents confusion about properties or references shared across targets.

## 1. Targets and Dependency Relationships in Ant

A target is a named unit of work in a build file. For example:

```xml
<project name="sample-app" default="package">

    <target name="clean">
        <delete dir="build"/>
    </target>

    <target name="compile">
        <mkdir dir="build/classes"/>
        <javac srcdir="src" destdir="build/classes"/>
    </target>

    <target name="package">
        <jar destfile="dist/sample-app.jar" basedir="build/classes"/>
    </target>

</project>
```

In this example, the three targets are declaratively independent. If you run `ant package`, Ant only runs the `package` target; it does not automatically infer that `clean` or `compile` should run first.

To describe the order of work, you can declare dependency relationships using `depends`:

```xml
<target name="package" depends="compile">
    <mkdir dir="dist"/>
    <jar destfile="dist/sample-app.jar" basedir="build/classes"/>
</target>
```

When running `ant package`, Ant executes `compile` first and then runs the body of `package`.

This is the standard way to describe a build pipeline: a target states its prerequisites, and Ant orders execution according to dependency relationships.

## 2. Using depends to Declare Prerequisites

The `depends` attribute accepts a comma-separated list of target names:

```xml
<target name="compile">
    <echo message="Compile source"/>
</target>

<target name="test" depends="compile">
    <echo message="Run tests"/>
</target>

<target name="package" depends="compile,test">
    <echo message="Create archive"/>
</target>
```

When running:

```bash
ant package
```

Ant ensures prerequisites execute before the `package` target. Because `test` also depends on `compile`, the `compile` target is not run a second time within the same project invocation.

This relationship can be represented as:

```text
package
  |
  +-- compile
  |
  +-- test
        |
        +-- compile
```

Even though `compile` appears on two branches, Ant executes that target only once within the same build invocation. Targets are processed in dependency order; the list in `depends` is written in the order you want Ant to evaluate the prerequisites.

### Characteristics of depends

- Dependency relationships are statically declared in the `depends` attribute.
- Prerequisites run before the dependent target.
- All targets run in the same project context.
- Properties set in a prerequisite can be used by targets that run later.
- A target executes only once in the same project invocation, even when multiple targets depend on it.
- `depends` has no mechanism to pass dedicated parameters for each target run.

If the goal is simply to ensure `compile` runs before `package`, `depends` is usually the most appropriate choice.

## 3. What Is antcall?

`antcall` is a task used to invoke another target in the **same build file**. Unlike `depends`, this call executes as a new project run, with its own project context.

Basic syntax:

```xml
<target name="build-all">
    <antcall target="compile"/>
</target>
```

Where:

- `target` is the name of the target to invoke.
- The `antcall` task sits inside the body of a currently executing target.
- The invoked target still belongs to the current build file.
- Ant creates a new project context for the call; properties and references are passed according to `antcall`'s rules.

Example:

```xml
<project name="antcall-demo" default="build-all">

    <target name="compile">
        <echo message="Compile in called target"/>
    </target>

    <target name="build-all">
        <echo message="Start build-all"/>
        <antcall target="compile"/>
        <echo message="Finish build-all"/>
    </target>

</project>
```

Running `ant build-all` executes the body of `build-all`, invokes the `compile` target, and then returns to continue the rest of `build-all`.

### antcall Is Not a Java Method Call

`antcall` looks like a function call, but it does not have full function semantics:

- No direct return value to the calling target.
- Does not share the project context with the calling target.
- Properties created in the called project do not automatically return to the calling project.
- Properties can be passed into the called project using nested `param`.
- The called target can run again in a new project invocation.

Think of `antcall` as a nested build execution inside the current build, rather than a method that can return a result.

## 4. Passing Parameters to a Target with Nested param

A useful aspect of `antcall` is that it can pass dedicated properties to the called target via the nested `<param>` element.

Example:

```xml
<project name="multi-module" default="build-all" basedir=".">

    <target name="build-all">
        <antcall target="build-module">
            <param name="module.name" value="core"/>
        </antcall>

        <antcall target="build-module">
            <param name="module.name" value="web"/>
        </antcall>
    </target>

    <target name="build-module">
        <echo message="Building module: ${module.name}"/>
        <echo message="Source: modules/${module.name}/src"/>
    </target>

</project>
```

The two calls pass different values for the `module.name` property. The `build-module` target can use the same configuration to process each module.

When running `ant build-all`, the first call receives `core`, and the second call receives `web`. Each call has its own project context, so the same target can be used with different sets of input properties.

### Common Attributes of param

```xml
<antcall target="build-module">
    <param name="module.name" value="core"/>
    <param name="module.output" location="build/core"/>
</antcall>
```

- `name` is the property name in the called project.
- `value` passes a string value.
- `location` passes a path processed by Ant according to location rules.

Use meaningful property names such as `module.name`, `module.output`, or `release.channel` so the called target is easy to understand.

### Avoiding Property Name Collisions

Ant properties are immutable: once set in a project, a subsequent regular property declaration does not replace the old value.

By default, `antcall` inherits properties from the calling project. Therefore, if the parent project already has the property `module.name`, passing `<param name="module.name" .../>` intending to change the value may not produce the expected result because the property was already inherited.

To avoid confusion:

- Use distinct property names for parameters of the called target.
- Do not pre-declare the same name in the parent project if each call should receive its own value.
- Or set `inheritAll="false"` when you want to restrict passing regular properties of the parent project, then explicitly pass the values the target needs.

Example:

```xml
<antcall target="build-module" inheritAll="false">
    <param name="module.name" value="core"/>
    <param name="release.version" value="2.4.0"/>
</antcall>
```

When `inheritAll="false"`, regular properties of the parent project are not passed wholesale to the new project; user properties from the command line are still inherited per Ant's mechanism. Therefore, if the called target needs another configuration property, pass it explicitly with `param` or set a default value in the build file.

## 5. Property Inheritance with inheritAll

`antcall` has the `inheritAll` attribute to control passing properties from the calling project to the created project:

| Value | Behavior |
|---|---|
| `true` | Inherit all properties from the calling project; this is the default |
| `false` | Do not inherit all regular properties; user properties passed from the command line may still be inherited |

Default example:

```xml
<property name="release.version" value="2.4.0"/>

<target name="show-version">
    <echo message="Version: ${release.version}"/>
</target>

<target name="release">
    <antcall target="show-version"/>
</target>
```

Because `inheritAll` defaults to `true`, the `show-version` target can read the `release.version` property from the calling project.

If changed to:

```xml
<target name="release">
    <antcall target="show-version" inheritAll="false"/>
</target>
```

then regular properties declared in the parent project are no longer passed wholesale. The called target must set its own default value or receive the property via `param`.

### When Should You Use inheritAll="false"?

Use it when the called target needs a restricted property environment, or when you want to explicitly define input values instead of depending on the entire state of the calling project.

However, do not set `inheritAll="false"` mechanically. If the called target depends on many shared build properties, you will have to pass or re-declare all of them. Choose based on the level of independence the target needs.

## 6. References and inheritRefs

In addition to properties, a build file can contain references such as path datatypes, filesets, or data objects registered with `id`.

Example:

```xml
<path id="shared.classpath">
    <pathelement location="lib/application-api.jar"/>
</path>
```

References are not inherited by default via `antcall`. The `inheritRefs` attribute controls passing references:

| Value | Behavior |
|---|---|
| `true` | Inherit references of the calling project |
| `false` | Do not automatically inherit references; this is the default |

You can enable inheritance:

```xml
<antcall target="compile-module" inheritRefs="true">
    <param name="module.name" value="core"/>
</antcall>
```

Or pass a specific reference with nested `<reference>`:

```xml
<antcall target="compile-module">
    <param name="module.name" value="core"/>
    <reference refid="shared.classpath"/>
</antcall>
```

Nested `reference` can use `torefid` if you want to register the reference under a different name in the called project:

```xml
<antcall target="compile-module">
    <reference
        refid="shared.classpath"
        torefid="module.classpath"/>
</antcall>
```

When passing references, check the Ant documentation and the datatype/task in use to ensure the object can be shared as intended. For simple paths or configurations, redefining them in the called project is sometimes easier to understand than passing a complex reference.

## 7. Dependencies of the Called Target Are Also Executed

When `antcall` invokes a target that has `depends`, Ant also executes the prerequisites of that target in the new project context.

Example:

```xml
<target name="prepare-module">
    <echo message="Prepare module environment"/>
</target>

<target name="compile-module" depends="prepare-module">
    <echo message="Compile module ${module.name}"/>
</target>

<target name="build-all">
    <antcall target="compile-module">
        <param name="module.name" value="core"/>
    </antcall>
</target>
```

When `build-all` invokes `compile-module`, Ant runs `prepare-module` in the called project before running `compile-module`.

If `build-all` invokes `compile-module` twice, each call is a separate project invocation. Therefore, prerequisites may be executed again on each call. This is an important difference from `depends`, where a prerequisite executes only once within the same project invocation.

Do not place time-consuming operations or heavy side effects in prerequisites of a target repeatedly invoked via `antcall` if you do not want them to re-run.

## 8. Direct Comparison of antcall and depends

| Criterion | `depends` | `antcall` |
|---|---|---|
| Declaration style | Attribute on a target | Task inside a target body |
| Primary purpose | Declare prerequisites | Invoke a target in the same build file |
| Project context | Shares the same project invocation | Creates a new project context for the call |
| Passing parameters | No per-prerequisite parameters | Has nested `param` to pass properties |
| Properties from called target | Set in the same project and usable in later targets | Properties created in the child project do not automatically return to the calling project |
| References | Shared within the project | Not inherited by default; has `inheritRefs` or nested `reference` |
| Repeated execution | A target runs only once in the same project invocation | Each call has its own project invocation, so the target can run again |
| Target dependencies | Run before the dependent target | Dependencies of the called target also run in the child project |
| Cost and complexity | Generally simpler and lighter | Creates a new project context; requires attention to passing properties/references |
| Suitable cases | `compile` before `test`, `test` before `package` | Same target needs to run multiple times with separate input property sets |

### Quick Selection Rule

Use `depends` when you are describing the mandatory order of a workflow:

```xml
<target name="test" depends="compile"/>
<target name="package" depends="test"/>
<target name="release" depends="package"/>
```

Consider `antcall` when you genuinely need to re-invoke the same target in a separate project context, such as sharing build logic for multiple modules with different input properties:

```xml
<target name="build-all">
    <antcall target="build-module">
        <param name="module.name" value="core"/>
    </antcall>
    <antcall target="build-module">
        <param name="module.name" value="web"/>
    </antcall>
</target>
```

Do not use `antcall` merely to replace a simple prerequisite relationship. That makes the build harder to follow and can cause prerequisites to run multiple times.

## 9. Example: Same Target Processing Multiple Modules

Suppose the repository has:

```text
workspace/
├── build.xml
├── modules/
│   ├── core/
│   │   └── src/
│   ├── web/
│   │   └── src/
│   └── cli/
│       └── src/
└── build/
```

You want to reuse one target to process each module:

```xml
<project name="multi-module" default="build-all" basedir=".">

    <property name="modules.dir" location="modules"/>
    <property name="build.dir" location="build"/>

    <target name="build-all">
        <antcall target="build-module">
            <param name="module.name" value="core"/>
        </antcall>

        <antcall target="build-module">
            <param name="module.name" value="web"/>
        </antcall>

        <antcall target="build-module">
            <param name="module.name" value="cli"/>
        </antcall>
    </target>

    <target name="build-module">
        <property
            name="module.src.dir"
            location="${modules.dir}/${module.name}/src"/>
        <property
            name="module.classes.dir"
            location="${build.dir}/${module.name}/classes"/>

        <mkdir dir="${module.classes.dir}"/>
        <javac
            srcdir="${module.src.dir}"
            destdir="${module.classes.dir}"
            includeantruntime="false"
            encoding="UTF-8"/>

        <echo message="Built module ${module.name}"/>
    </target>

</project>
```

Each invocation of `build-module` receives a different `module.name`. Because each `antcall` creates a separate project context, properties set inside the target are scoped to that invocation; the next call can compute paths for a different module.

This example fits when modules share the same basic workflow but need separate inputs. In a real project, you can add a classpath, resource copying, or test targets for each module.

### Note on Output Directories

A new project context does not mean the filesystem is isolated. If two calls write to the same output directory, they can still overwrite each other's data. Create an output directory per module or build ID, such as `${build.dir}/${module.name}`, to separate results.

## 10. Example: depends Is Better Suited for a Standard Pipeline

For a single application, a standard workflow usually does not need `antcall`:

```xml
<project name="single-app" default="release" basedir=".">

    <target name="clean">
        <delete dir="build"/>
        <delete dir="dist"/>
    </target>

    <target name="compile">
        <mkdir dir="build/classes"/>
        <javac
            srcdir="src/main/java"
            destdir="build/classes"
            includeantruntime="false"
            encoding="UTF-8"/>
    </target>

    <target name="test" depends="compile">
        <echo message="Run unit tests"/>
    </target>

    <target name="package" depends="test">
        <mkdir dir="dist"/>
        <jar
            destfile="dist/single-app.jar"
            basedir="build/classes"/>
    </target>

    <target name="release" depends="package">
        <echo message="Release package is ready"/>
    </target>

</project>
```

When running `ant release`, Ant automatically resolves the prerequisite chain:

```text
compile -> test -> package -> release
```

Each target runs in the same project context. Properties, path references, and build state are shared according to Ant's normal rules. This is a concise, direct way to express a fixed-order pipeline.

If you want `release` to always run `clean` first, you can add `clean` to the dependency graph, but pay attention to ordering: `clean` must not run after `compile` or delete outputs before packaging.

## 11. Limitations and Common Mistakes When Using antcall

### Expecting Properties from a Child Target to Return to the Parent Target

The called project is a separate project context. If the child target sets a property:

```xml
<target name="child">
    <property name="generated.value" value="hello"/>
</target>

<target name="parent">
    <antcall target="child"/>
    <echo message="${generated.value}"/>
</target>
```

Do not expect `parent` to see `generated.value` created by `child`. Properties set in a child project do not automatically propagate back to the parent project.

If you need to pass results between stages, use an appropriate mechanism such as writing to a properties file and reloading it, creating an artifact, or using a task with explicit output mechanisms. Do not treat `antcall` like a function returning a value.

### Using antcall for Simple Prerequisites

If target `package` simply needs `compile` to run first, write `depends="compile"`. Calling `<antcall target="compile"/>` inside the target body creates an extra project context and can cause `compile` to run again, whereas a prerequisite relationship expresses the intent directly.

### Forgetting Dependencies of the Called Target

The called target may have its own `depends`. Those prerequisites also run in the new project context. If a prerequisite deletes or recreates directories, that operation may repeat on every call.

### Confusing Inherited Properties with param

By default `inheritAll="true"` passes the calling project's properties. Because properties are immutable, a parameter sharing the same name as an inherited property is not a safe way to change its value. Use a distinct parameter name or consider `inheritAll="false"`.

### Assuming References Are Passed Automatically

References are not inherited automatically by default. If a child target needs a path or another reference, pass it using `inheritRefs="true"`, nested `<reference>`, or re-declare the reference in the build file.

### Creating Infinite Recursive Calls

A target can call itself directly or indirectly through another target. Because each `antcall` creates a new project context, the dependency cycle detection of a single project invocation cannot replace a stopping condition for this call chain. Without a termination condition, the build can recurse indefinitely.

Draw the target call flow before creating nested invocations and avoid designing call cycles without an explicit termination point.

### Multiple Calls Writing to the Same Output

A separate project context does not automatically create separate directories. If multiple calls use the same `destdir`, `dist`, or destination file, they can overwrite results. Pass a module name or build ID and construct separate output paths.

## 12. When Should You Split into Another Build File?

`antcall` only invokes targets in the same build file. If you want to run a different build file, Ant provides the `<ant>` task; if you want to apply a build file across multiple subdirectories, consider `<subant>`.

Example invoking another build file:

```xml
<target name="build-library">
    <ant
        antfile="modules/library/build.xml"
        target="package"
        dir="modules/library"/>
</target>
```

Here `antfile` specifies the build file to run and `dir` specifies the working directory of that build. This is a different case from `antcall`, because the called target does not belong to the current build file.

Choose:

- `depends` for prerequisites within the same build graph.
- `antcall` for another target in the same build file, when a new project context or dedicated parameters are needed.
- `ant` for another build file.
- `subant` when you need to orchestrate the same target across multiple build files or subdirectories.

## 13. Suggestions for Designing Maintainable Build Files

- Prefer `depends` for normal prerequisite relationships.
- Use `antcall` when there is a specific reason to invoke a target in a new project context.
- Keep called targets focused on a clear responsibility with easily recognizable inputs.
- Name properties passed via `param` according to a consistent convention.
- Check `inheritAll` and `inheritRefs` instead of relying on default behavior without understanding scope.
- Do not expect properties created by a child project to return to the parent project.
- Avoid deeply nested target calls or creating call cycles without a stopping point.
- Separate output directories by module or build run if invoking a target multiple times.
- Use `ant` or `subant` when you need to run another build file.

## 14. Key Takeaways

- `depends` declares prerequisites; depended-on targets run first in the same project invocation.
- A target runs only once within the same project invocation, even when multiple targets depend on it.
- `antcall` invokes a target in the same build file using a new project context.
- Nested `<param>` passes properties into the called project; avoid name collisions with inherited properties.
- `inheritAll` defaults to `true`; set it to `false` when you want to restrict regular properties passed across.
- `inheritRefs` defaults to `false`; it can be enabled or specific references can be passed via nested `<reference>`.
- Dependencies of the called target are also executed in the new project context.
- Properties created in a child project do not automatically propagate back to the calling project.
- Use `depends` for standard pipelines; use `antcall` only when separate target invocation behavior is needed.

When organizing multiple targets in Ant, use `depends` to describe prerequisite ordering and use `antcall` for intentional target invocations with a dedicated project context or input properties. Distinguishing these two mechanisms keeps the build graph clear, reduces redundant runs, and avoids bugs caused by misunderstanding property or reference scope.
