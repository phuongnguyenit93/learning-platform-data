# Reference Objects, id Scope, and Reusing refid

In Apache Ant, many tasks need to share a common data configuration. For example, the javac task and the java task may both need the same classpath; multiple copy or packaging tasks may need the same set of files; multiple source directories may share include and exclude rules. Repeating the entire configuration in every place makes the build file long, prone to divergence, and hard to maintain.

Ant allows naming certain data objects using the id attribute, and later referencing that object using refid. This mechanism enables configuration reuse within the same Ant project while separating data definitions from the tasks that consume the data.

This lesson focuses on three issues: which objects can be referenced, the scope in which an id is valid, and how to use refid to share or combine data.

## 1. Distinguishing id, refid, and property

### 1.1. id names a data object

A data type that supports the id attribute can register its object in the Ant project's reference table. For example:

    <path id="compile.classpath">
        <pathelement location="lib/api.jar" />
        <pathelement location="lib/runtime.jar" />
    </path>

In this example:

- path creates an object representing a classpath.
- id="compile.classpath" assigns a reference name to that object.
- The pathelement elements specify the entries belonging to the classpath.

Once the object is registered, other tasks can use that name without redeclaring each JAR.

### 1.2. refid retrieves a previously defined object

When a task or data type supports references, we use refid to point to the registered object:

    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false">
        <classpath refid="compile.classpath" />
    </javac>

refid="compile.classpath" indicates that the classpath of the javac task is taken from the previously defined object. The reference name must match the id value exactly.

### 1.3. id/refid differs from property

Properties and references both help avoid repeating configuration, but they represent different things.

| Mechanism | Stores | How to use | Example |
|---|---|---|---|
| property | A value such as a string, number, or path represented as a string | Interpolated with ${property.name} | property name="lib.dir" |
| id | A data type object registered in the project | Retrieved with refid where references are supported | path id="compile.classpath" |
| refid | Does not create a new object; points to an existing object | Attached to an attribute or nested element that supports references | classpath refid="compile.classpath" |

For example, lib.dir is a path value and can be used in the dir attribute:

    <property name="lib.dir" location="lib" />
    <fileset dir="${lib.dir}" includes="*.jar" />

Meanwhile, compile.classpath is a path object constructed from multiple components. You cannot replace refid with property interpolation syntax like ${compile.classpath} and expect Ant to automatically convert the object into a classpath.

A property can hold the string name of a reference, but that string itself is still not an object registered with id. Use the right mechanism according to the kind of data being passed.

## 2. Commonly reused data types

Not every XML element in Ant is a data type, and not every data type supports id or refid. Check the documentation for each type before using it. Some common referenceable data types include:

| Data type | Purpose | Usage example |
|---|---|---|
| path | Collection of paths, commonly used as a classpath or source path | classpath refid="..." |
| fileset | Collection of files selected by directory and include/exclude patterns | fileset refid="..." |
| patternset | Collection of rules to select or exclude relative paths | patternset refid="..." |
| filterset | Collection of token replacements when filtering file content | filterset refid="..." |
| mapper | Rules for mapping source path names to destination names | mapper refid="..." |

Specific tasks determine where references can be placed. For example, the javac task has a classpath child element; the copy and zip tasks can accept fileset; the copy task can use filterset or mapper in their respective cases.

Do not assume that simply because an element has the same name as a data type it can accept refid. This attribute must be supported by the element or task.

## 3. Reusing path for classpaths

### 3.1. Defining a classpath once

A classpath is often used across multiple steps: compiling source code, running the application, running tools, or executing tests. We can group the libraries into a single path:

    <path id="application.classpath">
        <pathelement location="lib/api.jar" />
        <pathelement location="lib/runtime.jar" />
        <fileset dir="lib/optional" includes="*.jar" />
    </path>

The application.classpath object contains two directly specified JARs and all JARs matching the pattern in lib/optional.

### 3.2. Using the same classpath in multiple tasks

The compilation task can reference that path:

    <target name="compile">
        <mkdir dir="build/classes" />

        <javac srcdir="src/main/java"
               destdir="build/classes"
               includeantruntime="false"
               encoding="UTF-8">
            <classpath refid="application.classpath" />
        </javac>
    </target>

The application execution task can also use the same object:

    <target name="run" depends="compile">
        <java classname="com.example.Main" fork="true">
            <classpath>
                <pathelement location="build/classes" />
                <path refid="application.classpath" />
            </classpath>
        </java>
    </target>

In the run target, the classpath consists of the compiled classes directory and the entries from application.classpath. The path refid element is placed inside a new path to combine multiple entries.

This organization ensures that when adding or replacing a shared library, you only need to update the application.classpath definition. Tasks referencing it will receive the updated configuration when the build runs.

### 3.3. Extending an existing path

Sometimes tests need all application libraries plus testing libraries. There is no need to copy the base classpath entries:

    <path id="application.classpath">
        <fileset dir="lib/application" includes="*.jar" />
    </path>

    <path id="test.classpath">
        <path refid="application.classpath" />
        <pathelement location="lib/test/junit.jar" />
        <pathelement location="lib/test/hamcrest.jar" />
    </path>

Then the test compilation task can use:

    <javac srcdir="src/test/java"
           destdir="build/test-classes"
           includeantruntime="false">
        <classpath>
            <pathelement location="build/classes" />
            <path refid="test.classpath" />
        </classpath>
    </javac>

Here, test.classpath combines the application classpath with the test libraries. Referencing one path inside another enables layered configurations: the base path contains shared dependencies, and specialized paths add what is needed separately.

## 4. Reusing fileset

### 4.1. Defining a file set with id

A fileset selects files based on a base directory and include/exclude patterns. For example:

    <fileset id="documentation.files" dir="docs">
        <include name="**/*.md" />
        <exclude name="drafts/**" />
    </fileset>

The documentation.files object represents Markdown files in the docs directory, excluding content under docs/drafts.

### 4.2. Reusing across multiple tasks

The same file set can be used for copying and packaging operations:

    <target name="copy-documentation">
        <copy todir="build/docs">
            <fileset refid="documentation.files" />
        </copy>
    </target>

    <target name="archive-documentation">
        <zip destfile="dist/documentation.zip">
            <fileset refid="documentation.files" />
        </zip>
    </target>

Both tasks use the same file-selection rules. If you need to exclude an additional file type from release documentation, modify the fileset definition in one place instead of hunting down each task to edit.

A fileset defined with id retains its base directory and filters. When referencing it with refid, do not assume you can arbitrarily change dir or add other configuration directly on the reference. If you need a different set, create a new fileset or construct an appropriate enclosing data type.

## 5. Reusing patternset

Patternset stores inclusion and exclusion patterns, commonly used inside a fileset. Its usefulness is that the same set of rules can be applied to multiple different base directories.

Definition example:

    <patternset id="java.source.patterns">
        <include name="**/*.java" />
        <exclude name="**/generated/**" />
        <exclude name="**/legacy/**" />
    </patternset>

Applying to main source code:

    <fileset dir="src/main/java">
        <patternset refid="java.source.patterns" />
    </fileset>

Applying to test source code:

    <fileset dir="src/test/java">
        <patternset refid="java.source.patterns" />
    </fileset>

Both filesets select Java files and exclude relative paths matching the rules. Because the base directories differ, the resulting file sets are still different.

Patternset is especially useful when a filtering convention must be applied consistently across multiple targets, such as ignoring auto-generated directories, temporary files, or legacy source code across multiple packaging operations.

## 6. Reusing filterset and mapper

### 6.1. Filterset for token replacement

When tokens in text files need to be replaced during copying, you can declare a shared filterset:

    <filterset id="application.filters">
        <filter token="APP_VERSION" value="1.2.0" />
        <filter token="APP_ENV" value="staging" />
    </filterset>

Then use it in the copy task:

    <copy todir="build/config">
        <fileset dir="config/templates" includes="*.properties" />
        <filterset refid="application.filters" />
    </copy>

If source files contain tokens in the form @APP_VERSION@ or @APP_ENV@ under the default filterset delimiters configuration, Ant replaces them with the corresponding values during the copy. Note that filtering modifies file content; apply it only to text files with explicitly designed tokens. Do not enable filtering on images, JARs, PDFs, or binary files.

### 6.2. Mapper for renaming rules

Mapper describes how to transform source names into destination names. For example, a mapper can change extensions:

    <mapper id="java-to-class"
            type="glob"
            from="*.java"
            to="*.class" />

Where a mapper is supported, it can be referenced:

    <copy todir="build/mapped">
        <fileset dir="generated-source" includes="*.java" />
        <mapper refid="java-to-class" />
    </copy>

This example only illustrates the mapper reuse mechanism. Renaming a Java file to .class does not compile source code; the javac task is the tool for compiling Java. In real builds, mappers are typically useful when copying, moving, or synchronizing files with specific renaming rules.

## 7. Scope of id and when objects are created

### 7.1. id belongs to the Ant project scope

An id is registered in the Ant project's reference table. Therefore, targets within the same project can reuse registered objects, provided the object has been created before the target using it executes.

For example, declaring a path at the project level:

    <project name="sample" default="run">

        <path id="tool.classpath">
            <pathelement location="lib/tool.jar" />
        </path>

        <target name="compile-tool">
            <echo message="Compile tool with shared classpath" />
        </target>

        <target name="run" depends="compile-tool">
            <java classname="com.example.Tool" fork="true">
                <classpath refid="tool.classpath" />
            </java>
        </target>

    </project>

Here, tool.classpath is declared at the project level so targets in the project can reference it. An id is not a local variable visible only inside a single target.

### 7.2. Objects defined inside a target

Data types can also be created inside a target. In that case, the target that creates the object must run before the target that uses the reference.

    <target name="define-runtime-path">
        <path id="runtime.classpath">
            <pathelement location="build/classes" />
            <fileset dir="lib/runtime" includes="*.jar" />
        </path>
    </target>

    <target name="run-app" depends="define-runtime-path">
        <java classname="com.example.Main" fork="true">
            <classpath refid="runtime.classpath" />
        </java>
    </target>

The dependency depends="define-runtime-path" ensures the path-defining target runs before the run-app target. If you omit the dependency and the consuming target is invoked first, the reference may not yet exist when the task needs it.

Therefore, when placing a data type inside a target, express the order of creation and usage through dependencies. If the data is general configuration that does not depend on a specific processing step, declaring it at the project level is usually easier to follow.

### 7.3. id must be unique within a project

Do not use the same id to register two different objects in the same project. The following example is invalid by design:

    <path id="shared.classpath">
        <pathelement location="lib/a.jar" />
    </path>

    <path id="shared.classpath">
        <pathelement location="lib/b.jar" />
    </path>

Give each object a distinct name:

    <path id="main.classpath">
        <pathelement location="lib/main.jar" />
    </path>

    <path id="test.classpath">
        <pathelement location="lib/test.jar" />
    </path>

ID names should describe the role and data type so definitions and usages are easy to find. Names such as main.classpath, test.classpath, and source.files are usually clearer than generic names like data1 or shared.

## 8. Scope when splitting a build across multiple files or projects

### 8.1. Imported files

When using import, the imported build file participates in the same Ant project. Consequently, targets and data types declared in imported files can work with other parts of the project through Ant's mechanisms, including reference IDs.

For example, the main build file defines a path:

    <path id="shared.classpath">
        <fileset dir="lib" includes="*.jar" />
    </path>

    <import file="tasks/compile.xml" />

The file tasks/compile.xml can use this reference in an appropriate task:

    <project name="compile-tasks">
        <target name="compile">
            <javac srcdir="src/main/java"
                   destdir="build/classes"
                   includeantruntime="false">
                <classpath refid="shared.classpath" />
            </javac>
        </target>
    </project>

Imported files remain part of the same project loaded by the main build file. Therefore, avoid duplicate IDs across files to prevent conflicts in the shared reference table.

### 8.2. Build files run as a separate Ant project

Distinguish import from the ant task. When the ant task invokes another build file, Ant creates or runs a subproject with its own context. Do not assume that every reference ID in the parent project is automatically present in the child project.

The ant task has mechanisms to configure reference inheritance, but passing references must be explicitly configured and the objects must be suitable for the target project. In many cases, a simpler and clearer approach is to redeclare the needed data types in the child build file or pass data via appropriate properties/configuration files.

The point to remember is: a reference ID is not a machine-wide global name. It belongs to a specific Ant project and does not persist across independent Ant runs.

## 9. Rules when using refid

When referencing objects, keep in mind:

1. The ID must be defined by a data type that supports the id attribute.
2. The reference must be used in a position that supports the corresponding data type.
3. The refid name must match the registered ID exactly.
4. The object must exist before the task using it executes.
5. One ID should represent only one object within the same project.
6. Do not confuse reference IDs with properties or target names.
7. When you need to combine additional data, create a new data type and place the old reference inside it if the data type supports that form of composition.
8. Do not assume every data type supports id or every task accepts refid; check the Ant documentation for the specific element.

For elements that use refid directly, it is generally best to treat the reference as a fully defined configuration. If you need to change directories, includes, or classpath entries, create a new object or build a composite object. This avoids making a shared reference behave differently depending on where it is used.

## 10. Common errors and how to handle them

| Symptom | Possible cause | Resolution |
|---|---|---|
| Ant reports reference not found | ID has not been declared or the target defining the object has not run | Check spelling and dependencies between the defining target and the consuming target |
| Reference points to the wrong object type | Using a fileset ID where a path is required, or vice versa | Check the data type required by the receiving element |
| Build reports duplicate ID | Multiple data types in the same project register the same ID | Use unique names and locate duplicate ID definitions |
| Changing one place changes results in multiple tasks | Multiple tasks share the same reference | Inspect all refid usages and separate objects if separate configuration is needed |
| Task does not accept refid | That element does not support references or the syntax is at the wrong nesting level | Check the task documentation and place the reference on the right child element |
| Wanting to add entries but the reference does not allow it | Using the reference as if it were a new declaration | Create a new path/fileset and reference the old object inside it if supported |
| Reference exists in parent file but not in child build | The two build files belong to two different Ant projects | Redeclare or intentionally configure the reference inheritance mechanism |
| File selection result differs from expectation | Relative patterns are applied against different base directories | Check the fileset's dir and the include/exclude rules in patternset |

When investigating, look at both the ID definition site and the refid usage site. Reading only the failing task may not be enough because the cause may lie in another target that creates the object or in an imported build file.

You can use the following command to view targets and more detailed execution information:

    ant -verbose compile

The verbose level helps trace the build process, but to pinpoint exactly where an ID is created, search for id="..." declarations and refid="..." locations across the relevant build files.

## 11. Combined example: reusing data in a build file

The following example combines property, path, patternset, and fileset in one project:

    <project name="reference-example" default="package">

        <!-- Properties are configuration values in string/path form. -->
        <property name="lib.dir" location="lib" />
        <property name="main.src" location="src/main/java" />
        <property name="test.src" location="src/test/java" />
        <property name="build.dir" location="build" />

        <!-- Path is a classpath object that can be referenced. -->
        <path id="main.classpath">
            <fileset dir="${lib.dir}/main" includes="*.jar" />
        </path>

        <!-- Patternset is a set of rules usable across multiple filesets. -->
        <patternset id="java.patterns">
            <include name="**/*.java" />
            <exclude name="**/generated/**" />
        </patternset>

        <!-- Source fileset reuses the same pattern rules. -->
        <fileset id="main.java.files" dir="${main.src}">
            <patternset refid="java.patterns" />
        </fileset>

        <target name="compile">
            <mkdir dir="${build.dir}/classes" />
            <javac srcdir="${main.src}"
                   destdir="${build.dir}/classes"
                   includeantruntime="false">
                <classpath refid="main.classpath" />
            </javac>
        </target>

        <target name="copy-source-list">
            <mkdir dir="${build.dir}/source-list" />
            <copy todir="${build.dir}/source-list">
                <fileset refid="main.java.files" />
            </copy>
        </target>

        <target name="package" depends="compile,copy-source-list">
            <mkdir dir="dist" />
            <zip destfile="dist/application.zip">
                <fileset dir="${build.dir}/classes" />
            </zip>
        </target>

    </project>

In the example:

- Properties hold base paths to avoid repeating strings.
- Path main.classpath groups JARs used during compilation.
- Patternset java.patterns defines source selection rules.
- Fileset main.java.files reuses the patternset and can be referenced by multiple tasks.
- Targets use references in the exact positions supported by the tasks.

This example illustrates how to organize data; in a real project, ensure the specified directories and JARs exist. The copy-source-list target copies source files to a separate staging directory solely to illustrate fileset reuse; source code should not be included in release artifacts unless product requirements permit it.

## 12. Principles for organizing maintainable references

- Name IDs according to their specific role, such as compile.classpath, test.classpath, source.files, or release.filters.
- Define shared data in an easy-to-find location, typically near the top of the build file or in an imported configuration file.
- Share objects only when consumers genuinely need the exact same configuration.
- Split references when two groups of tasks need different rules, even if they look similar at first.
- For data created inside a target, declare dependencies to ensure the creating target runs before the consuming target.
- Check for duplicate IDs when splitting a build across multiple imported files.
- Clearly distinguish references within the same project from data passed to a child project.
- Document the purpose of references that have many components or are used by multiple targets.

When id and refid are used properly, build files can reuse path configurations, file sets, filters, and mappers without repeating every detail. Understanding project scope and object creation timing helps avoid missing references, duplicate IDs, or using the wrong data type.
