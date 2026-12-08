# Invoking Another Build File with the `<ant>` Task

When a system has multiple modules or multiple subprojects, each project typically has its own build file to manage its sources, dependencies, and artifacts. A top-level build file can orchestrate the entire workflow by invoking the build file of each module. Apache Ant provides the `<ant>` task for this purpose.

The `<ant>` task creates a child Ant project, loads the specified build file, and executes a target in that project. As a result, the root build file can invoke the `clean`, `compile`, `jar`, or `test` target of a subproject without duplicating the tasks inside that project.

Example workspace structure:

```text
workspace/
├── build.xml
├── common/
│   └── build.xml
├── customer-service/
│   └── build.xml
└── invoice-service/
    └── build.xml
```

The build file in the root directory can invoke the child build files one by one. Each module still manages its own targets and configuration; the root build file only orchestrates the order and passes the required values.

## 1. Basic Syntax of the `<ant>` Task

The `<ant>` task typically uses three main attributes:

| Attribute | Meaning |
|---|---|
| `antfile` | Path to the build file to invoke; defaults to `build.xml` |
| `dir` | Working directory and base directory of the child project; defaults to the basedir of the current project |
| `target` | Target to run in the child project; if omitted, Ant runs the child project's default target |

Example root build file:

```xml
<project name="workspace" default="build-all" basedir=".">
    <target name="build-common">
        <ant antfile="common/build.xml"
             dir="common"
             target="jar"/>
    </target>

    <target name="build-customer">
        <ant antfile="customer-service/build.xml"
             dir="customer-service"
             target="jar"/>
    </target>

    <target name="build-all" depends="build-common,build-customer"/>
</project>
```

When running `ant build-all` in the `workspace` directory, Ant executes `build-common`, then `build-customer`. Each `<ant>` task creates a child project from the corresponding file and invokes that project's `jar` target.

In this example, `antfile` points to the build file, while `dir` points to the subproject directory. You should specify both when the build file resides in a separate module so that relative paths inside the child build file resolve from the module directory.

If `antfile` is a relative path, it is resolved relative to the working directory chosen for the `<ant>` invocation. You can use absolute paths via the Ant `location` property when the workspace has a complex structure:

```xml
<property name="workspace.root" location="."/>
<property name="customer.dir"
          location="${workspace.root}/customer-service"/>

<target name="build-customer">
    <ant antfile="${customer.dir}/build.xml"
         dir="${customer.dir}"
         target="jar"/>
</target>
```

## 2. `dir`, basedir, and `useNativeBasedir`

`dir` determines the base directory that the child project uses when resolving relative paths. For example, if the child build file has:

```xml
<property name="src.dir" location="src"/>
<property name="classes.dir" location="build/classes"/>
```

and is invoked with `dir="customer-service"`, these paths are resolved respectively as `customer-service/src` and `customer-service/build/classes`.

This matters because `${basedir}` inside a child build file is the child project's base directory, which is not always the directory containing the build file. The `<ant>` task uses `dir` as the base directory by default. If you want the child project to use the `basedir` value declared in its own `<project>` element, you can set `useNativeBasedir="true"` (Ant 1.8.0 and later):

```xml
<ant antfile="customer-service/build.xml"
     dir="${workspace.root}"
     target="jar"
     useNativeBasedir="true"/>
```

With `useNativeBasedir="true"`, Ant honors the basedir declared by the child build file itself. If this attribute is omitted or set to `false`, the task's `dir` controls the child project's basedir. Only enable native basedir when the child build file genuinely needs to rely on its own root location; otherwise, passing `dir` explicitly is usually easier to understand.

Do not confuse `<ant>`'s `dir` with changing the working directory of the parent Ant process. The task creates a child project with its own base directory; it does not change the current directory of the shell or of the parent build file.

## 3. Invoking the Default Target, a Single Target, or Multiple Targets

If `target` is specified, Ant runs that target in the child project:

```xml
<ant antfile="common/build.xml"
     dir="common"
     target="test"/>
```

If `target` is not specified, Ant runs the default target declared in `<project>` of the child build file:

```xml
<!-- Invoke the default target of common/build.xml. -->
<ant antfile="common/build.xml" dir="common"/>
```

The `<ant>` task also supports nested `<target>` elements to invoke multiple targets in the same child project:

```xml
<ant antfile="customer-service/build.xml" dir="customer-service">
    <target name="clean"/>
    <target name="test"/>
    <target name="jar"/>
</ant>
```

Targets are requested in the declared order; each target's dependencies are still handled by Ant according to standard rules. If `test` already depends on `compile`, Ant executes that dependency before running `test`.

For independent targets within the same child project, you can use `depends` in the parent build file to orchestrate `<ant>` calls:

```xml
<target name="clean-customer">
    <ant antfile="customer-service/build.xml"
         dir="customer-service"
         target="clean"/>
</target>

<target name="test-customer" depends="clean-customer">
    <ant antfile="customer-service/build.xml"
         dir="customer-service"
         target="test"/>
</target>
```

Choose the style based on the degree of dependency. Targets with clear relationships can use `depends`; targets invoked together in a single child project run can be declared using nested `<target>` elements.

## 4. Passing Ant Properties to a Child Project

A child project may need a version, build environment, output directory, or configuration info from the parent project. The `<ant>` task has an `inheritAll` attribute to control property passing:

- Default `inheritAll="true"`: all properties of the parent project are passed to the child project.
- With `inheritAll="false"`: only user properties are passed automatically. Regular properties of the parent project are not passed; required values can be passed individually using nested `<property>` or `<propertyset>`.

Default property inheritance example:

```xml
<project name="workspace" default="build-module">
    <property name="release.version" value="2.4.0"/>
    <property name="build.profile" value="staging"/>

    <target name="build-module">
        <ant antfile="customer-service/build.xml"
             dir="customer-service"
             target="jar"
             inheritAll="true"/>
    </target>
</project>
```

In the child build file, `${release.version}` and `${build.profile}` can be used if those properties are inherited. Because Ant properties are immutable, a property passed into the child project can prevent the child build file from setting the same name to a different value.

### Passing Only the Required Properties

For multi-module builds, passing all parent project properties can cause child build files to implicitly depend on external configuration. You can set `inheritAll="false"` and explicitly declare the needed values:

```xml
<project name="workspace" default="build-module">
    <property name="release.version" value="2.4.0"/>
    <property name="build.profile" value="staging"/>
    <property name="workspace.root" location="."/>
    <property name="internal.debug" value="true"/>

    <target name="build-module">
        <ant antfile="customer-service/build.xml"
             dir="customer-service"
             target="jar"
             inheritAll="false">
            <property name="release.version" value="${release.version}"/>
            <property name="build.profile" value="${build.profile}"/>
            <property name="workspace.root" location="${workspace.root}"/>
        </ant>
    </target>
</project>
```

The child project receives `release.version`, `build.profile`, and `workspace.root`; the `internal.debug` property is not passed automatically because `inheritAll` is disabled and there is no corresponding nested property.

You can use `<propertyset>` to select a group of properties by name or prefix:

```xml
<ant antfile="customer-service/build.xml"
     dir="customer-service"
     target="jar"
     inheritAll="false">
    <propertyset>
        <propertyref prefix="release."/>
        <propertyref name="build.profile"/>
    </propertyset>
</ant>
```

A propertyset is useful when you have multiple properties in the same group such as `release.version`, `release.channel`, and `release.revision`. Choose a narrow enough prefix so you do not accidentally pass unrelated internal configuration.

Note: properties passed from the parent behave like user properties in the child project and cannot easily be overridden with a regular `<property>`. If the child build needs to determine a value itself, agree on a separate input property name, or only pass values that the parent truly owns.

## 5. Passing References to a Child Project

In addition to properties, Ant has references such as `path`, `fileset`, `mapper`, or objects created by other tasks. By default, references are not inherited (`inheritRefs="false"`). If you want to pass references, you can enable `inheritRefs="true"` or use `<reference>` elements to pass them explicitly.

Example parent build file defining a classpath:

```xml
<path id="shared.compile.classpath">
    <pathelement location="lib/common-api.jar"/>
    <pathelement location="lib/logging-api.jar"/>
</path>

<target name="compile-customer">
    <ant antfile="customer-service/build.xml"
         dir="customer-service"
         target="compile"
         inheritAll="false">
        <reference refid="shared.compile.classpath"
                   torefid="shared.compile.classpath"/>
    </ant>
</target>
```

In the child project, the reference can be used via `refid`:

```xml
<target name="compile">
    <javac srcdir="src"
           destdir="build/classes"
           includeantruntime="false">
        <classpath refid="shared.compile.classpath"/>
    </javac>
</target>
```

`refid` specifies the reference in the parent project; `torefid` is the reference name registered in the child project. You can omit `torefid` when you want to use the same name per the task's default rules. Passing references explicitly allows the child project to declare the build dependencies it needs rather than depending on all references of the parent project.

If `inheritRefs="true"` is enabled, all eligible references from the parent project are transferred to the child project. This is convenient for an internal build with a uniform structure, but it can make the child build depend on many references not shown in the invocation itself. For multi-module builds, nested `<reference>` usually makes dependency relationships clearer.

## 6. Writing Child Project Output to a File

The `output` attribute of the `<ant>` task allows writing the output of the child project invocation to a file:

```xml
<target name="build-customer">
    <mkdir dir="build/logs"/>

    <ant antfile="customer-service/build.xml"
         dir="customer-service"
         target="jar"
         output="build/logs/customer-build.log"/>
</target>
```

Relative paths for `output` are resolved against the current project. Writing separate logs helps analyze failures per module in a large build. If you need full logs from the entire workspace, you can configure an Ant logger at the process level instead of creating a separate file for each invocation.

## 7. Multi-Module Orchestration Example

The following example combines explicitly passed properties, child targets, and separate logs into a root build file:

```xml
<project name="workspace" default="build-all" basedir=".">
    <property name="release.version" value="2.4.0"/>
    <property name="build.profile" value="production"/>
    <property name="workspace.root" location="."/>
    <property name="logs.dir" location="build/logs"/>

    <target name="clean-all">
        <ant antfile="common/build.xml"
             dir="common"
             target="clean"
             inheritAll="false"/>
        <ant antfile="customer-service/build.xml"
             dir="customer-service"
             target="clean"
             inheritAll="false"/>
        <ant antfile="invoice-service/build.xml"
             dir="invoice-service"
             target="clean"
             inheritAll="false"/>
    </target>

    <target name="build-common" depends="clean-all">
        <ant antfile="common/build.xml"
             dir="common"
             target="jar"
             inheritAll="false"
             output="${logs.dir}/common.log">
            <property name="release.version" value="${release.version}"/>
        </ant>
    </target>

    <target name="build-customer" depends="build-common">
        <ant antfile="customer-service/build.xml"
             dir="customer-service"
             target="jar"
             inheritAll="false"
             output="${logs.dir}/customer.log">
            <property name="release.version" value="${release.version}"/>
            <property name="build.profile" value="${build.profile}"/>
        </ant>
    </target>

    <target name="build-invoice" depends="build-common">
        <ant antfile="invoice-service/build.xml"
             dir="invoice-service"
             target="jar"
             inheritAll="false"
             output="${logs.dir}/invoice.log">
            <property name="release.version" value="${release.version}"/>
            <property name="build.profile" value="${build.profile}"/>
        </ant>
    </target>

    <target name="build-all" depends="build-customer,build-invoice"/>
</project>
```

In this example, `clean-all` cleans all three modules. `build-common` creates the shared library. The two application modules depend on `build-common`, so Ant only needs to execute that target once during this build run before building each application. Properties are passed explicitly to child projects, and each module's log is written separately.

This is an orchestration pattern; target names and paths must match the actual child build files. Each child build file must declare the corresponding `clean` or `jar` target and know how to use the passed input properties.

## 8. Distinguishing `<ant>`, `depends`, `<antcall>`, and `<subant>`

These mechanisms can all organize build order, but their scopes differ:

| Mechanism | Scope | When to use |
|---|---|---|
| `depends` | Another target in the same Ant project | Steps belong to the same build file and need explicit dependency relationships |
| `<ant>` | Another Ant project/build file | Need to invoke a specific module or subproject build file |
| `<antcall>` | Another target in the same build file, running in a new project context | Need to re-invoke a target in the same build file with dedicated parameters |
| `<subant>` | Multiple build files in a group of directories or fileset | Need to run the same target across multiple selected subprojects |

`depends` example:

```xml
<target name="jar" depends="compile">
    <!-- Create JAR after compile completes. -->
</target>
```

`<antcall>` example:

```xml
<target name="build-release">
    <antcall target="package">
        <param name="release.version" value="2.4.0"/>
    </antcall>
</target>
```

`<subant>` example to run the `clean` target across multiple subprojects:

```xml
<subant target="clean" genericantfile="build.xml">
    <fileset dir="modules">
        <include name="*/build.xml"/>
    </fileset>
</subant>
```

`<ant>` is suitable when you need to specify a child build file and pass configuration or references to it. If the same target needs to run across multiple module directories, `<subant>` can reduce repeated invocations. Do not use `<ant>` just to replace `depends` within the same project because it creates a new child project and makes the build flow harder to follow.

## 9. Common Errors and How to Handle Them

1. **Child build file not found.** Check `antfile`, `dir`, and the parent project's working directory. Use Ant `location` to construct absolute paths if needed.
2. **Target not found.** Check the target name in the child build file, including case sensitivity. If `target` is omitted, Ant runs the child project's default target.
3. **Paths in the child project point to the wrong place.** Check the actual basedir value. Inspect `dir` and `useNativeBasedir`; `${basedir}` in a child project depends on how the `<ant>` task creates the child project.
4. **Child project does not receive properties.** Check `inheritAll`. When set to `false`, pass required properties using nested `<property>` or `<propertyset>`.
5. **Child project does not see paths/references.** References are not inherited by default. Use nested `<reference>` or enable `inheritRefs="true"` if you genuinely want to pass all references.
6. **Child property cannot override parent value.** Ant properties are immutable; properties passed into a child project may be treated like user properties. Choose clear input property names and decide which values are managed by the parent.
7. **Build files calling each other create a cycle.** Avoid letting project A call B and B call A in a non-terminating path. Define one top-level orchestrating build file and keep dependencies unidirectional.
8. **Calling a child target multiple times slows down the build.** Review dependencies between parent targets and `<ant>` calls. If multiple modules need the same artifact, create a shared target at the orchestration level and make module targets depend on it.
9. **Output log not found.** Check the `output` path, write permissions, and whether the parent directory exists. Use explicit paths from the parent project.
10. **Confusing `<ant>` with an independent Ant process.** The task creates a child Ant project within the current Ant run; it is not a way to isolate a new JVM. If you need a separate process or JDK, consider invoking an executable via `<exec>`.

## 10. Multi-Project Build Design Workflow

When organizing a workspace with multiple build files, you can follow these steps:

1. Place each module in its own directory and define public targets such as `clean`, `compile`, `test`, `jar`.
2. Create a root build file to orchestrate modules in dependency order.
3. Use `antfile` and `dir` to specify the build file and base directory of each module.
4. Choose the target to invoke; if the default target is desired, omit the `target` attribute.
5. Decide which properties are inherited automatically and which must be passed explicitly via `inheritAll`.
6. Pass references with nested `<reference>` or `inheritRefs` if the child project needs to use parent paths/references.
7. Use `depends` to describe ordering between orchestration targets in the root project.
8. Write separate logs when building many modules to make troubleshooting easier.
9. Keep invocation relationships between build files unidirectional to avoid cycles.
10. Switch to `<subant>` only when you need to run the same target across multiple build files matching a fileset or directory list.

## References

- [Apache Ant Manual — Ant Task](https://ant.apache.org/manual/Tasks/ant.html): invoking another build file, targets, basedir, property and reference inheritance.
- [Apache Ant Manual — AntCall Task](https://ant.apache.org/manual/Tasks/antcall.html): invoking another target in the same build file.
- [Apache Ant Manual — SubAnt Task](https://ant.apache.org/manual/Tasks/subant.html): invoking a target across multiple subprojects.
- [Apache Ant Manual — Property Task](https://ant.apache.org/manual/Tasks/property.html): declaring properties and configuration value passing mechanisms.
