# Counting and Formatting Resource Collections with `resourcecount` and `pathconvert`

In Apache Ant, many tasks work with a resource collection rather than taking individual files one by one. For example, a FileSet can select Java files in a source directory, while a Path can group a class directory and the JAR libraries needed for compilation.

When a build needs to know how many elements a resource collection contains, or needs to convert a Path into a string for display, passing to an external tool, or writing to a report, Ant provides two specialized tasks:

- **resourcecount** counts the number of resources in a resource collection and stores the result in a property.
- **pathconvert** converts a Path or path structure into a string, allowing customization of separators and path mappings.

The two tasks serve different purposes: one answers the question "how many resources are there?", while the other answers "how should the paths of these resources be formatted as a string?". Combining them helps buildfiles observe and pass information about input sets clearly.

## 1. Resource Collections and Path in Ant

Before using the two tasks, distinguish a resource collection from a Path.

A **resource collection** is a set of resources that an Ant task can iterate over. A resource can be a file, a directory, or a resource type supplied by the corresponding collection. Common collections include:

- **FileSet**: selects files by root directory and include/exclude patterns.
- **FileList**: lists a specific set of file paths.
- **Path**: groups path elements, typically used for classpaths or library lists.
- **ZipFileSet**: selects entries inside a ZIP/JAR file according to the collection's configuration.

Example of a FileSet selecting Java source code:

~~~xml
<fileset id="java.sources" dir="src/main/java">
    <include name="**/*.java"/>
    <exclude name="**/generated/**"/>
</fileset>
~~~

A Path can group a class directory and libraries:

~~~xml
<path id="compile.path">
    <pathelement location="build/classes"/>
    <fileset dir="lib">
        <include name="*.jar"/>
    </fileset>
</path>
~~~

In this example, the Path has one element pointing to the class directory and elements taken from the JAR files in the **lib** directory.

Path is a structure with special meaning for tasks accepting classpaths or path lists. It can be referenced again via **refid**, avoiding declaring the same list multiple times.

## 2. Counting Resources with `resourcecount`

The **resourcecount** task counts the resources provided by a nested collection and stores the result in the property specified by the **property** attribute.

Basic syntax:

~~~xml
<resourcecount property="source.count">
    <fileset dir="src/main/java">
        <include name="**/*.java"/>
    </fileset>
</resourcecount>
~~~

After the task executes, the **source.count** property holds the number of resources selected by the FileSet.

You can use the result in a message:

~~~xml
<target name="inspect-sources">
    <resourcecount property="source.count">
        <fileset dir="src/main/java">
            <include name="**/*.java"/>
        </fileset>
    </resourcecount>

    <echo message="Found ${source.count} Java source resources."/>
</target>
~~~

If the directory contains 12 matching Java files, the message displays 12. If the collection is empty, the count is 0.

### Counting Different Types of Resources

ResourceCount accepts a resource collection. Therefore, it can count resources generated from a Path or other collections, not only FileSets:

~~~xml
<resourcecount property="compile.entries">
    <path refid="compile.path"/>
</resourcecount>
~~~

Here, the task counts the number of resource elements in the defined Path. If the Path contains a class directory and three JARs, the count corresponds to the number of resources supplied by the Path in that configuration.

Understand the exact meaning of the number: ResourceCount counts **resources in the collection**, not data size, lines of code, classes inside a JAR, or byte count. To count source files, pass a FileSet selecting those source files; to count path entries, pass the corresponding Path.

### Counting File Sets After `include` and `exclude`

The count is calculated on the collection after resource selection rules are applied:

~~~xml
<resourcecount property="production.java.count">
    <fileset dir="src">
        <include name="**/*.java"/>
        <exclude name="**/*Test.java"/>
        <exclude name="**/generated/**"/>
    </fileset>
</resourcecount>
~~~

The task does not count every file in the **src** directory and subtract manually. The FileSet itself determines the resulting set according to include/exclude rules; ResourceCount counts that resulting set.

## 3. Output Properties and Write-Once Behavior

ResourceCount writes its result to a property. Standard Ant properties are immutable once set: an existing property is normally not overwritten by a subsequent declaration or task.

Therefore, if a property already has a value, running ResourceCount with the same property name is not guaranteed to change that value. Choose a distinct property name for each count or ensure the property is unset before the task runs.

Example:

~~~xml
<target name="count-java">
    <resourcecount property="java.source.count">
        <fileset dir="src">
            <include name="**/*.java"/>
        </fileset>
    </resourcecount>
    <echo message="Java files: ${java.source.count}"/>
</target>
~~~

If the same counting operation must be performed on different input sets within a single build run, use different property names:

~~~xml
<resourcecount property="main.source.count">
    <fileset dir="src/main">
        <include name="**/*.java"/>
    </fileset>
</resourcecount>

<resourcecount property="test.source.count">
    <fileset dir="src/test">
        <include name="**/*.java"/>
    </fileset>
</resourcecount>
~~~

This naming convention keeps results readable and prevents confusion between resource sets.

### Using the Count Result in Conditions

You can use the count property as input to the **condition** task. For example, setting a property indicating source code exists if the count is greater than 0:

~~~xml
<resourcecount property="source.count">
    <fileset dir="src/main/java">
        <include name="**/*.java"/>
    </fileset>
</resourcecount>

<condition property="has.sources">
    <not>
        <equals arg1="${source.count}" arg2="0"/>
    </not>
</condition>

<target name="compile" if="has.sources">
    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false"/>
</target>
~~~

The **has.sources** property is only set when the count is non-zero. The target's **if** condition checks whether that property exists.

Note that the **if** condition on a target checks whether a property is set, rather than evaluating **true/false** strings as a general boolean expression. In this example, using **condition** sets the property only when the condition holds, which matches this rule.

## 4. Converting a Path to a String with `pathconvert`

A Path is a data structure. When you need to print a list of paths, pass it to a task that only accepts strings, or store it in a property for use elsewhere, you can use **pathconvert**.

Basic syntax:

~~~xml
<path id="runtime.path">
    <pathelement location="build/classes"/>
    <fileset dir="lib">
        <include name="*.jar"/>
    </fileset>
</path>

<pathconvert property="runtime.path.text">
    <path refid="runtime.path"/>
</pathconvert>
~~~

The task converts the elements of the Path into a single string and stores it in the **runtime.path.text** property. By default, the element separator and directory separator match the operating system running Ant.

You can display the result:

~~~xml
<echo message="Runtime path: ${runtime.path.text}"/>
~~~

This is useful when diagnosing classpaths or logging the list of libraries used during a build run.

### Path Separator and Directory Separator

There are two types of separators to distinguish:

- **pathsep**: the separator between path elements in the string. On Windows, this is typically a semicolon (**;**); on Unix-like systems, it is typically a colon (**:**).
- **dirsep**: the separator between directory levels within a path. On Windows, this is typically a backslash (**\\**); on Unix-like systems, it is typically a forward slash (**/**).

You can specify them directly:

~~~xml
<pathconvert property="path.for.unix"
              pathsep=":"
              dirsep="/">
    <path refid="runtime.path"/>
</pathconvert>
~~~

Or use the **targetos** attribute to select the target path convention:

~~~xml
<pathconvert property="path.for.windows" targetos="windows">
    <path refid="runtime.path"/>
</pathconvert>

<pathconvert property="path.for.unix" targetos="unix">
    <path refid="runtime.path"/>
</pathconvert>
~~~

**targetos** lets you request a representation suited for Windows or Unix. When using **targetos**, Ant chooses the corresponding separators. Specifying **pathsep** or **dirsep** individually lets you control each separator type to meet specific requirements.

Do not assume that a string generated by PathConvert always suits every external tool. An application may require its own convention; choose separators appropriate for whatever consumes the string.

## 5. Transforming Paths with `map`

PathConvert supports the nested **map** element to replace one path prefix with another in the output string.

For example, the build runs in a workspace at a local directory, while a report needs to display the standard path of a CI machine:

~~~xml
<path id="source.path">
    <pathelement location="${basedir}/src/main/java"/>
    <pathelement location="${basedir}/src/main/resources"/>
</path>

<pathconvert property="ci.source.path" targetos="unix">
    <path refid="source.path"/>
    <map from="${basedir}" to="/workspace/inventory"/>
</pathconvert>
~~~

If **basedir** on a developer's machine is a directory like **D:/work/inventory**, that prefix is replaced with **/workspace/inventory** in the converted value. This is helpful when generating reports, configurations, or path information that must be consistent across environments.

`map` only transforms the representation of path elements in PathConvert's output. It does not move files, create destination directories, or change the actual location of resources on the filesystem.

Multiple `map` elements can be used when multiple prefixes need to be mapped:

~~~xml
<pathconvert property="mapped.path" targetos="unix">
    <path refid="runtime.path"/>
    <map from="D:/agent/work/app" to="/workspace/app"/>
    <map from="D:/agent/cache" to="/cache"/>
</pathconvert>
~~~

When defining mappings, make sure the source prefix reflects the actual paths and does not produce ambiguous results. Verify the final value with **echo** before passing it to another tool.

## 6. Handling Empty Paths with `setonempty`

If a Path has no elements, PathConvert by default does not set the output property. This differs from a property set to an empty string.

You can instruct the task to set the property even when the result is empty using **setonempty="true"**:

~~~xml
<pathconvert property="optional.path.text" setonempty="true">
    <path/>
</pathconvert>
~~~

In this case, the property is created with an empty string value if the Path has no elements. If you keep the default, the property may not exist, and subsequent references must handle that case.

For example, when logging, you can use **setonempty** to guarantee the property always exists:

~~~xml
<pathconvert property="runtime.path.text" setonempty="true">
    <path refid="runtime.path"/>
</pathconvert>

<echo message="Runtime path: [${runtime.path.text}]"/>
~~~

The square brackets make an empty string easy to spot in logs. If a property does not exist, Ant may leave the reference expression unexpanded or handle it differently depending on context; therefore, when the input can be empty, decide explicitly whether an empty property should be created.

With ResourceCount, an empty collection still has a count of 0. With PathConvert, whether a property is set when the result string is empty is controlled by **setonempty**.

## 7. Combining `resourcecount` and `pathconvert`

Both tasks can operate on the same Path structure to provide both count and string representation.

~~~xml
<project name="inventory" default="inspect" basedir=".">

    <path id="runtime.path">
        <pathelement location="build/classes"/>
        <fileset dir="lib">
            <include name="*.jar"/>
        </fileset>
    </path>

    <target name="inspect"
            description="Display resource count and list">

        <resourcecount property="runtime.resource.count">
            <path refid="runtime.path"/>
        </resourcecount>

        <pathconvert property="runtime.path.text"
                     targetos="unix"
                     setonempty="true">
            <path refid="runtime.path"/>
        </pathconvert>

        <echo message="Resource count: ${runtime.resource.count}"/>
        <echo message="Runtime path: ${runtime.path.text}"/>
    </target>

</project>
~~~

When running **ant inspect**:

1. Ant builds a Path from the class directory and the JARs in the **lib** directory.
2. ResourceCount counts the elements provided by the Path.
3. PathConvert converts the Path into a string using Unix-style separators.
4. Both properties are printed for developer inspection.

If there is one class directory and three JARs, the resource count is four elements. The path string contains the elements separated according to the chosen convention.

This example demonstrates how the two tasks complement each other: the count indicates the size of the resource set, while the path string shows which locations are included in that set.

## 8. Using with FileSet to Observe Build Inputs

A common scenario is needing to know how many source files exist before compilation while generating a path list for logging.

~~~xml
<project name="source-inspection" default="inspect" basedir=".">

    <path id="source.path">
        <pathelement location="src/main/java"/>
        <pathelement location="src/main/resources"/>
    </path>

    <target name="inspect"
            description="Count and display source resources">

        <resourcecount property="java.count">
            <fileset dir="src/main/java">
                <include name="**/*.java"/>
                <exclude name="**/generated/**"/>
            </fileset>
        </resourcecount>

        <resourcecount property="resource.count">
            <fileset dir="src/main/resources"/>
        </resourcecount>

        <pathconvert property="source.path.text"
                     targetos="unix">
            <path refid="source.path"/>
        </pathconvert>

        <echo message="Java source files: ${java.count}"/>
        <echo message="Resource files: ${resource.count}"/>
        <echo message="Source roots: ${source.path.text}"/>
    </target>

</project>
~~~

Here there are three perspectives:

- **java.count** counts Java files after excluding the `generated` directory.
- **resource.count** counts resources supplied by the FileSet in the resources directory.
- **source.path.text** formats the source root directories as a string.

Do not confuse **source.path.text** with a list of individual Java files. That Path contains only the two declared root directories; it does not automatically expand into all child files. To count individual files, use a FileSet inside ResourceCount as in the first example.

## 9. Distinguishing a Path String from a Path Structure

PathConvert produces a string property. After conversion, Ant no longer keeps that property as a structured Path object that tasks can automatically iterate over element by element.

If a subsequent task accepts a **path** or **classpath** attribute, pass the Path directly via **refid** or a nested Path whenever possible:

~~~xml
<path id="compile.path">
    <pathelement location="build/classes"/>
    <fileset dir="lib">
        <include name="*.jar"/>
    </fileset>
</path>

<javac srcdir="src/main/java"
       destdir="build/classes"
       includeantruntime="false">
    <classpath refid="compile.path"/>
</javac>
~~~

If you only need to log, display, or pass to a tool that expects a string, PathConvert is appropriate:

~~~xml
<pathconvert property="compile.path.text" targetos="windows">
    <path refid="compile.path"/>
</pathconvert>
<echo message="Compile path: ${compile.path.text}"/>
~~~

Keeping a Path in structured form for Ant tasks avoids manual separator concatenation and reduces bugs when paths contain spaces or differ across operating systems. Only convert to a string at boundaries where text representation is needed.

## 10. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| ResourceCount returns 0 | FileSet does not match pattern, wrong root directory, or all files are excluded | Check **dir**, include/exclude rules, and filenames |
| Count is smaller than expected | Collection only contains part of the inputs or elements are filtered | Review the actual resource collection nested inside the task |
| Count property retains old value | Property was already set earlier | Use a distinct property name or organize configuration sources |
| PathConvert does not create property | Path is empty and **setonempty** is not enabled | Set **setonempty="true"** if an empty property is needed |
| Path string uses wrong separators | Using current OS defaults while target tool requires a different convention | Specify **targetos**, **pathsep**, or **dirsep** |
| Path string has unexpected locations | Path elements declared with relative paths or wrong prefix mapping | Check **basedir**, **location**, and `map` elements |
| Passing PathConvert string to a task expecting a Path | Converted structure to string and lost collection semantics | Pass the Path directly via **refid** or a nested Path |

When results do not match expectations, check in order:

1. Does the collection have the correct root directory and patterns?
2. Is ResourceCount counting a FileSet, Path, or another collection?
3. Was the destination property already set earlier?
4. Is PathConvert using default separators or an explicit target OS?
5. Is the Path empty and is **setonempty** configured appropriately?
6. If using `map`, do source prefixes match the path elements?

## 11. Usage Principles

- Use **resourcecount** when you need to count the number of resources supplied by a collection, such as source file count or library count in a Path.
- Use **pathconvert** when you need to represent a Path as a string for logs, reports, or external tools.
- Create output properties with clear names and avoid reusing already-set properties.
- Use **targetos**, **pathsep**, and **dirsep** when output formatting must follow a specific operating system.
- Use **map** when you need to replace path prefixes in the output string; remember that `map` does not move files.
- Use **setonempty** when you need to guarantee the output property exists even if the Path has no elements.
- Keep Paths as structured objects when downstream Ant tasks can accept a Path directly; convert to a string only when text is truly needed.

ResourceCount and PathConvert help buildfiles describe both the quantity and the representation of resource collections. By choosing the right resource collection and configuring separators, properties, and empty cases clearly, developers can inspect build inputs and pass path information between steps consistently.
