# Impact of inheritAll, inheritRefs, and basedir

In Apache Ant, the `<ant>` task allows one build file to invoke another build file to build modules or subprojects. Each invocation creates a new project context with its own targets, properties, references, and base directory. Even so, the child project can receive part of its configuration from the parent project.

Three attributes determine most of this behavior:

- `inheritAll`: passes properties from the calling project to the called project.
- `inheritRefs`: passes references (Ant objects with an `id`) from the calling project to the called project.
- `dir` and `useNativeBasedir`: determine the base directory (`basedir`) that the child project uses.

These attributes are independent in purpose. `inheritAll` controls properties; `inheritRefs` controls references; `basedir` controls how relative paths are resolved. However, Ant has a historical compatibility rule whereby the default `basedir` value is also affected by `inheritAll` and the history of nested build invocations. Therefore, in multi-module builds, declare `dir` or `useNativeBasedir` explicitly if you want to avoid implicit coupling.

## 1. Parent Project Invoking Child Project with `<ant>`

A project can invoke another module's build file using the `<ant>` task:

~~~xml
<project name="workspace" default="build-all" basedir=".">

    <target name="build-all">
        <ant antfile="modules/core/build.xml" target="compile"/>
        <ant antfile="modules/web/build.xml" target="package"/>
    </target>

</project>
~~~

Each `<ant>` task reads the specified build file, creates a child project, and executes the requested target. If `target` is omitted, Ant uses the child project's default target.

Example directory structure:

~~~text
workspace/
├── build.xml
└── modules/
    ├── core/
    │   └── build.xml
    └── web/
        └── build.xml
~~~

The parent project can invoke the `core` and `web` build files. Both child projects can declare their own properties, targets, and references. Inheritance options determine what data from the parent project is transferred across.

`<ant>` must be placed inside a target when it re-invokes the same build file that contains the task. Invoking the same build file outside a target can cause an infinite loop or execution error.

## 2. `inheritAll`: Passing Properties from the Parent Project

`inheritAll` determines whether properties of the calling project are passed to the child project.

**Default:** `true`.

When `inheritAll="true"`, Ant passes all properties of the parent project to the child project. Passed properties take precedence over properties of the same name declared in the child build file, because regular Ant properties cannot be overridden once set.

For example, the parent project declares:

~~~xml
<project name="parent" default="build-child">

    <property name="release.version" value="2.4.0"/>
    <property name="build.mode" value="release"/>

    <target name="build-child">
        <ant antfile="child/build.xml" target="show-config"/>
    </target>

</project>
~~~

Child project:

~~~xml
<project name="child" default="show-config">

    <property name="release.version" value="1.0.0-SNAPSHOT"/>
    <property name="build.mode" value="debug"/>

    <target name="show-config">
        <echo message="Version=${release.version}"/>
        <echo message="Mode=${build.mode}"/>
    </target>

</project>
~~~

With `inheritAll` defaulting to `true`, the child project receives properties from the parent. The displayed output is:

~~~text
Version=2.4.0
Mode=release
~~~

The values `1.0.0-SNAPSHOT` and `debug` in the child build file do not replace the properties passed from the parent.

This is useful when multiple modules must share the same version, build number, environment, or output directory. However, it can also make the child project implicitly depend on the parent's configuration. A module run directly may produce different results than when invoked from the aggregate build.

### 2.1. When Setting `inheritAll="false"`

If you do not want the child project to receive all regular properties from the parent, set:

~~~xml
<ant antfile="child/build.xml"
     target="show-config"
     inheritAll="false"/>
~~~

Then Ant only passes user properties, such as properties supplied on the command line with `-D`. Regular properties declared in the parent build file are not automatically passed.

Example running the parent build:

~~~bash
ant -Dci.build=true build-child
~~~

Even when the `<ant>` task sets `inheritAll="false"`, the user property `ci.build` is still passed to the child project. Meanwhile, regular properties such as `release.version` declared with `<property>` in the parent build file will not be inherited automatically.

The child project can declare its own default values:

~~~xml
<project name="child" default="show-config">
    <property name="release.version" value="1.0.0-SNAPSHOT"/>

    <target name="show-config">
        <echo message="Version=${release.version}"/>
        <echo message="CI=${ci.build}"/>
    </target>
</project>
~~~

If `ci.build` is not passed, the expression may have no value; the build should check for the property's existence before using it if it is optional.

`inheritAll="false"` does not mean the child project is completely isolated. User properties are still passed, and nested `<property>` elements in the `<ant>` task are always transferred to the child project.

## 3. Passing Properties Explicitly with Nested `<property>`

When you want the child project to receive a few specific values without inheriting all parent properties, use nested `<property>`:

~~~xml
<project name="parent" default="build-child">

    <property name="release.version" value="2.4.0"/>
    <property name="debug.enabled" value="false"/>

    <target name="build-child">
        <ant antfile="child/build.xml"
             target="package"
             inheritAll="false">
            <property name="module.version" value="${release.version}"/>
            <property name="debug.enabled" value="${debug.enabled}"/>
        </ant>
    </target>

</project>
~~~

Nested `<property>` elements are evaluated in the calling project. For example, `${release.version}` takes its value from the parent project, and Ant passes that value to the child project under the name `module.version`.

These nested properties are always passed, even when `inheritAll="false"`. They have semantics similar to user properties, so a property with the same name in the child project cannot override the passed value.

You can pass property files or other configuration forms supported by the `<property>` task:

~~~xml
<ant antfile="child/build.xml" target="package" inheritAll="false">
    <property name="environment" value="staging"/>
    <property file="config/child-build.properties"/>
</ant>
~~~

The file path in nested `<property file="...">` is resolved relative to the calling project. Specify the configuration file location clearly and avoid assuming it is resolved from the child project's `basedir`.

If multiple nested `<property>` elements set the same name, the last declared element wins. This is a special rule for nested properties in `<ant>` for backward compatibility; it differs from how regular `<property>` tasks within the same build file handle already-set values.

### 3.1. Nested Properties Continue Propagating Through Deeper Builds

Since Ant 1.8.0, properties passed via nested `<property>` of an `<ant>` task continue propagating down to deeper projects, even when an intermediate build invokes another `<ant>` with `inheritAll="false"`.

Example flow:

~~~text
Build A
  |
  | <ant> nested property: release.channel=stable
  v
Build B (inheritAll=false)
  |
  | <ant inheritAll=false>
  v
Build C
~~~

Build C still receives `release.channel=stable` because it is a property passed explicitly from A. This is useful when a top-level build passes a release parameter across multiple module layers.

## 4. `inheritRefs`: Passing References from the Parent Project

A property is a configuration value, typically substituted via `${...}`. A reference is a structured Ant object, such as a `Path`, `FileSet`, `PatternSet`, or another data type with an `id`.

`inheritRefs` determines whether the parent project's references are copied to the child project.

**Default:** `false`.

Example parent project declaration:

~~~xml
<project name="parent" default="build-child">

    <path id="shared.compile.path">
        <pathelement location="shared/classes"/>
        <fileset dir="shared/lib">
            <include name="*.jar"/>
        </fileset>
    </path>

    <target name="build-child">
        <ant antfile="child/build.xml"
             target="compile"
             inheritRefs="true"/>
    </target>

</project>
~~~

The child project can use the passed reference:

~~~xml
<project name="child" default="compile">

    <target name="compile">
        <javac srcdir="src/main/java"
               destdir="build/classes"
               includeantruntime="false">
            <classpath refid="shared.compile.path"/>
        </javac>
    </target>

</project>
~~~

With `inheritRefs="true"`, Ant copies the calling project's references to the new project. If the child project does not already have a `shared.compile.path` reference, it can use the reference passed from the parent.

### 4.1. References with the Same Name in the Child Project Are Not Overwritten

An important point: when using `inheritRefs="true"`, a reference already defined in the child project is not overwritten by a reference of the same name from the parent project.

For example, the child project has:

~~~xml
<path id="shared.compile.path">
    <pathelement location="child/lib/child-api.jar"/>
</path>
~~~

If the parent project also has a `shared.compile.path` reference and invokes with `inheritRefs="true"`, the child project's definition is kept. The reference from the parent is copied only if that ID does not yet exist in the child project.

This differs from property inheritance: a property passed from the parent can claim the name first and prevent a child property of the same name from replacing it; reference inheritance by default does not overwrite a reference already declared by the child.

## 5. Passing Only Needed References with Nested `<reference>`

If the child project only needs one or a few references, pass them explicitly using nested `<reference>` instead of enabling `inheritRefs="true"` for everything.

~~~xml
<ant antfile="child/build.xml"
     target="compile"
     inheritRefs="false">
    <reference refid="shared.compile.path"/>
</ant>
~~~

`refid` is the ID of the reference in the calling project. If `torefid` is omitted, the reference is registered in the child project under the same ID.

You can rename the ID when passing:

~~~xml
<ant antfile="child/build.xml"
     target="compile"
     inheritRefs="false">
    <reference refid="shared.compile.path"
               torefid="child.external.classpath"/>
</ant>
~~~

The child project uses the reference via the new ID:

~~~xml
<classpath refid="child.external.classpath"/>
~~~

Renaming the ID avoids name collisions with internal child project references and clarifies the origin of the passed configuration.

Nested `<reference>` has different precedence rules than `inheritRefs="true"`: an explicitly passed reference overrides references declared outside targets in the child project, but does not override references declared inside targets. Because targets execute after project initialization, you must distinguish where a reference is registered when predicting the final value.

## 6. Comparing `inheritRefs` and Nested `<reference>`

| Passing method | Scope | Behavior when child project has a colliding ID |
|---|---|---|
| `inheritRefs="false"` | Does not automatically copy parent references | Child reference remains unchanged |
| `inheritRefs="true"` | Copies all parent references | Does not overwrite existing references in child |
| Nested `<reference refid="x"/>` | Copies only reference `x` | Overwrites child reference declared outside targets; does not overwrite reference created inside a target |
| Nested `<reference refid="x" torefid="y"/>` | Copies parent's `x` under ID `y` in child | Applies nested reference precedence rules for ID `y` |

Use `inheritRefs="true"` when the child project is designed to share most of the parent project's references. Use nested `<reference>` when you only want to pass a specific structure such as a classpath, FileSet, or tool path.

Do not pass all references merely for convenience. References may depend on paths or directory layouts of the parent project; when the child project runs standalone, those references may no longer be valid. A clean child project interface typically accepts only the references it genuinely needs.

## 7. Child Project `basedir` and the `dir` Attribute

`basedir` is the base directory Ant uses to resolve relative paths in a project. A child project can declare `basedir` on `<project>`:

~~~xml
<project name="core" default="compile" basedir=".">
    <target name="compile">
        <echo message="Child basedir=${basedir}"/>
        <javac srcdir="src/main/java" destdir="build/classes"/>
    </target>
</project>
~~~

When running the build file directly, `basedir="."` is evaluated relative to the directory containing the build file. If `basedir` is not declared, Ant defaults to using the directory containing the build file as the base directory.

When the parent project invokes a child build, the `dir` attribute of the `<ant>` task can specify the base directory for the new project:

~~~xml
<ant dir="modules/core"
     antfile="build.xml"
     target="compile"/>
~~~

In the normal case, the child project uses `modules/core` as its `basedir`. The `dir` attribute is also the directory used to resolve `antfile` and `output` paths of the `<ant>` task.

If `antfile` is omitted, Ant looks for `build.xml` in the directory specified by `dir` (or the default directory if `dir` is not set). If `antfile` is a relative path, it is resolved relative to `dir`.

### 7.1. Specified `dir` Takes Precedence Over Child's `basedir`

If `dir` is set, this value replaces the `basedir` declared by the child build file, unless `useNativeBasedir="true"` is enabled.

For example, the child declares:

~~~xml
<project name="core" default="compile" basedir="../shared">
    <target name="compile">
        <echo message="basedir=${basedir}"/>
    </target>
</project>
~~~

If the parent invokes:

~~~xml
<ant dir="modules/core" antfile="build.xml" target="compile"/>
~~~

then the child's `basedir` is `modules/core`, not `../shared` as declared in the child. `dir` is used to set the base directory for this invocation.

### 7.2. If `dir` Is Omitted, the Result Depends on `inheritAll`

For an `<ant>` task inside a build invoked directly from the command line (not itself a child build of another `<ant>` or `<antcall>`), the default rules are:

| `dir` | `inheritAll` | Child project's `basedir` |
|---|---|---|
| Has a value | `true` or `false` | The value of `dir` |
| Omitted | `true` | `basedir` of the calling project |
| Omitted | `false` | `basedir` declared in `<project>` of the child build; if absent, the directory containing the child build file |

This is an easy source of confusion. With the default `inheritAll="true"`, if `dir` is omitted, the child may inherit the parent's base directory instead of using the directory containing the child build file. That means relative paths in the child may be resolved from the parent directory.

Example:

~~~text
workspace/
├── build.xml
└── modules/
    └── core/
        ├── build.xml
        └── src/
~~~

If the parent in `workspace` invokes:

~~~xml
<ant antfile="modules/core/build.xml" target="compile"/>
~~~

and uses the default `inheritAll="true"`, the child may receive `workspace` as its basedir. In that case `src/main/java` in the child resolves to `workspace/src/main/java`, not `workspace/modules/core/src/main/java`.

To avoid confusion, specify:

~~~xml
<ant dir="modules/core" antfile="build.xml" target="compile"/>
~~~

Or use `useNativeBasedir="true"` if you want the child to use its base directory just like when run directly.

## 8. `useNativeBasedir`: Using the Child Build's Natural Base Directory

Since Ant 1.8.0, the `<ant>` task supports `useNativeBasedir`:

~~~xml
<ant antfile="modules/core/build.xml"
     target="compile"
     useNativeBasedir="true"/>
~~~

When `useNativeBasedir="true"` is set, the child project uses the `basedir` it would receive if run directly from the command line:

- If the child's `<project>` has a `basedir` attribute, that value is used and relative paths are resolved from the directory containing the child build file.
- If the child does not declare `basedir`, the directory containing the child build file is the base directory.

This mechanism is independent of `dir` and `inheritAll` in determining the child project's `basedir`. However, `dir` still plays a role in resolving the `antfile` and `output` paths of the `<ant>` task.

Example:

~~~xml
<ant antfile="modules/core/build.xml"
     target="compile"
     dir="."
     useNativeBasedir="true"/>
~~~

Here `dir="."` helps Ant locate `modules/core/build.xml` from the calling project's current directory; `useNativeBasedir="true"` makes the child project use the natural base directory of the `modules/core/build.xml` build file itself.

Use `useNativeBasedir` when each module is designed to run independently and relative paths in its build file must always be resolved from that module's directory, even when invoked from an aggregate build.

## 9. Impact of Nested Ant Invocations

`basedir` rules become more complex if a child project invokes a grandchild project. When `useNativeBasedir` is not enabled, Ant maintains historical compatibility behavior: the `basedir` of the current invocation can depend on `dir` and `inheritAll` of preceding invocations.

Some important rules:

- If the current `<ant>` task has `dir`, the current `dir` value always wins.
- If the current task omits `dir` and the parent invocation specified `dir`, deeper projects continue using the parent invocation's `dir` value.
- If the parent invocation had no `dir` and `inheritAll="true"`, the next invoked project may use the basedir of the parent project at the preceding level.
- If the parent invocation had no `dir` and `inheritAll="false"`, the result also depends on `inheritAll` of the current task.

With one level of nesting, when the current task omits `dir` and the parent invocation also had no `dir`, the following table describes the outcome:

| `inheritAll` of parent invocation | `inheritAll` of current invocation | `basedir` of new project |
|---|---|---|
| `true` | `true` | `basedir` of the parent-tier project (the project that invoked the build containing the current task) |
| `true` | `false` | `basedir` of the parent-tier project |
| `false` | `true` | `basedir` of the project currently containing the `<ant>` task |
| `false` | `false` | `basedir` declared in `<project>` of the new build; if absent, the directory containing the new build file |

If there are multiple nesting levels, apply these rules recursively from the outermost invocation. This is one reason to specify `dir` explicitly or use `useNativeBasedir="true"` so each module's paths are predictable.

### 9.1. `basedir` Property Passed from the Command Line

If `basedir` of the outermost build is passed on the command line, for example:

~~~bash
ant -Dbasedir=D:/agent/workspace build-all
~~~

or supplied via a property file, that value has special precedence. For `<ant>` tasks that do not specify `dir`, deeper projects may continue receiving the externally passed `basedir` value regardless of nesting depth.

A nested `<property name="basedir" .../>` inside an `<ant>` task can have a similar effect on deeper builds unless the corresponding task sets `dir` explicitly.

Do not use `basedir` as an ordinary configuration property to pass arbitrary paths across multiple modules without understanding this effect. When you need to pass a separate data directory, use a dedicated property name such as `shared.output.dir` or `module.root`, and use `dir`/`useNativeBasedir` to control the project base directory.

## 10. Summary Comparison Table

| Attribute | Controls | Default | Key behavior |
|---|---|---|---|
| `inheritAll` | Properties | `true` | Passes parent properties; passed values take precedence in child |
| `inheritRefs` | References | `false` | Copies parent references; does not overwrite existing child references |
| Nested `<property>` | Specific properties | None | Always passed, even when `inheritAll="false"`; propagates through deeper builds |
| Nested `<reference>` | Specific references | None | Selects parent reference, can rename ID; has its own precedence rules |
| `dir` | Base directory and antfile/output resolution | Depends on `inheritAll` if omitted | When set, normally becomes child's basedir |
| `useNativeBasedir` | Child base directory | `false` | Since Ant 1.8.0, uses basedir as if running the child build directly |

Remember that `inheritAll` and `inheritRefs` do not substitute for each other. A Path reference is not passed merely because properties are inherited; a property is not passed merely because `inheritRefs="true"`.

## 11. Combined Example: Module Receiving Explicit Properties and Classpath

A clean way to organize this is to turn off full inheritance, pass only the needed properties, and pass only the references the module uses:

Parent project:

~~~xml
<project name="workspace" default="build-core" basedir=".">

    <property name="release.version" value="3.1.0"/>

    <path id="shared.compile.path">
        <fileset dir="shared/lib">
            <include name="*.jar"/>
        </fileset>
    </path>

    <target name="build-core">
        <ant dir="modules/core"
             antfile="build.xml"
             target="package"
             inheritAll="false"
             inheritRefs="false">
            <property name="module.version" value="${release.version}"/>
            <reference refid="shared.compile.path"
                       torefid="external.classpath"/>
        </ant>
    </target>

</project>
~~~

Child project:

~~~xml
<project name="core" default="package" basedir=".">

    <property name="module.version" value="0.0.0-LOCAL"/>

    <target name="compile">
        <mkdir dir="build/classes"/>
        <javac srcdir="src/main/java"
               destdir="build/classes"
               includeantruntime="false">
            <classpath refid="external.classpath"/>
        </javac>
    </target>

    <target name="package" depends="compile">
        <jar destfile="dist/core-${module.version}.jar"
             basedir="build/classes"/>
    </target>

</project>
~~~

In this example:

1. `inheritAll="false"` prevents the child project from receiving all regular properties from the parent.
2. Nested `<property>` passes `module.version` with value `3.1.0`.
3. The passed property takes precedence over the `0.0.0-LOCAL` default in the child.
4. `inheritRefs="false"` keeps reference passing selective.
5. Nested `<reference>` maps `shared.compile.path` to ID `external.classpath` in the child.
6. `dir="modules/core"` sets the base directory for the child and resolves relative paths in the module from that directory.

This is an explicit module interface: the module knows which properties and references it requires. When running the child build file directly, supply the corresponding configuration or define sensible defaults so the module can still operate independently.

## 12. Distinguishing `<ant>`, `<antcall>`, and `<subant>`

These three tasks have related purposes but different scopes:

| Task | Used to | Key notes |
|---|---|---|
| `<ant>` | Invoke another build file/project | Has `antfile`, `dir`, `inheritAll`, `inheritRefs`, `useNativeBasedir` |
| `<antcall>` | Invoke another target in the same build file/project | Creates a new target invocation; has `inheritAll` and `inheritRefs`, but is not a normal dependency orchestration mechanism |
| `<subant>` | Invoke the same target across multiple subprojects found via buildpath/resource collection | Suited for multi-module builds; `inheritAll` defaults to `false` in this task |

If you just need target `package` to run after target `compile` in the same project, use `depends`. Do not use `<antcall>` to replace a dependency graph because the target may be re-executed in a separate invocation.

If you need to iterate over multiple module directories and invoke the same build file for each module, `<subant>` can be more suitable than writing many repetitive `<ant>` tasks. Check the different defaults of `inheritAll` between `<ant>` and `<subant>` before switching configurations.

## 13. Common Errors and Diagnostics

| Symptom | Possible cause | Resolution |
|---|---|---|
| Property in child unexpectedly has parent's value | `inheritAll` defaults to `true` | Set `inheritAll="false"` or rename shared properties |
| Child does not receive required property | `inheritAll="false"` and nested property not passed | Add nested `<property>` or pass user property |
| Child does not see parent's Path/FileSet | `inheritRefs` defaults to `false` | Enable `inheritRefs` or pass nested `<reference>` |
| Parent reference does not replace child reference | `inheritRefs="true"` does not overwrite existing IDs | Use a different ID or nested `<reference>` if overriding an outside-target reference |
| Reference passed but task still uses a different value | Child creates reference with the same ID inside a target | Check initialization location and change `torefid` to avoid collision |
| Sources in child not found when called from parent | Child received parent's basedir | Set `dir` or `useNativeBasedir="true"` |
| `antfile` not found | Path resolved relative to `dir` or default base directory | Check `dir`, `antfile`, and working directory |
| Child build works directly but fails when nested | Basedir rules depend on invocation history | Use `useNativeBasedir` or specify `dir` at every level |
| `inheritAll=false` yet a property still appears | Property is a user property or passed via nested `<property>` | Check property origin and nested elements |
| Submodule is not independent | Depends on implicit properties/references from parent | Declare defaults or an explicit parameter interface |

When debugging, print the following values in both parent and child:

~~~xml
<echo message="Project=${ant.project.name}"/>
<echo message="Build file=${ant.file}"/>
<echo message="Basedir=${basedir}"/>
<echo message="Release version=${release.version}"/>
~~~

You can run Ant with `-verbose` to see which child build is invoked and which targets execute. When verifying properties or references, create a small diagnostic target in the child instead of inferring solely from the terminal directory.

## 14. Multi-Project Build Design Rules

- Use `inheritAll="false"` if you want a module to have its own configuration and receive only explicitly passed properties.
- Use nested `<property>` to pass versions, build numbers, environments, or specific shared paths.
- Use `inheritRefs="true"` only when a module genuinely needs most of the parent's references.
- Prefer nested `<reference>` when sharing only a Path/FileSet and wanting control over the ID in the child.
- Set `dir` explicitly when the parent wants to enforce a specific module root on the child.
- Use `useNativeBasedir="true"` when the child needs to behave as if run directly, independent of the parent's base directory.
- Avoid passing a property named `basedir` as an ordinary parameter unless you intentionally want to affect all deeper builds.
- Keep property and reference names namespaced by module to avoid ID collisions.
- Ensure modules can run independently or document the parameters the top-level build must provide.
- Pin the minimum Ant version if using `useNativeBasedir` (Ant 1.8.0 and later).

A multi-module build is easy to maintain when each project has clear boundaries: which properties are shared configuration, which references are shared, and which directory is the module root. These decisions should be visible right in the `<ant>` task rather than relying on default inheritance behaviors that are hard for readers to see.

## Conclusion

`inheritAll` passes properties (default `true`), while `inheritRefs` passes references (default `false`). Nested `<property>` and `<reference>` allow selectively sending data to the child project; nested properties are always passed even when `inheritAll="false"`, while nested references can rename IDs and follow their own precedence rules. `dir` sets the base directory for the child and also serves as the basis for resolving `antfile`/`output`. If `dir` is omitted, `basedir` can depend on `inheritAll` and nested invocation history. Since Ant 1.8.0, `useNativeBasedir="true"` lets the child project use the base directory as when run directly. In multi-module builds, explicitly decide which properties, references, and basedir are shared to avoid differences between running a module standalone and running from the aggregate build.

## References

- [Apache Ant – Ant Task](https://ant.apache.org/manual/Tasks/ant.html)
- [Apache Ant – SubAnt Task](https://ant.apache.org/manual/Tasks/subant.html)
- [Apache Ant – Writing a Simple Buildfile](https://ant.apache.org/manual/using.html)
