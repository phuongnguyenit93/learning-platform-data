# Passing Properties, Params, and References Across Invocations

When an Ant project is split into multiple build files or multiple modules, one build may invoke another to compile, test, or package individual parts. These invocations need to share information such as release versions, output directories, environment configurations, and data objects such as classpaths or filesets.

Ant has three common mechanisms for this:

- **Property** passes configuration values such as strings, versions, and paths.
- **Param** is a nested element inside the `<antcall>` task, used to pass properties to the called target.
- **Reference** passes a data type object registered with an `id`, such as a `path`, to the called project or target when that mechanism supports it.

It is important to distinguish invoking a target within the same build, invoking a child build file, and invoking multiple build files in batch. Each case has a different property and reference scope. Understanding the scope correctly avoids missing property errors, using the wrong classpath, and child build configurations failing to override as expected.

## 1. Distinguishing Property, Param, and Reference

### 1.1. Property Is a Configuration Value

An Ant property stores a value such as a string, number, version, or path. For example:

~~~xml
<property name="release.version" value="2.5.0" />
<property name="dist.dir" location="${basedir}/dist" />
~~~

Inside tasks, properties are used with `${property-name}` syntax:

~~~xml
<echo message="Release: ${release.version}" />
<mkdir dir="${dist.dir}" />
~~~

Properties are suited for simple data. They are not classpath or fileset objects, and they cannot replace a reference ID.

### 1.2. Param Passes Properties via antcall

When using the `<antcall>` task to invoke another target in the same build file, values can be passed using `<param>` elements:

~~~xml
<target name="release">
    <antcall target="package">
        <param name="package.variant" value="full" />
    </antcall>
</target>
~~~

The `package` target can read `${package.variant}`. Param is a way to supply input values for that target invocation. It is not a mutable variable that can be changed back and forth after the target starts running.

### 1.3. Reference Passes a Data Object

Certain Ant data types can be registered with `id` and then referenced using `refid`. For example:

~~~xml
<path id="shared.compile.path">
    <pathelement location="lib/api.jar" />
    <pathelement location="lib/runtime.jar" />
</path>
~~~

The `shared.compile.path` object can be used in tasks supporting a `classpath` element:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       includeantruntime="false">
    <classpath refid="shared.compile.path" />
</javac>
~~~

When invoking another project, Ant can transfer references explicitly through `<reference>` elements. Not every object or task supports passing references; the data type must support being copied or used in the target project.

### 1.4. Comparison Table

| Mechanism | What it passes | Common syntax | Example |
|---|---|---|---|
| Property | Configuration value | `<property name="..." value="..."/>` | `release.version=2.5.0` |
| Param | Property for a target invoked via antcall | `<param name="..." value="..."/>` | `package.variant=full` |
| Reference | Data type object with an ID | `<reference refid="..." torefid="..."/>` | Shared classpath path |

Properties and params pass values. References pass a data object. Do not write `${shared.compile.path}` to retrieve a path object; use `refid` where supported.

## 2. Project Scope and Inheritance Principles

When Ant invokes another build file using the `<ant>` task, the child build file runs in a separate Ant project. The child project has its own property table and reference table. Values or references from the parent project are present in the child project only according to the invoking task's inheritance and passing rules.

Conceptual diagram:

~~~text
Parent Ant project
    |
    +-- properties
    |     +-- release.version
    |     +-- dist.dir
    |
    +-- references
    |     +-- shared.compile.path
    |
    +-- <ant> child-build.xml
            |
            +-- Child Ant project
                  +-- inherited / explicitly passed properties
                  +-- explicitly passed references
                  +-- child-local targets and data types
~~~

A target invoked via `depends` still runs in the same project and uses the same properties and references. A target invoked via `<antcall>` runs in a new execution project, with properties and references passed according to antcall's rules.

Regular Ant properties are immutable: once a property is set, subsequent regular declarations do not overwrite that value. Therefore, property names and inheritance rules must be designed clearly, especially when a child build needs its own values.

## 3. Invoking a Child Build File with the ant Task

### 3.1. Multi-Module Project Structure

Suppose a project has a main build file and two modules:

~~~text
enterprise-app/
├── build.xml
├── lib/
│   └── shared-api.jar
├── dist/
└── modules/
    ├── catalog/
    │   ├── build.xml
    │   └── src/
    └── billing/
        ├── build.xml
        └── src/
~~~

The root build file orchestrates the modules. Each module can have its own compile and package targets. The `<ant>` task invokes a child build file:

~~~xml
<target name="build-catalog">
    <ant antfile="${basedir}/modules/catalog/build.xml"
         dir="${basedir}/modules/catalog"
         target="package" />
</target>
~~~

Key attributes:

- `antfile`: build file to invoke.
- `dir`: working directory/base directory of the child build file.
- `target`: target to execute in the child build file.
- `inheritAll`: controls property inheritance.
- `inheritRefs`: controls reference inheritance.

If `target` is omitted, Ant uses the child build file's default target. Specify the target explicitly when the parent build needs a specific action.

### 3.2. Child Build Using Properties Passed from Parent

Parent build file:

~~~xml
<project name="enterprise-app" default="package-all" basedir=".">

    <property name="release.version" value="2.5.0" />
    <property name="dist.dir" location="${basedir}/dist" />

    <target name="build-catalog">
        <ant antfile="${basedir}/modules/catalog/build.xml"
             dir="${basedir}/modules/catalog"
             target="package"
             inheritAll="true">
            <property name="module.name" value="catalog" />
            <property name="module.output.dir"
                      location="${dist.dir}/catalog" />
        </ant>
    </target>

    <target name="package-all" depends="build-catalog" />
</project>
~~~

Child build file `modules/catalog/build.xml`:

~~~xml
<project name="catalog" default="package">

    <target name="package">
        <echo message="Version: ${release.version}" />
        <echo message="Module: ${module.name}" />
        <echo message="Output: ${module.output.dir}" />
        <mkdir dir="${module.output.dir}" />
        <!-- Compile and package the catalog module -->
    </target>

</project>
~~~

With `inheritAll="true"`, properties of the parent project are passed to the child project according to Ant's rules. Properties declared nested inside `<ant>` are also supplied to the child invocation. Thus, the child build can use the shared version and also receive its own module name or output directory.

Use `basedir` or absolute paths when stable paths are needed. The `dir` attribute determines the working directory of the child build; relative paths in the child build are normally resolved against the child project's base directory.

### 3.3. Passing Properties Explicitly

Specific values can be passed through nested property elements inside `<ant>`:

~~~xml
<ant antfile="${basedir}/modules/billing/build.xml"
     dir="${basedir}/modules/billing"
     target="package"
     inheritAll="false">
    <property name="release.version" value="${release.version}" />
    <property name="module.name" value="billing" />
    <property name="module.output.dir"
              location="${dist.dir}/billing" />
</ant>
~~~

This is useful when you want the child build to receive only the values it actually needs. However, with `inheritAll="false"`, user properties such as parameters passed via `-D` are still inherited according to Ant's rules; regular properties defined by the parent build file must be passed explicitly if the child needs them.

Setting `inheritAll` to false does not mean properties cannot be passed. Nested property elements in the task can still supply data to the child build.

## 4. Controlling inheritAll

### 4.1. inheritAll=true

By default, the `<ant>` task uses `inheritAll="true"`. Properties of the parent project are inherited into the child project, along with user properties. This is convenient when multiple modules need to share values such as version, root directory, or profile.

Advantages:

- Fewer property re-declarations.
- Child build can use shared configuration.
- Suitable for module systems designed around a single set of properties.

Risks:

- Child build may implicitly depend on many parent properties.
- Properties with the same name in the child may have no effect because values were already passed across and Ant properties are immutable.
- Modules become hard to run standalone if they lack configuration previously received implicitly from the parent.

### 4.2. inheritAll=false

When `inheritAll="false"` is set, regular properties of the parent project are not automatically inherited; user properties are still passed. Other needed values should be passed explicitly using property or propertyset elements.

Example:

~~~xml
<ant antfile="modules/report/build.xml"
     dir="modules/report"
     target="package"
     inheritAll="false">
    <property name="release.version" value="${release.version}" />
    <property name="report.format" value="pdf" />
</ant>
~~~

This creates an explicit input contract for the report module. If the parent later adds its own private properties, the child does not automatically depend on them.

### 4.3. Choosing the Appropriate Policy

| Case | Choice |
|---|---|
| Modules always share root configuration and are managed as one system | `inheritAll=true` can be used |
| Module needs to run standalone and only accepts a few defined inputs | Use `inheritAll=false` and pass properties explicitly |
| CI passes version via `-D` | User properties are still inherited; can also be passed explicitly to document the contract |
| Parent has many internal properties unrelated to the child | Use `inheritAll=false` to reduce implicit coupling |

For large projects, explicit passing usually makes module boundaries easier to understand. If using `inheritAll=true`, document which properties the child build actually depends on.

## 5. Using propertyset to Pass a Group of Properties

When you need to pass multiple properties matching a rule, the `<ant>` task supports nested `<propertyset>`. A propertyset selects a group of properties by name, prefix, or filtering rule.

Example:

~~~xml
<property name="release.version" value="2.5.0" />
<property name="release.channel" value="stable" />
<property name="build.number" value="1842" />
<property name="internal.debug" value="true" />

<target name="build-module">
    <ant antfile="modules/catalog/build.xml"
         dir="modules/catalog"
         target="package"
         inheritAll="false">
        <propertyset>
            <propertyref prefix="release." />
            <propertyref name="build.number" />
        </propertyset>
    </ant>
</target>
~~~

In this example, the child receives properties prefixed with `release.` and the `build.number` property. The `internal.debug` property is not selected by this propertyset.

Propertyset is useful when there is a group of shared properties following a convention. Avoid selecting overly broadly—such as all properties—if the goal is to restrict the contract between parent and child.

Property names and filtering capabilities depend on Ant's syntax for nested propertyset. When using advanced selectors, check the documentation for the Ant version pinned by the project.

## 6. Passing References Between Projects

### 6.1. Why Are References Needed?

A classpath path can contain many JARs and directories. If each child build has to re-declare every entry, configurations easily drift between modules.

The parent build file can define a reference:

~~~xml
<path id="shared.compile.path">
    <pathelement location="${basedir}/lib/shared-api.jar" />
    <pathelement location="${basedir}/lib/common-utils.jar" />
</path>
~~~

Then pass the reference into the child build file:

~~~xml
<ant antfile="${basedir}/modules/catalog/build.xml"
     dir="${basedir}/modules/catalog"
     target="compile"
     inheritAll="false">
    <reference refid="shared.compile.path"
               torefid="module.compile.path" />
</ant>
~~~

Here:

- `refid` is the ID of the object in the parent project.
- `torefid` is the ID name the child project will use.
- The child build can reference the object with `refid="module.compile.path"`.

Child build file:

~~~xml
<target name="compile">
    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false">
        <classpath refid="module.compile.path" />
    </javac>
</target>
~~~

This is an intentional way to pass a path without requiring the child to rebuild the JAR list itself.

### 6.2. Conditions and Limitations of References

References differ from properties. A reference ID only has meaning within the reference table of the project in which it is registered. It does not automatically appear in a child project unless inherited or passed.

Not every object can be safely transferred between projects. The data type must support an appropriate reference/copy mechanism. Objects with state tightly bound to the parent project or containing unshareable resources may not be suitable.

When passing references:

- Verify the source ID is declared before the invoking task runs.
- Use `torefid` to assign a clear name in the target project.
- Ensure tasks in the child accept the right data type.
- Avoid using a reference as mutable state shared across modules.
- If a child needs a different configuration, create a separate path/fileset instead of assuming a shared reference can be modified independently.

### 6.3. inheritRefs

By default, the `<ant>` task does not inherit all references of the parent project. The `inheritRefs="true"` attribute instructs Ant to pass references according to the task's inheritance mechanism:

~~~xml
<ant antfile="modules/catalog/build.xml"
     dir="modules/catalog"
     target="compile"
     inheritRefs="true" />
~~~

When used this way, the child can receive eligible references from the parent under their corresponding IDs. However, passing all references can create implicit dependencies and make the child hard to run standalone.

For a module that only needs one or two specific paths, nested `<reference>` usually expresses the contract more clearly:

~~~xml
<ant antfile="modules/catalog/build.xml"
     dir="modules/catalog"
     target="compile"
     inheritRefs="false">
    <reference refid="shared.compile.path"
               torefid="module.compile.path" />
</ant>
~~~

Do not confuse `inheritRefs` with `inheritAll`: one attribute controls references, while the other controls properties. Enabling property inheritance does not mean references are passed as well.

## 7. Passing Params and References with antcall

### 7.1. antcall Invoking a Target in the Same Build File

The `<antcall>` task invokes another target in the same build file, but creates a new execution project context for that call. It is not the same as declaring `depends`.

Example:

~~~xml
<target name="package">
    <echo message="Package variant: ${package.variant}" />
</target>

<target name="release">
    <antcall target="package">
        <param name="package.variant" value="full" />
    </antcall>
</target>
~~~

When running `ant release`, the `package` target is invoked with the `package.variant` property having the value `full` for that invocation.

### 7.2. Passing Multiple Params

Multiple parameters can be passed:

~~~xml
<target name="release">
    <antcall target="package">
        <param name="release.version" value="${release.version}" />
        <param name="package.variant" value="full" />
        <param name="include.docs" value="true" />
    </antcall>
</target>
~~~

The `package` target uses these properties to control how packaging behaves:

~~~xml
<target name="package">
    <echo message="Version: ${release.version}" />
    <echo message="Variant: ${package.variant}" />
    <echo message="Include docs: ${include.docs}" />
</target>
~~~

Params are passed for the target invocation and treated as properties of the child project. Because properties are immutable, do not treat params as temporary variables that can be reassigned multiple times within the same context.

### 7.3. Passing References via antcall

If the called target needs an already-defined data type, you can use a nested reference:

~~~xml
<path id="package.path">
    <pathelement location="build/classes" />
    <fileset dir="lib" includes="*.jar" />
</path>

<target name="release">
    <antcall target="package">
        <param name="package.variant" value="full" />
        <reference refid="package.path"
                   torefid="child.package.path" />
    </antcall>
</target>

<target name="package">
    <echo message="Creating package variant: ${package.variant}" />
    <!-- Task using child.package.path -->
</target>
~~~

In the `package` target, the reference is used in an appropriate place, for example:

~~~xml
<path id="archive.classpath">
    <path refid="child.package.path" />
</path>
~~~

When using antcall, consider carefully because the target is invoked in a new project context. If you simply want to run multiple sequential steps within the same project and share current properties/references, `depends` is usually clearer.

### 7.4. inheritAll and inheritRefs with antcall

`<antcall>` also has property and reference inheritance policies. By default, properties are inherited; references are not automatically inherited in the same way. This can be controlled using `inheritAll` and `inheritRefs`, while passing properties with `<param>` and references with `<reference>`.

Use params to express invocation-specific inputs and references to transfer needed data types. If a target only needs a fixed dependency, do not use antcall to pass data around in circles; use target dependencies within the same project.

## 8. When to Use depends, antcall, or ant?

| Mechanism | When to use | Execution scope |
|---|---|---|
| `depends` | A target needs another target to run first in the same build | Same project, same properties/references |
| `antcall` | Need to re-invoke a target in the same build with a dedicated set of properties/params | New project context for the invocation |
| `ant` | Need to invoke another build file/module | Separate child project |
| `subant` | Need to invoke the same target or build file across multiple modules/subdirectories | Multiple child projects |

Example using `depends`:

~~~xml
<target name="compile" />
<target name="test" depends="compile" />
<target name="package" depends="test" />
~~~

There is no need to pass properties or references between targets because they run in the same project.

Example using `ant` to invoke an independent module:

~~~xml
<ant antfile="modules/catalog/build.xml"
     dir="modules/catalog"
     target="package" />
~~~

Example using `antcall` when the same target needs to be invoked with a different parameter:

~~~xml
<antcall target="package">
    <param name="package.variant" value="minimal" />
</antcall>
~~~

Do not overuse antcall to create many target variants if they can be modeled as separate targets or explicit input properties. Numerous antcall invocations can make the build graph hard to follow and give the illusion that properties are shared mutable variables when in reality they belong to separate project contexts.

## 9. Orchestrating Multiple Modules with subant

The `<subant>` task supports invoking build files across multiple subdirectories. It is useful when a repository has many independent modules and needs to run the same target on each module.

Example:

~~~xml
<target name="compile-all-modules">
    <subant target="compile"
            failonerror="true"
            inheritall="false">
        <fileset dir="${basedir}/modules"
                 includes="*/build.xml" />
        <property name="release.version"
                  value="${release.version}" />
    </subant>
</target>
~~~

The fileset selects build files in the `modules` subdirectories. Subant invokes the `compile` target on each selected build file. The nested property passes the version to each child build.

Attribute names of `subant` must match the syntax of the task and the Ant version used by the project; the example above uses common attributes of the subant task. Confirm the corresponding documentation if the build also uses `inheritrefs`, `genericantfile`, or buildpath.

### 9.1. Module Structure Must Be Consistent

If using subant for batch execution, modules should have a uniform target contract, for example:

- `clean`: delete outputs produced by the module.
- `compile`: compile source code.
- `test`: run tests.
- `package`: produce module artifact.

A module missing the invoked target can cause subant to fail. Standardize the build file structure and target names across modules or create an appropriate orchestration layer.

### 9.2. Stopping When a Module Fails

For a release pipeline, `failonerror="true"` is normally set so an error in one module fails the orchestration run. If continuing is allowed in order to collect reports from all modules, handle error status explicitly and ensure the aggregated packaging step does not run when a required module failed.

Do not let an aggregated build report success merely because subant tried invoking every module. Each child build's outcome should be reflected in the job's final exit code.

## 10. Property Precedence and Immutability Pitfalls

Ant properties are normally set only once. This directly affects passing properties across invocations.

For example, parent passes:

~~~xml
<property name="release.channel" value="stable" />

<ant antfile="modules/catalog/build.xml"
     dir="modules/catalog"
     target="package">
    <property name="release.channel" value="preview" />
</ant>
~~~

Do not rely on examples like the above to assume a child can override a value already passed from the parent. If a property with the same name already exists in the child project due to inheritance, the transferred value may already be set before the child build file declares its property. Once a property exists, a subsequent regular declaration does not change it.

To avoid conflicts:

- Choose one authoritative source for each property.
- Use distinct names for module-local properties.
- If different values are needed across modules, pass a distinct property name or an input property with a clear meaning.
- Use `inheritAll="false"` when the child does not need all regular properties of the parent.
- Do not use properties as counters or state variables updated multiple times.

Example of separating names:

~~~xml
<property name="release.channel" value="stable" />

<ant antfile="modules/catalog/build.xml"
     dir="modules/catalog"
     target="package"
     inheritAll="false">
    <property name="module.package.channel" value="preview" />
</ant>
~~~

The child build reads `module.package.channel` for its own configuration, while `release.channel` can still serve as shared metadata passed if needed.

## 11. Passing Paths and Handling basedir

A common mistake in multi-module projects is passing a relative path while the child build runs with a different base directory.

Suppose the parent has:

~~~xml
<property name="repo.root" location="${basedir}" />
<property name="dist.root" location="${repo.root}/dist" />
~~~

When invoking the child:

~~~xml
<ant antfile="${repo.root}/modules/catalog/build.xml"
     dir="${repo.root}/modules/catalog"
     target="package"
     inheritAll="false">
    <property name="module.output.dir"
              location="${dist.root}/catalog" />
</ant>
~~~

Using `location` lets Ant normalize the path value into an absolute path. This reduces dependence on the current working directory when running Ant commands from a terminal or CI.

Distinguish:

- Parent's `basedir`: root directory of the parent project.
- `dir` in the `ant` task: working directory/base directory for the child build.
- `antfile`: build file being invoked.
- `location` in property: creates a path property based on the specified location.

Do not manually concatenate OS-specific `/` or `\` separators when Ant can normalize paths through `location` and `basedir`.

## 12. Comprehensive Example: Parent Passing Properties and a Path to Two Modules

Root build file:

~~~xml
<project name="multi-module" default="package-all" basedir=".">

    <property name="release.version" value="2.5.0" />
    <property name="dist.dir" location="${basedir}/dist" />
    <property name="repo.root" location="${basedir}" />

    <path id="shared.module.classpath">
        <pathelement location="${repo.root}/lib/shared-api.jar" />
        <pathelement location="${repo.root}/lib/common-utils.jar" />
    </path>

    <target name="build-catalog">
        <ant antfile="${repo.root}/modules/catalog/build.xml"
             dir="${repo.root}/modules/catalog"
             target="package"
             inheritAll="false"
             inheritRefs="false">
            <property name="module.name" value="catalog" />
            <property name="module.version" value="${release.version}" />
            <property name="module.output.dir"
                      location="${dist.dir}/catalog" />
            <reference refid="shared.module.classpath"
                       torefid="module.compile.path" />
        </ant>
    </target>

    <target name="build-billing">
        <ant antfile="${repo.root}/modules/billing/build.xml"
             dir="${repo.root}/modules/billing"
             target="package"
             inheritAll="false"
             inheritRefs="false">
            <property name="module.name" value="billing" />
            <property name="module.version" value="${release.version}" />
            <property name="module.output.dir"
                      location="${dist.dir}/billing" />
            <reference refid="shared.module.classpath"
                       torefid="module.compile.path" />
        </ant>
    </target>

    <target name="package-all"
            depends="build-catalog,build-billing">
        <echo message="All modules packaged for ${release.version}" />
    </target>

</project>
~~~

Each module build file can use the same input contract:

~~~xml
<project name="module" default="package">

    <target name="compile">
        <mkdir dir="build/classes" />
        <javac srcdir="src/main/java"
               destdir="build/classes"
               includeantruntime="false">
            <classpath refid="module.compile.path" />
        </javac>
    </target>

    <target name="package" depends="compile">
        <mkdir dir="${module.output.dir}" />
        <!-- Create module artifact and place it in module.output.dir -->
        <echo message="Packaging ${module.name} version ${module.version}" />
    </target>

</project>
~~~

The module build file does not need to know the parent's entire internal configuration. It only needs the agreed inputs: `module.name`, `module.version`, `module.output.dir`, and reference `module.compile.path`.

This example assumes both modules share the same source layout and need the same shared classpath. If the `billing` module has its own dependencies, add its paths inside the child build or pass a separate reference; do not dump every library of every module into the shared path.

## 13. Maintaining the Contract Between Build Files

When multiple teams own different modules, explicitly document the contract between parent and child:

| Component | Example | Responsibility |
|---|---|---|
| Entry target | `package` | Child must provide this target |
| Required property | `module.version` | Parent passes the version |
| Output property | `module.output.dir` | Child creates the artifact at the agreed location |
| Required reference | `module.compile.path` | Parent provides the shared classpath |
| Internal dependencies | JAR or module API | Child declares its own additional dependencies |
| Failure status | non-zero exit code | Child must fail the invocation when packaging does not succeed |

Document:

- Which properties are required and which are optional.
- Valid values and units for each property.
- Which references are passed and of what data type.
- Which targets the parent is allowed to invoke.
- Where the child produces output and under what name.
- Exit code conventions and error reporting.
- Minimum Ant/JDK versions.

When renaming a property or reference ID, update the parent build file, child build, and contract documentation in the same change. Renaming only one side can cause the build to fail only when the corresponding target is invoked.

## 14. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Child build does not see parent property | `inheritAll=false` or property not explicitly passed | Add nested property/propertyset or enable appropriate inheritance |
| Child cannot use version passed from command line | Build invoked with a different property name or value not passed | Check `-D`, property names, and inheritance |
| Property in child does not override parent value | Property already set earlier; Ant properties are immutable | Use a distinct property name or redesign value source |
| Reference does not exist in child | Reference not inherited by default or missing nested reference | Use `inheritRefs` intentionally or nested `<reference>` |
| Child task reports wrong reference type | Passed ID points to an incompatible data type | Check data type and where `refid` is used |
| Module uses wrong output directory | Relative path resolved against a different basedir | Use `location`, `dir`, and explicit path properties |
| antcall makes target run in unpredictable state | Overusing antcall and relying on implicit properties/references | Use `depends` for fixed dependencies and pass inputs explicitly |
| One module errors yet aggregated build succeeds | Configured to ignore errors or child status not checked | Use proper fail-on-error behavior and check exit codes |
| subant cannot find modules | Fileset does not match `build.xml` or inconsistent module structure | Check includes, root directory, and each module's targets |
| Module runs standalone but fails when called from parent | Child implicitly depends on parent properties/references | Declare input contract and test child standalone |
| Parent and child use different version values | Same property name set from multiple sources | Choose one authoritative source and pass consistently |

When investigating, check target names, working directories, input properties, and reference IDs in order. Ant's log usually indicates which child build file is running; `-verbose` can be used to observe task invocations in more detail.

## 15. Design Principles

- Use `depends` when a target simply needs to run beforehand in the same project.
- Use `ant` when you need to invoke a build file/module with its own project context.
- Use `antcall` when you genuinely need to invoke a target with dedicated inputs; do not use it in place of every dependency.
- Use properties for simple values such as versions, module names, and paths.
- Use params in `antcall` to pass properties for a target invocation.
- Use references for data types such as paths when the task supports passing references.
- Clearly understand that `inheritAll` and `inheritRefs` are two independent mechanisms.
- Use `inheritAll="false"` when you want the child to receive only selected configuration.
- Pass references explicitly when the child only needs a few specific objects.
- Remember that Ant properties are immutable; avoid designing them like overridable variables.
- Normalize paths using `basedir`, `dir`, and `location`.
- Standardize target/property/reference contracts across modules.

When properties, params, and references are used for their intended purposes, build files can collaborate while keeping module boundaries clear. The parent is responsible for orchestrating and supplying inputs; the child is responsible for executing targets according to the published contract. This organization makes multi-project builds easier to control and reduces implicit coupling between modules.
